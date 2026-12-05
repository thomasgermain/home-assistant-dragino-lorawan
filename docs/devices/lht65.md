# LHT65 Home Assistant entity contract

[Setup and shared behavior](../../README.md) |
[Library protocol reference (0.3.0)](https://github.com/tomfrenzel/dragino-lorawan/blob/0.3.0/docs/devices/lht65.md)

This guide covers the original LHT65, not [LHT65N](lht65n.md).

## Defaults

Internal temperature/humidity, external temperature, battery percentage/voltage,
reported external sensor mode, probe-disconnection status and reporting interval
are enabled by default. Illuminance, external voltage/count, other diagnostics
and other configuration controls are disabled; enable the entities matching
your attached probe.

## Live data and reported configuration

Unknown values remain unknown, never zero or false. Once an external sensor
mode is observed, probe readings that mode does not supply (for example
external temperature outside modes 1/9 or the interrupt inputs outside mode 4)
are unavailable. Raw selectors and flags are not interpreted as undocumented
configuration or alarms.

| Library property | Home Assistant exposure |
| --- | --- |
| `temperature`, `humidity`, `battery_voltage`, `external_temperature`, `illuminance`, `external_voltage`, `external_count` | Existing sensor entities, retained without duplicate catalog keys; Celsius, %, V, Celsius, lux, V and raw counts respectively. |
| `external_input`, `external_interrupt` | Separate diagnostic binaries for electrical input level and uplink trigger reason. No contact inversion is imposed. |
| `external_sensor_disconnected` | Problem-class diagnostic binary; unknown remains unknown. |
| `reported_battery_status` | Raw diagnostic sensor, 0–3; not a percentage. |
| `external_sensor_mode` | Raw `reported_external_sensor_mode` diagnostic sensor, enabled by default because it is this model's work mode. The mode select reports only supported parameterless options. Unknown/other selectors remain visible on the raw sensor. |
| `device_time_seconds` | Raw Unix-seconds diagnostic sensor. Zero means unset; it is deliberately not converted to a timestamp implying clock accuracy. |
| `time_sync_succeeded`, `time_sync_requested` | Independent diagnostic binaries in timestamp mode. These bits do not establish clock accuracy. |
| `supports_external_modes`, `supports_extended_external_modes` | Diagnostic binaries. Library evidence from accepted live modes proves minimum firmware 1.7/1.8 respectively; otherwise unknown, not false. Evidence is instance-local. |

Live mode changes clear incompatible probe readings in the library. History
and probe-ID frames do not become current measurements. A missing field is not
invented. Common signal diagnostics and generic connection/device metadata
remain owned by the shared integration.

## Application commands

All controls call typed library methods, never raw opcodes. The library retains
validation and pending-mode guards. Requests are recorded separately as
`last_requested`; enqueue success is not device application. Write-only controls
stay unknown after a successful request.

| Library command | Entity / range / readback |
| --- | --- |
| `async_set_reporting_interval(seconds)` | `number.reporting_interval`, 1–16777215 s, integer box; write-only. Enabled by default. The vendor recommends more than five minutes. |
| `async_set_count(count)` | `number.set_external_count`, 0–65535, available only with reported mode 7. Readback is the reported mode-7 count, not the requested value. Disabled by default. |
| `async_set_external_sensor_mode(1/5/9)` | `select.external_sensor_mode`: `ds18b20`, `illuminance`, `ds18b20_timestamp`. Reported selector supplies readback. Modes 5/9 require the library's observed firmware evidence. Disabled by default. |
| `async_set_external_sensor_mode(4, edge)` | Atomic mode-select options `interrupt_both_edges`, `interrupt_falling`, `interrupt_rising` explicitly set the mode and edge 1/2/3. Requires observed external-mode capability. Edge is unreported, so the select remains unknown for a mode-4 live report; only raw mode is confirmed. |
| `async_set_external_sensor_mode(6, milliseconds)` | `number.set_adc_mode_power_duration`, 0–65535 ms, disabled by default; explicitly selects ADC mode **and** sets the supplied power duration in one command. Requires observed external-mode capability. Write-only; no duration is silently defaulted. |
| `async_set_external_sensor_mode(8, edge)` | Atomic mode-select options `count_falling`, `count_rising` explicitly set mode 8 and edge 0/1. Requires extended external-mode capability. Edge is unreported; select readback stays unknown even when mode 8 is confirmed. |

A pending mode submission blocks another mode request and count writes. Only a
fresh accepted matching live report after submission finishes clears the
library guard. Diagnostics, stale/old-mode/history frames and successful queue
submission cannot confirm the mode. Only parameterless options have complete select readback. Parameterized options
retain their explicit requested option separately; a matching selector does
not establish edge or duration readback.

## Documented but not exposed

The library does not provide verified original-LHT65 firmware/status requests,
alarm writes, probe-ID reporting, clock writes, history polling, mode-0/7
selection or mode-8 count writes. The HA catalog does not invent these APIs or
borrow LHT65N formats. Confirmed-uplink/radio/security/reset/OTA/raw-command
controls are not exposed. Mode parameters are never edited independently:
finite edge options supply the entire mode/edge command, while the explicitly
named ADC-mode number supplies both mode and duration atomically.

## Transport

Library commands use FPort 2, unconfirmed downlinks, without waiting for an ACK.
The shared entity layer bounds queue waits and propagates validation and
transport failures. No command mutates reported readings, restores parameters, or retries. The
ADC-mode number and mode select intentionally request their named modes.

## Sources

- [Dragino LHT65 manual](https://www.dragino.com/downloads/downloads/LHT65/UserManual/LHT65_Temperature_Humidity_Sensor_UserManual_v1.8.5.pdf).
