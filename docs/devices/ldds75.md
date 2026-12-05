# LDDS75 Home Assistant entities

[Setup and shared behavior](../../README.md) |
[Library protocol reference (0.3.0)](https://github.com/tomfrenzel/dragino-lorawan/blob/0.3.0/docs/devices/ldds75.md)

## Readings and defaults

Distance, battery percentage/voltage, ultrasonic-probe connectivity, reporting
interval and interrupt events are enabled by default. External DS18B20
temperature and the extended-payload capability diagnostic are disabled.
Distance values of 20 mm or less, including the missing-sensor value 0, remain
unknown. Probe connectivity is supplied by the extended payload introduced in
firmware 1.1.4.

Interrupt events fire for newly reported external-pin-triggered readings
(`AT+INTMOD`), not scheduled reports or retransmitted older readings.

## Public properties

| Library property/API | Home Assistant mapping and semantics |
| --- | --- |
| `distance` | Distance sensor, millimetres. Invalid echoes remain unknown, not zero. |
| `battery_voltage` | Existing voltage sensor, volts; not a computed battery percentage. |
| `temperature` | Existing external-temperature sensor, Celsius; no invented disconnected-probe sentinel. |
| `sensor_detected` | Existing diagnostic ultrasonic-probe binary sensor; unknown is not false. |
| `interrupt`, `interrupt_at` | Existing interrupt event; packet-trigger occurrence, not interrupt enablement or electrical state. |
| `supports_extended_payload` | Diagnostic binary sensor. Recognized firmware >= 1.1.4 gives true; older gives false; missing/unrecognized metadata stays unknown. An eight-byte live report does not establish firmware or DS18B20 hardware capability. |
| `value_received_at(name)` | Library field-freshness API, not a separate entity. Reports merge by receive time; missing fields in short reports are preserved. |

Inherited RSSI/SNR and LoRaWAN status diagnostics use shared integration entities.
Lifecycle, descriptor, raw value/metadata dictionaries and transport callbacks are
library infrastructure, not additional model controls.

## Commands

| Public command | Entity | Contract |
| --- | --- | --- |
| `async_set_reporting_interval(seconds)` | Configuration number `reporting_interval` | Integer seconds, 1..16777215, step 1; FPort 2, `01` + uint24 big-endian. No minimum firmware established. Write-only; the wire-width maximum is not a hardware-validated operating limit. |

The interval's native value stays unknown after submission. Framework attributes
`last_requested`, `readback=write_only` and `request_is_confirmation=false`
separate a local request from device state. A queued command, transmission or ACK
does not prove application. Library validation and transport errors are authoritative.

## Not supported

No LDDS75 configuration/status layout, firmware diagnostic reply, history,
clock or synchronization API is established. The capability therefore normally
remains unknown; the integration does not fabricate firmware metadata.
Interrupt mode, confirmed-uplink configuration, generic status requests, reboot,
factory reset, radio/region settings, credentials, debug, power-IC changes,
BLE/UART and flashing have no safe ordinary application API here.
No raw opcode control or HA orchestration workaround is provided.
