# Phase 6 — Differential analysis for pose/orientation data

## Summary

**Question:** do the three ~1.05 MB appended-range captures (`phase6-still.bin`, `phase6-yaw.bin`, `phase6-pitch.bin`) contain a parsable pose/orientation stream, and if so where (stride/offset/encoding), at what record rate?

**Answer:** no validated pose/orientation stream was found. The captures are genuine, hash-matching 4096-aligned slices, but the raw byte stream is **not** a fixed-stride record layout: across strides 16–512 and every offset, the still change rate is ≥ 0.5598 (median 0.9959), and zero offsets have a still change rate below 0.05. The stream is instead a **multiplexed, multi-rate packet log**: 34 six-byte type magics, fixed per-type lengths (16–192 bytes), 14,457 / 14,401 / 14,457 packets for still / yaw / pitch, zero resyncs, and a global little-endian u16 tick at packet offsets 7–8 that increments by 75 / 150 / 300 / 1500 / 3000 / 7500 / 15000 per packet — consistent with a ~15,000 ticks/s time base and packet intervals of 5 ms, 10 ms, 20 ms, 100 ms, 200 ms, 500 ms, and 1 s. A mode/flags byte at offset 9 is 204 or 205 by type; byte 6 is a per-packet value/base.

The payloads are largely a repeated base/fill byte with a few fixed data offsets. That encoding is real but not decoded: int16 interpretations at the identified offsets have standard deviations of ~5.6k–21.8k and ranges spanning the full int16 range, which is not plausible for angles, quaternions, or gyro rates. The whole-file float32 quaternion scan finds 29 / 76 / 43 norm-~1 candidates with components in [-1, 1] for still / yaw / pitch, **all axis-aligned/trivial** (only one component >0.1); the packet-aware 4-byte scan finds 0 valid quaternions with ≥2 components >0.1. There is therefore no continuous orientation, no validated quaternion, and no field with a static still baseline plus a 2–5 s motion oscillation.

The data is strongly redundant (entropy 7.64–7.66 bits/byte, zlib-9 ratio 0.260, LZMA-6 ratio 0.185–0.187), so encryption is unlikely; the structure points to a multiplexed log with custom/compressed or CRC-protected payloads. The exact payload encoding, channel semantics, and whether any channel is orientation remain unknown. A negative result is the correct conclusion for this phase.

**Demonstrated facts:** sizes/hashes vs per-segment JSON, entropy/zero/run/block statistics, R(s) ≈ s (no stride alignment), packet types/lengths/tick/mode, raw-stride and packet-level differential numbers, quaternion candidates and their axis-aligned nature, compression ratios, and growth rates.

**Inferences:** the stream is a multiplexed multi-rate log; payloads are encoded/compressed/CRC-protected rather than raw fixed-point; the top differential packets (0x554f005800, 0x55c0006f96c3) are high-change-rate encoded data, not static-in-still pose channels.

**Unknowns:** exact payload encoding (RLE/delta/compression/CRC), channel-to-physics mapping, tick epoch/rate semantics, rare type meanings, and the role of the text/fill region.

**Smallest next experiment:** capture an **unaligned full dump** (no 4096 trimming) of 20 s still / 20 s yaw-only / 20 s pitch-only, ideally with the device command log and, if possible, a known-angle calibration sweep; reparse with the 34-type table, align packets by the 7–8 tick, and test per-type/per-offset still-vs-motion differences plus common CRC recomputation. This uses the already-identified framing and tick and is smaller than a blind reverse-engineering effort.

## Scope and safety

- **Offline only.** No web, no subagents, no ADB/device access, no installs. All work was local CPU analysis on the captured `.bin`/`.json` files.
- **Work only** in `C:\Users\<user>\N3-headtracking-study`.
- **Read-only** on `.bin`/`.json` and Phase 1–5 reports. No data or metadata was modified.
- **No device touched in this phase.** The GFLY/DAT source was not accessed; all conclusions are from the pre-captured files.
- **Files created:** `phase6-analysis.py` (optional reproducible script) and `PHASE6.md` (this report). No other files were created in the study folder.
- Reproducibility: `python3 phase6-analysis.py` from the study folder; Python 3.14.9, numpy 2.5.5. The script prints all tables below and writes no files. A benign `RuntimeWarning: invalid value encountered in cast` appears in the float32 helper when scanning non-finite bit patterns; those values are filtered by the `isfinite` checks and do not affect the reported counts.

