# DJI Goggles N3 Head Tracking — Phase 1

## Executive summary

- This phase read exactly three allowed sources: the local document (84 lines, 7,421 bytes), GitHub issue #17, and GitHub PR #18. No device, ADB, USB, DJI Assistant, install, repo modification, or extra web page was used. Only `C:\Users\<user>\N3-headtracking-study\REPORT.md` was created.
- Three pose/message families are documented, and no proven link exists between them. The only cross-source agreement is the six-byte `[0xFF, int16 yaw, int16 pitch, uint8 mode]` frame read by `dji_sys` (local doc line 74; issue #17 "Additional context"; PR #18 summary).
- The only documented PC-visible fresh-pose rate is about 13/s via GFLY with median gaps around 78 ms (issue #17, labeled "PROVEN on the bench"; PR #18 bench table). The sources do **not** say whether that 13/s belongs to the six-byte frames or to the GFLY quaternion stream.
- The only documented high internal rate is ~100 Hz, measured 99.85 Hz, for 26-byte M7 quaternion messages consumed by the stock panoramic video player, without a connected drone (issue #17, NatasFX comment, 2026-12-19). The ~200/s figure for orientation changes inside GFLY is a separate, differently derived bench estimate.
- PR #18 shipped an offline pre-log decoder and JSON Lines tool for six-byte frames (merged 2026-12-21, commit `296b078`, shipped in v0.6.3). Live acquisition, Fast integration, hardware testing of `burst_size: 0`, and temporary profile selection remain open.
- Most promising passive route, on these sources only: independent subscription to the M7 attitude stream (`0x15` / `0x51` to `dji_arhome` `@/duss/mb/0x1c06`, `0x15` / `0x32` 26-byte quaternions). It is the only path with a documented high internal rate and documented no-drone operation, but the same `0x15`/`0x51` standalone probe returned response `03` without a drone or AR session, and no PC export is documented.
- Biggest unknown: whether any passive, PC-facing, full-3DOF pose stream exists at all, and at what rate, gap, duplicate and latency behavior. Nothing in the allowed sources demonstrates a passive live producer.

## Sources actually read

1. **Local file (full read):** `C:\Users\<user>\OpenN3Display\OpenN3Display\source\docs\HARDWARE_AND_HEADTRACKING.md`, 84 lines, 7,421 bytes, not truncated. Lines 63-84 are section 5, "9-DOF Head-Tracking IMU & Compass Research (PROVEN)". Lines 1-62 were also read and contain display, wireless, audio, and USB-gadget census material, none of which documents a head-pose data path.
2. **GitHub issue #17**, "[Feature] Pre-log host harness for N3 head tracking", opened by NatasFX on 2026-12-17, now closed. Read in full, including the "Additional context" block and all three comments (udum6, NatasFX, nitinbngowda).
3. **GitHub pull request #18**, "Add a pre-log N3 head-tracking harness" by NatasFX. Read in full: metadata (merged, 6 commits, 371 additions / 0 deletions), the single description section, the bench-findings table, the validation list, the owner review comment, the commit list, and the merge event.

Limits observed: no URL other than the two GitHub pages was opened; no link inside them was followed (in particular the PR's links to `docs/HEADTRACKING_PRELOG.md` and to the NatasFX fork were not fetched); no terminal command was run against any device or repository; nothing was installed or executed. No source in this set mentions `gls_fly_ctrl`, and no source expands the acronym GFLY.

Coverage gaps between sources: the local doc contains no GFLY, no `burst_size`, no `0x150031`/`0x150032`, no 100 Hz figure, and no 48-byte OpenTrack UDP reference to a pose stream (it mentions OpenTrack UDP only as a proposed Phase 2 output at lines 82-84). The GitHub pages contain no 11-byte field layout, no `dji_sys` six-byte field layout beyond the phrase "six-byte", no `0x03` value, and no OpenTrack UDP detail.

## Verified facts with evidence

Scope note: nothing here was device-verified in this phase. "Verified" means the fact is stated in an allowed source with a locatable citation, or is agreed by two of them. The local doc's own header asserts that its contents were "empirically verified directly on the device (`PROVEN`)" (line 3); that is the document's claim, not a result reproduced here.

**F1. The local document is a self-described empirical census of one unit.** Line 1 gives model `e3t_zv300`, firmware `01.00.0900`. Line 3: "Every claim below was empirically verified directly on the device (`PROVEN`)." Line 63: "## 5. 9-DOF Head-Tracking IMU & Compass Research (PROVEN)".

**F2. No Linux IIO IMU; the hardware owner is the M7 MCU.** Lines 65-66: the Linux AP exposes only `aw99703-bl`, `pcf85063a`, `mfi`, `sgm3804`, and `spi:wl-nrf52810-master`; "`/sys/bus/iio/devices/` is empty — **no Linux IIO IMU exists**." Lines 67-71: the "True hardware owner — M7 MCU (`0x1902` / USB DUML `0x59`)"; `/blackbox/system/system.log` logs `fcSensorGetGlassesImuStatus()`, `fcSensorGetGlassesCompassStatus()`, and `gs_cmd:glasses_imu_cali: cmdId = 0x2a` every second, "confirming a **9-DOF IMU (gyro + accel) + magnetometer/compass**"; a live USB DUML probe (`source=0x0a`, `dst=0x59`) with `cmd_set=0x03, cmd_id=0x2a, payload=0a 00` returned `0a 00 01 01` ("GlassesImuStatus OK").

**F3. The six-byte frame is received by `dji_sys` and forwarded to gimbal commands.** Line 74: "`dji_sys` (`sys_imu_control.c`, `0xad380..0xad5c4`): Receives 6-byte `[0xFF, int16 yaw, int16 pitch, uint8 mode]` frames over `imu_ctrl_msgq` (`glass imu yaw=%d, pitch=%d, mode=%d`) and forwards gimbal commands (`cmd_set=0x04, cmd_id=0x0a`)."

**F4. The 11-byte angle push is an expected message on a `dji_arhome` subscription, and is 2-DOF only.** Lines 75-78: `libapp_util.so` contains `HeadTrackManager::syncSubscribeHeadTrackAngle` (`0x20b270`), `ArHomeManager::handleArMarkerAttribute` (`0x30c904`), and `AuxiliaryLiveviewManager::handleHeadTrackAnglePush` (`0x1ce460`). These "Subscribe to `dji_arhome` (`@/duss/mb/0x1c06`) with `cmd_set=0x15, cmd_id=0x51, attrib=0x1040, payload=[0x01, 0x0b]`." They "Expects 11-byte angle pushes: `payload[0]=0x0b`, `payload[1]=valid`, `payload[2..5]=float32 yaw (deg)`, `payload[6..9]=float32 pitch (deg)` (2-DOF only; no roll)." Line 78 also records `HeadTrackManager::sendHeadTrackConditionToM7` (`dst=0x1902`, `cmd_set=0x15, cmd_id=0x08, payload=[condition_type, val]`).

**F5. A standalone `0x15`/`0x51` probe was rejected with response `03` when no drone or AR session was linked.** Line 81: running `/system/bin/dji_mb_ctrl -S test -R diag -g 28 -t 6 -s 0x15 -c 0x51 010b` inside `u:r:dji_services:s0` "reached `0x1c06` cleanly and returned **`Resp message, len = 1, data: 03`** (rejected when no drone / AR session is linked)."

**F6. The local doc's own Phase 2 plan is to reverse-engineer M7 telemetry or condition flags and emit a 48-byte OpenTrack UDP packet.** Lines 82-84: "Reverse-engineer M7 (`0x1902` / `bsp001`) raw IMU telemetry or `15/08` condition flags to enable standalone 3-DOF (yaw/pitch/roll) output without a linked drone." and "Stream standard 48-byte OpenTrack UDP (`6 × float64`: `x, y, z, yaw, pitch, roll`) from the N3 over RNDIS to `192.168.60.1:4242` simultaneously with `n3_video0_rx`." This is a plan, not an implemented result.

**F7. Issue #17 proposed a host-side harness, not device work.** Title "[Feature] Pre-log host harness for N3 head tracking". Summary: "a frame decoder, a binary-input/JSON Lines tool and a short research note." Use case: "responsive rotation tracking for simulators while the goggles receive PC video," with a future OpenN3Display integration that "could reuse the same decoder and own a single reader for the lifetime of the streaming session." "The proposed draft contains no device commands."

**F8. Issue #17 states a proven PC rate and an estimated internal rate, and lists open follow-ups.** "Additional context": "**PROVEN on the bench:** Standalone Goggles N3, stock firmware 01.00.0900. The GFLY path delivered about 13 fresh poses/s to Windows over ADB, with median gaps around 78 ms." "**Estimated:** About 200 Hz (~5 ms) between consecutive pose records inside GFLY, based on the median interval of 19,205 device ticks. The live pre-log delivery rate is open." Follow-up: "identify a passive live producer, confirm axis units and signs, and measure live gaps with Fast video active." It also notes the harness "accepts frame-aligned copies of these messages from an external producer or a capture."

**F9. Issue #17 comment (udum6, 2026-12-19) names the six-byte producer's transport.** "On DJI Goggles N3 (01.00.0900), the IMU runs on MCU.0 and streams continuously at high rate via ICC channel `mcu0-ap0-2.0` into `dji_sys` (`sys_imu_control.c -> glass imu yaw=%d, pitch=%d, mode=%d`)." No rate number is given.

**F10. Issue #17 comment (NatasFX, 2026-12-19) documents the quaternion stream and the two-channel split.** "the stock panoramic video player receives full attitude quaternions from the M7 at **100 Hz**, even without a connected drone. We confirmed that `0x150031` controls attitude forwarding and `0x150032` carries 26-byte quaternion messages. We measured 99.85 Hz internally during panoramic playback, compared with ~13 fresh updates/s on the PC through GFLY. We're investigating how to subscribe independently of the player and export the data to the PC alongside Fast streaming."

**F11. PR #18 implemented an offline pre-log decoder and JSON Lines tool.** "This draft adds a host-side decoder and a JSON Lines tool for aligned copies of six-byte N3 yaw, pitch and mode frames. The reader handles short pipe reads. Live acquisition and Fast integration remain open." Metadata: author NatasFX, created 2026-12-17T17:48:16Z, 6 commits, 371 additions / 0 deletions, merged by nitinbngowda into `nitinbngowda:dev` from `NatasFX:codex/prelog-headtracking`, merge commit `296b078`, merged 2026-12-21. Issue #17's final comment (nitinbngowda, 2026-12-22) states it "Shipped in **v0.6.3** ... via PR #18 (src/openn3display/headtracking.py, ools/read_headtracking.py, and docs/HEADTRACKING_PRELOG.md)."

**F12. PR #18 validation was offline and partial.** "Five focused pytest cases passed, covering signed fields, invalid markers, truncation, short reads and JSON Lines output." "Checked the diff against dev with git diff --check." Outstanding: "Validate a passive live source and measure fresh pose intervals on the PC with Fast running." The PR also states: "Zero burst was evaluated offline only. No recorder extension was built or loaded."

**F13. PR #18 bench table and its own caveats.** Table: "Orientation changes recorded inside GFLY during rotation | ~200/s"; "M7 diagnostic events on the recorder path | ~184/s"; "Fresh latest poses visible on the PC via GFLY | ~13/s". Caveats in the same section: "The measurements cover different stages. Diagnostic metadata does not reveal the pose count per message. The six-byte input has no confirmed link to the GFLY quaternion stream." The "Research notes and stopping point" is described as covering "the channel census, standalone AR responses, the inconclusive 50 ms trial and stock recorder restoration."

**F14. PR #18's `burst_size: 0` proposal was an offline replay analysis only.** "The proposed test changes only the GFLY burst from 4 KiB to zero. With 2,048 bytes pending, the replay selected all 2,048 at zero and none at 1, 2 or 4 KiB. This has not been tested on hardware. Selecting a temporary profile while preserving the event client remains open."

**F15. The owner review comment and how it was resolved.** nitinbngowda, 2026-12-19, asked for: (1) short-read handling in `iter_samples()` because "`source.read(6)` can return fewer than 6 bytes before EOF if a frame arrives split across pipe writes, which would falsely raise `ValueError("truncated head-tracking frame")`"; (2) unit tests in `tests/test_headtracking.py` for signed yaw/pitch decoding, malformed marker (`!= 0xFF`), truncation at EOF, and split/short pipe reads plus JSONL output; (3) retarget the base branch from `main` to `dev`. NatasFX then added five commits on 2026-12-19, including "Handle short reads in the head-tracking harness" (`5733a42`), "Clarify the source of the 200 Hz estimate" (`7c83259`), "Document live N3 pose cadence and recorder findings" (`0c5c596`), "Document M7 timing, recorder limits and the head-tracking research pause" (`7e7ffff`), and `7e49829`; the base branch was changed to `dev` on 2026-12-19, the PR was marked ready for review at 19:45, and it was merged into `dev` on 2026-12-21.

**Cross-source agreements:** (a) six-byte yaw/pitch/mode read by `dji_sys` — local line 74 and issue #17 "Additional context" and PR summary; (b) ~13 fresh poses/s on the PC via GFLY with ~78 ms median gaps — issue #17 "PROVEN" and PR bench table; (c) ~200/s internal to GFLY — issue #17 "Estimated" and PR table. Agreement is textual only; the three sources were not produced by a single measurement session as far as the text shows.

**What no allowed source states:** units or signs for the six-byte or quaternion streams; any head-pose latency; any drift; any gap or duplicate statistics for any path; any documented PC export for the quaternion or 11-byte paths; any statement that the six-byte frames are the GFLY quaternion stream; any statement that the ~200/s and ~100 Hz figures are the same stream; any definition of "transform-tree" or "readiness flag"; any expansion of GFLY, DUSS, ICC, or the meaning of response `03` beyond the doc's parenthetical.

## Data paths compared

The request's three names map onto three documented message families that live at different layers. They are not three views of one proven stream.

Table 1 — Identity

| Path | Documented producer | Documented consumer(s) | Transport / channel | Axes and roll | Units and signs | Layout and size |
|---|---|---|---|---|---|---|
| GFLY / flight-log quaternion stream (`0x150031` control, `0x150032` messages) | M7 MCU (`0x1902` / `bsp001`), "full attitude quaternions" (issue #17) | Stock panoramic video player inside the device; PR #18 also refers to "the GFLY quaternion stream" without naming a non-recorder consumer | M7 to app/player via `0x150031` (attitude forwarding control) and `0x150032` (26-byte quaternion messages). No bus, DUSS channel, or physical transport named | "Full attitude" implies 3-DOF; no axis list, no roll sign or range documented | Not documented | 26 bytes; field layout not documented |
| Six-byte `[0xFF, int16 yaw, int16 pitch, uint8 mode]` | IMU on MCU.0 via ICC channel `mcu0-ap0-2.0` into `dji_sys` (udum6); local doc: received by `dji_sys` over `imu_ctrl_msgq` | `dji_sys`, which forwards gimbal commands (`cmd_set=0x04`, `cmd_id=0x0a`); OpenN3Display harness accepts frame-aligned copies from an external producer or a capture, with no live producer established | `imu_ctrl_msgq` (internal queue) and, per udum6, ICC channel; no PC transport documented | Yaw and pitch only; no roll documented | `int16`/`int16`/`uint8`; units and signs not stated | 1 + 2 + 2 + 1 = 6 bytes; arithmetically consistent |
| 11-byte float yaw/pitch pushes | Not named; documented only as messages app clients "expect" after subscribing | `HeadTrackManager::syncSubscribeHeadTrackAngle`, `ArHomeManager::handleArMarkerAttribute`, `AuxiliaryLiveviewManager::handleHeadTrackAnglePush` | Subscribe to `dji_arhome` `@/duss/mb/0x1c06` with `0x15`/`0x51`, `attrib=0x1040`, `payload=[0x01,0x0b]` | Yaw and pitch only; source states "2-DOF only; no roll" | `float32` yaw (deg), `float32` pitch (deg); signs not stated | Source claims 11 bytes: `[0]=0x0b`, `[1]=valid`, `[2..5]` yaw float, `[6..9]` pitch float. Enumerated fields total 10 bytes; byte 10 is unaccounted for in the excerpt |

Table 2 — Evidence matrix

| Attribute | GFLY quaternion stream | Six-byte frame | 11-byte push |
|---|---|---|---|
| Internal rate | ~100 Hz; measured 99.85 Hz during panoramic playback (issue #17). Separately, ~200/s orientation changes recorded inside GFLY during rotation (PR #18), described in issue #17 as an estimate from a median interval of 19,205 device ticks | Not documented. udum6 says only "streams continuously at high rate" | Not documented |
| PC-visible fresh-pose rate | ~13/s "fresh poses visible on the PC via GFLY" (issue #17; PR table). Attribution to the quaternion stream rather than to six-byte frames is not established | Not documented as a live path; the harness is an offline pre-log tool | Not documented |
| Gaps / duplicates | None documented. Issue #17 lists "measure live gaps with Fast video active" as future work | None documented. PR remaining validation includes "measure fresh pose intervals on the PC with Fast running" | None documented |
| Latency | None documented for pose. Local doc line 44 (~5-15 ms extra latency) and line 59 (0.10-0.13 ms median per-frame send time) are transport figures for other paths and must not be attributed to head pose | None documented | None documented |
| Drift | None documented | None documented | None documented |
| Required conditions | Panoramic playback; NatasFX states it works "even without a connected drone." PR says live acquisition and Fast integration remain open | Local doc shows it is consumed by a gimbal-command forward path; no standalone condition stated. Issue #17 says the draft contains no device commands | Subscription to `0x1c06`; the only condition evidence is that a standalone `0x15`/`0x51` probe returned `03` when no drone / AR session was linked (local line 81) |
| Provenance and confidence | Rate and no-drone operation are a single contributor's bench comment, not reproduced here; the 200/s and 100 Hz figures have different stated derivations | Local doc's field layout is asserted as read from `sys_imu_control.c`; the producer transport comes from a forum-style comment; no live measurement | Local doc's field layout and the `0x03` rejection come from one documented probe; no measurement of the 11-byte payload itself is described |

Additional observations that affect interpretation:

- **The 13/s attribution is unresolved.** Issue #17 calls it "the GFLY path" delivering "13 fresh poses/s"; the PR table calls it "Fresh latest poses visible on the PC via GFLY"; the harness consumes six-byte frames; and the PR states "The six-byte input has no confirmed link to the GFLY quaternion stream." The sources therefore do not establish whether the ~13/s is six-byte frames arriving through the GFLY recorder, or quaternion data, or a mix.
- **The 200/s and 100 Hz figures are not stated to be the same flow.** The 100 Hz / 99.85 Hz is explicitly "during panoramic playback" from the M7 to the player. The ~200/s is "inside GFLY" and, in issue #17, an estimate from device ticks. Whether the player consumes a subset of a higher-rate M7 output, or whether these are different flows, is not stated. The PR commit "Clarify the source of the 200 Hz estimate" (`7c83259`) indicates the 200 Hz figure's provenance was itself treated as needing clarification.
- **The 11-byte total is internally inconsistent.** The doc says 11 bytes but enumerates bytes 0-9 only (1 + 1 + 4 + 4 = 10). No allowed source explains the extra byte. This is reported as a discrepancy in the source, not resolved.
- **The six-byte path's documented consumer is a control path, not a telemetry path.** The local doc says `dji_sys` forwards gimbal commands from these frames. That makes the six-byte frame an input to a control loop as far as the doc shows; whether it is also exported to a recorder or app is undocumented.
- **Only the quaternion path is described as full attitude.** Both other paths are explicitly 2-DOF (yaw/pitch only), and the local doc's 11-byte entry repeats "no roll." Any 3-DOF requirement therefore points only at the quaternion stream in these sources.

## Issue #17 and PR #18 status

**Issue #17 — proposal.** Opened 2026-12-17 by NatasFX, titled "[Feature] Pre-log host harness for N3 head tracking", now closed. It requested feedback on a host-side harness containing a frame decoder, a binary-input/JSON Lines tool, and a short research note, aimed at "responsive rotation tracking for simulators while the goggles receive PC video," with a future integration that reuses the decoder and owns a single reader. It explicitly scoped the work as pre-log and stated "The proposed draft contains no device commands." Its "Additional context" recorded the proven ~13/s and ~78 ms figures, the estimated ~200 Hz from 19,205 ticks, the six-byte harness input, and the follow-up needs (passive live producer, axis units and signs, live gaps with Fast video active). It did not propose changing the recorder.

**PR #18 — implementation.** By NatasFX, created 2026-12-17T17:48:16Z, updated 2026-12-19T05:42:15Z, merged 2026-12-21 by nitinbngowda into `dev` from `NatasFX:codex/prelog-headtracking`, 6 commits, 371 additions / 0 deletions, merge commit `296b078`. It added `src/openn3display/headtracking.py`, `ools/read_headtracking.py`, and `docs/HEADTRACKING_PRELOG.md` (per the issue's final comment). Implementation, per the PR description: a host-side decoder and JSON Lines tool for "aligned copies of six-byte N3 yaw, pitch and mode frames," with short-pipe-read handling. Validation: five pytest cases (signed fields, invalid markers, truncation, short reads, JSON Lines output) and `git diff --check` against `dev`. Remaining validation: "Validate a passive live source and measure fresh pose intervals on the PC with Fast running."

**PR #18 — analysis and stopping point, separate from implementation.** The PR also carried an offline analysis: the proposed `burst_size: 0` recorder change (4 KiB to zero), the 2,048-byte pending replay result (all 2,048 selected at zero, none at 1, 2, or 4 KiB), the "inconclusive 50 ms trial," "stock recorder restoration," a "channel census," and "standalone AR responses." It states: "Zero burst was evaluated offline only. No recorder extension was built or loaded." and "This has not been tested on hardware. Selecting a temporary profile while preserving the event client remains open."

**Review and merge.** nitinbngowda requested three changes on 2026-12-19 (short reads in `iter_samples()`, unit tests in `tests/test_headtracking.py`, base branch `main` → `dev`). NatasFX pushed five commits that day, including the short-read fix and the "Clarify the source of the 200 Hz estimate" and "Document M7 timing, recorder limits and the head-tracking research pause" commits; the base branch was changed to `dev`, the PR was marked ready for review at 19:45, and it was merged on 2026-12-21. The issue was closed, and on 2026-12-22 nitinbngowda noted the v0.6.3 shipment and invited a follow-up issue for "live 100 Hz quaternion streaming."

**Status summary**

| Item | Status | Evidence |
|---|---|---|
| Six-byte decoder + JSONL tool | Implemented and merged | PR #18 summary; issue #17 final comment; 5 pytest passes |
| Short-read handling | Implemented after review | PR review comment; commit `5733a42` |
| Unit tests | Added | PR review request; commit list |
| Base branch `dev` | Changed and merged | PR events; review comment item 3 |
| `burst_size: 0` | Offline replay only; not hardware-tested; no recorder extension built or loaded | PR "Proposed recorder change" and "Bench findings" sections |
| Temporary profile preserving the event client | Open | PR "Proposed recorder change" |
| Live passive acquisition | Open / not implemented | PR summary "Live acquisition ... remain open"; issue #17 follow-up |
| Fast integration | Open / not implemented | PR summary "Fast integration remain open" |
| Gap/duplicate/latency measurement | Open | Issue #17 follow-up; PR remaining validation |
| Axis units and signs confirmation | Open | Issue #17 follow-up |
| End-to-end simulator integration | Not demonstrated | Issue #17 use case is a goal; PR lists no such result |

**What remains unimplemented, especially passive live acquisition.** The deliverable is an offline consumer of already-captured or externally produced six-byte frames. It does not acquire from the goggles. The PR states plainly that live acquisition and Fast integration remain open, and that no recorder extension was built or loaded. The issue's follow-up list identifies the missing piece as a passive live producer, unit/sign confirmation, and gap measurement with Fast video active. No source describes a command, service, or profile that would passively deliver these frames to a PC.

## Unknowns and rejected or unsupported hypotheses

**Unknowns (not found in the allowed sources):**

- Whether any passive, PC-facing head-pose stream exists, and if so its transport, producer, and consumer.
- The units, signs, ranges, and axis convention for the six-byte frame, the 11-byte push, and the 26-byte quaternion message.
- The field layout of the 26-byte quaternion message, and whether it carries roll, quaternion order, or a reference frame.
- The internal rate of the six-byte frame and of the 11-byte push.
- Whether the ~200/s GFLY figure and the ~100 Hz / 99.85 Hz panoramic figure are the same M7 output sampled differently, or different flows.
- Which stream the ~13/s PC figure and the ~78 ms median gaps belong to: six-byte, quaternion, or an unstated mix.
- Gap, duplicate, jitter, latency, and drift behavior for every path, including whether the six-byte path duplicates frames.
- The meaning of response `03` beyond the local doc's parenthetical "rejected when no drone / AR session is linked"; whether it is a hard gate, a capability flag, or a stale-session response.
- Whether the 11-byte path's byte 10 exists and what it is; the source's own accounting is 10 bytes against an 11-byte claim.
- The exact DUSS/bus/physical transport for the quaternion messages, and whether `0x150031`/`0x150032` are DUSS message IDs, command IDs, or something else.
- Whether the 11-byte path is produced by the M7, by `dji_sys`, by `dji_arhome`, or by another component; no producer is named.
- Whether the six-byte frames can be captured without a recorder profile change.
- Any latency budget needed for "responsive" head-look or simulator tracking; the sources set no tolerance.

**Rejected or unsupported hypotheses:**

- Rejected by PR #18: that the six-byte input is confirmed to be the GFLY quaternion stream. The PR states the opposite: "The six-byte input has no confirmed link to the GFLY quaternion stream."
- Rejected by the local doc: that the 11-byte push includes roll. The doc states "2-DOF only; no roll."
- Unsupported: that `burst_size: 0` works on hardware. The PR says it was "evaluated offline only" and "has not been tested on hardware."
- Unsupported: that a temporary recorder profile can be selected while preserving the event client. The PR lists this as still open.
- Unsupported: that the harness provides live acquisition. The PR says live acquisition "remain[s] open."
- Unsupported: that the 13/s is the quaternion rate. Neither source attributes the figure to the quaternion stream specifically.
- Unsupported as a term: "transform-tree readiness flag." The string does not appear in any allowed source. Only the `0x03` response and its one-line gloss exist.
- Unsupported: any specific pose latency, drift rate, gap distribution, or duplicate rate. No allowed source contains such numbers.
- Unsupported: that the local doc's "PROVEN" labels apply to every line. The header claims device verification for the document as a whole; several lines are design/analysis statements, and I did not re-run any measurement.

## Most promising passive read-only route

On these sources only, the most promising passive route is to subscribe independently to the M7 attitude stream: the `0x15`/`0x51` subscription to `dji_arhome` at `@/duss/mb/0x1c06` with `attrib=0x1040` and `payload=[0x01,0x0b]`, then read the `0x15`/`0x32` 26-byte quaternion messages, rather than relying on the GFLY recorder or on the six-byte gimbal-input frame.

Why it ranks first: it is the only path with a documented high internal rate (~100 Hz, measured 99.85 Hz) and documented operation "even without a connected drone," and it is the only path described as carrying full attitude rather than yaw/pitch only. It is also the subscription the device's own application code already performs, so the message is known to be meaningful to the firmware. A passive reader would not need to modify the goggles if it can join the same subscription.

Why the alternatives rank lower: the six-byte path is documented as an input to `dji_sys` that is forwarded into gimbal commands, with no PC export and no confirmed link to the GFLY quaternion stream; the 11-byte path is 2-DOF only with no named producer, no rate, and no PC export; and the GFLY path carries a documented recorder/profile dependency, a `burst_size` that has only been analyzed offline, and a 13/s PC rate whose provenance is unstated.

Evidence still missing, in order of importance: (1) whether a client outside the in-device panoramic player can actually receive `0x15`/`0x32`; (2) whether the `0x03` response to the standalone `0x15`/`0x51` probe is a hard gate that applies to any external subscriber, or only to that probe's context; (3) whether the subscription delivers yaw, pitch, and roll, and in what units, signs, and order; (4) any documented PC-facing export, rate, or latency for this stream; (5) any link, proven or excluded, between this stream and the six-byte frames or the GFLY recorder; (6) whether the stream is continuous or conditional on the panoramic player running.

No such test was performed in this phase. Doing it would require either reading additional source material (which this phase did not permit) or device interaction (which this phase forbade).

## Missing evidence

- A named, reproducible passive producer for the six-byte frame and for the 11-byte push.
- A measurement of the six-byte and 11-byte internal rates, and of whether either is visible to a PC process.
- The 26-byte quaternion field layout, roll inclusion, reference frame, units, signs, and quantization.
- A single measurement session that reports, for one path: producer rate, PC arrival rate, inter-arrival gaps, duplicates, latency, and drift together.
- Clarification of what the ~13/s and ~78 ms figures measure, and on which stream.
- Clarification of the relationship between the ~200/s and ~100 Hz figures, and the provenance of the 200 Hz estimate that the PR commit says was clarified.
- The meaning and scope of response `03`, and whether the `0x15`/`0x51` subscription works standalone under any condition.
- The purpose and effect of `0x15`/`0x08` (`sendHeadTrackConditionToM7`, `payload=[condition_type, val]`) and whether it affects availability of the angle streams.
- The recorder mechanics behind `burst_size: 0`, the 2,048-byte pending case, the inconclusive 50 ms trial, and the "stock recorder restoration"; whether any of it changed recorded content.
- The recorder profile selection constraint: how to apply a temporary profile while preserving the event client.
- Any Fast-integration requirement: whether Fast must be running, whether it consumes the same stream, and what it does to pose availability or rate.
- End-to-end results in a simulator or 360-video viewer, including perceived responsiveness and any latency budget.
- A definition or expansion of GFLY, and confirmation of whether `gls_fly_ctrl` is the same thing (the string is absent from all allowed sources).

## Proposed next bounded read-only steps

All of these are proposals only; none was performed. Steps 1-2 stay inside the three allowed sources. Steps 3-7 would require either following a link out of the allowed pages (not permitted in this phase) or device/PC interaction (also not permitted), so each is marked with what approval or scope change it needs.

1. **Re-audit the local document's byte arithmetic and field lists.** Recompute the six-byte frame (1+2+2+1 = 6) and the 11-byte claim (1+1+4+4 = 10) and compare every enumerated offset against the prose. Proves: whether the 11-byte description is self-consistent and whether an unaccounted byte exists. Touches: reading the local file only. Risk: none.
2. **Build a source-by-source claim matrix for the three streams**, using only the two GitHub pages and the local doc, recording each quote with its URL anchor or line range and marking every attribute as documented, contradicted, or absent. Proves: the exact boundary of what is evidenced, and prevents the 13/s and 200/s figures from being attached to the wrong stream. Touches: reading only. Risk: none.
3. **Read `docs/HEADTRACKING_PRELOG.md` from the PR branch** (the PR links it, but this phase did not follow links). Proves: what the "channel census," "standalone AR responses," "inconclusive 50 ms trial," "stock recorder restoration," and "where testing stopped" sections actually measured, and whether they clarify the `0x03` gate or the 200 Hz provenance. Touches: read-only repository files. Risk: low; requires approval to follow a link out of the two allowed URLs.
4. **Read `src/openn3display/headtracking.py` and `ools/read_headtracking.py` from the merged `dev` branch.** Proves: exactly what the harness accepts (six-byte only? aligned copies? external producer?), whether any passive live source is stubbed or commented out, and how the short-read loop behaves. Touches: read-only repository files. Risk: low; same link-approval requirement.
5. **Re-run the PR's offline replay logic against a saved recorder capture**, if a capture already exists and the replay is deterministic. Proves: whether `burst_size: 0` really selects all pending bytes in the real replay implementation, and whether the 2,048-byte result was reproducible. Touches: an existing capture and the repo's offline tooling; no device. Risk: low if only replayed, but it requires running repository code that this phase has not vetted; explicit review first.
6. **Passive capture test with the existing harness reader, no profile change.** Feed it a passive live source (or a passive capture) and measure fresh-pose intervals, gaps, duplicates, and whether the PC rate approaches 13/s or something else, with Fast running if available. Proves: the real PC-visible rate and gap behavior, and whether a passive live producer exists at all. Touches: the goggles/recorder in a passive, read-only sense and the PC; no configuration writes. Risk: low-moderate; if the source requires a profile or recorder start, this becomes a write operation and must stop before that point.
7. **Standalone subscription probe to test the `0x03` gate** (separate, higher-risk step). Ask whether a subscriber outside the in-device player receives `0x15`/`0x32`, and whether `0x03` is unconditional without a drone/AR session. Proves: whether the most promising route is actually usable passively. Touches: device command/control interfaces, potentially live streaming state. Risk: medium-high; it could disturb a running session and is not read-only in effect. Requires explicit approval and a rollback plan; not proposed for immediate execution.

Suggested order rationale: 1-2 are free and reduce misinterpretation; 3-4 convert the PR's claims into verified text; 5 tests the one recorder hypothesis offline; 6 is the first experiment that could produce a PC-facing rate; 7 is the highest-risk step and should follow 6 only if 6 shows a passive producer but a subscription gate.

## Preliminary feasibility

**PC 360 video head-look.** Preliminary verdict: technically plausible, not demonstrated, readiness low. The sources establish a standalone goggles unit, a stock panoramic player receiving full attitude quaternions at ~100 Hz without a drone, and a PC-visible GFLY rate of ~13 fresh poses/s with ~78 ms median gaps. They do not establish a passive, full-3DOF, low-latency PC feed, and the only 2-DOF paths cannot supply roll. The 13/s fresh-update ceiling and 78 ms median gap are the main constraints for a head-look that must track the wearer continuously, but the sources contain no tolerance or latency budget against which to judge whether that is sufficient. No source demonstrates 360 video re-rendering driven by head pose. What would change the verdict: a passive measured PC stream with full attitude, documented rate/gaps/latency, and a working end-to-end viewer test. Until then this is a research direction, not a capability.

**FPV simulator head tracking.** Preliminary verdict: early-stage research, not ready, no demonstrated integration. The stated use case in issue #17 is "responsive rotation tracking for simulators while the goggles receive PC video," but the PR lists Fast integration as open and the delivered work is an offline pre-log tool for six-byte frames. No source demonstrates simulator input, latency budgets, or full 3-DOF availability. The same constraints apply: ~13/s PC fresh poses, ~78 ms median gaps, no documented pose latency, no roll in the 2-DOF paths, and an unexplained `0x03` subscription gate. What would change the verdict: a passive live producer plus measured intervals and a latency budget, plus a demonstrated simulator integration. This should not be described as available or ready.

Neither verdict should be read as a claim that the approach is infeasible; both are statements about the absence of evidence in the allowed sources.

## Commands and file operations actually performed

- `read_file` on `C:\Users\<user>\OpenN3Display\OpenN3Display\source\docs\HARDWARE_AND_HEADTRACKING.md` — full read, 84 lines, 7,421 bytes, not truncated. No offsets or partial reads.
- `web_extract` on `https://github.com/nitinbngowda/OpenN3Display/issues/17` with default character limit — first retrieval.
- `web_extract` on the same issue URL with `char_limit` 30000 — second retrieval to check for additional comments or content.
- `web_extract` on `https://github.com/nitinbngowda/OpenN3Display/pull/18` with default character limit — first retrieval.
- `web_extract` on the same PR URL with `char_limit` 30000 — second retrieval, which returned the review comment, commit list, and merge event.
- No command was run against any device, ADB, USB, repository, or package manager; no package was installed and no script was run. A single read-only `ls -la` on the study directory was used to confirm its pre-existing contents.
- `write_file` to create `C:\Users\<user>\N3-headtracking-study\REPORT.md`.
- `read_file` on `REPORT.md` (lines 1-40, then 195 to end) to verify existence, structure, and that the write completed.
- `terminal` (`ls -la`) on `C:\Users\<user>\N3-headtracking-study` to confirm the pre-existing directory contents and that only the permitted new file was added. The pre-existing files in that directory were not modified, moved, or deleted.

## Files actually created

- `C:\Users\<user>\N3-headtracking-study\REPORT.md` — the only file created by this phase.
- No other file was created, moved, or deleted. The directory `C:\Users\<user>\N3-headtracking-study` already contained unrelated files before this phase (`phase1-prompt.txt`, `PROOF.txt`, `proof-usage.json`, `run-phase1.ps1`, `run-phase1.py`); they were left untouched.
- No changes were made to `OpenN3Display` or to any device.