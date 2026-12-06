# LHT65N

Temperature and humidity sensor with an optional external sensor. Works with
ChirpStack. For setup and general behavior, see the [README](../../README.md).
The original LHT65 is a separate model with [its own guide](lht65.md).

## External sensor types

The external sensor connector works in one of several modes, which determines
the available readings. Entities for modes the device is not currently in are
unavailable. The device reports its current mode in **External sensor type**.

## Entities

Enabled by default:

| Entity | Notes |
| --- | --- |
| Temperature, Humidity | Built-in sensor. |
| External temperature | DS18B20, TMP117 and SHT31 modes. |
| External sensor disconnected | Problem indicator for the same modes. |
| Battery voltage, Firmware version | |
| External sensor type | Diagnostic. |

Disabled by default:

| Entity | Notes |
| --- | --- |
| External humidity | SHT31 mode. |
| Illuminance | Illuminance mode. |
| External voltage | ADC mode. |
| External count | Interrupt and counting modes. |
| External input, External interrupt | Interrupt mode. |
| Device time seconds, Time synchronization flag, Time synchronization requested | Timestamp modes. |
| DS18B20 sensor identifier, SHT31 sensor identifier, TMP117 sensor identifier | Probe identifiers. |
| Alarm mode, Alarm sample interval, Alarm low temperature, Alarm high temperature, Alarm fluctuation | Alarm settings stored on the device. Fill in after pressing **Request alarm configuration**. |
| Reported battery status, External status flags, Sensor model identifier, Frequency band identifier, Sub-band identifier, Supports external modes, Supports alarm configuration, Supports additional probe identifiers | Diagnostics. |

## Controls

| Entity | Notes |
| --- | --- |
| Reporting interval | 1–16777215 s. |
| Request device status | Button. |
| Request alarm configuration | Button. Available when the firmware supports alarm configuration. |

Disabled by default:

| Entity | Notes |
| --- | --- |
| External sensor mode | Select: `ds18b20`, `tmp117`, `ds18b20_timestamp`, `interrupt_both_edges`, `interrupt_falling`, `interrupt_rising`, `count_falling`, `count_rising`. The current selection is shown only for `ds18b20`, `tmp117` and `ds18b20_timestamp`; the interrupt and count options are not reported back. |
| Set ADC mode power duration | 0–65535 ms. Switches the sensor to ADC mode with this power-on duration. |
| Set external count | 0–4294967295. Only available in counting mode on firmware with external mode support. |
| Time synchronization | Switch. |
| DS18B20 identifier reporting, SHT31 identifier reporting, TMP117 identifier reporting | Switches that include the probe identifier in reports. Available only in the matching sensor mode, and for SHT31 and TMP117 only on firmware that supports additional probe identifiers. |

Alarm settings cannot be changed from Home Assistant.
