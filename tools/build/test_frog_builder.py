"""Focused tests for the FROG builder regression runner."""

import io
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools.build import frog_builder


class FriendlyBuilderCliTests(unittest.TestCase):
    def _resolve(self, *arguments):
        args = frog_builder._friendly_parser().parse_args(arguments)
        return frog_builder._resolve_friendly_command(args)

    def test_named_test_mappings(self):
        expected = {
            "uart-host-smoke": ["-uart_host_smoke"],
            "mmio-register-smoke": ["-mmio_smoke"],
            "ps2-keyboard-smoke": ["-ps2_smoke"],
            "vga-display-smoke": ["-vga_smoke"],
            "cpu-rv32i-smoke": ["-rv32i_smoke"],
            "cpu-rv32i-conformance": [
                "-rv32i_conformance", "-level", "all",
            ],
            "cpu-dv-compile": ["-dv_compile", "-simulator"],
            "c-smoke": ["-software_image_sim", "-selector", "c-smoke"],
            "mmio-basic": [
                "-software_image_sim", "-selector", "mmio-basic",
            ],
            "vga-pixel-smoke": [
                "-software_image_sim", "-selector", "vga-pixel-smoke",
            ],
            "console-demo": [
                "-software_image_sim", "-selector", "console-demo",
            ],
        }
        for selector, command in expected.items():
            with self.subTest(selector=selector):
                self.assertEqual(
                    self._resolve("-ip", "frog_cpu", "-test", selector),
                    command,
                )

    def test_frog_welcome_is_default_and_fpga_demo_remains_registered(self):
        self.assertEqual(frog_builder.quartus_flow.DEFAULT_SELECTOR, "frog-welcome")
        self.assertEqual(
            frog_builder._quartus_action_parser("-quartus_full_compile")
            .parse_args([]).selector,
            "frog-welcome",
        )
        self.assertEqual(
            frog_builder._safe_program_action_parser("-safe_program")
            .parse_args([]).selector,
            "frog-welcome",
        )
        self.assertIn("frog-welcome", frog_builder.SOFTWARE_IMAGE_SELECTORS)
        self.assertIn("fpga-demo", frog_builder.SOFTWARE_IMAGE_SELECTORS)

    def test_regression_lint_and_stats_mappings(self):
        self.assertEqual(
            self._resolve("-ip", "frog_cpu", "-regress", "level1",
                          "-label", "mmio-basic-soc-software"),
            ["-regression", "-level", "level1", "-label",
             "mmio-basic-soc-software"],
        )
        self.assertEqual(
            self._resolve("-ip", "frog_cpu", "-regress", "level2"),
            ["-regression", "-level", "level2"],
        )
        self.assertEqual(
            self._resolve("-ip", "frog_cpu", "-lint"),
            ["-rtl_compile"],
        )
        self.assertEqual(
            self._resolve("-ip", "rv_cpu", "-lint", "dv"),
            ["-dv_compile"],
        )
        self.assertEqual(
            self._resolve("-ip", "frog_cpu", "-stats"),
            ["-stats_collection"],
        )

    def test_fpga_examples_map_only_to_builder_actions(self):
        expected = {
            "synth": "-quartus_synth",
            "full": "-quartus_full_compile",
            "full-compile": "-quartus_full_compile",
            "reload": "-mif_reload",
            "mif-reload": "-mif_reload",
            "program": "-safe_program",
            "safe-program": "-safe_program",
        }
        for flow, action in expected.items():
            image = "c-smoke" if flow == "synth" else "fpga-demo"
            with self.subTest(flow=flow):
                self.assertEqual(
                    self._resolve(
                        "-ip", "frog_cpu", "-fpga", flow, "-test", image,
                    ),
                    [action, "-selector", image],
                )

    def test_selector_is_clearer_alias_for_legacy_fpga_test_flag(self):
        self.assertEqual(
            self._resolve(
                "-ip", "frog_cpu", "-fpga", "full",
                "-selector", "fpga-demo",
            ),
            ["-quartus_full_compile", "-selector", "fpga-demo"],
        )

    def test_friendly_software_image_builds_artifacts_only(self):
        self.assertEqual(
            self._resolve(
                "-ip", "frog_cpu", "-software_image",
                "-selector", "fpga-demo",
            ),
            ["-software_image", "-selector", "fpga-demo"],
        )
        self.assertEqual(
            self._resolve(
                "-ip", "frog_cpu", "-software_image",
                "-selector", "fpga-demo", "-software_toolchain", "wsl",
            ),
            [
                "-software_image", "-selector", "fpga-demo",
                "-software_toolchain", "wsl",
            ],
        )

    def test_friendly_program_forwards_programming_only_options(self):
        self.assertEqual(
            self._resolve(
                "-ip", "frog_cpu", "-fpga", "program",
                "-selector", "fpga-demo", "-artifact_flow", "reload",
                "-base_selector", "frog-welcome",
                "-quartus_pgm", "C:/intel/quartus_pgm.exe", "-cable", "2",
            ),
            [
                "-safe_program", "-selector", "fpga-demo",
                "-base_selector", "frog-welcome",
                "-artifact_flow", "reload",
                "-quartus_pgm", "C:/intel/quartus_pgm.exe", "-cable", "2",
            ],
        )

    def test_help_explains_fpga_side_effect_boundaries(self):
        friendly_help = frog_builder._friendly_parser().format_help()
        self.assertIn("Build a new SOF; does not program the board", friendly_help)
        self.assertIn("assemble a new SOF; does not program", friendly_help)
        self.assertIn("over JTAG; does not compile", friendly_help)
        self.assertIn("-selector", friendly_help)
        self.assertIn("-software_image", friendly_help)

        direct_help = frog_builder._safe_program_action_parser(
            "-safe_program"
        ).format_help()
        self.assertIn("does not compile RTL", direct_help)
        self.assertIn("--artifact-flow", direct_help)
        self.assertIn("--cable", direct_help)

        full_help = frog_builder._quartus_action_parser(
            "-quartus_full_compile"
        ).format_help()
        reload_help = frog_builder._quartus_action_parser(
            "-mif_reload"
        ).format_help()
        software_help = frog_builder._software_image_action_parser(
            "-software_image"
        ).format_help()
        self.assertIn("does not program the physical board", full_help)
        self.assertIn("assemble a new SOF", reload_help)
        self.assertIn("does not run Quartus", " ".join(software_help.split()))

    def test_friendly_fpga_forwards_explicit_wsl_software_toolchain(self):
        self.assertEqual(
            self._resolve(
                "-ip", "frog_cpu", "-fpga", "full", "-test", "fpga-demo",
                "-software_toolchain", "wsl",
            ),
            [
                "-quartus_full_compile", "-selector", "fpga-demo",
                "-software_toolchain", "wsl",
            ],
        )
    def test_friendly_regression_forwards_explicit_wsl_software_toolchain(self):
        self.assertEqual(
            self._resolve(
                "-ip", "frog_cpu", "-regress", "level2",
                "-software_toolchain", "wsl",
            ),
            [
                "-regression", "-level", "level2",
                "-software_toolchain", "wsl",
            ],
        )


    def test_dry_run_prints_command_without_executing_action(self):
        with mock.patch.object(frog_builder, "run_mmio_smoke") as action, \
             mock.patch("sys.stdout", new_callable=io.StringIO) as output:
            result = frog_builder.main([
                "-ip", "frog_cpu", "-test", "mmio-register-smoke",
                "-dry_run",
            ])

        self.assertEqual(result, 0)
        text = output.getvalue()
        self.assertTrue(text.startswith(
            "FROG command resolution: planned only; nothing was executed\n"
            "RESULT: PLANNED\n"
        ))
        self.assertIn("resolved command: python tools/build/frog_builder.py -mmio_smoke", text)
        action.assert_not_called()

    def test_json_dry_run_reports_resolved_argv(self):
        with mock.patch("sys.stdout", new_callable=io.StringIO) as output:
            result = frog_builder.main([
                "-ip", "frog_cpu", "-fpga", "program", "-test",
                "fpga-demo", "-dry_run", "-json",
            ])

        report = json.loads(output.getvalue())
        self.assertEqual(result, 0)
        self.assertTrue(report["ok"])
        self.assertTrue(report["dry_run"])
        self.assertEqual(
            report["resolved_argv"],
            ["-safe_program", "-selector", "fpga-demo", "-json"],
        )

    @mock.patch.object(frog_builder, "run_mmio_smoke")
    def test_normal_mode_executes_resolved_builder_action(self, action):
        action.return_value = {
            "ok": True, "result": "planned", "simulator": "not-run",
            "reason": "mapped", "checks": [], "commands": [], "written": [],
        }
        with mock.patch("sys.stdout", new_callable=io.StringIO):
            result = frog_builder.main([
                "-ip", "frog_cpu", "-test", "mmio-register-smoke",
            ])

        self.assertEqual(result, 0)
        action.assert_called_once_with(dry_run=False)

    def test_unsupported_combinations_fail_clearly(self):
        cases = [
            (["-ip", "unknown", "-stats"], "unsupported IP"),
            (["-ip", "frog_cpu", "-fpga", "synth"], "requires -test"),
            (["-ip", "frog_cpu", "-fpga", "synth", "-test", "unknown"],
             "unsupported FPGA image"),
            (["-ip", "frog_cpu", "-test", "unknown"], "unsupported test"),
            (["-ip", "frog_cpu", "-regress", "level0", "-label", "unknown"],
             "unsupported label"),
            (["-ip", "frog_cpu", "-stats", "-lint"], "select exactly one"),
            (["-ip", "frog_cpu", "-stats", "-label", "x"],
             "-label requires -regress"),
            (["-ip", "frog_cpu", "-stats", "-software_toolchain", "wsl"],
             "-software_toolchain requires -software_image, -fpga, or -regress"),
            (["-ip", "frog_cpu", "-software_image"],
             "-software_image requires -selector"),
            (["-ip", "frog_cpu", "-fpga", "full", "-selector", "fpga-demo",
              "-cable", "1"], "-cable requires -fpga program"),
        ]
        for arguments, marker in cases:
            with self.subTest(arguments=arguments), \
                 mock.patch("sys.stderr", new_callable=io.StringIO) as error:
                result = frog_builder.main(arguments)
                self.assertEqual(result, 2)
                self.assertIn(marker, error.getvalue())


