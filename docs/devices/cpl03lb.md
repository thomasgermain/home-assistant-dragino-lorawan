# CPL03-LB

Contact and pulse counter with up to three inputs. Works with ChirpStack and
TTN/TTS. For setup and general behavior, see the [README](../../README.md).

## Work modes

| Mode | Name | Use |
| --- | --- | --- |
| MOD1 | `cpl01` | One dry contact: state, alarm, pulse count and open/closed duration. |
| MOD2 | `cpl03` | Three pulse counters (PA8, PA4, PB15). |
| MOD3 | `interrupt` | Three contact inputs (PA8, PA4, PB15). |
| MOD4 | `people` | Directional counts between two sensors (PA8 to PA4 and back). This counts crossings, not occupancy. |

The current mode is shown by **Work mode**. Entities that do not apply to the
current mode are unavailable. You can switch between MOD1 and MOD2 with **Input
mode**; the other modes are set on the device.

## Entities

Enabled by default:

| Entity | Notes |
| --- | --- |
| Opening, Contact alarm | MOD1. |
| PA8 contact, PA4 contact, PB15 contact | MOD3. |
| PA8 to PA4 count, PA4 to PA8 count | MOD4. |
| Work mode, Firmware version, Battery voltage | |

Disabled by default:

| Entity | Notes |
| --- | --- |
| Pulse count, Last event duration | MOD1. The duration is in seconds and is the open or closed period chosen by the trigger configuration. |
| PA8 pulse count, PA4 pulse count, PB15 pulse count | MOD2. |
| PA8 triggered, PA4 triggered, PB15 triggered | MOD3. |
| Counts are cumulative, Periodic report | Diagnostics. |
| Timeout alarm configured, Timeout monitors open contact | Diagnostics. Filled in after **Request configuration**. |
| Device time seconds, Calculation flag, Trigger 1 mode, Report on change flags, Report on change byte, PA8 trigger selector, PA4 trigger selector, PB15 trigger selector, Interrupt reserved bytes | Raw diagnostics. |
| Sensor model identifier, Frequency band identifier, Sub-band identifier | Diagnostics. |
| Interrupt mode firmware support, Report on change firmware support, People counting firmware support | Diagnostics. |

Counts are not corrected for resets or rollover. They are treated as cumulative
statistics only when **Counts are cumulative** is on.

*Battery* (percentage) needs a LoRaWAN device-status report from the device.

## Controls

Enabled by default (each is available only in the listed modes, and only when the
device or firmware supports it):

| Entity | Notes |
| --- | --- |
| Reporting interval | 1–16777215 s. |
| 5 V output duration | 0–65535 ms. Not reported back. |
| Random time offset | 0–255 s. Needs firmware 1.1.4 or newer. |
| Timeout alarm duration | 0–65535 s. MOD1. Available after **Request configuration** has reported the setting. |
| Timeout alarm repeat interval | 0–255 min. MOD1. |
| Calculation flag | 0–7. MOD2. |
| PA8 or single contact counter value | 0–16777215. MOD1 and MOD2. |
| PA4 counter value, PB15 counter value | 0–16777215. MOD2. |
| Event reporting | Switch. MOD1. |
| Cumulative counting | Switch. MOD1 and MOD2. |
| Time synchronization | Switch. Not reported back. |
| Input mode | Select between `cpl01` and `cpl03`. |
| Request device status, Request configuration | Buttons. |
| Clear all counters | Button. MOD1 and MOD2. |

### Actions

Both actions target a CPL03-LB device and are not reported back.

- `dragino_lorawan.cpl03lb_set_mod2_trigger`: sets the trigger of one MOD2 input
  (`channel` 1–3, `rising`, `delay_milliseconds` 0–65535). Needs MOD2 and
  firmware 1.1.3 or newer.
- `dragino_lorawan.cpl03lb_set_report_on_change`: enables or disables reporting
  on change with a threshold for each MOD2 input (`pa8_threshold`,
  `pa4_threshold`, `pb15_threshold`, 0–65535). Needs MOD2 and firmware 1.1.1 or
  newer.

History, writes in MOD4, listen-before-talk and radio settings are not available.
