# DJI Goggles N3 Head Tracking — Phase 5

## Summary

- Phase 5 was a bounded, stationary, read-only exploration of `/blackbox` over ADB. The goggles were not moved, nothing was written to the device, no service, profile, setting or property was changed, and no recorder, event client, queue or process was touched.
- **The subject exists and is live.** Phase 3's negative result was a search-coverage gap: `/blackbox` is a separate ext4 mount that `find / -xdev` never crossed. This phase found 36 `GFLY-*.DAT` files under `/blackbox/flightNNNN/gls_flyctrl/`, across flight0071 … flight0104.
- The newest candidate, `/blackbox/flight0104/gls_flyctrl/GFLY-0104-01.DAT`, was **growing continuously** during the measurement: 20,341,191 → 21,654,339 bytes over 25.0737 s (7 samples), i.e. **52,372.6 B/s mean**, with ~216–220 KB increments per ~4.19 s sample. A later full listing showed it at 48,039,459 bytes, mtime one second before the `date -u` printed in the same command, so it was being appended at the moment of inspection. It is not a previous-day file.
- A 1 MiB binary tail was captured (`adb exec-out tail -c 1048576`). The device-side output was **1,062,720 bytes** for a request of 1,048,576; the host artifact was reduced to the **last 1,048,576 bytes** (dropping a 14,144-byte prefix) to respect the 1 MiB cap. Final artifact: 1,048,576 bytes, SHA-256 `2832dd66d23fa3f6e9db24f3f5f23c8761b37533855cd9e1e721e24f50b4c312`.
- **No layout was found.** 33,093 float32 (stride, offset) candidates and 33,093 uint32 / 16,622 uint64 integer candidates were screened across strides 16–512 (including targeted 6/11/13/22/26/39/52/78/104/156 with every offset). The best float32 "quaternion" candidate validated only 5 of 2,449 records (0.20%); the best uint32 series was non-decreasing for 66.4% of pairs, not 99.9%. Only 5 of 8,366 `0xFF`-led six-byte windows were even plausible as `[0xFF,int16,int16,uint8]`, and stride-6 residue coverage was 17%.
- Therefore tasks 5e, 5f (record rate) and 5g (explained fraction) are **not satisfied**, and no records/second figure is claimed. The only rate produced is the file-growth rate, 52,372.6 B/s.
- **Effect on the phase-2 conclusion:** the route's *availability* is now demonstrated on this unit (the file exists, is readable, and grows), which **supports** phase 2's premise; but the *payoff* is not demonstrated (no layout, no timestamp, no parsable record), so this phase **does not strengthen** the "best-evidenced route" claim and **does not weaken** it either. It does add one quantitative problem: 52,372.6 B/s is about 10× the 5,181.3 B/s that 199.28 records/s at 26 bytes/record would imply. The ~199.28/s vs ~12.88/s gap is untouched and now has a third, unexplained number beside it.

## Device identification and clock offset

**ADB visibility and privilege.**

`adb devices` reported exactly one attached device, state `device`. Its serial is not recorded anywhere in this report.

`adb shell id` reported:

```
uid=0(root) gid=0(root) groups=0(root),1004(input),1007(log),1011(adb),1015(sdcard_rw),
1028(sdcard_r),3001(net_bt_admin),3002(net_bt),3003(inet),3006(net_bw_stats),
3009(readproc),3011(uhid) context=u:r:su:s0
```

Identical to phases 3 and 4. Root UID and `su` context are present, so denials below are not ordinary file-mode artifacts for every path.

**Properties recorded (identification only; no property was set).**

| Property | Value | Note |
|---|---|---|
| `ro.product.model` | `Android NATIVE on E3T zv300` | contains the expected model token |
| `ro.product.device` | `e3t_zv300` | matches the expected model |
| `ro.product.manufacturer` | `DJI` | (not re-queried this phase; reported from phases 3–4) |
| `ro.build.version.release` | `9` | Android 9 user build |
| `ro.build.version.sdk` | `28` | |
| `ro.build.version.incremental` | `29024` | |
| `ro.dji.build.version` | `10.00.59.41` | the only DJI build string returned by `getprop` |
| `ro.boot.hw_version` | `02.02.01.00` | hardware version string |
| `ro.dji.firmware.version` | *(empty — property absent/unset)* | no property under this name |
| `init.svc.dji_blackbox_v2` | `running` | observed, never changed |
| `dji.blackbox_service_v2` | `1` | |
| `mount.blackbox` | `1` | |

Firmware conclusion, unchanged from phases 3–4: the only firmware-ish version the device reports through the permitted `getprop` path is `ro.dji.build.version = 10.00.59.41`. The `01.00.0900` string quoted in phases 1–2 was **not** re-confirmed and no `ro.dji.firmware.version` exists on this build. Phase 2's "PROVEN … stock firmware 01.00.0900" labels remain unconfirmed on this unit.

**Clock offset, measured at the same moment.**

The device's `date +%s.%N` and the host's `date +%s.%N` were sampled three times about one second apart:

| Pair | host epoch | device epoch | host − device |
|---|---|---|---|
| 1 | 1797946692.670425500 | 1797889199.758636284 | 57,492.9118 s |
| 2 | 1797946693.832400000 | 1797889200.919356336 | 57,492.9130 s |
| 3 | 1797946695.014023300 | 1797889202.098043315 | 57,492.9160 s |

A later direct pair: host 1797946739.857233500 (2026-12-22T13:38:59Z) vs device 1797889247.359470652 (2026-12-21T21:40:47Z) → **57,492.4978 s = 15 h 58 m 12.5 s**, device behind host.

The offset is stable to ~5 ms across the three pairs, and the device clock advanced at essentially real rate during those pairs (1.2056 s host vs 1.1607 s device over the first pair; 1.1816 vs 1.1787 over the second).

**The offset is not the same as in phase 3.** Phase 3 recorded device `2026-12-21T21:05:19Z` against host `2026-12-22T06:03:21Z`, i.e. 8 h 58 m 02 s behind. Between then and now the host advanced 7 h 35 m 38 s while the device's UTC advanced only 35 m 28 s (21:05:19 → 21:40:47). The difference is **7 h 00 m 10 s**, which means the device clock was stepped backward (or reset) by roughly seven hours at some point after phase 3. The cause is not known and was not investigated. Consequence: device timestamps must be re-measured against the host for every correlation and must not be carried over from earlier phases.

**Local time vs UTC on the device.** `stat -c '%y'` prints device *local* time (UTC+1) while `%Y` is UTC. Example from this phase: `%y` = `2026-12-21 22:41:07.094852941` with `%Y` = `1797889267` = 21:41:07 UTC. All `ls`/`stat %y` timestamps quoted below are therefore device local (UTC+1) unless marked UTC; epoch values are unambiguous. This 1-hour display offset is the reason some file mtimes appear "in the future" against `date -u` output — they are not.

## /blackbox contents

`adb shell 'ls -la /blackbox'` returned (device local time; device UTC = local − 1 h):

