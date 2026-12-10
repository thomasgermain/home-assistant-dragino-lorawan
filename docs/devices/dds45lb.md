# DDS45-LB

Ultrasonic distance sensor. Works with ChirpStack and TTN/TTS. For setup and
general behavior, see the [README](../../README.md).

## Entities

Enabled by default:

| Entity | Notes |
| --- | --- |
| Distance | In mm. A reading of 0 (no sensor, or a target closer than 30 mm) stays unknown. |
| Ultrasonic probe | Connectivity. |
| Battery voltage | |
| Firmware version | Diagnostic. Reported by device-status uplinks. |
| Interrupt | Event fired when a reading was triggered by the external interrupt pin (`AT+INTMOD`). |

Disabled by default:

| Entity | Notes |
| --- | --- |
| External temperature | Optional DS18B20 probe. Without a probe the device reports a meaningless value. |
| Frequency band identifier | Diagnostic. Raw identifier from device-status uplinks. |
| Sub-band identifier | Diagnostic. Raw identifier from device-status uplinks. |

## Controls

| Entity | Notes |
| --- | --- |
| Request device status | Asks for a device-status uplink with the firmware version and band. |
| Reporting interval | 1–16777215 s. The device does not report it back, so it stays unknown. |
| Interrupt mode | Disabled by default. Disabled, both edges, falling edge or rising edge. Not reported back. |
| Time synchronization | Disabled by default. Not reported back. |
