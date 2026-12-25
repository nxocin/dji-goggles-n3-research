#!/usr/bin/env python3
"""
Phase 6 differential analysis of DJI Goggles N3 GFLY appended-range captures.

Reads only:
  phase6-still.bin/.json, phase6-yaw.bin/.json, phase6-pitch.bin/.json
  phase6-capture.json (secondary/older manifest, reported but not used for .bin verification)

Writes no files. Requires numpy. Run from the study folder:
  python3 phase6-analysis.py

Key findings implemented here:
  * The .bin files are 4096-aligned slices that include a small pre-roll and exclude a small
    tail relative to the raw append window in the JSON.
  * The raw stream is NOT a fixed-stride record layout: at every stride 16..512 and every
    offset, the still change rate is >= 0.56 (median 0.996).
  * It IS a multiplexed stream of fixed-size packets with 6-byte type magics, a 10-byte
    header, and a per-type fixed length. A global u16 little-endian tick at packet offsets
    7-8 increments by the type's sample interval in ticks of ~15,000/s.
  * Payload bytes are largely a repeated base/fill value with fixed data offsets; some types
    are high-entropy. No validated quaternion or pose field was found.
"""

import hashlib
import json
import os
import zlib
import lzma
from collections import Counter

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
SEGMENTS = ["still", "yaw", "pitch"]
TARGETED = [26, 52, 104, 156, 208, 260, 312]
STRIDES = sorted(set(list(range(16, 513)) + TARGETED))


# ----------------------------------------------------------------------------- metadata
def load_meta():
    out = {}
    for name in SEGMENTS:
        p = os.path.join(BASE, f"phase6-{name}.json")
        out[name] = json.load(open(p, encoding="utf-8"))
    out["_capture"] = json.load(open(os.path.join(BASE, "phase6-capture.json"), encoding="utf-8"))
    return out


def verify_metadata(meta):
    rows = []
    for name in SEGMENTS:
        j = meta[name]
        b = np.fromfile(os.path.join(BASE, f"phase6-{name}.bin"), dtype=np.uint8)
        sha = hashlib.sha256(b.tobytes()).hexdigest()
        raw_span = j["raw_end"] - j["raw_start"]
        dt = j["t1"] - j["t0"]
        rows.append(
            dict(
                name=name,
                json_len=j["length"],
                actual_len=len(b),
                len_ok=len(b) == j["length"],
                hash_ok=sha == j["sha256"],
                sha256=sha,
                raw_start=j["raw_start"],
                raw_end=j["raw_end"],
                raw_span=raw_span,
                bin_start=j["start_offset"],
                bin_end=j["end_offset"],
                bin_span=len(b),
                pre_roll=j["raw_start"] - j["start_offset"],   # positive: older bytes included
                tail_drop=j["raw_end"] - j["end_offset"],       # positive: newer bytes excluded
                dt=dt,
                raw_rate=raw_span / dt,
                bin_rate=len(b) / dt,
                start_mod4096=j["start_offset"] % 4096,
                end_mod4096=j["end_offset"] % 4096,
                blocks=(j["end_offset"] - j["start_offset"]) // 4096,
            )
        )
    # older manifest check
    cap = meta["_capture"]
    cap_rows = []
    for s in cap["segments"]:
        b = np.fromfile(os.path.join(BASE, f"phase6-{s['name']}.bin"), dtype=np.uint8)
        cap_rows.append(
            dict(
                name=s["name"],
                manifest_len=s["length"],
                manifest_sha=s["sha256"],
                actual_len=len(b),
                actual_sha=hashlib.sha256(b.tobytes()).hexdigest(),
                matches=(s["length"] == len(b) and s["sha256"] == hashlib.sha256(b.tobytes()).hexdigest()),
            )
        )
    return rows, cap_rows


# ----------------------------------------------------------------------------- basic structure
def entropy(b):
    if len(b) == 0:
        return 0.0
    c = np.bincount(b, minlength=256) / len(b)
    p = c[c > 0]
    return float(-np.sum(p * np.log2(p)))


def block_entropy(b, block=4096):
    out = []
    for i in range(0, len(b) - block + 1, block):
        out.append(entropy(b[i : i + block]))
    return np.array(out)