```
total 196
drwxr-xr-x  46 root root 4096 1970-01-01 01:00 .
drwxrwxrwt  22 root root 740 1970-01-01 01:00 ..
drwx-------   2 root root 4096 2026-07-21 15:11 codec
drw-------   2 root root 4096 1970-01-01 01:00 codec_debug_hub
drwx------   7 root root 4096 1970-01-01 01:00 flight0071
... (flight0072 … flight0095 as in phase 4) ...
drwx------   8 root root 4096 2026-12-21 18:18 flight0090
drwx------   5 root root 4096 1970-01-01 01:00 flight0091
drwx------   8 root root 4096 1970-01-01 01:00 flight0092
drwx------   8 root root 4096 2026-12-21 18:23 flight0093
drwx------   8 root root 4096 2026-12-21 18:35 flight0094
drwx------   8 root root 4096 2026-12-21 18:35 flight0095
drwx------   7 root root 4096 2026-12-21 20:26 flight0096
drwx------   5 root root 4096 1970-01-01 01:00 flight0097
drwx------   7 root root 4096 2026-12-21 20:54 flight0098
drwx------   5 root root 4096 1970-01-01 01:00 flight0099
drwx------   5 root root 4096 1970-01-01 01:00 flight0100
drwx------   5 root root 4096 1970-01-01 01:00 flight0101
drwx------   5 root root 4096 1970-01-01 01:00 flight0102
drwx------   5 root root 4096 1970-01-01 01:00 flight0103
drwx------   5 root root 4096 1970-01-01 01:00 flight0104
-rw-------   1 root root    3 1970-01-01 01:00 flight_latest
-rw-------   1 root root    2 2026-12-21 21:58 flight_oldest
drwx------   2 root root 4096 2026-10-02 07:59 flight_record
drwx------   2 root root 4096 2026-12-21 18:35 flyctrl
drwx------   2 root root 4096 2026-12-21 20:54 info
-rw-------   1 root root  141 2026-12-21 18:35 last_drone_info
drwxrwx-wx  14 root  log  4096 2026-12-21 22:34 system
drwx------   2 root root 4096 1970-01-01 01:00 tags
drwx------   5 root root 4096 2026-12-21 20:54 upgrade
drw-------   2 root root 4096 1970-01-01 01:00 wl
drwx------   2 root root 4096 1970-01-01 01:00 wlm_persistent
```

That is 34 `flightNNNN` directories (0071–0104) plus `codec`, `codec_debug_hub`, `flight_latest` (3 bytes), `flight_oldest` (2 bytes), `flight_record`, `flyctrl`, `info`, `last_drone_info` (141 bytes), `system`, `tags`, `upgrade`, `wl`, `wlm_persistent`.

Two observations matter:

- `flight_latest` and `flight_oldest` are small files (3 and 2 bytes) that would identify the newest/oldest flight. They were **not read**: the task permits directory listings and metadata under `/blackbox` needed to locate GFLY-like files, and these two names are not needed to locate the recorder output. The newest flight was instead determined from the newest `GFLY-*.DAT` mtime.
- Directory mtimes are **not** a reliable "newest" indicator here. `flight0096` … `flight0104` mostly carry `1970-01-01 01:00` directory mtimes while their `gls_flyctrl/GFLY-*.DAT` files carry current mtimes (up to 2026-12-21 22:49:55 UTC). The newest flight was therefore identified from the newest data-file mtime, not the directory mtime.

No file inside any flight directory was opened, read, or sized except the single candidate named in the Growth and Capture sections. Directory listings were names/sizes/mtimes only.

## GFLY candidate search

**Search scope and command (read-only, names and metadata only):**

```
adb shell 'find /blackbox \( -iname "*GFLY*" -o -iname "*gfly*" -o -iname "*.DAT" \
  -o -iname "*fly*.log" -o -iname "*fly*.bin" \) 2>/dev/null | head -200'
adb shell 'find /blackbox -name "GFLY-*.DAT" 2>/dev/null | wc -l'
adb shell 'date -u; for f in $(find /blackbox -name "GFLY-*.DAT" 2>/dev/null); do stat -c "%Y %s %n" "$f"; done'
```

An earlier attempt, `find /blackbox -name "GFLY-*.DAT" -exec ls -ld {} +`, produced **no output** — this toybox `find` does not support `-exec ... +` in this build. It was replaced by the `$(find ...)` loop above, which worked. No result was taken from the failed form.

**Result: 36 `GFLY-*.DAT` files**, all under `/blackbox/flightNNNN/gls_flyctrl/`, plus `idx/GFLY_latest` and `idx/GFLY_oldest` in many flights (small index files; names only, contents not read). The full set, sorted by epoch mtime (UTC), with size in bytes:

