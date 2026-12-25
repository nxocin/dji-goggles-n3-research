# DJI Goggles N3 Head Tracking — Phase 3

## Executive summary

- Phase 3 was stationary and read-only by construction. The goggles were not moved, nothing was written to the device, no service, profile, setting or property was changed, and no recorder, event client, queue or process was touched.
- Device identification succeeded: exactly one ADB device is attached, ADB runs as `uid=0(root)` in this session, `ro.product.device` is `e3t_zv300`, and `ro.dji.build.version` is `10.00.59.41`. No serial number is recorded anywhere in this report.
- **Blocker: no `GFLY*.DAT` file exists anywhere reachable through ADB.** Bounded searches over `/data/dji`, `/data`, `/sdcard`, `/storage`, `/mnt`, `/media` and finally a full-filesystem `find / -xdev -name "GFLY*.DAT"` returned zero matches. `/data/dji` contains only `amt`, `analog`, `cfg`, two marker files, a log, a boot script and two clock-counter files; none is a GFLY output. `/storage/self/primary` does not exist at all.
- Because the subject file does not exist, the growth measurement (task 3), the tail capture (task 4) and the structural analysis (task 5) could not be executed. This is a negative result about **availability of the file**, not a negative result about the file's content. No structure, stride, frame, float or timestamp finding is reported, because no bytes were inspected; no layout was inferred or invented.
- `phase3-gfly-tail.bin` was created as a 0-byte marker so the capture artifact slot is verifiable; it contains **zero GFLY bytes**. Its SHA-256 is the SHA-256 of the empty input.
- `phase3-analysis.py` was deliberately not created: there was no input for it to read, and an untested script against non-existent data would add no evidence.
- Effect on the phase-2 conclusion: **none**. Phase 3 neither supports nor weakens the finding that GFLY tail-reading is the best-evidenced passive route, because it measured nothing. The phase-2 figures (199.28 records/s inside GFLY, 12.88 fresh poses/s PC-visible, 200.10 orientation changes/s) remain unreproduced and unchallenged here.
- One new observation worth carrying forward: this device's `ro.dji.build.version` is `10.00.59.41` (Android 9, build incremental 29024), while phases 1–2 refer to "stock firmware 01.00.0900". That string was not returned by any property queried in this phase, so it remains unverified on this unit. This is a provenance discrepancy for phase 2's "PROVEN" labels, not a demonstrated configuration difference.

## Device and file identification

**ADB visibility and privilege.**

`adb devices` reported exactly one attached device, in state `device`. Its serial is not recorded, per the task rule.

`adb shell id` reported:

```
uid=0(root) gid=0(root) groups=0(root),1004(input),1007(log),1011(adb),1015(sdcard_rw),
1028(sdcard_r),3001(net_bt_admin),3002(net_bt),3003(inet),3006(net_bw_stats),
3009(readproc),3011(uhid) context=u:r:su:s0
```

Implication: the session has root-level UID and `su` SELinux context, so the absence of `GFLY*.DAT` is **not** an ordinary file-permission artifact for every path. Several paths were nevertheless denied even in this context (`/data/media`, `/data/vendor`, `/data/anr`, `/data/tombstones`, `/data/ota`, `/data/property`, `/storage`, `/mnt/runtime`, `/mnt/media_rw/emulated`, `/mnt/vendor`), which indicates a constrained or emulated mount namespace rather than normal AOSP behaviour. Search coverage therefore has documented gaps (see below) and is reported as "no matches in accessible paths", not "no such file anywhere on the hardware".

**Properties recorded (identification only).**

| Property | Value | Note |
|---|---|---|
| `ro.product.model` | `Android NATIVE on E3T zv300` | string form contains the expected model token |
| `ro.product.device` | `e3t_zv300` | matches the phase-1/2 expected model |
| `ro.product.manufacturer` | `DJI` | |
| `ro.build.version.release` | `9` | Android 9 user build |
| `ro.build.version.incremental` | `29024` | |
| `ro.build.version.sdk` | `28` | |
| `ro.dji.build.version` | `10.00.59.41` | DJI build version as reported by `getprop` |
| `ro.boot.hw_version` | `02.02.01.00` | hardware version string |
| `ro.dji.firmware.version` | *(empty — property absent or unset)* | no firmware property under this name |
| `init.svc.dji_blackbox_v2` | `running` | service state observed, not changed |
| `init.svc.dji_sys` | `running` | service state observed, not changed |
| `dji.blackbox_service_v2` | `1` | |
| `ro.boot.android_dt_dir` | `/proc/device-tree/firmware_b/android/` | |

