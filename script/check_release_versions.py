"""Check release and dependency versions, without third-party dependencies."""

import json
from pathlib import Path
import tomllib

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    """Fail CI if release versions or runtime dependency pins disagree."""
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())
    lock = tomllib.loads((ROOT / "uv.lock").read_text())
    manifest = json.loads(
        (ROOT / "custom_components/dragino_lorawan/manifest.json").read_text()
    )
    packages = [
        package
        for package in lock["package"]
        if package["name"] == project["project"]["name"]
    ]
    if len(packages) != 1:
        raise SystemExit("Expected exactly one root project in uv.lock")
    versions = {
        ".release-please-manifest.json": json.loads(
            (ROOT / ".release-please-manifest.json").read_text()
        )["."],
        "integration manifest": manifest["version"],
        "pyproject.toml": project["project"]["version"],
        "uv.lock": packages[0]["version"],
    }
    if len(set(versions.values())) != 1:
        raise SystemExit(f"Release versions disagree: {versions}")
    for requirement in manifest["requirements"]:
        if requirement not in project["dependency-groups"]["dev"]:
            raise SystemExit(
                f"Runtime dependency {requirement!r} must match a dev dependency pin"
            )
    print(f"All release versions agree: {versions['pyproject.toml']}")


if __name__ == "__main__":
    main()
