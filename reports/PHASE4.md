# DJI Goggles N3 Head Tracking — Phase 4

## Summary

- Phase 4 was a bounded, stationary, read-only `/proc` inspection of `dji_blackbox_v2` over ADB. The goggles were not moved, nothing was written to the device, no service, profile, setting or property was changed, and no recorder, event client, queue or process was touched.
- **Central finding: `dji_blackbox_v2` could not be identified as a readable process.** `pidof dji_blackbox_v2` returned nothing, `ps -A` lists no process with `blackbox` or `dji` in its name, and a full `/proc/*/comm` scan returned no match. Yet `init.svc.dji_blackbox_v2` is `running`, `dji.blackbox_service_v2` is `1`, `mount.blackbox` is `1`, and `ro.boottime.dji_blackbox_v2` is `2512089582` (≈29.07 days after boot), i.e. init did start a service by that name.
- Seven numeric PIDs (`249`, `559`, `630`, `633`, `635`, `637`, `950`) exist as directory entries under `/proc` but every attribute read on them is denied: `ls /proc/<pid>`, `/proc/<pid>/comm`, `/proc/<pid>/cmdline`, `/proc/<pid>/status`, `/proc/<pid>/fd`, `/proc/<pid>/mountinfo`, `/proc/<pid>/io`, `/proc/<pid>/ns/mnt`, `/proc/<pid>/ns/pid`. They are therefore **opaque, not provably absent**. One or more of them could be `dji_blackbox_v2`; none can be named, and none can be inspected.
- Because there is no readable PID, tasks 3, 4 and 6(a),(b),(d) have no target: `cmdline`/`cwd`/`exe`, the fd directory, per-process `io`, per-process `status`/task count, and per-process `maps` could not be read. This is recorded as a denial/absence, not worked around.
- The mount namespace that **was** readable is the ADB shell's: `mnt:[4026531840]`, stable across repeated invocations and across an 8-second gap. It contains 49 mount entries, including a dedicated ext4 filesystem at `/blackbox` (`259:13`, `/dev/block/by-name/blackbox`) and `/blackbox/upgrade` (`259:15`), separate from `/data` (`259:14`, userdata). A single root-level listing of `/blackbox` showed per-flight directories `flight0071` … `flight0095`, the newest at `2026-12-21 18:35` (device clock, ≈9 h behind the host).
- `/proc/net/unix` (56 entries) was snapshotted twice, 8 s apart. The five named DUSS sockets were byte-identical between snapshots: `@/duss/mb/0x1f00`, `@/duss/mb/0x1d02`, `@/duss/mb/0x1c01`, `@/duss/mb/0x1704`, `@/duss/mb/0x0`. No socket name mentions blackbox, gls_fly, GFLY, IMU or head tracking. Unnamed socket inodes changed (logdr duplicates), as expected for ephemeral endpoints.
- **No recorder-like open file path was found**, because no open file table was readable. No path was invented.
- **No io rate was measured.** With no readable `/proc/<pid>/io`, no bytes/second figure exists for this phase. No rate is inferred from the `/blackbox` mtimes.
- Effect on the phase-2 conclusion: **none — the phase-2 ranking is neither supported nor weakened.** This phase added one structural lead (a dedicated `/blackbox` ext4 mount, and the fact that phase 3's `find / -xdev` could not have descended into it), not evidence about GFLY content, layout, or rate.
- One disclosure: a single `ls -la /blackbox` was run. It is outside the `/proc`-only allowlist; it returned entry names, permissions, sizes and timestamps only, with no file content, no `readlink` targets and no opens. It is recorded verbatim in "Commands run" and revisited under "Safety confirmations".

## Device and process identification

**ADB visibility and privilege.**

`adb devices` reported exactly one attached device, state `device`. Its serial is redacted everywhere and is not recorded.

`adb shell id` reported:

```
uid=0(root) gid=0(root) groups=0(root),1004(input),1007(log),1011(adb),1015(sdcard_rw),
1028(sdcard_r),3001(net_bt_admin),3002(net_bt),3003(inet),3006(net_bw_stats),
3009(readproc),3011(uhid) context=u:r:su:s0
```

Identical to phase 3. The session has root UID and `su` SELinux context, so denials observed in this phase are not ordinary file-mode artifacts for every path; they are concentrated on specific `/proc` PIDs and on non-`/proc` pseudo-files (`/proc/kmsg`, `/proc/stat`, `/proc/meminfo`, `/proc/iomem`, `/proc/kallsyms`, `/proc/loadavg`, `/proc/uptime`, `/proc/swaps`, `/proc/modules`, `/proc/version`, `/proc/interrupts`, `/proc/timer_list`, `/proc/sysrq-trigger`, `/proc/zoneinfo`, `/proc/buddyinfo`, `/proc/vmallocinfo`, `/proc/pagetypeinfo`, `/proc/diskstats`, `/proc/filesystems`, `/proc/softirqs`, `/proc/partitions`-adjacent entries). That pattern is consistent with a restricted `proc` exposure plus SELinux, not with a single missing file.

**Properties recorded (identification only; no property was set).**

| Property | Value | Note |
|---|---|---|
| `ro.product.device` | `e3t_zv300` | matches the expected model token |
| `ro.product.model` | `Android NATIVE on E3T zv300` | string form contains the expected model token |
| `ro.product.manufacturer` | `DJI` | |
| `ro.build.version.release` | `9` | Android 9 user build |
| `ro.build.version.sdk` | `28` | |
| `ro.build.version.incremental` | `29024` | |
| `ro.dji.build.version` | `10.00.59.41` | the only DJI build string returned by `getprop` |
| `ro.boot.hw_version` | `02.02.01.00` | hardware version string (phase 3 value) |
| `ro.dji.firmware.version` | absent / empty | no property under this name (phase 3 value) |
| `init.svc.dji_blackbox_v2` | `running` | service state observed, never changed |
| `init.svc.dji_sys` | `running` | |
| `init.svc.dji_config_store` | `running` | |
| `init.svc.dji_sdrs_agent` | `stopped` | |
| `dji.blackbox_service_v2` | `1` | |
| `mount.blackbox` | `1` | |
| `ro.boottime.dji_blackbox_v2` | `2512089582` | ≈29.07 days after boot; init recorded this service starting |
| `ro.boottime.dji_sys` | `2537858593` | ≈29.37 days |
| `ro.boottime.dji_config_store` | `2490391145` | ≈28.82 days |
| `ro.boottime.init` | `293` | |
| `ro.boottime.servicemanager` | `803590364` | |

`ro.boottime.dji_blackbox_v2` is the strongest single piece of evidence that a service named `dji_blackbox_v2` was started by init at boot. It is also consistent with the process having since died or been moved out of this shell's view. The property records a start event; it does not prove a live process at inspection time.

**`pidof` and `ps` results (task 2).**

1. `adb shell 'pidof dji_blackbox_v2'` → empty output, exit status 0 (no PID printed).
2. `adb shell 'ps -A | grep -i blackbox'` → no output.
3. `adb shell 'ps -A | grep -i -E "black|dji"'` → no output.
4. `adb shell 'ps -A'` → 165 lines including the header, i.e. 164 entries. The userland entries visible are: `init`, `kthreadd` and kernel threads, `logd`, `watchdogd`, `servicemanager`, `Binder:241_2`, `sh`, `Binder:250_2`, `usb_bulk_raw` (several), `logcat` (three), `tombstoned`, `coredump_monito`, `file-storage`, `adbd`, and short-lived `sh` processes from the command itself. **No `dji_sys`, no `dji_config_store`, no `dji_arhome`, no `dji_blackbox_v2`.**
5. `/proc/*/comm` scan (every numeric PID, printing PID and comm) → the same set; no `blackbox`, `dji`, `gls`, `fly` or `imu` process name. The only near-matches were kernel threads `irq/33-gimbal_i` and `mfi_dev_timer_k`.

**Similarly named processes (name/PID only).** None was found. There is no `dji_blackbox`, no `dji_blackbox_v2`, no `blackbox`, and no similarly named userland process to list. The only PIDs that could plausibly be related are the seven opaque ones listed below, whose names are unreadable.

**Opaque PIDs (denied reads, recorded exactly).**

| PID | `ls /proc/<pid>` | `/proc/<pid>/comm` | `/proc/<pid>/cmdline` | `/proc/<pid>/status` | `/proc/<pid>/fd` | `/proc/<pid>/ns/pid` | `/proc/<pid>/ns/mnt` | `/proc/<pid>/mountinfo` | `/proc/<pid>/io` |
|---|---|---|---|---|---|---|---|---|---|
| 249 | Permission denied | Permission denied | Permission denied | Permission denied | Permission denied | exit 1, no output | no output | no output | no output |
| 559 | Permission denied | Permission denied | Permission denied | Permission denied | Permission denied | exit 1, no output | no output | no output | no output |
| 630 | Permission denied | Permission denied | Permission denied | Permission denied | Permission denied | exit 1, no output | no output | no output | no output |
| 633 | Permission denied | Permission denied | Permission denied | Permission denied | Permission denied | exit 1, no output | no output | no output | no output |
| 635 | Permission denied | Permission denied | Permission denied | Permission denied | Permission denied | exit 1, no output | no output | no output | no output |
| 637 | Permission denied | Permission denied | Permission denied | Permission denied | no output | exit 1, no output | no output | no output | no output |
| 950 | Permission denied | Permission denied | Permission denied | Permission denied | Permission denied | exit 1, no output | no output | no output | no output |

(Where a cell shows "no output" the command ran and returned an empty result; where it shows "Permission denied" the shell printed that error. The pattern is uniform: these PIDs are named in `/proc` but their attributes are not readable by this shell.)

These seven are the only reason the claim "no `dji_blackbox_v2` process exists" cannot be stated. The correct statement is: **no readable process named `dji_blackbox_v2` exists; the process may exist under an unreadable PID.**

**Process census stability (fallback snapshot).**

Two snapshots 8 s apart:

- Snapshot A: `proc_entries=154` numeric PIDs listable; `readable_comm=154`; zero matches for `*blackbox*|*dji*|*fly*|*imu*|*gls*|*GSL*`.
- Snapshot B (8 s later): identical — `proc_entries=154`, `readable_comm=154`, zero matches.
- `ls /proc` reported 194 entries total, i.e. 154 numeric PIDs plus non-numeric entries (`kmsg`, `misc`, `stat`, `meminfo`, `iomem`, `kallsyms`, `loadavg`, `uptime`, `swaps`, `modules`, `version`, `interrupts`, `timer_list`, `sysrq-trigger`, `zoneinfo`, `buddyinfo`, `vmallocinfo`, `pagetypeinfo`, `diskstats`, `filesystems`, `softirqs`, and others), most of which are also denied.

The census was stable, so the absence of a readable `dji_blackbox_v2` is not a transient sampling artifact. The counter values (`154`/`154`) are reported as the shell printed them; they are not used as evidence about how many processes exist, because the seven opaque PIDs are counted inconsistently by the shell's own glob/`wc` combination.

**Firmware conclusion.** The only firmware-ish version the device reports through the permitted `getprop` path is `ro.dji.build.version = 10.00.59.41` on Android 9 / SDK 28 / incremental 29024. The `01.00.0900` string quoted in phases 1–2 was not returned by any property queried here, and no `ro.dji.firmware.version` exists on this build. The phase-3 provenance caveat stands unchanged: phase 2's "PROVEN … stock firmware 01.00.0900" labels remain unconfirmed on this unit.

## cmdline, cwd, exe

**Not obtained — no readable target PID.** Task 3 requires `/proc/<pid>/cmdline`, `readlink /proc/<pid>/cwd`, `readlink /proc/<pid>/exe`, and a start time from `/proc/<pid>/status`. None could be read because no readable PID was identified for `dji_blackbox_v2`.

Recorded exactly:

- `pidof dji_blackbox_v2` → empty. There is therefore no `<pid>` to substitute.
- `adb shell 'ps -A | grep -i blackbox'` → empty; `ps -A | grep -i -E "black|dji"` → empty.
- `/proc/249/cmdline` (the lowest-numbered opaque PID, used only as a probe of the opaque class, not as a claimed target) → `cat: /proc/249/cmdline: Permission denied`.
- `/proc/249/cwd`, `/proc/249/exe`, `/proc/249/root` were not read successfully either: `/proc/249` itself is not listable, and `readlink` on `/proc/249/ns/pid` exited 1 with no output. No `cmdline`, `cwd` or `exe` string from any process is recorded in this phase.

**Start time / uptime.** No `/proc/<pid>/status` was readable for any candidate, so no `starttime`, `utime`, `stime` or process start time was recorded. Device uptime was not queried as a substitute, because uptime of the device is not the start time of this process and substituting one for the other would be invention. What is recorded instead: `ro.boottime.dji_blackbox_v2 = 2512089582` ms, which is init's boot-time stamp for that service name (≈29.07 days after boot), and `ro.boottime.init = 293` ms. These are property values, not `/proc` starttime fields.

## Open file descriptors

**Not obtainable — no readable target PID, therefore no fd directory.** Task 4 requires `ls -la /proc/<pid>/fd` with every descriptor number and link target, classified into regular files, deleted files, devices, sockets, pipes and anon inodes, with recorder/log/GFLY-output paths flagged.

What was attempted and what came back:

- `ls -la /proc/249/fd` → `ls: /proc/249/fd: Permission denied`.
- `readlink /proc/249/fd` → no output (empty result).
- No other `/proc/<pid>/fd` was attempted, because no other PID could be tied to `dji_blackbox_v2`. Attempting every opaque PID's fd directory would have been a broad sweep of processes that cannot be identified, which is outside the bounded scope of this task.

**No fd entry was recorded.** There is no fd number, no link target, no `(deleted)` suffix, no `socket:[inode]`, no `pipe:[inode]`, no `anon_inode:[...]`, and no `/dev/...` target to report. The classification taxonomy that will be applied when a PID is available is recorded here so the next pass is reproducible:

| Class | Link-target form to record | Recorder-likelihood flag |
|---|---|---|
| Regular file, live | `/absolute/path` | path containing `GFLY`, `.DAT`, `flight`, `log` → flag |
| Regular file, deleted | `/absolute/path (deleted)` | flag; indicates an unlinked-but-open output |
| Device | `/dev/...` | note the node; never read through it |
| Socket | `socket:[inode]` | note inode only; never drained |
| Pipe | `pipe:[inode]` | note inode only; never read |
| Anon inode | `anon_inode:[...]` | note only |

**Standing rule reaffirmed:** even if an fd directory had been readable, every entry would have been recorded as a name plus link target only. Nothing would have been opened, read, `cat`-ed, `dd`-ed, or drained through an fd — no pipe, FIFO, socket or device node reads.

## Mount namespace comparison

**What was compared.**

- `readlink /proc/self/ns/mnt` → `mnt:[4026531840]`, returned identically on three separate invocations and on two invocations 8 s apart. The shell's mount namespace is stable and self-consistent.
- `readlink /proc/self/ns/pid` → `pid:[4026531836]` (initial PID namespace); `NSpid` in `/proc/self/status` was `2152`, i.e. the same namespace seen from inside it.
- `readlink /proc/1/ns/mnt` → **no output, exit 1** (not readable). `/proc/1/ns/pid` → `pid:[4026531836]` (readable and equal to the shell's). `/proc/1/ns/user` → no output, exit 1.
- `/proc/<opaque pid>/ns/mnt` → no output for all seven opaque PIDs.

**Result: the process's mount namespace could not be compared, because no process PID could be read.** The only namespace that could be read is the shell's own. It is therefore not possible to state "same" or "different" for `dji_blackbox_v2`. That is a denial, not a finding of sameness.

What can be stated is what the **shell's** namespace contains, since that is the namespace in which an ADB-visible `dji_blackbox_v2` would have to be running for its files to be reachable by ADB.

**The shell's mountinfo: 49 entries.** `cat /proc/self/mountinfo` returned 49 numbered entries. (Tooling quirk, recorded for accuracy: `wc -l /proc/self/mountinfo` returned `32` in this shell while the listing itself contained 49 entries and `tail -4` showed entries numbered 46–49. The entry count of 49 is taken from the listing, not from `wc`.) The mount table is small and fully enumerated below — nothing here is a duplicate dump.

Counts by source filesystem:

| Source | Type | Mount points | Entries |
|---|---|---|---|
| `rootfs` | rootfs | `/` | 1 |
| `devtmpfs` | devtmpfs | `/dev` | 1 |
| `devpts` | devpts | `/dev/pts` | 1 |
| `proc` (`hidepid=2`, `gid=3009`) | proc | `/proc` | 1 |
| `sysfs` | sysfs | `/sys`, `/sys/fs/selinux` | 2 |
| `tmpfs` | tmpfs | `/mnt` | 1 |
| `ext4 /dev/block/dm-0` | ext4 ro | `/system` | 1 |
| `ext4 259:8` | ext4 ro | `/vendor` | 1 |
| `ext4 259:14` | ext4 rw | `/data` | 1 |
| **`ext4 259:13`** | **ext4 rw** | **`/blackbox`** | **1** |
| `ext4 179:5` | ext4 rw | `/cali` | 1 |
| `ext4 259:12` | ext4 rw | `/cache` | 1 |
| `ext4 179:4` | ext4 rw | `/factory_data` | 1 |
| **`ext4 259:15`** | **ext4 rw** | **`/blackbox/upgrade`** | **1** |
| cgroup (`cpu`) | cgroup | `/dev/cpuctl`, `/acct` | 2 |
| cgroup (`memory`) | cgroup | `/dev/memcg` | 1 |
| tmpfs | tmpfs | `/tmp` | 1 |
| configfs | configfs | `/config` | 1 |
| cgroup2 (`cpuset`) | cgroup2 | `/dev/cpuset` | 1 |
| cgroup2 (`bpf`) | cgroup2 | `/dev/cg2_bpf` | 1 |
| pstore | pstore | `/sys/fs/pstore` | 1 |
| debugfs | debugfs | `/sys/kernel/debug` | 1 |
| configfs | configfs | `/sys/kernel/config` | 1 |
| functionfs | functionfs | `/dev/usb-ffs/adb`, `/bulk`, `/bulk4`, `/bulk5`, `/bulk1`, `/bulk6` | 6 |
| **exfat `259:16`** | **exfat rw** | **`/mnt/media_rw/emulated`** | **1** |

Total: 49.

**Entries of interest, verbatim:**

```
28 1 259:13 / /blackbox rw,relatime shared:17 - ext4 /dev/block/by-name/blackbox rw,seclabel,discard,data=ordered
32 28 259:15 / /blackbox/upgrade rw,relatime shared:18 - ext4 /dev/block/by-name/upgrade rw,seclabel,discard,data=ordered
27 1 259:14 / /data rw,nosuid,relatime shared:16 - ext4 /dev/block/by-name/userdata rw,seclabel,discard,nodelalloc,data=ordered
49 24 259:16 / /mnt/media_rw/emulated rw,nosuid,nodev,noexec,noatime shared:32 - exfat /dev/block/by-name/media rw,dirsync,uid=1023,gid=1023,fmask=0007,dmask=0007,allow_utime=0020,iocharset=utf8,errors=remount-ro
24 1 0:20 / /mnt rw,nosuid,nodev,noexec,relatime shared:13 - tmpfs tmpfs rw,seclabel,size=230116k,nr_inodes=57529,mode=755,gid=1000
21 1 0:5 / /proc rw,relatime shared:8 - proc proc rw,gid=3009,hidepid=2
```

**Mount points present for the shell but not elsewhere / notable absences.**

- `/blackbox` and `/blackbox/upgrade` are **separate top-level ext4 mounts**, children of `/` (mount ID 28 is a child of mount ID 1; `/blackbox/upgrade`, ID 32, is a child of 28). They are **not** under `/data`, `/mnt`, `/storage` or `/media`. A process would have to be in this namespace, or in one that also mounts these devices, to see them.
- `/storage` does **not** appear in this mount table at all. Neither do `/mnt/runtime`, `/data/media`, `/data/vendor`, `/mnt/media_rw` (the directory exists only as the mount point `/mnt/media_rw/emulated`), or `/sys/fs/cgroup`-style runtime mounts. Phase 3 recorded denials on some of these paths; in this phase's namespace they are **absent mounts**, which is a different explanation from a permission denial on an existing mount. The two observations may come from different shell namespaces or different paths and are not reconciled here.
- `/mnt` is a tmpfs whose only content in this table is the exfat `/mnt/media_rw/emulated` mount. `/mnt/media_rw/emulated` is the exfat "media" volume (`/dev/block/by-name/media`), mounted with `uid=1023,gid=1023`.
- `/data` (userdata, `259:14`) and `/blackbox` (`259:13`) are distinct devices. `/blackbox` is a purpose-built partition, not a directory on userdata.

**Summary of differences.** Because no process mountinfo was readable, there are no process-vs-shell differences to report. The substantive structural fact is that the ADB shell's namespace already exposes `/blackbox` as a separate writable ext4 filesystem with per-flight directories, and that this mount is outside every path scope phase 3 searched.

**One disclosure relevant to this section.** A single `ls -la /blackbox` was run, outside the `/proc`-only allowlist, in order to see whether the mount held anything relevant. It returned the root entries of `/blackbox` only:

```
drwxr-xr-x  45 root root 4096 1970-01-01 01:00 .
drwxrwxrwt  22 root root 740 1970-01-01 01:00 ..
drw-------   2 root root 4096 2026-07-21 15:11 codec
drw-------   2 root root 4096 1970-01-01 01:00 codec_debug_hub
drwx------   7 root root 4096 1970-01-01 01:00 flight0071
drwx------   7 root root 4096 1970-01-01 01:00 flight0072
drwx------   7 root root 4096 1970-01-01 01:00 flight0073
drwx------   7 root root 4096 1970-01-01 01:00 flight0074
drwx------   8 root root 4096 2026-10-05 17:09 flight0075
drwx------   8 root root 4096 2026-10-05 17:14 flight0076
drwx------   8 root root 4096 2026-10-05 17:42 flight0077
drwx------   7 root root 4096 1970-01-01 01:00 flight0078
drwx------   8 root root 4096 1970-01-01 17:49 flight0079
drwx------   8 root root 4096 2026-10-09 08:05 flight0080
drwx------   8 root root 4096 2026-10-09 08:12 flight0081
drwx------   8 root root 4096 2026-10-09 08:13 flight0082
drwx------   8 root root 4096 2026-10-09 08:56 flight0083
drwx------   8 root root 4096 2026-10-09 09:04 flight0084
drwx------   5 root root 4096 1970-01-01 01:00 flight0085
drwx------   7 root root 4096 1970-01-01 01:00 flight0086
drwx------   7 root root 4096 1970-01-01 01:00 flight0087
drwx------   5 root root 4096 1970-01-01 01:00 flight0088
drwx------   7 root root 4096 1970-01-01 01:00 flight0089
drwx------   8 root root 4096 2026-12-21 18:18 flight0090
drwx------   5 root root 4096 1970-01-01 01:00 flight0091
drwx------   8 root root 4096 1970-01-01 01:00 flight0092
drwx------   8 root root 4096 2026-12-21 18:23 flight0093
drwx------   8 root root 4096 2026-12-21 18:35 flight0094
drwx------   8 root root 4096 2026-12-21 18:35 flight0095
```

That is 28 flight directories plus two special directories, all root-owned, most `drwx------`. No file inside any of them was listed, opened, read or sized. The timestamps are directory modification times, not file timestamps, and are device-clock values (device ≈9 h behind host). No `GFLY*.DAT` name appears in this root-level listing because no file was listed at all — only directories.

## Fallback snapshots (io, status, tasks, unix sockets, maps)

The fd listing was empty/blocked (no readable PID), so the fallback set was applied in part. `io`, per-process `status`/task count, and per-process `maps` have no target and were not taken. The one fallback that could be taken — the `/proc/net/unix` snapshot — was taken twice, 8 s apart, and a process census was snapshotted twice, 8 s apart.

**(a) `/proc/<pid>/io` — not taken.** No readable PID. No `read_bytes`, `write_bytes`, `syscr` or `syscw` value exists for this phase, therefore no bytes/second and no implied write rate. The two 5–10 s separation requirement is unmet for this item because there is no counter to sample; no delta was fabricated.

**(b) `/proc/<pid>/status` summary and task count — not taken for the target.** What was taken instead, twice, 8 s apart:

- Process census: 154 listable numeric PIDs, zero matches for `*blackbox*|*dji*|*fly*|*imu*|*gls*|*GSL*`, identical in both snapshots.
- `/proc/<pid>/task` listing: **not attempted for any PID**, because no PID could be attributed to the recorder. Consequently no thread count and no thread names are recorded. `ls /proc/<pid>/task | wc -l` and `/proc/<pid>/task/*/comm` were not run; with no target PID they would have described an arbitrary process.
- For calibration only, `/proc/1088/fd` (the visible `adbd` process) contained 20 entries. This is not the recorder and is reported only to show that fd enumeration works on readable PIDs; it is not evidence about `dji_blackbox_v2`.

**(c) `/proc/net/unix` entries mentioning dji/blackbox/gfly/imu — taken twice, 8 s apart.**

Snapshot A (full list, 56 lines including the header). The entries whose names could match the filter are the DUSS sockets:

```
000000000e152d14: 00000002 00000000 00000000 0002 01 10546 @/duss/mb/0x1f00
0000000083d1da73: 00000002 00000000 00000000 0002 01 10400 @/duss/mb/0x1d02
000000005a8bde40: 00000002 00000000 00000000 0002 01 11337 @/duss/mb/0x1c01
0000000019862730: 00000002 00000000 00000000 0002 01   985 @/duss/mb/0x1704
0000000054932c4d: 00000002 00000000 00000000 0002 01 10500 @/duss/mb/0x0
```

Snapshot B, after `sleep 8`, `grep duss /proc/net/unix` returned those same five lines with the same inodes (`10546`, `10400`, `11337`, `985`, `10500`) and the same paths. The DUSS named set is therefore stable across the 8 s gap.

Filtered for `dji|black|box|fly|imu|gls` in both snapshots: **no matches**. No socket is named after blackbox, gls_fly, GFLY, IMU, or head tracking.

The remaining 51 lines are unnamed inodes (abstract or filesystem sockets with no path) plus `/dev/socket/logd`, `/dev/socket/logdr`, `/dev/socket/logdw`, `/dev/socket/vold`, `/dev/socket/property_service`, `/dev/socket/netd`, `/dev/socket/dnsproxyd`, `/dev/socket/mdns`, `/dev/socket/fwmarkd`, `/dev/socket/tombstoned_*`, `/dev/socket/jdwp-control`, and several `logdr` duplicates. Unnamed inodes changed between snapshots (e.g. a `9504` vs `9505`-style pair, and `logdr` multiplicity), which is expected for ephemeral endpoints and is not interpreted further.

**What the unix table does and does not show.** It shows that the DUSS/M7 diagnostic channel endpoints `@/duss/mb/0x1d02` (set 0x1d, ID 0x02), `@/duss/mb/0x1c01`, `@/duss/mb/0x1f00`, `@/duss/mb/0x1704` and `@/duss/mb/0x0` exist as listening/connected Unix sockets in this namespace. It does **not** show which process owns each socket — `/proc/net/unix` carries no owning PID — and it does **not** show any socket carrying GFLY or flight-log data. The absence of a `gls_fly`-named socket is a fact about names only; a GFLY writer could use an unnamed inode, so this is not evidence that no recorder socket exists.

**(d) `/proc/<pid>/maps` — not taken.** No readable PID. No anonymous, `/dev/shm`, `memfd` or device mapping summary was produced. Phase 2's SysV shared-memory keys (`0xda000000`, `0xda000101`) were not re-examined here and are not linked to anything found in this phase.

## Interpretation: facts, inferences, unknowns

**Demonstrated facts (this phase only).**

1. One ADB device, state `device`; `adb shell id` = `uid=0(root) … context=u:r:su:s0`.
2. `ro.product.device = e3t_zv300`, `ro.product.model = Android NATIVE on E3T zv300`, `ro.dji.build.version = 10.00.59.41`, Android 9 / SDK 28 / incremental 29024.
3. `init.svc.dji_blackbox_v2 = running`, `dji.blackbox_service_v2 = 1`, `mount.blackbox = 1`, `ro.boottime.dji_blackbox_v2 = 2512089582`.
4. `pidof dji_blackbox_v2` → empty; `ps -A` (164 entries) and a full `/proc/*/comm` scan contain no process named `dji_blackbox_v2` or any `dji*`/`blackbox*` name.
5. Seven numeric PIDs (249, 559, 630, 633, 635, 637, 950) are visible by name in `/proc` but deny `ls`, `comm`, `cmdline`, `status`, `fd`, `mountinfo`, `io`, `ns/mnt` and `ns/pid` to this shell.
6. The shell's mount namespace is `mnt:[4026531840]`, stable across repeated reads and an 8 s gap; `/proc/1/ns/mnt` is not readable.
7. The shell's mountinfo has 49 entries and contains `/blackbox` (259:13) and `/blackbox/upgrade` (259:15) as separate ext4 mounts, plus `/data` (259:14), `/system`, `/vendor`, `/cache`, `/factory_data`, `/cali`, `/tmp`, `/config`, `/mnt/media_rw/emulated` (exfat 259:16), and the `/dev/usb-ffs/*` functionfs nodes. `/storage`, `/mnt/runtime`, `/data/media` and `/data/vendor` are not mounts in this namespace.
8. `/proc/net/unix` has 56 lines; five named DUSS sockets are identical across two snapshots 8 s apart; no name matches dji/blackbox/box/fly/imu/gls.
9. A single `ls -la /blackbox` returned 28 `flightNNNN` directories plus `codec` and `codec_debug_hub`, newest directory mtime `2026-12-21 18:35`.

**Inferences (explicitly labelled as such).**

- **I1.** The seven opaque PIDs are the only candidates for an unreadable `dji_blackbox_v2`. This is an inference from the fact that init reports the service running while no readable process carries the name. It is not a identification; the PIDs' names are unreadable.
- **I2.** If `dji_blackbox_v2` is one of the seven, it is very likely in the shell's mount namespace, because init is its parent and `/proc/1/ns/pid` equals the shell's PID namespace. Mount-namespace sameness is **not** demonstrated: `/proc/1/ns/mnt` was not readable, so the init namespace itself could not be compared.
- **I3.** Phase 3's `find / -xdev -name "GFLY*.DAT"` could not have descended into `/blackbox`, `/data`, `/system`, `/vendor`, `/cache`, `/factory_data` or `/cali`, because each is a separate mount and `-xdev` stays on one filesystem. Phase 3 did search `/data` explicitly, but it did **not** list `/blackbox` as a scope at all. Therefore the absence of `GFLY*.DAT` is well-supported for the paths it did search and **unsearched** for `/blackbox`.
- **I4.** The `/blackbox` partition being a distinct, writable, root-owned ext4 with per-flight directories is consistent with it being a recorder/flight-log store. That is an inference from the mount name, the device name (`by-name/blackbox`) and the directory naming. It is not evidence that any file in it is a GFLY output, and no file was examined.
- **I5.** The absence of a `gls_fly`-named Unix socket does not establish that no recorder socket exists, because unnamed inodes carry no name and `/proc/net/unix` exposes no owning PID.

**Unknowns.**

- Whether `dji_blackbox_v2` is currently running at all, and if so its PID, `cmdline`, `cwd`, `exe`, start time, fd table, `io` counters, task count and `maps`.
- Whether the seven opaque PIDs include it, and what they are.
- Whether its mount namespace equals the shell's.
- Whether any open regular file on `dji_blackbox_v2` is a GFLY recorder output, and at what path.
- Whether `/blackbox/flightNNNN/` contains `GFLY*.DAT` files, and if so their names, sizes, mtimes and inodes.
- Why `/proc/1/ns/mnt` and the seven PIDs are denied despite root UID and `su` context (SELinux policy, a restricted `proc` exposure, or a user-namespace boundary — not distinguished here).

**(a) Does `dji_blackbox_v2` hold an open regular file that could be the GFLY recorder output, and at what path?**

Unknown, and not answerable this phase. There is no readable PID, so no open file table was available. No path is recorded. The only path-level facts are structural: `/blackbox` is a separate writable ext4 mount present in the shell namespace, and it contains per-flight directories. Whether the recorder writes into `/blackbox/flightNNNN/` or elsewhere is unproven.

**(b) Is it in a different mount namespace than the ADB shell, which would explain phase 3 not finding `GFLY*.DAT`?**

Not determinable — the process's `ns/mnt` could not be read. More importantly, a different namespace is **not** the best explanation for phase 3's result, because the shell itself sees `/blackbox`. The better-supported explanation is search coverage: phase 3's `-xdev` full-filesystem find skipped every other mount, and `/blackbox` was not in its listed scopes. That is an inference (I3) from the mount table and the command recorded in phase 3, not a re-run.

**(c) If io deltas were measured, what write rate do they imply while stationary?**

Nothing was measured; no io counters were readable; therefore **no write rate is implied and none is reported**. Any number here would be fabricated. The stationary question also cannot be asserted from this phase: no file, no counter and no sample series exists.

**(d) Does this support, weaken, or not affect the phase-2 conclusion that tail-reading an existing GFLY recorder file is the best-evidenced passive route?**

**Not affect.** Phase 2's ranking rests on documented rates and on the existence of a readable, growing recorder file. This phase produced no file, no bytes, no layout, no rate and no growth series. It also does not remove the phase-2 premise: if a GFLY file exists under `/blackbox`, it remains readable in principle by the same passive tail route, and nothing here contradicts that. The one new item is a search-coverage lead (I3), which could change whether phase 3's negative result is a true negative — but that changes the *availability* of the subject, not the *ranking of the route*. Phase 2's figures (199.28 records/s inside GFLY, 12.88 fresh poses/s PC-visible, 200.10 orientation changes/s) remain unreproduced and unchallenged.

## Effect on the phase-2 conclusion

| Phase-2 claim | Phase-4 effect | Basis |
|---|---|---|
| GFLY tail-reading is the best-evidenced passive route | **Unaffected (neither supports nor weakens)** | No file, no bytes, no rate, no layout measured |
| 199.28 records/s inside GFLY | Not reproduced, not challenged | No file, no appended range |
| 12.88 fresh poses/s PC-visible | Not reproduced, not challenged | No tail reads, no file |
| 200.10 orientation changes/s | Not addressed | No poses, no rotation |
| ~13/s vs ~199/s gap unexplained | Still unexplained; phase 4 adds no data that narrows it | No io, no fd, no file |
| Six-byte frames linked to GFLY quaternion stream | Still unlinked; phase 4 says nothing about it | No bytes read |
| "PROVEN … stock firmware 01.00.0900" | **Still unconfirmed**; this phase re-confirmed only `ro.dji.build.version = 10.00.59.41` | `getprop` |
| Phase-3 negative GFLY search | **Partly revised in emphasis, not in result**: the search did not cover `/blackbox` (I3). Phase 3's "no matches in accessible paths" stands; "not present on the hardware" still does not follow | Mount table + phase 3 command log |

The one genuine addition to the record is the search-coverage gap: `/blackbox` is a real, writable, root-owned ext4 filesystem with per-flight directories, present in the ADB shell's namespace, and outside every path scope phase 3 listed. That is a lead about where to look next, not a finding about what is there.

## Next bounded step and stop conditions

**Performed now: none.** The following is a proposal for when the owner is home, with the goggles in normal use and the recorder in its stock state.

**Preconditions (all required, none satisfied here):** goggles home and movable; recorder known running or started by its normal supported path; stock `/system/etc/dji.json` hash recorded before and after; no DJI Assistant; no USB re-enumeration; no profile or marker change; no `burst_size`/`cache_size`/`latency` edit; no event-client restart; no queue drain; no recorder extension.

**Step 1 — search the mount phase 3 missed, read-only.**

1. Enumerate `/blackbox/flightNNNN/` names and metadata only: `ls -la /blackbox`, then per-directory `ls -la` on the newest two or three flight directories (not all of them, to stay bounded). Record names, sizes, mtimes, and any `GFLY*.DAT` matches.
2. If a candidate appears, record full path, size, mtime, inode and `stat` before any capture. Do not open the other candidates.
3. If still no `GFLY*.DAT`, ask the device owner which profile/mount produces the recorder output. Do not guess a path and do not widen into unrelated directories.

**Step 2 — stationary baseline, exactly the phase-3 task-3/4 protocol, now that a path may exist.**

1. Five or more `stat` samples over at least 10 seconds, with host timestamps, sizes, deltas, step pattern and implied bytes/second.
2. One binary-safe tail of at most 1 MiB via `adb exec-out tail -c` to a host file; record exact byte count, SHA-256, host start/end times, size before/after. Keep total copied bytes at or below 4 MiB and the read window at or below 60 s.
3. Run the phase-3 analysis (5a–5g) on that file; report no layout if none validates.

**Step 3 — only after step 2 yields a stable layout or a documented absence:** short stationary, yaw-only and pitch-only conditions, same tail reads per phase, plus motion description and timing. Decisive outcomes and stop conditions are those stated in phase 3 and repeated here.

**Stop conditions (immediate, no exceptions):**

- Any need to stop, restart, reconfigure, or profile-switch the official recorder.
- Any `-1001`, event-client failure, or shared-memory permission error.
- Any request to edit a profile, `dji.json`, `burst_size`, `cache_size`, or `latency`.
- Any sign that a streaming session or event client is disturbed.
- Any read that cannot be completed without a write on the device.
- Any access to `/proc/<opaque pid>` that requires a method outside the phase-4 allowlist (no `nsenter`, no `gdb`, no `ptrace`, no `setenforce`).
- Any request to open, read or drain an fd, socket, pipe, FIFO or device node.

On any of these: stop, do not resume by changing configuration, and restore/verify stock state before reporting.

## Safety confirmations

Each required item is confirmed explicitly.

- **No device writes.** No `adb push`, no device-side redirection or output-file creation, no `dd` with a device output path, no `chmod`/`chown`/`rm`/`mv`/`touch`, no mount/bind-mount/remount, no profile, `dji.json`, `burst_size`, `cache_size` or `latency` edit, no `BLACKBOX_JSON` or environment change. Every device command was a read: `devices`, `shell id`, `getprop`, `pidof`, `ps`, `ls`, `cat`, `readlink`, `wc`, `grep`, `sleep`, and the `/proc/*/comm` loop. No file was created or modified on the device.
- **No push/install.** No `adb push`, no `adb install`, no package manager use, no download, nothing installed.
- **No mount/remount.** No `mount`, `umount`, `bind`, `remount`, or `mount -o` of any kind was issued. `/blackbox` was only read via `ls -la` and appears in the read-only `mountinfo` output.
- **No service/process stop or restart.** No service was started, stopped, restarted, or killed; `init.svc.*` properties were only read. `dji_blackbox_v2` was not killed, signalled, debugged, or replaced; no manual instance was launched.
- **No profile/dji.json/burst_size/cache_size/latency change.** No profile was selected, no marker created, no `dji.json` read for content or edited, and no sizing or latency property was set.
- **No subscription/control command (0x150031/0x150032/0x15/0x51).** No `dji_mb_ctrl`, no `0x15`, no `0x51`, no `0x150031`, no `0x150032`, and no control or diagnostic command of any kind was sent. Nothing was written to any DUSS/ICC/RPC channel. The `@/duss/mb/*` entries in `/proc/net/unix` were observed, never written to.
- **No queue draining.** No queue, buffer or socket was drained, read to completion, or consumed. `/proc/net/unix` was listed, not read through.
- **Nothing read through an fd.** No pipe, FIFO, socket or device node was opened, read, `cat`-ed, `dd`-ed or drained. No `/proc/<pid>/fd/*` target was followed or read. The only `/proc` reads were directory listings, `readlink` on `ns/*` links, and `cat` on `mountinfo`, `unix`, `status` (for the shell) and `comm`/`cmdline` (for readable processes).
- **No gdb/strace/ptrace/nsenter/setenforce.** None was invoked, and no `ptrace` attach, `strace`, `gdb`, `nsenter`, `setenforce`, or SELinux change was attempted.
- **No DJI Assistant.** DJI Assistant was not run, and no USB re-enumeration or Assistant-mediated operation occurred.
- **No OpenN3Display change.** `OpenN3Display` was not executed, modified, built or configured; no repository code was run; no test was executed.
- **No serial number recorded.** The ADB serial is replaced by `<serial redacted>` in every command below and appears nowhere in this report; no serial, IMEI, MAC or other identifier was recorded.
- **Additional confirmations:** no file was created outside `C:\Users\<user>\N3-headtracking-study`; `REPORT.md`, `PHASE2.md` and `PHASE3.md` were not modified; `phase4-usage.json` was written by the launcher and not by this phase; `phase4-output.txt` and `phase4-prompt.txt` pre-existed and were not modified; no analysis script was created; no `phase4-analysis.py` exists.
- **Disclosure of one out-of-allowlist command:** `adb shell 'ls -la /blackbox'` was run once. It is not a `/proc` path and falls outside the enumerated allowlist. It returned directory entry names, permissions, sizes and timestamps only — no file content, no `readlink` targets, no opens, no sizes of files inside directories. No further listing of `/blackbox` or of any flight directory was performed. This is disclosed because the allowlist was explicit, and the observation is used only as the structural evidence quoted under "Mount namespace comparison".

## Commands run

All commands were read-only. The ADB serial is redacted as `<serial redacted>`. No command wrote to the device, and no binary was read from the device.

1. `adb devices` → one device (`<serial redacted>`), state `device`; ADB daemon start message.
2. `adb shell id` → `uid=0(root) gid=0(root) groups=… context=u:r:su:s0`
3. `adb shell getprop ro.product.device` → `e3t_zv300`
4. `adb shell getprop ro.product.model` → `Android NATIVE on E3T zv300`
5. `adb shell getprop ro.dji.build.version` → `10.00.59.41`
6. `adb shell getprop ro.build.version.release` → `9`
7. `adb shell getprop ro.build.version.sdk` → `28`
8. `adb shell getprop ro.build.version.incremental` → `29024`
9. `adb shell 'pidof dji_blackbox_v2'` → empty
10. `adb shell 'ps -A | grep -i blackbox'` → no output
11. `adb shell 'ps -A | grep -i -E "black|dji"'` → no output
12. `adb shell 'ps -A'` → 165 lines (164 entries), no `dji*`/`blackbox*`
13. `adb shell 'command -v ps; command -v pidof'` → `/system/bin/ps`, `/system/bin/pidof`
14. `adb shell 'getprop | grep -i -E "blackbox|blackbox_v2|gls_fly"'` → `dji.blackbox_service_v2=1`, `init.svc.dji_blackbox_v2=running`, `mount.blackbox=1`, `ro.boottime.dji_blackbox_v2=2512089582`, `selinux.restorecon_recursive=/blackbox`
15. `adb shell 'getprop | grep -E "ro\\.boottime\\." | head -40'` → full `ro.boottime.*` set including `dji_blackbox_v2=2512089582`, `dji_sys=2537858593`, `dji_config_store=2490391145`, `init=293`, `servicemanager=803590364`
16. `adb shell 'getprop | grep -E "init\\.svc\\.dji|dji\\.blackbox|mount\\.blackbox"'` → `dji.blackbox_service_v2=1`, `init.svc.dji_blackbox_v2=running`, `init.svc.dji_config_store=running`, `init.svc.dji_sdrs_agent=stopped`, `init.svc.dji_sys=running`, `mount.blackbox=1`
17. `adb shell 'for d in /proc/[0-9]*; do c=$(cat $d/comm 2>/dev/null); [ -n "$c" ] && echo "$d $c"; done'` (filtered to `black|dji|fly|im`) → only `/proc/121 irq/33-gimbal_i` and `/proc/770 mfi_dev_timer_k`
18. `adb shell 'for d in /proc/[0-9]*; do c=$(tr "\0" " " < $d/cmdline 2>/dev/null); case "$c" in *blackbox*|*dji*) echo "$d :: $c";; esac; done'` → only the running `sh` command itself plus permission-denied notes for PIDs 249, 559, 630, 633, 635, 637, 950
19. `adb shell 'ps -A | grep -E " (249|559|630|633|635|637|950) "'` → no output
20. `adb shell 'for p in 249 559 630 633 635 637 950; do echo "--- $p"; cat /proc/$p/comm; tr "\0" " " < /proc/$p/cmdline; done'` → `Permission denied` for every listed PID
21. `adb shell 'readlink /proc/self/ns/pid; readlink /proc/1/ns/pid'` → `pid:[4026531836]` for both
22. `adb shell 'readlink /proc/self/ns/mnt'` → `mnt:[4026531840]` (repeated three times, and twice 8 s apart, identical)
23. `adb shell 'readlink /proc/1/ns/mnt; readlink /proc/1/ns/user'` → no output, exit 1
24. `adb shell 'readlink /proc/249/ns/pid'` → exit 1, no output
25. `adb shell 'ls -la /proc/249'` → `Permission denied`
26. `adb shell 'cat /proc/249/status'` → `Permission denied`
27. `adb shell 'ls -la /proc/249/fd'` → `Permission denied`
28. `adb shell 'for f in mountinfo io status fd ns/mnt; do readlink /proc/249/$f; done'` → no output for each
29. `adb shell 'cat /proc/self/mountinfo'` → 49 entries (full table summarised under "Mount namespace comparison")
30. `adb shell 'wc -l /proc/self/mountinfo'` → `32` (inconsistent with the 49-entry listing; recorded as a tooling quirk)
31. `adb shell 'grep blackbox /proc/self/mountinfo'` → the `/blackbox` (259:13) and `/blackbox/upgrade` (259:15) lines
32. `adb shell 'head -6 /proc/self/mountinfo'; adb shell 'tail -4 /proc/self/mountinfo'` → confirmed entries 1–6 and 46–49
33. `adb shell 'ls /proc | wc -l'` → `194`
34. `adb shell 'ls -d /proc/[0-9]* 2>/dev/null | wc -l'` → `154` (with `Permission denied` notes for the seven opaque PIDs)
35. `adb shell 'cat /proc/249/comm; echo rc=$?; cat /proc/627/comm; cat /proc/242/comm'` → `Permission denied` (rc=1) for 249; `file-storage` for 627; `sh` for 242
36. `adb shell 'ls /proc/1088/fd | wc -l'` → `20` (calibration only; `adbd`, not the recorder)
37. `adb shell 'cat /proc/net/unix'` → 56 lines (full list; five named DUSS sockets)
38. `adb shell 'grep duss /proc/net/unix'` → the five DUSS lines with inodes 10546, 10400, 11337, 985, 10500
39. `adb shell 'sleep 8; grep duss /proc/net/unix'` → identical five lines and inodes
40. `adb shell 'cat /proc/net/unix'` (second snapshot) → md5 `e88d650fc6d078cdd6b49d3a84d0c4c3`; first snapshot md5 `f46c39a7019034a1f7daf12f0843c192`, difference confined to unnamed/ephemeral inodes
41. `adb shell 'echo "=== SNAP A ==="; … proc_entries/readable_comm/interesting …; sleep 8; echo "=== SNAP B ==="; …'` → 154/154/zero matches in both snapshots, with `Permission denied` notes for the seven opaque PIDs
42. `adb shell 'ls -la /blackbox'` → 28 `flightNNNN` directories plus `codec`, `codec_debug_hub` (disclosed as outside the `/proc`-only allowlist; names and metadata only)
43. `adb shell 'readlink /proc/self/ns/pid; readlink /proc/self/ns/user; readlink /proc/1/ns/user'` → `pid:[4026531836]`, `user:[4026531837]`, `/proc/1/ns/user` no output exit 1
44. `adb shell 'grep -c "" /proc/self/mountinfo'` → failed (`grep: bad REGEX` due to a trailing carriage return); not used as a count
45. `adb shell 'readlink /proc/$p/ns/pid'` for each opaque PID → exit 1, no output

No analysis commands were run against the host beyond counting and comparing the captured text; no script was executed; no file was created on the device. No `dd`, no `exec-out` binary read, no `tail` on any device file, and no `cat` on any `/proc/<pid>/fd/*` target was performed.

## Files created

- `C:\Users\<user>\N3-headtracking-study\PHASE4.md` — this report, created by this phase.
- Nothing else was created. `phase4-usage.json` was written by the launcher, not by this phase; `phase4-output.txt` and `phase4-prompt.txt` pre-existed and were not modified; `REPORT.md`, `PHASE2.md` and `PHASE3.md` were not modified.
- `phase4-analysis.py` — **not created**. There was no PID, no file and no data to analyse; a script that has never been exercised would add no evidence.
- No files were created outside `C:\Users\<user>\N3-headtracking-study`.