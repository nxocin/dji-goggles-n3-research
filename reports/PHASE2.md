# DJI Goggles N3 Head Tracking — Phase 2

## Executive summary

- Phase 2 read the local phase-1 report (`REPORT.md`) and the four exact allowed URLs: `docs/HEADTRACKING_PRELOG.md`, `src/openn3display/headtracking.py`, `tools/read_headtracking.py`, and `tests/test_headtracking.py`, all pinned to commit `7e498292922e3ebcf091c7e78a853341dc157af9`. No other URL was opened, no link was followed, no device or ADB command was run, nothing was installed, and no repository code or test was executed. Only `PHASE2.md` was created.
- The prelog is a substantial addition to phase 1, and it changes several claims rather than merely adding detail. It supplies measured GFLY numbers (12.79–12.90 fresh poses/s with the preview off; 199.28 records/s from a 10.101 s file-size snapshot yielding 2,013 quaternion records; 184.095 diagnostic events/s; 6,032 valid poses in a 30.1405 s rotation window giving 200.10 orientation changes/s), a five-row observed M7 outbound-traffic table, static binary offsets for `latency`, profile selection, RPC forwarding and burst selection, and an explicit statement that the 50 ms trial never measured 50 ms because event-client creation failed with `-1001`.
- **The prelog does not contain the 100 Hz / 99.85 Hz quaternion figure at all.** That figure remains an issue-#17 comment only. The prelog instead gives 199.28 records/s inside GFLY and 200.10 orientation changes/s in a rotation trial. The three ~200-class figures (199.28, 200.10, and the earlier ~200 estimate from 19,205 ticks in phase 1) are differently derived and are not stated to be the same flow.
- The prelog reframes response `03`. Phase 1 recorded the local document's gloss that the standalone `0x15`/`0x51` probe was "rejected when no drone / AR session is linked." The prelog says the standalone subscription returned `0x03` "when the transform-tree readiness flag was clear," that a local switch can also suppress tree processing, and that "the response alone does not establish a drone requirement." The "no drone" reading is therefore no longer supported as the primary explanation.
- The prelog's only pose parse of GFLY is quaternion-based: appended bytes were parsed as "2,013 complete quaternion records with distinct device timestamps," and the rotation window held "6,032 valid GFLY poses" that were normalized and sign-aligned. No record layout, offset, quaternion order, roll policy, or reference frame is given. Whether the six-byte frames and the GFLY quaternion records are the same stream remains unstated, and the task-level correction stands: no allowed source proves that link.
- The code is a pure offline decoder. `headtracking.py` defines `_FRAME = Struct("<BhhB")` (6 bytes: marker `B`, signed `h` yaw, signed `h` pitch, unsigned `B` mode) and `iter_samples()`, which buffers short reads, raises `ValueError("truncated head-tracking frame")` on EOF before a full frame, raises `ValueError("expected 0xFF at the head-tracking frame boundary")` on a bad marker, and stamps each sample with `monotonic_ns()` taken after the frame is assembled. `read_headtracking.py` emits one JSON object per line with exactly four fields (`yaw_raw`, `pitch_raw`, `mode`, `received_monotonic_ns`), flushed, from a file argument or stdin (`-`), exiting 1 on `OSError` or `ValueError`. There is no device, socket, ADB, subprocess, live producer, or transport-header handling anywhere in either file.
- The five collected test items (2 + 2 + 1 parametrization) match the PR's "five focused pytest cases": signed extremes, short reads, bad marker, truncation, and CLI JSON Lines from stdin. They prove decoder mechanics on synthetic bytes only. They prove nothing about device framing, rates, units, signs in reality, or the GFLY record format.
- Biggest remaining unknown, unchanged in kind and slightly sharpened: whether any passive, PC-facing, full-3DOF pose stream exists at all, and why the documented internal rate (~199 records/s inside GFLY) and the documented PC-visible rate (~13 fresh poses/s) differ by roughly a factor of 15. No allowed source explains that gap.

## Sources actually read

1. `C:\Users\<user>\N3-headtracking-study\REPORT.md` — local phase-1 report, read in full (217 lines, 39,231 bytes, not truncated). This is the only local file in scope for phase 2.
2. `https://github.com/nitinbngowda/OpenN3Display/raw/7e498292922e3ebcf091c7e78a853341dc157af9/docs%2FHEADTRACKING_PRELOG.md` — retrieved in full via `web_extract`. No line numbers were provided by the retrieval, so citations below use exact section headings and short quotes.
3. `.../src%2Fopenn3display%2Fheadtracking.py` — retrieved in full. The retrieval supplied the file body and the pinned branch/commit header; no line numbers were provided, so citations use function and constant names.
4. `.../tools%2Fread_headtracking.py` — retrieved in full, same citation convention.
5. `.../tests%2Ftest_headtracking.py` — retrieved in full, same citation convention.

Limits observed: no other URL was opened and no link inside any page was followed. In particular, the prelog's link to `HARDWARE_AND_HEADTRACKING.md` (cited as "Hardware census, §5") was **not** fetched, and that file is not an allowed source. All hardware-census content in this report therefore comes only from the phase-1 report's reading of that document and from the prelog's one-sentence summary of it, not from the document itself. No terminal command was run against a device, ADB, USB, the repository, or a package manager; nothing was installed; no script was executed; `REPORT.md` and `OpenN3Display` were not modified.

## What HEADTRACKING_PRELOG.md adds

Status header: "research paused, 2026-12-19." It states the harness "decodes copies of six-byte messages supplied by the caller," that "Live capture and Fast integration remain open," and points to the `burst_size: 0` proposal and "where testing stopped."

**Evidence table and the 13/s / 78 ms / 200/s / 184/s set.**

The prelog's `## Evidence` table has four rows:

| Path | Rate | Evidence |
| --- | --- | --- |
| GFLY flight log to PC via ADB | ~13 Hz (median gap ~78 ms) | **PROVEN** with stock firmware 01.00.0900. Timed runs with the preview off measured 12.79–12.90 fresh poses/s. |
| Consecutive pose records inside GFLY | 199.28 records/s | **PROVEN** on this run. Two size snapshots of the same active file spanned 10.101 s on the host monotonic clock. Parsing the appended byte range yielded 2,013 complete quaternion records with distinct device timestamps. |
| M7 to recorder | 184.1 diagnostic events/s | **OBSERVED** in flight 0265. Pose count and freshness per event are unknown. |
| Live pre-log source | Unknown | **OPEN**. A passive capture is needed to measure the fresh sample rate on the PC. |

