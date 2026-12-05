[![Open in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=tomfrenzel&repository=home-assistant-dragino-lorawan&category=integration)

# Dragino LoRaWAN

Connect Dragino sensors and I/O controllers to Home Assistant through LoRaWAN.
Requires **Home Assistant 2026.11.0b0 or newer**.

## Installation

1. Download the integration using the HACS link above and restart Home Assistant.
2. Configure a supported LoRaWAN connection (see the device table below).
3. Register your device on the network server using its official catalog profile.
4. Open **Settings > Devices & services** and configure the discovered **Dragino**
   integration, or select it under **Add integration**.

For manual installation, copy `custom_components/dragino_lorawan` into your
Home Assistant `config/custom_components` directory and restart.

One integration entry handles supported devices across all configured LoRaWAN
connections. Devices are matched by catalog identity; renaming a custom profile
to a supported model does not make it discoverable. The connection's API key
needs downlink write permission to send commands.

## Supported devices

Each guide lists measurements, configuration controls, actions, defaults and
firmware/mode limitations. TTN/TTS means The Things Network / The Things Stack.

| Device guide | Connections |
| --- | --- |
| [CPL03-LB](docs/devices/cpl03lb.md) | ChirpStack, TTN/TTS |
| [LDDS75](docs/devices/ldds75.md) | ChirpStack, TTN/TTS |
| [LDS02](docs/devices/lds02.md) | ChirpStack, TTN/TTS |
| [LHT52](docs/devices/lht52.md) | TTN/TTS |
| [LHT65](docs/devices/lht65.md) | TTN/TTS |
| [LHT65N](docs/devices/lht65n.md) | ChirpStack |
| [LSE01](docs/devices/lse01.md) | TTN/TTS |
| [LT-22222-L](docs/devices/lt22222l.md) | ChirpStack, TTN/TTS |
| [LWL02](docs/devices/lwl02.md) | ChirpStack, TTN/TTS |

## Readings and commands

- Readings stay **unknown** until reported. Mode-dependent readings become
  **unavailable** when the observed mode excludes them; their entity IDs remain
  stable. Controls requiring mode or firmware evidence are unavailable until
  their applicability is established.
- Configuration numbers, switches and selects show **reported state only**.
  Write-only settings stay unknown. `last_requested` persists unverified local
  intent across reloads/restarts; `readback` is `reported` or `write_only`, and
  `request_is_confirmation` is always `false`.
- Commands require explicit user or automation actions. Queue submission,
  transmission and acknowledgement do not confirm application. Queue waits are
  bounded to 30 seconds; ordinary relay/output commands wait up to 30 seconds for
  acknowledgement. A timeout does not remove a command already queued on the
  network server. Class A devices receive downlinks after a subsequent uplink.
- Optional probes and diagnostics may be disabled by default; enable them in
  entity settings as described in the device guide. Existing registry entries
  retain their enabled/disabled state.
- All models have disabled-by-default **Signal strength** (RSSI) and
  **Signal-to-noise ratio** (SNR) diagnostics, using the strongest gateway
  reception of the latest uplink when gateway metadata is available.
- Battery percentage uses LoRaWAN device-status reports when available. LDS02
  and LWL02 otherwise estimate it from voltage; other battery-powered models
  keep it unknown. Battery voltage is a separate reading.

## Development and support

See [CONTRIBUTING.md](.github/CONTRIBUTING.md) for development, tests and releases.
Device decoding and commands use the published
[`dragino-lorawan`](https://github.com/tomfrenzel/dragino-lorawan) library;
protocol vectors are tested, but these device catalogs have not been validated
on live hardware.

Originally a proof of concept by Balloob (@balloob), this integration is now
maintained by [tomfrenzel](https://github.com/tomfrenzel/home-assistant-dragino-lorawan).
Please submit issues and pull requests to this repository.
