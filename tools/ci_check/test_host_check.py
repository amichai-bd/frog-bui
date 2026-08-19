"""Human and machine output contract tests for the host checker."""

import json
import unittest

from tools.ci_check import host_check


class HostCheckOutputTests(unittest.TestCase):
    def test_dry_run_is_planned_and_not_pass(self):
        text = host_check._render_dry_run("local", as_json=False)

        self.assertTrue(text.startswith(
            "FROG host check: planned only; nothing was executed\n"
            "RESULT: PLANNED\n"
        ))
        self.assertNotIn("RESULT: PASS", text)
        self.assertIn("DETAILS: NOT_APPLICABLE", text)

    def test_pass_and_fail_remain_distinct(self):
        base = {
            "tag": "local",
            "host": {"platform": "test-host"},
            "tools": [],
        }
        passed = host_check._render_text({**base, "ok": True})
        failed = host_check._render_text({
            **base,
            "ok": False,
            "tools": [{
                "name": "python", "requirement": "now",
                "status": "missing", "remediation": "install Python",
            }],
        })

        self.assertIn("RESULT: PASS", passed)
        self.assertNotIn("RESULT: FAIL", passed)
        self.assertIn("RESULT: FAIL", failed)
        self.assertNotIn("RESULT: PASS", failed)

    def test_json_dry_run_keeps_existing_machine_shape(self):
        report = json.loads(host_check._render_dry_run("ci", as_json=True))

        self.assertEqual(set(report), {"tag", "dry_run", "planned"})
        self.assertEqual(report["tag"], "ci")
        self.assertTrue(report["dry_run"])
        self.assertNotIn("human_summary", report)


if __name__ == "__main__":
    unittest.main()
