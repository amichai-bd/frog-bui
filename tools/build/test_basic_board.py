"""Hardware-free guard and symbol-format coverage for FPGA acceptance helpers."""
import subprocess
import sys
import unittest
from pathlib import Path
from tools.build.basic_experiment_board import read_symbols, require


class BasicBoardTests(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