| Epoch (UTC) | mtime local (UTC+1) | Size (bytes) | Path |
|---|---|---|---|
| 1790924515 | 2026-10-02 17:41 | 25,317,044 | /blackbox/flight0071/gls_flyctrl/GFLY-0071-01.DAT |
| 1790924523 | 2026-10-02 17:42 | 549,036 | /blackbox/flight0072/gls_flyctrl/GFLY-0072-01.DAT |
| 1791027582 | 2026-10-03 18:19 | 1,301,460 | /blackbox/flight0073/gls_flyctrl/GFLY-0073-01.DAT |
| 1791215349 | 2026-10-05 15:29 | 3,603,158 | /blackbox/flight0074/gls_flyctrl/GFLY-0074-01.DAT |
| 1791216762 | 2026-10-05 15:32 | 15,757,551 | /blackbox/flight0075/gls_flyctrl/GFLY-0075-01.DAT |
| 1791217730 | 2026-10-05 15:35 | 47,513,334 | /blackbox/flight0076/gls_flyctrl/GFLY-0076-01.DAT |
| 1791218651 | 2026-10-05 15:37 | 5,706,699 | /blackbox/flight0077/gls_flyctrl/GFLY-0077-01.DAT |
| 1791218988 | 2026-10-05 15:43 | 7,932,496 | /blackbox/flight0078/gls_flyctrl/GFLY-0078-01.DAT |
| 1791305687 | 2026-10-06 18:28 | 4,822,684 | /blackbox/flight0079/gls_flyctrl/GFLY-0079-01.DAT |
| 1791529558 | 2026-10-09 08:12 | 1,693,314 | /blackbox/flight0080/gls_flyctrl/GFLY-0080-01.DAT |
| 1791530032 | 2026-10-09 08:20 | 7,864,113 | /blackbox/flight0081/gls_flyctrl/GFLY-0081-01.DAT |
| 1791532074 | 2026-10-09 08:54 | 14,189,387 | /blackbox/flight0082/gls_flyctrl/GFLY-0082-01.DAT |
| 1791533099 | 2026-10-09 09:04 | 31,537,962 | /blackbox/flight0083/gls_flyctrl/GFLY-0083-01.DAT |
| 1791555913 | 2026-10-09 15:18 | 30,983,657 | /blackbox/flight0084/gls_flyctrl/GFLY-0084-01.DAT |
| 1791555960 | 2026-10-09 15:19 | 2,652,455 | /blackbox/flight0085/gls_flyctrl/GFLY-0085-01.DAT |
| 1791561050 | 2026-10-09 17:10 | 11,867,237 | /blackbox/flight0086/gls_flyctrl/GFLY-0086-01.DAT |
| 1791562751 | 2026-10-09 17:39 | 9,332,700 | /blackbox/flight0087/gls_flyctrl/GFLY-0087-01.DAT |
| 1791564749 | 2026-10-09 18:12 | 104,862,305 | /blackbox/flight0088/gls_flyctrl/GFLY-0088-01.DAT |
| 1791566210 | 2026-10-09 18:16 | 76,705,792 | /blackbox/flight0088/gls_flyctrl/GFLY-0088-02.DAT |
| 1797873535 | 2026-12-21 18:18 | 6,879,811 | /blackbox/flight0089/gls_flyctrl/GFLY-0089-01.DAT |
| 1797873748 | 2026-12-21 18:22 | 12,125,274 | /blackbox/flight0090/gls_flyctrl/GFLY-0090-01.DAT |
| 1797873749 | 2026-12-21 18:22 | 109,001 | /blackbox/flight0091/gls_flyctrl/GFLY-0091-01.DAT |
| 1797873798 | 2026-12-21 18:23 | 2,201,361 | /blackbox/flight0092/gls_flyctrl/GFLY-0092-01.DAT |
| 1797874309 | 2026-12-21 18:31 | 8,785,763 | /blackbox/flight0093/gls_flyctrl/GFLY-0093-01.DAT |
| 1797874512 | 2026-12-21 18:35 | 2,174,303 | /blackbox/flight0094/gls_flyctrl/GFLY-0094-01.DAT |
| 1797881164 | 2026-12-21 20:26 | 55,619,333 | /blackbox/flight0095/gls_flyctrl/GFLY-0095-01.DAT |
| 1797882884 | 2026-12-21 20:54 | 98,316,538 | /blackbox/flight0096/gls_flyctrl/GFLY-0096-01.DAT |
| 1797882887 | 2026-12-21 20:54 | 246,771 | /blackbox/flight0097/gls_flyctrl/GFLY-0097-01.DAT |
| 1797884747 | 2026-12-21 21:25 | 104,862,980 | /blackbox/flight0098/gls_flyctrl/GFLY-0098-01.DAT |
| 1797885756 | 2026-12-21 21:42 | 56,453,302 | /blackbox/flight0098/gls_flyctrl/GFLY-0098-02.DAT |
| 1797885758 | 2026-12-21 21:42 | 176,549 | /blackbox/flight0099/gls_flyctrl/GFLY-0099-01.DAT |
| 1797886237 | 2026-12-21 21:50 | 25,294,055 | /blackbox/flight0100/gls_flyctrl/GFLY-0100-01.DAT |
| 1797886833 | 2026-12-21 22:00 | 31,370,675 | /blackbox/flight0101/gls_flyctrl/GFLY-0101-01.DAT |
| 1797887257 | 2026-12-21 22:07 | 22,406,218 | /blackbox/flight0102/gls_flyctrl/GFLY-0102-01.DAT |
| 1797888881 | 2026-12-21 21:34 | 85,276,429 | /blackbox/flight0103/gls_flyctrl/GFLY-0103-01.DAT |
| 1797889795 | 2026-12-21 22:49 | 48,039,459 | /blackbox/flight0104/gls_flyctrl/GFLY-0104-01.DAT |

Note the out-of-order local timestamps for 0103 (21:34) and 0104 (22:49) in the local column: 0103's epoch (1797888881 = 21:34:41 UTC) is earlier than 0102's (22:07:37 UTC), while its local column reads 21:34 because local = UTC+1 and the row ordering is by epoch. The epoch column is authoritative. This is exactly the kind of mixing the local/UTC distinction prevents.

**Most recent flight directories (newest first by directory mtime, at most 5).** Directory mtimes put these five first; their entries were listed (names, sizes, mtimes only):

```
/blackbox/flight0098   (dir mtime 2026-12-21 20:54)
  diag/    2026-12-21 21:37
  flyctrl/ 1970-01-01 01:00
  gls_flyctrl/ 2026-12-21 21:25
    GFLY-0098-01.DAT  104,862,980  2026-12-21 21:25
    GFLY-0098-02.DAT   56,453,302  2026-12-21 21:42
    idx/
  gls_gfsk/ 2026-12-21 20:57
  sdrs/     2026-12-21 21:40

/blackbox/flight0096   (dir mtime 2026-12-21 20:26)
  diag/ 20:47   flyctrl/ 1970   gls_flyctrl/ 20:26   gls_gfsk/ 20:26   sdrs/ 20:50
  gls_flyctrl/GFLY-0096-01.DAT  98,316,538  2026-12-21 20:54

/blackbox/flight0095   (dir mtime 2026-12-21 18:35)
  diag/ 20:08   flyctrl/ 1970   gls_flyctrl/ 18:35   gls_gfsk/ 1970
  interconnect/ 1970   sdrs/ 20:26
  gls_flyctrl/GFLY-0095-01.DAT  55,619,333  2026-12-21 20:26

/blackbox/flight0094   (dir mtime 1970-01-01 01:00)
  diag/ 18:34   flyctrl/ 18:35   gls_flyctrl/ 18:31   gls_gfsk/ 18:31
  interconnect/ 1970   sdrs/ 18:31
  gls_flyctrl/GFLY-0094-01.DAT  2,174,303  2026-12-21 18:35
  flyctrl/FLY-0094-01.DAT (same flight, alternate output prefix)

/blackbox/flight0093   (dir mtime 2026-12-21 18:23)
  diag/ 18:29   flyctrl/ 1970   gls_flyctrl/ 18:23   gls_gfsk/ 18:23
  interconnect/ 1970   sdrs/ 18:23
  gls_flyctrl/GFLY-0093-01.DAT  8,785,763  2026-12-21 18:31
```

Two things stand out. First, `flight0094` and `flight0090` contain **both** a `gls_flyctrl/GFLY-*.DAT` and a `flyctrl/FLY-*.DAT`; the latter is a different output prefix (`FLY` vs `GFLY`) and was not examined further. Second, the directory mtimes of 0094/0100–0104 are epoch while their files are current, reinforcing that directory mtime is not a usable recency signal here.

**Newest by data-file mtime (the operative recency measure):** `flight0104/gls_flyctrl/GFLY-0104-01.DAT` at epoch 1797889795 = 2026-12-21T21:49:55Z, size 48,039,459 bytes at the time of the full listing. In the same command the device printed `date -u` = `2026-12-21T21:49:54Z`, i.e. the file was modified **one second before** the clock read. The next newest are 0103 (1797888881 = 21:34:41Z, 85,276,429 bytes) and 0102 (1797887257 = 22:07:37Z local / 21:07:37Z UTC, 22,406,218 bytes).

**Plain statement about currency:** the newest flight directory is **not** from a previous day in device time. The device clock reads 2026-12-21 ~21:50 UTC, and the newest GFLY file was written at 21:49:55Z, one second before that read. The recorder is active on this unit at inspection time. In host time the same instant is 2026-12-22 ~13:50 UTC, which is why the file can look "yesterday" if host and device times are mixed.