Device clock (`adb shell date -u`) reported `2026-12-21T21:05:19Z`; host clock reported `2026-12-22T06:03:21Z`. The device clock is about nine hours behind the host. Device-side timestamps in any future capture therefore cannot be used for host-side correlation without an explicit offset measurement.

Firmware conclusion: the only firmware-ish version the device itself reports through the permitted `getprop` path is `ro.dji.build.version = 10.00.59.41`. The `01.00.0900` figure quoted in phases 1 and 2 was **not** re-confirmed here and no property named `ro.dji.firmware.version` exists on this build.

**GFLY file search (task 2).**

No `GFLY*.DAT` was found. The searches that were run, all read-only, all scoped to locating GFLY outputs:

| Scope | Command intent | Result |
|---|---|---|
| `/data/dji` | `find /data/dji -name "GFLY*.DAT"` | no matches |
| `/data /sdcard /storage` (maxdepth 6) | same name pattern | no matches; several subtrees permission-denied |
| `/data /mnt /storage /sdcard /media` (unlimited depth) | same name pattern | no matches; permission-denied lines only |
| whole accessible filesystem | `find / -xdev -name "GFLY*.DAT"` | no matches |
| case-insensitive variant | `find /data/dji /sdcard /storage -iname "*fly*.dat"` | no matches |
| any `.DAT` under `/data/dji` | `find /data/dji -name "*.DAT"` | no matches |
| `/data/dji/vendor` | `ls` | does not exist |

Directory listings under `/data/dji` (names only, no contents read):

```
/data/dji
  .n3_persist.sha256      102 bytes   2026-12-21 20:54
  .n3_vendor_guard.sh    1057 bytes   2026-12-21 20:53
  amt/                    drwx------  2026-07-15 17:51   (empty)
  analog/                 drwxrwxrwx  2026-12-21 20:57   (binaries and confs; no .DAT)
  cfg/                    drwx------  1970-01-01 01:00   (3 zero-length/empty entries)
  glasses_menu.log   57515 bytes   2026-12-21 21:39
  on_boot.sh            1426 bytes   2026-12-21 20:53
  time_record             19 bytes   2026-12-21 22:04
  time_syscounter          9 bytes   2026-12-21 22:04
  xtables.lock             0 bytes   1970-01-01 01:00
```

`/data/dji/amt` is empty. `/data/dji/cfg` holds three entries that are empty or zero-length with epoch/2026 timestamps. `analog/` contains binaries and config files unrelated to GFLY outputs; their contents were not read. `/sdcard` is a symlink to `/storage/self/primary`, which does not exist, so the SD-card/primary-storage path is unavailable rather than merely empty.

`stat -c "%n %s %Y" /data/dji` returned `/data/dji 4096 1797882851`, confirming that `stat` works and that the directory's mtime is consistent with the 2026-12-21 activity shown in the listing.

**Record for task 2:** no full path, size or mtime could be recorded because no candidate file exists. This is a blocker, not a measurement.

## Growth measurement

**Not executed — no active file exists to measure.** Task 3 requires `stat` of the active GFLY file at least five times over at least ten seconds. There is no file to `stat` (task 2 produced zero candidates), so no host timestamps, sizes, deltas, growth-step pattern or bytes/second figure was produced. Reporting a fabricated growth rate would be the one failure mode this phase is designed to prevent, so none is given.

The protocol that would have been used, and is documented here so it can be run verbatim later, is:

1. Select the most recently modified / actively growing `GFLY*.DAT`; if several exist, record names, sizes and mtimes only, and do not open the others.
2. Take an initial `adb shell stat -c "%n %s %Y"` (and `adb exec-out stat` variant if the format is ambiguous) with a host timestamp.
3. Repeat at roughly 2–3 second intervals for at least 10 seconds of wall-clock time, for at least 5 samples total, capturing host timestamp, size, and mtime each time.
4. Compute per-interval deltas in bytes and implied bytes/second (delta / elapsed host time).
5. Describe the step pattern (e.g. repeated 4096-byte increments) and note whether growth is continuous, bursty, or absent.
6. Confirm the file did not rotate, truncate, or change inode during the window; if it did, record that and stop the growth series.

All of steps 1–6 require the file to exist. None did.

## Capture details

