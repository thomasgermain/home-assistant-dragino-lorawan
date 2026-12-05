"""Generate missing entity names from the typed device catalogs."""

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from custom_components.dragino_lorawan.catalog import CATALOGS  # noqa: E402
from custom_components.dragino_lorawan.model_entities import (  # noqa: E402
    ActionSpec,
    BinarySpec,
    ButtonSpec,
    EventSpec,
    NumberSpec,
    OutputSpec,
    SelectSpec,
    SensorSpec,
    SwitchSpec,
)


def main() -> None:
    """Preserve existing translations and add explicit catalog names."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    component = ROOT / "custom_components" / "dragino_lorawan"
    paths = [
        component / "strings.json",
        *sorted((component / "translations").glob("*.json")),
    ]
    platforms = (
        (SensorSpec, "sensor"),
        (BinarySpec, "binary_sensor"),
        (NumberSpec, "number"),
        (SwitchSpec, "switch"),
        (SelectSpec, "select"),
        (ButtonSpec, "button"),
        (OutputSpec, "switch"),
        (EventSpec, "event"),
    )
    stale: list[str] = []
    for path in paths:
        data = json.loads(path.read_text(encoding="utf-8"))
        changed = False
        for catalog in CATALOGS:
            for spec in catalog.SPECS:
                if isinstance(spec, ActionSpec):
                    continue
                platform = next(
                    name for kind, name in platforms if isinstance(spec, kind)
                )
                entries = data.setdefault("entity", {}).setdefault(platform, {})
                key = spec.translation_key or spec.key
                if key not in entries:
                    if not isinstance(spec.name, str):
                        raise ValueError(f"Missing English name for {platform}.{key}")
                    entries[key] = {"name": spec.name}
                    changed = True
        mode = data["entity"]["sensor"]["cpl03lb_work_mode"]["state"]
        if "people" not in mode:
            mode["people"] = "Directional people counters"
            changed = True
        if changed:
            stale.append(str(path.relative_to(ROOT)))
            if not args.check:
                path.write_text(
                    json.dumps(data, ensure_ascii=True, indent=2) + "\n",
                    encoding="utf-8",
                )
    if args.check and stale:
        raise SystemExit("Missing catalog translations: " + ", ".join(stale))


if __name__ == "__main__":
    main()