The prose immediately after the table adds the distinction the phase-1 report also drew, but more precisely: "The device timestamps describe the spacing of records inside GFLY. The ADB measurement describes when fresh poses became visible to the PC as the file grew."

- 13/s cluster: a separate 10 s live test gave "85.17 polls/s yielded 13.43 new latest poses/s," with "median host gap ... 77.0 ms, p95 was 140.6 ms and the maximum was 205.6 ms." A second 10 s run with "a persistent ADB session repeatedly read the last 1,024 bytes without a deliberate delay" gave "175.79 reads/s yielded 12.88 new latest poses/s (median gap 76.5 ms, p95 142.0 ms)." The prelog concludes: "Faster GFLY polling did not increase fresh pose delivery on this run." Arithmetic check: 1/0.0770 s ≈ 12.99 Hz and 1/0.0765 s ≈ 13.07 Hz, so the median gap and the stated rate are mutually consistent as arithmetic.
- 200/s cluster: 2,013 records over 10.101 s is 199.29/s, matching the table's 199.28. Separately, "A 30.1405 s window contained 6,032 valid GFLY poses with distinct timestamps. After normalizing each quaternion and aligning its sign to its predecessor, all 6,031 adjacent pairs had a nonzero angular difference (200.10 changes/s). Of these, 6,027 exceeded 0.01 degrees (199.96/s) and 4,659 exceeded 0.1 degrees (154.58/s)." Arithmetic check: 6,031/30.1405 = 200.10. The prelog then limits the claim: "These counts describe the recorded orientation. Live delivery before file buffering remains open."
- 184/s: the table says 184.1 diagnostic events/s, OBSERVED in flight 0265, with "Pose count and freshness per event are unknown." The `### M7 outbound traffic` section supplies the derivation: 470,307 events over 2,554.7 s, including 466,820 reporting 317 bytes; median gap 6.16 ms, p95 10.21 ms, maximum 59.77 ms; "Only 0.43% of gaps were between 4 and 6 ms." 470,307/2,554.7 = 184.09. The prelog warns: "The metadata cannot establish how many new orientations reached the PC."
- What is absent: the prelog never mentions 100 Hz or 99.85 Hz, never mentions 19,205 ticks, and never states that any two of 199.28, 200.10, and the earlier ~200 estimate are the same stream. The prelog also does not give an internal rate for the six-byte frame or for the 11-byte push.

**How poses were obtained or parsed from GFLY.**

Stated methods, all short:

- Appended-byte parse: "Parsing the appended byte range yielded 2,013 complete quaternion records with distinct device timestamps."
- Rotation trial: a 30.1405 s window with "6,032 valid GFLY poses with distinct timestamps," each quaternion "normaliz[ed]" and its "sign ... align[ed] to its predecessor," then pairwise angular differences computed.
- PC visibility: repeated reads of "the last 1,024 bytes," counting "new latest poses."

Not stated: the GFLY record layout, field offsets, widths, quaternion order, sign convention, reference frame, whether roll is present and how it is handled, whether a device timestamp is per-record or per-block, what "distinct" means at byte level, how the appended range was delimited, or how "new latest poses" was detected from a 1,024-byte tail. The prelog says only that the counts "describe the recorded orientation." A practical consequence: the parse succeeded, but the parser is not described and is not part of the allowed sources, so the 199.28/s and 200.10/s figures cannot be independently recomputed from the allowed material.

**Channel census.**

The prelog's census is not a census of bus channels. It has two separate pieces:

1. `### Shared memory census (PROVEN for this session)` — the ADB shell could read `/proc/sysvipc/shm`, listing keys `0xda000000` (4,208,640 bytes, 15 attachments) and `0xda000101` (288 bytes, four attachments), "both created by PID 306." The prelog is explicit: "These metadata do not identify their contents or all attached processes. The collector PID's maps and fd directory were inaccessible." The DLS channel configuration "lists only the file output," and "Neither segment has been linked to GFLY or tested for pose cadence."
2. `### M7 outbound traffic` — an observed table of five destination/command/reported-length pairs over five diagnostic files from flight 0265: recorder `0x1d02` / `0x0300d7` / 3–317 bytes / 184.095 per s; `0x1c01` / `0x00004b` / 0 bytes / 4.991; `0x1c01` / `0x150034` / 1 or 3 bytes / 1.993; UI `0x1c00` / `0x0d0002` / 34 bytes / 0.999; `0x0200` / `0x06001e` / 48 bytes / 0.998. The method is stated: "The scan matched 512,350 candidate M7 records over 2,554.7 s. For each destination, command and reported length, we kept the observer with the most records to reduce double counting across hops. This can miss partial observations and retain retries. Diagnostics may omit other transports."

Notable gaps in that table: `0x150031` and `0x150032` — the IDs the issue #17 comment says control attitude forwarding and carry the 26-byte quaternions — do **not** appear. `0x150034` appears instead, at 1–3 bytes and ~1.99/s. The 48-byte `0x06001e` row is a ~1/s diagnostic event, not a pose stream, and must not be read as one. The prelog does not explain `0x00004b` (0 bytes), `0x150034` (1–3 bytes), `0x0d0002` (34 bytes), or `0x06001e` (48 bytes). It also does not say whether the 184.095/s recorder events are the same flow as the 199.28/s pose records; it says pose count and freshness per event are unknown.

**GFLY file/path, recorder mechanics, burst_size, profile selection, event client.**

- File/output identity: the stock profile in `/system/etc/dji.json` "routes `gls_fly_rtos` (RTOS RPC, host type 25, index 2) through `gls_flyctrl_rpc` to a single file output, `gls_fly_ctrl`. The stock logs confirm that the recorder opens this channel. The framework registers command set 3, ID 0xd7 in its MCU RPC setup." The observed recorder row is therefore consistent with `0x0300d7` (command set 3, ID 0xd7).
- `burst_size: 0`: described as a "Proposed change to `dji_blackbox` — `burst_size: 0` (OPEN on hardware)." The goal is "to make a partial block visible sooner so the PC can read a newer pose." The stock GFLY file "grew in median steps of 4,096 bytes." The proposal edits one field in the `file` object of output `gls_fly_ctrl` (prefix `GFLY`) in a temporary copy of the normal `/system/etc/dji.json` profile:

```diff
  "cache_size": 2048,
- "burst_size": 4
+ "burst_size": 0
```

