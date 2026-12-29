#!/usr/bin/env python3
"""Read-only evidence checker for the experimental USB Wi-Fi adapter.

Consumes text logs from LakeShark's existing USB host descriptor probe.
No serial/USB access, device commands, driver loading, or RF operation.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Iterable
from pathlib import Path

EXPECTED_VID = 0x0BDA
EXPECTED_PID = 0x0811
ANSI = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
ENUM = re.compile(
    r"(?:^|\s)usb_host:\s+addr\s+(\d{1,3}):\s+"
    r"([0-9a-f]{4}):([0-9a-f]{4})\s+class\s+(\d{1,3}),\s+"
    r"(high|full|low)\s+speed\s*$",
    re.IGNORECASE,
)
SPEEDS_MBPS = {"low": 1.5, "full": 12, "high": 480}


def summarize(lines: Iterable[str]) -> dict:
    count = 0
    matches = 0
    speeds = set()
    addresses = set()
    classes = set()
    for line in lines:
        match = ENUM.search(ANSI.sub("", line).strip())
        if not match:
            continue
        addr, vid, pid, cls, speed = match.groups()
        addr = int(addr)
        cls = int(cls)
        if not 1 <= addr <= 127 or not 0 <= cls <= 255:
            continue
        count += 1
        if (int(vid, 16), int(pid, 16)) != (EXPECTED_VID, EXPECTED_PID):
            continue
        matches += 1
        speeds.add(speed.lower())
        addresses.add(addr)
        classes.add(cls)
    return {
        "expected_id": f"{EXPECTED_VID:04x}:{EXPECTED_PID:04x}",
        "usb_descriptor_log_records": count,
        "matching_log_records": matches,
        "observed_usb_addresses": sorted(addresses),
        "observed_device_classes": sorted(classes),
        "observed_bus_speeds": [
            {"name": speed, "signaling_mbps": SPEEDS_MBPS[speed]}
            for speed in sorted(speeds, key=SPEEDS_MBPS.__getitem__)
        ],
        "status": "identity_observed" if matches else "no_matching_record",
        "scope": (
            "An identity record is not proof of driver support, RF operation, "
            "throughput, or a healthy hotplug cycle. Repeated log lines are not "
            "counted as independent attach cycles. An absent record is not "
            "conclusive evidence of absent hardware or an enumeration failure."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", help="saved text log, or - for stdin")
    args = parser.parse_args()
    try:
        if args.log == "-":
            result = summarize(sys.stdin)
        else:
            # Handle the common UTF-8 and Windows UTF-16 BOM encodings without
            # storing or transmitting any captured text.
            path = Path(args.log)
            with path.open("rb") as raw:
                bom = raw.read(2)
            encoding = "utf-16" if bom in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig"
            with path.open("r", encoding=encoding, errors="replace") as f:
                result = summarize(f)
    except OSError as exc:
        print(f"Could not read log: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