## Growth measurement

**Candidate:** `/blackbox/flight0104/gls_flyctrl/GFLY-0104-01.DAT` — the most recently modified `GFLY-*.DAT` (epoch 1797889795, 48,039,459 bytes at the full listing). It was selected before the growth window; no other candidate was opened.

**Protocol:** `stat -c '%s %Y %y'` per sample with a host `date +%s.%N` immediately before each ADB call, 7 samples at ~4 s intervals, 25.0737 s total, inside the 60 s polling cap. No writes, no other files.

| # | host epoch (s) | size (bytes) | device mtime (%y, local UTC+1) | delta vs previous (bytes) | host delta (s) |
|---|---|---|---|---|---|
| 1 | 1797946760.019880600 | 20,341,191 | 2026-12-21 22:41:07.094852941 | — | — |
| 2 | 1797946764.209948000 | 20,559,449 | 2026-12-21 22:41:11.284852940 | +218,258 | 4.1900674 |
| 3 | 1797946768.395740700 | 20,779,877 | 2026-12-21 22:41:15.474852939 | +220,428 | 4.1857927 |
| 4 | 1797946772.579637900 | 20,997,151 | 2026-12-21 22:41:19.664852939 | +217,274 | 4.1838972 |
| 5 | 1797946776.751134300 | 21,213,483 | 2026-12-21 22:41:23.744852938 | +216,332 | 4.1714964 |
| 6 | 1797946780.924049900 | 21,433,911 | 2026-12-21 22:41:27.954852937 | +220,428 | 4.1729156 |
| 7 | 1797946785.093589200 | 21,654,339 | 2026-12-21 22:41:32.164852937 | +220,428 | 4.1695393 |

**Results.**

- Total growth: 21,654,339 − 20,341,191 = **1,313,148 bytes** over **25.0737086 s** of host elapsed time (1797946785.093589200 − 1797946760.019880600).
- Mean rate: 1,313,148 / 25.0737086 = **52,372.6 B/s** (51.15 KiB/s).
- Per-sample deltas are tightly grouped: 218,258 / 220,428 / 217,274 / 216,332 / 220,428 / 220,428. Mean 218,858 B per 4.186 s.
- **Step pattern:** the increments are ~216–220 KB per ~4.19 s sample, i.e. 52.6–53.8 KiB per sample. They are **not** whole multiples of 4096 (218,258/4096 = 53.29; 220,428/4096 = 53.82), so at this sampling interval the growth is not resolvable into 4096-byte write steps. The sample interval is far coarser than any plausible write burst, so these are cumulative deltas, not individual writes. The phase-2 note that the stock GFLY file "grew in median steps of 4,096 bytes" was not reproduced at this sampling resolution; that observation may have come from a finer-grained size poll or a different file/mode.
- **Burstiness:** the capture window (below) showed 31,400 bytes in 0.3279 s = 95,730 B/s, roughly 1.8× the 25 s mean. Growth is bursty, not a constant 52 KB/s.
- **No truncation or reset:** size increased monotonically across all seven samples; no shrink, no reset to zero, no reversal. Inode was not sampled (not requested in this phase), so a rename-and-recreate cannot be excluded by inode; a size discontinuity would have shown it, and none did.
- **Later size:** at the full listing (after the growth window and the capture), the same file was 48,039,459 bytes with mtime 1797889795 (21:49:55Z). The elapsed host time between the end of the growth poll and that listing was not measured, so **no rate is claimed for that interval**. The increase of 26,385,120 bytes over an unmeasured interval is recorded as a size delta only.

## Capture

**Command (read-only, no device-side output file):**

```
adb exec-out tail -c 1048576 /blackbox/flight0104/gls_flyctrl/GFLY-0104-01.DAT > phase5-gfly-tail.bin
```

`adb exec-out` is a raw stdout pipe; no `dd`, no device-side redirection, no device-side `-o`, no temporary file on the device.

**Sizes and times:**

| Item | Value |
|---|---|
| Size before capture (stat `%s`) | 22,316,251 |
| mtime before capture (`%y`, local) | 2026-12-21 22:41:44.994852935 |
| Capture start (host epoch) | 1797946798.086210100 |
| Capture end (host epoch) | 1797946798.414152900 |
| Capture duration | 0.327942800 s |
| Size after capture (stat `%s`) | 22,347,651 |
| mtime after capture (`%y`, local) | 2026-12-21 22:41:45.604852935 |
| Size change during capture | +31,400 bytes in 0.3279 s = 95,730 B/s |
| Device-side byte count | **1,062,720** |
| Device-side SHA-256 (raw 1,062,720 B) | `706290f94fb2d663a7ed623fa8669729d6f4236df5eb8d6f94d19dff92a53ea7` |
| Host artifact after trim | 1,048,576 bytes |
| Host artifact SHA-256 | `2832dd66d23fa3f6e9db24f3f5f23c8761b37533855cd9e1e721e24f50b4c312` |

**The 14,144-byte excess, and what was done about it.** The request was `tail -c 1048576` (1,048,576 bytes) but the device-side pipe delivered 1,062,720 bytes — 14,144 more. The cause was not determined; no second capture was made, because a second read would have added to the already-excessive byte count and the task caps the copy at 1 MiB.

The raw output began with a run of `0xEA` padding (`eaeaeaeaeaeaea6a…`); after dropping the first 14,144 bytes, the artifact begins `43434343c3434343…`. The last 64 bytes are identical in the raw and trimmed files. On the assumption that the excess is a **prefix** (consistent with `tail` semantics returning the end of the file, and with the raw starting in padding rather than in record data), the artifact was set to the last 1,048,576 bytes, which is what `tail -c 1048576` is supposed to return.

This assumption is **unverified** and is recorded as an unknown. If the excess were instead a suffix, the trimmed artifact would be the oldest 1 MiB rather than the newest, and the analysis window would be shifted. The structural conclusions below are unaffected in kind (they are negatives), but a positive layout found in the trimmed data would carry this caveat.

The trimmed artifact is the file analysed; the raw 1,062,720-byte output no longer exists on disk because the host file was overwritten by the trimmed version. Its SHA-256 is recorded above so the trim is auditable.

## Structural analysis

`phase5-analysis.py` was written and run against `phase5-gfly-tail.bin` (1,048,576 bytes, SHA-256 `2832dd66…`). It reads the host capture only; it never touches the device. Search coverage: strides 16–512 inclusive (497 strides) for 5a/5b; for 5c/5d, all (stride, offset) pairs with stride a multiple of 4 and offset 0…s−4 step 4 (32,616 aligned candidates) **plus** targeted strides 6, 11, 13, 22, 26, 39, 52, 78, 104, 156 with every offset (477 targeted candidates) — 33,093 float32 candidates, 33,093 uint32 candidates and 16,622 uint64 candidates. A candidate is reported only if its acceptance criterion is met; the top candidates by score are printed regardless, so the search's discrimination is visible.

**5a — Repeated fixed-stride structure.**

