"""Hardware-free guard and symbol-format coverage for FPGA acceptance helpers."""
import subprocess
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from tools.build.basic_experiment_board import image_fingerprint, read_symbols, require


class BasicBoardTests(unittest.TestCase):
    def test_short_stress_duration_refused_before_hardware(self):
        script = Path(__file__).with_name("basic_stress_board.py")
        for seconds in ("1e-300", "0", "nan", "inf"):
            result = subprocess.run([sys.executable, "-O", str(script), "--port", "NONE",
                                     "--seconds", seconds], capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 2)
            self.assertIn("at least 5", result.stderr)

    def test_checks_survive_optimization(self):
        code = "from tools.build.basic_experiment_board import require; require(False, 'sentinel')"
        for flags in ([], ["-O"]):
            result = subprocess.run([sys.executable, *flags, "-c", code],
                                    capture_output=True, text=True, timeout=30)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("AssertionError: sentinel", result.stderr)
        require(True)

    def test_nm_and_objdump(self):
        class Symbols:
            def read_text(self):
                return "header\n10000004 B stress_metrics\n10000008 g O .bss 00000004 stress_command\n\n"
        self.assertEqual(read_symbols(Symbols()),
                         {"stress_metrics": 0x10000004, "stress_command": 0x10000008})

    def test_loaded_mif_hashes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = {"memory_outputs": {}, "artifacts": {}}
            for region in ("imem", "dmem", "vga_text", "vga_font"):
                path = root / (region + ".mif")
                path.write_bytes(region.encode())
                manifest["memory_outputs"][region] = str(path)
                manifest["artifacts"][region + "_mif"] = {
                    "path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
            path = root / "image.json"
            path.write_text(json.dumps(manifest))
            self.assertEqual(len(image_fingerprint(path)), 5)
            (root / "dmem.mif").write_bytes(b"changed BASIC source")
            with self.assertRaisesRegex(AssertionError, "MIF hash mismatch"):
                image_fingerprint(path)


if __name__ == "__main__":
    unittest.main()
