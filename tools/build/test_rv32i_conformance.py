import unittest
from pathlib import Path

from tools.build import frog_builder, rv32i_conformance


REPO_ROOT = Path(__file__).resolve().parents[2]


class Rv32iConformanceSuiteTest(unittest.TestCase):
    def test_committed_suite_is_complete_and_unique(self):
        suite = rv32i_conformance.load_suite(REPO_ROOT)
        self.assertEqual(len(suite["tests"]), 11)
        self.assertEqual(len({test["id"] for test in suite["tests"]}), 11)
        self.assertEqual(
            [len(rv32i_conformance.select_tests(suite, level)) for level in rv32i_conformance.LEVELS],
            [6, 3, 2],
        )

    def test_manifest_inherits_shared_defaults(self):
        suite = rv32i_conformance.load_suite(REPO_ROOT)
        test = rv32i_conformance.select_tests(suite, "level0", "reset-start")[0]
        manifest = rv32i_conformance.manifest_for(test, suite["shared"])
        self.assertEqual(manifest["selector"], "rv32i-conformance-reset-start")
        self.assertEqual(manifest["architecture"], "rv32i_zicsr_zifencei")
        self.assertEqual(manifest["sources"][0], test["source"])
        self.assertEqual(manifest["expected_signature"]["value"], "0x13400001")

    def test_descriptor_cannot_duplicate_toolchain_defaults(self):
        suite = rv32i_conformance.load_suite(REPO_ROOT)
        test = dict(suite["tests"][0])
        test.pop("descriptor")
        test["architecture"] = "rv32i"
        with self.assertRaisesRegex(ValueError, "duplicates shared defaults"):
            rv32i_conformance.validate_test_descriptor(
                REPO_ROOT, "synthetic/test.json", test
            )

    def test_descriptor_rejects_borrowed_program_source(self):
        suite = rv32i_conformance.load_suite(REPO_ROOT)
        test = dict(suite["tests"][0])
        test.pop("descriptor")
        test["source"] = suite["tests"][1]["source"]
        with self.assertRaisesRegex(ValueError, "self-contained program"):
            rv32i_conformance.validate_test_descriptor(
                REPO_ROOT, "src/dv/rv_cpu/tests/rv32i_conformance/reset-start/test.json", test
            )

    def test_shared_defaults_reject_incomplete_artifact_contract(self):
        suite = rv32i_conformance.load_suite(REPO_ROOT)
        shared = dict(suite["shared"])
        shared["artifact_suffixes"] = {}
        with self.assertRaisesRegex(ValueError, "complete software-image contract"):
            rv32i_conformance.validate_shared_defaults(REPO_ROOT, shared)

    def test_shared_defaults_reject_wrong_field_type(self):
        suite = rv32i_conformance.load_suite(REPO_ROOT)
        shared = dict(suite["shared"])
        shared["memory_regions"] = []
        with self.assertRaisesRegex(ValueError, "memory_regions"):
            rv32i_conformance.validate_shared_defaults(REPO_ROOT, shared)


    def test_builder_dry_run_expands_all_programs_without_writes(self):
        report = frog_builder.run_rv32i_conformance(
            level="all", dry_run=True
        )
        self.assertTrue(report["ok"], report["reason"])
        self.assertEqual(report["result"], "planned")
        self.assertEqual(len(report["tests"]), 11)
        self.assertEqual(report["written"], [])

    def test_human_output_is_a_concise_planned_summary(self):
        report = frog_builder.run_rv32i_conformance(
            level="level2", dry_run=True, toolchain_backend="wsl"
        )
        rendered = frog_builder._render_rv32i_conformance_text(report)
        self.assertIn("RV32I conformance summary:", rendered)
        self.assertIn("toolchain backend: wsl", rendered)
        self.assertIn("RESULT: PLANNED", rendered)
        self.assertNotIn("RESULT: PASS", rendered)
        self.assertFalse(rendered.lstrip().startswith("{"))

    def test_builder_target_taxonomy_registers_conformance(self):
        target = next(
            target for target in frog_builder.TARGETS
            if target.name == "rv32i_conformance"
        )

        self.assertEqual(target.family, "simulation")
        self.assertEqual(target.runner, "self-hosted")
        self.assertEqual(target.status, "implemented")

if __name__ == "__main__":
    unittest.main()