## 1. Metadata and hash verification

Per-segment JSONs (`phase6-<name>.json`) are authoritative: their `length` and `sha256` match the `.bin` files exactly.

| segment | JSON len | actual len | len_ok | hash_ok | raw span | bin span | pre-roll | tail drop | dt (s) | raw rate (B/s) | bin rate (B/s) | blocks | start/end mod 4096 |
|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| still | 1,052,672 | 1,052,672 | True | True | 1,050,330 | 1,052,672 | 3,321 | 979 | 20.089922 | 52,281.438 | 52,398.013 | 257 | 0 / 0 |
| yaw | 1,048,576 | 1,048,576 | True | True | 1,049,388 | 1,048,576 | 2,189 | 3,001 | 20.084792 | 52,247.889 | 52,207.460 | 256 | 0 / 0 |
| pitch | 1,052,672 | 1,052,672 | True | True | 1,049,702 | 1,052,672 | 3,873 | 903 | 20.082114 | 52,270.493 | 52,418.386 | 257 | 0 / 0 |

The bin length equals `raw span + pre-roll − tail drop` for every segment (still: 1,050,330 + 3,321 − 979 = 1,052,672; yaw: 1,049,388 + 2,189 − 3,001 = 1,048,576; pitch: 1,049,702 + 3,873 − 903 = 1,052,672). The 4096 alignment therefore includes a little older data before `raw_start` and drops a little newer data after `raw_end`; this is expected for `dd bs=4096` captures.

The older `phase6-capture.json` does **not** match the current bins: its lengths are 1,049,388 / 1,049,702 / 1,053,798 versus actual 1,052,672 / 1,048,576 / 1,052,672, and its hashes do not match. It is an earlier unaligned manifest generation and was not used for `.bin` verification. Only the per-segment JSONs and the `.bin` files were used.

## 2. Basic structure

| segment | len | entropy (bits/byte) | zero frac | 0xFF frac | unique bytes | block entropy min / median / max | runs | max run | mean run | bytes in runs ≥16 | bytes in runs ≥32 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| still | 1,052,672 | 7.651583 | 0.017098 | 0.002087 | 256 | 5.4762 / 5.8907 / 6.4504 | 496,387 | 56 | 2.121 | 0.3706 | 0.2240 |
| yaw | 1,048,576 | 7.659856 | 0.021333 | 0.005578 | 256 | 5.4937 / 5.9084 / 6.4785 | 494,325 | 57 | 2.121 | 0.3707 | 0.2241 |
| pitch | 1,052,672 | 7.642139 | 0.020413 | 0.003431 | 256 | 5.4804 / 5.8972 / 6.3958 | 496,506 | 58 | 2.120 | 0.3707 | 0.2241 |

- **Column-ratio test.** `R(s) = Σ_offsets var / total variance`. For a true fixed-stride record layout with static columns, `R(s)` would be much less than `s`; here `R(s) ≈ s` for every stride, meaning columns are statistically independent and there is no stride alignment:

| s | 16 | 64 | 128 | 256 | 512 | 1024 | 2048 | 4096 | 8192 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| still R(s) | 16.00 | 64.00 | 127.99 | 255.96 | 511.81 | 1022.76 | 2044.36 | 4083.91 | 8145.46 |
| yaw R(s) | 16.00 | 63.99 | 127.97 | 255.93 | 511.77 | 1022.86 | 2044.56 | 4084.94 | 8145.98 |
| pitch R(s) | 16.00 | 63.99 | 127.97 | 255.92 | 511.76 | 1023.05 | 2045.04 | 4085.39 | 8149.57 |