"Keep the 2 MiB cache, the `gls_flyctrl_rpc` channel's `latency: 200` and all other outputs unchanged. The debug profile uses 128 KiB and is not the baseline. Stock GFSK and CRASH set both cache and burst to zero, so they do not validate the proposed combination."

- Offline replay result: "The writer checks the burst threshold when deciding whether to signal a write (0x26121c). A separate decision selects how many bytes to write (0x25d878–0x25d8c0). With the stock cache and the special flush flag clear, every positive burst tested rounds down to whole 4 KiB blocks. Zero selects all available bytes." The table: 256 → 0/256; 1,024 → 0/1,024; 2,048 → 0/2,048; 4,095 → 0/4,095; 4,096 → 4,096/4,096; 5,120 → 4,096/5,120 (columns are "Selected with burst 4, 2 or 1 KiB" and "Selected with burst 0"). Limits stated: "The replay covered byte selection only. It did not measure when the writer runs or when the PC can read a complete pose. Smaller writes could increase CPU and storage activity. The 184 RPC events/s and 200 recorded pose changes/s do not predict the live rate with this setting."
- Profile selection: the recorder's getopt string is `hfl:v:` and "has no config-path switch." In `bb_json_initialize` (0x23e644–0x23e760), "a missing per-name system profile permits the `DJI_JSON` environment fallback. A matching `/data/dji/cfg/en_dls_json_<name>` marker can select the stock debug DLS profile instead. On this unit no matching marker was listed, and the regular `/system/etc/dji.json` also sets the goggles RPC latency to 200. Selection of a temporary profile by the running init-managed recorder remains untested."
- Event client: in the 50 ms trial, "The retained exit trace shows that event-client creation failed with `-1001` in `bb_start_event`. Two shared-memory permission errors preceded the failure. Their causal role is unknown." The unresolved dependency is stated plainly: "The unresolved startup dependency is getting the official recorder to select a temporary profile while retaining its event client. `BLACKBOX_JSON` selects the daemon configuration. The GFLY output belongs to the separate framework profile. The stock service exposes no confirmed override for that profile. A successful menu launch does not validate recorder startup."
- RPC payload forwarding: the MCU RPC forwarding routine at 0x253920 "passes a pointer and byte count to an internal callback when present. Otherwise it iterates active channel outputs. The running callback and the number of poses per delivery remain **OPEN**." The diagnostic writer `mb_diag_record_message` "passes a fixed 30-byte metadata body to the serializer at 0x12a500. It does not pass the RPC payload." The firmware "includes `duss_mb_find_sniffer_route` and defines a generic UDP output on port 2000. We found no active mirror for this channel." The two SysV keys are "consistent with the range used by `mb_diag_shm_create`; Their contents and producers remain unverified."

**The inconclusive 50 ms trial.**

Exact sequence as documented: "The temporary bind mount was denied. On a separate attempt, the official recorder was stopped and a single manual instance was launched with a copy of the normal JSON whose only edit was the channel latency (200 to 50). The retained exit trace shows that event-client creation failed with `-1001` in `bb_start_event`. Two shared-memory permission errors preceded the failure. Their causal role is unknown. The video symbol warnings came from other processes. Profile selection was not confirmed. The original JSON was verified byte for byte, the temporary copy removed, and the restored service wrote `GFLY-0252-04.DAT`. The stock runs before and after measured 12.70 and 13.99 updates/s respectively. Neither is a 50 ms measurement. The stock init service declares no profile environment override."

So the trial is inconclusive for three separate reasons: it changed only the timer, not `burst_size`; it stopped the official recorder and a manual instance failed at event-client creation with `-1001`; and profile selection was never confirmed. The 12.70/13.99 values bracket the ~13 Hz figure but are explicitly not 50 ms measurements.

**Stock recorder restoration.**

Documented as: original JSON "verified byte for byte," temporary copy removed, restored service wrote `GFLY-0252-04.DAT`, with stock runs before and after at 12.70 and 13.99 updates/s. This is restoration evidence, not a 50 ms result and not a `burst_size: 0` result.

**Standalone AR responses, `0x03`, and the readiness/condition gate.**

"`**PROVEN** in the UI code and logs. The local AR service `dji_arhome` owns endpoint `0x1c06`. Its marker type 11 delivers horizontal and vertical angles to the UI. The standalone subscription returned `0x03` when the transform-tree readiness flag was clear. A local switch can also suppress tree processing. The response alone does not establish a drone requirement." Then: "**OPEN.** No tree traffic was identified in the same five diagnostic files. A separate fallback builds a transform from the gimbal quaternion. We have no evidence that it represents the headset or that the UI angle messages match the six-byte input below."

This is the strongest single narrowing in the phase. The prelog supplies a mechanism (transform-tree readiness flag, plus a local switch that can suppress tree processing) and explicitly declines the drone explanation. It does **not** give the `cmd_set`/`cmd_id`/`attrib`/payload for the subscription, does not mention `0x15`/`0x08` or `sendHeadTrackConditionToM7`, and does not say whether a passive client could clear the readiness flag. It also states that no tree traffic was found in the same five diagnostic files, so the readiness flag's cause is not observable in that data.

**Where testing stopped and why.**

"The existing menu customizes `dji_glasses` at startup. We considered a similar startup change for the separate recorder, `dji_blackbox`, and paused before implementation. No recorder extension was built or loaded. The `burst_size: 0` experiment ... was never run on the goggles. The earlier 50 ms trial changed only the timer."

The resume condition: "Resume only with a reversible, supported profile selection method. Verify the active settings, compare fresh pose intervals on the PC with Fast running against the 16 ms target, and verify stock recording after the trial."

So testing stopped on an unresolved startup/profile dependency, not on a negative result about pose availability. The prelog introduces a "16 ms target" for fresh pose intervals with Fast running, which is new relative to phase 1 and has no stated derivation or pass/fail criterion.

Also new in the prelog's `## Live capture and app integration (OPEN)`: "The stock topic list marks `cam_imu_motion` and `cam_imu_calib_info` disabled. The `imu_data` block of `dji.json` is a camera-index-6 routing table for flight, gimbal and vision endpoints. We found no connection between that table and the goggles' standalone orientation source. No subscription or transport settings were changed." The three numbered open steps are: identify a passive producer and capture a copy "without draining the queue consumed by DJI or changing M7 state," confirming framing against stationary, yaw-only and pitch-only captures; compare producer and host receipt times, recording duration, reported frame rate, counts, median/p95/max gaps, and "the fraction within 16 ms," including "a moving trial with concurrent Fast video at 60 fps"; and wire the validated producer behind `openn3display.headtracking.iter_samples`, owning one reader per session and using the newest sample for export.

