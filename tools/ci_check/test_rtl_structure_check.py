from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

from tools.ci_check import rtl_structure_check


REPO_ROOT = Path(__file__).resolve().parents[2]
FIXTURE_ROOT = Path(__file__).resolve().parent / "fixtures" / "rtl_structure"


class RtlStructureCheckerTests(unittest.TestCase):
    def test_positive_fixture_has_no_diagnostics(self) -> None:
        report = rtl_structure_check.run_check(
            REPO_ROOT,
            [str(FIXTURE_ROOT / "positive")],
            check_ledger=False,
        )
        self.assertTrue(report["ok"], report["diagnostics"])
        self.assertEqual(report["summary"]["modules"], 2)
        self.assertEqual(report["summary"]["packages"], 1)

    def test_negative_fixtures_cover_every_rule(self) -> None:
        report = rtl_structure_check.run_check(
            REPO_ROOT,
            [str(FIXTURE_ROOT / "negative")],
            check_ledger=False,
        )
        rules = {item["rule"] for item in report["diagnostics"]}
        self.assertTrue(
            {"RTL001", "RTL002", "RTL003", "RTL004", "RTL005", "RTL006",
             "RTL007", "RTL008", "RTL010", "RTL011"}.issubset(rules),
            report["diagnostics"],
        )
        for item in report["diagnostics"]:
            self.assertGreaterEqual(item["line"], 1)
            self.assertTrue(item["path"])
            self.assertTrue(item["remediation"])

    def test_ledger_rule_is_independently_executable(self) -> None:
        report = rtl_structure_check.run_check(
            REPO_ROOT,
            [str(FIXTURE_ROOT / "positive")],
            check_ledger=True,
        )
        self.assertIn("RTL009", {item["rule"] for item in report["diagnostics"]})

    def test_json_cli_is_stable_and_actionable(self) -> None:
        command = [
            sys.executable,
            str(Path(rtl_structure_check.__file__)),
            "--repo-root",
            str(REPO_ROOT),
            "--source-root",
            str(FIXTURE_ROOT / "positive"),
            "--skip-ledger",
            "--json",
        ]
        completed = subprocess.run(command, text=True, capture_output=True, check=False)
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        report = json.loads(completed.stdout)
        self.assertEqual(report["schema"], rtl_structure_check.SCHEMA)
        self.assertEqual(report["target"], "rtl_structure_check")
        self.assertTrue(report["ok"])
        self.assertIn("inventory", report)


if __name__ == "__main__":
    unittest.main()
