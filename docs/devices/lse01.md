# LSE01 Home Assistant entities

[Setup and shared behavior](../../README.md) |
[Library protocol reference (0.3.0)](https://github.com/tomfrenzel/dragino-lorawan/blob/0.3.0/docs/devices/lse01.md)

## Readings and defaults

Calibrated soil readings, dielectric constant, battery percentage/voltage,
reported work mode, configuration controls and interrupt events are enabled by
default. External DS18B20 temperature, raw soil moisture/conductivity and other
diagnostics are disabled. Mode-incompatible readings are unavailable.

Interrupt events fire for newly reported external-pin-triggered readings
(`AT+INTMOD`), not scheduled reports or retransmitted older readings.

## Public properties

| Library property | Home Assistant mapping and semantics |
| --- | --- |
| `soil_moisture`, `soil_temperature`, `soil_conductivity` | Existing calibrated-mode sensors, percent/Celsius/µS/cm. Accepted raw-mode reports clear these values; they are unavailable while raw mode is observed. |
| `external_temperature`, `battery_voltage` | Existing Celsius/volt sensors, valid in both modes. Voltage is not a battery percentage. |
| `interrupt`, `interrupt_at` | Existing interrupt event; packet occurrence, not electrical state or interrupt configuration. |
| `work_mode` | Diagnostic `reported_work_mode` sensor remains visible even if mode writing is unavailable; configuration `work_mode` select uses the same authoritative live readback. Values are `calibrated` (MOD0) or `raw` (MOD1). |
| `interrupt_flags` | Diagnostic low-nibble integer sensor; nonzero yields the existing interrupt event. |
| `sensor_flag` | Diagnostic sensor-detected-flag binary sensor from bit 4; unknown stays unknown. No inference of individual probe connectivity. |
| `supports_raw_mode` | Diagnostic binary firmware capability: recognized >=1.2.1 true, older false, missing/unrecognized unknown. Does not suppress valid live raw readings. |
| `soil_dielectric_constant` | Raw-mode measurement sensor, dimensionless value already divided by 10 by the library. |
| `raw_soil_moisture` | Diagnostic raw-mode AD measurement, no percentage conversion or unit invented. |
| `raw_soil_conductivity` | Diagnostic raw-mode measurement, no µS/cm conversion invented. |

Accepted calibrated-mode reports clear raw-only readings, which are then
unavailable; with no observed mode they remain unknown. Historical frames do
not update live state. Inherited RSSI/SNR and LoRaWAN status diagnostics use shared
integration entities. Lifecycle, descriptor, raw dictionaries and transport
callbacks are library infrastructure, not additional model controls.

## Commands

All commands use library FPort 2 unconfirmed downlink submission.

| Public command | Entity | Contract |
| --- | --- | --- |
| `async_set_reporting_interval(seconds)` | Configuration number `reporting_interval` | Integer seconds, 1..16777215, step 1; `01` + uint24 big-endian. Write-only, all modes; no stated firmware minimum. Maximum is wire width, not a hardware-validated operating limit. |
| `async_set_confirmed_uplinks(enabled)` | Configuration switch `confirmed_uplinks` | Boolean; `05 00 00 00`/`05 00 00 01`; write-only, all modes, no stated firmware minimum. Controls future uplinks, not this command's confirmation. |
| `async_set_work_mode(mode)` | Configuration select `work_mode` | Explicit `calibrated` -> 0 (`0A 00`), `raw` -> 1 (`0A 01`). Available only when `supports_raw_mode is True`; firmware >=1.2.1 required by the library. |

Interval native value and confirmation-switch is-on remain unknown after
submission. The mode select retains its previous **reported** option until a
matching live report arrives. Framework `last_requested`, `readback` and
`request_is_confirmation=false` attributes distinguish local requests from state.
No ACK or queue result establishes application; library errors are authoritative.

The library blocks repeated mode writes until a fresh matching live FPort 2
report received after submission releases its guard. Old-mode, stale, malformed
and other-port reports do not confirm the change. Uncertain submission and
cancellation keep the local guard. HA does not inspect private guard state,
automatically retry/reset, persist the guard across device recreation, or treat
restored `last_requested` as device confirmation. There is no additional public
mode-dependent command needing HA orchestration.

## Not supported

No complete LSE01 diagnostic/status or firmware layout is decoded; capability and
mode writing normally remain unknown/unavailable without trusted firmware metadata.
Live raw mode is not evidence to fabricate a firmware version.
INTMOD has no established safe argument layout/range. No history/datalog,
clock, reboot, reset, radio/region configuration, credentials, BLE/UART, OTA or
flashing application API is provided. No raw opcode control is added.