**No capture was taken.** Task 4 requires a binary-safe tail of up to 1 MiB written to `phase3-gfly-tail.bin`, with exact byte count, SHA-256, capture start/end host times, and file size before/after.

- `adb exec-out tail -c 1048576 <path> > phase3-gfly-tail.bin` was **not** executed, because no path exists.
- No `dd` to stdout was used; no read-only byte-range fallback was needed, because there was no range to read.
- File size before/after: not applicable (nothing to read).
- Capture start/end host times: none recorded; the only device read in the vicinity was a directory `stat` and listings, with no byte transfer to the host.
- `phase3-gfly-tail.bin`: created as a **0-byte** file. Size 0 bytes. SHA-256 = `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` (the SHA-256 of the empty input). It is a marker that the capture step could not be executed, **not** an empty capture of a real file. Any downstream tool must reject a 0-byte input as "no data", not as "valid empty stream".

The read-only byte-range method that would be used if a path is later found is `adb exec-out tail -c N <path>` piped straight to the host file (no device-side output file, no device-side redirection), with the host-side `wc -c` and `sha256sum` taken immediately after. Any method requiring a device-side `-o` output, a temporary file, or a shell redirect on the device is excluded by the read-only rule.

## Structural analysis

**Not performed — there were no bytes to analyse.** Tasks 5a–5g all depend on a captured byte range. With 0 bytes, every requested investigation is undefined rather than negative:

| Task | Requested | Status |
|---|---|---|
| 5a | autocorrelation / repeated marker positions for strides 16–512, best candidates and strength | no data; not attempted |
| 5b | `0xFF` occurrences at each offset modulo small strides; aligned `[0xFF,int16,int16,uint8]` consistency | no data; not attempted |
| 5c | aligned float32 in [-1,1] with norm ≈ 1 at a repeated stride; record layout, norm statistics, validation count | no data; not attempted |
| 5d | uint32/uint64 monotonic fields at a repeated stride; tick-rate estimate | no data; not attempted |
| 5e | orientation variance/drift while stationary | no data; not attempted (and "stationary" cannot be asserted about a file that does not exist) |
| 5f | records/second inside the captured range, with arithmetic, versus 199.28/s and 12.88/s | no captured range; arithmetic cannot be shown |
| 5g | fraction of the tail explained by the best layout, remainder unexplained | no tail; not attempted |

Method that would have been applied, so the next run is reproducible:

- **5a:** for each stride in 16…512, compute the normalized autocorrelation of the byte sequence (and of a per-stride word-wise view), plus the count of positions where a fixed marker byte/word repeats at that stride; report the top five strides with score and the score at stride 0/1 as a baseline. A true record stride should show a sharp peak whose offset is stable across the whole range.
- **5b:** for each small stride s and each residue r in 0…s-1, count `0xFF` bytes at positions ≡ r (mod s); report the residue/stride pairs with excess over the uniform expectation. Then test the exact 6-byte pattern `FF <int16 LE> <int16 LE> <uint8>` at every offset, and report how many candidates pass a plausibility test (e.g. int16 values in a plausible angle range, mode byte in a small set) and whether the same offset recurs at a constant stride.
- **5c:** for each candidate stride, for each offset multiple of 4 within the stride, read four consecutive little-endian float32; accept records where all four lie in [-1, 1] and the Euclidean norm is within a tolerance (e.g. 0.99–1.01) of 1; report stride, four offsets, norm min/median/max, and the fraction of candidate records that validate. Require the offset set to be constant across the stride, and require validation on a large fraction of records, before calling anything a layout.
- **5d:** for each stride/offset, read uint32 and uint64 little- and big-endian candidates; test monotonic non-decreasing behaviour and count distinct values; estimate tick rate as (last - first) / (host or device elapsed) and report tick units per second only where the series is clean (monotonic, low jitter, plausible range).
- **5e:** with a layout in hand, compute per-field mean and standard deviation over the captured window, the max adjacent delta, and the fraction of exactly-zero or exactly-constant values. Stationary behaviour is expected to show small variance and possible quantization; a large variance would argue either against stationarity of the subject or against the layout.
- **5f:** records/second = record count / elapsed host seconds, computed from the captured range only; separately, implied growth rate = bytes copied / elapsed, divided by bytes per record, only if the layout gives a fixed record size. Both shown as arithmetic with the numbers. Compare with 199.28/s (inside-file, phase 2) and 12.88/s (PC-visible fresh poses, phase 2), and state explicitly which of the two a given figure corresponds to.
- **5g:** explained fraction = bytes covered by complete validated records / total captured bytes; remainder reported as a count and percentage, with a note on whether the remainder is a header, a trailer, a partial final record, or unstructured.

