"""Focused tests for the FROG builder regression runner."""

import os
import re
import subprocess
import unittest
from unittest import mock

from tools.build import frog_builder


class BuilderUxTests(unittest.TestCase):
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
            "reason": "directed tb_uart_debug_smoke completed",
            "checks": [
                {"path": "src/dv/uart_ctrl/tb/tb_uart_debug_smoke.sv", "ok": True, "missing": []},
            ],
            "commands": [
                {"command": ["vsim", "-c", "tb_uart_debug_smoke"], "ok": True},
            ],
            "tb_summary_lines": [
                "UART debug TB summary: observed=11 pass=11 fail=0",
            ],
            "log_latest": "workdir/builder-logs/uart_debug_smoke_latest.log",
        }
        with mock.patch.dict(os.environ, {"NO_COLOR": "1"}, clear=False):
            text = frog_builder._render_uart_debug_smoke_text(report)
        self.assertIn("UART debug TB summary:", text)
        self.assertIn("RESULT: PASS", text)
        self.assertIn("Log: workdir/builder-logs/uart_debug_smoke_latest.log", text)

    def test_regression_text_summarizes_pass_fail_without_noise(self):
        report = {
            "level": "level0",
            "ok": False,
            "result": "FAIL",
            "tests": [
                {
                    "label": "uart-debug-smoke",
                    "selector": "uart-debug-smoke",
                    "runner": "self-hosted",
                    "result": "PASS",
                    "ok": True,
                    "log": "workdir/regression/level0/uart-debug-smoke.log",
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
        }
        with mock.patch.dict(os.environ, {"NO_COLOR": "1"}, clear=False):
            text = frog_builder._render_regression_text(report)
        self.assertIn("tests: 1/2 FAIL", text)
        self.assertIn("uart-debug-smoke", text)
        self.assertIn("mmio-register-smoke", text)
        self.assertIn("missing markers: MMIO TB summary:", text)
        self.assertIn("log: workdir/regression/level0/mmio-register-smoke.log", text)
        self.assertNotIn("command:", text)
        self.assertNotIn("output tail:", text)
        self.assertIn("Log: workdir/builder-logs/regression_level0_latest.log", text)
        self.assertIn("RESULT: FAIL", text)


class RegressionRunnerTests(unittest.TestCase):
    def test_fibonacci_cpu_smoke_dry_run_validates_execution_plan(self):
        report = frog_builder.run_fibonacci_cpu_smoke(dry_run=True)

        self.assertTrue(report["ok"])
        self.assertEqual(report["result"], "planned")
        self.assertEqual(report["simulator"], "not-run")

    def test_fibonacci_cpu_smoke_is_registered_for_level0(self):
        manifest = frog_builder._load_regression_manifest()
        tests = frog_builder._regression_tests_for_level(manifest, "level0")
        selected = [test for test in tests if test["label"] == "cpu-fibonacci-c-smoke"]

        self.assertEqual(len(selected), 1)
        self.assertEqual(selected[0]["builder_action"], "-fibonacci_cpu_smoke")

    def test_binary_to_readmemh_uses_little_endian_words(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "image.bin"
            destination = Path(temp) / "image.hex"
            source.write_bytes(bytes.fromhex("030000004f424946"))
            frog_builder._binary_to_readmemh(source, destination)
            self.assertEqual(destination.read_text(encoding="ascii"),
                             "00000003\n4649424f\n")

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

    @mock.patch.object(frog_builder.shutil, "which", side_effect=lambda name: name)
    @mock.patch.object(frog_builder, "_run_command")
    def test_uart_debug_smoke_compiles_complete_source_list(self, run_command, _which):
        run_command.return_value = {
            "ok": True, "returncode": 0, "timeout": False,
            "output": "UART debug TB summary:\nRESULT: PASS\n",
        }
        report = frog_builder.run_uart_debug_smoke()
        self.assertTrue(report["ok"])
        compile_command = run_command.call_args_list[1].args[0]

        for source in ("uart_ctrl_rx.sv", "uart_ctrl_tx.sv",
                       "uart_ctrl_packet_rx.sv", "uart_ctrl_packet_tx.sv",
                       "uart_ctrl.sv", "rv_uart_debug_ctrl.sv"):
            self.assertTrue(any(str(item).endswith(source)
                                for item in compile_command), source)

    @mock.patch.object(frog_builder.shutil, "which", side_effect=lambda name: name)
    @mock.patch.object(frog_builder, "_run_command")
    def test_uart_debug_smoke_fails_without_pass_marker(self, run_command, _which):
        run_command.return_value = {
            "ok": True, "returncode": 0, "timeout": False,
            "output": "simulator exited without testbench summary\n",
        }
        report = frog_builder.run_uart_debug_smoke()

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

    def test_c_smoke_calls_mmio_api_exercise(self):
        source = (
            frog_builder.REPO_ROOT / "src" / "sw" / "runtime" / "c_smoke.c"
        ).read_text(encoding="utf-8")
        mmio_source = (
            frog_builder.REPO_ROOT / "src" / "sw" / "runtime" / "mmio_api_smoke.c"
        ).read_text(encoding="utf-8")
        manifest = (
            frog_builder.REPO_ROOT
            / "src" / "sw" / "assets" / "software_images"
            / "c-smoke.manifest.json"
        ).read_text(encoding="utf-8")

        self.assertIn("frog_mmio_api_smoke();", source)
        self.assertIn('"src/sw/runtime/mmio_api_smoke.c"', manifest)
        self.assertIn("frog_vga_text_color_write", mmio_source)
        self.assertIn("frog_vga_status_read", mmio_source)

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
                    for bit_index in range(7, -1, -1)
                )
                for row_byte in packed_rows
            ]
            self.assertEqual(
                drawn_rows, expected_drawings, f"glyph 0x{glyph_index:02X}"
            )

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