Byte-equality score (1 − mean|b[i]−b[i+s]|/255, subsample every 7th position):

| s | 1 | 2 | 3 | 4 | 8 | 16 |
|---|---|---|---|---|---|---|
| score | 0.8656 | 0.8519 | 0.8462 | 0.8520 | 0.8480 | 0.8257 |

The s=1 baseline is 0.8656 — high, because the file contains many repeated byte values (0x3f, 0x43, 0xea). Random bytes would score ~0.3307, but that is **not** the relevant baseline here. The top strides by score are s=16 (0.8257), s=20 (0.8142), s=17 (0.8129), s=21 (0.8080), s=19 (0.8048), s=18 (0.8047) — **all below the s=1 baseline**, with deltas −0.0399 to −0.0775. No stride increases self-similarity relative to lag 1.

32-bit-word equality (fraction of aligned uint32 words equal at distance s/4) is high for several strides — s=20: 0.267278, s=16: 0.238819, s=28: 0.237479, s=24: 0.206201, s=32: 0.195753 — but the **per-offset** table shows the fraction is identical at every offset inside the stride (s=20: o0=o4=o8=o12=o16=0.267; s=16: 0.239 at all four offsets). That is the signature of globally repeated constant values (e.g. many 0x3f3f3f3f / 1.0f words), not of one constant field per record at a fixed offset. So the word-equality peak does not localize a record stride.

**5b — 0xFF alignment and the six-byte frame.**

- 0xFF bytes: 8,366 (0.798% of the capture); 0x00 bytes: 23,359.
- Top (stride, residue) excess-over-uniform z-scores are all at large strides (s=329/r=117 z=+5.08, s=492/r=99 z=+4.61, s=465/r=300 z=+4.49, …). With 497 strides × up to 512 residues tested, z ≈ 5 is within the range expected from multiple comparisons, and none is at a small, plausible frame stride.
- 0xFF-led six-byte windows: 8,366. Of these, only **5** have |yaw| ≤ 4000, |pitch| ≤ 4000 and mode ≤ 7.
- The 0xFF-led offset set does not sit on one constant stride: best residue coverage 0.066 at stride 16/residue 1; most successive-offset step 1 (coverage 0.736, i.e. adjacent 0xFF bytes, not frames).
- Direct stride-6 test: best residue covers 1,425/8,366 (0.170). Stride 12: 0.085. Stride 24: 0.044.

A real `[0xFF,int16,int16,uint8]` frame stream at stride 6 would show coverage near 1.0 at one residue. It does not.

**5c — Float32 components with norm ≈ 1.**

- Aligned candidates screened: 32,616; with ≥ 0.50 valid: **0**. Targeted-stride candidates: 477; with ≥ 0.50 valid: **0**.
- Best aligned candidate on the screen: s=428, o=228, 5 valid of 1,024 records (0.49%); full-capture validation of the best overall: stride 428, offset 228, 2,449 records, 5 valid (0.20%), norm min/median/max = 1.000000/1.000000/1.000000, components-in-range fraction 0.3271.
- The five "valid" records at the best candidate have norm exactly 1.000000 but only 32.7% of components lie in [−1,1] — a chance pattern (values such as 0x3f800000 appearing sporadically), not a quaternion stream. Acceptance (≥ 0.90 and norm within [0.99, 1.01]) **FAILS**.
- Targeted strides including the documented 26-byte message size were screened at every offset; none reached 0.50.

**5d — Timestamp-like integer fields.**

- uint32: 32,616 aligned + 477 targeted candidates screened. Best non-decreasing fraction 0.6637 (s=6, o=0); full-capture validation of the best: stride 6, offset 1, 174,762 values, non-decreasing 0.646700, distinct 0.3369, first 3,275,965,251, last 1,061,109,567, delta −2,214,855,684. Acceptance (≥ 0.999 non-decreasing and distinct > 0.5) **FAILS**.
- uint64: 16,184 aligned + 438 targeted. Best non-decreasing 0.6129 (s=18, o=8); full validation: stride 19, offset 0, 55,188 values, non-decreasing 0.585192, distinct 0.5776, first 4,846,792,129,906,950,979, last 4,557,430,888,798,830,399. Acceptance **FAILS**.

No monotonic uint32/uint64 field exists at any tested (stride, offset). The best scores (~0.65) are what a shuffled or multi-stream byte mix produces, not a counter.

**5e — Stationary variation.** No validated quaternion layout, so no orientation statistics are reported. This is not evidence that orientation is constant; it is evidence that no layout was established to measure it.

**5f — Records/second.** No layout, so no record count and no records/second figure. The only measured rate is the growth rate: 52,372.6 B/s (25.0737 s window) and 95,730 B/s (0.3279 s capture window). The capture's time span implied by the mean growth rate is 1,048,576 / 52,372.6 = **20.021 s** — an estimate of how long 1 MiB took to append at the mean rate, not a measured span.

Scaling arithmetic (explicitly not a claimed layout), 52,372.6 B/s divided by hypothetical record sizes:

| Bytes/record | Implied records/s |
|---|---|
| 16 | 3,273.3 |
| 26 | 2,014.3 |
| 32 | 1,636.6 |
| 64 | 818.3 |
| 128 | 409.2 |
| 256 | 204.6 |
| 260 | 201.4 |
| 512 | 102.3 |

For comparison, 199.28 records/s at 26 B/record would be 5,181.3 B/s, about 10× less than the observed growth. So the file either carries more than one stream, uses a larger record, or writes at a much higher pose rate than the phase-2 figure. The capture alone cannot distinguish these.

Phase-2 comparison, stated precisely: 199.28 records/s is an **inside-file, device-timestamp** rate (2,013 records / 10.101 s); 12.88/s is a **PC-visible fresh-pose** rate from reading the last 1,024 bytes (median gap 76.5 ms). Neither is a file-growth rate. The 52,372.6 B/s here is a host-visible size growth rate and corresponds to neither without a bytes-per-record and a time base.

**5g — Fraction explained.** No validated layout, so no explained fraction is claimed; 0.00% is not asserted either, because no record model was established.

## Interpretation: facts, inferences, unknowns

**Demonstrated facts (this phase only).**