No candidate layout, stride, offset, rate, or variance figure is reported in this section, because any such number would have to come from bytes that were never read.

## Candidate record layout

**None found. None attempted. Nothing is proposed.**

The task-level rule is explicit: a negative result is valid if the search is documented, and no layout may be invented. The search could not start, because the input file it searches does not exist. Accordingly:

- No record stride is reported.
- No float32 offset set is reported.
- No quaternion norm statistics or validation count are reported.
- No timestamp field or tick rate is reported.
- No stationarity/noise figure is reported.

This is not evidence that GFLY contains no orientation records. It is evidence that this session had no access to a GFLY file. Phase 2's claim that an appended-byte parse yielded "2,013 complete quaternion records" remains a phase-2 observation that this phase neither confirmed nor contradicted.

## Comparison with phase 2

| Phase-2 figure | Meaning | Phase-3 status |
|---|---|---|
| 199.28 records/s inside GFLY | 2,013 quaternion records over a 10.101 s size-snapshot window | Not reproduced; no file, no appended range, no parse |
| 12.88 fresh poses/s PC-visible | 175.79 reads/s of the last 1,024 bytes, median gap 76.5 ms, p95 142.0 ms, max 205.6 ms | Not reproduced; no tail reads, no growth series |
| 199.29/s arithmetic equivalent | 2,013 / 10.101 | Arithmetic from phase 2 only; unused here |
| 200.10 orientation changes/s | 6,031 adjacent pairs over 30.1405 s, all 6,031 nonzero, 6,027 > 0.01°, 4,659 > 0.1° | Not addressed; no poses, no rotation, no motion |
| 184.095/s diagnostic events | 470,307 events over 2,554.7 s from flight 0265 | Not addressed; no diagnostic files read or needed |
| ~13 Hz / ~78 ms | 1/0.0770 ≈ 12.99 and 1/0.0765 ≈ 13.07 | Not measured |

Interpretation:

- Phase 3 **does not weaken** the phase-2 conclusion that GFLY tail-reading is the best-evidenced passive route. A missing file is not a negative result about the route's viability; it is a missing subject. Phase 2's route ranking rests on documented rates and on the fact that a readable, growing recorder file is the only option with measured numbers on both the internal and PC-visible sides. Nothing here removes that.
- Phase 3 **does not strengthen** it either. No new rate, gap, layout, or fraction-of-tail figure was produced, so there is no new evidence to add to the phase-2 case.
- The one thing phase 3 does add is a **provenance caveat**: the device reports `ro.dji.build.version = 10.00.59.41` on Android 9, while phases 1–2 describe "stock firmware 01.00.0900". If `01.00.0900` is the relevant goggles firmware string, it was not present under the queried properties here, so phase 2's "PROVEN ... stock firmware 01.00.0900" labels are unconfirmed on this unit. This is a documentation discrepancy to resolve with the device owner, not a finding that the recorder behaves differently.
- The phase-2 open question — why ~199/s internal and ~13/s PC-visible differ by roughly 15× — is untouched. Phase 3 supplies no data that would narrow it.

## What remains unknown

- Whether a GFLY recorder output exists on this build at all, and if so under what path, mount, or profile. The absence is documented across accessible paths only; `/data/media`, `/data/vendor`, `/data/anr`, `/data/tombstones`, `/data/ota`, `/data/property`, `/storage`, `/mnt/runtime`, `/mnt/media_rw/emulated` and `/mnt/vendor` were denied even as root, so "not present" is not proven for those.
- Whether the absence is because the recorder was never started, because the output went to a denied mount, because the build writes a differently named file, or because the device is a constrained/emulated image.
- Whether `01.00.0900` is the correct firmware identifier for this unit, or whether `10.00.59.41` is.
- The GFLY record layout, offsets, widths, quaternion order, roll policy, reference frame, and whether the device timestamp is per-record or per-block.
- The internal record rate, the PC-visible fresh-pose rate, gap/duplicate/jitter/latency behaviour, and drift — all still open exactly as in phase 2.
- Whether the six-byte frame and the GFLY quaternion records are the same stream. Still unstated by every allowed source, and still untested here.
- Whether any passive, PC-facing full-3DOF pose stream exists. Still open; phase 3 neither found nor excluded one.
- The cause of the ~9 h device/host clock skew, and whether device timestamps can be trusted for correlation.
- Whether a stationary baseline can even be taken on this unit without movement, since no file exists to observe.

