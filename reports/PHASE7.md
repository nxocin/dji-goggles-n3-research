# Phase 7 — Differential analysis of the three synchronized GFLY captures

**Bottom line:** No parsable pose/orientation stream was found in the three Phase 7 captures. The data is a multiplexed, high-entropy packet log with fixed per-type lengths, a u16 tick, and a mode byte, but its payloads do not decode to quaternion/angle fields. A small set of bytes is motion-activated (constant in “still”, changing in yaw/pitch), but every candidate fails numeric validation: the int16 pairs span the full ±32,767 range, the float32 fields are not plausible, and no quaternion has a norm near 1 across records. The negative result is real and reproducible. The most likely explanation is a multiplexed log with per-type encoded, compressed, or encrypted payloads; a plain fixed-stride raw quaternion/angle layout is ruled out.

**Scope and safety (Phase 7):** Offline only. No web, no subagents, no ADB/device access, no installs. All work was local CPU analysis on the captured `.bin`/`.json` files. Work only in `C:\Users\<user>\N3-headtracking-study`. Read-only on `.bin`/`.json` and Phase 1–6 reports. No data or metadata was modified. No device was touched in this phase.

**Inputs:** `phase7-still.bin/.json`, `phase7-yaw.bin/.json`, `phase7-pitch.bin/.json` (three ~1.05 MB, 4096-aligned, ~20 s slices from `/blackbox/flight0107/gls_flyctrl/GFLY-0107-01.DAT`). Conditions: still = goggles worn, screen on, drone linked, motors off, head still; yaw = head left-right only; pitch = head up-down only. Movement started within ~2 s of capture start; the first/last ~15% were treated as transition/boundary where appropriate.

**Reproducibility:** `python3 phase7-analysis.py` (Python 3.14.9, numpy 2.5.5, Windows 11). The script is self-contained, numpy-only, prints all sections, writes no files, and exits 0. The final run produces 292 stdout lines (plus a benign stderr warning). The script uses a 40-type table at `mincount=5` and a 47-type table at `mincount=1`; raw strides 16–512 plus targeted 26/52/104/156/208/260/312; XOR with byte 6; int16 LE/BE and float32 LE; strict quaternion validation (norm within ±1% of the expected scale in ≥90% of records, ≥2 components >0.1×scale, IQR <1% of scale); CRC variants with the standard test vectors; zlib-9/LZMA-6 ratios; ACF lags 2–5 s and the dominant FFT bin. A benign `RuntimeWarning: invalid value encountered in cast` in `float32_series` is expected for non-finite bit patterns and is filtered by `isfinite`.

---

## 1. Metadata and hash verification

All three `.bin` files match their JSON lengths and SHA-256 values, start/end are 4096-aligned, and `length_identity` is true. The difference between `raw_span` and `bin_span` is the pre-roll/tail drop introduced by the 4096-aligned capture.

| Segment | JSON len | Actual len | len_ok | hash_ok | raw_span | bin_span | pre-roll | tail drop | dt (s) | raw rate (B/s) | bin rate (B/s) | blocks | SHA-256 |
|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| still | 1,208,320 | 1,208,320 | True | True | 1,211,412 | 1,208,320 | 978 | 4,070 | 20.061264 | 60,385.628 | 60,231.500 | 295 | `5a55df96b8bd90a01ccfe0cdf5c37543b9b997c56f7a6f013a5f22036ac14b9e` |
| yaw | 1,212,416 | 1,212,416 | True | True | 1,215,508 | 1,212,416 | 984 | 4,076 | 20.059651 | 60,594.674 | 60,440.534 | 296 | `77eca98b2dabb6c3b4a86bd727acd5cd4deb144bb5b13ccd302a1c8d63a4279d` |
| pitch | 1,212,416 | 1,212,416 | True | True | 1,211,098 | 1,212,416 | 3,094 | 1,776 | 20.062787 | 60,365.391 | 60,431.085 | 296 | `53757674df68759a06f9fee473defc149de82df15bcfc5b6f9c21ccd744d37d6` |

The pitch capture has a larger pre-roll (3,094 B) and a smaller tail drop (1,776 B) than still/yaw; the raw-rate spread across the three is 0.3793% (60,365.391–60,594.674 B/s, mean 60,448.564 B/s). Movement does not change the append rate.

## 2. Basic structure

### 2.1 Entropy, zeros, runs, and 4096-byte blocks

| Segment | Len | Entropy | Zero fraction | 0xFF fraction | Unique | Block entropy min/median/max | Runs | Max run | Mean run | Bytes ≥16 | Bytes ≥32 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| still | 1,208,320 | 7.923599 | 0.017944 | 0.003210 | 256 | 7.3962 / 7.5230 / 7.6356 | 1,029,489 | 54 | 1.174 | 0.0100 | 0.0088 |
| yaw | 1,212,416 | 7.914484 | 0.018726 | 0.004451 | 256 | 7.3485 / 7.5233 / 7.6244 | 1,025,365 | 53 | 1.182 | 0.0100 | 0.0087 |
| pitch | 1,212,416 | 7.912351 | 0.018752 | 0.003937 | 256 | 7.3753 / 7.5183 / 7.6142 | 1,025,047 | 53 | 1.183 | 0.0100 | 0.0087 |

Entropy is near the 8-bit maximum everywhere; zero and 0xFF fractions are ~1.8–1.9% and ~0.3–0.4%; every 4096-byte block has entropy 7.35–7.64. This is not sparse, low-entropy, or block-structured data.

### 2.2 Fixed-stride test: R(s) ≈ s

`R(s) = sum(offset variances) / total variance`. For a true fixed-stride record layout, `R(s)` would show a dip or plateau at the stride and its multiples. Instead, `R(s) ≈ s` for every stride and segment:

| s | still | yaw | pitch |
|---:|---:|---:|---:|
| 16 | 16.00 | 16.00 | 16.00 |
| 64 | 64.00 | 64.00 | 64.00 |
| 128 | 127.99 | 127.99 | 127.99 |
| 256 | 255.95 | 255.94 | 255.89 |
| 512 | 511.76 | 511.70 | 511.53 |
| 1024 | 1022.96 | 1022.82 | 1022.32 |
| 2048 | 2044.34 | 2043.77 | 2042.63 |
| 4096 | 4081.66 | 4081.55 | 4079.50 |
| 8192 | 8137.92 | 8137.70 | 8132.99 |

