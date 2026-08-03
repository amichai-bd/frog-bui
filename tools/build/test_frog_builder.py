"""Focused tests for the FROG builder regression runner."""

import subprocess
import unittest
from unittest import mock

from tools.build import frog_builder


class RegressionRunnerTests(unittest.TestCase):
    def test_uart_debug_smoke_dry_run_is_planned_not_executed(self):
        report = frog_builder.run_uart_debug_smoke(dry_run=True)

        self.assertTrue(report["ok"])
        self.assertEqual(report["result"], "planned")
        self.assertEqual(report["simulator"], "not-run")
        self.assertIn("simulation did not run", report["reason"])

    def test_uart_debug_smoke_is_registered_for_regression(self):
        manifest = frog_builder._load_regression_manifest()
        tests = frog_builder._regression_tests_for_level(manifest, "level0")
        uart = [test for test in tests if test["label"] == "uart-debug-smoke"]

        self.assertEqual(len(uart), 1)
        self.assertEqual(uart[0]["builder_action"], "-uart_debug_smoke")

    def test_mmio_smoke_dry_run_is_planned_not_executed(self):
        report = frog_builder.run_mmio_smoke(dry_run=True)

        self.assertTrue(report["ok"])
        self.assertEqual(report["result"], "planned")
        self.assertEqual(report["simulator"], "not-run")
        self.assertIn("simulation did not run", report["reason"])

    def test_mmio_smoke_is_registered_for_regression(self):
        manifest = frog_builder._load_regression_manifest()
        tests = frog_builder._regression_tests_for_level(manifest, "level0")
        mmio = [test for test in tests if test["label"] == "mmio-register-smoke"]

        self.assertEqual(len(mmio), 1)
        self.assertEqual(mmio[0]["builder_action"], "-mmio_smoke")

    def test_c_smoke_calls_mmio_api_exercise(self):
        source = (
            frog_builder.REPO_ROOT / "src" / "sw" / "runtime" / "c_smoke.c"
        ).read_text(encoding="utf-8")
        manifest = (
            frog_builder.REPO_ROOT
            / "src" / "sw" / "assets" / "software_images"
            / "c-smoke.manifest.json"
        ).read_text(encoding="utf-8")

        self.assertIn("frog_mmio_api_smoke();", source)
        self.assertIn('"src/sw/runtime/mmio_api_smoke.c"', manifest)

    def test_timeout_diagnostic_uses_configured_timeout(self):
        configured_timeout = 17
        with mock.patch.object(
            frog_builder.subprocess,
            "run",
            side_effect=subprocess.TimeoutExpired(
                cmd=["simulator"], timeout=configured_timeout
            ),
        ):
            result = frog_builder._run_command(
                ["simulator"], frog_builder.REPO_ROOT,
                timeout=configured_timeout,
            )

        self.assertFalse(result["ok"])
        self.assertTrue(result["timeout"])
        self.assertIsNone(result["returncode"])
        self.assertEqual(
            result["output"],
            "command timed out after 17 seconds",
        )
        self.assertNotIn("30 seconds", result["output"])


if __name__ == "__main__":
    unittest.main()
