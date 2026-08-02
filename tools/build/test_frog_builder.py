"""Focused tests for the FROG builder regression runner."""

import subprocess
import unittest
from unittest import mock

from tools.build import frog_builder


class RegressionRunnerTests(unittest.TestCase):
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