- **Autocorrelation / excess equality (still).** Top lags: 8 (0.2926), 197 (0.2032), 201 (0.1990), 12 (0.1829), 395 (0.1612), 398 (0.1498), 815 (0.1092), 1233 (0.1008). The small lags come from runs/fill bytes; the 197/201/395/398/815/1233 lags are consistent with text/fill/packet grouping, not a single record stride. No clean record period was isolated.

- **Packet framing (the real structure).** The stream parses sequentially as fixed-size packets with 6-byte magics of the form `55 xx 00 yy zz ww`, a 10-byte header, and a per-type fixed length. The parser found **34 types**, **14,457 / 14,401 / 14,457 packets** for still / yaw / pitch, and **0 resyncs**. Every well-represented type has a single length with 100% modal purity in still. The main table (counts are still/yaw/pitch; tick is the median u16 LE increment at packet offsets 7–8; mode9 is the most common byte at offset 9):

| magic | len | still / yaw / pitch packets | tick increment | mode9 |
|---|---:|---:|---:|---:|
| `556400ba4d4a` | 100 | 4020 / 4007 / 4021 | 75 | 204 |
| `55100037514a` | 16 | 4020 / 4006 / 4021 | 75 | 204 |
| `555500531982` | 85 | 2011 / 2003 / 2010 | 150 | 204 |
| `556900335b4a` | 105 | 1006 / 1002 / 1005 | 300 | 204 |
| `55c0006f96c3` | 192 | 1005 / 1001 / 1006 | 300 | 205 |
| `553800800080` | 56 | 1005 / 1002 / 1005 | 300 | 206 |
| `551200a61180` | 18 | 201 / 200 / 201 | 1500 | 204 |
| `5544007b95c3` | 68 | 201 / 200 / 202 | 1500 | 204 |
| `5518004151c3` | 24 | 201 / 200 / 202 | 1500 | 204 |
| `551200a630ce` | 18 | 201 / 200 / 201 | 1500 | 204 |
| `55240021d1c3` | 36 | 101 / 100 / 101 | 3000 | 204 |
| `554f00580080` | 79 | 101 / 100 / 101 | 3000 | 204 |
| `554600ea0080` | 70 | 41 / 40 / 40 | 7500 | 205 |
| `551100f3e1cd` | 17 | 21 / 20 / 20 | 15000 | 205 |
| `55b700b70080` | 183 | 21 / 20 / 20 | 15000 | 205 |
| `5520001a63c3` … `5520001a68c3` (six types) | 32 | 20 / 20 / 20 each | 15000 | 204 |
| `5510003784c3` | 16 | 20 / 20 / 20 | 15000 | 204 |
| `554100840080` | 65 | 20 / 20 / 20 | 15000 | 204 |
| `556a00660080` | 106 | 20 / 20 / 20 | 15000 | 204 |
| `554500bf0080` | 69 | 20 / 20 / 20 | 15000 | 204 |
| `554200d10080` | 66 | 20 / 20 / 20 | 15000 | 204 |
| `5536005c0080` | 54 | 20 / 20 / 20 | 15000 | 204 |
| `553000f60080` | 48 | 20 / 20 / 20 | 15000 | 204 |
| `555500530080` | 85 | 20 / 0 / 0 | 15000 | 204 |
| `5566002b0080` | 102 | 21 / 0 / 0 | 15000 | 205 |

Rare/inferred entries: `555600060080` (86 B; 0/20/20), `556700ef0080` (103 B; 0/20/20), `553300a30080` (169 B; 0/0/1), and `555000464149` (16 B; 0/0/0, no occurrences). Their lengths were inferred from the gap to the next known magic where occurrences existed, and from the magic/length pattern for the zero-occurrence entry; they were not used for the main conclusions. The tick increments correspond exactly to sample intervals: 75 ticks = 5 ms (200 Hz), 150 = 10 ms (100 Hz), 300 = 20 ms (50 Hz), 1500 = 100 ms (10 Hz), 3000 = 200 ms (5 Hz), 7500 = 500 ms (2 Hz), 15000 = 1 s (1 Hz) at a ~15,000 ticks/s base. The tick is monotonic (fraction 1.0) for every checked type. Byte 9 is a type-dependent mode/flags byte (204/205/206), not a timestamp; byte 6 is a per-packet value/base, and bytes 7–8 are the tick.

