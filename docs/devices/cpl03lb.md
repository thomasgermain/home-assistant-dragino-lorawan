# CPL03-LB Home Assistant entities

[Setup and shared behavior](../../README.md) |
[Library protocol reference (0.3.0)](https://github.com/tomfrenzel/dragino-lorawan/blob/0.3.0/docs/devices/cpl03-lb.md)

## Modes and defaults

| Reported mode | Uplink port | Measurements |
| --- | --- | --- |
| `cpl01` (MOD1) | 2 | Single contact, alarm, pulse count and last event duration in seconds |
| `cpl03` (MOD2) | 6 | PA8, PA4 and PB15 pulse counts |
| `interrupt` (MOD3) | 7 | Three contact levels and separate trigger flags |
| `people` (MOD4) | 8 | Two directional counts, not occupancy |

Contact/alarm entities, directional counts, battery percentage/voltage, work mode,
firmware and request buttons are enabled by default. Other diagnostic sensors
are disabled. Configuration controls are enabled but may require reported mode,
firmware or configuration. Counts use cumulative statistics only when
`counts_are_cumulative` is true (`CMOD=SUM`), not for interval counts (`CMOD=PART`).
Battery percentage requires a LoRaWAN device-status report; voltage comes from
the port-5 reply.
In single-contact mode, last event duration measures the open or closed period
selected by the trigger configuration.

## Reported-property inventory

| Public library properties | Home Assistant representation |
| --- | --- |
| `work_mode`, `firmware_version`, `battery_voltage` | Existing sensors; not duplicated |
| `contact_open`, `alarm`, `pa8_open`, `pa4_open`, `pb15_open` | Existing binary sensors; not duplicated |
| `pulse_count`, `last_duration`, `pa8_count`, `pa4_count`, `pb15_count` | Existing sensors; duration is seconds |
| `pa8_to_pa4_count`, `pa4_to_pa8_count` | Directional sensors, not occupancy; cumulative statistics only when `counts_are_cumulative` is explicitly true |
| `counts_are_cumulative` | Diagnostic binary sensor and reported `cumulative_counting` switch |
| `tdc_interval` | Diagnostic periodic-report binary sensor; not an interval duration |
| `calculate_flag`, `trigger1_mode`, `roc_flags`, `roc_byte` | Raw diagnostic sensors; no invented calculation meaning or ROC polarity |
| `interrupt_reserved_hex` | Diagnostic uninterpreted trailing bytes |
| `pa8_triggered`, `pa4_triggered`, `pb15_triggered` | Diagnostic binary sensors, separate from electrical levels |
| `device_time_seconds` | Raw seconds sensor, including zero for an unset clock; no timestamp accuracy assumption |
| `sensor_model`, `frequency_band`, `sub_band` | Raw diagnostic identifier sensors; sub-band sentinel remains unknown |
| `supports_interrupt_mode`, `supports_report_on_change`, `supports_people_counting` | Three-state diagnostic firmware capability hints, not hardware certification |
| `reporting_interval_seconds` | Reported `reporting_interval` number, seconds |
| `event_reporting_disabled` | Inverse reported `event_reporting` switch; unknown stays unknown |
| `timeout_alarm_seconds`, `timeout_alarm_monitored_open` | Reported timeout number and read-only monitored-open diagnostic binary sensor |
| `timeout_alarm_enabled` | Diagnostic binary sensor indicating a nonzero reported timeout, not alarm occurrence |
| `timeout_alarm_repeat_interval_minutes` | Reported `timeout_alarm_repeat_interval` number, minutes |
| `pa8_trigger_selector`, `pa4_trigger_selector`, `pb15_trigger_selector` | Raw diagnostic selector sensors; conflicting protocol descriptions are not interpreted |
| Inherited `battery_level`, `rssi`, `snr` | Shared battery/signal entities; battery percentage is not estimated from CPL voltage |
| Inherited identity, descriptor, values, metadata, lifecycle/listener and transport properties | Integration infrastructure, not additional measurements |
| `value_received_at(name)`, `metadata_received_at(name)` | Library freshness bookkeeping, not command confirmation or device measurement time; no separate entities |

Unknown readings remain unknown. Once a live work mode is observed, readings
that mode does not supply (for example the MOD1 contact, alarm and pulse count
in MOD3, or the PA8/PA4/PB15 counters outside MOD2) are unavailable rather than
unknown. Entities stay registered so history and entity IDs survive mode
changes. Mode changes clear unrelated measurements through the library. Counter
reset and rollover are not silently corrected.

## Public application-command inventory

All commands enqueue unconfirmed on FPort 2. Completion, TX and ACK are not
application confirmation. Library validation and pending-mode errors surface
to Home Assistant; an observed old mode does not bypass a pending transition.

| Library command | Entity / bounds / limitation |
| --- | --- |
| `async_request_device_status()` | `request_device_status` button; queues `26 01`, with firmware and voltage returned on FPort 5, not battery percentage |
| `async_request_configuration()` | `request_configuration` diagnostic button; requests the FPort 4 readback subset |
| `async_set_work_mode(mode)` | `input_mode` select with only `cpl01`/`cpl03` choices mapped to 1/2; observed MOD3/MOD4 remain in the work-mode sensor, not selectable |
| `async_set_reporting_interval(seconds)` | `reporting_interval`, 1..16777215 seconds; FPort 4 readback only |
| `async_set_power_output_duration(milliseconds)` | Write-only `power_output_duration`, 0..65535 ms; changes external 5 V power |
| `async_set_random_time_offset(seconds)` | Write-only `random_time_offset`, 0..255 seconds; unavailable without recognized firmware >=1.1.4 |
| `async_set_event_reporting(enabled)` | `event_reporting` switch, observed MOD1 only |
| `async_set_timeout_alarm(monitored_open, seconds)` | `timeout_alarm_seconds` number, 0..65535 seconds; MOD1 and authoritative reported monitored-state selector are required. The number preserves that selector; changing it is not exposed |
| `async_set_timeout_alarm_repeat_interval(minutes)` | `timeout_alarm_repeat_interval`, 0..255 minutes, MOD1 only; zero disables repetition, not the timeout |
| `async_set_count_mode(cumulative)` | `cumulative_counting` switch, observed MOD1/MOD2 only |
| `async_set_calculate_flag(flag)` | `set_calculate_flag` number, 0..7, observed MOD2 only |
| `async_set_count(channel, count)` | `set_pa8_count`, `set_pa4_count`, `set_pb15_count` numbers, 0..16777215; fixed channels 1/2/3, respectively. Channel 1 reads the single contact count in MOD1 and PA8 in MOD2; channels 2/3 require MOD2 |
| `async_clear_counts()` | Explicit `clear_counts` button, MOD1/MOD2 only; no automatic reset |
| `async_set_time_sync(enabled)` | Write-only `time_sync` switch; no inference from the device clock |
| `async_set_mod2_trigger(channel, rising, delay_milliseconds)` | `dragino_lorawan.cpl03lb_set_mod2_trigger` action supplies channel, edge and debounce delay together; observed MOD2 and firmware >=1.1.3 required. Edge/delay are not reported back |
| `async_set_report_on_change(enabled, pa8_threshold, pa4_threshold, pb15_threshold)` | `dragino_lorawan.cpl03lb_set_report_on_change` action supplies enable state and all three thresholds atomically; observed MOD2 and firmware >=1.1.1 required. Thresholds remain write-only and raw ROC flags retain disputed polarity |
| Inherited `async_send_downlink(...)` and lifecycle/listener methods | Infrastructure only, no arbitrary-command entity |

The timeout number preserves the **last reported** monitored-state selector;
queued requests are never used as companion readback. A zero timeout explicitly
disables it. The selector is read-only: separate duration/selector controls
could overwrite each other's pending changes using old readback. Changing both
requires an explicit atomic multiargument UI, not independent widgets. No
selector write or default selector is inferred.

Controls with reported readback retain it until a new authoritative uplink.
Write-only controls remain unknown after success and carry `last_requested`,
`readback="write_only"` and `request_is_confirmation=false` attributes.
No history, MOD4 writes, people-count delay, LBT, ambiguous trigger encodings,
time-zone/timestamp writes, radio configuration, credentials, factory reset
or firmware flashing are exposed. See the library protocol reference for
the conflicting/absent wire evidence.