The raw stream is therefore **not** a fixed-stride record array. The autocorrelation top lags are weak and not periodic: still lags (990, 0.0921), (10, 0.0598), (12, 0.0436), (383, 0.0430), (386, 0.0314), (375, 0.0298), (20, 0.0268), (378, 0.0236), (22, 0.0229), (761, 0.0225). No strong periodic lag.

### 2.3 Real structure: a multiplexed packet log

Parsing on 6-byte magics `55 xx 00 yy zz ww` and per-type fixed lengths gives **40 types at `mincount=5`** (47 at `mincount=1`), with **17,290 / 17,346 / 17,348 packets** for still/yaw/pitch and **zero resyncs**. Packet start offsets mod 4096 are uniform (4,043 unique values, min 0, max 4095, mean 2050.0; uniform expectation ~2048), so the packets are interleaved in the byte stream, not aligned to 4096 blocks.

Each packet has a 10-byte header: a 6-byte magic, a length/type field, and a u16 LE tick at offsets 7–8. Tick increments are monotonic (ratio 1.000 for every type) and take the values 75, 150, 300, 375, 1500, 3000, 7500, 15000, 30300, 30600, and 54464. At the Phase 6 tick rate of ~15,000 ticks/s, these correspond to ~5, 10, 20, 25, 100, 200, 500, 1000, 2020, 2040, and 3631 ms; the 20-packet 15,000-tick types are ~1 Hz, the 10-packet 30,300/30,600-tick types ~0.5 Hz, and the 54,464-tick type is a single packet (~3.6 s). A mode byte (offset 9) is 110/111/112 for the normal types and 113 for the single 173 B packet. The 173 B type `553300a30080` appears once in still/yaw and zero times in pitch; it is too rare to treat as a stable channel.

**Main type table (40 types, `mincount=5`):**

| Magic | Len | still/yaw/pitch packets | Tick median inc | Mode | Payload fill in still |
|---|---:|---:|---:|---:|---:|
| `556400ba4d4a` | 100 | 4000 / 4012 / 4015 | 75 | 111 | 0.080 |
| `55100037514a` | 16 | 4000 / 4012 / 4014 | 75 | 111 | 0.109 |
| `555500531982` | 85 | 2000 / 2006 / 2008 | 150 | 110 | 0.082 |
| `552a00fd8008` | 42 | 1000 / 1003 / 1004 | 300 | 111 | 0.844 |
| `552400212808` | 36 | 1000 / 1003 / 1004 | 300 | 111 | 0.002 |
| `55c0006f96c3` | 192 | 1000 / 1003 / 1003 | 300 | 111 | 0.643 |
| `556900335b4a` | 105 | 1000 / 1003 / 1003 | 300 | 111 | 0.156 |
| `555c00e11080` | 92 | 1000 / 1003 / 1004 | 300 | 112 | 0.088 |
| `553000f69c08` | 48 | 800 / 803 / 803 | 375 | 111 | 0.215 |
| `551200a61180` | 18 | 200 / 200 / 200 | 1500 | 110 | 0.500 |
| `5544007b95c3` | 68 | 200 / 200 / 200 | 1500 | 110 | 0.914 |
| `5518004151c3` | 24 | 200 / 200 / 200 | 1500 | 110 | 0.207 |
| `551200a630ce` | 18 | 200 / 200 / 200 | 1500 | 110 | 0.251 |
| `55240021d1c3` | 36 | 100 / 100 / 100 | 3000 | 110 | 0.423 |
| `554f00580080` | 79 | 100 / 100 / 100 | 3000 | 110 | 0.014 |
| `554600ea0080` | 70 | 60 / 61 / 60 | 6950 | 112 | 0.017 |
| `553c00bb0080` | 60 | 40 / 40 / 40 | 7500 | 111 | 0.020 |
| `553f00ee0080` | 63 | 40 / 40 / 40 | 7500 | 111 | 0.019 |
| `55b700b70080` | 183 | 20 / 20 / 20 | 15000 | 111 | 0.006 |
| `551100f3e1cd` | 17 | 20 / 20 / 20 | 15000 | 111 | 0.429 |
| `5566002b0080` | 102 | 20 / 20 / 20 | 15000 | 111 | 0.012 |
| `5520001a63c3` | 32 | 20 / 20 / 20 | 15000 | 112 | 0.820 |
| `5520001a64c3` | 32 | 20 / 20 / 20 | 15000 | 112 | 0.909 |
| `5520001a65c3` | 32 | 20 / 20 / 20 | 15000 | 112 | 0.318 |
| `5520001a66c3` | 32 | 20 / 20 / 20 | 15000 | 112 | 0.318 |
| `5520001a67c3` | 32 | 20 / 20 / 20 | 15000 | 112 | 0.909 |
| `5520001a68c3` | 32 | 20 / 20 / 20 | 15000 | 112 | 0.909 |
| `5510003784c3` | 16 | 20 / 20 / 20 | 15000 | 112 | 0.667 |
| `554100840080` | 65 | 20 / 21 / 20 | 15000 | 112 | 0.018 |
| `556b00a20080` | 107 | 20 / 21 / 20 | 15000 | 112 | 0.010 |
| `554200d10080` | 66 | 20 / 21 / 20 | 15000 | 112 | 0.018 |
| `5536005c0080` | 54 | 20 / 21 / 20 | 15000 | 112 | 0.023 |
| `555c00e10080` | 92 | 18 / 19 / 20 | 15000 | 110 | 0.013 |
| `555f00b40080` | 95 | 16 / 16 / 20 | 15000 | 112 | 0.012 |
| `556000810080` | 96 | 10 / 10 / 10 | 30300 | 110 | 0.012 |
| `555b008f0080` | 91 | 10 / 10 / 10 | 30600 | 112 | 0.012 |
| `556400ba0080` | 100 | 9 / 10 / 10 | 30600 | 110 | 0.011 |
| `555e00700080` | 94 | 4 / 4 / 0 | 15000 | 110 | 0.012 |
| `555d00250080` | 93 | 2 / 3 / 0 | 54464 | 111 | 0.012 |
| `553300a30080` | 173 | 1 / 1 / 0 | — | 113 | 0.006 |

The packet counts differ by only a few packets per type across segments (e.g., 4000/4012/4015, 1000/1003/1004), consistent with capture boundaries and the ~2 s movement onset, not with a rate change. The 15,000-tick types at 20 packets in 20 s are ~1 Hz; the 10-packet 30,300/30,600 types are ~0.5 Hz.