**Harness section of the prelog.**

The prelog documents the same interface the code implements: `PYTHONPATH` pointing to `src`, `python tools/read_headtracking.py capture.bin`, or a byte-preserving pipe into stdin with `-`, "Each input frame produces one flushed JSON line. The format is little-endian." Its field table: offset 0 marker `0xFF`; offsets 1–2 signed 16-bit yaw; offsets 3–4 signed 16-bit pitch; offset 5 unsigned mode byte. It adds: "The decoded yaw and pitch preserve native units. The frame carries neither roll nor a device sample counter or timestamp. The harness timestamps frames with the host monotonic clock and rejects incorrect markers and truncated frames. File replay measures parsing and output timing. Live pipe timing also includes USB and producer buffering."

## Code and tests audit

All three files are pinned to commit `7e498292922e3ebcf091c7e78a853341dc157af9` and carry `SPDX-License-Identifier: GPL-3.0-or-later`. No line numbers were returned by the retrieval, so citations are to names and exact strings.

**`src/openn3display/headtracking.py`**

Module docstring: "Decode a passive copy of pre-log N3 head-tracking frames."

Imports: `dataclass`, `struct.Struct`, `time.monotonic_ns`, `typing.BinaryIO` and `Iterator`.

- `_FRAME = Struct("<BhhB")` — little-endian; `B` unsigned char (marker), `h` signed short (yaw), `h` signed short (pitch), `B` unsigned char (mode). Size is 1 + 2 + 2 + 1 = 6 bytes, matching the prelog's table and the phase-1 report's arithmetic.
- `@dataclass(frozen=True) class HeadTrackingSample` with exactly four fields in order: `yaw_raw: int`, `pitch_raw: int`, `mode: int`, `received_monotonic_ns: int`. The names `_raw` signal that no conversion or scaling is applied.
- `iter_samples(source: BinaryIO) -> Iterator[HeadTrackingSample]`, docstring: "Read frame-aligned copies of imu_ctrl_msgq messages. The producer must supply intact messages without any transport headers. The timestamp measures host receipt, including any upstream buffering."

Behavior, in order:

1. `record = source.read(_FRAME.size)`; `if not record: return`. A zero-length read ends iteration cleanly. Because this is checked before any length test, a non-blocking or otherwise returning-zero source would terminate rather than block or raise — a code-level inference, not a tested path.
2. `while len(record) < _FRAME.size:` reads the remainder in one `source.read(_FRAME.size - len(record))` call; if that returns falsy, `raise ValueError("truncated head-tracking frame")`; otherwise `record += chunk` and re-test. So a frame split across any number of writes is reassembled, and EOF inside a frame is an error, not a clean stop.
3. `received_ns = monotonic_ns()` — taken **after** the frame is fully assembled and **before** unpacking. The timestamp therefore marks host receipt of the last byte of the frame (plus scheduling), not producer capture time, and not the first byte.
4. `marker, yaw, pitch, mode = _FRAME.unpack(record)`.
5. `if marker != 0xFF: raise ValueError("expected 0xFF at the head-tracking frame boundary")`.
6. `yield HeadTrackingSample(yaw, pitch, mode, received_ns)`.

Consequences worth stating precisely:

- Alignment assumption is strict and unrecovered: the first byte read is assumed to be a marker. There is no scan for `0xFF`, no resync, and no skip. A stream with a transport prefix, a partial frame at the start, or a single spurious byte will either misparse or abort.
- Marker validation happens after the full 6 bytes are read, so a corrupt marker still consumes a full frame before raising; iteration stops on the first bad marker rather than continuing.
- No validation of `mode` (any 0–255 passes), no range check on yaw/pitch (int16 extremes are legal), no deduplication, no ordering guarantee beyond source order, and no notion of freshness or staleness.
- No device timestamp, sequence number, frame length, stream identifier, or units metadata is produced. The prelog's statement that the frame "carries neither roll nor a device sample counter or timestamp" is confirmed by the code.
- `monotonic_ns` is host monotonic time; it cannot yield device-side rate, device latency, or drift. It can yield host inter-arrival intervals and a non-decreasing sequence.

**`tools/read_headtracking.py`**

Module docstring: "Export pre-log N3 head-tracking frames as JSON Lines."

- `emit(source: BinaryIO) -> None`: `for sample in iter_samples(source): print(json.dumps(asdict(sample)), flush=True)`. One JSON value per line, flushed per frame. `asdict` preserves dataclass field order, so key order is `yaw_raw`, `pitch_raw`, `mode`, `received_monotonic_ns`.
- `main()`: `argparse.ArgumentParser(description=__doc__)`; one positional `input` with `nargs="?"`, `default="-"`, help "binary capture or - for stdin". If the argument is `"-"`, it calls `emit(sys.stdin.buffer)`; otherwise it opens `Path(args.input).open("rb")` and emits from that file object.
- Error handling: `except (OSError, ValueError) as exc: parser.exit(1, f"{parser.prog}: {exc}\n")`. So a missing/unreadable file, a permission error, a bad marker, and a truncated frame all produce exit code 1 with a one-line message prefixed by the program name. `BrokenPipeError` is an `OSError` subclass, so a closed stdout would also be caught and reported this way (language-level inference from the except clause).
- No other arguments: no device, port, baud, channel, rate, output path, units flag, or metadata option. No environment variables are read. No file is written; output is stdout only. No subprocess, socket, serial, ADB, or device access exists in the file.

Accepted input: an aligned binary stream containing only copies of the six-byte messages, with no transport headers. Accepted output: JSON Lines on stdout, one object per input frame, four integer fields, flushed. Rejected input: a bad marker (`ValueError`) or an incomplete final frame (`ValueError`), both exiting 1; a zero-length input yields zero lines and exit 0 (clean return in `iter_samples`, though that path is not tested).

**`tests/test_headtracking.py`**

Module docstring: "Host-side coverage of the pre-log decoder and export tool."