- **Text/fill region.** As found in earlier phases, a NUL-separated string table (`COMPASS`, `SAMPLE`, `SETUP`, `FAILED`, `info`, and yaw-only `IRQ`) occurs with fixed internal spacings (`SAMPLE` +13 = `FAILED`, `COMPASS` +8 = `SAMPLE`, `SETUP` +15 = `FAILED`) only in the latter part of each file, paired with recurring 10-byte footers (`55 38 00 80 00 80 20 xx xx xx`). This is a metadata/fill region, not a validated pose stream; the current bins include it, and it is not treated as evidence of orientation data.

## 3. Differential analysis

### 3.1 Raw-stride scan (required strides 16–512 plus targeted 26/52/104/156/208/260/312)

Rows: 131,208 (stride × offset). Still change rate: **min 0.5598, median 0.9959, max 1.0000**. **Zero offsets have still change < 0.05.** The top “candidates” are misaligned slices whose bytes change ~every packet in still as well:

| stride | offset | still var | yaw var | pitch var | still change | yaw change | pitch change | dy (yaw−still var) | dp (pitch−still var) |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 508 | 119 | 3,763.8 | 6,388.3 | 5,251.1 | 1.000 | 0.997 | 0.998 | 2,624.5 | 1,487.3 |
| 508 | 98 | 3,760.5 | 6,376.4 | 5,185.1 | 0.998 | 0.997 | 0.998 | 2,615.9 | 1,424.5 |
| 508 | 148 | 3,679.2 | 6,289.7 | 4,872.7 | 0.998 | 0.997 | 0.996 | 2,610.5 | 1,193.5 |
| 508 | 110 | 3,812.8 | 6,386.6 | 5,279.9 | 0.998 | 0.998 | 0.997 | 2,573.7 | 1,467.1 |
| 508 | 131 | 3,729.7 | 6,291.7 | 4,984.4 | 1.000 | 0.997 | 0.998 | 2,562.0 | 1,254.7 |
| 298 | 68 | 3,705.6 | 6,239.8 | 4,884.5 | 0.996 | 0.996 | 0.997 | 2,534.2 | 1,178.9 |
| 508 | 95 | 3,829.2 | 6,361.2 | 5,309.0 | 0.999 | 0.998 | 0.999 | 2,532.0 | 1,479.9 |
| 508 | 116 | 3,897.4 | 6,428.8 | 5,003.9 | 0.997 | 0.998 | 0.998 | 2,531.4 | 1,106.5 |

The largest pitch-effect rows are also s=508 (e.g. offset 26: still 3,944.1, yaw 5,950.1, pitch 5,618.8; change 0.998/0.993/0.999; dp 1,674.7). These are not records: their still change rates are ~1.0, so a “movement” difference cannot be separated from a constantly changing misaligned stream. **No stride/offset has a static still baseline.**

### 3.2 Packet-level differential (34 types, 1,683 type/offset rows)

There are **zero** type/offsets with still change < 0.2 and yaw or pitch change > 0.5. The largest variance effects occur in two high-entropy payload types whose still change rates are already ~0.81–0.86:

| type | len | offset | still var | yaw var | pitch var | still change | yaw change | pitch change | dy | dp |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `554f00580080` | 79 | 68 | 2,137.7 | 10,361.1 | 9,146.8 | 0.86 | 0.91 | 0.89 | 8,223.4 | 7,009.1 |
| `554f00580080` | 79 | 30 | 2,133.7 | 10,352.1 | 9,140.4 | 0.86 | 0.91 | 0.89 | 8,218.4 | 7,006.7 |
| `554f00580080` | 79 | 47 | 2,133.7 | 10,352.1 | 9,140.4 | 0.86 | 0.91 | 0.89 | 8,218.4 | 7,006.7 |
| `554f00580080` | 79 | 52 | 2,179.0 | 10,382.3 | 9,302.2 | 0.86 | 0.91 | 0.89 | 8,203.3 | 7,123.3 |
| `554f00580080` | 79 | 27 | 2,173.8 | 10,348.3 | 9,290.2 | 0.86 | 0.91 | 0.89 | 8,174.5 | 7,116.4 |
| `55c0006f96c3` | 192 | 39 | 1,675.5 | 7,504.5 | 10,115.2 | 0.81 | 0.80 | 0.82 | 5,829.0 | 8,439.7 |
| `55c0006f96c3` | 192 | 99 | 1,675.5 | 7,504.5 | 10,115.2 | 0.81 | 0.80 | 0.82 | 5,829.0 | 8,439.7 |

