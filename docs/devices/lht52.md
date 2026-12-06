# LHT52

Temperature and humidity sensor with an optional external probe. Works with
TTN/TTS. For setup and general behavior, see the [README](../../README.md).

## Entities

Enabled by default:

| Entity | Notes |
| --- | --- |
| Temperature, Humidity | Built-in sensor. |
| External probe | Connectivity. Shows whether an external probe is connected. |
| Battery voltage, Firmware version | Updated by the device status report. The device sends it after joining and every 12 hours. Use **Request device status** to get it sooner. |

Disabled by default:

| Entity | Notes |
| --- | --- |
| External temperature | Reading of the external probe. |
| External sensor type, External sensor raw value, External sensor ID | Diagnostics. |
| Device time seconds, Sensor model identifier, Frequency band identifier, Sub-band identifier | Diagnostics. |

*Battery* (percentage) needs a LoRaWAN device-status report from the device.

## Controls

| Entity | Notes |
| --- | --- |
| Reporting interval | 1–16777215 s. |
| Confirmed uplinks | Switch. |
| Request device status | Button. Asks for battery voltage and firmware version. |
| Request external sensor ID | Button. Asks the device for the ID of the connected probe. |

Alarms, data history, device time and radio settings are not available.