## Next bounded step with the owner present

Preconditions (all required, none performed here): the goggles are home and movable; the recorder is known to be running or is started by its normal supported path; the stock `/system/etc/dji.json` hash is recorded before and after; no DJI Assistant, no USB re-enumeration, no profile or marker change, no `burst_size`/`cache_size`/`latency` edit, no event-client restart, no queue drain, and no recorder extension.

Step 1 — establish that the subject exists, read-only:
- Re-run the bounded `find` for `GFLY*.DAT` and, if still absent, ask the device owner which profile/mount produces the recorder output. Do not guess a path and do not widen into unrelated directories.
- If a candidate appears, record full path, size, mtime, and `stat` before any capture.

Step 2 — stationary baseline, exactly the task-3/4 protocol:
- Five or more `stat` samples over at least 10 seconds; record host timestamps, sizes, deltas, step pattern, implied bytes/second.
- One binary-safe tail of at most 1 MiB via `adb exec-out tail -c` to the host file; record exact byte count, SHA-256, host start/end times, size before/after. Keep total copied bytes at or below 4 MiB and the read window at or below 60 s.
- Run `phase3-analysis.py` on that file: 5a–5g exactly as specified, reporting no layout if none validates.

Step 3 — motion, only after step 2 yields a stable layout or a documented absence:
- Three short conditions: stationary baseline, yaw-only, pitch-only (roll only if the mount permits and is separately justified). Same two tail reads per phase, same recording fields, plus the motion description and its timing.
- Decisive outcomes: a fixed-stride record whose yaw/pitch fields respond to yaw-only and pitch-only motion in the expected axes is strong evidence of a usable orientation stream and gives a layout hypothesis. Absence of the six-byte pattern, or a pattern that does not respond to motion, is evidence against the six-byte frame being the GFLY record type — not evidence that the six-byte frame fails to exist elsewhere. Neither structure is stable means the next step is a longer capture, not a configuration change.

Stop conditions (immediate, no exceptions):
- Any need to stop, restart, reconfigure, or profile-switch the official recorder.
- Any `-1001`, event-client failure, or shared-memory permission error.
- Any request to edit a profile, `dji.json`, `burst_size`, `cache_size`, or `latency`.
- Any sign that a streaming session or event client is disturbed.
- Any read that cannot be completed without a write on the device.
- On any of these: stop, do not resume by changing configuration, and restore/verify stock state before reporting.

## Commands actually run

All commands were read-only. No `dd` with an output file, no `exec-out` binary read (nothing to read), no writes, no installs, no service changes, no DJI Assistant. The ADB device serial is redacted per the task rule.

1. `adb devices` → one device (`<serial redacted>`), state `device`; ADB daemon auto-start message.
2. `adb shell id` → `uid=0(root) gid=0(root) groups=... context=u:r:su:s0`
3. `adb shell getprop ro.product.model` → `Android NATIVE on E3T zv300`
4. `adb shell getprop ro.product.device` → `e3t_zv300`
5. `adb shell getprop ro.build.version.release` → `9`
6. `adb shell getprop ro.dji.firmware.version` → *(empty)*
7. `adb shell getprop | grep -i -E 'dji|firm|version'` → property dump including `ro.dji.build.version=10.00.59.41`, `ro.boot.hw_version=02.02.01.00`, `ro.build.version.incremental=29024`, `ro.build.version.sdk=28`, `ro.product.manufacturer=DJI`, `init.svc.dji_blackbox_v2=running`, `init.svc.dji_sys=running`, `dji.blackbox_service_v2=1`. This returned additional property values beyond the four identification keys; no file content was read.
8. `adb shell 'find /data/dji -name "GFLY*.DAT" 2>/dev/null'` → no output
9. `adb shell 'find /data /sdcard /storage -maxdepth 6 -name "GFLY*.DAT" 2>/dev/null'` → no output
10. `adb shell 'ls -la /data/dji'` → directory listing (names, sizes, mtimes only)
11. `adb shell 'ls -la /sdcard'` → symlink to `/storage/self/primary`
12. `adb shell 'find /data /mnt /storage /sdcard /media -name "GFLY*.DAT" 2>&1 | head -50'` → permission-denied lines only, no matches
13. `adb shell 'ls -la /data/dji/analog /data/dji/cfg'` → directory listings only
14. `adb shell 'ls -la /storage/self/primary'` → `No such file or directory`
15. `adb shell 'ls -la /data/dji/amt'` → empty directory
16. `adb shell 'find /data/dji -name "*.DAT" 2>&1 | head -30'` → no output
17. `adb shell 'ls -la /data /sdcard /storage 2>&1 | head -60'` → `/data` listing; permission denied for `/storage` and several `/data` subtrees
18. `adb shell 'ls -la /data/dji/vendor 2>&1 | head -20'` → `No such file or directory`
19. `adb shell 'find / -xdev -name "GFLY*.DAT" 2>/dev/null | head -20'` → no output
20. `adb shell date -u` → `2026-12-21T21:05:19Z`; host `date -u` → `2026-12-22T06:03:21Z`
21. `adb shell 'find /data/dji /sdcard /storage -iname "*fly*.dat" 2>/dev/null | head -20'` → no output
22. `adb shell 'stat -c "%n %s %Y" /data/dji'` → `/data/dji 4096 1797882851`
23. `adb shell getprop ro.product.model` and `adb shell getprop ro.dji.build.version` → `Android NATIVE on E3T zv300` / `10.00.59.41`