- `FRAME = struct.pack("<BhhB", 0xFF, -32768, 32767, 3)` — one hard-coded frame at int16 extremes with mode 3.
- `class ShortReads(io.BytesIO)` overriding `read(self, size=-1)` to `return super().read(min(size, 2))` — forces 2-byte reads.
- `@pytest.mark.parametrize("stream", [io.BytesIO, ShortReads])` on `test_signed_frames_and_clean_eof`: builds `list(iter_samples(stream(FRAME * 2)))` and asserts the tuple list equals `[(-32768, 32767, 3)] * 2`, and `0 < samples[0].received_monotonic_ns <= samples[1].received_monotonic_ns`.
- `@pytest.mark.parametrize(("data", "error"), [(b"\x00" + FRAME[1:], "expected 0xFF"), (FRAME[:-1], "truncated head-tracking frame")])` on `test_rejects_bad_frame`, always using `ShortReads`, asserting `pytest.raises(ValueError, match=error)`.
- `test_cli_jsonl_from_stdin`: runs `sys.executable` on `tools/read_headtracking.py` with `input=FRAME * 2`, `capture_output=True`, `check=True`, `timeout=10`, and `PYTHONPATH` set to `root / "src"`; parses each stdout line with `json.loads`, asserts `len(rows) == 2`, pops `received_monotonic_ns` and asserts it is `> 0`, then asserts the remaining row equals `{"yaw_raw": -32768, "pitch_raw": 32767, "mode": 3}`.

Collected item count: 2 (signed/clean EOF, parametrized over two stream types) + 2 (bad frame, parametrized over two cases) + 1 (CLI stdin) = 5. This reconciles with the PR description's "Five focused pytest cases passed."

What the tests prove, within their scope:

1. Little-endian `<BhhB` maps the six bytes to signed int16 extremes correctly, including `-32768` and `32767`, so signedness and two's-complement decoding are correct for those values.
2. The short-read loop produces identical results when every read returns 2 bytes, for a 12-byte input — the buffering logic handles split reads in that configuration.
3. A leading `0x00` with a otherwise-valid remainder raises `ValueError` matching "expected 0xFF"; a 5-byte final frame raises `ValueError` matching "truncated head-tracking frame". Both through the 2-byte reader.
4. The CLI works end to end on stdin: two frames produce two lines, the JSON objects contain exactly the four expected keys with the expected integer values, and the timestamp is positive and removable by `pop`.
5. Timestamps are non-decreasing across successive samples and positive.

What the tests do not prove:

- Nothing about a real device, transport, framing, rate, latency, units, or sign convention in operation. The single fixture has one mode value (3), one yaw, one pitch, and no zero, no yaw-only, no pitch-only, no stationary, and no mixed-sign sequence beyond the two int16 extremes.
- No test of clean EOF at a non-boundary (a partial frame at end of input is covered as truncation, which is the intended behavior, but an empty stream is not tested).
- No test of a zero-length read mid-stream, which is the path where `if not record: return` would silently stop instead of raising or blocking.
- No test of resynchronization, mid-stream marker corruption, or recovery after a bad marker; iteration is expected to abort, and no test documents that expectation.
- No test of CLI file input (only stdin), no test of the `OSError` branch (missing file, permissions), no test of exit codes other than the implicit success, and no test of stdout closing.
- No test of key order, JSON number formatting, or flushing under a pipe.
- No performance, throughput, burst, or timing assertions; nothing measures parsing speed or output rate.
- No test that `mode` has any defined meaning, that yaw/pitch are degrees, or that any value maps to a physical orientation.
- No test involving the GFLY file, the 26-byte quaternion message, the 11-byte push, or any live producer. The tests are entirely host-side synthetic bytes.

The PR's own validation framing is consistent with this: "Five focused pytest cases passed, covering signed fields, invalid markers, truncation, short reads and JSON Lines output," and remaining validation is "Validate a passive live source and measure fresh pose intervals on the PC with Fast running."

## Phase-1 unknowns revisited

Status legend: **Resolved** = the allowed sources now state it; **Narrowed** = the sources constrain it but do not settle it; **Contradicted** = a source conflicts with the phase-1 statement; **Open** = unchanged or only marginally touched.