The effect sizes are large in absolute variance (dy/dp ≈ 5.8k–8.2k), but the still change rates are high (0.81–0.86), so these are not static-in-still channels. They are consistent with encoded/CRC/compressed payloads whose byte distribution changes with motion; they are not, by themselves, evidence of a pose field. The 1 Hz six-type group (`5520001a63c3` … `68c3`, 32 B, 20 packets each) is the most structured (fill + two int16-looking pairs), but its int16 interpretations are implausible (see §4.2).

## 4. Numeric fields and quaternion scans

### 4.1 Header tick and mode

- Bytes 7–8 (u16 LE) are a monotonic tick: median increments 75 / 150 / 300 / 1500 / 3000 / 7500 / 15000 by type, monotonic fraction 1.0, for every checked type. This is the strongest timestamp-like field in the data; it establishes packet timing and multi-rate sampling but is not a pose value.
- Byte 9 is a mode/flags byte (most common 204/205/206 by type). Byte 6 is a per-packet value/base. Bytes 0–5 are the type magic. There is no validated CRC in the 10-byte header.

### 4.2 Quaternion scan and int16 plausibility

Whole-file float32 scan at every byte offset, components in [-1, 1], norm 0.99–1.01:

| segment | candidates | axis-aligned/trivial (only one comp >0.1) | nontrivial (≥2 comps >0.1) |
|---|---:|---:|---:|
| still | 29 | 29 | **0** |
| yaw | 76 | 76 | **0** |
| pitch | 43 | 43 | **0** |

Packet-aware 4-byte scan (norm 0.99–1.01, ≥2 components >0.1): **0 valid in all three segments**. The 29/76/43 candidates are axis-aligned 0/±1 vectors, not continuous orientations; they fail multi-record validation as quaternions.

Int16 LE at selected packet data offsets (means/stds/ranges; signed little-endian):

| type | offset | still mean ± std [range] | yaw mean ± std [range] | pitch mean ± std [range] |
|---|---:|---|---|---|
| `5520001a63c3` | 26 | −18,637.4 ± 6,422.7 [−30,884, −8,232] | −20,610.8 ± 12,369.3 [−31,912, 27,088] | −22,138.8 ± 7,423.9 [−32,577, −9,049] |
| `5520001a63c3` | 30 | −4,591.6 ± 21,820.4 [−30,404, 27,660] | −1,004.9 ± 18,432.5 [−30,892, 31,244] | −4,154.9 ± 20,237.7 [−29,587, 32,720] |
| `5520001a64c3` | 30 | −2,503.4 ± 13,773.9 [−26,629, 19,107] | −2,867.8 ± 19,242.1 [−31,914, 31,936] | +1,454.5 ± 20,079.2 [−29,271, 26,705] |
| `5520001a67c3` | 30 | −11,980.6 ± 17,835.8 [−32,475, 25,806] | +1,935.2 ± 20,008.3 [−31,202, 31,302] | +966.8 ± 18,343.7 [−32,721, 30,892] |
| `5520001a68c3` | 30 | −5,144.1 ± 20,226.1 [−32,023, 32,500] | +862.5 ± 20,366.7 [−28,955, 32,297] | +1,214.8 ± 14,158.8 [−23,306, 31,246] |
| `556400ba4d4a` | 66 | +14,749.5 ± 11,606.9 [191, 32,704] | +9,392.7 ± 10,134.3 [−16,257, 32,704] | +11,484.2 ± 9,942.4 [−16,257, 32,704] |
| `556400ba4d4a` | 87 | +14,075.9 ± 5,616.5 [3,212, 25,314] | +8,784.6 ± 5,646.9 [−2,185, 19,917] | +9,914.4 ± 5,671.5 [−900, 20,945] |
| `556400ba4d4a` | 95 | +14,070.1 ± 5,620.0 [3,213, 25,570] | +8,787.4 ± 5,650.4 [−2,441, 19,916] | +9,915.6 ± 5,676.3 [−899, 20,944] |