## 3. Differential statistics

### 3.1 Raw stride differential

Across 131,208 stride/offset rows (strides 16–512 plus targeted 26/52/104/156/208/260/312), the still change rate is min 0.8957, median 0.9954, max 1.0000. There are **0 offsets with still change <0.05** and **0 rows with still change <0.5**. The top yaw/pitch variance rows are misaligned strides (e.g., s=495/o=119, s=472/o=311, s=494/o=198) with still change ~0.995; they are high-variance misaligned offsets, not motion channels. No raw offset is constant in still and populated in motion.

### 3.2 Packet-level raw vs XOR with byte 6

There are 2,428 packet-level rows. **Raw:** 0 offsets with still change <0.2 and yaw or pitch change >0.5. **XOR with byte 6:** 31 offsets meet the same criterion. The XOR-decoded rows are the only motion-activated fields; the raw fields are not.

The 31 rows all have still change <0.2 and motion change >0.5; still XOR variance ranges from 0.0 to 506.60, with most below 100.

| Magic | Len | Off | n still/yaw/pitch | XOR var still/yaw/pitch | Change still/yaw/pitch | dy (yaw) | dp (pitch) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `556400ba4d4a` | 100 | 54 | 4000/4012/4014 | 132.8 / 6198.1 / 5045.1 | 0.07 / 0.45 / 0.63 | 6065.3 | 4912.3 |
| `555500531982` | 85 | 55 | 2000/2006/2008 | 0.0 / 5866.7 / 1320.8 | 0.00 / 0.94 / 0.44 | 5866.7 | 1320.8 |
| `556400ba4d4a` | 100 | 58 | 4000/4012/4014 | 3.34 / 5861.9 / 5489.5 | 0.08 / 0.11 / 0.55 | 5858.6 | 5486.1 |
| `556400ba4d4a` | 100 | 78 | 4000/4012/4014 | 0.0 / 5856.0 / 1320.9 | 0.00 / 0.88 / 0.25 | 5856.0 | 1320.9 |
| `555500531982` | 85 | 27 | 2000/2006/2008 | 0.0 / 5820.1 / 1324.0 | 0.00 / 0.94 / 0.41 | 5820.1 | 1324.0 |
| `556900335b4a` | 105 | 63 | 1000/1003/1003 | 0.0 / 5572.0 / 5249.8 | 0.00 / 0.99 / 0.99 | 5572.0 | 5249.8 |
| `556400ba4d4a` | 100 | 56 | 4000/4012/4014 | 5.66 / 5502.0 / 2214.4 | 0.06 / 0.60 / 0.09 | 5496.3 | 2208.7 |
| `555500531982` | 85 | 39 | 2000/2006/2008 | 120.84 / 5541.3 / 3853.3 | 0.08 / 0.92 / 0.73 | 5420.5 | 3732.4 |
| `555500531982` | 85 | 14 | 2000/2006/2008 | 37.25 / 5437.5 / 5556.9 | 0.03 / 1.00 / 1.00 | 5400.3 | 5519.6 |
| `556900335b4a` | 105 | 64 | 1000/1003/1003 | 0.0 / 5391.5 / 5489.7 | 0.00 / 0.99 / 0.98 | 5391.5 | 5489.7 |
| `555500531982` | 85 | 42 | 2000/2006/2008 | 36.98 / 5425.0 / 5588.6 | 0.14 / 1.00 / 1.00 | 5388.0 | 5551.6 |
| `556400ba4d4a` | 100 | 65 | 4000/4012/4014 | 36.98 / 5389.7 / 5541.2 | 0.08 / 0.99 / 0.99 | 5352.7 | 5504.2 |
| `556400ba4d4a` | 100 | 74 | 4000/4012/4014 | 3.76 / 5010.2 / 6109.1 | 0.16 / 0.24 / 0.81 | 5006.5 | 6105.3 |
| `555500531982` | 85 | 30 | 2000/2006/2008 | 506.60 / 5503.8 / 5258.3 | 0.13 / 1.00 / 1.00 | 4997.2 | 4751.7 |
| `555500531982` | 85 | 23 | 2000/2006/2008 | 3.69 / 4972.6 / 6125.9 | 0.08 / 0.38 / 0.92 | 4968.9 | 6122.2 |
| `555500531982` | 85 | 26 | 2000/2006/2008 | 462.30 / 5400.6 / 5246.1 | 0.12 / 1.00 / 1.00 | 4938.3 | 4783.8 |
| `555c00e11080` | 92 | 26 | 1000/1002/1004 | 0.0 / 4825.6 / 5949.7 | 0.00 / 0.98 / 0.62 | 4825.6 | 5949.7 |
| `556400ba4d4a` | 100 | 82 | 4000/4012/4014 | 0.0 / 4800.1 / 3905.2 | 0.00 / 0.89 / 0.26 | 4800.1 | 3905.2 |
| `555500531982` | 85 | 59 | 2000/2006/2008 | 0.0 / 4754.1 / 3892.5 | 0.00 / 0.95 / 0.46 | 4754.1 | 3892.5 |
| `555500531982` | 85 | 31 | 2000/2006/2008 | 0.0 / 4743.7 / 4067.6 | 0.00 / 0.95 / 0.43 | 4743.7 | 4067.6 |
| `556900335b4a` | 105 | 79 | 1000/1003/1003 | 0.0 / 4393.9 / 5566.7 | 0.00 / 0.49 / 0.53 | 4393.9 | 5566.7 |
| `555c00e11080` | 92 | 63 | 1000/1002/1004 | 0.0 / 4121.0 / 3088.7 | 0.00 / 0.02 / 0.01 | 4121.0 | 3088.7 |
| `552400212808` | 36 | 17 | 1000/1003/1004 | 0.03 / 4081.2 / 4038.9 | 0.06 / 0.40 / 0.05 | 4081.2 | 4038.9 |
| `555c00e11080` | 92 | 31 | 1000/1002/1004 | 0.0 / 4077.5 / 3559.0 | 0.00 / 0.08 / 0.05 | 4077.5 | 3559.0 |
| `553000f69c08` | 48 | 21 | 800/803/803 | 0.0 / 4069.6 / 3873.1 | 0.00 / 0.07 / 0.32 | 4069.6 | 3873.1 |
| `556400ba4d4a` | 100 | 21 | 4000/4012/4014 | 0.0 / 4068.6 / 3863.7 | 0.00 / 0.02 / 0.10 | 4068.6 | 3863.7 |
| `552400212808` | 36 | 21 | 1000/1003/1004 | 0.0 / 4068.0 / 3875.7 | 0.00 / 0.06 / 0.26 | 4068.0 | 3875.7 |
| `555500531982` | 85 | 28 | 2000/2006/2008 | 0.0 / 4029.9 / 0.0 | 0.00 / 0.04 / 0.00 | 4029.9 | 0.0 |
| `555500531982` | 85 | 56 | 2000/2006/2008 | 0.0 / 4028.5 / 0.0 | 0.00 / 0.04 / 0.00 | 4028.5 | 0.0 |
| `556400ba4d4a` | 100 | 57 | 4000/4012/4014 | 0.0 / 13427.5 / 0.0 | 0.00 / 0.01 / 0.00 | 13427.5 | 0.0 |
| `556400ba4d4a` | 100 | 94 | 4000/4012/4014 | 0.52 / 9051.4 / 27.4 | 0.05 / 0.36 / 0.12 | 9050.9 | 26.8 |

