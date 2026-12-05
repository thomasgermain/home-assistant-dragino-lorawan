# LHT52 Home Assistant entities

[Setup and shared behavior](../../README.md) |
[Library protocol reference (0.3.0)](https://github.com/tomfrenzel/dragino-lorawan/blob/0.3.0/docs/devices/lht52.md)

## Readings and defaults

Internal temperature/humidity, external-probe connectivity, battery
percentage/voltage, firmware, configuration controls and request buttons are
enabled by default. External temperature and other diagnostic sensors are
disabled.

Live readings do not include battery voltage. Firmware and voltage arrive in
the FPort 5 status report, sent after joining and every 12 hours, or requested
with **Request device status**. Battery percentage separately requires a LoRaWAN
device-status report.

## Public properties

| Library property/API | Home Assistant mapping and semantics |
| --- | --- |
| `temperature`, `humidity`, `external_temperature` | Existing internal temperature, humidity and external temperature sensors, Celsius/percent/Celsius. |
| `battery_voltage`, `firmware_version` | Existing diagnostic sensors, supplied only by valid FPort 5 status reports; live readings do not supply voltage. |
| `external_sensor_disconnected` | Existing external-probe connectivity binary sensor (inverted only when known); unknown types remain unknown. AS-01 selector 1 and `7FFF` indicate a disconnected probe. No duplicate binary entity is added. |
| `external_sensor_type` | Diagnostic raw selector sensor. Only 1 is interpreted as AS-01 by the library. |
| `external_sensor_raw` | Diagnostic unsigned 16-bit field, including unknown types and disconnect sentinels; not a temperature. |
| `device_time_seconds` | Diagnostic sampling-time sensor in seconds, **raw Unix seconds**, not a duration or trustworthy HA timestamp. Zero remains zero and means unset; no clock-accuracy inference. |
| `external_sensor_id` | Diagnostic hexadecimal identifier sensor from FPort 4. An old ID does not prove present connectivity. |
| `sensor_model`, `frequency_band`, `sub_band` | Diagnostic raw identifier sensors from FPort 5, not select controls for regional configuration. |
| `value_received_at(name)`, `metadata_received_at(name)` | Library field-freshness APIs, not separate entities. Live, status and identifier reports retain independent freshness. |

Inherited RSSI/SNR and LoRaWAN status diagnostics use shared integration entities.
Lifecycle, descriptor, raw dictionaries and transport callbacks are library
infrastructure, not additional model controls.

## Commands

All commands use the library's FPort 1 unconfirmed downlink submission. No
command minimum firmware or mode gate is established for LHT52.

| Public command | Entity | Contract |
| --- | --- | --- |
| `async_set_reporting_interval(seconds)` | Configuration number `reporting_interval` | Integer seconds, 1..16777215, step 1; `01` + uint24 big-endian. Write-only; maximum reflects wire width, not hardware validation. |
| `async_set_confirmed_uplinks(enabled)` | Configuration switch `confirmed_uplinks` | Boolean future sensor-uplink confirmation, `05 00`/`05 01`; write-only, unrelated to this downlink's confirmation. |
| `async_request_device_status()` | Diagnostic button `request_device_status` | `23 01`; later FPort 5 updates existing voltage/firmware and new raw diagnostics, **not configuration settings**. |
| `async_request_external_sensor_id()` | Diagnostic button `request_external_sensor_id` | `23 02`; later FPort 4 supplies the ID, not present connectivity or settings. |

Write-only native value/is-on remain unknown after submission. Framework
attributes record `last_requested`, `readback=write_only` and
`request_is_confirmation=false` separately. Request buttons do not fabricate
responses. Library validation and transport errors are authoritative; queueing,
transmission or an ACK does not prove application.

## Not supported

Alarm occurrence/enablement and configuration readback are not reported.
Alarm-mode changes require a reset and lack authoritative mode confirmation;
alarm-interval/threshold opcodes and signed threshold encoding are ambiguous.
No safe public alarm API exists to orchestrate in HA.
History polling/replay, time setting/synchronization, offline detection, rejoin,
radio/region settings, credentials, reset, BLE/UART and flashing are not exposed
ordinary application APIs. Generic `26 01` is **not** an LHT52 status request.
No raw opcode control is provided.