These are implausible as raw angles, quaternions, or gyro rates: stds of 5.6k–21.8k and ranges spanning the full int16 range indicate encoded/CRC/fill data, not direct fixed-point sensor values. If the actual encoding is unsigned, floating, delta, or packed, these byte interpretations would differ, but the implausibility of the naive readings is robust.

No int32/float32 field with a static still baseline, 2–5 s motion oscillation, and plausible physical range was found. The tick is monotonic; no pose angle or quaternion component showed the required static-still/motion-varying pattern.

## 5. Compression / encryption indicators

| segment | entropy | zlib-9 ratio | LZMA-6 ratio | zero frac | 0xFF frac | unique bytes | block entropy median |
|---|---:|---:|---:|---:|---:|---:|---:|
| still | 7.651583 | 0.2605 | 0.1869 | 0.017098 | 0.002087 | 256 | 5.8907 |
| yaw | 7.659856 | 0.2603 | 0.1857 | 0.021333 | 0.005578 | 256 | 5.9084 |
| pitch | 7.642139 | 0.2600 | 0.1850 | 0.020413 | 0.003431 | 256 | 5.8972 |

- **Against encryption:** entropy is 7.64–7.66, not ~8; zlib/LZMA ratios are far below 1 (0.260/0.185–0.187), showing substantial redundancy; long runs (max 56–58 B; 37% of bytes in runs ≥16, 22% in runs ≥32), local smoothness, known 6-byte magics, and the text/fill region are all inconsistent with strong ciphertext. If a per-packet cipher were used, the aggregate would not compress this well.
- **For compression/encoding:** high compressibility, repeated base/fill bytes, fixed packet sizes, and fixed data offsets within payloads point to custom RLE/delta/fixed-point or per-packet compression. No file-level container magic or header at a regular interval was found: zlib `78 9c/78 da/78 01` and gzip `1f 8b` occur only 1–6 times per file, consistent with chance. A few ASCII strings `DJI AEF\0` (3×) and `ELPMAS\0` (2×) occur in the bytes, but they are isolated strings, not a container header or a repeated record magic. No CRC was validated; the 10-byte header is magic + value + tick + mode, not a CRC. The payload’s fixed deviation offsets and implausible int16 ranges are consistent with encoded/CRC data, but the algorithm is unknown.
- **Timestamp-like field:** the u16 tick at offsets 7–8 is monotonic and increments by type-specific sample intervals; it is the only clear timestamp-like field. No other monotone counter was found.

## 6. Growth rates and movement effect

| segment | raw span | dt (s) | raw rate (B/s) | bin rate (B/s) | pre-roll | tail drop |
|---|---:|---:|---:|---:|---:|---:|
| still | 1,050,330 | 20.089922 | 52,281.438 | 52,398.013 | 3,321 | 979 |
| yaw | 1,049,388 | 20.084792 | 52,247.889 | 52,207.460 | 2,189 | 3,001 |
| pitch | 1,049,702 | 20.082114 | 52,270.493 | 52,418.386 | 3,873 | 903 |

Raw append rates span 52,247.9–52,281.4 B/s (33.5 B/s, 0.064% of the mean 52,266.6 B/s); bin rates span 52,207.5–52,418.4 B/s (210.9 B/s, 0.403% of the mean 52,341.3 B/s). The bin-rate spread is larger because the 4096-aligned windows include/drop different pre-roll/tail amounts. **Movement does not measurably change the append rate**: the raw rates are within 0.064%, and there is no rate step at the movement onsets. The growth rate is effectively constant at ~52.25–52.28 KB/s (raw) across still/yaw/pitch.

