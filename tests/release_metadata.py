"""Keep package versions and the published source build instructions in sync."""
from pathlib import Path
import tomllib
import xml.etree.ElementTree as ET

root = Path(__file__).resolve().parents[1]
with (root / "Cargo.toml").open("rb") as manifest:
    version = tomllib.load(manifest)["package"]["version"]

example = ET.parse(root / "examples/ros4d_examples/package.xml").findtext("version")
if example != version:
    raise SystemExit(f"ROS example version {example} differs from Cargo {version}")

for name in ("README.md", "README.ko.md", "docs/install.md"):
    if f"git clone --branch v{version} " not in (root / name).read_text():
        raise SystemExit(f"{name} must use the v{version} source tag")
for name in ("CHANGELOG.md", "docs/ko/CHANGELOG.md"):
    if f"## {version}" not in (root / name).read_text().splitlines():
        raise SystemExit(f"{name} needs an entry for {version}")