class BuilderUxTests(unittest.TestCase):
    def test_human_states_are_distinct_and_not_booleanized(self):
        states = [
            frog_builder._human_state("pass", ok=True),
            frog_builder._human_state("fail", ok=False),
            frog_builder._human_state("planned", ok=True),
            frog_builder._human_state("not-run", ok=False),
            frog_builder._human_state("not-checked"),
            frog_builder._human_state("not-applicable"),
        ]

        self.assertEqual(states, [
            "PASS", "FAIL", "PLANNED", "NOT_RUN", "NOT_CHECKED",
            "NOT_APPLICABLE",
        ])
        self.assertEqual(len(set(states)), 6)
        explicit_dry_run_states = [
            frog_builder._human_state("fail", dry_run=True),
            frog_builder._human_state("planned", dry_run=True),
            frog_builder._human_state("not-run", ok=True, dry_run=True),
            frog_builder._human_state("not-checked", ok=True, dry_run=True),
            frog_builder._human_state("not-applicable", ok=True, dry_run=True),
        ]
        self.assertEqual(explicit_dry_run_states, [
            "FAIL", "PLANNED", "NOT_RUN", "NOT_CHECKED", "NOT_APPLICABLE",
        ])
        self.assertEqual(
            frog_builder._human_state("planned", ok=False, dry_run=True), "FAIL"
        )


    def test_human_summary_leads_with_actionable_result_and_current_report(self):
        report = {
            "target": "regression",
            "level": "level0",
            "ok": True,
            "result": "PASS",
            "summary_markdown": "workdir/regression/level0/summary.md",
        }
        frog_builder._CURRENT_REPORT_OUTPUTS.clear()
        self.addCleanup(frog_builder._CURRENT_REPORT_OUTPUTS.clear)
        frog_builder._register_current_paths(
            report, report["summary_markdown"]
        )

        text = frog_builder._human_output(
            "FROG platform regression", report, "legacy detail\nRESULT: PASS"
        )
        lines = text.splitlines()

        self.assertEqual(lines[0], "FROG platform regression: completed successfully")
        self.assertEqual(lines[1], "RESULT: PASS")
        self.assertEqual(lines[2], "TARGET: regression / level=level0")
        self.assertIn("HARDWARE: NOT_APPLICABLE", lines[3])
        self.assertEqual(lines[4], "ARTIFACT: NOT_APPLICABLE")
        self.assertEqual(lines[5], "NEXT: No action required.")
        self.assertEqual(
            lines[6], "DETAILS: workdir/regression/level0/summary.md"
        )
        self.assertEqual(text.count("RESULT:"), 1)

    def test_stale_latest_log_is_never_referenced(self):
        report = {
            "ok": False,
            "result": "FAIL",
            "simulator": "not-run",
            "reason": "tool missing",
            "checks": [],
            "commands": [],
            "log_latest": "workdir/builder-logs/older_latest.log",
        }

        text = frog_builder._render_mmio_smoke_text(report)

        self.assertNotIn("older_latest.log", text)
        self.assertIn("DETAILS: NOT_APPLICABLE", text)

    def test_stamped_peer_proves_stable_log_is_current(self):
        payload = {
            "log_latest": "workdir/builder-logs/mmio_latest.log",
            "log_stamped": "workdir/builder-logs/mmio_20260819-120000.log",
        }

        self.assertEqual(
            frog_builder._current_detail_path(payload),
            "workdir/builder-logs/mmio_latest.log",
        )

    def test_dry_run_never_exposes_even_a_stamped_log_path(self):
        payload = {
            "dry_run": True,
            "log_latest": "workdir/builder-logs/mmio_latest.log",
            "log_stamped": "workdir/builder-logs/mmio_20260819-120000.log",
        }

        self.assertIsNone(frog_builder._current_detail_path(payload))

    def test_unproven_summary_paths_are_suppressed_from_full_output(self):
        report = {
            "target": "regression",
            "level": "level0",
            "ok": False,
            "result": "FAIL",
            "tests": [],
            "summary_json": "workdir/regression/level0/older-summary.json",
            "summary_markdown": "workdir/regression/level0/older-summary.md",
        }

        text = frog_builder._render_regression_text(report)

        self.assertNotIn("older-summary", text)
        self.assertIn("DETAILS: NOT_APPLICABLE", text)

    def test_current_report_proof_does_not_transfer_to_another_report(self):
        path = "workdir/regression/level0/summary.md"
        current = {"summary_markdown": path}
        later = {"summary_markdown": path}
        frog_builder._CURRENT_REPORT_OUTPUTS.clear()
        self.addCleanup(frog_builder._CURRENT_REPORT_OUTPUTS.clear)
        frog_builder._register_current_paths(current, path)

        self.assertEqual(frog_builder._current_detail_path(current), path)
        self.assertIsNone(frog_builder._current_detail_path(later))

    def test_failed_dry_run_renders_fail_not_planned(self):
        report = {
            "target": "config_qa", "ok": False, "dry_run": True,
            "result": "planned", "error": "validation failed",
        }

        text = frog_builder._human_output(
            "FROG config QA", report, "validation failed"
        )

        self.assertIn("RESULT: FAIL", text)
        self.assertNotIn("RESULT: PLANNED", text)
        self.assertIn("Correct the reported failure", text)

    def test_quartus_preflight_failure_is_concise_and_actionable(self):
        report = {
            "schema": "frog.quartus_flow.v1",
            "target": "quartus_full_compile",
            "selector": "fpga-demo",
            "ok": False,
            "status": "failed",
            "dry_run": False,
            "reason": (
                "quartus_sh not found on PATH; install Intel Quartus and run "
                "this builder-owned FPGA action on runner:self-hosted, or use "
                "-dry_run"
            ),
            "tool": "quartus_sh",
            "command": ["quartus_sh", "--flow", "compile"],
            "returncode": None,
            "written": [],
            "artifacts": {
                "frog_cpu_de10_lite.map.rpt": {
                    "path": "workdir/fpga/frog_cpu_de10_lite.map.rpt",
                    "present": False,
                },
                "frog_cpu_de10_lite.sof": {
                    "path": "workdir/fpga/frog_cpu_de10_lite.sof",
                    "present": False,
                },
            },
        }
        canonical_before = json.dumps(report, sort_keys=True)

        text = frog_builder._render_quartus_text(report)
        lines = text.splitlines()

        self.assertEqual(lines[1], "RESULT: FAIL")
        self.assertEqual(lines[2], "ERROR: quartus_sh was not found on PATH")
        self.assertEqual(
            lines[3],
            "FAILED AT: Quartus preflight - compilation did not start",
        )
        self.assertIn(
            "ARTIFACT: NOT_APPLICABLE (Quartus execution did not start)", text
        )
        self.assertIn(
            "NEXT: Add Quartus to PATH and rerun the command.", text
        )
        self.assertIn(
            "DETAILS: NOT_APPLICABLE "
            "(failure occurred before a detail log was created)",
            text,
        )
        self.assertNotIn("Technical details:", text)
        self.assertNotIn("artifacts:", text)
        self.assertNotIn("frog_cpu_de10_lite.map.rpt", text)
        self.assertEqual(json.dumps(report, sort_keys=True), canonical_before)

        intermediate_only = dict(report)
        intermediate_only["written"] = [
            "workdir/fpga/fpga-demo/quartus_full_compile/materialization.json"
        ]
        intermediate_text = frog_builder._render_quartus_text(intermediate_only)
        self.assertNotIn("materialization.json", intermediate_text)
        self.assertIn(
            "failure occurred before a detail log was created", intermediate_text
        )

    def test_software_toolchain_failure_does_not_claim_quartus_missing(self):
        report = {
            "target": "quartus_full_compile",
            "ok": False,
            "status": "failed",
            "reason": (
                "software image build failed: riscv32-unknown-elf-gcc not found "
                "on PATH"
            ),
            "returncode": None,
            "written": [],
        }

        self.assertEqual(
            frog_builder._human_failed_at(report),
            "Software-image preflight - compilation did not start",
        )
        self.assertEqual(
            frog_builder._human_next(report),
            "Install/configure the selected RISC-V toolchain and rerun.",
        )
    def test_quartus_execution_failure_prefers_current_log_in_details(self):
        report = {
            "target": "quartus_full_compile",
            "selector": "fpga-demo",
            "ok": False,
            "status": "failed",
            "dry_run": False,
            "reason": "quartus_sh failed with return code 1",
            "returncode": 1,
            "log": (
                "workdir/fpga/rv_cpu/de10_lite/fpga-demo/"
                "quartus_full_compile/reports/quartus_full_compile.log"
            ),
            "written": [
                "workdir/fpga/rv_cpu/de10_lite/fpga-demo/"
                "quartus_full_compile/materialization.json",
                "workdir/fpga/rv_cpu/de10_lite/fpga-demo/"
                "quartus_full_compile/reports/quartus_full_compile.log",
                "workdir/fpga/rv_cpu/de10_lite/fpga-demo/"
                "quartus_full_compile/reports/quartus_full_compile.json",
            ],
        }

        text = frog_builder._render_quartus_text(report)

        self.assertIn("ERROR: quartus_sh failed with return code 1", text)
        self.assertIn("FAILED AT: Quartus execution", text)
        self.assertIn(
            "DETAILS: workdir/fpga/rv_cpu/de10_lite/fpga-demo/"
            "quartus_full_compile/reports/quartus_full_compile.log",
            text,
        )
        self.assertNotIn("materialization.json", text)
        self.assertNotIn("Technical details:", text)

    def test_quartus_json_mode_is_exactly_the_canonical_report(self):
        canonical = {
            "schema": "frog.quartus_flow.v1",
            "target": "quartus_full_compile",
            "selector": "fpga-demo",
            "ok": False,
            "status": "failed",
            "reason": "quartus_sh not found on PATH",
            "written": [],
        }
        with mock.patch.object(
            frog_builder, "run_quartus_full_compile", return_value=canonical
        ), mock.patch("sys.stdout", new_callable=io.StringIO) as output:
            result = frog_builder.main([
                "-quartus_full_compile", "-selector", "fpga-demo", "-json",
            ])

        self.assertEqual(result, 1)
        self.assertEqual(json.loads(output.getvalue()), canonical)
        self.assertNotIn("ERROR:", output.getvalue())
        self.assertNotIn("FAILED AT:", output.getvalue())

    def test_artifact_priority_uses_sof_and_software_manifest(self):
        full_compile = frog_builder.run_quartus_full_compile(
            "fpga-demo", dry_run=True
        )
        software = frog_builder.run_software_image("c-smoke", dry_run=True)

        self.assertIn(".sof", frog_builder._human_artifact(full_compile))
        self.assertIn(
            "(planned/not checked)",
            frog_builder._human_artifact(full_compile),
        )
        self.assertIn(
            "image_manifest", frog_builder._human_artifact(software)
        )

    def test_safe_program_dry_run_has_planned_human_summary(self):
        report = frog_builder.run_safe_program("fpga-demo", dry_run=True)

        text = frog_builder._render_safe_program_text(report)

        self.assertIn("RESULT: PLANNED", text)
        self.assertIn("TARGET: safe_program / selector=fpga-demo", text)
        self.assertIn("HARDWARE: NOT_TOUCHED (dry-run)", text)
        self.assertIn("ARTIFACT: SOF=", text)
        self.assertIn("(planned/not checked)", text)
        self.assertIn("NEXT: Run without -dry_run", text)
        self.assertIn("DETAILS: NOT_APPLICABLE", text)
        self.assertEqual(text.count("RESULT:"), 1)

    def test_safe_program_success_reports_attempted_hardware_and_current_log(self):
        report = {
            "schema": "frog.fpga_program.v1",
            "target": "safe_program",
            "selector": "fpga-demo",
            "dry_run": False,
            "ok": True,
            "status": "success",
            "reason": "programming succeeded",
            "remediation": "none",
            "sof": {
                "path": "workdir/fpga/fpga-demo.sof",
                "present": True,
                "sha256": "abc123",
            },
            "discovery": {"attempted": True},
            "programming": {"attempted": True},
            "uart_sanity": {"status": "not_run"},
            "written": [
                "workdir/fpga/safe_program/reports/safe_program.log",
                "workdir/fpga/safe_program/reports/safe_program.json",
                "workdir/fpga/safe_program/reports/safe_program.md",
            ],
        }

        text = frog_builder._render_safe_program_text(report)

        self.assertIn("RESULT: PASS", text)
        self.assertIn("HARDWARE: TOUCHED (JTAG programming attempted)", text)
        self.assertIn(
            "ARTIFACT: SOF=workdir/fpga/fpga-demo.sof (authenticated)", text
        )
        self.assertIn(
            "NEXT: Run the separate UART sanity check if required.", text
        )
        self.assertIn(
            "DETAILS: workdir/fpga/safe_program/reports/safe_program.log", text
        )

    def test_safe_program_pre_program_failure_does_not_claim_jtag_attempt(self):
        report = {
            "target": "safe_program",
            "selector": "fpga-demo",
            "dry_run": False,
            "ok": False,
            "status": "failed",
            "reason": "no cable",
            "remediation": "Connect the DE10-Lite and retry.",
            "discovery": {"attempted": True},
            "programming": {"attempted": False},
            "written": [],
        }

        text = frog_builder._render_safe_program_text(report)

        self.assertIn("RESULT: FAIL", text)
        self.assertIn(
            "HARDWARE: TOUCHED (USB-Blaster queried; JTAG programming not attempted)",
            text,
        )
        self.assertIn("NEXT: Connect the DE10-Lite and retry.", text)
        self.assertNotIn("HARDWARE: TOUCHED (JTAG programming attempted)", text)

    def test_safe_program_early_failure_reports_no_hardware_access(self):
        report = frog_builder.run_safe_program("invalid-selector")

        text = frog_builder._render_safe_program_text(report)

        self.assertIn("RESULT: FAIL", text)
        self.assertIn(
            "HARDWARE: NOT_TOUCHED (stopped before hardware access)", text
        )
        self.assertIn("ARTIFACT: NOT_APPLICABLE", text)
        self.assertNotIn("HARDWARE: NOT_CHECKED", text)

    def test_failed_selection_does_not_claim_a_planned_artifact(self):
        report = {
            "target": "quartus_synth", "selector": "invalid",
            "ok": False, "dry_run": True, "error": "unsupported selector",
            "artifacts": {
                "map.rpt": {"path": "workdir/invalid/map.rpt", "present": False},
            },
        }

        self.assertEqual(
            frog_builder._human_artifact(report),
            "NOT_APPLICABLE (artifact selection failed)",
        )

    def test_json_mode_preserves_canonical_report_without_summary_fields(self):
        canonical = {
            "target": "mmio_smoke",
            "ok": True,
            "result": "PASS",
            "simulator": "modelsim",
            "reason": "complete",
            "checks": [],
            "commands": [],
        }
        with mock.patch.object(
            frog_builder, "run_mmio_smoke", return_value=canonical
        ), mock.patch("sys.stdout", new_callable=io.StringIO) as output:
            result = frog_builder.main(["-mmio_smoke", "-json"])

        self.assertEqual(result, 0)
        self.assertEqual(json.loads(output.getvalue()), canonical)
        self.assertNotIn("NEXT:", output.getvalue())
        self.assertNotIn("DETAILS:", output.getvalue())

    def test_regression_dry_run_contains_planned_but_no_false_pass(self):
        report = frog_builder.run_regression(
            "level0", label="mmio-register-smoke", dry_run=True
        )

        text = frog_builder._render_regression_text(report)

        self.assertIn("RESULT: PLANNED", text)
        self.assertIn("tests: 1 selected; 0 executed; 1 PLANNED", text)
        self.assertNotIn("RESULT: PASS", text)
        self.assertNotIn("tests: 1/1 PASS", text)
        self.assertIn("DETAILS: NOT_APPLICABLE", text)

    def test_posix_wrappers_checkout_with_lf_endings(self):
        wrappers = (
            "cfg/bin/frog-build",
            "cfg/bin/frog-uart-ctrl",
        )
        result = subprocess.run(
            ["git", "check-attr", "eol", "--", *wrappers],
            cwd=frog_builder.REPO_ROOT,
            check=True,
            capture_output=True,
            text=True,
        )
        self.assertEqual(
            result.stdout.splitlines(),
            [f"{wrapper}: eol: lf" for wrapper in wrappers],
        )

    def test_format_command_label_strips_windows_paths_on_posix(self):
        label = frog_builder._format_command_label(
            [r"C:\intelFPGA\20.1\modelsim_ase\win32aloem\vlib.EXE", "work"]
        )
        self.assertEqual(label, "vlib.EXE")

    def test_extract_sim_errors_keeps_modelsim_error_lines(self):
        output = "\n".join([
            "# compiling...",
            "** Error: rv_if.sv(12): near \"endmodule\": syntax error",
            "# ** Error: (vlog-13069) rv_if.sv(12): near \"endmodule\": syntax error",
            "done",
        ])
        errors = frog_builder._extract_sim_errors(output)
        self.assertTrue(any("syntax error" in line for line in errors))
        self.assertTrue(any("vlog-13069" in line or "rv_if.sv" in line for line in errors))

    def test_rtl_compile_text_summarizes_without_absolute_paths(self):
        report = {
            "ok": True,
            "checks": [
                {"path": "src/rtl/rv_cpu/rv_pkg.sv", "ok": True, "missing": [], "notes": []},
                {"path": "src/rtl/rv_cpu/rv_if.sv", "ok": True, "missing": [], "notes": []},
            ],
            "simulator_compile": {
                "status": "run",
                "ok": True,
                "commands": [
                    {
                        "command": [r"C:\intelFPGA\20.1\modelsim_ase\win32aloem\vlib.EXE", "work"],
                        "ok": True,
                        "returncode": 0,
                        "output": "",
                    },
                    {
                        "command": [r"C:\intelFPGA\20.1\modelsim_ase\win32aloem\vlog.EXE", "-sv", "rv_pkg.sv"],
                        "ok": True,
                        "returncode": 0,
                        "output": "",
                    },
                ],
                "log_path": "workdir/builder-logs/rtl_compile_latest.log",
                "log_latest": "workdir/builder-logs/rtl_compile_latest.log",
                "log_stamped": "workdir/builder-logs/rtl_compile_20260819-120000.log",
                "log_uri": "file:///tmp/rtl_compile_latest.log",
                "error_lines": [],
            },
        }
        with mock.patch.dict(os.environ, {"NO_COLOR": "1"}, clear=False):
            text = frog_builder._render_rtl_compile_text(report)
        self.assertIn("static checks: 2/2 PASS", text)
        self.assertIn("vlib.EXE: PASS", text)
        self.assertIn("vlog.EXE: PASS", text)
        self.assertIn("Log: workdir/builder-logs/rtl_compile_latest.log", text)
        self.assertNotIn("latest:", text)
        self.assertNotIn("open:", text)
        self.assertIn("RESULT: PASS", text)
        self.assertNotIn(r"C:\intelFPGA", text)
        self.assertNotIn("src/rtl/rv_cpu/rv_pkg.sv", text)

    def test_rtl_compile_text_shows_errors_on_fail(self):
        report = {
            "ok": False,
            "checks": [
                {"path": "src/rtl/rv_cpu/rv_if.sv", "ok": True, "missing": [], "notes": []},
            ],
            "simulator_compile": {
                "status": "run",
                "ok": False,
                "commands": [
                    {
                        "command": ["vlog", "-sv", "rv_if.sv"],
                        "ok": False,
                        "returncode": 1,
                        "output": '** Error: (vlog-13069) rv_if.sv(12): near "endmodule": syntax error\n',
                    },
                ],
                "log_latest": "workdir/builder-logs/rtl_compile_latest.log",
                "log_stamped": "workdir/builder-logs/rtl_compile_20260819-120001.log",
                "error_lines": [
                    '** Error: (vlog-13069) rv_if.sv(12): near "endmodule": syntax error',
                ],
            },
        }
        with mock.patch.dict(os.environ, {"NO_COLOR": "1"}, clear=False):
            text = frog_builder._render_rtl_compile_text(report)
        self.assertIn("Errors:", text)
        self.assertIn("vlog-13069", text)
        self.assertIn("RESULT: FAIL", text)
        self.assertIn("Log: workdir/builder-logs/rtl_compile_latest.log", text)

    def test_smoke_text_keeps_tb_summary_marker_for_regression(self):
        report = {
            "ok": True,
            "result": "PASS",
            "simulator": "modelsim",
            "reason": "directed tb_uart_host_smoke completed",
            "checks": [
                {"path": "src/dv/uart_ctrl/tb/tb_uart_host_smoke.sv", "ok": True, "missing": []},
            ],
            "commands": [
                {"command": ["vsim", "-c", "tb_uart_host_smoke"], "ok": True},
            ],
            "tb_summary_lines": [
                "UART debug TB summary: observed=11 pass=11 fail=0",
            ],
            "log_latest": "workdir/builder-logs/uart_host_smoke_latest.log",
            "log_stamped": "workdir/builder-logs/uart_host_smoke_20260819-120002.log",
        }
        with mock.patch.dict(os.environ, {"NO_COLOR": "1"}, clear=False):
            text = frog_builder._render_uart_host_smoke_text(report)
        self.assertIn("UART debug TB summary:", text)
        self.assertIn("RESULT: PASS", text)
        self.assertIn("Log: workdir/builder-logs/uart_host_smoke_latest.log", text)

    def test_tb_summary_extraction_keeps_uart_application_input_evidence(self):
        extracted = frog_builder._extract_tb_summary_lines(
            "SoC software TB summary: selector=uart-application-input errors=0\n"
            "UART application-input evidence: retires_during=946 "
            "host_requests=0 halt_cycles=0\n"
            "RESULT: PASS\n"
        )
        self.assertEqual(
            extracted,
            [
                "SoC software TB summary: selector=uart-application-input errors=0",
                "UART application-input evidence: retires_during=946 "
                "host_requests=0 halt_cycles=0",
            ],
        )

    def test_tb_summary_extraction_keeps_hello_name_input_evidence(self):
        extracted = frog_builder._extract_tb_summary_lines(
            "Hello-name input evidence: ps2=serialized-set2 "
            "uart=application-input-set2 expected_name=Ada\n"
            "SoC software TB summary: selector=hello-name errors=0\n"
            "RESULT: PASS\n"
        )
        self.assertEqual(
            extracted,
            [
                "Hello-name input evidence: ps2=serialized-set2 "
                "uart=application-input-set2 expected_name=Ada",
                "SoC software TB summary: selector=hello-name errors=0",
            ],
        )

    def test_regression_text_summarizes_pass_fail_without_noise(self):
        report = {
            "level": "level0",
            "ok": False,
            "result": "FAIL",
            "tests": [
                {
                    "label": "uart-host-smoke",
                    "selector": "uart-host-smoke",
                    "runner": "self-hosted",
                    "result": "PASS",
                    "ok": True,
                    "log": "workdir/regression/level0/uart-host-smoke.log",
                },
                {
                    "label": "mmio-register-smoke",
                    "selector": "mmio-register-smoke",
                    "runner": "self-hosted",
                    "result": "FAIL",
                    "ok": False,
                    "returncode": 1,
                    "missing_log_markers": ["MMIO TB summary:"],
                    "failure_summary": ["RESULT: FAIL"],
                    "log": "workdir/regression/level0/mmio-register-smoke.log",
                },
            ],
            "log_latest": "workdir/builder-logs/regression_level0_latest.log",
            "log_stamped": "workdir/builder-logs/regression_level0_20260819-120003.log",
        }
        with mock.patch.dict(os.environ, {"NO_COLOR": "1"}, clear=False):
            text = frog_builder._render_regression_text(report)
        self.assertIn("tests: 1/2 FAIL", text)
        self.assertIn("uart-host-smoke", text)
        self.assertIn("mmio-register-smoke", text)
        self.assertIn("missing markers: MMIO TB summary:", text)
        self.assertIn("log: workdir/regression/level0/mmio-register-smoke.log", text)
        self.assertNotIn("command:", text)
        self.assertNotIn("output tail:", text)
        self.assertIn("Log: workdir/builder-logs/regression_level0_latest.log", text)
        self.assertIn("RESULT: FAIL", text)