| Phase-1 unknown | Status after phase 2 | Basis |
| --- | --- | --- |
| Whether any passive, PC-facing head-pose stream exists, and its transport/producer/consumer | **Open, narrowed** | The prelog defines the required passive capture ("without draining the queue consumed by DJI or changing M7 state") and shows the recorder file is readable and grows, but no PC export and no named passive producer exist. The 13/s is "fresh poses visible on the PC as the file grew," which is a visibility measurement, not a documented export. |
| Units, signs, ranges, axis convention for the six-byte, 11-byte, and 26-byte streams | **Open** | The prelog adds only that yaw/pitch "preserve native units" and that the plan must "Verify units, mode values and axis signs." No unit, sign, range, or axis convention is given for any stream. |
| 26-byte quaternion field layout, roll, quaternion order, reference frame | **Narrowed** | The prelog confirms the data is quaternion-valued enough to normalize and sign-align, which implies a representation with a sign ambiguity, but gives no layout, order, roll policy, or frame. The phrase "complete quaternion records" and "valid GFLY poses" indicates a usable parse existed, without describing it. |
| Internal rate of the six-byte frame and of the 11-byte push | **Open** | The prelog gives no rate for either. Its only internal rates are 199.28 records/s (GFLY pose records) and 184.095/s (diagnostic events). |
| Whether the ~200/s GFLY figure and the ~100 Hz / 99.85 Hz figure are the same M7 output or different flows | **Open, expanded** | The prelog adds 199.28 records/s and 200.10 changes/s and never mentions 100 Hz or 99.85 Hz. Four figures now exist (~100 Hz M7-to-player; 199.28/s GFLY records; 200.10/s recorded orientation changes; ~200 from 19,205 ticks in phase 1), all differently derived, none stated identical. |
| Which stream the ~13/s and ~78 ms belong to (six-byte, quaternion, or mix) | **Narrowed, not proven** | The prelog labels the 13 Hz row "GFLY flight log to PC via ADB" and says the ADB measurement tracks "when fresh poses became visible to the PC as the file grew," while the 199.28/s row is "Consecutive pose records inside GFLY" parsed as quaternions. That makes the 13/s a PC-visible file-tail rate of pose records and distinguishes it from the internal record rate, but no source states that the 13/s and the 199.28/s are the same record type or that the file holds six-byte frames. |
| Gap, duplicate, jitter, latency, and drift behavior for every path | **Narrowed for two paths; Open for the rest** | New numbers: diagnostic stream median 6.16 ms / p95 10.21 / max 59.77 ms, with 0.43% of gaps in 4–6 ms; PC-visible stream median 77.0 or 76.5 ms / p95 140.6 or 142.0 / max 205.6 ms. Still none for the six-byte or 11-byte paths, no duplicate statistics anywhere, no pose latency, no drift. The 205.6 ms maximum against a 77 ms median is a large tail and is unexplained. |
| Meaning of response `03` beyond the local document's "no drone / AR session" gloss | **Narrowed and effectively contradicted as the primary reading** | The prelog: returned `0x03` "when the transform-tree readiness flag was clear," a local switch can also suppress tree processing, and "the response alone does not establish a drone requirement." Phase 1's gloss is now a subordinate possibility, not the explanation. |
| Whether the 11-byte path's byte 10 exists and what it is | **Open** | The prelog does not describe the 11-byte layout at all; it refers only to marker type 11 delivering "horizontal and vertical angles to the UI." The source's 10-byte enumeration versus 11-byte claim remains unresolved. |
| Exact DUSS/bus/physical transport for the quaternion messages; whether `0x150031`/`0x150032` are DUSS IDs, command IDs, or something else | **Open** | The prelog's observed table lists `0x150034` (1–3 bytes, ~1.99/s) but not `0x150031`/`0x150032`, and names no transport for any row. Inference only: the `0x0300d7` row shows a set/id-style scheme (set 3, ID 0xd7), but no source says `0x1500xx` follows it. |
| Whether the 11-byte path's producer is M7, `dji_sys`, `dji_arhome`, or another component | **Open** | The prelog names the consumer-side service (`dji_arhome` owns endpoint `0x1c06`; marker type 11 delivers H/V angles to the UI) but no producer. Phase 1 also found no producer named. |
| Whether six-byte frames can be captured without a recorder profile change | **Open** | The prelog's stated blocker is exactly this: no reversible, supported profile selection, and no recorder extension built or loaded. No passive capture exists. |
| A latency budget for responsive head-look | **Narrowed** | The prelog introduces a "16 ms target" for fresh pose intervals with Fast running and asks for "the fraction within 16 ms," but gives no derivation, no tolerance, and no measurement. It is a planning number, not a budget with justification. |
| Whether the six-byte frames are the GFLY quaternion stream | **Open, and the correction is reinforced** | The prelog's harness accepts "copies of six-byte messages," while its only GFLY pose parse is of "quaternion records." No sentence links them. The PR's caveat that "The six-byte input has no confirmed link to the GFLY quaternion stream" is unchanged in substance. |
| Whether the ~200/s and ~100 Hz figures are the same stream | **Open** | As above; the prelog's silence on 100 Hz means the two figures are now further apart in the source set, not closer. |
| Any documented PC export for the quaternion or 11-byte paths | **Open** | The prelog's open step 3 says to "Choose the export protocol after verifying the source and its axes," implying no protocol exists. The 13/s is tied to GFLY/ADB, not to these paths. |
| Meaning/expansion of GFLY, DUSS, ICC, and whether `gls_fly_ctrl` is the same thing | **Slightly narrowed** | The prelog uses `gls_fly_ctrl` as the file output name and `gls_fly_rtos` as an RTOS RPC routed through `gls_flyctrl_rpc`, and `gls_fly` appears as a profile/output prefix. It still does not expand the acronym or state whether `gls_fly_ctrl` is the client, the channel, or the output. It still does not define DUSS or ICC. |

New unknowns surfaced by the prelog itself:

- The GFLY record layout, despite successful parsing (offsets, widths, quaternion order, roll handling, timestamp placement).
- Whether the 184.095/s `0x0300d7` events carry pose payloads and how many orientations per event; the 30-byte diagnostic metadata "does not pass the RPC payload," and "The running callback and the number of poses per delivery remain OPEN."
- What `0x00004b` (0 bytes, ~4.991/s), `0x150034` (1–3 bytes, ~1.993/s), `0x0d0002` (34 bytes, ~0.999/s), and `0x06001e` (48 bytes, ~0.998/s) are.
- Why only 0.43% of recorder-event gaps fall in 4–6 ms when the median is 6.16 ms, and what the 59.77 ms maximum represents.
- The contents and producers of SysV keys `0xda000000` and `0xda000101`, and whether either relates to GFLY or pose delivery.
- Whether `150034` is related to `150031`/`150032`.
- The provenance and reproducibility of 199.28/s (two size snapshots, appended range) and whether it counts distinct poses or repeated appends.
- What "new latest poses" means operationally when detecting from a 1,024-byte tail.
- Whether the 16 ms target is a requirement or a planning value, and what p95/max is acceptable.

## Most promising passive read-only route

Ranked on allowed-source evidence only. "Passive" here means no change to M7 state, no draining of queues DJI consumes, and no configuration writes. Ranking reflects strength of evidence for a usable PC-facing pose stream, not speculation about what might exist.

1. **Passive read/tail-capture of the existing GFLY file, with appended-byte parsing.** Best evidence of any option. The prelog already measured it: 12.88 new latest poses/s from 175.79 reads/s of the last 1,024 bytes (median 76.5 ms, p95 142.0 ms), and 199.28 records/s from two size snapshots 10.101 s apart yielding 2,013 quaternion records, plus 6,032 poses and 200.10 orientation changes/s in a 30.1405 s rotation window. It needs no profile change and no recorder extension, and the prelog explicitly frames it as the missing passive capture. Blockers: the record layout is undocumented, so parsing requires reverse engineering; the 13/s versus 199.28/s gap is unexplained; the file may only expose what the recorder flushed, and `burst_size`/`latency` affect visibility; and it is still a device read, which this phase did not perform. It is the only route with documented measured rates on both the internal and PC-visible sides.

2. **Independent subscription at the AR endpoint `0x1c06` (marker type 11, horizontal/vertical angles).** The prelog documents real consumer code paths and a real observed `0x03`, and the local document documents the subscription parameters (`0x15`/`0x51`, `attrib=0x1040`, `payload=[0x01,0x0b]`) and the 11-byte layout with a 10-byte enumeration. Blockers: the `0x03` response, now attributed to a clear transform-tree readiness flag and possibly a local switch; no tree traffic found in the same diagnostic files; no documented way for a passive client to clear the flag; 2-DOF only, no roll, so it cannot alone satisfy a 3-DOF head-look; and no documented PC export. This is a plausible subscription target but a poor standalone source for full attitude.

