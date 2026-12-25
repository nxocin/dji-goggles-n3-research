# Input injection and platform limits (verified 2026-12-22)

Device: DJI Goggles N3, firmware 01.00.0900, root/ADB session.

## No Android apps

`app_process`, `/system/framework` and the Android runtime are absent.
APKs cannot be installed or run, and scrcpy (5.2, hash-verified build on
the PC) does not start on the goggles. Anything running on-device has to
be a native `.so` program, in the style of the E420Z SDK or
OpenN3Display.

## No Wi-Fi

Interfaces present: `lo` and `rndis0` only. `rndis0` is USB Ethernet
towards the PC, with the goggles at `192.168.60.2`. The air link to the
drone is DJI's proprietary O4 radio, not Wi-Fi you can join or use.

## Input injection via ext_key

Physical controls generate no readable evdev events. Injecting events
into `ext_key` (`/dev/input/event2`) with root ADB `sendevent` does drive
the DJI UI. Verified map, with directions inverted relative to the code
names you would expect:

| Code | Effect |
| ---: | --- |
| 108 | up |
| 103 | down |
| 105 | right |
| 106 | left |
| 28 | select |
| 158 | back |
| 1 | back |
| 139 | menu (beep only) |
| 102 | home (ignored) |

Notes:

- A long injected "back" still moves up only one UI level.
- Home can be approximated with a burst of "back" events.
- `scripts/capture-keys.py` is the small probe used while mapping this.