The 31 rows are all main types with 800–4000 packets per segment; the table is in the script’s output order, and the largest dy/dp values are summarized in §7.1. The main candidates are the `556400ba4d4a` offsets 54/56/58/65/74/78/82/57/94/21, the `555500531982` offsets 14/23/26/27/30/31/39/42/55/56/59/63, the `556900335b4a` offsets 63/64/79, the `555c00e11080` offsets 26/31/63, the `552400212808` offsets 17/21, and the `553000f69c08` offset 21.

**Critical interpretation:** “XOR variance” is computed after `P[o] XOR P[6]`. A row with still XOR variance ~0 means the XOR-decoded byte is constant in still; it does **not** mean the raw byte is constant. For example, `555c00e11080:62/63` have raw fill 1.000 (every raw byte equals byte 6) but raw min/max 0/255 and std ~70 because byte 6 itself varies. The fill test below separates “copy of the key” from “constant in still”.

### 3.3 Fill test: bytes equal to byte 6

Only **3 offsets** have a high fill in still and near-zero fill in motion:

| Magic | Len | Off | n still/yaw/pitch | fill still | fill yaw | fill pitch |
|---|---:|---:|---:|---:|---:|---:|
| `556400ba4d4a` | 100 | 55 | 4000/4012/4014 | 0.998 | 0.000 | 0.071 |
| `555c00e11080` | 92 | 62 | 1000/1002/1004 | 1.000 | 0.068 | 0.050 |
| `555c00e11080` | 92 | 63 | 1000/1002/1004 | 1.000 | 0.068 | 0.050 |

“Fill” here means `P[o] == P[6]` (the byte-6 key/fill byte), not a constant value. In still, offsets 55 and 62/63 are copies of byte 6; because byte 6 varies 0–255, the raw min/max is 0/255 and std is ~70, even though the fill fraction is 0.998–1.000. In yaw/pitch, the copy relationship breaks and the offsets become data. This is a template/fill behavior, not a validated angle.

Per-type payload fill in still (offsets 10..L-1) shows the same template effect for fill-heavy types: `552a00fd8008` 0.844, `5544007b95c3` 0.914, `5520001a64c3` 0.909, `5520001a67c3` 0.909, `5520001a68c3` 0.909, `5520001a63c3` 0.820, `5510003784c3` 0.667, `55c0006f96c3` 0.643, `551200a61180` 0.500, `551100f3e1cd` 0.429, `55240021d1c3` 0.423, `551200a630ce` 0.251, `553000f69c08` 0.215, `5518004151c3` 0.207, `556900335b4a` 0.156, `55100037514a` 0.109, `555c00e11080` 0.088, `555500531982` 0.082, `556400ba4d4a` 0.080, and mostly <0.05 for the remaining high-entropy types (e.g., `552400212808` 0.002, `55b700b70080` 0.006, `554f00580080` 0.014, `554600ea0080` 0.017, `553c00bb0080` 0.020, `553f00ee0080` 0.019, `5566002b0080` 0.012, `554100840080` 0.018, `556b00a20080` 0.010, `554200d10080` 0.018, `5536005c0080` 0.023, `555c00e10080` 0.013, `555f00b40080` 0.012, `556000810080` 0.012, `555b008f0080` 0.012, `556400ba0080` 0.011, `555e00700080` 0.012, `555d00250080` 0.012, `553300a30080` 0.006).

### 3.4 The two motion-activated fields and their numeric failure

**`556400ba4d4a`, offset 55** (100 B, ~200/s):

| Segment | n | fill | min/max/mean/std | unique | ACF 2–5 s | Dominant FFT bin |
|---|---:|---:|---:|---:|---:|---:|
| still | 4000 | 0.998 | 0/255 / 147.9 / 54.5 | 180 | 0.382 @ 2.00 s | 0.4 Hz, power 75.17 |
| yaw | 4012 | 0.000 | 0/255 / 101.2 / 63.9 | 180 | 0.625 @ 2.00 s | 0.24925 Hz, power 193.0 |
| pitch | 4014 | 0.071 | 0/255 / 119.8 / 71.5 | 228 | 0.218 @ 4.98 s | 0.34878 Hz, power 787.7 |

The int16 LE pair at 55–56 is full-range in every segment: still −32591/24430/−8245.3/18525.9, yaw −32747/32734/−782.3/18784.9, pitch −32553/32667/9715.9/17153.3; BE is similar or full-range. A single byte with an 180–228-value alphabet and a full-range neighbor is not a small-angle channel.

**`555c00e11080`, offsets 62–63** (92 B, ~50/s):

| Segment | n | fill | min/max/mean/std | unique | ACF 2–5 s | Dominant FFT bin |
|---|---:|---:|---:|---:|---:|---:|
| still | 1000 | 1.000 | 0/255 / 125.3 / 70.4 | 254 | 0.584 @ 4.40 s | 0.25 Hz, power 977.6 |
| yaw | 1002 | 0.068 | 0/255 / 130.6 / 69.0 | 251 | 0.342 @ 4.40 s | 0.24950 Hz, power 325.5 |
| pitch | 1004 | 0.050 | 0/255 / 123.7 / 74.1 | 252 | 0.397 @ 4.36 s | 0.24900 Hz, power 564.9 |

