"""Focused tests for CI statistics collection."""

import json
import tempfile
import unittest
from pathlib import Path

from tools.stats import ci_stats


class CiStatsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.repo = Path(self.temp.name)
        (self.repo / "cfg").mkdir()
        (self.repo / "workdir" / "input").mkdir(parents=True)
        self.config_path = self.repo / "cfg" / "stats.json"

    def tearDown(self):
        self.temp.cleanup()

    def _write_config(self, required=True):
        self.config_path.write_text(json.dumps({
            "schema": ci_stats.CONFIG_SCHEMA,
            "output_root": "workdir/stats",
            "retention_days": 14,
            "reports": [{
                "label": "level0", "category": "regression",
                "command": "frog-build -regression", "runner": "self-hosted",
                "required": required, "mode": "dry-run-contract",
                "input": "workdir/input/level0.json",
                "expected_outputs": ["workdir/input/level0.json"],
                "log_paths": ["workdir/regression/level0/*.log"],
                "failure_triage": "inspect log",
            }],
        }), encoding="utf-8")

    def test_collects_pass_and_planned_test_counts(self):
        self._write_config()
        (self.repo / "workdir/input/level0.json").write_text(json.dumps({
            "ok": True, "dry_run": True,
            "tests": [
                {"result": "planned", "ok": True},
                {"result": "planned", "ok": True},
            ],
        }), encoding="utf-8")
        report = ci_stats.collect(self.repo, self.config_path)
        self.assertTrue(report["ok"])
        self.assertEqual(report["summary"]["reports_passed"], 1)
        self.assertEqual(report["summary"]["tests_planned"], 2)
        self.assertEqual(report["categories"]["regression"]["passed"], 1)
        self.assertEqual(len(report["written"]), 2)
        saved = json.loads((self.repo / "workdir/stats/ci-stats.json").read_text())
        self.assertEqual(saved["written"], report["written"])
    def test_counts_contract_validation_separately_from_executed_pass(self):
        self._write_config()
        config = json.loads(self.config_path.read_text())
        config["reports"][0]["mode"] = "executed"
        self.config_path.write_text(json.dumps(config))
        (self.repo / "workdir/input/level0.json").write_text(json.dumps({
            "ok": True, "dry_run": False,
            "tests": [
                {"result": "pass", "ok": True},
                {"result": "validated", "ok": True},
            ],
        }), encoding="utf-8")
        report = ci_stats.collect(self.repo, self.config_path)
        self.assertTrue(report["ok"])
        self.assertEqual(report["summary"]["tests_total"], 2)
        self.assertEqual(report["summary"]["tests_passed"], 1)
        self.assertEqual(report["summary"]["tests_validated"], 1)
        self.assertEqual(report["reports"][0]["test_counts"]["validated"], 1)
        markdown = (self.repo / "workdir/stats/ci-stats.md").read_text()
        self.assertIn(
            "| Tests | Passed | Validated | Failed | Planned | Skipped |",
            markdown,
        )


    def test_required_missing_report_fails_and_still_writes_summary(self):
        self._write_config()
        report = ci_stats.collect(self.repo, self.config_path)
        self.assertFalse(report["ok"])
        self.assertEqual(report["summary"]["reports_missing"], 1)
        self.assertEqual(len(report["written"]), 2)
        markdown = (self.repo / "workdir/stats/ci-stats.md").read_text()
        self.assertIn("inspect log", markdown)

    def test_dry_run_needs_no_input_and_writes_nothing(self):
        self._write_config()
        report = ci_stats.collect(self.repo, self.config_path, dry_run=True)
        self.assertTrue(report["ok"])
        self.assertEqual(report["summary"]["reports_planned"], 1)
        self.assertEqual(report["written"], [])

    def test_executed_mode_rejects_dry_run_payload(self):
        self._write_config()
        config = json.loads(self.config_path.read_text())
        config["reports"][0]["mode"] = "executed"
        self.config_path.write_text(json.dumps(config))
        (self.repo / "workdir/input/level0.json").write_text(json.dumps({
            "ok": True, "dry_run": True,
        }))
        report = ci_stats.collect(self.repo, self.config_path)
        self.assertFalse(report["ok"])
        self.assertIn("cannot use a dry-run", report["reports"][0]["diagnostic"])

    def test_accepts_utf8_bom_from_powershell_report_capture(self):
        self._write_config()
        (self.repo / "workdir/input/level0.json").write_text(
            json.dumps({"ok": True, "dry_run": True}), encoding="utf-8-sig"
        )
        report = ci_stats.collect(self.repo, self.config_path)
        self.assertTrue(report["ok"])

    def test_required_skipped_report_cannot_pass(self):
        self._write_config()
        (self.repo / "workdir/input/level0.json").write_text(json.dumps({
            "ok": True, "dry_run": True, "result": "skipped",
        }))
        report = ci_stats.collect(self.repo, self.config_path)
        self.assertFalse(report["ok"])
        self.assertEqual(report["reports"][0]["status"], "skipped")

    def test_missing_expected_output_cannot_pass(self):
        self._write_config()
        config = json.loads(self.config_path.read_text())
        config["reports"][0]["expected_outputs"].append("workdir/missing.log")
        self.config_path.write_text(json.dumps(config))
        (self.repo / "workdir/input/level0.json").write_text(json.dumps({
            "ok": True, "dry_run": True,
        }))
        report = ci_stats.collect(self.repo, self.config_path)
        self.assertFalse(report["ok"])
        self.assertEqual(report["reports"][0]["status"], "missing-output")


if __name__ == "__main__":
    unittest.main()