## 7. Conclusion

### 7.1 Demonstrated facts

1. **Metadata:** all three `.bin` files match their per-segment JSON lengths and SHA-256 hashes; all offsets are 4096-aligned; the bins include pre-roll and drop tails consistent with 4096 alignment; the older `phase6-capture.json` does not match the bins.
2. **Raw structure:** entropy 7.642–7.660, zero fraction 1.71–2.13%, 0xFF fraction 0.21–0.56%, 256 unique bytes, block entropy 5.476–6.479, max run 56–58, 37% of bytes in runs ≥16, 22% in runs ≥32, mean run 2.121.
3. **No fixed-stride layout:** R(s) ≈ s for s = 16–8192; raw-stride scan 131,208 rows, still change min 0.5598 / median 0.9959 / max 1.0000, zero offsets <0.05; top s=508/298 rows have still change ~1.0.
4. **Packet framing:** 34 magics, fixed lengths 16–192, 14,457 / 14,401 / 14,457 packets, 0 resyncs; 10-byte header = magic (6) + value/base (1) + u16 LE tick (2) + mode/flags (1); tick increments 75/150/300/1500/3000/7500/15000 per packet and is monotonic (1.0), consistent with a ~15,000 ticks/s base and 5 ms–1 s packet intervals; mode9 204/205/206 by type.
5. **Packet-level differential:** 1,683 type/offset rows; zero offsets with still change <0.2 and motion change >0.5; top effects are `554f005800` (L=79, still change 0.86) and `55c0006f96c3` (L=192, still change 0.81), i.e. no static-still baseline.
6. **Numeric/quaternion:** whole-file float32 candidates 29/76/43, all axis-aligned/trivial, 0 nontrivial; packet-aware valid 0; int16 at identified data offsets has std 5.6k–21.8k and full-int16 ranges, implausible for angles/gyro/quaternion; no 2–5 s oscillating field with a static still baseline was found.
7. **Compression/encryption:** entropy 7.642–7.660, zlib-9 0.2600–0.2605, LZMA-6 0.1850–0.1869; redundancy, not encryption; no standard container/compression header; no validated CRC; tick is the only monotonic timestamp-like field.
8. **Growth:** raw 52,247.9–52,281.4 B/s (0.064% spread), bin 52,207.5–52,418.4 B/s (0.403% spread); no measurable movement effect.

### 7.2 Inferences

- The stream is a **multiplexed, multi-rate log** with a common ~15 kHz tick, not a single fixed-stride pose record stream.
- Payloads are **encoded/compressed/CRC-protected** (custom or per-packet), with fill/base bytes and fixed data offsets; they are not raw fixed-point sensor values at the offsets identified.
- The top differential packets are high-change-rate encoded payloads; their variance increase with motion may reflect changed compressed/encoded data, not a direct orientation field.
- The 4096-aligned slices cut packet boundaries (pre-roll/tail drop), but the parser still recovered 34 types and 0 resyncs, so the framing is robust to this misalignment.

### 7.3 Unknowns

- Exact payload encoding (RLE, delta, fixed-point packing, per-packet compression, CRC algorithm/placement) and the meaning of each of the 34 types.
- Whether any channel is orientation/attitude, and the physical units/ranges of the true data fields.
- Tick epoch/rate semantics (15,000/s inferred from intervals, not from a device clock), and the role of byte 6 / mode9 / rare types.
- The text/fill region’s purpose and whether it carries any calibration/semantic metadata.
- The true container format cannot be confirmed without device/ADB/log access, which is out of scope for this phase.

### 7.4 Ranked explanations