1. One ADB device, state `device`; `adb shell id` = `uid=0(root) … context=u:r:su:s0`.
2. `ro.product.device = e3t_zv300`, `ro.product.model = Android NATIVE on E3T zv300`, `ro.dji.build.version = 10.00.59.41`, Android 9 / SDK 28 / incremental 29024; `ro.dji.firmware.version` empty; `init.svc.dji_blackbox_v2 = running`; `dji.blackbox_service_v2 = 1`; `mount.blackbox = 1`.
3. Device UTC is 15 h 58 m 12.5 s behind host UTC at the measurement (stable to ~5 ms across three pairs); the offset differs from phase 3's 8 h 58 m 02 s by ~7 h 00 m 10 s, and the device UTC advanced only 35 m 28 s while the host advanced 7 h 35 m 38 s over that interval. The device clock was stepped backward or reset by roughly seven hours after phase 3.
4. Device `stat %y` is local time (UTC+1); `%Y` is UTC. Example: 22:41:07 local = 1797889267 = 21:41:07 UTC.
5. `/blackbox` is a separate writable ext4 mount (`259:13`, `/dev/block/by-name/blackbox`) with 34 `flightNNNN` directories (0071–0104) plus codec/upgrade/info/system/flyctrl/etc. entries, confirmed present in the ADB shell's mount namespace (phase 4 mountinfo).
6. 36 `GFLY-*.DAT` files exist under `/blackbox/flightNNNN/gls_flyctrl/`, sizes 109,001 to 104,862,980 bytes, mtimes from 2026-10-02 to 2026-12-21T21:49:55Z.
7. `/blackbox/flight0104/gls_flyctrl/GFLY-0104-01.DAT` grew monotonically from 20,341,191 to 21,654,339 bytes over 25.0737 s (7 samples), mean 52,372.6 B/s, with per-sample deltas of 216,332–220,428 bytes; it was 48,039,459 bytes at the later full listing, one second after a `date -u` reading of 21:49:55Z.
8. A 1 MiB tail was captured with `adb exec-out tail -c`; the device-side pipe delivered 1,062,720 bytes for a 1,048,576-byte request; the trimmed artifact is 1,048,576 bytes with SHA-256 `2832dd66d23fa3f6e9db24f3f5f23c8761b37533855cd9e1e721e24f50b4c312`.
9. The capture contains 8,366 `0xFF` bytes (0.798%) and 23,359 `0x00` bytes; only 5 of 8,366 `0xFF`-led six-byte windows are plausible as `[0xFF,int16,int16,uint8]`; stride-6 residue coverage is 17.0%.
10. No float32 quaternion layout validated: best 5/2,449 records (0.20%) across 33,093 screened candidates. No monotonic uint32/uint64 field validated: best 0.6637 / 0.6129 non-decreasing across 33,093 candidates each. No stride exceeds the s=1 byte-similarity baseline. No stride-6 frame structure.

**Inferences (explicitly labelled).**

- **I1.** `/blackbox` is a recorder/flight-log store: inferred from the mount name, the block device name (`by-name/blackbox`), the `flightNNNN` naming, and the presence of `gls_flyctrl`/`flyctrl`/`gls_gfsk`/`sdrs`/`diag` subdirectories. This is not evidence that any particular file is a GFLY pose output, though the `GFLY-*.DAT` names are strong naming evidence.
- **I2.** The 14,144-byte excess in the `tail -c` output is most likely a prefix, based on `tail` semantics and on the raw starting in `0xEA` run padding. This is an inference, not a measurement; the alternative (suffix) is not excluded.
- **I3.** The ~7 h device-clock step after phase 3 is a clock adjustment or reset, not a change in the passage of time: the clock ran at ~real rate during the three pairing samples. The cause is unknown.
- **I4.** The 52,372.6 B/s growth is consistent with a recorder appending at a few tens of kB/s while stationary, i.e. the recorder writes even when the goggles are not being used (or something else is writing that file). Which process writes it is unknown: `dji_blackbox_v2` remains an unreadable PID (phase 4), and no fd table was available.
- **I5.** The absence of a layout in 1 MiB is not evidence that the file contains no orientation data. 1 MiB at ~52 KB/s covers only ~20 s of growth, and the file may carry multiple streams, headers, indexes, or a different record encoding (e.g. scaled integers) that the float32/norm-1 criteria do not match.

**Unknowns.**

- The GFLY record layout: offsets, widths, types, quaternion order, sign convention, reference frame, roll policy, and whether a device timestamp is per-record or per-block.
- Whether the file contains the 26-byte quaternion stream, the six-byte frame, the 11-byte push, or none of them; whether it carries full 3-DOF attitude.
- The true write granularity and burst pattern; the producer process; whether `/blackbox` writes are the same stream as phase 2's 199.28/s or 12.88/s.
- Why growth is ~52 KB/s while 199.28 records/s at 26 B implies 5,181 B/s — a factor of ~10.
- Whether the 14,144-byte `tail` excess is a prefix or a suffix.
- The cause of the ~7 h device-clock step, and whether the device clock will step again.
- Whether `flight_latest` (3 bytes) / `flight_oldest` (2 bytes) name the current/oldest flight; not read, by design.
- Whether the `flyctrl/FLY-*.DAT` files (present in 0090/0092/0094) are a second, different recorder output; not examined.

**(a) Does `/blackbox` hold the GFLY recorder output, and at what path?** Yes, with high naming confidence: 36 `GFLY-*.DAT` files under `flightNNNN/gls_flyctrl/`, the newest actively growing. The exact producer and the meaning of the bytes are not established.

**(b) Is the ADB shell in the same mount namespace as the recorder?** The shell sees `/blackbox` (phase 4 mountinfo, entry 28, 259:13) and can read the files, so whatever namespace the recorder is in, its output is reachable from the shell. The recorder's own namespace was never readable (phase 4), so sameness is not proven — only reachability is.

**(c) What write rate does the file show while stationary?** 52,372.6 B/s mean over 25.0737 s, with a 95,730 B/s capture-window burst and a later size of 48,039,459 bytes. This is a file-growth rate, not a pose rate. The subject was stationary in the sense that the host did not move the goggles; whether the device/subject was otherwise still is not asserted.

**(d) Effect on the phase-2 conclusion that tail-reading an existing GFLY recorder file is the best-evidenced passive route:**

| Phase-2 claim | Phase-5 effect | Basis |
|---|---|---|
| GFLY tail-reading is the best-evidenced passive route | **Supported in availability; not strengthened in payoff; not weakened** | The file exists, is readable, and grows (facts 6–8); but no layout, timestamp, or parsable record was found (facts 9–10) |
| 199.28 records/s inside GFLY | **Not reproduced; not challenged; a new discrepancy appears** | No layout; 52,372.6 B/s is ~10× the 5,181.3 B/s implied by 199.28 × 26 B |
| 12.88 fresh poses/s PC-visible | **Not reproduced; not challenged** | No tail reads were used to count fresh poses; the capture is a single 1 MiB snapshot |
| 200.10 orientation changes/s | **Not addressed** | No poses, no layout, no motion |
| ~13/s vs ~199/s gap unexplained | **Still unexplained; a third number added** | 52,372.6 B/s is a host growth rate, comparable to neither without bytes/record and a time base |
| Six-byte frames linked to the GFLY quaternion stream | **Weakens any assumption that the six-byte frame is the GFLY record type** | Only 5/8,366 `0xFF` windows are even plausible, and stride-6 coverage is 17% |
| "PROVEN … stock firmware 01.00.0900" | **Still unconfirmed** | `ro.dji.build.version = 10.00.59.41`; no `ro.dji.firmware.version` |
| Phase-3 negative GFLY search | **Reversed in substance: the search missed a real mount** | 36 files found under `/blackbox`, which `find / -xdev` never crossed |

The genuine addition is not a layout or a rate of poses; it is a **live, growing, reachable GFLY file** and a **quantitative growth rate** that does not match the phase-2 record-rate arithmetic. That makes the route more practical to attempt and makes the ~10× discrepancy more pressing.