Analysis commands: none. No `phase3-analysis.py` was run, because no capture file existed to analyse.

No other command was run against the device. Files outside `/data/dji` and the allowed paths were not read: no logs, no configs, no credentials, no photos, no videos, no personal files were opened, and `glasses_menu.log` was listed but not read.

## Files created

- `C:\Users\<user>\N3-headtracking-study\PHASE3.md` — this report.
- `C:\Users\<user>\N3-headtracking-study\phase3-gfly-tail.bin` — created at **0 bytes**. SHA-256 `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`. It is a zero-length marker recording that the capture step could not be executed; it is not a capture of a GFLY file.
- `phase3-analysis.py` — **not created**. There was no input data to analyse, and a script that has never been exercised against real bytes would be untested tooling. It will be written and tested when a capture exists.

Not created anywhere else. `REPORT.md` and `PHASE2.md` were not modified. Pre-existing files in the study directory (`phase1-usage.json`, `phase2-usage.json`, `phase2-output.txt`, `phase3-prompt.txt`, `run-phase3.py`, `PROOF.txt`, `proof-usage.json`) were not modified, moved, or read for content. No files were created outside `C:\Users\<user>\N3-headtracking-study`.

## Safety confirmation

Each required item is confirmed explicitly:

- **No writes on device.** No `adb push`, no `adb shell` redirect or output-file redirection, no `dd` with a device output path, no `chmod`/`chown`/`rm`/`mv`/`touch`, no mount/bind-mount/remount, no profile, `dji.json`, `burst_size`, `cache_size`, or `latency` edit, and no `BLACKBOX_JSON` or environment change. Every device command was a read: `devices`, `shell id`, `getprop`, `ls`, `stat`, `find`, and `date`. The only byte-bearing device read permitted (`exec-out tail`) was never used because there was no file.
- **No service/profile/config change.** No service was started, stopped, restarted, or killed; `init.svc.*` properties were only read (and showed `dji_blackbox_v2` and `dji_sys` as `running`). No property was set, no profile was selected, no marker was created, and no menu startup customization was touched.
- **No recorder stop.** `dji_blackbox` / `dji_blackbox_v2` was not stopped, restarted, or replaced, and no manual instance was launched. No event client was created, restarted, or drained; no queue was drained; no subscription or control command was sent; the event client was not touched.
- **No subscription/control command.** No `dji_mb_ctrl`, no `0x15`/`0x51`, no `0x150031`/`0x150032`, no `0x15`/`0x08`, and no control or diagnostic command of any kind was sent. Nothing was written to any DUSS/ICC/RPC channel.
- **Capture window and byte limits respected.** Total device read/polling was limited to a few short directory listings and metadata reads, with no polling loop and no 10-second growth window (there was nothing to poll). Zero bytes of GFLY were copied to the PC, well under the 4 MiB cap, and no capture window was opened, so the 60-second capture limit was not approached. `phase3-gfly-tail.bin` is 0 bytes.

Additional confirmations: no OpenN3Display was executed; nothing was installed; no repository code or test was run; `REPORT.md` and `PHASE2.md` were not modified; and no files were created outside the allowed study directory.
