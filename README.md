# Dragino LoRaWAN

<!-- ha-marketplace:exclude-start -->
[![Open in the Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=tomfrenzel&repository=home-assistant-dragino-lorawan&category=integration)
<!-- ha-marketplace:exclude-end -->

Connect Dragino sensors and I/O controllers to Home Assistant through LoRaWAN.
Requires **Home Assistant 2026.11 or newer** and a configured LoRaWAN connection
([ChirpStack](https://www.chirpstack.io/) or The Things Network / The Things Stack).

<!-- ha-marketplace:exclude-start -->
## Installation

Use the button above to open this repository in the Marketplace, install it and
restart Home Assistant.

To install manually, copy `custom_components/dragino_lorawan` into your
`config/custom_components` directory and restart.
<!-- ha-marketplace:exclude-end -->

## Setup

1. Add your device to the network server using its official Dragino profile from
   the network server's device catalog. Devices are matched by that profile; a
   custom profile is not recognized.
2. Make sure the LoRaWAN connection's API key can send downlinks. Without this,
   readings work but commands fail.
3. Go to **Settings > Devices & services** and configure the discovered **Dragino**
   integration, or add it with the button below.

[![Add Dragino LoRaWAN](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=dragino_lorawan)

A single entry covers every supported device on all your LoRaWAN connections.

## Supported devices

Each guide lists the entities, controls, defaults and limitations of that model.
TTN/TTS means The Things Network / The Things Stack.

| Device | Connections |
| --- | --- |
| [CPL03-LB](https://github.com/tomfrenzel/home-assistant-dragino-lorawan/blob/main/docs/devices/cpl03lb.md) | ChirpStack, TTN/TTS |
| [DDS45-LB](https://github.com/tomfrenzel/home-assistant-dragino-lorawan/blob/main/docs/devices/dds45lb.md) | ChirpStack, TTN/TTS |
| [LDDS75](https://github.com/tomfrenzel/home-assistant-dragino-lorawan/blob/main/docs/devices/ldds75.md) | ChirpStack, TTN/TTS |
| [LDS02](https://github.com/tomfrenzel/home-assistant-dragino-lorawan/blob/main/docs/devices/lds02.md) | ChirpStack, TTN/TTS |
| [LHT52](https://github.com/tomfrenzel/home-assistant-dragino-lorawan/blob/main/docs/devices/lht52.md) | TTN/TTS |
| [LHT65](https://github.com/tomfrenzel/home-assistant-dragino-lorawan/blob/main/docs/devices/lht65.md) | TTN/TTS |
| [LHT65N](https://github.com/tomfrenzel/home-assistant-dragino-lorawan/blob/main/docs/devices/lht65n.md) | ChirpStack |
| [LSE01](https://github.com/tomfrenzel/home-assistant-dragino-lorawan/blob/main/docs/devices/lse01.md) | TTN/TTS |
| [LT-22222-L](https://github.com/tomfrenzel/home-assistant-dragino-lorawan/blob/main/docs/devices/lt22222l.md) | ChirpStack, TTN/TTS |
| [LWL02](https://github.com/tomfrenzel/home-assistant-dragino-lorawan/blob/main/docs/devices/lwl02.md) | ChirpStack, TTN/TTS |

Decoding and commands are tested against vendor payload examples but have not
been validated on live hardware. Please report any problems.

## How it works

- **Readings** are *unknown* until the device reports them. Readings that do not
  apply to the device's current mode are *unavailable*.
- **Controls** (numbers, switches, selects, buttons and actions) send a downlink.
  Class A devices receive it only after their next uplink. A sent command is not
  confirmation that it was applied: controls show the value the device last
  reported, and settings a device never reports back stay *unknown*.
- **Command timeouts:** if the network server does not accept a command within
  30 seconds, the action fails. A command that timed out may still be delivered
  later. The LT-22222-L relay and digital-output switches wait up to 30 seconds
  for the device to acknowledge the command.
- **Diagnostics:** many diagnostic entities are disabled by default; enable them
  in the entity settings. This includes **Signal strength** (RSSI) and
  **Signal-to-noise ratio** (SNR), which every device has and which use the
  strongest gateway reception of the latest uplink.
- **Battery:** *Battery voltage* is a separate reading. The *Battery* percentage
  comes from LoRaWAN device-status reports (all models except the LT-22222-L). The
  LDS02 and LWL02 estimate it from the voltage (2.1 V is 0 %, 3.1 V is 100 %)
  until a report arrives.

## Support

Report bugs and request features in the
[issue tracker](https://github.com/tomfrenzel/home-assistant-dragino-lorawan/issues).
To contribute, see [CONTRIBUTING.md](https://github.com/tomfrenzel/home-assistant-dragino-lorawan/blob/main/.github/CONTRIBUTING.md).

Based on a proof of concept by [Balloob](https://github.com/balloob).