Offsets 62 and 63 are nearly identical (fill and statistics match; correlation 0.99754 in the earlier probe). The int16 LE pair at 62–63 is full-range: still −32640/32639/−101.8/19719.9, yaw −32640/32637/372.6/20001.6, pitch −32636/32635/796.1/18906.6; BE is similar. In still the pair is a copy of the two key bytes; in motion it becomes a full-range pair. It is not a small-range angle.

**Why the ACF/FFT peaks are not accepted as 2–5 s head motion:** the peaks are present (0.625 @ 2.00 s for offset 55 yaw; 0.584 @ 4.40 s for 62/63 still), but they occur in single-byte or full-range int16 fields with no plausible scale, and the ACF/FFT peaks are not consistent across the three segments or between offsets (offset 55 yaw ACF 2.00 s but FFT 0.249 Hz ≈ 4 s period; 62/63 ACF ~4.4 s and FFT 0.25 Hz ≈ 4 s). The tick/packet structure and the 20 s window can produce such broad correlations. A validated 2–5 s head-motion channel would need a small-range or quaternion field with a stable scale; none was found.

### 3.5 Numeric validation: float32/int16/int32 and quaternions

Packet-aware strict scan (counts are offsets/positions, not records):

| Segment | f32 plausible (|v|<1e4, 4-aligned) | f32 quaternion | i16 plausible ([−1000,1000], all offsets) | i16 quaternion | i32 plausible ([−100000,100000]) | i32 quaternion |
|---|---:|---:|---:|---:|---:|---:|
| still | 0 / 396 | 0 | 43 / 1922 | 0 | 0 / 1858 | 0 |
| yaw | 0 / 396 | 0 | 43 / 1922 | 0 | 0 / 1858 | 0 |
| pitch | 0 / 437 | 0 | 47 / 2107 | 0 | 0 / 2039 | 0 |

Strict quaternion criteria: norm within ±1% of the expected scale (1 for float32, 32768 for int16, 2^31 for int32) in ≥90% of records, ≥2 components >0.1×scale in ≥90% of records, and norm IQR <1% of scale. **Zero quaternion candidates** in any type/segment/encoding. The whole-file float32 quaternion scan (every byte offset, components in [−1,1], norm 0.99–1.01) finds 98/76/62 candidates in still/yaw/pitch, but **all 98/76/62 are axis-aligned or trivial** (≥2 components >0.1: 0 nontrivial). No float32 field is plausible at a 4-aligned offset (0/396–437).

The 43 int16 “plausible” positions are all header constants, not motion data: offset 1 is the packet length (100, 16, 85, 42, 36, 192, 105, 92, 48, 18, 68, 24, 79, 70, 60, 63, 183, 17, 102, 32, 65, 107, 66, 54, 92, 95, 96, 91, 100, 94, 93, 173), and offsets 2/3 are fixed values (e.g., −768, 88, 234, 187, 238, 43, 132, 162, 209, 92). They are identical across all three segments (std 0). The i32 plausible count is 0. There is no angle field confined to a small signed range.

The 31 XOR-differential rows were also checked directly: their int16 LE/BE neighbor pairs span near ±32,767 with std 10k–20k (e.g., `556400ba4d4a:54` LE −32136/32761/12140/3321; `555500531982:55` −32707/32595/18298/1950; `555c00e11080:62` −32640/32637/20002/830), and the float32 at the offset is not plausible (|v|>100 or non-finite). None is a small-range angle or quaternion.

## 4. Compression/encryption indicators

### 4.1 Whole-file and per-type payload compression

| Segment | Entropy | zlib-9 ratio | LZMA-6 ratio | Zero fraction | 0xFF fraction | Unique | Block entropy median |
|---|---:|---:|---:|---:|---:|---:|---:|
| still | 7.923599 | 0.7400 | 0.5915 | 0.017944 | 0.003210 | 256 | 7.5230 |
| yaw | 7.914484 | 0.7656 | 0.6475 | 0.018726 | 0.004451 | 256 | 7.5233 |
| pitch | 7.912351 | 0.7632 | 0.6448 | 0.018752 | 0.003937 | 256 | 7.5183 |

Per-type payload (offsets 10..L-1) for the main types:

| Magic | Len | Segment | n | Entropy | zlib-9 |
|---|---:|---|---:|---:|---:|
| `556400ba4d4a` | 100 | still | 4000 | 7.993 | 0.86 |
| `556400ba4d4a` | 100 | yaw | 4012 | 7.985 | 0.93 |
| `556400ba4d4a` | 100 | pitch | 4014 | 7.983 | 0.92 |
| `55100037514a` | 16 | still | 4000 | 7.700 | 0.59 |
| `55100037514a` | 16 | yaw | 4012 | 7.688 | 0.59 |
| `55100037514a` | 16 | pitch | 4014 | 7.697 | 0.59 |
| `555500531982` | 85 | still | 2000 | 7.973 | 0.81 |
| `555500531982` | 85 | yaw | 2006 | 7.965 | 0.90 |
| `555500531982` | 85 | pitch | 2008 | 7.972 | 0.90 |
| `552a00fd8008` | 42 | still | 1000 | 6.801 | 0.12 |
| `552a00fd8008` | 42 | yaw | 1003 | 6.814 | 0.12 |
| `552a00fd8008` | 42 | pitch | 1004 | 6.806 | 0.12 |
| `552400212808` | 36 | still | 1000 | 7.962 | 1.00 |
| `552400212808` | 36 | yaw | 1003 | 7.964 | 1.00 |
| `552400212808` | 36 | pitch | 1004 | 7.960 | 1.00 |
| `55c0006f96c3` | 192 | still | 1000 | 7.537 | 0.37 |
| `55c0006f96c3` | 192 | yaw | 1003 | 7.421 | 0.36 |
| `55c0006f96c3` | 192 | pitch | 1003 | 7.363 | 0.36 |
| `556900335b4a` | 105 | still | 1000 | 7.886 | 0.83 |
| `556900335b4a` | 105 | yaw | 1003 | 7.891 | 0.79 |
| `556900335b4a` | 105 | pitch | 1003 | 7.877 | 0.78 |
| `555c00e11080` | 92 | still | 1000 | 7.994 | 0.94 |
| `555c00e11080` | 92 | yaw | 1002 | 7.992 | 0.96 |
| `555c00e11080` | 92 | pitch | 1004 | 7.990 | 0.96 |
| `553000f69c08` | 48 | still | 800 | 7.957 | 0.80 |
| `553000f69c08` | 48 | yaw | 803 | 7.942 | 0.80 |
| `553000f69c08` | 48 | pitch | 803 | 7.921 | 0.81 |

