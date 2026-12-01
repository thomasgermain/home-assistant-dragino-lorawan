"""Check that every integration version agrees, without third-party dependencies."""

import json
from pathlib import Path
import tomllib

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    """Fail CI if a release leaves any local version copy behind."""
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())
    lock = tomllib.loads((ROOT / "uv.lock").read_text())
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
        "integration manifest": json.loads(
            (ROOT / "custom_components/dragino_lorawan/manifest.json").read_text()
        )["version"],
        "pyproject.toml": project["project"]["version"],
        "uv.lock": packages[0]["version"],
    }
    if len(set(versions.values())) != 1:
        raise SystemExit(f"Release versions disagree: {versions}")
    print(f"All release versions agree: {versions['pyproject.toml']}")


if __name__ == "__main__":
    main()
