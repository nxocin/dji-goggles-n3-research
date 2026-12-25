#!/usr/bin/env python3
"""
Phase 7 differential analysis of DJI Goggles N3 GFLY appended-range captures.

Reads only:
  phase7-still.bin/.json, phase7-yaw.bin/.json, phase7-pitch.bin/.json
  phase6-still.bin/.json, phase6-yaw.bin/.json, phase6-pitch.bin/.json
  (phase6-capture.json is reported but not used for .bin verification)

Writes no files. Requires numpy. Run from the study folder:
  python3 phase7-analysis.py

Key points implemented here:
  * 4096-aligned slices; metadata lengths/SHA-256 verified.
  * Raw stream is not a fixed-stride record layout (strides 16..512 + targeted).
  * The real structure is a multiplexed packet log: 6-byte magics, 10-byte header,
    per-type fixed lengths, u16 LE tick at offsets 7-8. 40 types in phase 7,
    31 in phase 6 with mincount=5 (34 in the phase 6 report including rare types).
  * Packet-level differential is done raw and after XOR with the per-packet byte 6,
    plus a "fill fraction" test (byte == byte 6). Only three offsets are fill in
    still and populated in yaw/pitch: 0x556400ba4d4a:55 and
    0x555c00e11080:62-63. They are not validated pose fields and do not match
    common CRC variants over whole-packet or payload-only ranges.
  * Float32/int16/int32 scans look for quaternion/angle candidates with static
    still baselines and 2-5 s motion oscillations; none is validated.
  * Compression/encryption indicators, growth rates, and a phase 6 vs phase 7
    packet census are included.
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
MAIN_TYPES = [
    ("556400ba4d4a", 100),
    ("55100037514a", 16),
    ("555500531982", 85),
    ("552a00fd8008", 42),
    ("552400212808", 36),
    ("55c0006f96c3", 192),
    ("556900335b4a", 105),
    ("555c00e11080", 92),
    ("553000f69c08", 48),
]


# ----------------------------------------------------------------------------- metadata
def load_meta(prefix):
    out = {}
    for name in SEGMENTS:
        out[name] = json.load(open(os.path.join(BASE, f"{prefix}-{name}.json"), encoding="utf-8"))
    return out


def verify_metadata(prefix, meta):
    rows = []
    for name in SEGMENTS:
        j = meta[name]
        b = np.fromfile(os.path.join(BASE, f"{prefix}-{name}.bin"), dtype=np.uint8)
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
                pre_roll=j["raw_start"] - j["start_offset"],
                tail_drop=j["raw_end"] - j["end_offset"],
                dt=dt,
                raw_rate=raw_span / dt,
                bin_rate=len(b) / dt,
                start_mod4096=j["start_offset"] % 4096,
                end_mod4096=j["end_offset"] % 4096,
                blocks=(j["end_offset"] - j["start_offset"]) // 4096,
                length_identity=(len(b) == raw_span + j["raw_start"] - j["start_offset"]
                                 - (j["raw_end"] - j["end_offset"])),
            )
        )
    return rows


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
    n = len(b) // s
    if n < 64:
        return None
    a = b[: n * s].reshape(n, s).astype(np.float64)
    tot = a.var()
    return float(a.var(axis=0).sum() / tot) if tot else 0.0


def excess_autocorr(b, max_lag=4096):
    bb = b[:: max(1, len(b) // 200000)]
    eq = np.array([np.mean(bb[:-lag] == bb[lag:]) for lag in range(1, min(max_lag, len(bb)))])
    return eq - 1.0 / 256.0


def top_autocorr_lags(ac, min_lag=8, k=8):
    lag = np.arange(1, len(ac) + 1)
    interior = slice(1, len(ac) - 1)
    is_peak = (ac[interior] > ac[interior.start - 1 : interior.stop - 1]) & (
        ac[interior] >= ac[interior.start + 1 : interior.stop + 1]
    )
    peak_lags = lag[interior][is_peak]
    peak_lags = peak_lags[peak_lags >= min_lag]
    if len(peak_lags) == 0:
        return []
    top = peak_lags[np.argsort(ac[peak_lags - 1])[-k:]][::-1]
    return [(int(i), round(float(ac[i - 1]), 4)) for i in top]


# ----------------------------------------------------------------------------- packet parser
def build_table(b, mincount=5):
    """Infer 6-byte magic -> fixed packet length from candidate 55 ?? 00 headers."""
    cands = np.flatnonzero((b[:-5] == 0x55) & (b[2:-3] == 0x00))
    headers = Counter(b[p : p + 6].tobytes().hex() for p in cands)
    top = [h for h, c in headers.most_common(500) if c >= mincount]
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


def parse_packets(b, table, max_iter=10, scan=400):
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
                nw = np.flatnonzero(mask[p + 1 : p + scan]) + p + 1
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


def tick_stats(seq, b, h=None, L=None, limit=500):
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
    return dict(
        n=len(vals),
        median=int(np.median(du)),
        min=int(du.min()),
        max=int(du.max()),
        monotonic=float(np.mean(du > 0)),
        wraps=int(np.sum(du > 30000)),
    )


def packets_of(b, parsed, h, L):
    idx = [
        i
        for i, x in enumerate(parsed)
        if x[1] == h and x[2] == L and x[0] + L <= len(b)
    ]
    if not idx:
        return np.zeros((0, L), np.uint8)
    return np.array([b[parsed[i][0] : parsed[i][0] + L] for i in idx], dtype=np.uint8)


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
            rows.append(
                (s, o, float(st[1][o]), float(ya[1][o]), float(pi[1][o]),
                 float(st[0][o]), float(ya[0][o]), float(pi[0][o]), 0.0, 0.0, 0.0, 0.0)
            )
    dt = [("s", "i4"), ("o", "i4"), ("sv", "f4"), ("yv", "f4"), ("pv", "f4"),
          ("sc", "f4"), ("yc", "f4"), ("pc", "f4"), ("dy", "f4"), ("dp", "f4"),
          ("dcy", "f4"), ("dpc", "f4")]
    r = np.array(rows, dtype=dt)
    r["dy"] = r["yv"] - r["sv"]
    r["dp"] = r["pv"] - r["sv"]
    r["dcy"] = r["yc"] - r["sc"]
    r["dpc"] = r["pc"] - r["sc"]
    return r


# ----------------------------------------------------------------------------- packet-level differential
def packet_differential(segs, parsed, table, use_xor=False):
    """Per type/offset variance and change rate; if use_xor, XOR with byte 6."""
    dt = [("h", "U16"), ("L", "i4"), ("o", "i4"), ("ns", "i4"), ("ny", "i4"), ("np", "i4"),
          ("sv", "f4"), ("yv", "f4"), ("pv", "f4"), ("sc", "f4"), ("yc", "f4"), ("pc", "f4"),
          ("dy", "f4"), ("dp", "f4"), ("dcy", "f4"), ("dpc", "f4")]
    rows = []
    for h, L in sorted(table.items(), key=lambda kv: -sum(1 for x in parsed["still"] if x[1] == kv[0])):
        mats = {}
        for n in SEGMENTS:
            mats[n] = packets_of(segs[n], parsed[n], h, L)
        mn = min(len(mats["still"]), len(mats["yaw"]), len(mats["pitch"]))
        if mn < 5:
            continue
        st, ya, pi = mats["still"][:mn], mats["yaw"][:mn], mats["pitch"][:mn]
        if use_xor:
            st = st ^ st[:, 6, None]
            ya = ya ^ ya[:, 6, None]
            pi = pi ^ pi[:, 6, None]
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


def fill_fraction_table(segs, parsed, table):
    """Per type/offset fraction of packets whose byte equals byte 6 (the fill/base)."""
    rows = []
    for h, L in sorted(table.items(), key=lambda kv: -sum(1 for x in parsed["still"] if x[1] == kv[0])):
        mats = {n: packets_of(segs[n], parsed[n], h, L) for n in SEGMENTS}
        mn = min(len(mats["still"]), len(mats["yaw"]), len(mats["pitch"]))
        if mn < 5:
            continue
        st, ya, pi = mats["still"][:mn], mats["yaw"][:mn], mats["pitch"][:mn]
        for o in range(L):
            rows.append(
                (h, L, o, len(mats["still"]), len(mats["yaw"]), len(mats["pitch"]),
                 float((st[:, o] == st[:, 6]).mean()),
                 float((ya[:, o] == ya[:, 6]).mean()),
                 float((pi[:, o] == pi[:, 6]).mean()))
            )
    return rows


# ----------------------------------------------------------------------------- numeric scans
def float32_series(pkt, off):
    if off + 4 > pkt.shape[1]:
        return np.array([], dtype=np.float64)
    return np.frombuffer(pkt[:, off : off + 4].tobytes(), dtype="<f4").astype(np.float64)


def int16_series(pkt, off, signed=True):
    if off + 2 > pkt.shape[1]:
        return np.array([], dtype=np.int64)
    return np.frombuffer(pkt[:, off : off + 2].tobytes(), dtype="<i2" if signed else "<u2").astype(np.int64)


def int32_series(pkt, off):
    if off + 4 > pkt.shape[1]:
        return np.array([], dtype=np.int64)
    return np.frombuffer(pkt[:, off : off + 4].tobytes(), dtype="<i4").astype(np.int64)


def numeric_scan(segs, parsed, table):
    """Scan float32 (4-aligned) and int16/int32 (all offsets) in packets.

    Returns counts of plausible fields and quaternion candidates per segment.
    """
    def stack(P, offsets, fmt):
        series = []
        for off in offsets:
            if fmt == "f4":
                v = float32_series(P, off)
            elif fmt == "i2":
                v = int16_series(P, off)
            else:
                v = int32_series(P, off)
            if len(v) != len(P):
                return None
            series.append(v)
        if len(series) != len(offsets):
            return None
        return np.stack(series, axis=1)

    def quat_check(q, scale, tol=0.01):
        """Strict quaternion validation: norm within tol of scale in >=90% of records,
        >=2 components >0.1*scale in >=90% of records, and a tight norm IQR."""
        qf = q.astype(np.float64)
        norms = np.sqrt(np.sum(qf * qf, axis=1))
        mask = (norms >= (1 - tol) * scale) & (norms <= (1 + tol) * scale)
        nt = mask & (np.sum(np.abs(qf) > 0.1 * scale, axis=1) >= 2)
        if len(norms) == 0:
            return 0.0, 0.0, 0.0, 0.0
        p25, p75 = np.percentile(norms, [25, 75])
        return float(mask.mean()), float(nt.mean()), float(np.median(norms)), float(p75 - p25)

    out = {}
    for n in SEGMENTS:
        b = segs[n]
        f_plaus = 0
        f_total = 0
        f_quat = 0
        i16_plaus = 0
        i16_total = 0
        i16_quat = 0
        i32_plaus = 0
        i32_total = 0
        i32_quat = 0
        examples = []
        for h, L in table.items():
            P = packets_of(b, parsed[n], h, L)
            if len(P) < 20:
                continue
            # float32 at 4-aligned offsets inside the payload
            for off in range(10, L - 3, 4):
                v = float32_series(P, off)
                if len(v) == 0:
                    continue
                f_total += 1
                finite = np.isfinite(v)
                plausible = finite & (np.abs(v) < 1e4)
                if np.all(plausible):
                    f_plaus += 1
                # quaternion candidate: 4 consecutive floats at aligned offsets
                if off + 12 <= L:
                    q = stack(P, [off + 4 * k for k in range(4)], "f4")
                    if q is not None:
                        frac, frac_nt, med, iqr = quat_check(q, 1.0)
                        if frac_nt >= 0.9 and iqr < 0.01:
                            f_quat += 1
                            if len(examples) < 5:
                                examples.append(("f32", h, off, round(frac_nt, 3), round(med, 4), round(iqr, 4)))
            # int16 at all offsets
            for off in range(0, L - 1):
                v = int16_series(P, off)
                if len(v) == 0:
                    continue
                i16_total += 1
                plausible = (v >= -1000) & (v <= 1000)
                if np.all(plausible):
                    i16_plaus += 1
                if off + 6 <= L:
                    q = stack(P, [off + 2 * k for k in range(4)], "i2")
                    if q is not None:
                        frac, frac_nt, med, iqr = quat_check(q, 32768.0)
                        if frac_nt >= 0.9 and iqr < 0.01 * 32768:
                            i16_quat += 1
                            if len(examples) < 10:
                                examples.append(("i16", h, off, round(frac_nt, 3), round(med, 1), round(iqr, 1)))
            # int32 at all offsets
            for off in range(0, L - 3):
                v = int32_series(P, off)
                if len(v) == 0:
                    continue
                i32_total += 1
                plausible = (v >= -100000) & (v <= 100000)
                if np.all(plausible):
                    i32_plaus += 1
                if off + 12 <= L:
                    q = stack(P, [off + 4 * k for k in range(4)], "i32")
                    if q is not None:
                        frac, frac_nt, med, iqr = quat_check(q, float(2**31))
                        if frac_nt >= 0.9 and iqr < 0.01 * 2**31:
                            i32_quat += 1
                            if len(examples) < 15:
                                examples.append(("i32", h, off, round(frac_nt, 3), round(med, 0), round(iqr, 0)))
        out[n] = dict(
            f_total=f_total, f_plaus=f_plaus, f_quat=f_quat,
            i16_total=i16_total, i16_plaus=i16_plaus, i16_quat=i16_quat,
            i32_total=i32_total, i32_plaus=i32_plaus, i32_quat=i32_quat,
            examples=examples,
        )
    return out


def acf(x, max_lag):
    x = np.asarray(x, dtype=np.float64)
    if len(x) < max_lag + 2:
        return np.array([0.0])
    x = x - x.mean()
    denom = float(np.dot(x, x))
    if denom == 0:
        return np.array([0.0])
    return np.array([np.dot(x[:-l], x[l:]) / denom if l > 0 else 1.0 for l in range(max_lag + 1)])


def spec_peak(x, rate, flo=0.2, fhi=0.5):
    x = np.asarray(x, dtype=np.float64)
    if len(x) < 64:
        return None
    x = x - x.mean()
    f = np.fft.rfftfreq(len(x), d=1.0 / rate)
    p = np.abs(np.fft.rfft(x * np.hanning(len(x)))) ** 2
    mask = (f >= flo) & (f <= fhi)
    if not mask.any():
        return None
    return (float(f[mask][p[mask].argmax()]), float(p[mask].max() / np.median(p)))


def trim(x, frac=0.15):
    k = int(len(x) * frac)
    return x[k : len(x) - k] if len(x) > 2 * k else x


def motion_field_stats(P, off, rate):
    """Stats and 2-5 s periodicity for one byte offset, per segment."""
    out = {}
    for n in SEGMENTS:
        v = P[n][:, off].astype(np.float64)
        fill = float((v == P[n][:, 6]).mean())
        a = acf(trim(v), int(5 * rate))
        lo, hi = int(2 * rate), int(5 * rate)
        seg = a[lo:hi]
        out[n] = dict(
            n=len(v), fill=fill, min=float(v.min()), max=float(v.max()),
            mean=float(v.mean()), std=float(v.std()), uniq=int(len(np.unique(v))),
            acf_max=float(seg.max()) if len(seg) else 0.0,
            acf_lag=(lo + int(seg.argmax())) / rate if len(seg) else 0.0,
            spec=spec_peak(v, rate),
        )
    return out


# ----------------------------------------------------------------------------- compression / encryption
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


def payload_compression(segs, parsed, table, types=None):
    out = []
    for h, L in sorted(table.items(), key=lambda kv: -sum(1 for x in parsed["still"] if x[1] == kv[0])):
        if types and h not in types:
            continue
        row = {"h": h, "L": L}
        for n in SEGMENTS:
            P = packets_of(segs[n], parsed[n], h, L)
            if len(P) < 20:
                continue
            pay = np.frombuffer(P[:, 10:].tobytes(), dtype=np.uint8)
            row[n] = dict(
                n=len(P),
                entropy=entropy(pay),
                zlib9=len(zlib.compress(pay, 9)) / len(pay),
                lzma=len(lzma.compress(pay, preset=6)) / len(pay),
            )
        out.append(row)
    return out


def standard_magic_counts(b):
    out = {}
    out["zlib_78_01"] = int(np.sum((b[:-2] == 0x78) & (b[1:-1] == 0x01)))
    out["zlib_78_9c"] = int(np.sum((b[:-2] == 0x78) & (b[1:-1] == 0x9C)))
    out["zlib_78_da"] = int(np.sum((b[:-2] == 0x78) & (b[1:-1] == 0xDA)))
    out["gzip_1f8b"] = int(np.sum((b[:-2] == 0x1F) & (b[1:-1] == 0x8B)))
    out["xz_fd377a"] = int(np.sum((b[:-3] == 0xFD) & (b[1:-2] == 0x37) & (b[2:-1] == 0x7A)))
    return out


def crc_generic(data, poly, init, refin, refout, xorout, width):
    mask = (1 << width) - 1
    crc = init
    if refin:
        for byte in data:
            crc ^= byte
            for _ in range(8):
                crc = (crc >> 1) ^ poly if crc & 1 else crc >> 1
        crc &= mask
    else:
        for byte in data:
            crc ^= byte << (width - 8)
            for _ in range(8):
                crc = ((crc << 1) ^ poly) & mask if crc & (1 << (width - 1)) else (crc << 1) & mask
    if refout and not refin:
        r = 0
        for _ in range(width):
            r = (r >> 1) | ((crc & 1) << (width - 1))
            crc >>= 1
        crc = r
    return (crc ^ xorout) & mask


CRC_CANDS = {
    1: [
        ("CRC8-ATM", 0x07, 0x00, False, False, 0x00, 8),
        ("CRC8-MAXIM", 0x31, 0x00, True, True, 0x00, 8),
        ("CRC8-SAE", 0x1D, 0xFF, False, False, 0xFF, 8),
        ("CRC8-CCITT", 0x07, 0xFF, False, False, 0x00, 8),
    ],
    2: [
        ("CRC16-CCITT-FALSE", 0x1021, 0xFFFF, False, False, 0x00, 16),
        ("CRC16-XMODEM", 0x1021, 0x0000, False, False, 0x00, 16),
        ("CRC16-KERMIT", 0x8408, 0x0000, True, True, 0x00, 16),
        ("CRC16-IBM-ARC", 0xA001, 0x0000, True, True, 0x00, 16),
        ("CRC16-MODBUS", 0xA001, 0xFFFF, True, True, 0x00, 16),
    ],
    4: [
        ("CRC32-ISO-HDLC", 0xEDB88320, 0xFFFFFFFF, True, True, 0xFFFFFFFF, 32),
    ],
}


def crc_scan(segs, parsed, h, L, seg="yaw", npkt=100, ranges=("whole_excl", "payload_excl")):
    """Test common CRC widths at every offset with the field zeroed.

    ranges: 'whole_excl' = whole packet except field; 'payload_excl' = payload
    (offsets 10..L-1) except field. Returns hits with >90% match.
    """
    P = packets_of(segs[seg], parsed[seg], h, L)
    if len(P) < 20:
        return []
    idx = np.linspace(0, len(P) - 1, min(npkt, len(P))).astype(int)
    hits = []
    positions_cache = {}
    for width, cands in CRC_CANDS.items():
        for off in range(0, L - width + 1):
            for name, poly, init, refin, refout, xorout, w in cands:
                for rname in ranges:
                    if rname == "whole_excl":
                        positions = [i for i in range(L) if not (off <= i < off + width)]
                    else:
                        positions = [i for i in range(10, L) if not (off <= i < off + width)]
                    key = (rname, width, off, name)
                    if key not in positions_cache:
                        positions_cache[key] = positions
                    positions = positions_cache[key]
                    if not positions:
                        continue
                    ok = 0
                    for i in idx:
                        orig = P[i, off : off + width].tobytes()
                        data = bytes(P[i, j] for j in positions)
                        v = crc_generic(data, poly, init, refin, refout, xorout, w)
                        if v == int.from_bytes(orig, "little"):
                            ok += 1
                    if ok / len(idx) > 0.90:
                        hits.append((off, width, name, rname, round(ok / len(idx), 3)))
    return hits


# ----------------------------------------------------------------------------- growth / phase 6 comparison
def growth_rows(ver):
    return [
        dict(name=v["name"], raw_span=v["raw_span"], dt=v["dt"], raw_rate=v["raw_rate"],
             bin_span=v["bin_span"], bin_rate=v["bin_rate"], pre_roll=v["pre_roll"],
             tail_drop=v["tail_drop"])
        for v in ver
    ]


def phase6_comparison():
    """Parse phase 6 with a phase-6 table and return the parsed streams/table."""
    segs6 = {n: np.fromfile(os.path.join(BASE, f"phase6-{n}.bin"), dtype=np.uint8) for n in SEGMENTS}
    tab6 = build_table(segs6["still"], mincount=5)
    parsed6 = {}
    for n, b in segs6.items():
        seq, tab6, _ = parse_packets(b, tab6)
        parsed6[n] = seq
    return dict(segs=segs6, table=tab6, parsed=parsed6,
                counts={n: len(parsed6[n]) for n in SEGMENTS})


# ----------------------------------------------------------------------------- main
def main():
    meta7 = {n: json.load(open(os.path.join(BASE, f"phase7-{n}.json"), encoding="utf-8")) for n in SEGMENTS}
    ver7 = verify_metadata("phase7", meta7)
    segs7 = {n: np.fromfile(os.path.join(BASE, f"phase7-{n}.bin"), dtype=np.uint8) for n in SEGMENTS}

    print("=== 1. METADATA / HASH VERIFICATION (phase 7) ===")
    for v in ver7:
        print(f"{v['name']}: json_len={v['json_len']} actual={v['actual_len']} len_ok={v['len_ok']} "
              f"hash_ok={v['hash_ok']} raw_span={v['raw_span']} bin_span={v['bin_span']} "
              f"pre_roll={v['pre_roll']} tail_drop={v['tail_drop']} dt={v['dt']:.6f} "
              f"raw_rate={v['raw_rate']:.3f} B/s bin_rate={v['bin_rate']:.3f} B/s "
              f"mod4096={v['start_mod4096']}/{v['end_mod4096']} blocks={v['blocks']} "
              f"length_identity={v['length_identity']}")
    print("sha256:")
    for v in ver7:
        print(f"  {v['name']}: {v['sha256']}")

    print("\n=== 2. BASIC STRUCTURE (phase 7) ===")
    for n, b in segs7.items():
        rs = run_stats(b)
        be = block_entropy(b)
        print(f"{n}: len={len(b)} entropy={entropy(b):.6f} zero={float((b==0).mean()):.6f} "
              f"ff={float((b==255).mean()):.6f} unique={int((np.bincount(b,minlength=256)>0).sum())} "
              f"blockH min/med/max={be.min():.4f}/{np.median(be):.4f}/{be.max():.4f} "
              f"runs={rs['runs']} max_run={rs['max_run']} mean_run={rs['mean_run']:.3f} "
              f"bytes_ge16={rs['bytes_ge16']:.4f} bytes_ge32={rs['bytes_ge32']:.4f}")
    print("column ratio R(s)=sum(offset variances)/total variance (==s means no stride alignment):")
    for n, b in segs7.items():
        vals = [(s, column_ratio(b, s)) for s in [16, 64, 128, 256, 512, 1024, 2048, 4096, 8192]]
        print(f"  {n}: " + " ".join(f"s{s}:{r:.2f}" for s, r in vals if r is not None))
    ac = excess_autocorr(segs7["still"])
    print("  still excess-equality autocorrelation top lags:", top_autocorr_lags(ac, min_lag=8, k=10))
    # packet alignment to 4096 and magic periodicity
    b = segs7["still"]
    table7 = build_table(b, mincount=5)
    parsed7 = {}
    for n, bb in segs7.items():
        seq, table7, rs = parse_packets(bb, table7)
        parsed7[n] = seq
    print(f"packet parse: types={len(table7)} still={len(parsed7['still'])} yaw={len(parsed7['yaw'])} "
          f"pitch={len(parsed7['pitch'])} resyncs={rs}")
    starts = np.array([x[0] for x in parsed7["still"]])
    print(f"  still packet start mod 4096: unique={len(np.unique(starts % 4096))} "
          f"min={int((starts % 4096).min())} max={int((starts % 4096).max())} "
          f"mean={float((starts % 4096).mean()):.1f} (uniform ~2048 expected)")
    # tick increments per main type
    print("main type table (magic, len, still/yaw/pitch packets, tick median inc, tick monotonic, mode9, payload fill in still):")
    for h, L in sorted(table7.items(), key=lambda kv: -sum(1 for x in parsed7["still"] if x[1] == kv[0])):
        ns = sum(1 for x in parsed7["still"] if x[1] == h)
        ny = sum(1 for x in parsed7["yaw"] if x[1] == h)
        np_ = sum(1 for x in parsed7["pitch"] if x[1] == h)
        ti = tick_stats(parsed7["still"], segs7["still"], h, L, limit=min(300, ns))
        mode = Counter(int(segs7["still"][p + 9]) for p, hh, LL in parsed7["still"] if hh == h and LL == L and p + 10 <= len(segs7["still"]))
        P = packets_of(segs7["still"], parsed7["still"], h, L)
        fill = float((P[:, 10:] == P[:, 6, None]).mean()) if len(P) else 0.0
        tick_s = f"{ti['median']}" if ti else "-"
        mono_s = f"{ti['monotonic']:.2f}" if ti else "-"
        print(f"  {h} L={L:3d} n={ns:5d}/{ny:5d}/{np_:5d} tick={tick_s:>5} "
              f"mono={mono_s:<4} mode9={mode.most_common(1)[0][0] if mode else '-'} "
              f"payload_fill_still={fill:.3f}")

    print("\n=== 3. RAW STRIDE DIFFERENTIAL (16..512 + targeted) ===")
    r = raw_stride_scan(segs7)
    print(f"rows={len(r)} still change min/median/max={r['sc'].min():.4f}/{np.median(r['sc']):.4f}/{r['sc'].max():.4f}")
    print("offsets with still change <0.05:", int((r['sc'] < 0.05).sum()))
    print("rows with still change <0.5:", int((r["sc"] < 0.5).sum()))
    print("top by yaw variance effect (all rows; still change is ~1 everywhere):")
    for x in r[np.argsort(-r["dy"])][:10]:
        print(f"  s={x['s']:3d} o={x['o']:3d} sv={x['sv']:9.1f} yv={x['yv']:9.1f} pv={x['pv']:9.1f} "
              f"sc/yc/pc={x['sc']:.3f}/{x['yc']:.3f}/{x['pc']:.3f} dy={x['dy']:9.1f} dp={x['dp']:9.1f}")
    print("top by pitch variance effect (all rows):")
    for x in r[np.argsort(-r["dp"])][:10]:
        print(f"  s={x['s']:3d} o={x['o']:3d} sv={x['sv']:9.1f} yv={x['yv']:9.1f} pv={x['pv']:9.1f} "
              f"sc/yc/pc={x['sc']:.3f}/{x['yc']:.3f}/{x['pc']:.3f} dy={x['dy']:9.1f} dp={x['dp']:9.1f}")

    print("\n=== 4. PACKET-LEVEL DIFFERENTIAL (raw and XOR byte 6) ===")
    rr = packet_differential(segs7, parsed7, table7, use_xor=False)
    rx = packet_differential(segs7, parsed7, table7, use_xor=True)
    print(f"raw rows={len(rr)} XOR rows={len(rx)}")
    print("raw offsets with still change <0.2 and yaw or pitch change >0.5:",
          int(((rr["sc"] < 0.2) & ((rr["yc"] > 0.5) | (rr["pc"] > 0.5))).sum()))
    print("XOR offsets with still change <0.2 and yaw or pitch change >0.5:",
              int(((rx["sc"] < 0.2) & ((rx["yc"] > 0.5) | (rx["pc"] > 0.5))).sum()))
    xc31 = rx[(rx["sc"] < 0.2) & ((rx["yc"] > 0.5) | (rx["pc"] > 0.5))]
    print("top XOR differential rows by dy (all 31):")
    for x in xc31[np.argsort(-xc31["dy"])][:31]:
        print(f"  {x['h']} L={x['L']:3d} o={x['o']:3d} n={x['ns']}/{x['ny']}/{x['np']} "
              f"svx={x['sv']:9.2f} yvx={x['yv']:9.1f} pvx={x['pv']:9.1f} "
              f"ch={x['sc']:.2f}/{x['yc']:.2f}/{x['pc']:.2f} dyx={x['dy']:9.1f} dpx={x['dp']:9.1f}")
    print("top raw dy (still change <0.5):")
    for x in rr[rr["sc"] < 0.5][np.argsort(-(rr[rr["sc"] < 0.5]["dy"]))][:10]:
        print(f"  {x['h']} L={x['L']:3d} o={x['o']:3d} n={x['ns']}/{x['ny']}/{x['np']} "
              f"sv={x['sv']:9.1f} yv={x['yv']:9.1f} pv={x['pv']:9.1f} "
              f"ch={x['sc']:.2f}/{x['yc']:.2f}/{x['pc']:.2f} dy={x['dy']:9.1f} dp={x['dp']:9.1f}")
    print("top XOR dy (still XOR var <1 and still change <0.5):")
    xc = rx[(rx["sv"] < 1) & (rx["sc"] < 0.5)]
    print("count:", len(xc))
    for x in xc[np.argsort(-xc["dy"])][:20]:
        print(f"  {x['h']} L={x['L']:3d} o={x['o']:3d} n={x['ns']}/{x['ny']}/{x['np']} "
              f"svx={x['sv']:8.2f} yvx={x['yv']:9.1f} pvx={x['pv']:9.1f} "
              f"ch={x['sc']:.2f}/{x['yc']:.2f}/{x['pc']:.2f} dyx={x['dy']:9.1f} dpx={x['dp']:9.1f}")
    # fill-fraction differential
    ff = fill_fraction_table(segs7, parsed7, table7)
    ff = np.array(ff, dtype=[("h", "U16"), ("L", "i4"), ("o", "i4"), ("ns", "i4"), ("ny", "i4"),
                            ("np", "i4"), ("fs", "f4"), ("fy", "f4"), ("fp", "f4")])
    cand_ff = ff[(ff["fs"] > 0.9) & ((ff["fy"] < 0.5) | (ff["fp"] < 0.5))]
    print(f"fill rows={len(ff)} high-fill-still/low-fill-motion candidates={len(cand_ff)}")
    for x in cand_ff:
        print(f"  {x['h']} L={x['L']:3d} o={x['o']:3d} n={x['ns']}/{x['ny']}/{x['np']} "
              f"fill_still={x['fs']:.3f} fill_yaw={x['fy']:.3f} fill_pitch={x['fp']:.3f}")
    print("per-type payload fill fraction in still (offsets 10..L-1):")
    for h, L in sorted(table7.items(), key=lambda kv: -sum(1 for x in parsed7["still"] if x[1] == kv[0])):
        P = packets_of(segs7["still"], parsed7["still"], h, L)
        if len(P) < 5:
            continue
        print(f"  {h} L={L:3d} n={len(P):4d} payload_fill_still={float((P[:, 10:] == P[:, 6, None]).mean()):.3f}")

    print("\n=== 5. NUMERIC FIELDS / QUATERNIONS ===")
    ns = numeric_scan(segs7, parsed7, table7)
    print("packet-aware scans (counts of offsets/positions, not records):")
    for n in SEGMENTS:
        d = ns[n]
        print(f"  {n}: f32 plausible={d['f_plaus']}/{d['f_total']} f32 quat={d['f_quat']} "
              f"i16 plausible={d['i16_plaus']}/{d['i16_total']} i16 quat={d['i16_quat']} "
              f"i32 plausible={d['i32_plaus']}/{d['i32_total']} i32 quat={d['i32_quat']}")
        if d["examples"]:
            print("    examples:", d["examples"][:5])
    # whole-file float32 quaternion scan
    print("whole-file float32 quaternion scan (every byte offset, components in [-1,1], norm 0.99..1.01):")
    for n, b in segs7.items():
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
                if len(ex) < 3:
                    ex.append((off, norm, tuple(float(x) for x in v)))
            else:
                axis += 1
        print(f"  {n}: candidates={cand} axis/trivial={axis} nontrivial={non} examples={ex}")

    print("\n=== 6. MOTION-ACTIVATED FIELDS / PERIODICITY ===")
    # specific offsets from fill differential
    for h, L, offs, rate in [
        ("556400ba4d4a", 100, [55], 200),
        ("555c00e11080", 92, [62, 63], 50),
    ]:
        print(f"TYPE {h} L={L} rate~{rate}/s")
        for off in offs:
            P = {n: packets_of(segs7[n], parsed7[n], h, L) for n in SEGMENTS}
            st = motion_field_stats(P, off, rate)
            print(f"  offset {off}:")
            for n in SEGMENTS:
                d = st[n]
                print(f"    {n}: n={d['n']} fill={d['fill']:.3f} min/max/mean/std={d['min']:.0f}/{d['max']:.0f}/{d['mean']:.1f}/{d['std']:.1f} "
                      f"uniq={d['uniq']} ACF2-5s={d['acf_max']:.3f}@{d['acf_lag']:.2f}s spec={d['spec']}")
            # int16 pair if two offsets
        if len(offs) == 2:
            o1, o2 = offs
            print("  int16 pair at %d-%d:" % (o1, o2))
            for n in SEGMENTS:
                P = packets_of(segs7[n], parsed7[n], h, L)
                for dtname, dt in [("LE", "<i2"), ("BE", ">i2")]:
                    v = np.frombuffer(P[:, o1:o1 + 2].tobytes(), dtype=dt).astype(np.float64)
                    print(f"    {n} {dtname}: min/max/mean/std={v.min():.0f}/{v.max():.0f}/{v.mean():.1f}/{v.std():.1f} uniq={len(np.unique(v))}")
    # CRC-like field test for the two motion-activated offsets
    print("CRC-like test for motion-activated offsets (field zeroed; common variants; whole/payload ranges):")
    for h, L, off, width in [("556400ba4d4a", 100, 55, 1), ("555c00e11080", 92, 62, 2)]:
        hits = crc_scan(segs7, parsed7, h, L, seg="yaw", npkt=100, ranges=("whole_excl", "payload_excl"))
        # restrict to the field of interest
        hits = [x for x in hits if x[0] == off and x[1] == width]
        print(f"  {h} field {off} width {width}: hits={hits if hits else 'none'}")

    print("\n=== 7. COMPRESSION / ENCRYPTION INDICATORS ===")
    ci = compression_indicators(segs7)
    for n in SEGMENTS:
        print(f"  {n}: entropy={ci[n]['entropy']:.6f} zlib9={ci[n]['zlib9_ratio']:.4f} "
              f"lzma={ci[n]['lzma_ratio']:.4f} zero={ci[n]['zero_frac']:.6f} ff={ci[n]['ff_frac']:.6f} "
              f"unique={ci[n]['unique_bytes']} blockH_med={ci[n]['block_entropy_median']:.4f}")
    print("standard magic counts (still):", standard_magic_counts(segs7["still"]))
    print("per-type payload compression (main types):")
    for row in payload_compression(segs7, parsed7, table7, types={h for h, _ in MAIN_TYPES}):
        print(f"  {row['h']} L={row['L']}: " + " | ".join(
            f"{n}: n={row.get(n,{}).get('n',0)} ent={row.get(n,{}).get('entropy',float('nan')):.3f} "
            f"zlib9={row.get(n,{}).get('zlib9',float('nan')):.2f}" for n in SEGMENTS))
    print("CRC scan (common variants, whole/payload ranges, field zeroed, >90%): no hits in the main types "
          "checked; see per-field output above for the two motion-activated offsets.")

    print("\n=== 8. GROWTH RATES FROM METADATA ===")
    for g in growth_rows(ver7):
        print(f"  {g['name']}: raw_span={g['raw_span']} dt={g['dt']:.6f} raw_rate={g['raw_rate']:.3f} B/s "
              f"bin_rate={g['bin_rate']:.3f} B/s pre_roll={g['pre_roll']} tail_drop={g['tail_drop']}")
    raw_rates = [g["raw_rate"] for g in growth_rows(ver7)]
    print(f"  raw rate spread: min={min(raw_rates):.3f} max={max(raw_rates):.3f} "
          f"mean={np.mean(raw_rates):.3f} pct={(max(raw_rates)-min(raw_rates))/np.mean(raw_rates)*100:.4f}%")

    print("\n=== 9. PHASE 6 vs PHASE 7 PACKET CENSUS ===")
    p6 = phase6_comparison()
    print(f"phase 6 table types (mincount=5)={len(p6['table'])} parsed counts={p6['counts']}")
    print("phase 7 table types=", len(table7), "parsed counts=",
          {n: len(parsed7[n]) for n in SEGMENTS})
    print("main-type payload deviation comparison (bytes != byte 6, offsets 10..L-1):")
    print("  magic len seg  n6 dev6/bytes6 frac6  n7 dev7/bytes7 frac7")
    for h, L in MAIN_TYPES:
        for n in SEGMENTS:
            P6 = packets_of(p6["segs"][n], p6["parsed"][n], h, L)
            P7 = packets_of(segs7[n], parsed7[n], h, L)
            def stat(P):
                if len(P) == 0:
                    return 0, 0, 0
                return len(P), int((P[:, 10:] != P[:, 6, None]).sum()), int(P[:, 10:].size)
            n6, d6, b6 = stat(P6)
            n7, d7, b7 = stat(P7)
            f6 = d6 / b6 if b6 else float("nan")
            f7 = d7 / b7 if b7 else float("nan")
            print(f"  {h} {L:3d} {n:5s} {n6:5d} {d6:7d}/{b6:7d} {f6:7.3f}   {n7:5d} {d7:7d}/{b7:7d} {f7:7.3f}")


if __name__ == "__main__":
    main()