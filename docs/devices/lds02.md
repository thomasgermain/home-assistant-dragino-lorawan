# LDS02

Door sensor. Works with ChirpStack and TTN/TTS. For setup and general behavior,
see the [README](../../README.md).

## Work modes

- **Door mode:** door state, event count and last event duration.
- **Combined mode:** door state and a moisture (leak) reading.

The mode is read from the device and cannot be changed from Home Assistant.
Entities that do not apply to the current mode are unavailable.

## Entities

Enabled by default:

| Entity | Notes |
| --- | --- |
| Door | |
| Door open alarm | Set when the device reports an open-door timeout. |
| Battery voltage | |
| EDC count | Count reported by devices running EDC firmware (1.8.2 or newer). |

Disabled by default:

| Entity | Notes |
| --- | --- |
| Moisture | Combined mode only. |
| Event count | Door mode only. |
| Last event duration | Minutes. Door mode only. |
| Work mode, EDC count selector, EDC firmware support | Diagnostics. |

## Controls

All controls are write-only: the device does not report them back, so they stay
unknown after you change them.

| Entity | Notes |
| --- | --- |
| Reporting interval | 1–16777215 s. |
| Open door timeout alarm | 0–65535 s. 0 disables the alarm. Door mode only. |
| Event reporting | Switch that enables or disables an uplink for every open or close event. Door mode only. |
| Request reset | Button. Resets the event count and last event duration. The values update with the next report. Door mode only. |