3. **Independent subscription to the `0x150031` / `0x150032` quaternion stream.** Highest potential: it is the only path described as full attitude, and the issue comment documents ~100 Hz (99.85 Hz measured) during panoramic playback "even without a connected drone," plus that `0x150031` controls attitude forwarding and `0x150032` carries 26-byte messages. Blockers are severe: no allowed source documents a transport, a subscription command, a discovery method, or a PC export for it; the prelog's observed-traffic table omits both IDs and shows only `0x150034`; the stream is tied in the comment to the stock panoramic player; and the task-level correction forbids assuming it is the same mechanism as the `0x15`/`0x51` 11-byte subscription. It cannot be ranked as a practical route without a discovery step, and it should not be conflated with option 2.

4. **The six-byte `imu_ctrl_msgq` / `dji_sys` path.** Documented as received by `dji_sys` and forwarded into gimbal commands (`cmd_set=0x04`, `cmd_id=0x0a`), with the harness consuming frame-aligned copies from an external producer or capture. That makes it a control-loop input in the documented architecture, with no PC export, no rate, and no confirmed link to GFLY. Lowest rank for a telemetry/pose stream; useful only as an offline replay format.

5. **The SysV shared-memory segments `0xda000000` and `0xda000101`.** The prelog proves they exist (4,208,640 bytes/15 attachments and 288 bytes/four attachments, both PID 306) and that the collector's maps and fd directory were inaccessible. It explicitly says neither segment has been linked to GFLY or tested for pose cadence. Speculative; a read-only inspection might be possible but the allowed sources give no basis to expect pose data.

6. **Generic UDP output on port 2000 via `duss_mb_find_sniffer_route`.** The firmware includes both, and the prelog found "no active mirror for this channel." Using or enabling a mirror would likely mean injecting or tapping, which is not clearly passive and may alter state; not recommended as a first step.

7. **The 48-byte `0x06001e` row (~0.998/s) and the other non-pose rows.** These are observed diagnostic/UI records, not documented pose streams. They are listed only to mark them as not to be conflated; treating the 48-byte row as a pose or OpenTrack feed would be invention.

Cross-stream discipline: the `0x15`/`0x51` 11-byte subscription, the `0x150031`/`0x150032` 26-byte stream, the six-byte frame, and the GFLY file are four separate families in these sources. No allowed source states a link between any two of them, and the prelog's own caveat is that the six-byte input has "no confirmed link to the GFLY quaternion stream."

## Smallest decisive next experiment

Purpose: settle the single most consequential open question — whether a passive, read-only capture of GFLY exposes a full-orientation record stream, what its layout is, and whether the six-byte frame pattern is present in it — without changing any device configuration. This is a plan only; it was not performed, and it requires device read access that this phase's limits exclude.

Minimal design (bounded, two conditions, one passive reader):

- Prerequisites: explicit approval for a read-only ADB file read of the existing GFLY output; a scratch capture directory on the host; the stock `/system/etc/dji.json` hash recorded before and after; no DJI Assistant; no USB re-enumeration; no writes to `/system/etc/dji.json`, no `burst_size` or `cache_size` or `latency` edit, no profile change, no recorder stop, no event-client restart, no queue drain, and no modification of the menu startup customization.
- Condition S (stationary): leave the goggles powered and unmodified, do not move the head, and read the GFLY file tail twice, with a pause between reads, recording the file size, the exact byte ranges read, and a hash or hex dump of each range.
- Condition M (motion only): a short, scripted yaw-only and pitch-only motion (no roll if the mount allows), with the same two tail reads per phase, recording the same data plus the motion description and timing.
- Observations to record, per read: file size before/after; growth step size in bytes; whether the last 1,024 bytes contain a repeated fixed-stride structure; the count of occurrences of the six-byte pattern `0xFF` followed by two int16 and one uint8 at each of the six possible byte offsets; whether any such candidate's yaw/pitch fields change monotonically or stepwise with the scripted motion; the number of distinct device timestamps if any 4-byte field looks like one; and whether the tail contains a stable "latest" record that persists across reads.
- Decisive outcomes: if a fixed-stride record structure appears and its yaw/pitch fields respond to yaw-only and pitch-only motion in the expected axes, that is strong evidence the GFLY file carries a usable orientation stream and gives a layout hypothesis to test. If the six-byte pattern is absent or does not respond to motion, that is evidence against the six-byte frame being the GFLY record type (not against the six-byte frame existing elsewhere). If neither structure is stable, the experiment is inconclusive for that file and the next step is a longer capture, not a configuration change.
- Stop conditions, immediate: any need to stop, restart, or reconfigure the official recorder; any `-1001` or event-client failure; any shared-memory permission error; any request to edit a profile; any sign that a streaming session or event client is disturbed; any read that cannot be completed without writing. On any of these, stop and restore/verify stock state.
- Risks: a live device read is still an intervention in a running system; the recorder may be mid-write; the file may be rotating or buffered; permissions may block; and the 50 ms trial shows that stopping the official recorder can produce `-1001` at event-client creation, which is why stopping it is prohibited rather than a fallback.
- What must not be changed: `/system/etc/dji.json`; `burst_size`; `cache_size`; the `gls_flyctrl_rpc` `latency: 200`; any profile or marker under `/data/dji/cfg`; `BLACKBOX_JSON` semantics; the event client; M7 state; the recorder binary; any recorder extension; and any startup customization.
- Bounded extension, only if the minimal run is clean: a time series with concurrent Fast video at 60 fps, recording producer vs host receipt times if timestamps exist, capture duration, counts, median/p95/max gaps, and the fraction within 16 ms, plus a moving trial. That extension is a separate, larger step and is not required for the first decisive answer.

What this experiment cannot settle: whether an independent subscription to `0x150031`/`0x150032` works, whether `0x03` is a hard gate for external subscribers, and whether any path supplies roll in a documented layout. Those need separate, higher-risk work.

## Questions for NatasFX

These are limited to what the allowed sources leave open. Questions already answered by the sources are excluded.

