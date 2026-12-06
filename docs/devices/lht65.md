# LHT65

Temperature and humidity sensor with an optional external sensor. Works with
TTN/TTS. For setup and general behavior, see the [README](../../README.md). The
LHT65N is a separate model with [its own guide](lht65n.md).

## External sensor modes

The external sensor connector works in one of several modes, which determines
the available readings. Entities for modes the device is not currently in are
unavailable. The device reports its current mode in **Reported external sensor
mode**.

## Entities

Enabled by default:

| Entity | Notes |
| --- | --- |
| Temperature, Humidity | Built-in sensor. |
| External temperature | DS18B20 modes. |
| Battery voltage | |
| Reported external sensor mode | Diagnostic. |
| External sensor disconnected | Problem indicator. |

Disabled by default:

| Entity | Notes |
| --- | --- |
| Illuminance | Illuminance mode. |
| External voltage | ADC mode. |
| External count | Counting modes. |
| External input, External interrupt | Interrupt mode. |
| Device time seconds, Time synchronization succeeded, Time synchronization requested | DS18B20-with-timestamp mode. |
| Reported battery status, Supports external modes, Supports extended external modes | Diagnostics. |

## Controls

| Entity | Notes |
| --- | --- |
| Reporting interval | 1–16777215 s. Dragino recommends more than 5 minutes. |

Disabled by default:

| Entity | Notes |
| --- | --- |
| External sensor mode | Select: `ds18b20`, `illuminance`, `ds18b20_timestamp`, `interrupt_both_edges`, `interrupt_falling`, `interrupt_rising`, `count_falling`, `count_rising`. The current selection is shown only for `ds18b20`, `illuminance` and `ds18b20_timestamp`; the interrupt and count options are not reported back. |
| Set ADC mode power duration | 0–65535 ms. Switches the sensor to ADC mode with this power-on duration. Needs firmware with external mode support. |
| Set external count | 0–65535. Only available while the device is in counting mode 7. |