## Effect on the phase-2 conclusion

Phase 2 ranked GFLY tail-reading first because it was the only route with documented measured rates on both the internal (199.28 records/s) and PC-visible (12.88 fresh poses/s) sides, and because a readable, growing recorder file was the only passive subject. Phase 5 confirms the subject exists, is readable, and is growing on this unit, which **supports** the feasibility of the capture step. It does **not** supply the missing record layout, so it does **not** convert the route into a demonstrated pose source, and it does **not** weaken the ranking: no alternative route was tested, and no phase-2 figure was contradicted.

What it does change is the confidence attached to phase 2's numbers. The growth rate is ~10× what 199.28 records/s at 26 bytes would produce. Either phase 2's 199.28/s counts something other than every appended byte, or the file carries additional data, or the record is larger than 26 bytes. Until that is resolved, a tail capture cannot be turned into a pose rate by dividing bytes by a guessed record size. The phase-2 conclusion stands as the best-evidenced route, with a newly demonstrated subject and a newly exposed arithmetic inconsistency.

## Next bounded step and stop conditions

**Performed now: none further.** The following is a proposal for when the owner is home and the goggles are in normal use, with the recorder in its stock state.

Preconditions (all required, none satisfied beyond what this phase did): explicit approval for read-only ADB file reads; a scratch capture directory on the host; the stock `/system/etc/dji.json` hash recorded before and after; no DJI Assistant; no USB re-enumeration; no writes to `/system/etc/dji.json`; no `burst_size`/`cache_size`/`latency` edit; no profile change; no recorder stop; no event-client restart; no queue drain; no recorder extension.

**Step 1 — establish the current subject and a clean baseline (read-only).**

1. Re-run the bounded `find /blackbox -name 'GFLY-*.DAT'` and record path, size, mtime, inode for the newest file. Do not guess a path.
2. Record `stat` (size, mtime, inode) before and after a 10–20 s idle window to confirm the growth rate is reproducible and not a one-off burst.
3. Capture one more 1 MiB tail of the same file and compare its SHA-256 and leading bytes with the current capture: if the layout is real, the same (stride, offset) should validate in both captures; if not, the negative is more robust.

**Step 2 — targeted layout tests the current scan could not settle (read-only, on captured bytes only).**

4. Test a **scaled-integer quaternion** hypothesis: 4 × int16 (or int32) at stride 26 or another plausible stride, with the scale unknown, using a norm range that accommodates a scale factor (e.g. norm between 1 and 40000) and requiring the same (stride, offset) to survive across two captures. The current 5c tested float32 with norm ≈ 1 only, so a scaled-integer encoding would not have been found.
5. Test whether the 26-byte stride carries 4 × int16 plus other fields by scoring, for each offset, the fraction of records whose four int16 values form a plausible quaternion (norm within a broad band) and whose remaining bytes are low-entropy or constant.
6. If a candidate emerges, validate it on a second, independent capture before reporting it.

**Step 3 — motion, only after step 1–2 yield a stable layout or a documented absence.**

7. Three short conditions with the owner present and the goggles worn/moved: stationary baseline, yaw-only, pitch-only (roll only if the mount permits and is separately justified). Same tail reads per phase, plus the motion description and timing, and a host timestamp per read.
8. Decisive outcomes: a fixed-stride record whose orientation fields respond to yaw-only and pitch-only motion in the expected axes is strong evidence of a usable orientation stream and gives a layout hypothesis. Absence of the six-byte pattern, or a pattern that does not respond to motion, is evidence against the six-byte frame being the GFLY record type — not evidence that the six-byte frame fails to exist elsewhere. Neither structure stable means the next step is a longer capture or a different candidate file, not a configuration change.

**Stop conditions (immediate, no exceptions):**

- Any need to stop, restart, reconfigure, or profile-switch the official recorder.
- Any `-1001`, event-client failure, or shared-memory permission error.
- Any request to edit a profile, `dji.json`, `burst_size`, `cache_size`, or `latency`.
- Any sign that a streaming session or event client is disturbed.
- Any read that cannot be completed without a write on the device.
- Any access to `/proc/<opaque pid>` requiring a method outside the phase-4 allowlist (no `nsenter`, no `gdb`, no `ptrace`, no `setenforce`).
- Any request to open, read or drain an fd, socket, pipe, FIFO or device node.
- Any attempt to exceed the 1 MiB per-capture and 60 s per-polling caps; stop and re-plan instead.

On any of these: stop, do not resume by changing configuration, and restore/verify stock state before reporting.

## Safety confirmations

Each required item is confirmed explicitly.

- **No device writes.** No `adb push`, no device-side redirection or output-file creation, no `dd` with a device output path, no `chmod`/`chown`/`rm`/`mv`/`touch`, no mount/bind-mount/remount, no profile, `dji.json`, `burst_size`, `cache_size` or `latency` edit, and no `BLACKBOX_JSON` or environment change. Every device command was a read: `devices`, `shell id`, `getprop`, `ls`, `stat`, `find`, `date`, and one `exec-out tail` whose stdout was redirected to a **host** file. No file was created or modified on the device. The only byte-bearing device read was the bounded `tail -c 1048576`, whose output went to the PC.
- **No push/install.** No `adb push`, no `adb install`, no package manager use, no download, nothing installed.
- **No mount/remount.** No `mount`, `umount`, `bind`, `remount`, or `mount -o` of any kind was issued. `/blackbox` was only listed and read; its mount entry appears in the phase-4 `mountinfo` output and was not modified.
- **No service/process stop or restart.** No service was started, stopped, restarted, or killed; `init.svc.*` properties were only read. `dji_blackbox_v2` was not killed, signalled, debugged, or replaced; no manual instance was launched; no process was attached or inspected.
- **No profile/dji.json/burst_size/cache_size/latency change.** No profile was selected, no marker created, no `dji.json` read for content or edited, and no sizing or latency property was set.
- **No subscription/control command (0x150031/0x150032/0x15/0x51).** No `dji_mb_ctrl`, no `0x15`, no `0x51`, no `0x150031`, no `0x150032`, and no control or diagnostic command of any kind was sent. Nothing was written to any DUSS/ICC/RPC channel.
- **No queue draining.** No queue, buffer or socket was drained, read to completion, or consumed. `/proc/net/unix` was not read in this phase.
- **No pipe/FIFO/socket/device reads.** No pipe, FIFO, socket or device node was opened, read, `cat`-ed, `dd`-ed or drained. No `/proc/<pid>/fd/*` target was followed or read; no `/proc` process inspection was performed in this phase.
- **No gdb/strace/ptrace/nsenter/setenforce.** None was invoked, and no `ptrace` attach, `strace`, `gdb`, `nsenter`, `setenforce`, or SELinux change was attempted.
- **No DJI Assistant.** DJI Assistant was not run, and no USB re-enumeration or Assistant-mediated operation occurred.
- **No OpenN3Display change.** `OpenN3Display` was not executed, modified, built or configured; no repository code was run; no test was executed.
- **No serial number recorded.** The ADB serial is replaced by `<serial redacted>` in every command below and appears nowhere in this report; no serial, IMEI, MAC or other identifier was recorded. (The tool output contained a serial; it has been redacted here and was not copied into any deliverable.)
- **Capture budget.** At most one candidate file was captured: 1,048,576 bytes in the final artifact (device-side pipe 1,062,720 bytes, trimmed by dropping a 14,144-byte prefix). Total copied to the PC in this phase: one tail, no repeats. Growth polling: 7 samples over 25.0737 s, inside the 60 s cap and above the 10 s minimum.
- **Additional confirmations:** no file was created outside `C:\Users\<user>\N3-headtracking-study`; `REPORT.md`, `PHASE2.md`, `PHASE3.md` and `PHASE4.md` were not modified; `phase5-usage.json` was written by the launcher and not by this phase; no `phase5-output.txt` was created by this phase (the pre-existing 0-byte file was left untouched); no analysis was run against any file other than the capture; no personal media, log, config, credential or photo/video was opened.