class RegressionRunnerTests(unittest.TestCase):
    def test_regression_manifest_requires_failure_triage(self):
        manifest = json.loads(json.dumps(frog_builder._load_regression_manifest()))
        manifest["levels"]["level0"]["tests"][0]["failure_triage"] = ""

        with self.assertRaisesRegex(ValueError, "must define failure_triage"):
            frog_builder._regression_tests_for_level(manifest, "level0")

    def test_uart_host_smoke_dry_run_is_planned_not_executed(self):
        report = frog_builder.run_uart_host_smoke(dry_run=True)

        self.assertTrue(report["ok"])
        self.assertEqual(report["result"], "planned")
        self.assertEqual(report["simulator"], "not-run")
        self.assertIn("simulation did not run", report["reason"])

    def test_uart_host_smoke_is_registered_for_regression(self):
        manifest = frog_builder._load_regression_manifest()
        tests = frog_builder._regression_tests_for_level(manifest, "level0")
        uart = [test for test in tests if test["label"] == "uart-host-smoke"]

        self.assertEqual(len(uart), 1)
        self.assertEqual(uart[0]["builder_action"], "-uart_host_smoke")

    @mock.patch.object(frog_builder.shutil, "which", side_effect=lambda name: name)
    @mock.patch.object(frog_builder, "_run_command")
    def test_uart_host_smoke_compiles_complete_source_list(self, run_command, _which):
        run_command.return_value = {
            "ok": True, "returncode": 0, "timeout": False,
            "output": "UART host TB summary:\nRESULT: PASS\n",
        }
        report = frog_builder.run_uart_host_smoke()
        self.assertTrue(report["ok"])
        compile_command = run_command.call_args_list[1].args[0]
        simulate_command = run_command.call_args_list[2].args[0]

        for source in ("uart_ctrl_rx.sv", "uart_ctrl_tx.sv",
                       "uart_ctrl_packet_rx.sv", "uart_ctrl_packet_tx.sv",
                       "uart_ctrl.sv", "rv_uart_host_ctrl.sv"):
            self.assertTrue(any(str(item).endswith(source)
                                for item in compile_command), source)
        self.assertIn("-lib", simulate_command)
        self.assertNotIn("-work", simulate_command)
        self.assertEqual(
            simulate_command[simulate_command.index("-lib") + 1], "work"
        )
        self.assertEqual(
            run_command.call_args_list[2].args[1],
            frog_builder.REPO_ROOT / "workdir" / "uart-host-smoke",
        )

    @mock.patch.object(frog_builder.shutil, "which", side_effect=lambda name: name)
    @mock.patch.object(frog_builder, "_run_command")
    def test_uart_host_smoke_fails_without_pass_marker(self, run_command, _which):
        run_command.return_value = {
            "ok": True, "returncode": 0, "timeout": False,
            "output": "simulator exited without testbench summary\n",
        }
        report = frog_builder.run_uart_host_smoke()

        self.assertFalse(report["ok"])
        self.assertEqual(report["result"], "FAIL")
        self.assertIn("PASS markers", report["reason"])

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

    def test_rtl_compile_runs_the_structural_checker(self):
        report = frog_builder.run_rtl_compile(dry_run=True)

        self.assertTrue(report["ok"])
        self.assertTrue(report["structure_check"]["ok"])
        self.assertEqual(report["structure_check"]["summary"]["diagnostics"], 0)

    def test_memory_geometry_rejects_invalid_depths(self):
        package_text = (frog_builder.REPO_ROOT / "src" / "rtl" / "rv_cpu" / "rv_pkg.sv").read_text(
            encoding="utf-8"
        )
        ps2_text = (frog_builder.REPO_ROOT / "src" / "rtl" / "ps2_keyboard" / "ps2_keyboard.sv").read_text(
            encoding="utf-8"
        )
        bad_vga_text = package_text.replace(
            "FROG_VGA_TEXT_SIZE_BYTES = 32'h0000_1000",
            "FROG_VGA_TEXT_SIZE_BYTES = 32'h0000_0fff",
            1,
        )
        bad_ps2_depth = package_text.replace(
            "PS2_FIFO_DEPTH = 8", "PS2_FIFO_DEPTH = 1", 1
        )
        overflowing_ps2_depth = package_text.replace(
            "PS2_FIFO_DEPTH = 8", "PS2_FIFO_DEPTH = 16", 1
        )

        vga_errors = frog_builder._memory_geometry_semantic_errors(
            bad_vga_text, ps2_text
        )
        ps2_errors = frog_builder._memory_geometry_semantic_errors(
            bad_ps2_depth, ps2_text
        )
        overflowing_ps2_errors = frog_builder._memory_geometry_semantic_errors(
            overflowing_ps2_depth, ps2_text
        )

        self.assertTrue(
            any("FROG_VGA_TEXT_SIZE_BYTES must be a power of two" in error
                for error in vga_errors),
            vga_errors,
        )
        self.assertTrue(
            any("PS2 FIFO pointer width must be positive" in error
                for error in ps2_errors),
            ps2_errors,
        )
        self.assertTrue(
            any("PS2_FIFO_DEPTH must fit the 4-bit fifo_count range" in error
                for error in overflowing_ps2_errors),
            overflowing_ps2_errors,
        )

    def test_regfile_smoke_dry_run_is_planned_not_executed(self):
        report = frog_builder.run_regfile_smoke(dry_run=True)

        self.assertTrue(report["ok"])
        self.assertEqual(report["result"], "planned")
        self.assertEqual(report["simulator"], "not-run")
        self.assertIn("simulation did not run", report["reason"])

    def test_regfile_smoke_is_registered_for_regression(self):
        manifest = frog_builder._load_regression_manifest()
        tests = frog_builder._regression_tests_for_level(manifest, "level0")
        regfile = [test for test in tests if test["label"] == "regfile-structure-smoke"]

        self.assertEqual(len(regfile), 1)
        self.assertEqual(regfile[0]["builder_action"], "-regfile_smoke")

    @mock.patch.object(frog_builder.shutil, "which", side_effect=lambda name: name)
    @mock.patch.object(frog_builder, "_run_command")
    def test_regfile_smoke_compiles_the_focused_sources(self, run_command, _which):
        run_command.return_value = {
            "ok": True, "returncode": 0, "timeout": False,
            "output": "Regfile TB summary:\nRESULT: PASS\n",
        }
        report = frog_builder.run_regfile_smoke()
        self.assertTrue(report["ok"])
        compile_command = run_command.call_args_list[1].args[0]

        for source in ("rv_pkg.sv", "rv_regfile.sv", "tb_regfile_smoke.sv"):
            self.assertTrue(any(str(item).endswith(source)
                                for item in compile_command), source)

    def test_ps2_smoke_dry_run_is_planned_not_executed(self):
        report = frog_builder.run_ps2_smoke(dry_run=True)

        self.assertTrue(report["ok"])
        self.assertEqual(report["result"], "planned")
        self.assertEqual(report["simulator"], "not-run")
        self.assertIn("simulation did not run", report["reason"])

    @mock.patch.object(frog_builder, "run_ps2_smoke")
    def test_ps2_smoke_help_does_not_run_simulation(self, run_ps2_smoke):
        with mock.patch("sys.stdout", new_callable=io.StringIO) as output:
            result = frog_builder.main(["-ps2_smoke", "-h"])

        self.assertEqual(result, 0)
        self.assertIn("usage: frog-build", output.getvalue())
        run_ps2_smoke.assert_not_called()

    @mock.patch.object(frog_builder, "run_ps2_smoke")
    def test_ps2_smoke_rejects_unknown_flags(self, run_ps2_smoke):
        with mock.patch("sys.stderr", new_callable=io.StringIO) as output:
            result = frog_builder.main(
                ["-ps2_smoke", "-dry_run", "--definitely-invalid"]
            )

        self.assertEqual(result, 2)
        self.assertIn("unrecognized arguments", output.getvalue())
        run_ps2_smoke.assert_not_called()

    def test_ps2_smoke_is_registered_for_regression(self):
        manifest = frog_builder._load_regression_manifest()
        tests = frog_builder._regression_tests_for_level(manifest, "level0")
        ps2 = [test for test in tests if test["label"] == "ps2-keyboard-smoke"]

        self.assertEqual(len(ps2), 1)
        self.assertEqual(ps2[0]["builder_action"], "-ps2_smoke")
        self.assertEqual(ps2[0]["selector"], "ps2-keyboard-smoke")

    @mock.patch.object(frog_builder, "_attach_sim_log")
    @mock.patch.object(frog_builder.shutil, "which", side_effect=lambda name: name)
    @mock.patch.object(frog_builder, "_run_command")
    def test_ps2_smoke_compiles_complete_source_list(
        self, run_command, _which, attach_sim_log
    ):
        run_command.return_value = {
            "ok": True, "returncode": 0, "timeout": False,
            "output": "PS2 TB summary: frame_checks=1\nRESULT: PASS\n",
        }
        report = frog_builder.run_ps2_smoke()
        self.assertTrue(report["ok"])
        attach_sim_log.assert_called_once()
        compile_command = run_command.call_args_list[1].args[0]
        self.assertEqual(run_command.call_args_list[2].kwargs["timeout"], 120)

        for source in (
            "rv_pkg.sv", "ps2_keyboard_rx.sv", "ps2_keyboard.sv",
            "rv_mmio.sv", "tb_ps2_keyboard_smoke.sv",
        ):
            self.assertTrue(
                any(str(item).endswith(source) for item in compile_command), source
            )

    def test_ps2_software_adapter_uses_committed_masks_and_typed_polling(self):
        ps2_header = (
            frog_builder.REPO_ROOT / "src" / "sw" / "include" / "frog" / "ps2.h"
        ).read_text(encoding="utf-8")
        console_header = (
            frog_builder.REPO_ROOT
            / "src" / "sw" / "include" / "frog" / "console_input.h"
        ).read_text(encoding="utf-8")
        console_source = (
            frog_builder.REPO_ROOT / "src" / "sw" / "runtime" / "console_input.c"
        ).read_text(encoding="utf-8")

        for marker in (
            "frog_ps2_entry_t", "frog_ps2_try_read",
            "FROG_MMIO_PS2_STATUS_VALID_MASK",
            "FROG_MMIO_PS2_DATA_PARITY_MASK",
            "FROG_MMIO_PS2_CONTROL_CLEAR_FIFO_MASK",
            "FROG_MMIO_PS2_CONTROL_RD_MASK",
            "FROG_MMIO_PS2_CONTROL_WR_MASK",
        ):
            self.assertIn(marker, ps2_header)
        self.assertIn("frog_console_input_poll_ps2", console_header)
        self.assertIn("frog_ps2_scancode_source", console_header)
        self.assertIn("frog_ps2_try_read", console_source)
        self.assertIn("frog_keyboard_init", console_source)

    def test_ps2_control_masks_align_across_config_rtl_and_software(self):
        model = frog_builder.memory_map.load_repo_model(frog_builder.REPO_ROOT)
        rtl_text = (
            frog_builder.REPO_ROOT / "src" / "rtl" / "rv_cpu" / "rv_pkg.sv"
        ).read_text(encoding="utf-8")
        sw_text = (
            frog_builder.REPO_ROOT
            / "src" / "sw" / "include" / "frog" / "memory_map.h"
        ).read_text(encoding="utf-8")

        yaml_read = model.registers["board"]["read_masks"]["ps2_control"]
        yaml_write = model.registers["board"]["write_masks"]["ps2_control"]
        rtl_read = re.search(
            r"MMIO_PS2_CONTROL_RD_MASK\s*=\s*32'h([0-9a-fA-F_]+)", rtl_text
        )
        rtl_write = re.search(
            r"MMIO_PS2_CONTROL_WR_MASK\s*=\s*32'h([0-9a-fA-F_]+)", rtl_text
        )
        sw_read = re.search(
            r"FROG_MMIO_PS2_CONTROL_RD_MASK\s+(0x[0-9a-fA-F]+)u", sw_text
        )
        sw_write = re.search(
            r"FROG_MMIO_PS2_CONTROL_WR_MASK\s+(0x[0-9a-fA-F]+)u", sw_text
        )

        for match in (rtl_read, rtl_write, sw_read, sw_write):
            self.assertIsNotNone(match)
        self.assertEqual(
            {yaml_read, int(rtl_read.group(1).replace("_", ""), 16),
             int(sw_read.group(1), 16)},
            {0x1},
        )
        self.assertEqual(
            {yaml_write, int(rtl_write.group(1).replace("_", ""), 16),
             int(sw_write.group(1), 16)},
            {0x7},
        )

    def test_vga_smoke_dry_run_is_planned_not_executed(self):
        report = frog_builder.run_vga_smoke(dry_run=True)

        self.assertTrue(report["ok"])
        self.assertEqual(report["result"], "planned")
        self.assertEqual(report["simulator"], "not-run")
        self.assertIn("simulation did not run", report["reason"])

    def test_vga_smoke_is_registered_for_regression(self):
        manifest = frog_builder._load_regression_manifest()
        tests = frog_builder._regression_tests_for_level(manifest, "level0")
        vga = [test for test in tests if test["label"] == "vga-display-smoke"]

        self.assertEqual(len(vga), 1)
        self.assertEqual(vga[0]["builder_action"], "-vga_smoke")

    @mock.patch.object(frog_builder.shutil, "which", side_effect=lambda name: name)
    @mock.patch.object(frog_builder, "_run_command")
    def test_vga_smoke_compiles_complete_source_list(self, run_command, _which):
        run_command.return_value = {
            "ok": True, "returncode": 0, "timeout": False,
            "output": "VGA TB summary:\nRESULT: PASS\n",
        }
        report = frog_builder.run_vga_smoke()
        self.assertTrue(report["ok"])
        compile_command = run_command.call_args_list[1].args[0]

        for source in (
            "rv_vga_text_ram.sv", "rv_vga_font_ram.sv",
            "rv_vga_sync_gen.sv", "rv_graphics_engine.sv",
            "rv_vga_subsystem.sv", "tb_vga_smoke.sv",
        ):
            self.assertTrue(
                any(str(item).endswith(source) for item in compile_command), source
            )

    def test_c_smoke_calls_platform_api_exercises(self):
        source = (
            frog_builder.REPO_ROOT / "src" / "sw" / "runtime" / "c_smoke.c"
        ).read_text(encoding="utf-8")
        mmio_source = (
            frog_builder.REPO_ROOT / "src" / "sw" / "runtime" / "mmio_api_smoke.c"
        ).read_text(encoding="utf-8")
        platform_source = (
            frog_builder.REPO_ROOT
            / "src" / "sw" / "runtime" / "platform_api_smoke.c"
        ).read_text(encoding="utf-8")
        manifest = json.loads((
            frog_builder.REPO_ROOT
            / "src" / "sw" / "assets" / "software_images"
            / "c-smoke.manifest.json"
        ).read_text(encoding="utf-8"))

        self.assertIn("frog_mmio_api_smoke();", source)
        self.assertIn("frog_platform_api_smoke()", source)
        self.assertIn("frog_console_io_smoke()", source)
        self.assertIn("frog_stdio_smoke()", source)
        self.assertIn("src/sw/runtime/mmio_api_smoke.c", manifest["sources"])
        for runtime_source in (
            "uart.c", "vga_text.c", "vga_font.c", "keyboard.c",
            "keyboard_input.c", "console_input.c",
            "console_io.c", "stdio.c", "stdio_smoke.c", "console_io_smoke.c",
            "platform_api_smoke.c",
        ):
            self.assertIn(f"src/sw/runtime/{runtime_source}", manifest["sources"])
        c_smoke_selector = frog_builder.SOFTWARE_IMAGE_SELECTORS["c-smoke"]
        illegal_selector = frog_builder.SOFTWARE_IMAGE_SELECTORS[
            "illegal-trap-runtime"
        ]
        self.assertIn(
            "src/sw/include/frog/console_io.h",
            c_smoke_selector["required_files"],
        )
        self.assertIn(
            "src/sw/include/frog/keyboard_input.h",
            c_smoke_selector["required_files"],
        )
        self.assertIn(
            "src/sw/include/frog/stdio.h",
            c_smoke_selector["required_files"],
        )
        stdio_header = (
            frog_builder.REPO_ROOT
            / "src" / "sw" / "include" / "frog" / "stdio.h"
        ).read_text(encoding="utf-8")
        stdio_source = (
            frog_builder.REPO_ROOT / "src" / "sw" / "runtime" / "stdio.c"
        ).read_text(encoding="utf-8")
        for marker in (
            "frog_printf", "frog_vprintf", "frog_scanf", "frog_vscanf",
            "frog_stdio_init_sources",
        ):
            self.assertIn(marker, stdio_header)
        for marker in (
            "frog_keyboard_input_poll", "frog_console_input_feed_event",
            "frog_output_vprintf", "frog_input_vscanf",
            "frog_ps2_set_enabled(true)",
        ):
            self.assertIn(marker, stdio_source)
        self.assertNotIn(
            "src/sw/include/frog/console_io.h",
            illegal_selector["required_files"],
        )
        self.assertIn("frog_vga_text_color_write", mmio_source)
        self.assertIn("frog_vga_status_read", mmio_source)
        for check in (
            "frog_vga_text_write_string", "frog_vga_font_write_row",
            "frog_keyboard_feed_set2", "FROG_KEY_ARROW_UP",
            "frog_console_input_poll", "source.index != 5u",
            "frog_ps2_status_read_raw",
            "frog_uart_status",
        ):
            self.assertIn(check, platform_source)

        simulation = frog_builder.run_software_image_sim(
            "c-smoke", dry_run=True
        )
        self.assertTrue(simulation["ok"], simulation)
        self.assertEqual(simulation["mode"], "soc-simulation")
        self.assertEqual(simulation["result"], "planned")

    def test_c_smoke_dry_run_checks_every_manifest_input(self):
        manifest = json.loads((
            frog_builder.REPO_ROOT
            / "src" / "sw" / "assets" / "software_images"
            / "c-smoke.manifest.json"
        ).read_text(encoding="utf-8"))
        report = frog_builder.run_software_image("c-smoke", dry_run=True)
        checked_paths = {check["path"] for check in report["checks"]}
        manifest_inputs = {
            *manifest["sources"],
            manifest["linker_script"],
            manifest["memory_map"],
        }

        self.assertTrue(report["ok"], report)
        self.assertEqual(manifest_inputs - checked_paths, set())

    def test_software_demo_selectors_and_manifests(self):
        demos = {
            "mmio-basic": {
                "source": "mmio_basic.c",
                "signature": "0x4d4d494f",
                "markers": ("frog_ledr_write", "frog_hex_write", "0xf4u"),
                "simulation_first": True,
            },
            "vga-pixel-smoke": {
                "source": "vga_pixel_smoke.c",
                "signature": "0x56474150",
                "markers": (
                    "frog_vga_text_write_string",
                    "frog_vga_font_write_glyph",
                    "FROG_VGA_DEMO_CODEPOINT",
                ),
                "simulation_first": True,
            },
            "console-demo": {
                "source": "console_demo.c",
                "signature": "0x434f4e53",
                "markers": (
                    "frog_keyboard_input_poll",
                    "frog_console_input_feed_event",
                    "frog_console_demo_read",
                    "frog_ps2_set_enabled",
                    "FROG CONSOLE",
                ),
                "simulation_first": True,
            },
            "fpga-demo": {
                "source": "fpga_demo.c",
                "signature": "0x46504741",
                "markers": (
                    "FROG_FPGA_DEMO_WAITING",
                    "FROG_FPGA_DEMO_WELCOME",
                    "WHAT IS 2 + 2?",
                    "WHAT IS 7 * 8?",
                    "frog_vga_text_color_write(0x0au, 0x00u)",
                    "frog_keyboard_input_poll",
                    "frog_console_input_feed_event",
                    "frog_fpga_demo_read_line",
                    "WRONG, TRY AGAIN.",
                    "CORRECT! LED PARTY!",
                    "frog_fpga_demo_led_party",
                    "FROG MATH POND",
                    "SOLVED 00  STREAK 00",
                    "FROG_FPGA_DEMO_EXITED",
                    "for (;;)",
                ),
                "simulation_first": False,
            },
            "frog-welcome": {
                "source": "frog_welcome.c",
                "signature": "0x57454c43",
                "markers": (
                    "KEREN AND HILA PRESENT: F.R.O.G.",
                    "FROG_WELCOME_KEY1_MASK",
                    "frog_switches_read",
                    "frog_welcome_apply_state",
                    "AMICHA",
                    "for (;;)",
                ),
                "simulation_first": False,
            },
            "snake-game": {
                "source": "snake_game.c",
                "signature": "0x534e414b",
                "markers": (
                    "FROG SNAKE",
                    "frog_keyboard_input_poll",
                    "frog_console_input_feed_event",
                    "frog_keyboard_input_clear",
                    "FROG_SNAKE_VERTICAL_DELAY_MULTIPLIER",
                    "frog_vga_font_write_glyph",
                    "frog_snake_next_apple",
                    "GAME OVER - R TO RESTART",
                    "for (;;)",
                ),
                "simulation_first": False,
            },
            "dino-game": {
                "source": "dino_game.c",
                "signature": "0x44494e4f",
                "markers": (
                    "FROG RUNNER",
                    "frog_keyboard_input_poll",
                    "event.key == FROG_KEY_SPACE",
                    "frog_keyboard_input_clear",
                    "frog_vga_font_write_glyph",
                    "frog_dino_jump_rows",
                    "CRASH!  R TO RESTART",
                    "for (;;)",
                ),
                "simulation_first": False,
            },
            "tic-tac-toe": {
                "source": "tic_tac_toe.c",
                "signature": "0x54494354",
                "markers": (
                    "FROG TIC-TAC-TOE",
                    "frog_keyboard_input_poll",
                    "frog_console_input_feed_event",
                    "frog_keyboard_input_clear",
                    "frog_tic_winner",
                    "frog_tic_draw_cell",
                    "frog_tic_move_cursor",
                    "frog_joystick_direction",
                    "frog_scanf(\"%15s\"",
                    "MATCH WINNER: ",
                    "for (;;)",
                ),
                "simulation_first": False,
            },
            "tetris-game": {
                "source": "tetris_game.c",
                "signature": "0x54455452",
                "markers": (
                    "FROG TETRIS",
                    "frog_keyboard_input_poll",
                    "frog_console_input_feed_event",
                    "frog_keyboard_input_clear",
                    "frog_tetris_masks",
                    "frog_tetris_clear_lines",
                    "frog_tetris_update_level",
                    "LEVEL 01",
                    "FROG_TETRIS_BLOCK_LEFT_GLYPH",
                    "FROG_TETRIS_GRID_LEFT_GLYPH",
                    "FROG_TETRIS_GHOST_LEFT_GLYPH",
                    "GHOST OUTLINE = LANDING GUIDE",
                    "PRESS ENTER",
                    "for (;;)",
                ),
                "simulation_first": True,
            },
        }
        signatures = set()

        for selector, expected in demos.items():
            manifest_path = (
                frog_builder.REPO_ROOT
                / "src" / "sw" / "assets" / "software_images"
                / f"{selector}.manifest.json"
            )
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            software_test = json.loads((
                frog_builder.REPO_ROOT
                / "src" / "dv" / "rv_cpu" / "tests"
                / f"{selector}.software-test.json"
            ).read_text(encoding="utf-8"))
            source_path = (
                frog_builder.REPO_ROOT
                / "src" / "sw" / "runtime" / expected["source"]
            )
            source = source_path.read_text(encoding="utf-8")
            report = frog_builder.run_software_image(selector, dry_run=True)
            checked_paths = {check["path"] for check in report["checks"]}
            manifest_inputs = {
                *manifest["sources"],
                manifest["linker_script"],
                manifest["memory_map"],
            }

            self.assertTrue(report["ok"], report)
            self.assertEqual(manifest["selector"], selector)
            self.assertEqual(manifest_inputs - checked_paths, set())
            self.assertEqual(
                set(manifest["memory_regions"]),
                {"imem", "dmem", "vga_text", "vga_font"},
            )
            for artifact in (
                "imem_mif", "dmem_mif", "vga_text_mif", "vga_font_mif",
            ):
                self.assertIn(artifact, manifest["artifact_suffixes"])
            self.assertEqual(
                manifest["expected_signature"]["symbol"],
                "frog_demo_signature",
            )
            self.assertEqual(
                manifest["expected_signature"]["value"],
                expected["signature"],
            )
            signature_key = (
                "initialized_signature"
                if selector in {
                    "fpga-demo", "frog-welcome", "snake-game", "dino-game",
                    "tic-tac-toe", "tetris-game"
                }
                else "pass_signature"
            )
            self.assertEqual(software_test["selector"], selector)
            self.assertEqual(
                software_test[signature_key], manifest["expected_signature"]
            )
            self.assertEqual(
                software_test["software_manifest"],
                f"src/sw/assets/software_images/{selector}.manifest.json",
            )
            signatures.add(expected["signature"])
            self.assertIn(
                f"src/sw/runtime/{expected['source']}", manifest["sources"]
            )
            for marker in expected["markers"]:
                self.assertIn(marker, source)

            if selector in {
                "snake-game", "dino-game", "tic-tac-toe", "tetris-game"
            }:
                self.assertEqual(
                    source.count("frog_uart_puts"), 0,
                    f"{selector} output must remain VGA/LED-backed",
                )
                self.assertIn(
                    "src/sw/runtime/keyboard_input.c", manifest["sources"]
                )
                self.assertIn("src/sw/runtime/uart.c", manifest["sources"])

            if selector == "console-demo":
                self.assertIn(
                    "src/sw/runtime/keyboard_input.c", manifest["sources"]
                )
                self.assertIn("src/sw/runtime/uart.c", manifest["sources"])
            if expected["simulation_first"]:
                sim_report = frog_builder.run_software_image_sim(
                    selector, dry_run=True
                )
                self.assertTrue(sim_report["ok"], sim_report)
            else:
                self.assertNotIn(
                    selector, frog_builder.SOFTWARE_IMAGE_SIM_SELECTORS
                )

        self.assertEqual(len(signatures), len(demos))

    def test_gameplay_polish_contracts(self):
        runtime_root = frog_builder.REPO_ROOT / "src" / "sw" / "runtime"
        image_root = (
            frog_builder.REPO_ROOT / "src" / "sw" / "assets"
            / "software_images"
        )
        runner = (runtime_root / "dino_game.c").read_text(encoding="utf-8")
        snake = (runtime_root / "snake_game.c").read_text(encoding="utf-8")
        tetris = (runtime_root / "tetris_game.c").read_text(encoding="utf-8")

        self.assertIn("event.key == FROG_KEY_SPACE", runner)
        self.assertIn("FROG_DINO_CROUCH_GLYPH", runner)
        self.assertIn("FROG_DINO_JUMP_GLYPH", runner)
        self.assertIn("frog_dino_best_score", runner)
        self.assertIn("#define FROG_SNAKE_TICK_DELAY 0x00030000u", snake)
        self.assertIn("FROG_SNAKE_VERTICAL_DELAY_MULTIPLIER 2u", snake)
        self.assertIn("limit *= FROG_SNAKE_VERTICAL_DELAY_MULTIPLIER", snake)
        self.assertIn("FROG_SNAKE_APPLE_B_GLYPH", snake)
        self.assertIn("FROG_SNAKE_HEAD_RIGHT_GLYPH", snake)
        self.assertIn("FROG_SNAKE_HEAD_LEFT_GLYPH", snake)
        self.assertIn("FROG_SNAKE_HEAD_UP_GLYPH", snake)
        self.assertIn("FROG_SNAKE_HEAD_DOWN_GLYPH", snake)
        self.assertIn("CLICK STICK / ENTER TO START", snake)
        self.assertIn("PRESS ENTER TO START", runner)
        self.assertIn("event.key == FROG_KEY_SPACE", tetris)
        self.assertIn("FROG_TETRIS_ACTION_SOFT_DROP_RELEASE", tetris)
        self.assertIn("FROG_TETRIS_ACTION_HARD_DROP_RELEASE", tetris)
        self.assertIn("#define FROG_TETRIS_CELL_WIDTH 2u", tetris)
        self.assertIn("FROG_TETRIS_SOFT_DROP_DIVISOR 4u", tetris)
        self.assertIn("frog_tetris_score += occupied_cells", tetris)
        self.assertIn("if (piece->scored)", tetris)
        self.assertEqual(tetris.count("frog_tetris_score +="), 1)
        self.assertNotIn("frog_tetris_add_drop_points", tetris)
        self.assertIn("FROG_TETRIS_CLEAR_LEFT_GLYPH", tetris)
        self.assertNotIn("FROG_TETRIS_LOCKED_LEFT_GLYPH", tetris)
        self.assertIn("DOTTED GRID = ONE LOGICAL CELL EACH", tetris)
        self.assertIn("frog_tetris_draw_next", tetris)
        self.assertIn("PRESS ENTER", tetris)
        for selector in ("dino-game", "snake-game", "tetris-game"):
            manifest = json.loads((
                image_root / f"{selector}.manifest.json"
            ).read_text(encoding="utf-8"))
            self.assertIn("src/sw/runtime/vga_font.c", manifest["sources"])

    def test_issue208_hello_name_selector_and_source_contracts(self):
        expected = {
            "hello-name": "src/sw/runtime/hello_name_minimal.c",
            "hello-name-explicit": "src/sw/runtime/hello_name_explicit.c",
        }

        for selector, source_path in expected.items():
            manifest = json.loads((
                frog_builder.REPO_ROOT / "src" / "sw" / "assets"
                / "software_images" / f"{selector}.manifest.json"
            ).read_text(encoding="utf-8"))
            software_test = json.loads((
                frog_builder.REPO_ROOT / "src" / "dv" / "rv_cpu" / "tests"
                / f"{selector}.software-test.json"
            ).read_text(encoding="utf-8"))
            source = (frog_builder.REPO_ROOT / source_path).read_text(
                encoding="utf-8"
            )

            self.assertTrue(
                frog_builder.run_software_image(selector, dry_run=True)["ok"]
            )
            self.assertTrue(
                frog_builder.run_software_image_sim(selector, dry_run=True)["ok"]
            )
            self.assertIn(source_path, manifest["sources"])
            self.assertEqual(
                software_test["pass_signature"]["value"], "0x48454c4f"
            )
            self.assertEqual(
                frog_builder.SOFTWARE_IMAGE_SIM_SELECTORS[selector]["testbench"],
                "src/dv/rv_cpu/tests/tb_soc_software_hello_name.sv",
            )

        minimal = (frog_builder.REPO_ROOT / expected["hello-name"]).read_text(
            encoding="utf-8"
        )
        explicit = (
            frog_builder.REPO_ROOT / expected["hello-name-explicit"]
        ).read_text(encoding="utf-8")
        self.assertEqual(minimal.count("#include"), 1)
        self.assertIn("#include <frog/stdio.h>", minimal)
        self.assertIn("frog_printf(\"What is your name? \")", minimal)
        self.assertIn("frog_scanf(\"%15s\", &name)", minimal)
        self.assertNotIn("frog_ps2_", minimal)
        self.assertNotIn("frog_uart_", minimal)

        self.assertNotIn("#include", explicit)
        for marker in (
            "Two flip-flops synchronize asynchronous PS2_CLK",
            "serial-to-parallel register",
            "eight-entry FIFO",
            "APPLICATION_INPUT payload bytes",
            "static int ps2_poll",
            "static int uart_poll",
            "static int keyboard_decode",
            "static int frog_vscanf",
            "char name_bytes[16]",
        ):
            self.assertIn(marker, explicit)

    def test_issue28_level1_software_regression_contracts(self):
        expected = {
            "cpu-software-image-contract": {
                "selector": "c-smoke",
                "builder_action": "-software_image_sim",
                "args": ["-selector", "c-smoke"],
                "runner": "self-hosted",
                "timeout_seconds": 300,
                "required_log_markers": [
                    "SoC software TB summary: selector=c-smoke", "RESULT: PASS",
                ],
            },
            "mmio-basic-soc-software": {
                "selector": "mmio-basic",
                "builder_action": "-software_image_sim",
                "args": ["-selector", "mmio-basic"],
                "runner": "self-hosted",
                "timeout_seconds": 240,
                "required_log_markers": [
                    "SoC software TB summary:", "RESULT: PASS",
                ],
            },
            "vga-pixel-soc-software": {
                "selector": "vga-pixel-smoke",
                "builder_action": "-software_image_sim",
                "args": ["-selector", "vga-pixel-smoke"],
                "runner": "self-hosted",
                "timeout_seconds": 300,
                "required_log_markers": [
                    "SoC software TB summary: selector=vga-pixel-smoke", "RESULT: PASS",
                ],
            },
            "console-demo-soc-software": {
                "selector": "console-demo",
                "builder_action": "-software_image_sim",
                "args": ["-selector", "console-demo"],
                "runner": "self-hosted",
                "timeout_seconds": 240,
                "required_log_markers": [
                    "SoC software TB summary: selector=console-demo", "RESULT: PASS",
                ],
            },
            "hello-name-soc-software": {
                "selector": "hello-name",
                "builder_action": "-software_image_sim",
                "args": ["-selector", "hello-name"],
                "runner": "self-hosted",
                "timeout_seconds": 300,
                "required_log_markers": [
                    "SoC software TB summary: selector=hello-name",
                    "Hello-name input evidence:",
                    "RESULT: PASS",
                ],
            },
            "tetris-game-soc-software": {
                "selector": "tetris-game",
                "builder_action": "-software_image_sim",
                "args": ["-selector", "tetris-game"],
                "runner": "self-hosted",
                "timeout_seconds": 300,
                "required_log_markers": [
                    "SoC software TB summary: selector=tetris-game",
                    "Tetris input evidence:",
                    "RESULT: PASS",
                ],
            },
            "uart-application-input-soc-software": {
                "selector": "uart-application-input",
                "builder_action": "-software_image_sim",
                "args": ["-selector", "uart-application-input"],
                "runner": "self-hosted",
                "timeout_seconds": 300,
                "required_log_markers": [
                    "SoC software TB summary: selector=uart-application-input",
                    "UART application-input evidence:",
                    "RESULT: PASS",
                ],
            },
        }
        manifest = json.loads((
            frog_builder.REPO_ROOT / "cfg" / "ci" / "dv_regressions.json"
        ).read_text(encoding="utf-8"))
        level1 = manifest["levels"]["level1"]
        entries = {test["label"]: test for test in level1["tests"]}

        self.assertEqual(level1["includes"], ["level0"])
        self.assertEqual(len(entries), len(level1["tests"]),
                         "regression labels must be unique")
        for label, expected_fields in expected.items():
            self.assertIn(label, entries)
            actual_fields = {
                field: entries[label][field] for field in expected_fields
            }
            self.assertEqual(actual_fields, expected_fields)

    def test_level1_failure_writes_actionable_diagnostic_reports(self):
        work_root = frog_builder.REPO_ROOT / "workdir"
        work_root.mkdir(exist_ok=True)
        command_result = {
            "ok": False,
            "returncode": 1,
            "timeout": False,
            "output": "error: signature mismatch\nRESULT: FAIL\n",
        }
        with tempfile.TemporaryDirectory(dir=work_root) as temp, \
             mock.patch.object(
                 frog_builder, "_regression_output_root",
                 return_value=Path(temp),
             ), \
             mock.patch.object(
                 frog_builder, "_run_command", return_value=command_result,
             ), \
             mock.patch.object(
                 frog_builder, "_write_builder_log",
                 return_value={
                     "log_path": "workdir/builder-logs/regression_level1_latest.log",
                     "log_latest": "workdir/builder-logs/regression_level1_latest.log",
                 },
             ):
            report = frog_builder.run_regression(
                "level1", label="mmio-basic-soc-software"
            )

            summary_json = Path(temp) / "level1" / "summary.json"
            summary_markdown = Path(temp) / "level1" / "summary.md"
            self.assertTrue(summary_json.is_file())
            self.assertTrue(summary_markdown.is_file())
            stored = json.loads(summary_json.read_text(encoding="utf-8"))
            markdown = summary_markdown.read_text(encoding="utf-8")

        self.assertFalse(report["ok"])
        self.assertEqual(stored["schema"], "frog.regression_summary.v1")
        self.assertEqual(
            stored["counts"],
            {"selected": 1, "executed": 1, "validated": 0, "planned": 0,
             "passed": 0, "failed": 1, "not_run": 0},
        )
        failure = stored["failure"]
        self.assertEqual(failure["test"], "mmio-basic-soc-software")
        self.assertEqual(failure["software_image"], "mmio-basic")
        self.assertIsNone(failure["seed"])
        self.assertEqual(failure["config"], "cfg/ci/dv_regressions.json")
        self.assertEqual(failure["reason"], "signature mismatch")
        self.assertIn("-software_image_sim", failure["command"])
        self.assertIn("mmio-basic-soc-software.log", failure["log"])
        self.assertIn("retire/reference", failure["next_debug_surface"])
        self.assertTrue(any(
            "signature mismatch" in line
            for line in failure["failure_summary"]
        ))
        self.assertIn("## Failure Diagnostics", markdown)
        self.assertIn("**Software image:** `mmio-basic`", markdown)
        self.assertIn("**Next debug surface:**", markdown)
        with mock.patch.dict(os.environ, {"NO_COLOR": "1"}, clear=False):
            text = frog_builder._render_regression_text(report)
        self.assertIn("software image: mmio-basic", text)
        self.assertIn("command:", text)
        self.assertIn("tools/build/frog_builder.py", text)
        self.assertIn("next debug surface:", text)
        self.assertIn("Summary JSON:", text)
        self.assertIn("Summary Markdown:", text)

    def test_regression_environment_failure_overrides_functional_triage(self):
        test = {
            "next_debug_surface": "Inspect RV32I retire/reference mismatches."
        }
        reason = (
            "ModelSim tools vlib/vlog/vsim not found on PATH ;  issue #15 "
            "requires a local install"
        )

        normalized_reason = frog_builder._regression_failure_reason({
            "failure_summary": [f"Reason: {reason}"],
            "returncode": 1,
        })
        guidance = frog_builder._regression_next_debug_surface(
            test, normalized_reason
        )

        self.assertIn("on PATH; issue #15", normalized_reason)
        self.assertIn("ModelSim/Questa installation", guidance)
        self.assertIn("vlib, vlog, and vsim resolve on PATH", guidance)
        self.assertNotIn("retire/reference", guidance)

        with mock.patch.dict(os.environ, {"NO_COLOR": "1"}, clear=False):
            source_log = frog_builder._render_rv32i_smoke_text({
                "ok": False,
                "result": "FAIL",
                "reason": reason,
            })
        self.assertIn("on PATH; issue #15", source_log)
        self.assertNotIn("PATH;issue", source_log)

    def test_captured_environment_failure_is_normalized_before_persistence(self):
        expected = (
            "ModelSim tools vlib/vlog/vsim not found on PATH; issue #15 "
            "directed smoke requires a local ASE/Questa install"
        )
        malformed = (
            "reason: ModelSim tools vlib/vlog/vsim not found onPATH;issue #15 "
            "directed smoke requires a local ASE/Questa install\nRESULT: FAIL\n"
        )
        work_root = frog_builder.REPO_ROOT / "workdir"
        work_root.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=work_root) as temp, \
             mock.patch.object(
                 frog_builder, "_regression_output_root",
                 return_value=Path(temp),
             ), \
             mock.patch.object(
                 frog_builder, "_run_command",
                 return_value={
                     "ok": False, "returncode": 1, "timeout": False,
                     "output": malformed,
                 },
             ), \
             mock.patch.object(
                 frog_builder, "_write_builder_log", return_value={},
             ):
            report = frog_builder.run_regression(
                "level1", label="cpu-rv32i-smoke"
            )
            per_test_log = (
                Path(temp) / "level1" / "cpu-rv32i-smoke.log"
            ).read_text(encoding="utf-8")
            summary_markdown = (
                Path(temp) / "level1" / "summary.md"
            ).read_text(encoding="utf-8")

        stdout = frog_builder._render_regression_text(report)
        self.assertIn("reason: " + expected, per_test_log)
        self.assertEqual(per_test_log.count(expected), 1)
        self.assertEqual(summary_markdown.count(expected), 2)
        self.assertIn(expected, stdout)
        for rendered in (per_test_log, summary_markdown, stdout):
            self.assertNotIn("onPATH", rendered)
            self.assertNotIn("PATH;issue", rendered)

    def test_level1_pass_summary_keeps_log_pointer(self):
        work_root = frog_builder.REPO_ROOT / "workdir"
        work_root.mkdir(exist_ok=True)
        command_result = {
            "ok": True,
            "returncode": 0,
            "timeout": False,
            "output": "FROG DV compile\nRESULT: PASS\n",
        }
        with tempfile.TemporaryDirectory(dir=work_root) as temp, \
             mock.patch.object(
                 frog_builder, "_regression_output_root",
                 return_value=Path(temp),
             ), \
             mock.patch.object(
                 frog_builder, "_run_command", return_value=command_result,
             ), \
             mock.patch.object(
                 frog_builder, "_write_builder_log", return_value={},
             ):
            report = frog_builder.run_regression(
                "level1", label="cpu-dv-compile"
            )
            markdown = (
                Path(temp) / "level1" / "summary.md"
            ).read_text(encoding="utf-8")

        self.assertTrue(report["ok"])
        self.assertEqual(report["counts"]["passed"], 1)
        self.assertEqual(report["counts"]["failed"], 0)
        self.assertIsNone(report["failure"])
        self.assertIn("cpu-dv-compile.log", markdown)
        self.assertNotIn("## Failure Diagnostics", markdown)

    def test_c_smoke_regression_is_executed(self):
        work_root = frog_builder.REPO_ROOT / "workdir"
        work_root.mkdir(exist_ok=True)
        command_result = {
            "ok": True,
            "returncode": 0,
            "timeout": False,
            "output": (
                "SoC software TB summary: selector=c-smoke\n"
                "RESULT: PASS\n"
            ),
        }
        with tempfile.TemporaryDirectory(dir=work_root) as temp, \
             mock.patch.object(
                 frog_builder, "_regression_output_root",
                 return_value=Path(temp),
             ), \
             mock.patch.object(
                 frog_builder, "_run_command", return_value=command_result,
             ), \
             mock.patch.object(
                 frog_builder, "_write_builder_log", return_value={},
             ):
            report = frog_builder.run_regression(
                "level1", label="cpu-software-image-contract"
            )

        self.assertTrue(report["ok"], report)
        self.assertEqual(report["tests"][0]["result"], "PASS")
        counts = report["counts"]
        self.assertEqual(counts["executed"], 1)
        self.assertEqual(counts["validated"], 0)
        self.assertEqual(counts["passed"], 1)
        self.assertEqual(counts["failed"], 0)
        rendered = frog_builder._render_regression_text(report)
        self.assertIn("executed=1 validated=0 passed=1 failed=0", rendered)
        self.assertIn("tests: selected=1 PASS=1", rendered)

    def test_level1_fail_fast_counts_unreached_tests(self):
        work_root = frog_builder.REPO_ROOT / "workdir"
        work_root.mkdir(exist_ok=True)
        command_result = {
            "ok": False,
            "returncode": 1,
            "timeout": False,
            "output": "error: first test failed\nRESULT: FAIL\n",
        }
        with tempfile.TemporaryDirectory(dir=work_root) as temp, \
             mock.patch.object(
                 frog_builder, "_regression_output_root",
                 return_value=Path(temp),
             ), \
             mock.patch.object(
                 frog_builder, "_run_command", return_value=command_result,
             ), \
             mock.patch.object(
                 frog_builder, "_write_builder_log", return_value={},
             ):
            report = frog_builder.run_regression("level1")

        selected = frog_builder._regression_tests_for_level(
            frog_builder._load_regression_manifest(), "level1"
        )
        self.assertEqual(report["counts"]["selected"], len(selected))
        self.assertEqual(report["counts"]["executed"], 1)
        self.assertEqual(report["counts"]["failed"], 1)
        self.assertEqual(report["counts"]["not_run"], len(selected) - 1)
        self.assertEqual(len(report["tests"]), 1)
        self.assertEqual(len(report["not_run_labels"]), len(selected) - 1)
        self.assertEqual(report["not_run_labels"][0], "mmio-register-smoke")
        rendered = frog_builder._render_regression_text(report)
        for label in report["not_run_labels"]:
            self.assertIn(label, rendered)
        self.assertGreaterEqual(rendered.count("NOT_RUN (fail-fast)"), 1)

    def test_level1_dry_run_writes_no_summary_or_logs(self):
        work_root = frog_builder.REPO_ROOT / "workdir"
        work_root.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=work_root) as temp, \
             mock.patch.object(
                 frog_builder, "_regression_output_root",
                 return_value=Path(temp),
             ):
            report = frog_builder.run_regression("level1", dry_run=True)
            self.assertFalse((Path(temp) / "level1").exists())

        selected = frog_builder._regression_tests_for_level(
            frog_builder._load_regression_manifest(), "level1"
        )
        self.assertTrue(report["ok"])
        self.assertEqual(report["result"], "planned")
        self.assertEqual(report["counts"]["planned"], len(selected))
        self.assertNotIn("summary_json", report)
    def test_level2_wsl_dry_run_forwards_backend_to_software_children(self):
        report = frog_builder.run_regression(
            "level2", dry_run=True, toolchain_backend="wsl"
        )

        self.assertTrue(report["ok"], report)
        self.assertEqual(report["toolchain_backend"], "wsl")
        software_children = [
            item for item in report["tests"]
            if item["builder_action"] in (
                "-software_image_sim", "-rv32i_conformance"
            )
        ]
        self.assertTrue(software_children)
        for item in software_children:
            self.assertIn("-software_toolchain", item["command"])
            self.assertEqual(item["command"][-2:], ["-software_toolchain", "wsl"])


    def test_regression_budgets_cover_every_selected_timeout(self):
        manifest = frog_builder._load_regression_manifest()
        for level in ("level0", "level1"):
            selected = frog_builder._regression_tests_for_level(manifest, level)
            required = sum(test["timeout_seconds"] for test in selected)
            self.assertGreaterEqual(
                manifest["levels"][level]["runtime_budget_seconds"], required
            )

    def test_issue130_csr_action_and_selectors_are_focused_and_planned(self):
        csr = frog_builder.run_csr_smoke(dry_run=True)
        image = frog_builder.run_software_image(
            "illegal-trap-runtime", dry_run=True
        )
        simulation = frog_builder.run_software_image_sim(
            "illegal-trap-runtime", dry_run=True
        )
        self.assertTrue(csr["ok"], csr)
        self.assertEqual(csr["result"], "planned")
        self.assertTrue(image["ok"], image)
        self.assertEqual(image["compiler"], "not-run")
        self.assertTrue(simulation["ok"], simulation)
        self.assertEqual(simulation["mode"], "soc-simulation")
        self.assertEqual(simulation["commands"], [])

    def test_software_sim_uses_only_verified_split_host_fallback(self):
        planned = frog_builder.run_software_image(
            "illegal-trap-runtime", dry_run=True
        )
        missing = {"ok": False, "compiler": "not-found",
                   "reason": "toolchain unavailable"}
        verified = {"ok": True, "compiler": "prebuilt",
                    "reason": "hashes verified", "artifacts": {}}
        with mock.patch.object(
            frog_builder, "run_software_image",
            side_effect=[planned, missing],
        ), mock.patch.object(
            frog_builder, "_verified_prebuilt_software_image",
            return_value=verified,
        ), mock.patch.object(
            frog_builder.shutil, "which", return_value=None,
        ):
            report = frog_builder.run_software_image_sim(
                "illegal-trap-runtime"
            )
        self.assertTrue(report["split_host_fallback"])
        self.assertEqual(report["software_image"]["compiler"], "prebuilt")
        self.assertFalse(report["ok"])
        self.assertIn("ModelSim", report["reason"])

    def test_binary_readmemh_preserves_target_little_endian_words(self):
        self.assertEqual(
            frog_builder._binary_readmemh(bytes.fromhex("1300000093a000"), 4),
            "00000013\n0000a093\n",
        )
        self.assertEqual(
            frog_builder._binary_readmemh(bytes.fromhex("007ea5"), 1),
            "00\n7e\na5\n",
        )

    def test_mmio_software_sim_dry_run_is_planned_not_simulated(self):
        report = frog_builder.run_software_image_sim("mmio-basic", dry_run=True)

        self.assertTrue(report["ok"], report)
        self.assertEqual(report["mode"], "soc-simulation")
        self.assertEqual(report["simulator"], "not-run")
        self.assertEqual(report["result"], "planned")
        self.assertEqual(report["commands"], [])
        self.assertEqual(report["written"], [])

    def test_prebuilt_image_rejects_stale_or_substituted_inputs(self):
        output_root = frog_builder.REPO_ROOT / "workdir"
        output_root.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=output_root) as temp:
            temp_root = Path(temp)
            source = temp_root / "source.c"
            binary = temp_root / "memory.bin"
            generated_path = temp_root / "image.json"
            selector_path = temp_root / "selector.json"
            cfg_dir = temp_root / "cfg"
            schema_dir = cfg_dir / "schema"
            schema_dir.mkdir(parents=True)
            include_dir = temp_root / "src" / "sw" / "include" / "frog"
            include_dir.mkdir(parents=True)
            memory_map_path = cfg_dir / "memory_map.yaml"
            memory_map_text = (
                frog_builder.REPO_ROOT / "cfg" / "memory_map.yaml"
            ).read_text(encoding="utf-8")
            memory_map_path.write_text(memory_map_text, encoding="utf-8")
            (schema_dir / "memory_map.schema.json").write_text(
                (frog_builder.REPO_ROOT / "cfg" / "schema" /
                 "memory_map.schema.json").read_text(encoding="utf-8"),
                encoding="utf-8",
            )
            linker_path = temp_root / "frog.ld"
            linker_path.write_text("SECTIONS {}\n", encoding="utf-8")
            header_path = include_dir / "mmio.h"
            header_path.write_text("#define CURRENT 1\n", encoding="utf-8")

            source.write_text("current\n", encoding="utf-8")
            binary.write_bytes(bytes.fromhex("13000000"))
            source_record = {
                "path": "source.c",
                "sha256": frog_builder._sha256_path(source),
            }
            artifact_record = {
                "path": "memory.bin",
                "sha256": frog_builder._sha256_path(binary),
            }
            selector_path.write_text(json.dumps({
                "schema": "frog.software_image.v1",
                "selector": "mmio-basic",
                "architecture": "rv32i",
                "abi": "ilp32",
                "entry": "_start",
                "sources": ["source.c"],
                "linker_script": "frog.ld",
                "memory_map": "cfg/memory_map.yaml",
            }), encoding="utf-8")
            model = frog_builder.memory_map.load_repo_model(temp_root)
            dependency_records = [
                {
                    "path": relative_path,
                    "sha256": frog_builder._sha256_path(
                        temp_root / relative_path
                    ),
                }
                for relative_path in (
                    "selector.json",
                    "frog.ld",
                    "cfg/memory_map.yaml",
                    "src/sw/include/frog/mmio.h",
                )
            ]
            generated_path.write_text(json.dumps({
                "schema": "frog.generated_software_image.v1",
                "status": "success",
                "selector": "mmio-basic",
                "sources": [source_record],
                "dependencies": dependency_records,
                "isa": "rv32i",
                "abi": "ilp32",
                "entry": "_start",
                "linker_script": "frog.ld",
                "memory_map": "cfg/memory_map.yaml",
                "memory_map_schema": frog_builder.memory_map.MODEL_SCHEMA,
                "memory_map_sha256": model.canonical_sha256,
                "artifacts": {
                    name: artifact_record
                    for name in (
                        "imem_bin", "dmem_bin", "vga_text_bin", "vga_font_bin"
                    )
                },
            }), encoding="utf-8")
            planned = {
                "ok": True,
                "checks": [],
                "artifacts": {
                    "image_manifest": "image.json",
                    "imem_bin": "memory.bin",
                    "dmem_bin": "memory.bin",
                    "vga_text_bin": "memory.bin",
                    "vga_font_bin": "memory.bin",
                },
                "written": [],
                "commands": [],
                "compiler": "not-run",
                "reason": "planned",
            }
            with mock.patch.object(frog_builder, "REPO_ROOT", temp_root), \
                 mock.patch.dict(
                     frog_builder.SOFTWARE_IMAGE_SELECTORS,
                     {"mmio-basic": {"manifest": "selector.json"}},
                     clear=True,
                 ), \
                 mock.patch.object(
                     frog_builder, "run_software_image", return_value=planned
                 ):
                valid = frog_builder._verified_prebuilt_software_image(
                    "mmio-basic"
                )
                source.write_text("stale\n", encoding="utf-8")
                stale = frog_builder._verified_prebuilt_software_image(
                    "mmio-basic"
                )
                source.write_text("current\n", encoding="utf-8")
                header_path.write_text("#define CURRENT 2\n", encoding="utf-8")
                stale_header = frog_builder._verified_prebuilt_software_image(
                    "mmio-basic"
                )
                header_path.write_text("#define CURRENT 1\n", encoding="utf-8")
                linker_path.write_text("SECTIONS { . = 4; }\n", encoding="utf-8")
                stale_linker = frog_builder._verified_prebuilt_software_image(
                    "mmio-basic"
                )
                linker_path.write_text("SECTIONS {}\n", encoding="utf-8")
                changed_map = memory_map_text.replace(
                    "Data memory region.", "Changed data memory region."
                )
                memory_map_path.write_text(changed_map, encoding="utf-8")
                stale_memory_map = frog_builder._verified_prebuilt_software_image(
                    "mmio-basic"
                )
                memory_map_path.write_text(memory_map_text, encoding="utf-8")
                generated = json.loads(generated_path.read_text(encoding="utf-8"))
                generated["artifacts"]["imem_bin"]["path"] = "substitute.bin"
                substitute = temp_root / "substitute.bin"
                substitute.write_bytes(binary.read_bytes())
                generated["artifacts"]["imem_bin"]["sha256"] = (
                    frog_builder._sha256_path(substitute)
                )
                generated_path.write_text(json.dumps(generated), encoding="utf-8")
                substituted = frog_builder._verified_prebuilt_software_image(
                    "mmio-basic"
                )

        self.assertTrue(valid["ok"], valid)
        self.assertFalse(stale["ok"], stale)
        self.assertIn("source hash mismatch", stale["reason"])
        for stale_dependency in (stale_header, stale_linker, stale_memory_map):
            self.assertFalse(stale_dependency["ok"], stale_dependency)
        self.assertIn("dependency hash mismatch", stale_header["reason"])
        self.assertIn("dependency hash mismatch", stale_linker["reason"])
        self.assertIn("memory-map hash", stale_memory_map["reason"])
        self.assertFalse(substituted["ok"], substituted)
        self.assertIn("artifact imem_bin path does not match planned output",
                      substituted["reason"])

    def test_image_unit_metadata_handles_partial_little_endian_units(self):
        self.assertEqual(
            frog_builder._image_unit_metadata(bytes.fromhex("78563412a5"), 4),
            (2, 0x12345678, 0x000000A5),
        )
        with self.assertRaises(ValueError):
            frog_builder._image_unit_metadata(b"", 4)
        with self.assertRaises(ValueError):
            frog_builder._image_unit_metadata(b"a", 0)

    @mock.patch.object(frog_builder, "_attach_sim_log")
    @mock.patch.object(frog_builder.shutil, "which", side_effect=lambda name: name)
    @mock.patch.object(frog_builder, "_run_command")
    def test_mmio_software_sim_runs_generated_image(
        self, run_command, _which, _attach_sim_log
    ):
        run_command.side_effect = [
            {"command": ["vlib"], "returncode": 0, "output": "", "ok": True},
            {"command": ["vlog"], "returncode": 0, "output": "", "ok": True},
            {
                "command": ["vsim"],
                "returncode": 0,
                "output": (
                    "SoC software TB summary: selector=mmio-basic "
                    "retires=87 reference_checks=87 image_load_checks=4 "
                    "platform_checks=10 errors=0\nRESULT: PASS\n"
                ),
                "ok": True,
            },
        ]
        output_root = frog_builder.REPO_ROOT / "workdir"
        output_root.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=output_root) as temp:
            temp_root = Path(temp)
            artifacts = {}
            for region, data in {
                "imem": bytes.fromhex("13000000"),
                "dmem": bytes.fromhex("00000000"),
                "vga_text": bytes.fromhex("00"),
                "vga_font": bytes.fromhex("007e"),
            }.items():
                path = temp_root / f"{region}.bin"
                path.write_bytes(data)
                artifacts[f"{region}_bin"] = path.relative_to(
                    frog_builder.REPO_ROOT
                ).as_posix()
            manifest_path = temp_root / "image.json"
            manifest_path.write_text("{}", encoding="utf-8")
            artifacts["image_manifest"] = manifest_path.relative_to(
                frog_builder.REPO_ROOT).as_posix()
            image_report = {
                "ok": True,
                "artifacts": artifacts,
                "compiler": "mock",
                "reason": "mock image",
            }
            with mock.patch.object(
                frog_builder, "run_software_image", return_value=image_report
            ), mock.patch.object(
                frog_builder, "_verified_prebuilt_software_image",
                return_value={"ok": True, "reason": "hashes verified"},
            ):
                report = frog_builder.run_software_image_sim("mmio-basic")

        self.assertTrue(report["ok"], report)
        self.assertEqual(report["simulator"], "modelsim")
        self.assertEqual(report["result"], "PASS")
        self.assertEqual(len(report["commands"]), 3)
        self.assertIn("+IMEM_INITIAL_WORD=00000013",
                      run_command.call_args_list[2].args[0])
        self.assertIn("+IMEM_LOADED_WORDS=1",
                      run_command.call_args_list[2].args[0])
        self.assertIn("+FONT_LAST_VALUE=7e",
                      run_command.call_args_list[2].args[0])
        simulate_command = run_command.call_args_list[2].args[0]
        self.assertIn("-lib", simulate_command)
        self.assertNotIn("-work", simulate_command)
        self.assertEqual(simulate_command[simulate_command.index("-lib") + 1], "work")
        _attach_sim_log.assert_called_once()

    def test_fresh_software_image_must_pass_generated_manifest_verification(self):
        image_report = {
            "ok": True,
            "artifacts": {},
            "compiler": "mock",
            "reason": "mock image",
        }
        with mock.patch.object(
            frog_builder, "run_software_image", return_value=image_report
        ), mock.patch.object(
            frog_builder, "_verified_prebuilt_software_image",
            return_value={"ok": False, "reason": "dependency hash mismatch"},
        ), mock.patch.object(
            frog_builder, "_run_command"
        ) as run_command:
            report = frog_builder.run_software_image_sim("mmio-basic")

        self.assertFalse(report["ok"])
        self.assertIn("generated software image verification failed", report["reason"])
        self.assertIn("dependency hash mismatch", report["reason"])
        run_command.assert_not_called()

    def _assert_host_c_test(self, source_name):
        compiler = next(
            (path for name in ("cc", "gcc", "clang")
             if (path := shutil.which(name)) is not None),
            None,
        )
        if compiler is None:
            self.skipTest("host C compiler not on PATH")

        workdir = frog_builder.REPO_ROOT / "workdir"
        workdir.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=workdir) as temp:
            executable = Path(temp) / (
                Path(source_name).stem + (".exe" if os.name == "nt" else "")
            )
            compile_result = subprocess.run(
                [
                    compiler,
                    "-std=c11",
                    "-Wall",
                    "-Wextra",
                    "-Werror",
                    f"-I{frog_builder.REPO_ROOT / 'src' / 'sw' / 'include'}",
                    str(
                        frog_builder.REPO_ROOT
                        / "tools" / "build" / source_name
                    ),
                    "-o",
                    str(executable),
                ],
                cwd=frog_builder.REPO_ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(
                compile_result.returncode,
                0,
                compile_result.stdout + compile_result.stderr,
            )
            run_result = subprocess.run(
                [str(executable)],
                cwd=frog_builder.REPO_ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(
                run_result.returncode,
                0,
                run_result.stdout + run_result.stderr,
            )

    def test_platform_library_behaviors_execute_on_host(self):
        self._assert_host_c_test("platform_library_host_test.c")

    def test_software_demo_behaviors_execute_on_host(self):
        self._assert_host_c_test("software_demo_host_test.c")

    def test_vga_font_defines_complete_cp437_table_and_matching_drawings(self):
        font_source = (
            frog_builder.REPO_ROOT / "src" / "sw" / "assets" / "frog_font_cp437.c"
        ).read_text(encoding="utf-8")
        glyph_matches = list(
            re.finditer(r"^\s*// 0x([0-9a-fA-F]{2})(?:\s|$)", font_source, re.MULTILINE)
        )

        self.assertEqual(
            [int(match.group(1), 16) for match in glyph_matches], list(range(256))
        )
        self.assertIn(
            "frog_font_cp437_words[FROG_VGA_FONT_WORDS]", font_source
        )

        for glyph_index, match in enumerate(glyph_matches):
            block_end = (
                glyph_matches[glyph_index + 1].start()
                if glyph_index + 1 < len(glyph_matches)
                else font_source.index("};", match.end())
            )
            glyph_block = font_source[match.end():block_end]
            packed_words = [
                int(word, 16)
                for word in re.findall(
                    r"^\s*0x([0-9a-fA-F]{8})u,?", glyph_block, re.MULTILINE
                )
            ]
            row_comments = re.findall(
                r"// ([0-9]{2}): ([.#]{8})", glyph_block
            )

            self.assertEqual(len(packed_words), 4, f"glyph 0x{glyph_index:02X}")
            self.assertEqual(
                [int(row) for row, _ in row_comments],
                list(range(16)),
                f"glyph 0x{glyph_index:02X}",
            )

            packed_rows = [
                (word >> (byte_index * 8)) & 0xFF
                for word in packed_words
                for byte_index in range(4)
            ]
            drawn_rows = [drawing for _, drawing in row_comments]
            expected_drawings = [
                "".join(
                    "#" if row_byte & (1 << bit_index) else "."
                    for bit_index in range(8)
                )
                for row_byte in packed_rows
            ]
            self.assertEqual(
                drawn_rows, expected_drawings, f"glyph 0x{glyph_index:02X}"
            )
            if glyph_index == ord("F"):
                self.assertEqual(drawn_rows[4], ".#......")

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
