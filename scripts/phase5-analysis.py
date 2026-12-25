#!/usr/bin/env python3
"""Phase 5 structural analysis of the GFLY tail capture.

Usage: python3 phase5-analysis.py [capture.bin]

Reads the host-side capture only (never the device). Implements tasks 5a-5g
from the phase-5 task list. A layout is reported only when its acceptance
criteria are met; otherwise the section says so explicitly. No layout is
invented and no number is produced from bytes that were not read.

Acceptance criteria (fixed before any result is interpreted):
  5c quaternion layout: at one constant (stride, offset), >= 90% of records
     have four float32 components all in [-1,1] and a Euclidean norm in
     [0.99, 1.01], validated on the full capture.
  5d timestamp field: uint32/uint64 series at one constant (stride, offset)
     that is non-decreasing for >= 99.9% of consecutive pairs and has a
     distinct-value fraction > 0.5.
  5b six-byte frame: occurrences of 0xFF + int16 + int16 + uint8 whose two
     int16 values are within +/-4000 and whose mode byte is <= 7, whose
     offsets are consistent with one constant stride (>= 90% of occurrences
     fitting the best residue), and which recur at that stride across the
     whole capture.
"""

import hashlib
import math
import sys

import numpy as np

STRIDE_MIN = 16
STRIDE_MAX = 512
SCREEN_RECORDS = 1024           # records used to screen a candidate
TARGETED_STRIDES = (6, 11, 13, 22, 26, 39, 52, 78, 104, 156)
PLAU_BITS = 4000               # |int16| <= this counts as a plausible angle
MODE_MAX = 7
NORM_LO, NORM_HI = 0.99, 1.01
COMP_LO, COMP_HI = -1.0, 1.0
RANDOM_BYTE_SCORE = 1 - 170.6667 / 255.0
GROWTH_BPS = 52372.6           # from the 7-sample growth poll


def load(path):
    with open(path, "rb") as fh:
        return fh.read()


def section(title):
    print()
    print("=" * 78)
    print(title)
    print("=" * 78)


def fview(data, s, o, m):
    """(m,4) little-endian float32 view, row stride s, offset o (any alignment)."""
    return np.ndarray(shape=(m, 4), dtype="<f4", buffer=data, offset=o, strides=(s, 4))


def ivew(data, dtype, s, o, m):
    """(m,) integer view, row stride s, offset o (any alignment)."""
    return np.ndarray(shape=(m,), dtype=dtype, buffer=data, offset=o, strides=(s,))


def byte_scores(b, strides):
    """5a byte statistic: 1 - mean|b[i]-b[i+s]|/255 on a strided subsample."""
    out = []
    n = len(b)
    for s in strides:
        idx = np.arange(0, n - s, 7)
        d = np.abs(b[idx].astype(np.int16) - b[idx + s].astype(np.int16))
        out.append((1.0 - float(d.mean()) / 255.0, s))
    return out


def word_scores(data, strides):
    """5a word statistic: fraction of equal 32-bit words at distance s/4."""
    n = len(data) // 4
    w = np.frombuffer(data, dtype="<u4", count=n)
    out = []
    for s in strides:
        if s % 4:
            continue
        k = s // 4
        if k >= n:
            continue
        out.append((float((w[:-k] == w[k:]).mean()), s))
    return out


def marker_alignment(b, strides):
    ff = np.flatnonzero(b == 0xFF)
    total = int(ff.size)
    if total == 0:
        return [], 0
    rows = []
    for s in strides:
        counts = np.bincount(ff % s, minlength=s)
        exp = total / s
        k = int(np.argmax(counts))
        var = exp * (1.0 - 1.0 / s)
        z = (int(counts[k]) - exp) / math.sqrt(var) if var > 0 else 0.0
        rows.append((float(z), s, k, int(counts[k]), exp))
    rows.sort(reverse=True)
    return rows, total


def six_byte_frames(data, b):
    starts = np.flatnonzero(b[:-6] == 0xFF)
    if starts.size == 0:
        return starts, np.array([], dtype=np.int32), np.array([], dtype=np.int32), np.array([], dtype=np.int32)
    yaw = np.array([int.from_bytes(data[o + 1:o + 3], "little", signed=True) for o in starts], dtype=np.int32)
    pitch = np.array([int.from_bytes(data[o + 3:o + 5], "little", signed=True) for o in starts], dtype=np.int32)
    mode = np.array([data[o + 5] for o in starts], dtype=np.int32)
    return starts, yaw, pitch, mode


