# DJI Goggles N3 research notes

Raw research notes from a read-only investigation of the DJI Goggles N3
(firmware **01.00.0900**, `ro.dji.build.version` 10.00.59.41, device
`e3t_zv300`, root/ADB session), carried out in December 2026. The goal was
head tracking for PC 360 video and simulators, in the context of the
[OpenN3Display](https://github.com/nitinbngowda/OpenN3Display) project.

> **How to read this repository.** `reports/` contains the raw phase reports
> exactly as produced during the study (AI-assisted, then checked), with
> personal data removed: user names, local paths, home/Tailscale addresses.
> Device serial numbers were never recorded. Raw GFLY capture binaries and
> firmware/partition dumps are **not** included: flight-log captures can
> contain personal flight data, and proprietary firmware is not ours to
> redistribute. Claims marked OPEN/unverified in the reports are exactly
> that. The summary below only states what was actually verified.

## Verified findings

### Platform limits

- No Android framework/ART on the goggles (`app_process` and
  `/system/framework` are absent): **APKs cannot run**, and scrcpy does not
  start on the device. On-device apps must be native `.so` programs
  (E420Z SDK / OpenN3Display style).
- **No Wi-Fi.** The only network interfaces are `lo` and `rndis0`
  (USB Ethernet towards the PC, goggles at `192.168.60.2`). The radio link
  to the drone is DJI's proprietary O4 link, not usable Wi-Fi.
- Do not update past firmware 01.00.0900 if you rely on OpenN3Display:
  01.00.1000+ carries a warning from that project.

### Input injection (verified on hardware)

Physical controls produce no readable evdev events, but the DJI UI reacts
to injected events on `ext_key` = `/dev/input/event2` via root ADB
`sendevent`. Verified map (note the inverted directions):

| Code | Effect |
| ---: | --- |
| 108 | up |
| 103 | down |
| 105 | right |
| 106 | left |
| 28 | select |
| 158 | back |
| 1 | back |
| 139 | menu (beep, no visible effect) |
| 102 | home (ignored) |

A long injected "back" goes up only one level; a burst of "back" events
works as a substitute for Home. See `docs/input-injection-and-limits.md`.

### Head tracking

- The IMU is owned by the M7. 6-byte yaw/pitch/mode frames go to
  `dji_sys`; there are 11-byte float yaw/pitch pushes; no roll in that
  stream. A standalone `dji_mb_ctrl` probe is rejected without a linked
  drone/AR session. Details in `docs/HARDWARE_AND_HEADTRACKING.md`.
- OpenN3Display PR #18 (merged in v0.6.3) is an **offline** 6-byte frame
  decoder. The M7 26-byte quaternion stream runs at about **99.85 Hz** in
  the panoramic player even without a drone, but only about **13 fresh
  poses per second** reach the PC through GFLY flight-log output, because
  of buffering. GFLY internally holds about 199 orientation records/s.
- The GFLY files live on a dedicated `/blackbox` mount (phase 4), which is
  why a plain `find / -xdev` does not see them. Pick the active file by
  highest flight/session number, not by timestamp: the goggles clock can
  jump backwards.
- Phases 6-7 captured the active GFLY file while stationary, yawing and
  pitching, with and without a linked drone (motors off). Result: about
  17,300 packets per capture, about 60.4 KB/s regardless of movement,
  entropy 7.91-7.92 bit/byte, and **no quaternion or angle validated at
  any fixed offset**. Payloads look encoded/compressed/encrypted per
  record type. The passive GFLY route to live head tracking is therefore
  considered closed, short of full unaligned dumps plus a known-angle
  sweep with recorded timing (proposed in phase 7, never run).
- `burst_size: 0` was only ever tested offline, never on the goggles.

### Related projects evaluated

- **E420Z N3 ROOT v1.7.0**: compatible with firmware 0900, writes only
  `/vendor` during push plus `/data/local/tmp`, session root with SELinux
  enforcing, Goggles Stream 1080p60 at about 57.9 Mbps with OSD.
  Prerequisites include a verified backup of `/vendor` and key partitions,
  ffmpeg on the PC, and a WinUSB/libusb0 driver for the blackbox
  interface. Coexistence with OpenN3Display is undocumented. Not installed
  during this study.
- **ArmasF31/dji-goggles-n3-pc-stream**: Windows PC-to-N3 1080p60 USB
  streamer with battery/temperature HUD. No IMU/quaternion/GFLY/OpenTrack
  code: useful as streaming/HUD/DUML reference, not a head-tracking
  solution.

## Repository layout

- `reports/PHASE1.md` ... `PHASE7.md` - raw phase reports, in order.
  Phase 1-2: source study. Phase 3: no GFLY in accessible paths.
  Phase 4: the `/blackbox` mount. Phase 5: first active-file capture.
  Phase 6: stationary/yaw/pitch captures. Phase 7: linked-drone captures
  and the closing analysis.
- `docs/HARDWARE_AND_HEADTRACKING.md` - hardware and head-tracking notes
  the study started from.
- `docs/HEADTRACKING_PRELOG.md` - pre-log frame format notes.
- `docs/input-injection-and-limits.md` - input map and platform limits.
- `prompts/` - the exact task prompts given for phases 3-7.
- `scripts/` - capture, segmentation and analysis scripts used.
- `data/` - capture metadata, phase outputs and usage records.

## Safety rules used throughout

Read-only on the device: no writes, no installs, no remounts, no service
changes, no subscription/control commands, nothing read through an fd, no
gdb/strace/ptrace. If you reproduce any of this, keep it that way until
you know exactly what a command does on your own hardware.
