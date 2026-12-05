# LHT65N Home Assistant entity contract

[Setup and shared behavior](../../README.md) |
[Library protocol reference (0.3.0)](https://github.com/tomfrenzel/dragino-lorawan/blob/0.3.0/docs/devices/lht65n.md)

LHT65N has an independent model; do not apply [LHT65](lht65.md) command formats.
It is supported through ChirpStack only.

## Defaults

Internal temperature/humidity, external temperature, battery percentage/voltage,
firmware, reported external sensor type, probe-disconnection status, reporting
interval and request buttons are enabled by default. External humidity
(SHT31), illuminance, external voltage/count, other diagnostics and other
configuration controls are disabled; enable the entities matching your probe.

## Live data and reported configuration

Unknown/absent values remain unknown. Once an external sensor type is
observed, probe readings that type does not supply are unavailable; this also
hides values the library keeps from an earlier type. Status, alarm configuration,
probe identifiers and live readings retain independent library freshness; none
confirms an unreported setting or replaces a live probe mode.

| Library property | Home Assistant exposure |
| --- | --- |
| `temperature`, `humidity`, `battery_voltage`, `external_temperature`, `illuminance`, `external_voltage`, `external_count`, `external_humidity`, `firmware_version` | Existing sensors retained, without duplicate catalog keys. Units are Celsius, %, V, Celsius, lux, V, raw count, % and a firmware string. |
| `external_input`, `external_interrupt` | Separate diagnostic binaries: electrical input level and interrupt reason, without imposed contact polarity. |
| `external_sensor_disconnected` | Problem-class diagnostic binary, not an inferred alarm. |
| `reported_battery_status` | Raw diagnostic sensor 0–3, never a battery percentage. |
| `external_sensor_type` | Raw diagnostic sensor, independent of requested mode, enabled by default because it is this model's work mode; unknown/unsupported selectors are preserved. |
| `external_status_flags` | Raw diagnostic mask of selector-byte bits 4–5. |
| `device_time_seconds` | Raw Unix seconds diagnostic; zero is unset, nonzero does not prove clock accuracy. |
| `time_sync_ok`, `time_sync_requested` | Diagnostic binaries, not a guarantee of clock correctness. |
| `sensor_model`, `frequency_band`, `sub_band` | Raw status diagnostics; unknown selectors are not relabeled, `FF` sub-band stays unknown. |
| `ds18b20_sensor_id`, `sht31_sensor_id`, `tmp117_sensor_id` | Hex identifier diagnostic sensors; reporting an ID is not proof of present connection or ID-reporting enablement. |
| `alarm_mode`, `alarm_sample_interval_seconds` | Reported configuration diagnostics, raw mode and seconds. |
| `alarm_low_temperature`, `alarm_high_temperature`, `alarm_fluctuation_degrees` | Reported alarm configuration diagnostics in Celsius. Opposite-alarm-mode fields remain unknown; no alarm occurrence is inferred from a threshold crossing. |
| `supports_external_modes`, `supports_alarm_configuration`, `supports_additional_probe_ids` | Diagnostic binaries reflecting reported firmware minima 1.3.0, 1.3.1 and 1.5.6. Unknown firmware stays unknown. |

`value_received_at(name)` and `metadata_received_at(name)` remain library
freshness APIs, not independently polled HA entities. Shared signal and generic
connection/device metadata remain in shared platforms. No history is merged
into current readings.

## Application commands

Controls call typed library commands. Integer controls reject fractions.
`last_requested` is separate, explicitly unverified local request state.
No control uses an ID/time flag/status report as readback of an unrelated
write-only configuration.

| Library command | Entity / range / applicability / readback |
| --- | --- |
| `async_request_device_status()` | `button.request_device_status`; queues `26 01` on FPort 2. The FPort 5 reply supplies firmware and battery voltage, not battery percentage. |
| `async_request_alarm_configuration()` | `button.request_alarm_configuration`; available only when firmware capability is true. Reports arrive separately on FPort 8; no automatic query is made. |
| `async_set_reporting_interval(seconds)` | `number.reporting_interval`, 1–16777215 s; write-only, enabled by default. |
| `async_set_count(count)` | `number.set_external_count`, 0–4294967295; reported selector 8 and firmware capability true required. Reported count supplies readback; disabled by default. |
| `async_set_time_sync(enabled)` | Write-only `switch.time_sync`, disabled by default. It may require a reset/status request to take effect according to the generic protocol; neither is sent automatically. Time flags are not configuration readback. |
| `async_set_probe_id_reporting(enabled)` | Write-only `switch.probe_id_reporting`, observed mode 1/9; disabled by default. |
| `async_set_sht31_id_reporting(enabled)` | Write-only `switch.sht31_id_reporting`, observed mode 11 and additional-probe-ID capability true; disabled by default. |
| `async_set_tmp117_id_reporting(enabled)` | Write-only `switch.tmp117_id_reporting`, observed mode 2/10 and additional-probe-ID capability true; disabled by default. |
| `async_set_external_sensor_mode(1/2/9)` | `select.external_sensor_mode`: `ds18b20`, `tmp117`, `ds18b20_timestamp`; reported selector supplies readback. TMP117 requires firmware 1.3.0+. Disabled by default. |
| `async_set_external_sensor_mode(4, edge)` | Atomic select options `interrupt_both_edges`, `interrupt_falling`, `interrupt_rising` explicitly supply mode and edge 1/2/3. Firmware 1.3.0+ required. Edge has no readback; matching mode 4 does not set a reported select option. |
| `async_set_external_sensor_mode(6, milliseconds)` | `number.set_adc_mode_power_duration`, 0–65535 ms, disabled by default, write-only. This explicitly selects ADC mode **and** sets the supplied power duration atomically; no fixed/default duration is substituted. |
| `async_set_external_sensor_mode(8, edge)` | Atomic select options `count_falling`, `count_rising` supply mode 8 and edge 0/1, firmware 1.3.0+ required. Edge is not inferred from a count; reported select option remains unknown in mode 8. |
| `async_set_confirmed_uplinks(enabled, max_retries, increment_frame_counter)` | Not exposed: all three write-only parameters need an atomic action; independent controls would overwrite unreported companions. |

Library pending-mode guards remain authoritative: after mode submission starts,
another mode request and mode-dependent commands fail until a fresh accepted
matching live selector arrives after submission finishes. Old/stale/malformed,
diagnostic, configuration, ID and historical reports cannot release the guard.
Queueing alone leaves the select on its last reported option.

## Documented but not exposed

Alarm writes, external mode-10/11 selection, clock/time-sync-interval writes,
history configuration/clearing/polling, and raw radio/identity/security/reset/OTA
controls have no safe supported library API for this catalog. Configuration
diagnostics remain available even where writes are unsupported. Confirmed
uplink configuration needs an honest atomic UI; no hidden defaults, recovery,
readback or history support is fabricated. Mode/edge select options and the
explicit ADC-mode power-duration number supply their entire commands; they do
not edit mode parameters independently or preserve an assumed old setting.

## Transport

Commands use library FPort 2, unconfirmed, without waiting for an ACK. The HA
layer bounds queue waits and surfaces transport/validation errors. Queue
acceptance is not application confirmation and does not change reported state.

## Sources

- [Dragino LHT65N/S manual](https://docs.dragino.com/docs/LoRaWAN-End-Node/temperature-humidity-sensors/lht65n/).
- [Official pinned LHT65N codec](https://github.com/dragino/dragino-end-node-decoder/blob/c7ef0db4b470fcf856f8695118a09489861613d0/LHT65N/LHT65N-ChiprstackV4-1.5.6_decoder.txt).
