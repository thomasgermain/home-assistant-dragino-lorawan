# LDDS75

Ultrasonic distance sensor. Works with ChirpStack and TTN/TTS. For setup and
general behavior, see the [README](../../README.md).

## Entities

Enabled by default:

| Entity | Notes |
| --- | --- |
| Distance | In mm. Readings of 20 mm or less (including 0) are invalid and stay unknown. |
| Ultrasonic probe | Connectivity. Requires firmware 1.1.4 or newer. |
| Battery voltage | |
| Interrupt | Event fired when a reading was triggered by the external interrupt pin (`AT+INTMOD`). |

Disabled by default:

| Entity | Notes |
| --- | --- |
| External temperature | |
| Supports extended payload | Diagnostic. Needed for the probe status. |

## Controls

| Entity | Notes |
| --- | --- |
| Reporting interval | 1–16777215 s. The device does not report it back, so it stays unknown. |