def frame_stride_fit(starts):
    if starts.size < 8:
        return None
    best = None
    for s in range(STRIDE_MIN, STRIDE_MAX + 1):
        counts = np.bincount(starts % s, minlength=s)
        k = int(np.argmax(counts))
        cover = float(counts[k]) / float(starts.size)
        if best is None or cover > best[0]:
            best = (cover, s, k, int(counts[k]))
    diffs = np.diff(starts)
    if diffs.size:
        vals, cnts = np.unique(diffs, return_counts=True)
        step = int(vals[int(np.argmax(cnts))])
        step_cov = float(cnts.max()) / float(diffs.size)
    else:
        step, step_cov = 0, 0.0
    return {"best_cover": best[0], "stride": best[1], "residue": best[2], "count": best[3],
            "mode_step": step, "step_coverage": step_cov}


def float_screen(data, strides, offsets_for, sample=SCREEN_RECORDS):
    """All (stride, offset) candidates with their valid fraction."""
    n = len(data)
    out = []
    for s in strides:
        m = min(sample, n // s)
        if m < 64:
            continue
        for o in offsets_for(s):
            if o + 16 > n:
                continue
            try:
                f = fview(data, s, o, m)
            except Exception:
                continue
            finite = np.all(np.isfinite(f), axis=1)
            clean = np.where(np.isfinite(f), f, 0.0).astype(np.float64)
            in_range = np.all((f >= COMP_LO) & (f <= COMP_HI), axis=1) & finite
            norms = np.sqrt((clean ** 2).sum(axis=1))
            ok = in_range & (norms >= NORM_LO) & (norms <= NORM_HI)
            out.append((float(ok.mean()), s, o, int(ok.sum())))
    out.sort(reverse=True)
    return out


def aligned_offsets(s):
    return range(0, s - 3, 4)


def aligned_offsets_i(s, itemsize):
    return range(0, s - itemsize + 1, itemsize)


def int_offsets(s, itemsize):
    return range(0, s - itemsize + 1)


def all_offsets(s):
    return range(0, s - 3)


def float_full(data, s, o):
    n = len(data)
    m = (n - o) // s
    if m < 64:
        return None
    f = fview(data, s, o, m)
    finite = np.all(np.isfinite(f), axis=1)
    clean = np.where(np.isfinite(f), f, 0.0).astype(np.float64)
    in_range = np.all((f >= COMP_LO) & (f <= COMP_HI), axis=1) & finite
    norms = np.sqrt((clean ** 2).sum(axis=1))
    ok = in_range & (norms >= NORM_LO) & (norms <= NORM_HI)
    return {"stride": s, "offset": o, "records": m, "valid": int(ok.sum()),
            "fraction": float(ok.mean()),
            "norm_min": float(norms[ok].min()) if ok.any() else None,
            "norm_median": float(np.median(norms[ok])) if ok.any() else None,
            "norm_max": float(norms[ok].max()) if ok.any() else None,
            "components_in_range_fraction": float(in_range.mean())}


def int_screen(data, dtype, strides, offsets_for, sample=SCREEN_RECORDS):
    n = len(data)
    out = []
    for s in strides:
        m = min(sample, n // s)
        if m < 64:
            continue
        for o in offsets_for(s, np.dtype(dtype).itemsize):
            if o + np.dtype(dtype).itemsize > n:
                continue
            try:
                v = ivew(data, dtype, s, o, m).astype(np.int64)
            except Exception:
                continue
            if v.size < 64:
                continue
            inc = np.diff(v)
            out.append((float((inc >= 0).mean()), float(np.unique(v).size / v.size),
                        s, o, int(v[0]), int(v[-1])))
    out.sort(reverse=True)
    return out


def int_offsets(s, itemsize):
    return range(0, s - itemsize + 1)


def int_full(data, dtype, s, o):
    n = len(data)
    itemsize = np.dtype(dtype).itemsize
    m = (n - o) // s
    if m < 64:
        return None
    v = ivew(data, dtype, s, o, m).astype(np.int64)
    inc = np.diff(v)
    return {"stride": s, "offset": o, "type": dtype, "values": m,
            "non_decreasing_fraction": float((inc >= 0).mean()),
            "distinct_fraction": float(np.unique(v).size / v.size),
            "first": int(v[0]), "last": int(v[-1]),
            "min": int(v.min()), "max": int(v.max()),
            "delta_first_last": int(v[-1] - v[0])}


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "phase5-gfly-tail.bin"
    data = load(path)
    b = np.frombuffer(data, dtype=np.uint8)
    n = len(data)
    print(f"capture: {path}")
    print(f"bytes: {n}")
    print(f"sha256: {hashlib.sha256(data).hexdigest()}")
    print(f"0x00 bytes: {int((b == 0).sum())}  0xFF bytes: {int((b == 0xFF).sum())}")

    strides = list(range(STRIDE_MIN, STRIDE_MAX + 1))

    # ---------------- 5a ----------------
    section("5a. Repeated fixed-stride structure (autocorrelation / repeated words)")
    base = {s: sc for sc, s in byte_scores(b, [1, 2, 3, 4, 8, 16])}
    print("Byte-equality score baseline (1 - mean|b[i]-b[i+s]|/255):")
    for s in (1, 2, 3, 4, 8, 16):
        print(f"  s={s:<4d} score={base.get(s, float('nan')):.4f}")
    print(f"  random-byte expectation ~{RANDOM_BYTE_SCORE:.4f} (NOT the baseline for this file)")
    print("Top 10 strides by byte score, with delta vs the s=1 baseline:")
    for sc, s in sorted(byte_scores(b, strides), reverse=True)[:10]:
        print(f"  s={s:<4d} score={sc:.4f}  delta_vs_s1={sc - base[1]:+.4f}")
    print("Interpretation: the s=1 baseline is high for this file (many repeated byte")
    print("values such as 0x3f/0x43/0xea), so a stride only matters if it EXCEEDS s=1.")

    words = sorted(word_scores(data, strides), reverse=True)[:10]
    print("\nTop 10 strides by 32-bit-word equality (s multiple of 4 only):")
    for eq, s in words:
        print(f"  s={s:<4d} word_equal_fraction={eq:.6f}")
    print("  (random data would give ~2.3e-10; a constant 4-byte field in a record")
    print("   would give a high fraction at the record stride)")
    print("\nPer-offset 32-bit-word equality for the top word-equality strides (isolates")
    print("one constant field at one offset inside the candidate stride):")
    w = np.frombuffer(data, dtype="<u4", count=n // 4)
    for s in (16, 20, 24, 28, 32, 40):
        if s % 4:
            continue
        k = s // 4
        if k >= w.size:
            continue
        fracs = []
        for o in range(0, s - 3, 4):
            seg = w[o // 4:]
            if seg.size <= k:
                continue
            fracs.append(float((seg[:-k] == seg[k:]).mean()))
        print(f"  s={s:<3d} " + " ".join(f"o{o}={f:.3f}" for o, f in zip(range(0, s - 3, 4), fracs)))

    # ---------------- 5b ----------------
    section("5b. 0xFF alignment modulo small strides and the 6-byte frame")
    rows, total_ff = marker_alignment(b, strides)
    print(f"0xFF bytes in capture: {total_ff} ({100.0 * total_ff / n:.3f}% of the file)")
    print("Top 10 (stride, residue) excess-over-uniform z-scores:")
    for z, s, r, c, exp in rows[:10]:
        print(f"  s={s:<4d} r={r:<4d} count={c:<7d} expected={exp:9.1f} z={z:+7.2f}")
    starts, yaw, pitch, mode = six_byte_frames(data, b)
    print(f"\n0xFF-led 6-byte windows: {starts.size}")
    plausible = (np.abs(yaw) <= PLAU_BITS) & (np.abs(pitch) <= PLAU_BITS) & (mode <= MODE_MAX)
    print(f"  with |yaw|<={PLAU_BITS}, |pitch|<={PLAU_BITS}, mode<={MODE_MAX}: {int(plausible.sum())}")
    if starts.size:
        fit = frame_stride_fit(starts)
        print("  0xFF-led offset set vs one constant stride:")
        print(f"    best residue coverage: {fit['best_cover']:.3f} at stride {fit['stride']}, residue {fit['residue']}")
        print(f"    most successive-offset step: {fit['mode_step']} (coverage {fit['step_coverage']:.3f})")
        print("  (A real six-byte frame stream would show coverage near 1.0 at stride 6)")
    for s in (6, 12, 24):
        counts = np.bincount(starts % s, minlength=s)
        k = int(np.argmax(counts))
        print(f"  stride {s:<3d}: best residue {k:<3d} covers {counts[k]}/{starts.size} "
              f"({counts[k]/max(starts.size,1):.3f})")

    # ---------------- 5c ----------------
    section("5c. Aligned float32 components with norm ~ 1 at a repeated stride")
    screen = float_screen(data, strides, aligned_offsets)
    targeted = float_screen(data, TARGETED_STRIDES, all_offsets)
    print(f"Aligned candidates (s multiple of 4, offsets 0..s-4 step 4) screened: {len(screen)}; "
          f"with >= 0.50 valid: {sum(1 for x in screen if x[0] >= 0.50)}")
    print("Top 10 by valid fraction (the best is the strongest evidence either way):")
    for frac, s, o, cnt in screen[:10]:
        print(f"  s={s:<4d} o={o:<4d} valid={cnt:<6d} frac={frac:.4f}")
    print(f"Targeted-stride candidates (6, 11, 13, 22, 26, 39, 52, 78, 104, 156, "
          f"all offsets) screened: {len(targeted)}; with >= 0.50 valid: "
          f"{sum(1 for x in targeted if x[0] >= 0.50)}")
    print("Top 10 by valid fraction:")
    for frac, s, o, cnt in targeted[:10]:
        print(f"  s={s:<4d} o={o:<4d} valid={cnt:<6d} frac={frac:.4f}")
    q_full = None
    for frac, s, o, _ in (sorted(screen + targeted, reverse=True)[:8]):
        full = float_full(data, s, o)
        if full and (q_full is None or full["fraction"] > q_full["fraction"]):
            q_full = full
    if q_full:
        print("  Full-capture validation of the best screened candidate:")
        print(f"    stride={q_full['stride']} offset={q_full['offset']} "
              f"records={q_full['records']} valid={q_full['valid']} "
              f"fraction={q_full['fraction']:.4f}")
        print(f"    norm min/median/max = {q_full['norm_min']:.6f} / "
              f"{q_full['norm_median']:.6f} / {q_full['norm_max']:.6f}")
        print(f"    components-in-range fraction = {q_full['components_in_range_fraction']:.4f}")
        ok = q_full["fraction"] >= 0.90
        print(f"    ACCEPTANCE (>=0.90 and norm within [{NORM_LO}, {NORM_HI}]): "
              f"{'PASS' if ok else 'FAIL'}")
    else:
        print("  No candidate reached 50% validity on the screen, so no full validation ran.")
        print("  ACCEPTANCE: not met -> no quaternion layout claimed.")

    # ---------------- 5d ----------------
    section("5d. Timestamp-like integer fields at a repeated stride")
    for dtype in ("<u4", "<u8"):
        screen = int_screen(data, dtype, strides, aligned_offsets_i)
        targeted = int_screen(data, dtype, TARGETED_STRIDES, int_offsets)
        print(f"\n{dtype}: aligned candidates {len(screen)}, targeted-stride candidates "
              f"{len(targeted)} (all screened on a {SCREEN_RECORDS}-value window)")
        print("Top 10 by non-decreasing fraction; the pass mark is >=0.999 non-decreasing "
              "and distinct>0.5:")
        for nd, df, s, o, first, last in (sorted(screen + targeted, reverse=True)[:10]):
            print(f"  s={s:<4d} o={o:<4d} non_dec={nd:.4f} distinct={df:.4f} "
                  f"first={first} last={last}")
        t_full = None
        for nd, df, s, o, _, _ in (sorted(screen + targeted, reverse=True)[:5]):
            full = int_full(data, dtype, s, o)
            if full and (t_full is None or full["non_decreasing_fraction"] > t_full["non_decreasing_fraction"]):
                t_full = full
        if t_full:
            print(f"  full: stride={t_full['stride']} offset={t_full['offset']} "
                  f"values={t_full['values']} non_dec={t_full['non_decreasing_fraction']:.6f} "
                  f"distinct={t_full['distinct_fraction']:.4f} first={t_full['first']} "
                  f"last={t_full['last']} delta={t_full['delta_first_last']}")
            ok = (t_full["non_decreasing_fraction"] >= 0.999
                  and t_full["distinct_fraction"] > 0.5)
            print(f"  ACCEPTANCE (>=0.999 non-decreasing and distinct>0.5): "
                  f"{'PASS' if ok else 'FAIL'}")
        else:
            print("  ACCEPTANCE: no candidate met the screen -> no timestamp field claimed.")

    # ---------------- 5e ----------------
    section("5e. Stationary variation of the best orientation values (only if 5c passed)")
    if q_full and q_full["fraction"] >= 0.90:
        f = fview(data, q_full["stride"], q_full["offset"], q_full["records"])
        for i in range(4):
            col = f[:, i]
            d = np.abs(np.diff(col))
            print(f"  component {i}: mean={col.mean():.6f} std={col.std():.6f} "
                  f"min={col.min():.6f} max={col.max():.6f} "
                  f"zero_fraction={float((col == 0).mean()):.4f} "
                  f"max_abs_adjacent_delta={float(d.max()) if d.size else 0.0:.6f}")
        print("  These are values inside the captured window only. The host did not move")
        print("  the goggles, but this phase cannot assert that the subject itself was")
        print("  still, so this is not a stationary baseline in the strict sense.")
    else:
        print("  No validated quaternion layout, so no orientation statistics are reported.")

    # ---------------- 5f ----------------
    section("5f. Records/second inside the capture, with arithmetic")
    print("Inputs:")
    print("  capture bytes              : 1,048,576")
    print("  growth poll (7 samples)    : 20,341,191 -> 21,654,339 bytes over 25.0737 s")
    print("  implied mean growth        : 1,313,148 / 25.0737 = 52,372.6 B/s")
    print("  capture-window growth      : 22,316,251 -> 22,347,651 over 0.3279 s = 95,730 B/s (bursty)")
    span_by_growth = n / GROWTH_BPS
    print("\n  Time span of the capture implied by the mean growth rate:")
    print(f"    1,048,576 / 52,372.6 = {span_by_growth:.3f} s")
    if q_full and q_full["fraction"] >= 0.90:
        recs = q_full["valid"]
        print(f"\n  With the best 5c layout (stride {q_full['stride']}, offset {q_full['offset']}):")
        print(f"    complete records in capture: {recs} (of {q_full['records']} aligned slots)")
        print(f"    records/s = {recs} / {span_by_growth:.3f} s = {recs / span_by_growth:.2f} records/s")
        print(f"    cross-check: records/s x stride = "
              f"{recs / span_by_growth * q_full['stride']:.0f} B/s "
              f"vs measured {GROWTH_BPS:.0f} B/s")
    else:
        print("\n  No validated layout, so records/s cannot be computed from a record count.")
        print(f"  Bytes/s only: {GROWTH_BPS:.1f} B/s (growth poll).")
    print("\n  Scaling table (arithmetic only, NOT a claimed layout): records/s implied by")
    print("  the measured 52,372.6 B/s if each record were N bytes:")
    for size in (16, 26, 32, 64, 128, 256, 260, 512):
        print(f"    {size:>4} B/record -> {GROWTH_BPS / size:9.1f} records/s")
    print("  For comparison, 199.28 records/s at 26 B would be 5,181.3 B/s, about 10x")
    print("  less than the observed growth. The file therefore either carries more than")
    print("  one stream, uses a larger record, or writes at a higher pose rate than the")
    print("  phase-2 figure; the capture alone cannot distinguish these without a layout.")
    print("\n  Comparison with phase 2:")
    print("    199.28 records/s inside GFLY (2,013 records / 10.101 s) -- internal, device timestamps")
    print("    12.88 fresh poses/s PC-visible (175.79 reads/s of the last 1,024 bytes, median 76.5 ms)")
    print("    A figure computed here is a capture-internal rate at the host file-growth")
    print("    timescale; it is not the same measurement as either phase-2 number unless the")
    print("    layout and the time base are shown to match.")

    # ---------------- 5g ----------------
    section("5g. Fraction of the tail explained by the best layout")
    if q_full and q_full["fraction"] >= 0.90:
        used = q_full["valid"] * q_full["stride"]
        print(f"  bytes in complete validated records : {used} / {n} "
              f"({100.0 * used / n:.2f}%)")
        print(f"  remaining bytes                     : {n - used} "
              f"({100.0 * (n - used) / n:.2f}%)")
        print("  The remainder is not classified: it may be a header, a trailer, a partial")
        print("  final record, an index/side table, or unstructured data. This capture is a")
        print("  tail, so a partial leading record is expected and is not by itself evidence")
        print("  of a header.")
    else:
        print("  No validated layout, so no explained fraction is claimed; 0.00% is not")
        print("  asserted either, because no record model was established.")


if __name__ == "__main__":
    main()