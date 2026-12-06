# Contributing

Run commands from the repository root. Home Assistant does not run natively on Windows;
use Linux or WSL.

## Development

Device models and payload decoding live in the
[`dragino-lorawan`](https://github.com/tomfrenzel/dragino-lorawan) library. Payload
and command changes belong there; this repository maps devices to Home Assistant
entities.

```sh
uv sync --group dev
uv run python script/check_release_versions.py
uv run python script/prepare_tests.py
uv run python script/sync_catalog_translations.py --check
uv run pytest
uv run ruff check .
uv run ruff format --check .
```

Runtime requirements in the integration manifest must match the development
dependency pins in `pyproject.toml`. When changing the library pin, use a published
release and regenerate `uv.lock` with `uv lock`.

Device catalogs live in `custom_components/dragino_lorawan/models`. They map typed
library getters and commands to entities and do not decode payloads. Document
device-specific entities, defaults, ranges and limitations in the matching
[device guide](../docs/devices); keep the [README](../README.md) to setup and shared
behavior.

Add missing English entity names with
`uv run python script/sync_catalog_translations.py`. It fills missing entries in
`strings.json` and all translation files without overwriting existing translations;
review and localize the new names. `--check` reports missing entries without
writing files.

## Tests

Tests use Home Assistant's official pytest helpers and an in-memory connection.
Add or update tests for the entities, commands and error cases you change.
Decoder-only tests belong in the `dragino-lorawan` library.

## Pull requests

CI runs the tests against the pinned Home Assistant revision and the current `dev`
branch, and validates the integration with hassfest. Use a Conventional Commit PR
title (`fix:`, `feat:`, `feat!:`, ...); PRs are squash-merged. Do not bump versions
manually.