The motion-active high-entropy types (`556400ba4d4a` 0.86–0.93, `555c00e11080` 0.94–0.96, `555500531982` 0.81–0.90, `556900335b4a` 0.78–0.83, `553000f69c08` 0.80–0.81) are poorly compressible; `552400212808` is essentially incompressible (1.00, entropy 7.96); `552a00fd8008` is the exception (0.12, entropy 6.80) because its payload is a fill/template. This is consistent with per-type encoding: some payloads are template/fill-heavy, others high-entropy.

### 4.2 Container magic, CRC, and timestamp-like fields

Standard magic counts in `phase7-still.bin`: zlib `78 01` 5, zlib `78 9c` 11, zlib `78 da` 3, gzip `1f 8b` 11, xz `fd 37 7a` 0. These are chance-level isolated byte pairs, not valid streams: no zlib/gzip decompression succeeds (`zlib_ok=0` in the payload scan), and the zlib/gzip ratios are mostly >1 (expansion) for the high-entropy types. The occasional markers are not a container.

CRC-like test: common CRC8/CRC16/CRC32 polynomials with all refin/refout/xorout combinations, field zeroed at widths 1/2/4/16, whole-payload and payload-only ranges, >90% agreement. **No hits** in the main types checked, including `556400ba4d4a` field 55 width 1 and `555c00e11080` field 62 width 2 (`hits=none`). The CRC routine was verified against the standard test vectors (`CRC8-ATM` 0xF4, `CRC16-CCITT-FALSE` 0x29B1, `CRC16-XMODEM` 0x31C3, `CRC16-KERMIT` 0x2189, `CRC16-IBM-ARC` 0xBB3D, `CRC16-MODBUS` 0x4B37, `CRC32-ISO-HDLC` 0xCBF43926), so the negative is not a tooling artifact. A valid CRC could still exist with an unknown polynomial/algorithm or a non-zeroed field, but no common variant fits.

Timestamp-like fields: the u16 LE tick at offsets 7–8 is monotonic (ratio 1.000) for every type and increments by the type’s sample interval; it is the only clear timestamp-like field. No other monotonic u32/u64 timestamp was found. The device clock jumps, so host timestamps are not used for alignment; files are chosen by name only.

## 5. Growth rates: does movement change the rate?

| Segment | raw_span | dt (s) | raw rate (B/s) | bin rate (B/s) | pre-roll | tail drop |
|---|---:|---:|---:|---:|---:|---:|
| still | 1,211,412 | 20.061264 | 60,385.628 | 60,231.500 | 978 | 4,070 |
| yaw | 1,215,508 | 20.059651 | 60,594.674 | 60,440.534 | 984 | 4,076 |
| pitch | 1,211,098 | 20.062787 | 60,365.391 | 60,431.085 | 3,094 | 1,776 |

Raw rate spread: min 60,365.391, max 60,594.674, mean 60,448.564, percent 0.3793%. The ~20 s packet counts differ by only a few per type (e.g., 4000/4012/4015; 1000/1003/1004), so movement does not change the append rate; the small differences are capture boundaries and the ~2 s onset. The bin rates are slightly lower than raw because of the 4096 alignment/trim.

## 6. Phase 6 vs Phase 7 packet census

Phase 6 (mincount=5): 34 types, 14,457/14,401/14,457 packets, zero resyncs. Phase 7: 40 types, 17,290/17,346/17,348 packets, zero resyncs. The main-type payload deviation (bytes != byte 6, offsets 10..L-1) shows the Phase 7 screen-on/linked state changes the fill pattern:

| Magic | Len | Seg | n6 | dev6/bytes6 | frac6 | n7 | dev7/bytes7 | frac7 |
|---|---:|---|---:|---:|---:|---:|---:|---:|
| `556400ba4d4a` | 100 | still | 4020 | 28,108 / 361,800 | 0.078 | 4000 | 331,248 / 360,000 | 0.920 |
| `556400ba4d4a` | 100 | yaw | 4006 | 28,003 / 360,540 | 0.078 | 4012 | 331,633 / 361,080 | 0.918 |
| `556400ba4d4a` | 100 | pitch | 4021 | 28,108 / 361,890 | 0.078 | 4014 | 331,520 / 361,260 | 0.918 |
| `55100037514a` | 16 | still | 4020 | 20,070 / 24,120 | 0.832 | 4000 | 21,390 / 24,000 | 0.891 |
| `55100037514a` | 16 | yaw | 4006 | 19,991 / 24,036 | 0.832 | 4012 | 16,048 / 24,072 | 0.667 |
| `55100037514a` | 16 | pitch | 4021 | 20,070 / 24,126 | 0.832 | 4014 | 16,077 / 24,084 | 0.668 |
| `555500531982` | 85 | still | 2010 | 38,143 / 150,750 | 0.253 | 2000 | 137,753 / 150,000 | 0.918 |
| `555500531982` | 85 | yaw | 2003 | 38,008 / 150,225 | 0.253 | 2006 | 138,017 / 150,450 | 0.917 |
| `555500531982` | 85 | pitch | 2010 | 38,143 / 150,750 | 0.253 | 2008 | 138,182 / 150,600 | 0.918 |
| `55c0006f96c3` | 192 | still | 1005 | 66,278 / 182,910 | 0.362 | 1000 | 64,930 / 182,000 | 0.357 |
| `55c0006f96c3` | 192 | yaw | 1001 | 65,938 / 182,182 | 0.362 | 1003 | 65,127 / 182,546 | 0.357 |
| `55c0006f96c3` | 192 | pitch | 1005 | 66,210 / 182,910 | 0.362 | 1003 | 65,218 / 182,546 | 0.357 |
| `556900335b4a` | 105 | still | 1006 | 59,232 / 95,570 | 0.620 | 1000 | 80,172 / 95,000 | 0.844 |
| `556900335b4a` | 105 | yaw | 1002 | 59,021 / 95,190 | 0.620 | 1003 | 73,313 / 95,285 | 0.769 |
| `556900335b4a` | 105 | pitch | 1005 | 59,209 / 95,475 | 0.620 | 1003 | 72,778 / 95,285 | 0.764 |
| `552a00fd8008` | 42 | still/yaw/pitch | 0 | — | — | 1000/1003/1004 | 4,994–5,017 / 32,000–32,128 | 0.156 |
| `552400212808` | 36 | still/yaw/pitch | 0 | — | — | 1000/1003/1004 | 25,939–26,012 / 26,000–26,104 | 0.996–0.998 |
| `555c00e11080` | 92 | still/yaw/pitch | 0 | — | — | 1000/1002/1004 | 74,789–76,966 / 82,000–82,328 | 0.912–0.935 |
| `553000f69c08` | 48 | still/yaw/pitch | 0 | — | — | 800/803/803 | 23,875–24,016 / 30,400–30,514 | 0.785–0.787 |

