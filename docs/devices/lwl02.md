# LWL02 Home Assistant entities

[Setup and shared behavior](../../README.md) |
[Library protocol reference (0.3.0)](https://github.com/tomfrenzel/dragino-lorawan/blob/0.3.0/docs/devices/lwl02.md)

## Defaults and battery

Moisture, alarm, battery percentage/voltage, reporting interval, event reporting
and reset are enabled by default. Combined-mode door, work mode, event count
and last duration are disabled.

Battery percentage prefers a LoRaWAN device-status report. Otherwise it is
estimated from voltage: 2.1 V is 0% and 3.1 V is 100%, clamped to that range.
This estimate is not measured state of charge.

## Public reported-property inventory

| Library property | Representation / limitation |
| --- | --- |
| `active`, `door_open`, `alarm` | Moisture, door and alarm binary sensors. Moisture uses the leak bit, door the separate combined-mode contact bit |
| `battery_voltage`, inherited `battery_percentage` | Voltage sensor and battery percentage with the fallback described above |
| `event_count`, `last_duration` | Event count uses cumulative statistics; last duration is in minutes. Both are unavailable once combined mode is observed; no local reset or rollover correction |
| `work_mode` | Diagnostic sensor: `leak`, `combined`, or unknown. Disabled by default because the mode cannot be changed. The combined-only door contact is disabled by default too |
| Inherited `rssi`, `snr` | Existing gateway signal diagnostics |
| `value_received_at(name)` | Per-field network receive time in the library, not command confirmation or device measurement time; no extra entities |
| Inherited identity, descriptor, values, metadata, lifecycle/listener and transport properties | Integration infrastructure, not additional measurements |

Combined-only door state and leak-only counters clear on mode changes. Once a
work mode is observed, the door contact is unavailable in leak mode and the
event count and last duration are unavailable in combined mode; with no
observed mode they remain unknown.
Nine-byte legacy reports do not erase the last reported alarm occurrence.
Unknown is not false, and count resets/rollovers are not corrected locally.
No firmware capability property is invented.
The model has no public `firmware_version` property or documented firmware
uplink; no firmware sensor is fabricated.

## Public application-command inventory

| Library command | Entity / bounds / mode |
| --- | --- |
| `async_set_reporting_interval(seconds)` | Write-only `reporting_interval` number, 1..16777215 seconds, all modes |
| `async_set_event_reporting(enabled)` | Write-only `event_reporting` switch, observed `leak` only |
| `async_reset_count()` | Explicit `request_reset` button, all modes as permitted by the library; does not clear counters locally |
| Inherited `async_send_downlink(...)`, lifecycle/listener methods | Infrastructure only; no arbitrary-command entity |

Reporting interval and event reporting remain unknown after submission.
**Request reset** clears the device's event count and last leak duration;
displayed values change only after a report. Write-only controls retain
`last_requested`, `readback="write_only"` and
`request_is_confirmation=false`. Restored requests likewise are not readback.
All commands enqueue unconfirmed on FPort 1. Queue completion, TX and ACK do
not confirm application; library validation/transport errors surface to HA.
Event reporting is unavailable in unknown or combined mode. No implicit reset
is performed.

No safe timeout-alarm command exists in the library because the LWL02-specific
fixed-ten-minute description conflicts with configurable-time examples.
An alarm occurrence cannot confirm configuration. Mode changes,
configuration/status requests, firmware/band reports, history polling, device
clock/synchronization, radio configuration, credentials, factory reset,
firmware flashing and arbitrary raw writes are not exposed.
