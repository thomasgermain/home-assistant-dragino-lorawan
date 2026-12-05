# LDS02 Home Assistant entities

[Setup and shared behavior](../../README.md) |
[Library protocol reference (0.3.0)](https://github.com/tomfrenzel/dragino-lorawan/blob/0.3.0/docs/devices/lds02.md)

## Defaults and battery

Door, alarm, battery percentage/voltage, EDC count and configuration controls
are enabled by default. Combined-mode moisture, work mode, event count,
last duration, EDC selector and EDC capability are disabled.

Battery percentage prefers a LoRaWAN device-status report. Otherwise it is
estimated from voltage: 2.1 V is 0% and 3.1 V is 100%, clamped to that range.
This estimate is not measured state of charge.

## Public reported-property inventory

| Library property | Representation / limitation |
| --- | --- |
| `active`, `water_leak`, `alarm` | Existing mode-aware door, moisture and alarm binary sensors; not duplicated. Combined-mode moisture is independent of door state; door reports clear moisture, which is then unavailable |
| `battery_voltage`, inherited `battery_percentage` | Voltage sensor and battery percentage with the fallback described above |
| `event_count`, `last_duration` | Event count uses cumulative statistics; last duration is in minutes. Both are unavailable once combined mode is observed; no local reset or rollover correction |
| `work_mode` | Diagnostic sensor: `door`, `combined`, or unknown. Disabled by default because the mode cannot be changed. The combined-only moisture sensor is disabled by default too |
| `edc_count_mode` | Diagnostic `open`/`close` count selector, not current door state or confirmed EDC configuration |
| `edc_count` | Sensor for the count associated with the latest accepted EDC selector; no cumulative statistics |
| `supports_edc` | Diagnostic three-state firmware capability; normally unknown because no reviewed LDS02 uplink reports firmware |
| Inherited `rssi`, `snr` | Existing gateway signal diagnostics |
| `value_received_at(name)` | Per-field network receive time in the library, not command confirmation or device measurement time; no extra entities |
| Inherited identity, descriptor, values, metadata, lifecycle/listener and transport properties | Integration infrastructure, not additional measurements |

Once a work mode is observed, moisture is unavailable in door mode and the
event count and last duration are unavailable in combined mode; with no
observed mode they remain unknown.

An EDC frame updates its count/selector and battery, not contact mode or door
state. It does not make door-only controls available.
The model has no public `firmware_version` property or documented firmware
uplink; no firmware sensor is fabricated.

## Public application-command inventory

All commands enqueue unconfirmed on FPort 1. TX, ACK and queue completion do
not establish application. Settings have no documented readback.

| Library command | Entity / bounds / mode |
| --- | --- |
| `async_set_reporting_interval(seconds)` | Write-only `reporting_interval` number, 1..16777215 seconds, all modes |
| `async_set_open_timeout_alarm(seconds)` | Write-only `open_timeout_alarm` number, 0..65535 seconds, observed `door` only; zero sends the documented disable vector |
| `async_set_event_reporting(enabled)` | Write-only `event_reporting` switch, observed `door` only; event uplinks are distinct from alarm occurrences |
| `async_reset_count()` | Explicit `request_reset` button, observed `door` only; count and duration are not reset locally |
| Inherited `async_send_downlink(...)`, lifecycle/listener methods | Infrastructure only; no arbitrary-command entity |

Write-only controls stay unknown after success and retain `last_requested`,
`readback="write_only"` and `request_is_confirmation=false`. Mode-dependent
controls are unavailable until the applicable mode is observed. Library
validation/transport errors are exposed rather than swallowed. No reset is
implicitly sent when changing another setting.

There are no EDC setters or initial-count commands in the library: firmware
cannot be verified and an EDC report cannot confirm disablement or choose the
correct count-write length. Combined-mode writes, closed-state timeout
monitoring, configuration/status requests, history, clocks, synchronization,
radio settings, credentials, reboot, factory reset and firmware flashing are
not safely exposed. An alarm occurrence is never configuration readback.