The user’s “~323k deviating bytes vs ~20k in Phase 6” for `556400ba4d4a` is confirmed in magnitude: Phase 7 still has **331,248** deviating payload bytes (0.920) vs Phase 6 **28,108** (0.078); yaw 331,633 vs 28,003; pitch 331,520 vs 28,108. The “~20k” is 28,108, and the “~323k” is 331k; the measured values are slightly higher than the rounded figures. The other main types also change: `555500531982` 0.253→0.918, `556900335b4a` 0.620→0.844 (still) / 0.769/0.764 (yaw/pitch), `55100037514a` 0.832→0.891 still but 0.667/0.668 yaw/pitch, while `55c0006f96c3` is essentially unchanged (0.362→0.357). Four types (`552a00fd8008`, `552400212808`, `555c00e11080`, `553000f69c08`) are absent from the Phase 6 mincount=5 table and are new/stable in Phase 7 with high deviation (0.156, 0.996–0.998, 0.912–0.935, 0.785–0.787).

## 7. Conclusion

### 7.1 Demonstrated facts

1. All three `.bin` files match their JSON lengths and SHA-256, are 4096-aligned, and have length identity; pre-roll/tail drops are 978/4,070 (still), 984/4,076 (yaw), 3,094/1,776 (pitch).
2. The raw stream is not a fixed-stride record layout: R(s) ≈ s for s = 16…8192 in all three segments; autocorrelation has no strong periodic lag (top still lag 990, r = 0.0921).
3. The data is a multiplexed packet log: 40 types at `mincount=5` (47 at `mincount=1`), 17,290/17,346/17,348 packets, zero resyncs, 6-byte magics `55 xx 00 yy zz ww`, 10-byte header, per-type fixed length 17–192 (one 173 B outlier), u16 LE tick at 7–8 monotonic with increments 75…54,464, mode byte 110/111/112 (113 for the 173 B outlier), and packet starts mod 4096 uniform (4,043 unique, mean 2050).
4. Raw offsets: 0 with still change <0.2 and motion change >0.5; 0 offsets with still change <0.05; still change min 0.8957 / median 0.9954 / max 1.0. No raw field is constant in still and populated in motion.
5. XOR with byte 6: 31 offsets with still change <0.2 and yaw or pitch change >0.5 (still XOR variance 0.0–506.60, most <100). The top effect sizes are 13,427.5 (yaw, `556400ba4d4a:57`, pitch 0), 9,050.9 (yaw, `:94`), 6,065.3 (yaw, `:54`), 5,858.6 (`:58`), 5,496.3 (`:56`), 5,352.7 (`:65`), 5,006.5 (`:74`), 4,800.1 (`:82`), 4,754.1 (`555500531982:59`), and 4,121.0 (`555c00e11080:63`).
6. Only 3 fill-active offsets: `556400ba4d4a:55` (fill still 0.998 / yaw 0.000 / pitch 0.071) and `555c00e11080:62/63` (1.000 / 0.068 / 0.050). These are copies of byte 6 in still, not constant bytes; in motion the copy relationship breaks.
7. Numeric validation: 0 f32 quaternion candidates, 0 i16 quaternion candidates, 0 i32 quaternion candidates under the strict ≥90% norm/component/IQR criteria; the whole-file f32 quaternion scan has 98/76/62 candidates, all axis/trivial, 0 nontrivial; f32 plausible 0/396–437; i16 plausible 43/1922–2107 but all are header constants (length/type/constant fields, std 0); i32 plausible 0/1858–2039. The 31 XOR rows’ int16 pairs are full-range (±32,767, std 10k–20k) and their f32 fields are not plausible.
8. Compression/encryption: entropy 7.912–7.924; zlib-9 0.740–0.766; LZMA-6 0.592–0.648; per-type payload entropy 6.801–7.994 and zlib-9 0.12–1.00; standard magic counts are chance-level (zlib 5/11/3, gzip 11, xz 0); no valid zlib/gzip decompression; no common CRC hit in the motion-activated fields (all CRC test vectors pass). The motion-active high-entropy types are poorly compressible (0.78–0.96), while the fill-heavy `552a00fd8008` is compressible (0.12) and `552400212808` is incompressible (1.00).
9. Growth: raw 60,365.391–60,594.674 B/s (mean 60,448.564, spread 0.3793%); bin 60,231.500–60,440.534 B/s. Movement does not change the append rate; packet counts differ by a few per type.
10. Phase 6 vs 7: 34→40 types and 14,457/14,401/14,457→17,290/17,346/17,348 packets; `556400ba4d4a` payload deviation 0.078→0.920 (28,108→331,248 bytes still), `555500531982` 0.253→0.918, `556900335b4a` 0.620→0.844/0.769/0.764, `55100037514a` 0.832→0.891 still but 0.667/0.668 yaw/pitch, `55c0006f96c3` 0.362→0.357; four new types appear.

### 7.2 Inferences

- The stream is a multiplexed, multi-rate log with fixed packet lengths and a tick, not a single pose record stream. The tick and mode byte are the clearest headers; payloads are per-type and not uniformly formatted.
- Byte 6 behaves as a per-packet key/fill byte. The fill-heavy and copy-of-key offsets are template behavior; the 31 XOR-differential offsets are fields that are constant after XOR in still and change in motion. They are the best motion-correlated candidates, but none is a validated numeric pose field.
- The high-entropy, poorly compressible payloads are consistent with per-type encoding (custom delta/RLE/fixed-point/compression) or encryption/obfuscation. The clear headers, tick, mode, and copy-of-key behavior argue against whole-stream encryption; payload-level encryption/compression remains plausible.
- The ACF/FFT peaks at 2–5 s / ~0.25 Hz are real correlations in the motion-activated bytes, but they are not validated as head-motion cycles because the fields lack a plausible scale and the peaks are inconsistent across segments/offsets. They may reflect packet/tick periodicity, the 20 s window, or a slow status/encoding pattern.

