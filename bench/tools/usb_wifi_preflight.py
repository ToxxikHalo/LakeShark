#!/usr/bin/env python3
"""Read-only USB Wi-Fi experiment build-resource inventory (no USB or RF I/O).

This reports the existing LakeShark profile and checked-in resource budgets.
It does not replace bench/size_gate.ps1 or bench/ramgate.py. Defaults are only
a projection; a generated sdkconfig is stronger evidence of a build's layout.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path

PROFILES = ("p4-nano-v3-dsi", "p4-wifi6-v3-desk", "p4-wifi6-v3-desk-duallr")
DEFAULT_ROOT = Path(__file__).resolve().parents[2]


def read_config(path: Path) -> dict[str, str]:
    result = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        match = re.fullmatch(r"(CONFIG_\w+)=(.*)", line.strip())
        if match:
            result[match[1]] = match[2].strip().strip('"')
        else:
            unset = re.fullmatch(r"# (CONFIG_\w+) is not set", line.strip())
            if unset:
                result[unset[1]] = "n"
    return result


def partition_bytes(value: str) -> int:
    value = value.strip()
    match = re.fullmatch(r"(\d+)([KM])", value, re.I)
    if match:
        return int(match[1]) * (1024 if match[2].upper() == "K" else 1024**2)
    return int(value, 16 if value.lower().startswith("0x") else 10)


def factory_slot(path: Path) -> int:
    rows = csv.reader(
        line for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    )
    apps = []
    for row in rows:
        if len(row) < 5:
            raise ValueError(f"Invalid partition row in {path}")
        name, typ, subtype, _, size = (part.strip() for part in row[:5])
        if typ.lower() == "app":
            apps.append((name, subtype.lower(), partition_bytes(size)))
    if len(apps) != 1 or apps[0][1] != "factory":
        raise ValueError(
            "Preflight is limited to single factory app tables. "
            "Use LakeShark's size_gate.ps1 for OTA/other layouts."
        )
    if apps[0][2] <= 0:
        raise ValueError("Factory slot must be positive")
    return apps[0][2]


def inspect(root: Path, name: str, build_dir: Path | None = None) -> dict:
    profiles = json.loads((root / "bench/configs.json").read_text(encoding="utf-8"))
    config = next((c for c in profiles["configs"] if c["name"] == name), None)
    if config is None:
        raise ValueError(f"No checked-in profile named {name}")
    build_dir = build_dir if build_dir is not None else root / config["dir"]
    generated = build_dir / "sdkconfig"
    if generated.is_file():
        settings = read_config(generated)
        source = "generated sdkconfig"
        sources = [str(generated)]
    else:
        settings = {}
        sources = config["defaults"].split(";")
        for source_path in sources:
            settings.update(read_config(root / source_path))
        source = "ordered defaults (projection, not built)"
    filename = (
        settings.get("CONFIG_PARTITION_TABLE_FILENAME")
        or settings.get("CONFIG_PARTITION_TABLE_CUSTOM_FILENAME")
    )
    if not filename:
        raise ValueError("No partition table declared; refusing to guess")
    table = root / filename
    slot = factory_slot(table)

    baselines = json.loads(
        (root / "bench/ram-baseline.json").read_text(encoding="utf-8")
    )
    static = baselines.get(name)
    budget = config.get("ram_budget_kb")
    growth = config.get("ram_growth_kb")
    image = build_dir / "lakeshark.bin"
    image_bytes = image.stat().st_size if image.is_file() else None
    # A stale image next to absent sdkconfig cannot be assumed to match defaults.
    headroom = (
        slot - image_bytes if image_bytes is not None and generated.is_file()
        else None
    )
    return {
        "profile": name,
        "board": config.get("board"),
        "flash_mb": config.get("flash_mb"),
        "profile_idf_export": config.get("idf_export"),
        "configuration_source": source,
        "configuration_files": sources,
        "companion_c5_selected": settings.get("CONFIG_SLAVE_IDF_TARGET_ESP32C5") == "y",
        "partition_table": filename,
        "factory_app_slot_bytes": slot,
        "local_image_bytes": image_bytes,
        "projected_image_headroom_bytes": headroom,
        "static_dram_budget_bytes": None if budget is None else budget * 1024,
        "static_dram_growth_budget_bytes": None if growth is None else growth * 1024,
        "historic_static_dram_baseline": static,
        "notes": (
            "Historical baseline is not a live heap measurement. The actual build "
            "and device partition table must be checked with the upstream gates. "
            "Run-time DMA/heap and RF behavior are not tested."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--profile", choices=PROFILES, default=PROFILES[0])
    parser.add_argument("--build-dir", type=Path, help="optional explicit build directory")
    args = parser.parse_args()
    root = args.root.resolve()
    build = args.build_dir
    if build is not None and not build.is_absolute():
        build = root / build
    try:
        print(json.dumps(inspect(root, args.profile, build), indent=2))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"Preflight unavailable: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
