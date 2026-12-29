"""Host-only tests for the USB Wi-Fi resource inventory."""
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "tools/usb_wifi_preflight.py"
spec = importlib.util.spec_from_file_location("usb_wifi_preflight", SCRIPT)
preflight = importlib.util.module_from_spec(spec)
spec.loader.exec_module(preflight)


class PreflightTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.write("bench/configs.json", json.dumps({"configs": [{
            "name": "p4-nano-v3-dsi", "dir": "build", "board": "test",
            "defaults": "first.defaults;last.defaults", "ram_budget_kb": 250,
            "ram_growth_kb": 6,
        }]}))
        self.write("bench/ram-baseline.json", '{"p4-nano-v3-dsi":{"dram":200652}}')
        self.write("first.defaults", 'CONFIG_PARTITION_TABLE_CUSTOM_FILENAME="old.csv"\n')
        self.write("last.defaults", 'CONFIG_PARTITION_TABLE_CUSTOM_FILENAME="new.csv"\n'
                   'CONFIG_SLAVE_IDF_TARGET_ESP32C5=y\n')
        self.write("new.csv", "# Name, Type, SubType, Offset, Size\n"
                   "factory, app, factory, ,9M\n")
        self.write("old.csv", "factory,app,factory,,0xA00000\n")

    def write(self, name, contents):
        dest = self.root / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(contents, encoding="utf-8")

    def test_units(self):
        self.assertEqual(preflight.partition_bytes("9M"), 9 * 1024**2)
        self.assertEqual(preflight.partition_bytes("16k"), 16384)
        self.assertEqual(preflight.partition_bytes("0xA00000"), 10 * 1024**2)

    def test_defaults_projection(self):
        result = preflight.inspect(self.root, "p4-nano-v3-dsi")
        self.assertEqual(result["factory_app_slot_bytes"], 9 * 1024**2)
        self.assertTrue(result["companion_c5_selected"])
        self.assertEqual(result["static_dram_growth_budget_bytes"], 6144)
        self.assertIsNone(result["projected_image_headroom_bytes"])
        self.assertIn("projection", result["configuration_source"])

    def test_actual_build_uses_generated_config(self):
        self.write("build/sdkconfig", 'CONFIG_PARTITION_TABLE_FILENAME="old.csv"\n')
        self.write("build/lakeshark.bin", "ABCD")
        result = preflight.inspect(self.root, "p4-nano-v3-dsi")
        self.assertEqual(result["factory_app_slot_bytes"], 10 * 1024**2)
        self.assertEqual(result["local_image_bytes"], 4)
        self.assertEqual(result["projected_image_headroom_bytes"], 10 * 1024**2 - 4)

    def test_stale_binary_has_no_headroom_claim(self):
        self.write("build/lakeshark.bin", "ABCD")
        result = preflight.inspect(self.root, "p4-nano-v3-dsi")
        self.assertEqual(result["local_image_bytes"], 4)
        self.assertIsNone(result["projected_image_headroom_bytes"])

    def test_ota_rejected(self):
        self.write("new.csv", "ota_0,app,ota_0,,9M\nota_1,app,ota_1,,9M\n")
        with self.assertRaisesRegex(ValueError, "single factory"):
            preflight.inspect(self.root, "p4-nano-v3-dsi")

    def test_unknown_partition_rejected(self):
        self.write("first.defaults", "")
        self.write("last.defaults", "")
        with self.assertRaisesRegex(ValueError, "No partition table"):
            preflight.inspect(self.root, "p4-nano-v3-dsi")

    def test_missing_profile_rejected(self):
        with self.assertRaisesRegex(ValueError, "No checked-in profile"):
            preflight.inspect(self.root, "unknown")


if __name__ == "__main__":
    unittest.main()