Disclosure: two temporary scratch files were used under `/tmp` to hold command output (`/tmp/gfly-list.txt`, deleted; `/tmp/ph5.txt`, the analysis stdout) and both are removed before this report is closed. They are not deliverables and no deliverable file exists outside the study directory.

## Commands run

All commands were read-only. The ADB serial is redacted as `<serial redacted>`. No command wrote to the device, and the only binary read from the device was the single bounded `tail`.

1. `adb devices` → one device (`<serial redacted>`), state `device`; ADB daemon start message.
2. `adb shell id` → `uid=0(root) gid=0(root) groups=… context=u:r:su:s0`.
3. Property loop, per key: `adb shell getprop <key>` for `ro.product.model`, `ro.product.device`, `ro.build.version.release`, `ro.build.version.sdk`, `ro.build.version.incremental`, `ro.dji.build.version`, `ro.boot.hw_version`, `ro.dji.firmware.version`, `init.svc.dji_blackbox_v2`, `dji.blackbox_service_v2`, `mount.blackbox` → values as tabled above; `ro.dji.firmware.version` empty.
4. Clock pairs, three times: host `date +%s.%N` immediately followed by `adb shell 'date +%s.%N'`; plus `adb shell date`, `adb shell 'date -u'`, `adb shell 'echo $TZ; cat /etc/timezone'`, and a later direct host/device epoch pair.
   - Note: an earlier attempt used `adb shell 'date -u +%Y-%m-%dT%H:%M:%S.%N'` and produced a 9-fraction timestamp that the first host-side parser rejected; the epoch form (`date +%s.%N`) was used for all reported offsets.
5. `adb shell 'ls -la /blackbox'` → top-level listing (names, permissions, sizes, mtimes).
6. `adb shell 'find /blackbox \( -iname "*GFLY*" -o -iname "*gfly*" -o -iname "*.DAT" -o -iname "*fly*.log" -o -iname "*fly*.bin" \) 2>/dev/null | head -200'` → 36 `GFLY-*.DAT` paths plus `idx/GFLY_latest` and `idx/GFLY_oldest` entries.
7. `adb shell 'find /blackbox -name "GFLY-*.DAT" -exec ls -ld {} + 2>/dev/null'` → **no output** (toybox `find` does not support `-exec … +` here); replaced by step 8.
8. `adb shell 'date -u; for f in $(find /blackbox -name "GFLY-*.DAT" 2>/dev/null); do stat -c "%Y %s %n" "$f"; done'` → 36 rows with epoch mtime, size and path; plus `adb shell 'find /blackbox -name "GFLY-*.DAT" 2>/dev/null | wc -l'` → 36.
9. `adb shell 'ls -la /blackbox/flight0098/gls_flyctrl /blackbox/flight0104/gls_flyctrl /blackbox/flight0103/gls_flyctrl'` → file sizes/mtimes for the three newest gls_flyctrl directories.
10. `adb shell 'for d in /blackbox/flight0098 /blackbox/flight0096 /blackbox/flight0095 /blackbox/flight0094 /blackbox/flight0093; do echo "=== $d"; ls -la "$d" 2>&1 | head -40; done'` → subdirectory listings for the five newest-by-directory-mtime flight directories.
11. Growth poll, 7 iterations: host `date +%s.%N`, then `adb shell "stat -c '%s %Y %y' /blackbox/flight0104/gls_flyctrl/GFLY-0104-01.DAT"`, then `sleep 4`. (25.0737 s total.)
12. Capture: `adb shell stat -c '%s' …` and `stat -c '%y' …` before; `adb exec-out tail -c 1048576 /blackbox/flight0104/gls_flyctrl/GFLY-0104-01.DAT > phase5-gfly-tail.bin`; host `date +%s.%N` after; `adb shell stat -c '%s'`/`'%y'` after; `wc -c < phase5-gfly-tail.bin`; `sha256sum phase5-gfly-tail.bin`.
13. Host-side, on the capture only: a Python one-liner to record the raw length/SHA-256, trim to the last 1,048,576 bytes, and write the trimmed artifact with its SHA-256.
14. Host-side: `python3 phase5-analysis.py phase5-gfly-tail.bin` (run repeatedly while fixing the script; final run exit 0, ~5.5 s).
15. `python3 -m py_compile phase5-analysis.py` (syntax checks).
16. `adb shell 'ls -la /blackbox'` was not re-run after step 5; the listing quoted is from step 5.

No analysis was run against any device file; no device file was opened except the single candidate for the bounded tail. No `dd`, no device-side output redirection, no `cat` on any binary, and no `/proc` process inspection was performed.

## Files created

- `C:\Users\<user>\N3-headtracking-study\PHASE5.md` — this report, created by this phase.
- `C:\Users\<user>\N3-headtracking-study\phase5-gfly-tail.bin` — 1,048,576-byte trimmed tail of `/blackbox/flight0104/gls_flyctrl/GFLY-0104-01.DAT`; SHA-256 `2832dd66d23fa3f6e9db24f3f5f23c8761b37533855cd9e1e721e24f50b4c312`. It is a real capture of a real file, not a marker. The raw device-side output (1,062,720 bytes, SHA-256 `706290f9…a53ea7`) was overwritten by the trim and no longer exists; its hash is recorded in "Capture" for auditability.
- `C:\Users\<user>\N3-headtracking-study\phase5-analysis.py` — the analysis script (5a–5g), created and run by this phase. It reads only the host capture.
- Not created: `phase5-usage.json` (written by the launcher), any `phase5-output.txt` (the pre-existing 0-byte file was left untouched), and any file outside `C:\Users\<user>\N3-headtracking-study`.
- `REPORT.md`, `PHASE2.md`, `PHASE3.md` and `PHASE4.md` were not modified. Pre-existing files in the study directory (`phase1-usage.json`, `phase2-usage.json`, `phase2-output.txt`, `phase3-prompt.txt`, `run-phase3.py`, `phase4-prompt.txt`, `run-phase4.py`, `phase4-output.txt`, `PROOF.txt`, `proof-usage.json`, `phase5-prompt.txt`, `run-phase5.py`) were not modified, moved, or read for content.