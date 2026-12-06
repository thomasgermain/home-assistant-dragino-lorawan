# LSE01

Soil moisture, temperature and conductivity sensor. Works with TTN/TTS. For
setup and general behavior, see the [README](../../README.md).

## Work modes

The sensor reports either calibrated values (**calibrated** mode) or raw
readings (**raw** mode). Entities for the other mode are unavailable.

## Entities

Enabled by default:

| Entity | Notes |
| --- | --- |
| Soil moisture (%), Soil temperature, Soil conductivity (µS/cm) | Calibrated mode. |
| Soil dielectric constant | Raw mode. |
| Battery voltage | |
| Reported work mode | |
| Interrupt | Event fired when an uplink was triggered by the interrupt pin. |

Disabled by default:

| Entity | Notes |
| --- | --- |
| Raw soil moisture, Raw soil conductivity | Raw mode. |
| External temperature | |
| Interrupt flags, Sensor detected flag, Supports raw mode | Diagnostics. |

## Controls

| Entity | Notes |
| --- | --- |
| Work mode | Select between calibrated and raw. Available once the firmware is known to be 1.2.1 or newer. The selection updates when the device reports the new mode. |
| Reporting interval | 1–16777215 s. |
| Confirmed uplinks | Switch. |