1. GFLY record layout: what are the byte offsets, widths, and types of a pose record in the GFLY file; what is the quaternion order and sign convention; what reference frame is used; is roll present, and how is it represented; and is the device timestamp per record or per block? The prelog says records were parsed, normalized, and sign-aligned, but gives no layout.
2. Stream identity: is the GFLY pose record stream the same message as the `0x150031`/`0x150032` 26-byte quaternion stream that the panoramic player consumes at ~100 Hz, or a different production path? If different, what produces the GFLY records?
3. The 13/s versus 199.28/s gap: if 2,013 records were appended in 10.101 s but only ~13 become visible as new latest poses per second on the PC, where do the remaining ~186/s go — buffering, batching, downsampling, or is the 199.28/s figure affected by repeated or overlapping byte ranges?
4. Definition of "fresh pose": does a new latest pose mean a new file record, a changed orientation above a threshold, or a re-publication of the same orientation? This determines whether 13/s and 199.28/s are even measuring the same thing.
5. The 184.095/s `0x0300d7` events: do they carry pose payloads, and how many pose orientations does each event contain? The prelog says the 30-byte diagnostic metadata does not include the RPC payload and that the running callback and poses-per-delivery are open.
6. Response `0x03`: is it caused by the transform-tree readiness flag, by the absence of a drone or AR session, by the local tree-processing switch, or by a combination? What sets the readiness flag, and can a passive client affect it?
7. Independent quaternion subscription: can a process outside the in-device panoramic player receive `0x150032` messages, and if so over what transport — DUSS channel, UDP port 2000, shared memory, or another mechanism — and what command or subscription is required?
8. `0x150034` versus `0x150031`/`0x150032`: the observed table shows `0x150034` at 1–3 bytes and ~1.99/s but not the other two. Is `0x150034` related, and what is it?
9. The 11-byte push: what is byte 10, given the documented fields total 10 bytes, and which component produces the pushes — M7, `dji_sys`, `dji_arhome`, or another? Does the `0x1c06` marker-type-11 delivery use the same 11-byte layout?
10. `0x15`/`0x08` (`sendHeadTrackConditionToM7`, `payload=[condition_type, val]`): what does it do, and can a passive client set it to make the angle stream available? The prelog does not mention this command at all.
11. Shared memory: what are the contents and producers of SysV keys `0xda000000` and `0xda000101`, and is either linked to GFLY or to pose delivery?
12. Profile selection: is there a supported, reversible way to make the official `dji_blackbox` select a temporary profile while retaining its event client? Is `BLACKBOX_JSON` sufficient for that, and does the framework profile that owns `gls_fly_ctrl` follow it? The prelog names this as the unresolved startup dependency.
13. The 16 ms target: where does it come from, is it a hard requirement or a planning value, and what p95 and maximum gaps are acceptable for the intended use? The prelog asks for "the fraction within 16 ms" without a tolerance.
14. Fast: does Fast need to be running for pose availability, does it consume the same GFLY or quaternion stream, and does it change the file format or the visible rate?
15. Reproducibility of 199.28/s: was the two-snapshot, 10.101 s, 2,013-record measurement repeated, and does it count distinct poses or repeated appends? The PR commit "Clarify the source of the 200 Hz estimate" suggests this figure was contested.
16. Export: is there any supported command or service that delivers pose data to a PC without a recorder profile change? If none exists, is the intended path a configuration write (a profile change) or an in-device read subscription — which determines whether the whole objective is read-only-feasible?

## Updated feasibility

**PC 360 video head-look.** Preliminary verdict: technically plausible, not demonstrated, readiness low — unchanged in verdict, better grounded in evidence. The prelog now documents a passive-readable GFLY file with a measured PC-visible fresh-pose rate of 12.88/s (median 76.5 ms, p95 142.0 ms, max 205.6 ms) and an internal record rate of 199.28/s, plus 6,032 distinct poses and 200.10 orientation changes/s in a rotation trial. That is real evidence that orientation data reaches a file the PC can read. What it still does not provide: a documented record layout or roll policy, proof that the file carries full 3-DOF attitude in a usable convention, any pose latency, any drift figure, any duplicate statistics, and any demonstration of 360 re-rendering driven by head pose. The dominant new constraint is the unexplained ~15x gap between 199.28/s internal and ~13/s PC-visible, together with a p95 of about 142 ms and a maximum of 205.6 ms. The only new budget-like number is an unnamed 16 ms target, with no derivation. The 2-DOF paths cannot supply roll. Verdict: a research direction with a documented passive capture method, not a capability. What would change it: a documented or reverse-engineered layout, a measured full-attitude stream with rate/gap/duplicate/latency statistics, and an end-to-end viewer test.

**FPV simulator head tracking.** Preliminary verdict: early-stage research, not ready, no demonstrated integration — unchanged. The delivered artifact is now clearer: a merged, offline, six-byte-only decoder with short-read handling and JSON Lines output, shipped in v0.6.3, plus a prelog that documents recorder mechanics and an explicit pause. It provides no live input, no simulator integration, no latency budget, and no roll on any documented 2-DOF path. The prelog's open steps (passive producer, framing confirmation against stationary/yaw-only/pitch-only captures, a moving trial with Fast at 60 fps, then wiring behind `iter_samples`) are a plan, not a result. The 16 ms target and the 60 fps Fast trial are planning parameters. Verdict: usable for offline replay of already-captured six-byte frames; not available for live simulator head tracking. What would change it: a validated passive producer, measured intervals and a latency budget, and a demonstrated integration.

Neither verdict is a claim that the approach is infeasible. Both are statements about the absence of evidence in the allowed sources, and the prelog adds evidence of feasibility of the capture step without adding evidence of end-to-end usability.

## Commands and file operations actually performed

- `read_file` on `C:\Users\<user>\N3-headtracking-study\REPORT.md` — full read, 217 lines, 39,231 bytes, not truncated. No offsets or partial reads.
- `web_extract` on the prelog URL — single retrieval, full content, no character-limit truncation.
- `web_extract` on the three code/test URLs in one call — all three returned in full with their pinned branch/commit headers; no truncation.
- No terminal command was run against any device, ADB, USB, DJI Assistant, repository, or package manager. No command was run to execute repository code or tests. Nothing was installed.
- One read-only `ls -la` on `C:\Users\<user>\N3-headtracking-study` was used to confirm the directory's pre-existing contents. It showed pre-existing files including `phase1-usage.json`, `phase2-output.txt` (0 bytes), `phase2-prompt.txt`, `PROOF.txt`, `proof-usage.json`, `REPORT.md`, and `run-phase2.py`; none of those was modified, moved, or read for content beyond the listing.
- `write_file` to create `C:\Users\<user>\N3-headtracking-study\PHASE2.md`.
- `read_file` on `PHASE2.md` to verify existence, structure, and that the write completed.

No changes were made to `REPORT.md` or to `OpenN3Display`. No source outside the five allowed items was read.

## Files actually created

- `C:\Users\<user>\N3-headtracking-study\PHASE2.md` — the only file created by this phase.
- No other file was created, moved, or deleted. The pre-existing files listed under "Commands and file operations actually performed" were left untouched. No changes were made to `OpenN3Display` or to any device.