1. **Multiplexed multi-rate log with encoded/compressed/CRC payloads (most likely).** Evidence for: 34 fixed-size types, per-type sample intervals, monotonic tick, mode byte, fill/base payloads, fixed deviation offsets, high compressibility. Evidence against a plain pose stream: no validated quaternion/angle, no static-still differential field, implausible int16/float32 interpretations.
2. **Custom delta/RLE/fixed-point or per-packet compression (likely).** Evidence for: repeated base bytes, fixed packet sizes, fixed data offsets, high-entropy payload bytes, implausible naive numeric readings. Evidence against: no standard header/format identified, no decoder, unknown CRC placement.
3. **Encryption/obfuscation (unlikely).** Evidence against: entropy 7.64–7.66 (not ~8), zlib/LZMA ratios 0.185–0.260, long runs, local smoothness, known magics/text. A per-packet cipher with strong redundancy would be unusual; this would be the first thing to test only if the encoded-payload hypothesis fails.
4. **Plain fixed-stride raw fixed-point records (ruled out).** Evidence against: raw-stride still change min 0.5598 / median 0.9959, zero offsets <0.05, R(s) ≈ s, no static columns at any stride 16–512 or targeted 26/52/104/156/208/260/312.
5. **Multiplexing with a non-obvious packet header (supported).** The 34 magics/lengths/tick are real; the remaining uncertainty is the payload encoding, not the framing.

### 7.5 Smallest next experiment

Capture an **unaligned full dump** (no 4096 trimming) of 20 s still, 20 s yaw-only, and 20 s pitch-only, ideally with the device command/log and, if possible, a known-angle calibration sweep (constant-rate yaw/pitch). Then:

1. Reparse with the 34-type table, align packets by the 7–8 tick, and preserve true packet boundaries (including pre-roll/tail).
2. Compute per-type/per-offset still-vs-yaw/pitch differences on tick-aligned packets, looking specifically for a field with flat still and monotonic/oscillatory yaw or pitch response with a 2–5 s period.
3. Recompute common CRC-16/CRC-32 variants over the header/payload to test whether the deviation bytes are checksums; if so, the payload may be raw data plus CRC.
4. If a calibration sweep is available, fit candidate fields to known angles; this is the decisive test for a true pose channel versus encoded telemetry.

This is the smallest experiment that can distinguish a genuine orientation stream from encoded multiplexed telemetry, using the framing and tick already identified.

## 8. Reproducibility

- **Script:** `phase6-analysis.py` (created in the study folder). Run: `python3 phase6-analysis.py` from `C:\Users\<user>\N3-headtracking-study`. It writes no files; it prints sections 1–7.
- **Key parameters:** raw strides 16–512 plus targeted 26/52/104/156/208/260/312 (131,208 offset-stride rows); packet table `mincount=10`, max resync scan 300 bytes, `max_iter=10`; quaternion norm 0.99–1.01, components in [-1, 1], nontrivial requires ≥2 components with |v| > 0.1; int16 little-endian signed at selected data offsets; zlib level 9, LZMA preset 6; SHA-256 for hash verification.
- **Environment:** Python 3.14.9, numpy 2.5.5, Windows 11, local CPU. No installs, web, subagents, ADB/device access.
- **Inputs (read-only):** `phase6-still.bin/.json`, `phase6-yaw.bin/.json`, `phase6-pitch.bin/.json`, and `phase6-capture.json` (reported but not used for `.bin` verification).
- **Outputs:** `phase6-analysis.py`, `PHASE6.md`. No `.bin`/`.json` or Phase 1–5 report was modified.
- **Known benign warning:** the float32 helper may print `RuntimeWarning: invalid value encountered in cast` when scanning non-finite bit patterns; those values are filtered by `isfinite` and do not affect the reported candidate counts.

## 9. Files and limitations

- Created: `phase6-analysis.py`, `PHASE6.md`.
- Existing inputs used: the three per-segment `.bin`/`.json` pairs, `phase6-capture.json` (secondary), and the capture scripts from earlier phases for context only.
- Limitations: the analysis is confined to the three ~1.05 MB aligned slices; the payload encoding and channel semantics are not confirmed; no device/log/calibration data was available in this offline phase. The negative result is valid and is not due to a missing tool or an install: the parser recovered the packet framing and tick with zero resyncs, and the differential/quaternion scans are exhaustive over the tested strides/offsets.