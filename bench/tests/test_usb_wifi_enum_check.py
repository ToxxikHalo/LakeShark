"""Synthetic USB descriptor log tests; no board/adapter required."""
from __future__ import annotations
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "tools/usb_wifi_enum_check.py"
spec = importlib.util.spec_from_file_location("usb_wifi_enum_check", SCRIPT)
enum_check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(enum_check)


class EnumTests(unittest.TestCase):
    def summary(self, *lines):
        return enum_check.summarize(lines)

    def test_expected_id(self):
        report = self.summary("I (12345) usb_host: addr 2: 0bda:0811 class 0, high speed")
        self.assertEqual(report["status"], "identity_observed")
        self.assertEqual(report["matching_log_records"], 1)
        self.assertEqual(report["observed_bus_speeds"], [{"name": "high", "signaling_mbps": 480}])

    def test_uppercase_color_and_full_speed(self):
        report = self.summary("\x1b[0;32mI (1) usb_host: addr 3: 0BDA:0811 class 255, full speed\x1b[0m")
        self.assertEqual(report["observed_device_classes"], [255])
        self.assertEqual(report["observed_usb_addresses"], [3])
        self.assertEqual(report["observed_bus_speeds"][0]["signaling_mbps"], 12)

    def test_unrelated_usb_devices(self):
        report = self.summary(
            "I (1) usb_host: addr 1: 0bda:2838 class 0, high speed",
            "I (2) usb_host: addr 2: 0bda:8153 class 0, high speed",
            "I (3) usb_host: addr 3: 1234:0811 class 0, full speed",
        )
        self.assertEqual(report["usb_descriptor_log_records"], 3)
        self.assertEqual(report["status"], "no_matching_record")

    def test_no_false_positive_from_other_log_tags(self):
        report = self.summary("I (1) unrelated: addr 2: 0bda:0811 class 0, high speed",
                              "0bda:0811", "USB device gone from the bus")
        self.assertEqual(report["usb_descriptor_log_records"], 0)

    def test_invalid_and_truncated_records(self):
        for line in (
            "usb_host: addr 0: 0bda:0811 class 0, high speed",
            "usb_host: addr 128: 0bda:0811 class 0, high speed",
            "usb_host: addr 2: 0bda:0811 class 256, high speed",
            "usb_host: addr 2: 0bda:0811 class 0, high",
            "usb_host: addr 2: 0bda:0811 class 0, high speed trailing text",
        ):
            with self.subTest(line=line):
                self.assertEqual(self.summary(line)["matching_log_records"], 0)

    def test_repeat_records_and_different_speeds(self):
        report = self.summary(
            "usb_host: addr 2: 0bda:0811 class 0, high speed",
            "usb_host: addr 2: 0bda:0811 class 0, high speed",
            "usb_host: addr 4: 0bda:0811 class 0, full speed",
        )
        self.assertEqual(report["matching_log_records"], 3)
        self.assertEqual(report["observed_usb_addresses"], [2, 4])
        self.assertEqual(len(report["observed_bus_speeds"]), 2)

    def test_windows_utf16_log(self):
        with tempfile.TemporaryDirectory() as directory:
            logfile = Path(directory) / "serial.log"
            logfile.write_text("I (1) usb_host: addr 4: 0bda:0811 class 0, high speed\n", encoding="utf-16")
            result = subprocess.run([sys.executable, str(SCRIPT), str(logfile)],
                                    capture_output=True, text=True, check=True)
            self.assertEqual(json.loads(result.stdout)["matching_log_records"], 1)

    def test_empty_log(self):
        self.assertEqual(self.summary()["status"], "no_matching_record")


if __name__ == "__main__":
    unittest.main()