### 7.3 Unknowns

- The exact payload encoding (compression algorithm, encryption scheme, delta/RLE/fixed-point format, or a mix), and whether the high-entropy fields are encrypted or merely compressed/encoded.
- The channel-to-physics mapping and the role of the 31 XOR-differential offsets; whether any is a checksum/status field, a compressed sample, or an encoded angle.
- The tick epoch/semantics and the exact sample-rate interpretation of the 75/150/300/375/1500/3000/7500/15000/30300/30600/54464 increments (the ~15,000 ticks/s figure is from Phase 6, not independently confirmed here).
- The meaning of the rare types (1–20 packets) and the single 173 B packet; whether they are real channels or coincidental magic matches.
- Whether the device applies a transformation (e.g., a different key per packet, a rolling XOR, or a per-packet nonce) that prevents a static byte-6 XOR from decoding the high-entropy fields.

### 7.4 Ranked explanations (evidence for/against)

1. **Multiplexed multi-rate log with per-type encoded/compressed/encrypted payloads (strongest).** For: fixed per-type lengths, 6-byte magics, 10-byte header, tick/mode, zero resyncs, uniform packet starts, high entropy, no valid compression/CRC, motion-activated fields, and the Phase 6/7 census change. Against: no decoder/key available; the exact encoding is unknown.
2. **Custom delta/RLE/fixed-point or per-packet compression/encoding (possible).** For: fill/template/copy-of-key structure, compressible `552a00fd8008` (0.12), high entropy in other types, and the fact that a static XOR leaves high-entropy residuals. Against: no small-range angle or quaternion is recovered; the motion-activated fields are full-range bytes/pairs; a delta/RLE format would normally leave more structure.
3. **Encryption/obfuscation (plausible but unproven).** For: entropy near 8, no valid zlib/gzip/xz, no common CRC, and high-entropy residuals after XOR. Against: the clear headers/tick/mode and the copy-of-key behavior suggest payload-level encryption (or encoding) rather than whole-stream encryption; the 31 motion-activated bytes would then be encrypted data, not a raw angle.
4. **Plain fixed-stride raw fixed-point quaternion/angle (ruled out).** Against: R(s) ≈ s, no fixed-stride layout, 0 raw offsets with the still-constant/motion-varying pattern, no small-range angle, and no quaternion with norm ~1 across records.
5. **Simple XOR with byte 6 only as a full decode (ruled out as a complete decode).** For: it reveals 31 motion-activated bytes and the copy-of-key template. Against: it leaves high-entropy fields, yields only full-range int16 pairs, and produces no plausible angle/quaternion; byte 6 is a key/fill byte, not a complete XOR key.

### 7.5 Smallest next experiment

Capture **unaligned full 20 s still/yaw/pitch dumps** (not 4096-aligned slices) with the **device command log** and a **known-angle calibration sweep**: e.g., rotate the goggles/head to a few fixed angles at known times, hold each briefly, and repeat; include a screen-off/unlinked control to separate session-active payload from link/session state. Then:

1. Reparse with the 40-type table (and 47 at `mincount=1`), align packets by the 7–8 tick (not host time), and redo the per-type/per-offset raw and XOR-with-byte-6 differential.
2. For every motion-activated offset, test whether it is a small-range int16/float32 angle or a quaternion with norm ~1 across records; use the calibration sweep to establish scale/linearity (e.g., fit value vs known angle, check residual and monotonic response).
3. If a field responds linearly to known angles and has a plausible range, it is a pose candidate; if it only changes status/checksum-like or is nonlinear/high-entropy, it is likely not a direct pose channel.
4. Re-run the CRC/compression scan on the calibration captures; if a known-angle segment yields a constant CRC/compression header, that may identify the encoding.
5. Keep the negative-result discipline: do not invent a layout. If no calibration response appears, the motion-activated bytes are most likely status/checksum/encoded data, and the next step is to obtain the encoder/key or a full unaligned dump with the command log.

This is the smallest experiment that can discriminate “real pose channel” from “encoded/status/checksum field” without a device-side decoder.

## 8. Files created and reproducibility

- `C:\Users\<user>\N3-headtracking-study\PHASE7.md` — this report.
- `C:\Users\<user>\N3-headtracking-study\phase7-analysis.py` — self-contained analysis script (numpy-only, prints all sections, writes no files, exits 0; 292 stdout lines plus a benign stderr warning). It verifies metadata/hashes, basic structure/entropy/R(s)/autocorrelation, packet census/type table, raw and packet-level raw/XOR differentials, fill and motion-activated fields, strict numeric/quaternion scans, CRC and compression indicators, growth rates, and the Phase 6 vs Phase 7 census.
- Read-only inputs: `phase7-still.bin/.json`, `phase7-yaw.bin/.json`, `phase7-pitch.bin/.json`; `phase7-segment.py`; `phase6-analysis.py`; `PHASE6.md`; `phase6-*.bin/.json` (and the older `phase6-capture.json`, which does not match the bins and was not used). No `.bin`/`.json` or earlier report was modified.

**Key parameters:** `mincount=5` (40 types) and `mincount=1` (47 types); strides 16–512 plus targeted 26/52/104/156/208/260/312; XOR key byte 6; int16 LE/BE (`<i2`/`>i2`); float32 LE (`<f4`); quaternion norm bands 0.99–1.01 (f32) and 0.99–1.01×32768 / 2^31 (i16/i32), with ≥90% record fraction, ≥2 components >0.1×scale, and IQR <1% of scale; CRC8/16/32 common polynomials with all refin/refout/xorout, zeroed fields, widths 1/2/4/16, >90% agreement, and standard test vectors; zlib-9 and LZMA-6 ratios; ACF max lag 5 s; dominant FFT bin; 4096-byte block entropy; `55 xx 00 yy zz ww` magic and 10-byte header. The script’s benign `RuntimeWarning: invalid value encountered in cast` is filtered by `isfinite`.

**Limitations:** only three ~1.05 MB, 4096-aligned, ~20 s slices; no device access, no key/encoder, no unaligned full dump; device clock jumps and the ~2 s movement onset; the negative result is confined to these captures and the tested encodings/CRC variants. A negative result here does not prove the device never emits a pose stream; it shows that these slices contain no parsable pose/orientation stream under the tested hypotheses.