def run_stats(b):
    d = np.diff(b.astype(np.int16))
    starts = np.flatnonzero(d != 0) + 1
    starts = np.r_[0, starts, len(b)]
    rl = np.diff(starts)
    return dict(
        runs=int(len(rl)),
        max_run=int(rl.max()),
        mean_run=float(rl.mean()),
        bytes_ge16=float(rl[rl >= 16].sum() / len(b)),
        bytes_ge32=float(rl[rl >= 32].sum() / len(b)),
        runs_ge16=int((rl >= 16).sum()),
    )


def column_ratio(b, s):
    """Sum of per-offset variances / total variance. ~s means no stride alignment."""
    n = len(b) // s
    if n < 64:
        return None
    a = b[: n * s].reshape(n, s).astype(np.float64)
    tot = a.var()
    return float(a.var(axis=0).sum() / tot) if tot else 0.0


def excess_autocorr(b, max_lag=4096):
    x = b[:-1].astype(np.int16) - b[:-1].mean()
    y = b[1:].astype(np.int16) - b[1:].mean()
    # normalized lag equality excess over 1/256, computed on a subsample for speed
    step = max(1, len(b) // 200000)
    bb = b[::step]
    eq = np.array([np.mean(bb[:-lag] == bb[lag:]) for lag in range(1, min(max_lag, len(bb)))])
    return eq - 1.0 / 256.0


# ----------------------------------------------------------------------------- packet parser
def build_table(b, mincount=10):
    """Infer 6-byte magic -> fixed packet length from candidate 55 ?? 00 headers."""
    cands = np.flatnonzero((b[:-5] == 0x55) & (b[2:-3] == 0x00))
    headers = Counter(b[p : p + 6].tobytes().hex() for p in cands)
    top = [h for h, c in headers.most_common(100) if c >= mincount]
    magic = [bytes.fromhex(h) for h in top]
    windows = np.lib.stride_tricks.sliding_window_view(b, 6)
    mask = np.zeros(len(windows), dtype=bool)
    for m in magic:
        mask |= np.all(windows == np.frombuffer(m, dtype=np.uint8), axis=1)
    pos = np.flatnonzero(mask)
    lengths = np.diff(pos)
    mh = np.array([b[p : p + 6].tobytes().hex() for p in pos])
    tab = {}
    for h in top:
        ls = lengths[mh[:-1] == h]
        if len(ls):
            tab[h] = int(np.bincount(ls).argmax())
    return tab


def parse_packets(b, table, max_iter=10):
    """Sequential parse; unknown types are inferred from the gap to the next known magic."""
    table = dict(table)
    for _ in range(max_iter):
        windows = np.lib.stride_tricks.sliding_window_view(b, 6)
        mask = np.zeros(len(windows), dtype=bool)
        for h in table:
            mask |= np.all(windows == np.frombuffer(bytes.fromhex(h), dtype=np.uint8), axis=1)
        cand = np.flatnonzero(mask)
        if len(cand) == 0:
            return [], table, 0
        p = int(cand[0])
        seq = []
        unknowns = []
        resyncs = 0
        while p + 10 <= len(b):
            h = b[p : p + 6].tobytes().hex()
            if h in table:
                seq.append((p, h, table[h]))
                p += table[h]
            else:
                nw = np.flatnonzero(mask[p + 1 : p + 300]) + p + 1
                if len(nw) == 0:
                    break
                q = int(nw[0])
                unknowns.append((p, h, q - p))
                resyncs += 1
                p = q
        if not unknowns:
            return seq, table, resyncs
        for p, h, L in unknowns:
            if h not in table:
                table[h] = L
    return seq, table, resyncs


def tick_increments(seq, b, h=None, L=None, limit=200):
    """u16 LE at packet offsets 7-8; median increment and monotonicity for one type (or all)."""
    vals = []
    for p, hh, LL in seq:
        if h is not None and (hh != h or LL != L):
            continue
        if LL >= 10:
            vals.append(int.from_bytes(b[p + 7 : p + 9], "little"))
        if len(vals) >= limit:
            break
    if len(vals) < 2:
        return None
    d = np.diff(np.array(vals, dtype=np.uint64))
    du = (d + 0x10000) % 0x10000
    return dict(n=len(vals), median=int(np.median(du)), min=int(du.min()), max=int(du.max()),
                monotonic=float(np.mean(du > 0)), wraps=int(np.sum(du > 30000)))


# ----------------------------------------------------------------------------- raw stride scan
def raw_stride_scan(segs):
    rows = []

    def scan(b, s):
        n = len(b) // s
        if n < 64:
            return None
        a = b[: n * s].reshape(n, s)
        ch = np.count_nonzero(a[1:] != a[:-1], axis=0) / (n - 1)
        var = a.var(axis=0)
        return ch, var

    for s in STRIDES:
        vals = {k: scan(v, s) for k, v in segs.items()}
        if any(x is None for x in vals.values()):
            continue
        st, ya, pi = vals["still"], vals["yaw"], vals["pitch"]
        for o in range(s):
            rows.append((s, o, float(st[1][o]), float(ya[1][o]), float(pi[1][o]),
                         float(st[0][o]), float(ya[0][o]), float(pi[0][o]), 0.0, 0.0, 0.0, 0.0))
    dt = [("s", "i4"), ("o", "i4"), ("sv", "f4"), ("yv", "f4"), ("pv", "f4"),
          ("sc", "f4"), ("yc", "f4"), ("pc", "f4"), ("dy", "f4"), ("dp", "f4"),
          ("dcy", "f4"), ("dpc", "f4")]
    r = np.array(rows, dtype=dt)
    r["dy"] = r["yv"] - r["sv"]
    r["dp"] = r["pv"] - r["sv"]
    r["dcy"] = r["yc"] - r["sc"]
    r["dpc"] = r["pc"] - r["sc"]
    return r


# ----------------------------------------------------------------------------- packet-level scan
def packet_differential(segs, parsed, table):
    dt = [("h", "U10"), ("L", "i4"), ("o", "i4"), ("ns", "i4"), ("ny", "i4"), ("np", "i4"),
          ("sv", "f4"), ("yv", "f4"), ("pv", "f4"), ("sc", "f4"), ("yc", "f4"), ("pc", "f4"),
          ("dy", "f4"), ("dp", "f4"), ("dcy", "f4"), ("dpc", "f4")]
    rows = []
    for h, L in sorted(table.items(), key=lambda kv: -sum(1 for x in parsed["still"] if x[1] == kv[0])):
        mats = {}
        for n in segs:
            idx = [i for i, x in enumerate(parsed[n]) if x[1] == h and parsed[n][i][0] + L <= len(segs[n])]
            mats[n] = (np.array([segs[n][parsed[n][i][0] : parsed[n][i][0] + L] for i in idx], dtype=np.uint8)
                       if idx else np.zeros((0, L), np.uint8))
        mn = min(len(mats["still"]), len(mats["yaw"]), len(mats["pitch"]))
        if mn < 5:
            continue
        st, ya, pi = mats["still"][:mn], mats["yaw"][:mn], mats["pitch"][:mn]
        sv = st.var(axis=0)
        yv = ya.var(axis=0)
        pv = pi.var(axis=0)
        sc = (st[1:] != st[:-1]).mean(axis=0)
        yc = (ya[1:] != ya[:-1]).mean(axis=0)
        pc = (pi[1:] != pi[:-1]).mean(axis=0)
        for o in range(L):
            rows.append((h, L, o, len(mats["still"]), len(mats["yaw"]), len(mats["pitch"]),
                         float(sv[o]), float(yv[o]), float(pv[o]), float(sc[o]), float(yc[o]), float(pc[o]),
                         0.0, 0.0, 0.0, 0.0))
    r = np.array(rows, dtype=dt)
    r["dy"] = r["yv"] - r["sv"]
    r["dp"] = r["pv"] - r["sv"]
    r["dcy"] = r["yc"] - r["sc"]
    r["dpc"] = r["pc"] - r["sc"]
    return r


# ----------------------------------------------------------------------------- numeric fields / quaternion
def int16_series(pkt, off, signed=True):
    if off + 2 > pkt.shape[1]:
        return np.array([], dtype=np.int64)
    b = pkt[:, off : off + 2].tobytes()
    return np.frombuffer(b, dtype="<i2" if signed else "<u2").astype(np.int64)


def float32_series(pkt, off):
    if off + 4 > pkt.shape[1]:
        return np.array([], dtype=np.float64)
    return np.frombuffer(pkt[:, off : off + 4].tobytes(), dtype="<f4").astype(np.float64)


def quaternion_scan(segs, parsed, table):
    """Packet-aware float32 scan: norm 0.99..1.01, >=2 components |v|>0.1."""
    out = {}
    for n in segs:
        b = segs[n]
        valid = []
        for p, h, L in parsed[n]:
            pkt = b[p : p + L]
            for off in range(0, L - 3, 4):
                v = float32_series(pkt[None, :], off)
                if len(v) == 0 or np.any(~np.isfinite(v)):
                    continue
                if np.any(np.abs(v) > 1.0):
                    continue
                norm = float(np.sqrt(np.sum(v * v)))
                if 0.99 <= norm <= 1.01 and np.sum(np.abs(v) > 0.1) >= 2:
                    valid.append((p, off, norm, tuple(float(x) for x in v)))
        out[n] = valid
    return out


# ----------------------------------------------------------------------------- compression / encryption
def quaternion_raw_scan(segs):
    """Whole-file float32 scan at every byte offset: components in [-1,1], norm 0.99..1.01."""
    out = {}
    for n, b in segs.items():
        cand = axis = non = 0
        ex = []
        for off in range(0, len(b) - 3):
            v = np.frombuffer(b[off : off + 4].tobytes(), dtype="<f4")
            if np.any(~np.isfinite(v)) or np.any(np.abs(v) > 1.0):
                continue
            norm = float(np.sqrt(np.sum(v * v)))
            if not (0.99 <= norm <= 1.01):
                continue
            cand += 1
            if np.sum(np.abs(v) > 0.1) >= 2:
                non += 1
                if len(ex) < 5:
                    ex.append((off, norm, tuple(float(x) for x in v)))
            else:
                axis += 1
        out[n] = dict(candidates=cand, axis=axis, nontrivial=non, examples=ex)
    return out


def compression_indicators(segs):
    out = {}
    for n, b in segs.items():
        out[n] = dict(
            entropy=entropy(b),
            zlib9_ratio=len(zlib.compress(b, 9)) / len(b),
            lzma_ratio=len(lzma.compress(b, preset=6)) / len(b),
            zero_frac=float((b == 0).mean()),
            ff_frac=float((b == 255).mean()),
            unique_bytes=int((np.bincount(b, minlength=256) > 0).sum()),
            block_entropy_median=float(np.median(block_entropy(b))),
        )
    return out


# ----------------------------------------------------------------------------- growth rates
def growth_rates(meta, ver):
    rows = []
    for v in ver:
        rows.append(dict(name=v["name"], raw_span=v["raw_span"], dt=v["dt"], raw_rate=v["raw_rate"],
                         bin_span=v["bin_span"], bin_rate=v["bin_rate"],
                         pre_roll=v["pre_roll"], tail_drop=v["tail_drop"]))
    return rows


# ----------------------------------------------------------------------------- main
def main():
    meta = load_meta()
    ver, cap_rows = verify_metadata(meta)
    segs = {n: np.fromfile(os.path.join(BASE, f"phase6-{n}.bin"), dtype=np.uint8) for n in SEGMENTS}

    print("=== 1. METADATA / HASH VERIFICATION ===")
    for v in ver:
        print(f"{v['name']}: json_len={v['json_len']} actual={v['actual_len']} len_ok={v['len_ok']} "
              f"hash_ok={v['hash_ok']} raw_span={v['raw_span']} bin_span={v['bin_span']} "
              f"pre_roll={v['pre_roll']} tail_drop={v['tail_drop']} dt={v['dt']:.6f} "
              f"raw_rate={v['raw_rate']:.3f} B/s bin_rate={v['bin_rate']:.3f} B/s "
              f"mod4096={v['start_mod4096']}/{v['end_mod4096']} blocks={v['blocks']}")
    print("older phase6-capture.json vs .bin:")
    for c in cap_rows:
        print(f"  {c['name']}: manifest_len={c['manifest_len']} actual_len={c['actual_len']} matches={c['matches']}")

    print("\n=== 2. BASIC STRUCTURE ===")
    for n, b in segs.items():
        rs = run_stats(b)
        be = block_entropy(b)
        print(f"{n}: len={len(b)} entropy={entropy(b):.6f} zero={float((b==0).mean()):.6f} "
              f"ff={float((b==255).mean()):.6f} unique={int((np.bincount(b,minlength=256)>0).sum())} "
              f"blockH min/med/max={be.min():.4f}/{np.median(be):.4f}/{be.max():.4f} "
              f"runs={rs['runs']} max_run={rs['max_run']} mean_run={rs['mean_run']:.3f} "
              f"bytes_ge16={rs['bytes_ge16']:.4f} bytes_ge32={rs['bytes_ge32']:.4f}")
    print("column ratio R(s)=sum(offset variances)/total variance (==s means no stride alignment):")
    for n, b in segs.items():
        vals = [(s, column_ratio(b, s)) for s in [16, 64, 128, 256, 512, 1024, 2048, 4096, 8192]]
        print(f"  {n}: " + " ".join(f"s{s}:{r:.2f}" for s, r in vals if r is not None))
    ac = excess_autocorr(segs["still"])
    lag = np.arange(1, len(ac) + 1)
    interior = slice(1, len(ac) - 1)
    is_peak = (ac[interior] > ac[interior.start - 1 : interior.stop - 1]) & (
        ac[interior] >= ac[interior.start + 1 : interior.stop + 1]
    )
    peak_lags = lag[interior][is_peak]
    peak_lags = peak_lags[peak_lags >= 8]
    top = peak_lags[np.argsort(ac[peak_lags - 1])[-8:]][::-1]
    print("  still excess-equality autocorrelation top lags:", [(int(i), round(float(ac[i - 1]), 4)) for i in top])

    # packet parse
    table = build_table(segs["still"])
    parsed = {}
    for n, b in segs.items():
        seq, table, resync = parse_packets(b, table)
        parsed[n] = seq
    print(f"\npacket parse: types={len(table)} still={len(parsed['still'])} yaw={len(parsed['yaw'])} "
          f"pitch={len(parsed['pitch'])} resyncs={resync}")
    print("type table (magic, length, count still/yaw/pitch, tick median inc, mode byte 9):")
    for h, L in sorted(table.items(), key=lambda kv: -sum(1 for x in parsed["still"] if x[1] == kv[0])):
        ns = sum(1 for x in parsed["still"] if x[1] == h)
        ny = sum(1 for x in parsed["yaw"] if x[1] == h)
        np_ = sum(1 for x in parsed["pitch"] if x[1] == h)
        ti = tick_increments(parsed["still"], segs["still"], h, L, limit=min(200, ns))
        mode = Counter(int(segs["still"][p + 9]) for p, hh, LL in parsed["still"] if hh == h and LL == L and p + 10 <= len(segs["still"]))
        print(f"  {h} L={L:3d} n={ns:5d}/{ny:5d}/{np_:5d} tick={ti['median'] if ti else '-'} "
              f"mode9={mode.most_common(1)}")

    print("\n=== 3. RAW STRIDE DIFFERENTIAL (16..512 + targeted) ===")
    r = raw_stride_scan(segs)
    print(f"rows={len(r)} still change rate min/median/max={r['sc'].min():.4f}/{np.median(r['sc']):.4f}/{r['sc'].max():.4f}")
    print("offsets with still change <0.05:", int((r['sc'] < 0.05).sum()))
    print("top by yaw variance effect:")
    for x in r[np.argsort(-r['dy'])[:10]]:
        print(f"  s={x['s']:3d} o={x['o']:3d} sv={x['sv']:9.1f} yv={x['yv']:9.1f} pv={x['pv']:9.1f} "
              f"sc/yc/pc={x['sc']:.3f}/{x['yc']:.3f}/{x['pc']:.3f} dy={x['dy']:9.1f} dp={x['dp']:9.1f}")
    print("top by pitch variance effect:")
    for x in r[np.argsort(-r['dp'])[:10]]:
        print(f"  s={x['s']:3d} o={x['o']:3d} sv={x['sv']:9.1f} yv={x['yv']:9.1f} pv={x['pv']:9.1f} "
              f"sc/yc/pc={x['sc']:.3f}/{x['yc']:.3f}/{x['pc']:.3f} dy={x['dy']:9.1f} dp={x['dp']:9.1f}")

    print("\n=== 4. PACKET-LEVEL DIFFERENTIAL ===")
    rp = packet_differential(segs, parsed, table)
    print(f"rows={len(rp)} offsets with still change<0.2 and yaw/pitch change>0.5: "
          f"{int(((rp['sc'] < 0.2) & ((rp['yc'] > 0.5) | (rp['pc'] > 0.5))).sum())}")
    print("top by yaw variance effect:")
    for x in rp[np.argsort(-rp['dy'])[:10]]:
        print(f"  {x['h']} L={x['L']:3d} o={x['o']:3d} n={x['ns']}/{x['ny']}/{x['np']} "
              f"sv={x['sv']:9.1f} yv={x['yv']:9.1f} pv={x['pv']:9.1f} "
              f"chg={x['sc']:.2f}/{x['yc']:.2f}/{x['pc']:.2f} dy={x['dy']:9.1f} dp={x['dp']:9.1f}")
    print("top by pitch variance effect:")
    for x in rp[np.argsort(-rp['dp'])[:10]]:
        print(f"  {x['h']} L={x['L']:3d} o={x['o']:3d} n={x['ns']}/{x['ny']}/{x['np']} "
              f"sv={x['sv']:9.1f} yv={x['yv']:9.1f} pv={x['pv']:9.1f} "
              f"chg={x['sc']:.2f}/{x['yc']:.2f}/{x['pc']:.2f} dy={x['dy']:9.1f} dp={x['dp']:9.1f}")

    print("\n=== 5. NUMERIC FIELDS / QUATERNION ===")
    # tick monotonicity and mode byte
    print("header tick (u16 LE offsets 7-8) and mode byte 9, per type (still):")
    for h, L in sorted(table.items(), key=lambda kv: -sum(1 for x in parsed["still"] if x[1] == kv[0])):
        idx = [i for i, x in enumerate(parsed["still"]) if x[1] == h and x[2] == L]
        if len(idx) < 10:
            continue
        ti = tick_increments(parsed["still"], segs["still"], h, L, limit=min(200, len(idx)))
        modes = Counter(int(segs["still"][parsed["still"][i][0] + 9]) for i in idx)
        print(f"  {h} L={L:3d} n={len(idx):4d} tick_med={ti['median'] if ti else '-'} "
              f"tick_mono={ti['monotonic'] if ti else '-'} mode9={modes.most_common(1)}")
    # quaternion scan
    qs = quaternion_scan(segs, parsed, table)
    print("packet-aware quaternion scan (norm 0.99..1.01, >=2 components |v|>0.1):")
    for n in SEGMENTS:
        print(f"  {n}: valid={len(qs[n])}" + (f" example={qs[n][0]}" if qs[n] else ""))
    qr = quaternion_raw_scan(segs)
    print("whole-file float32 quaternion scan (every byte offset, components in [-1,1], norm 0.99..1.01):")
    for n in SEGMENTS:
        d = qr[n]
        print(f"  {n}: candidates={d['candidates']} axis-aligned/trivial={d['axis']} "
              f"nontrivial(>=2 comps>0.1)={d['nontrivial']}" + (f" example={d['examples'][0]}" if d["examples"] else ""))
    # int16/int32/float32 at a few known data offsets
    print("int16 LE at selected packet data offsets (still/yaw/pitch mean/std):")
    for h, L, offs in [
        ("5520001a63c3", 32, [26, 30]),
        ("5520001a64c3", 32, [30]),
        ("5520001a67c3", 32, [30]),
        ("5520001a68c3", 32, [30]),
        ("556400ba4d4a", 100, [66, 87, 95]),
    ]:
        for o in offs:
            vals = {}
            for n in segs:
                idx = [i for i, x in enumerate(parsed[n]) if x[1] == h and x[2] == L and parsed[n][i][0] + L <= len(segs[n])]
                pkt = np.array([segs[n][parsed[n][i][0] : parsed[n][i][0] + L] for i in idx], dtype=np.uint8)
                v = int16_series(pkt, o)
                vals[n] = (float(np.mean(v)), float(np.std(v)), int(np.min(v)), int(np.max(v))) if len(v) else None
            print(f"  {h} o={o}: " + " | ".join(
                f"{n}: mean={vals[n][0]:.1f} std={vals[n][1]:.1f} [{vals[n][2]},{vals[n][3]}]" if vals[n] else f"{n}: -"
                for n in SEGMENTS))

    print("\n=== 6. COMPRESSION / ENCRYPTION INDICATORS ===")
    ci = compression_indicators(segs)
    for n in SEGMENTS:
        print(f"  {n}: entropy={ci[n]['entropy']:.6f} zlib9={ci[n]['zlib9_ratio']:.4f} "
              f"lzma={ci[n]['lzma_ratio']:.4f} zero={ci[n]['zero_frac']:.6f} ff={ci[n]['ff_frac']:.6f} "
              f"unique={ci[n]['unique_bytes']} blockH_med={ci[n]['block_entropy_median']:.4f}")
    print("  note: zlib/lzma ratios <<1 indicate redundancy, not encryption; entropy <8 and long runs argue against encryption.")

    print("\n=== 7. GROWTH RATES FROM METADATA ===")
    for g in growth_rates(meta, ver):
        print(f"  {g['name']}: raw_span={g['raw_span']} dt={g['dt']:.6f} raw_rate={g['raw_rate']:.3f} B/s "
              f"bin_rate={g['bin_rate']:.3f} B/s pre_roll={g['pre_roll']} tail_drop={g['tail_drop']}")


if __name__ == "__main__":
    main()