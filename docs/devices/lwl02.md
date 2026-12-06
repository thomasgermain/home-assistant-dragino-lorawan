# LWL02

Water leak sensor. Works with ChirpStack and TTN/TTS. For setup and general
behavior, see the [README](../../README.md).

## Work modes

- **Leak mode:** moisture, event count and last leak duration.
- **Combined mode:** moisture and a door reading.

The mode is read from the device and cannot be changed from Home Assistant.
Entities that do not apply to the current mode are unavailable.

## Entities

Enabled by default:

| Entity | Notes |
| --- | --- |
| Moisture | On when the sensor detects a leak. |
| Contact alarm | Problem indicator set when the device reports an alarm. |
| Battery voltage | |

Disabled by default:

| Entity | Notes |
| --- | --- |
| Door | Combined mode only. |
| Event count | Leak mode only. |
| Last event duration | Minutes. Leak mode only. |
| Work mode | Diagnostic. |

## Controls

All controls are write-only: the device does not report them back, so they stay
unknown after you change them.

| Entity | Notes |
| --- | --- |
| Reporting interval | 1–16777215 s. |
| Event reporting | Switch that enables or disables an uplink for every event. Leak mode only. |
| Request reset | Button. Resets the event count and last leak duration. The values update with the next report. |
