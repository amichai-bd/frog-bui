"""Tests for the builder-owned Quartus synthesis and full-compile flow."""

import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from tools.build import fpga_program, frog_builder, memory_map, quartus_flow


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class QuartusFlowTests(unittest.TestCase):
    @staticmethod
    def _ram_summary():
        bindings = [
            (
                "rv_imem:u_rv_imem|frog_quartus_imem:u_frog_quartus_imem|"
                "altsyncram:u_altsyncram|",
                "mif/frog_cpu_de10_lite.imem.mif",
            ),
            (
                "rv_dmem_ram:u_rv_dmem_ram|frog_quartus_dmem:u_frog_quartus_dmem|"
                "altsyncram:u_altsyncram|",
                "mif/frog_cpu_de10_lite.dmem.mif",
            ),
        ]
        bindings.extend(
            (
                f"rv_{memory}_mem_wrap:u_rv_{memory}_mem_wrap|"
                f"rv_{memory}_ram:u_rv_{memory}_ram|"
                "frog_quartus_vga_ram:u_frog_quartus_vga_ram|"
                f"frog_quartus_vga_lane:u_lane{lane}|"
                "altsyncram:u_altsyncram|",
                f"mif/frog_cpu_de10_lite.{memory}.lane{lane}.mif",
            )
            for memory in ("vga_text", "vga_font")
            for lane in range(4)
        )
        return "\n".join(
            f"; {hierarchy}generated:auto_generated|ALTSYNCRAM ; AUTO ; {path} ;"
            for hierarchy, path in bindings
        ) + "\n"

    @staticmethod
    def _reload_mif_output(missing=None):
        paths = [
            "mif/frog_cpu_de10_lite.imem.mif",
            "mif/frog_cpu_de10_lite.dmem.mif",
        ]
        paths.extend(
            f"mif/frog_cpu_de10_lite.{memory}.lane{lane}.mif"
            for memory in ("vga_text", "vga_font")
            for lane in range(4)
        )
        return "\n".join(
            f"Info (39025): Processed Memory Initialization File {path}"
            for path in paths if path != missing
        ) + "\n"

    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.addCleanup(self.tempdir.cleanup)
        self.repo = Path(self.tempdir.name)
        self.contract_model = memory_map.load_repo_model(
            Path(__file__).resolve().parents[2]
        )
        model_patch = mock.patch.object(
            quartus_flow.memory_map,
            "load_repo_model",
            return_value=self.contract_model,
        )
        model_patch.start()
        self.addCleanup(model_patch.stop)
        self.board = self.repo / "src" / "fpga" / "rv_cpu" / "de10_lite"
        self.board.mkdir(parents=True)
        rtl = self.repo / "src" / "rtl"
        (rtl / "common").mkdir(parents=True)
        (rtl / "common" / "macros.svh").write_text(
            "`define FROG_TEST_MACRO\n", encoding="utf-8"
        )
        (rtl / "pkg.sv").write_text("package pkg; endpackage\n", encoding="utf-8")
        (self.board / "top.sv").write_text(
            '`include "../../../rtl/common/macros.svh"\nmodule top; endmodule\n',
            encoding="utf-8",
        )
        bindings = {
            "imem": ("rv_imem.sv", "frog_quartus_imem"),
            "dmem": ("rv_dmem_ram.sv", "frog_quartus_dmem"),
            "vga_text": ("rv_vga_text_ram.sv", "frog_quartus_vga_ram"),
            "vga_font": ("rv_vga_font_ram.sv", "frog_quartus_vga_ram"),
        }
        for memory, (name, primitive) in bindings.items():
            if memory.startswith("vga_"):
                parameters = ",\n".join(
                    f'    .INIT_FILE_{lane}  ("mif/frog_cpu_de10_lite.{memory}.lane{lane}.mif")'
                    for lane in range(4)
                )
            else:
                parameters = (
                    f'    .INIT_FILE  ("mif/frog_cpu_de10_lite.{memory}.mif")'
                )
            (rtl / name).write_text(
                f"module {name[:-3]}; {primitive} #(\n{parameters}\n"
                ") u_ram (); endmodule\n",
                encoding="utf-8",
            )
        (self.board / "frog_cpu_de10_lite.qpf").write_text(
            'PROJECT_REVISION = "frog_cpu_de10_lite"\n', encoding="utf-8"
        )
        (self.board / "frog_cpu_de10_lite.qsf").write_text(
            "\n".join([
                "set_global_assignment -name SYSTEMVERILOG_FILE top.sv",
                "set_global_assignment -name SYSTEMVERILOG_FILE ../../../rtl/pkg.sv",
                'set_global_assignment -name INTERNAL_FLASH_UPDATE_MODE "SINGLE IMAGE WITH ERAM"',
                "set_global_assignment -name PROJECT_OUTPUT_DIRECTORY output_files",
                "",
            ]),
            encoding="utf-8",
        )
        (self.board / "frog_cpu_de10_lite.sdc").write_text(
            "create_clock -period 20.0 clk\n", encoding="utf-8"
        )
        (self.board / "build.yaml").write_text(
            """schema: frog.fpga_board.v1
board: de10_lite
device: 10M50DAF484C7G
project: frog_cpu_de10_lite
top: frog_cpu_de10_lite_top
project_files:
  qpf: frog_cpu_de10_lite.qpf
  qsf: frog_cpu_de10_lite.qsf
  sdc: frog_cpu_de10_lite.sdc
clock_contract:
  pixel_hz: 25000000
software_image:
  default_selector: frog-welcome
  manifest_schema: frog.generated_software_image.v1
  required_memories: [imem, dmem, vga_text, vga_font]
  init_bindings:
    imem:
      source: src/rtl/rv_imem.sv
      primitive: frog_quartus_imem
      init_file: mif/frog_cpu_de10_lite.imem.mif
      ram_summary_hierarchies: [rv_imem:u_rv_imem|frog_quartus_imem:u_frog_quartus_imem|altsyncram:u_altsyncram|]
    dmem:
      source: src/rtl/rv_dmem_ram.sv
      primitive: frog_quartus_dmem
      init_file: mif/frog_cpu_de10_lite.dmem.mif
      ram_summary_hierarchies: [rv_dmem_ram:u_rv_dmem_ram|frog_quartus_dmem:u_frog_quartus_dmem|altsyncram:u_altsyncram|]
    vga_text:
      source: src/rtl/rv_vga_text_ram.sv
      primitive: frog_quartus_vga_ram
      init_file: mif/frog_cpu_de10_lite.vga_text.mif
      lane_init_files: [mif/frog_cpu_de10_lite.vga_text.lane0.mif, mif/frog_cpu_de10_lite.vga_text.lane1.mif, mif/frog_cpu_de10_lite.vga_text.lane2.mif, mif/frog_cpu_de10_lite.vga_text.lane3.mif]
      ram_summary_hierarchies: [rv_vga_text_mem_wrap:u_rv_vga_text_mem_wrap|rv_vga_text_ram:u_rv_vga_text_ram|frog_quartus_vga_ram:u_frog_quartus_vga_ram|frog_quartus_vga_lane:u_lane0|altsyncram:u_altsyncram|, rv_vga_text_mem_wrap:u_rv_vga_text_mem_wrap|rv_vga_text_ram:u_rv_vga_text_ram|frog_quartus_vga_ram:u_frog_quartus_vga_ram|frog_quartus_vga_lane:u_lane1|altsyncram:u_altsyncram|, rv_vga_text_mem_wrap:u_rv_vga_text_mem_wrap|rv_vga_text_ram:u_rv_vga_text_ram|frog_quartus_vga_ram:u_frog_quartus_vga_ram|frog_quartus_vga_lane:u_lane2|altsyncram:u_altsyncram|, rv_vga_text_mem_wrap:u_rv_vga_text_mem_wrap|rv_vga_text_ram:u_rv_vga_text_ram|frog_quartus_vga_ram:u_frog_quartus_vga_ram|frog_quartus_vga_lane:u_lane3|altsyncram:u_altsyncram|]
    vga_font:
      source: src/rtl/rv_vga_font_ram.sv
      primitive: frog_quartus_vga_ram
      init_file: mif/frog_cpu_de10_lite.vga_font.mif
      lane_init_files: [mif/frog_cpu_de10_lite.vga_font.lane0.mif, mif/frog_cpu_de10_lite.vga_font.lane1.mif, mif/frog_cpu_de10_lite.vga_font.lane2.mif, mif/frog_cpu_de10_lite.vga_font.lane3.mif]
      ram_summary_hierarchies: [rv_vga_font_mem_wrap:u_rv_vga_font_mem_wrap|rv_vga_font_ram:u_rv_vga_font_ram|frog_quartus_vga_ram:u_frog_quartus_vga_ram|frog_quartus_vga_lane:u_lane0|altsyncram:u_altsyncram|, rv_vga_font_mem_wrap:u_rv_vga_font_mem_wrap|rv_vga_font_ram:u_rv_vga_font_ram|frog_quartus_vga_ram:u_frog_quartus_vga_ram|frog_quartus_vga_lane:u_lane1|altsyncram:u_altsyncram|, rv_vga_font_mem_wrap:u_rv_vga_font_mem_wrap|rv_vga_font_ram:u_rv_vga_font_ram|frog_quartus_vga_ram:u_frog_quartus_vga_ram|frog_quartus_vga_lane:u_lane2|altsyncram:u_altsyncram|, rv_vga_font_mem_wrap:u_rv_vga_font_mem_wrap|rv_vga_font_ram:u_rv_vga_font_ram|frog_quartus_vga_ram:u_frog_quartus_vga_ram|frog_quartus_vga_lane:u_lane3|altsyncram:u_altsyncram|]
flows:
  quartus_synth:
    tool: quartus_map
    runner: self-hosted
    output_subdir: quartus_synth
    required_outputs: [frog_cpu_de10_lite.map.rpt]
  quartus_full_compile:
    tool: quartus_sh
    runner: self-hosted
    output_subdir: quartus_full_compile
    required_outputs: [frog_cpu_de10_lite.map.rpt, frog_cpu_de10_lite.fit.rpt, frog_cpu_de10_lite.sta.rpt, frog_cpu_de10_lite.flow.rpt, frog_cpu_de10_lite.sof]
  mif_reload:
    tool: quartus_cdb
    assembler: quartus_asm
    base_flow: quartus_full_compile
    runner: self-hosted
    output_subdir: mif_reload
    required_outputs: [frog_cpu_de10_lite.asm.rpt, frog_cpu_de10_lite.sof]
  safe_program:
    tool: quartus_pgm
    runner: self-hosted
    output_subdir: safe_program
    artifact_flows: [mif_reload, quartus_full_compile]
generated_root: workdir/fpga/rv_cpu/de10_lite
generated_ignored:
  - db/
  - output_files/
""",
            encoding="utf-8",
        )

    def _software_image(
        self, *, selector, dry_run, toolchain_backend="native"
    ):
        root = self.repo / "workdir" / "build" / "software_images" / selector
        artifacts = {
            memory + "_mif": (
                root / f"{selector}.{memory}.mif"
            ).relative_to(self.repo).as_posix()
            for memory in ("imem", "dmem", "vga_text", "vga_font")
        }
        manifest_path = root / f"{selector}.image.json"
        artifacts["image_manifest"] = manifest_path.relative_to(self.repo).as_posix()
        if not dry_run:
            root.mkdir(parents=True, exist_ok=True)
            generated = {}
            for memory in ("imem", "dmem", "vga_text", "vga_font"):
                key = memory + "_mif"
                path = self.repo / artifacts[key]
                path.write_text(
                    "WIDTH=32;\nDEPTH=1;\nADDRESS_RADIX=HEX;\n"
                    "DATA_RADIX=HEX;\nCONTENT BEGIN\n"
                    "    0000 : 44332211;\nEND;\n",
                    encoding="utf-8",
                )
                generated[key] = {
                    "path": artifacts[key],
                    "sha256": _sha256(path),
                }
            manifest_path.write_text(
                json.dumps({
                    "schema": quartus_flow.GENERATED_IMAGE_SCHEMA,
                    "status": "success",
                    "selector": selector,
                    "memory_map": memory_map.CONFIG_RELATIVE.as_posix(),
                    "memory_map_schema": memory_map.MODEL_SCHEMA,
                    "memory_map_sha256": self.contract_model.canonical_sha256,
                    "memory_regions": self.contract_model.metadata(
                        [region.name for region in self.contract_model.image_regions()]
                    ),
                    "toolchain": {"backend": toolchain_backend},
                    "artifacts": generated,
                }),
                encoding="utf-8",
            )
        return {
            "target": "software_image",
            "selector": selector,
            "dry_run": dry_run,
            "ok": True,
            "compiler": "fake-gcc",
            "toolchain_backend": toolchain_backend,
            "reason": "planned" if dry_run else "built",
            "artifacts": artifacts,
        }

    def _create_full_compile_base(self, selector="fpga-demo", sof_text="base-sof\n"):
        def fake_runner(command, cwd, timeout):
            del command, timeout
            (cwd / "db").mkdir(parents=True)
            (cwd / "db" / "fit-database.bin").write_text(
                "compatible-fit\n", encoding="utf-8"
            )
            output = cwd / "output_files"
            output.mkdir(parents=True)
            contents = {
                "frog_cpu_de10_lite.map.rpt": self._ram_summary(),
                "frog_cpu_de10_lite.fit.rpt": "Fitter successful\n",
                "frog_cpu_de10_lite.sta.rpt": (
                    "Info: Quartus Prime Timing Analyzer was successful\n"
                    "Worst-case setup slack is 0.125\n"
                    "Worst-case hold slack is 0.100\n"
                    "Worst-case recovery slack is 1.000\n"
                    "Worst-case removal slack is 1.000\n"
                    "Worst-case minimum pulse width slack is 2.000\n"
                ),
                "frog_cpu_de10_lite.flow.rpt": "; Flow Status ; Successful - now ;\n",
                "frog_cpu_de10_lite.sof": sof_text,
            }
            for name, text in contents.items():
                (output / name).write_text(text, encoding="utf-8")
            return {"ok": True, "returncode": 0, "output": "compile done\n"}

        report = quartus_flow.run(
            self.repo, selector, "quartus_full_compile", self._software_image,
            tool_resolver=lambda _name: "X:/quartus/quartus_sh",
            command_runner=fake_runner,
        )
        self.assertTrue(report["ok"], report)
        return report

    def _write_reload_outputs(self, cwd, *, sof_payload=None, report_text=None):
        output = cwd / "output_files"
        output.mkdir(parents=True, exist_ok=True)
        if report_text is None:
            report_text = (
                "Assembler report for frog_cpu_de10_lite\n"
                "; Assembler Status ; Successful - test ;\n"
                "Info: Quartus Prime Assembler was successful. 0 errors, 0 warnings\n"
            )
        if sof_payload is None:
            sof_payload = (b"fresh-reload-sof\n" * 128)
        (output / "frog_cpu_de10_lite.asm.rpt").write_text(
            report_text, encoding="utf-8"
        )
        (output / "frog_cpu_de10_lite.sof").write_bytes(sof_payload)


    def _prepare_program_full_compile(self):
        return self._create_full_compile_base(
            sof_text="full-compile-sof\n" * 128
        )

    def _prepare_program_reload(self):
        self._prepare_program_full_compile()

        def reload_runner(command, cwd, timeout):
            del timeout
            if "--update_mif" in command:
                return {
                    "ok": True,
                    "returncode": 0,
                    "cleanup_ok": True,
                    "output": self._reload_mif_output(),
                }
            self._write_reload_outputs(cwd)
            return {
                "ok": True,
                "returncode": 0,
                "cleanup_ok": True,
                "output": "Assembler successful\n",
            }

        report = quartus_flow.run_mif_reload(
            self.repo,
            "fpga-demo",
            self._changed_software_image,
            tool_resolver=lambda name: f"X:/quartus/{name}",
            command_runner=reload_runner,
        )
        self.assertTrue(report["ok"], report)
        return report

    def _fake_programmer(self):
        tool = self.repo / "workdir" / "build" / "quartus" / "bin" / "quartus_pgm"
        tool.parent.mkdir(parents=True, exist_ok=True)
        tool.write_text("fake quartus programmer\n", encoding="utf-8")
        return tool

    @staticmethod
    def _successful_program_runner(command, cwd, timeout):
        del cwd, timeout
        if command[-1] == "-l":
            return {
                "ok": True,
                "returncode": 0,
                "cleanup_ok": True,
                "output": "1) USB-Blaster [USB-0]\n",
            }
        return {
            "ok": True,
            "returncode": 0,
            "cleanup_ok": True,
            "output": (
                "Info: Quartus Prime Programmer was successful. "
                "0 errors, 0 warnings\n100% (successful)\n"
            ),
        }

    def _run_safe_program(
        self,
        *,
        artifact_flow="full",
        image_validator=None,
        command_runner=None,
        quartus_pgm=None,
        tool_resolver=lambda _name: None,
        cable=None,
    ):
        if image_validator is None:
            image_validator = lambda selector: self._software_image(
                selector=selector, dry_run=False
            )
        if command_runner is None:
            command_runner = self._successful_program_runner
        if quartus_pgm is None:
            quartus_pgm = str(self._fake_programmer())
        return fpga_program.run(
            self.repo,
            "fpga-demo",
            image_validator,
            artifact_flow=artifact_flow,
            quartus_pgm=quartus_pgm,
            cable=cable,
            tool_resolver=tool_resolver,
            command_runner=command_runner,
        )

    def test_safe_program_accepts_authenticated_full_compile_and_strict_success(self):
        self._prepare_program_full_compile()
        report = self._run_safe_program()

        self.assertTrue(report["ok"], report)
        self.assertEqual(report["status"], "success")
        self.assertTrue(report["verification"]["ok"])
        self.assertTrue(report["verification"]["artifact_contract"])
        self.assertTrue(
            report["verification"]["provenance_unchanged_before_programming"]
        )
        self.assertEqual(report["cable"]["selected"], "USB-Blaster [USB-0]")
        self.assertEqual(
            report["sof"]["sha256"], report["sof"]["post_program_sha256"]
        )
        self.assertEqual(
            report["sof"]["sha256"], report["program_snapshot"]["sha256"]
        )
        self.assertIn(
            "/safe_program/authenticated/",
            report["commands"]["program"][-1].replace("\\", "/"),
        )
        self.assertFalse(report["uart_sanity"]["checked"])
        self.assertEqual(report["uart_sanity"]["status"], "not_run")
        self.assertTrue(
            (self.repo / "workdir/fpga/rv_cpu/de10_lite/fpga-demo/"
             "safe_program/reports/safe_program.json").is_file()
        )

    def test_safe_program_accepts_quartus_251_configuration_evidence(self):
        self._prepare_program_full_compile()

        def runner(command, cwd, timeout):
            del cwd, timeout
            if command[-1] == "-l":
                return {
                    "ok": True,
                    "returncode": 0,
                    "cleanup_ok": True,
                    "output": "1) USB-Blaster [USB-0]\n",
                }
            return {
                "ok": True,
                "returncode": 0,
                "cleanup_ok": True,
                "output": (
                    "Info (209007): Configuration succeeded -- 1 device(s) configured\n"
                    "Info (209011): Successfully performed operation(s)\n"
                    "Info: Quartus Prime Programmer was successful. 0 errors, 0 warnings\n"
                ),
            }

        report = self._run_safe_program(command_runner=runner)

        self.assertTrue(report["ok"], report)
        self.assertFalse(report["verification"]["progress_100_percent"])
        self.assertTrue(report["verification"]["configuration_succeeded"])
        self.assertTrue(report["verification"]["operations_succeeded"])
        self.assertTrue(report["verification"]["configuration_success_evidence"])
    def test_safe_program_accepts_authenticated_reload_in_auto_mode(self):
        self._prepare_program_reload()

        report = self._run_safe_program(
            artifact_flow="auto",
            image_validator=lambda selector: self._changed_software_image(
                selector=selector, dry_run=False
            ),
        )

        self.assertTrue(report["ok"], report)
        self.assertEqual(report["artifact_flow"], "mif_reload")
        self.assertTrue(
            report["verification"]["program_snapshot_matches_authenticated_sof"]
        )
        self.assertEqual(
            report["sof"]["sha256"], report["program_snapshot"]["sha256"]
        )

    def test_safe_program_dry_run_is_write_free_and_plans_commands(self):
        report = fpga_program.run(
            self.repo,
            "fpga-demo",
            lambda _selector: self.fail("dry-run must not inspect a built image"),
            dry_run=True,
        )

        self.assertTrue(report["ok"], report)
        self.assertEqual(report["status"], "planned")
        self.assertEqual(report["commands"]["discovery"], ["quartus_pgm", "-l"])
        self.assertIn("<USB-Blaster index>", report["commands"]["program"])
        self.assertFalse(
            (self.repo / "workdir/fpga/rv_cpu/de10_lite/fpga-demo/safe_program").exists()
        )

    def test_safe_program_rejects_missing_sof(self):
        self._prepare_program_full_compile()
        plan = fpga_program.build_plan(self.repo, "fpga-demo", "full")
        plan["sof"].unlink()

        report = self._run_safe_program()

        self.assertFalse(report["ok"])
        self.assertFalse(report["programming"]["attempted"])
        self.assertIn("builder-declared SOF is missing", report["reason"])

    def test_safe_program_rejects_substituted_or_stale_sof(self):
        self._prepare_program_full_compile()
        plan = fpga_program.build_plan(self.repo, "fpga-demo", "full")
        plan["sof"].write_bytes(plan["sof"].read_bytes() + b"substitution")

        report = self._run_safe_program()

        self.assertFalse(report["ok"])
        self.assertFalse(report["programming"]["attempted"])
        self.assertIn("hash mismatch", report["reason"])

    def test_safe_program_rejects_artifact_report_hash_mismatch(self):
        self._prepare_program_full_compile()
        plan = fpga_program.build_plan(self.repo, "fpga-demo", "full")
        payload = json.loads(plan["source_plan"]["report_json"].read_text(encoding="utf-8"))
        payload["artifacts"][plan["sof_name"]]["sha256"] = "0" * 64
        plan["source_plan"]["report_json"].write_text(json.dumps(payload), encoding="utf-8")

        report = self._run_safe_program()

        self.assertFalse(report["ok"])
        self.assertIn("artifact hash mismatch", report["reason"])

    def test_safe_program_rejects_wrong_artifact_report_identity(self):
        self._prepare_program_full_compile()
        plan = fpga_program.build_plan(self.repo, "fpga-demo", "full")
        report_path = plan["source_plan"]["report_json"]
        original = json.loads(report_path.read_text(encoding="utf-8"))
        cases = (
            ("target", "mif_reload"),
            ("flow", "mif_reload"),
            ("selector", "c-smoke"),
            ("project", "wrong_project"),
        )
        for key, value in cases:
            with self.subTest(key=key):
                payload = dict(original)
                payload[key] = value
                report_path.write_text(json.dumps(payload), encoding="utf-8")
                runner = mock.Mock()

                report = self._run_safe_program(command_runner=runner)

                self.assertFalse(report["ok"])
                self.assertIn(f"artifact report {key}", report["reason"])
                runner.assert_not_called()
        report_path.write_text(json.dumps(original), encoding="utf-8")

    def test_safe_program_rejects_stale_structural_full_compile(self):
        self._prepare_program_full_compile()
        (self.board / "frog_cpu_de10_lite.qsf").write_text(
            (self.board / "frog_cpu_de10_lite.qsf").read_text(encoding="utf-8")
            + "set_global_assignment -name SEED 2\n",
            encoding="utf-8",
        )

        report = self._run_safe_program()

        self.assertFalse(report["ok"])
        self.assertIn("changed after full compile", report["reason"])

    def test_safe_program_rejects_missing_full_compile_report(self):
        self._prepare_program_full_compile()
        plan = fpga_program.build_plan(self.repo, "fpga-demo", "full")
        plan["source_plan"]["report_json"].unlink()

        report = self._run_safe_program()

        self.assertFalse(report["ok"])
        self.assertIn("selected artifact report is unavailable", report["reason"])

    def test_safe_program_rejects_malformed_full_compile_report(self):
        self._prepare_program_full_compile()
        plan = fpga_program.build_plan(self.repo, "fpga-demo", "full")
        plan["source_plan"]["report_json"].write_text("[]", encoding="utf-8")

        report = self._run_safe_program()

        self.assertFalse(report["ok"])
        self.assertIn("must contain a JSON mapping", report["reason"])

    def test_safe_program_rejects_wrong_board_project_and_top(self):
        original = (self.board / "build.yaml").read_text(encoding="utf-8")
        replacements = (
            ("board: de10_lite", "board: wrong_board", "board"),
            (
                "project: frog_cpu_de10_lite",
                "project: wrong_project",
                "project",
            ),
            (
                "top: frog_cpu_de10_lite_top",
                "top: wrong_top",
                "top",
            ),
        )
        for before, after, label in replacements:
            with self.subTest(label=label):
                (self.board / "build.yaml").write_text(
                    original.replace(before, after), encoding="utf-8"
                )
                report = fpga_program.run(
                    self.repo,
                    "fpga-demo",
                    lambda _selector: {},
                    dry_run=True,
                )
                self.assertFalse(report["ok"])
                self.assertIn(label, report["reason"])
        (self.board / "build.yaml").write_text(original, encoding="utf-8")

    def test_safe_program_has_no_arbitrary_or_source_tree_sof_input(self):
        self._prepare_program_full_compile()
        plan = fpga_program.build_plan(self.repo, "fpga-demo", "full")
        ad_hoc = self.board / "output_files" / "frog_cpu_de10_lite.sof"
        ad_hoc.parent.mkdir()
        ad_hoc.write_bytes(b"ad-hoc-sof" * 128)
        plan["sof"] = ad_hoc

        artifact = fpga_program._validate_artifact(
            self.repo,
            plan,
            lambda selector: self._software_image(
                selector=selector, dry_run=False
            ),
        )

        self.assertFalse(artifact["ok"])
        self.assertTrue(
            any(
                "source-tree/ad-hoc SOFs are prohibited" in failure
                for failure in artifact["failures"]
            ),
            artifact,
        )

    def test_safe_program_rejects_missing_or_bad_quartus_pgm_resolution(self):
        self._prepare_program_full_compile()
        missing = self.repo / "missing" / "quartus_pgm"
        report = self._run_safe_program(quartus_pgm=str(missing))
        self.assertFalse(report["ok"])
        self.assertIn("requested quartus_pgm path is missing", report["reason"])

        bad = self.repo / "workdir" / "bad-quartus-directory"
        bad.mkdir(parents=True)
        report = self._run_safe_program(
            quartus_pgm="quartus_pgm",
            tool_resolver=lambda _name: str(bad),
        )
        self.assertFalse(report["ok"])
        self.assertIn("non-file", report["reason"])

    def test_safe_program_rejects_missing_usb_blaster(self):
        self._prepare_program_full_compile()

        def runner(command, cwd, timeout):
            del cwd, timeout
            self.assertEqual(command[-1], "-l")
            return {
                "ok": True,
                "returncode": 0,
                "cleanup_ok": True,
                "output": "1) Intel FPGA Download Cable\n",
            }

        report = self._run_safe_program(command_runner=runner)

        self.assertFalse(report["ok"])
        self.assertFalse(report["programming"]["attempted"])
        self.assertIn("no USB-Blaster", report["reason"])

    def test_safe_program_rejects_ambiguous_usb_blaster_selection(self):
        self._prepare_program_full_compile()

        def runner(command, cwd, timeout):
            del cwd, timeout
            self.assertEqual(command[-1], "-l")
            return {
                "ok": True,
                "returncode": 0,
                "cleanup_ok": True,
                "output": (
                    "1) USB-Blaster [USB-0]\n"
                    "2) USB-BlasterII [USB-1]\n"
                ),
            }

        report = self._run_safe_program(command_runner=runner)

        self.assertFalse(report["ok"])
        self.assertIn("multiple USB-Blaster", report["reason"])

    def test_safe_program_uses_explicit_cable_when_discovery_is_ambiguous(self):
        self._prepare_program_full_compile()
        calls = []

        def runner(command, cwd, timeout):
            del cwd, timeout
            calls.append(command)
            if command[-1] == "-l":
                return {
                    "ok": True,
                    "returncode": 0,
                    "cleanup_ok": True,
                    "output": (
                        "1) USB-Blaster [USB-0]\n"
                        "2) USB-BlasterII [USB-1]\n"
                    ),
                }
            return {
                "ok": True,
                "returncode": 0,
                "cleanup_ok": True,
                "output": (
                    "Info: Quartus Prime Programmer was successful. "
                    "0 errors, 0 warnings\n100% (successful)\n"
                ),
            }

        report = self._run_safe_program(
            command_runner=runner, cable="USB-BlasterII [USB-1]"
        )

        self.assertTrue(report["ok"], report)
        self.assertEqual(report["cable"]["index"], 2)
        self.assertEqual(calls[1][calls[1].index("-c") + 1], "2")

    def test_safe_program_rejects_report_change_during_validation(self):
        self._prepare_program_full_compile()
        plan = fpga_program.build_plan(self.repo, "fpga-demo", "full")
        report_path = plan["source_plan"]["report_json"]
        runner = mock.Mock()

        def validator(selector):
            result = self._software_image(selector=selector, dry_run=False)
            payload = json.loads(report_path.read_text(encoding="utf-8"))
            payload["changed_during_validation"] = True
            report_path.write_text(json.dumps(payload), encoding="utf-8")
            return result

        report = self._run_safe_program(
            image_validator=validator, command_runner=runner
        )

        self.assertFalse(report["ok"])
        self.assertIn(
            "artifact report or materialization changed during validation",
            report["reason"],
        )
        runner.assert_not_called()

    def test_safe_program_rechecks_provenance_after_cable_discovery(self):
        self._prepare_program_full_compile()
        plan = fpga_program.build_plan(self.repo, "fpga-demo", "full")
        report_path = plan["source_plan"]["report_json"]
        calls = []

        def runner(command, cwd, timeout):
            del cwd, timeout
            calls.append(command)
            self.assertEqual(command[-1], "-l")
            payload = json.loads(report_path.read_text(encoding="utf-8"))
            payload["changed_during_discovery"] = True
            report_path.write_text(json.dumps(payload), encoding="utf-8")
            return {
                "ok": True,
                "returncode": 0,
                "cleanup_ok": True,
                "output": "1) USB-Blaster [USB-0]\n",
            }

        report = self._run_safe_program(command_runner=runner)

        self.assertFalse(report["ok"])
        self.assertEqual(len(calls), 1)
        self.assertFalse(report["programming"]["attempted"])
        self.assertFalse(
            report["verification"]["provenance_unchanged_before_programming"]
        )
        self.assertIn(
            "artifact report or materialization changed before programming",
            report["reason"],
        )

    def test_safe_program_rejects_discovery_timeout_or_cleanup_failure(self):
        cases = (
            (
                "timeout",
                {
                    "ok": False,
                    "returncode": -1,
                    "timed_out": True,
                    "cleanup_ok": True,
                    "output": "1) USB-Blaster [USB-0]\n",
                },
                "timed out",
            ),
            (
                "cleanup",
                {
                    "ok": True,
                    "returncode": 0,
                    "timed_out": False,
                    "cleanup_ok": False,
                    "output": "1) USB-Blaster [USB-0]\n",
                },
                "cleanup failed",
            ),
        )
        for name, result, expected in cases:
            with self.subTest(name=name):
                self._prepare_program_full_compile()
                calls = []

                def runner(command, cwd, timeout):
                    del cwd, timeout
                    calls.append(command)
                    return dict(result)

                report = self._run_safe_program(command_runner=runner)

                self.assertFalse(report["ok"])
                self.assertEqual(len(calls), 1)
                self.assertFalse(report["programming"]["attempted"])
                self.assertIn(expected, report["reason"])

    def test_safe_program_rejects_program_timeout_cleanup_or_error_signature(self):
        success = (
            "Info: Quartus Prime Programmer was successful. "
            "0 errors, 0 warnings\n100% (successful)\n"
        )
        cases = (
            (
                "timeout",
                {
                    "ok": False,
                    "returncode": -1,
                    "timed_out": True,
                    "cleanup_ok": True,
                    "output": success,
                },
                "timed out",
            ),
            (
                "cleanup",
                {
                    "ok": True,
                    "returncode": 0,
                    "timed_out": False,
                    "cleanup_ok": False,
                    "output": success,
                },
                "cleanup failed",
            ),
            (
                "error",
                {
                    "ok": True,
                    "returncode": 0,
                    "timed_out": False,
                    "cleanup_ok": True,
                    "output": success + "Error: verification failure\n",
                },
                "error/failure signature",
            ),
        )
        for name, result, expected in cases:
            with self.subTest(name=name):
                self._prepare_program_full_compile()

                def runner(command, cwd, timeout):
                    del cwd, timeout
                    if command[-1] == "-l":
                        return {
                            "ok": True,
                            "returncode": 0,
                            "cleanup_ok": True,
                            "output": "1) USB-Blaster [USB-0]\n",
                        }
                    return dict(result)

                report = self._run_safe_program(command_runner=runner)

                self.assertFalse(report["ok"])
                self.assertTrue(report["programming"]["attempted"])
                self.assertIn(expected, report["reason"])

    def test_safe_program_uses_private_snapshot_if_source_changes_during_program(self):
        self._prepare_program_full_compile()
        plan = fpga_program.build_plan(self.repo, "fpga-demo", "full")

        def runner(command, cwd, timeout):
            del cwd, timeout
            if command[-1] == "-l":
                return {
                    "ok": True,
                    "returncode": 0,
                    "cleanup_ok": True,
                    "output": "1) USB-Blaster [USB-0]\n",
                }
            self.assertIn(
                "/safe_program/authenticated/",
                command[-1].replace("\\", "/"),
            )
            plan["sof"].write_bytes(b"concurrent-new-build\n" * 128)
            return {
                "ok": True,
                "returncode": 0,
                "cleanup_ok": True,
                "output": (
                    "Info: Quartus Prime Programmer was successful. "
                    "0 errors, 0 warnings\n100% (successful)\n"
                ),
            }

        report = self._run_safe_program(command_runner=runner)

        self.assertTrue(report["ok"], report)
        self.assertNotEqual(
            report["sof"]["post_program_sha256"], report["sof"]["sha256"]
        )
        self.assertEqual(
            report["program_snapshot"]["post_program_sha256"],
            report["program_snapshot"]["sha256"],
        )
        self.assertFalse(
            report["verification"]["source_sof_unchanged_during_programming"]
        )
        self.assertTrue(
            report["verification"][
                "program_snapshot_unchanged_during_programming"
            ]
        )

    def test_safe_program_rejects_existing_selector_programming_lock(self):
        self._prepare_program_full_compile()
        lock = fpga_program._program_lock_path(self.repo, "fpga-demo")
        lock.parent.mkdir(parents=True, exist_ok=True)
        lock.write_text("pid=other\n", encoding="utf-8")
        runner = mock.Mock()

        report = self._run_safe_program(command_runner=runner)

        self.assertFalse(report["ok"])
        self.assertIn("another safe_program attempt", report["reason"])
        runner.assert_not_called()
        lock.unlink()

    def test_safe_program_rejects_failed_quartus_pgm_execution(self):
        self._prepare_program_full_compile()

        def runner(command, cwd, timeout):
            del cwd, timeout
            if command[-1] == "-l":
                return {
                    "ok": True,
                    "returncode": 0,
                    "cleanup_ok": True,
                    "output": "1) USB-Blaster [USB-0]\n",
                }
            return {
                "ok": False,
                "returncode": 1,
                "cleanup_ok": True,
                "output": "Error (209012): operation failed\n",
            }

        report = self._run_safe_program(command_runner=runner)

        self.assertFalse(report["ok"])
        self.assertTrue(report["programming"]["attempted"])
        self.assertIn("failed with return code 1", report["reason"])

    def test_safe_program_rejects_zero_exit_without_configuration_proof(self):
        self._prepare_program_full_compile()

        def runner(command, cwd, timeout):
            del cwd, timeout
            if command[-1] == "-l":
                return {
                    "ok": True,
                    "returncode": 0,
                    "cleanup_ok": True,
                    "output": "1) USB-Blaster [USB-0]\n",
                }
            return {
                "ok": True,
                "returncode": 0,
                "cleanup_ok": True,
                "output": "Programming command completed\n",
            }

        report = self._run_safe_program(command_runner=runner)

        self.assertFalse(report["ok"])
        self.assertIn("lacks the Programmer success banner", report["reason"])
        self.assertIn("lacks affirmative configuration-success", report["reason"])

    def test_safe_program_rejects_incomplete_modern_configuration_evidence(self):
        self._prepare_program_full_compile()

        def runner(command, cwd, timeout):
            del cwd, timeout
            if command[-1] == "-l":
                return {
                    "ok": True,
                    "returncode": 0,
                    "cleanup_ok": True,
                    "output": "1) USB-Blaster [USB-0]\n",
                }
            return {
                "ok": True,
                "returncode": 0,
                "cleanup_ok": True,
                "output": (
                    "Info (209007): Configuration succeeded -- 1 device(s) configured\n"
                    "Info: Quartus Prime Programmer was successful. 0 errors, 0 warnings\n"
                ),
            }

        report = self._run_safe_program(command_runner=runner)

        self.assertFalse(report["ok"])
        self.assertFalse(report["verification"]["configuration_success_evidence"])
        self.assertIn("lacks affirmative configuration-success", report["reason"])
    def test_safe_program_rejects_missing_reload_report(self):
        self._prepare_program_reload()
        plan = fpga_program.build_plan(self.repo, "fpga-demo", "reload")
        plan["source_plan"]["report_json"].unlink()

        report = self._run_safe_program(
            artifact_flow="reload",
            image_validator=lambda selector: self._changed_software_image(
                selector=selector, dry_run=False
            ),
        )

        self.assertFalse(report["ok"])
        self.assertIn("selected artifact report", report["reason"])

    def test_safe_program_rejects_malformed_reload_report(self):
        self._prepare_program_reload()
        plan = fpga_program.build_plan(self.repo, "fpga-demo", "reload")
        plan["source_plan"]["report_json"].write_text("[]", encoding="utf-8")

        report = self._run_safe_program(
            artifact_flow="reload",
            image_validator=lambda selector: self._changed_software_image(
                selector=selector, dry_run=False
            ),
        )

        self.assertFalse(report["ok"])
        self.assertIn("selected artifact report", report["reason"])

    def test_safe_program_rejects_incompatible_reload_materialization(self):
        self._prepare_program_reload()
        plan = fpga_program.build_plan(self.repo, "fpga-demo", "reload")
        payload = json.loads(
            plan["source_plan"]["materialization_manifest"].read_text(encoding="utf-8")
        )
        payload["selector"] = "c-smoke"
        plan["source_plan"]["materialization_manifest"].write_text(
            json.dumps(payload), encoding="utf-8"
        )

        report = self._run_safe_program(
            artifact_flow="reload",
            image_validator=lambda selector: self._changed_software_image(
                selector=selector, dry_run=False
            ),
        )

        self.assertFalse(report["ok"])
        self.assertIn("materialization selector", report["reason"])

    def test_safe_program_rechecks_reload_assembler_report(self):
        self._prepare_program_reload()
        plan = fpga_program.build_plan(self.repo, "fpga-demo", "reload")
        plan["source_plan"]["outputs"]["frog_cpu_de10_lite.asm.rpt"].unlink()

        report = self._run_safe_program(
            artifact_flow="reload",
            image_validator=lambda selector: self._changed_software_image(
                selector=selector, dry_run=False
            ),
        )

        self.assertFalse(report["ok"])
        self.assertIn("assembler", report["reason"])

    def test_safe_program_rechecks_reload_command_evidence(self):
        self._prepare_program_reload()
        plan = fpga_program.build_plan(self.repo, "fpga-demo", "reload")
        payload = json.loads(
            plan["source_plan"]["report_json"].read_text(encoding="utf-8")
        )
        payload["commands"]["assembler"]["ok"] = False
        plan["source_plan"]["report_json"].write_text(
            json.dumps(payload), encoding="utf-8"
        )

        report = self._run_safe_program(
            artifact_flow="reload",
            image_validator=lambda selector: self._changed_software_image(
                selector=selector, dry_run=False
            ),
        )

        self.assertFalse(report["ok"])
        self.assertIn("clean assembler command", report["reason"])

    def test_safe_program_invalidates_stale_pass_before_early_failure(self):
        self._prepare_program_full_compile()
        plan = fpga_program.build_plan(self.repo, "fpga-demo", "full")
        plan["reports_dir"].mkdir(parents=True)
        plan["report_json"].write_text(
            json.dumps({"status": "success", "ok": True}), encoding="utf-8"
        )
        stale_program_report = plan["flow_root"] / "reports" / "safe_program.json"
        stale_program_report.write_text(
            json.dumps({"status": "success", "ok": True}), encoding="utf-8"
        )
        full_report = plan["source_plan"]["report_json"]
        full_report.unlink()

        report = self._run_safe_program()

        self.assertFalse(report["ok"])
        self.assertTrue(report["invalidated_previous_output"])
        replacement = json.loads(
            stale_program_report.read_text(encoding="utf-8")
        )
        self.assertFalse(replacement["ok"])
        self.assertEqual(replacement["status"], "failed")

    def test_manifest_plan_collects_qsf_sources_and_include_dependencies(self):
        plan = quartus_flow.build_plan(
            self.repo, "c-smoke", "quartus_synth"
        )
        sources = {
            path.relative_to(self.repo).as_posix() for path in plan["source_paths"]
        }
        self.assertIn("src/fpga/rv_cpu/de10_lite/top.sv", sources)
        self.assertIn("src/rtl/pkg.sv", sources)
        self.assertIn("src/rtl/common/macros.svh", sources)
        self.assertEqual(
            plan["command"],
            ["quartus_map", "frog_cpu_de10_lite", "--rev=frog_cpu_de10_lite"],
        )

    def test_board_imem_has_exact_half_cycle_fetch_latency(self):
        source = (
            Path(__file__).resolve().parents[2]
            / "src" / "fpga" / "rv_cpu" / "de10_lite" / "frog_quartus_imem.sv"
        ).read_text(encoding="utf-8")
        self.assertIn('.outdata_reg_a                        ("UNREGISTERED")', source)
        self.assertIn(".clock0          (!clk)", source)
        self.assertNotIn(".address_reg_a", source)
        self.assertNotIn('.outdata_reg_a                        ("CLOCK0")', source)

    def test_cpu_fetch_and_operand_read_have_separate_timing_budgets(self):
        rtl = Path(__file__).resolve().parents[2] / "src" / "rtl" / "rv_cpu"
        decode = (rtl / "rv_dec.sv").read_text(encoding="utf-8")
        regfile = (rtl / "rv_regfile.sv").read_text(encoding="utf-8")

        self.assertIn(
            "`DFF_RST_EN(rs1_addr_Q102H, ctrl.rs1, clk, ready_Q101H", decode
        )
        self.assertIn(
            "`DFF_RST_EN(rs2_addr_Q102H, ctrl.rs2, clk, ready_Q101H", decode
        )
        self.assertNotIn("`DFF_RST_EN(rs1_data_Q102H", decode)
        self.assertNotIn("`DFF_RST_EN(rs2_data_Q102H", decode)
        self.assertIn("input  logic [rv_pkg::RV_REG_IDX_W-1:0] rs1_addr_Q102H", regfile)
        self.assertIn("output logic [rv_pkg::RV_XLEN-1:0]      rs1_data_Q102H", regfile)
        self.assertNotIn("rs1_addr_Q101H", regfile)
        self.assertNotIn("rs1_data_Q101H", regfile)

    def test_dry_run_is_write_free_and_does_not_require_quartus(self):
        report = quartus_flow.run(
            self.repo,
            "c-smoke",
            "quartus_synth",
            self._software_image,
            dry_run=True,
            tool_resolver=lambda _name: None,
        )
        self.assertTrue(report["ok"], report)
        self.assertEqual(report["status"], "planned")
        self.assertEqual(report["runner"], "self-hosted")
        self.assertEqual(report["written"], [])
        self.assertEqual(report["software_toolchain"], "native")
        self.assertEqual(report["software_image"]["toolchain_backend"], "native")
        self.assertFalse((self.repo / "workdir").exists())

    def test_wsl_software_backend_is_explicitly_forwarded(self):
        action = mock.Mock(side_effect=self._software_image)
        report = quartus_flow.run(
            self.repo,
            "c-smoke",
            "quartus_synth",
            action,
            dry_run=True,
            software_toolchain="wsl",
            tool_resolver=lambda _name: None,
        )
        self.assertTrue(report["ok"], report)
        self.assertEqual(report["software_toolchain"], "wsl")
        self.assertEqual(report["software_image"]["toolchain_backend"], "wsl")
        action.assert_called_once_with(
            selector="c-smoke", dry_run=True, toolchain_backend="wsl"
        )

    def test_full_compile_materializes_inputs_and_requires_all_outputs(self):
        expected_outputs = (
            "frog_cpu_de10_lite.map.rpt",
            "frog_cpu_de10_lite.fit.rpt",
            "frog_cpu_de10_lite.sta.rpt",
            "frog_cpu_de10_lite.flow.rpt",
            "frog_cpu_de10_lite.sof",
        )

        def fake_runner(command, cwd, timeout):
            self.assertEqual(command[:3], ["X:/quartus/quartus_sh", "--flow", "compile"])
            self.assertEqual(timeout, 7200)
            database = cwd / "db"
            database.mkdir(parents=True)
            (database / "fit-database.bin").write_text(
                "compatible-fit\n", encoding="utf-8"
            )
            output = cwd / "output_files"
            output.mkdir(parents=True)
            contents = {
                "frog_cpu_de10_lite.map.rpt": self._ram_summary(),
                "frog_cpu_de10_lite.fit.rpt": "Fitter successful\n",
                "frog_cpu_de10_lite.sta.rpt": (
                    "Info: Quartus Prime Timing Analyzer was successful\n"
                    "Worst-case setup slack is 0.125\n"
                    "Worst-case hold slack is 0.100\n"
                    "Worst-case recovery slack is 1.000\n"
                    "Worst-case removal slack is 1.000\n"
                    "Worst-case minimum pulse width slack is 2.000\n"
                ),
                "frog_cpu_de10_lite.flow.rpt": "; Flow Status ; Successful - now ;\n",
                "frog_cpu_de10_lite.sof": "generated\n",
            }
            for name, text in contents.items():
                (output / name).write_text(text, encoding="utf-8")
            return {"command": command, "ok": True, "returncode": 0, "output": "done\n"}

        report = quartus_flow.run(
            self.repo,
            "fpga-demo",
            "quartus_full_compile",
            self._software_image,
            tool_resolver=lambda _name: "X:/quartus/quartus_sh",
            command_runner=fake_runner,
        )
        self.assertTrue(report["ok"], report)
        self.assertTrue(report["timing"]["checked"])
        self.assertTrue(report["timing"]["ok"])
        self.assertEqual(report["status"], "success")
        self.assertEqual(report["missing_artifacts"], [])
        materialization = json.loads(
            (self.repo / report["materialization_manifest"]).read_text(encoding="utf-8")
        )
        self.assertEqual(materialization["schema"], quartus_flow.MATERIALIZATION_SCHEMA)
        self.assertEqual(set(materialization["staged_mifs"]), {
            "imem", "dmem", "vga_text", "vga_font",
        })
        self.assertEqual(
            set(materialization["memory_init_bindings"]),
            {"imem", "dmem", "vga_text", "vga_font"},
        )
        materialized_qsf = (
            self.repo / report["project_dir"] / "frog_cpu_de10_lite.qsf"
        ).read_text(encoding="utf-8")
        self.assertEqual(materialized_qsf.count("MIF_FILE"), 10)
        self.assertEqual(
            materialization["bound_mifs"]["vga_text"][0]["sha256"],
            _sha256(self.repo / materialization["bound_mifs"]["vga_text"][0]["path"]),
        )
        lane_values = []
        for record in materialization["bound_mifs"]["vga_text"]:
            lane_text = (self.repo / record["path"]).read_text(encoding="utf-8")
            lane_values.append(lane_text.split("0000 : ", 1)[1][:2])
        self.assertEqual(lane_values, ["11", "22", "33", "44"])
        for source in materialization["sources"]:
            self.assertEqual(
                source["sha256"],
                _sha256(self.repo / source["materialized"]),
            )
        self.assertTrue(all(item["present"] for item in report["artifacts"].values()))
        self.assertTrue(any(path.endswith("quartus_full_compile.json") for path in report["written"]))

    def test_split_word_mif_rejects_incomplete_input(self):
        path = self.repo / "bad.mif"
        path.write_text("WIDTH=32;\nDEPTH=1;\nCONTENT BEGIN\n", encoding="utf-8")
        with self.assertRaisesRegex(quartus_flow.QuartusFlowError, "not a complete"):
            quartus_flow._split_word_mif_into_byte_lanes(path)

    def test_manifest_rejects_weakened_required_output_contracts(self):
        manifest_path = self.board / "build.yaml"
        original = manifest_path.read_text(encoding="utf-8")
        cases = {
            "full compile": (
                "required_outputs: [frog_cpu_de10_lite.map.rpt, frog_cpu_de10_lite.fit.rpt, frog_cpu_de10_lite.sta.rpt, frog_cpu_de10_lite.flow.rpt, frog_cpu_de10_lite.sof]",
                "required_outputs: [frog_cpu_de10_lite.sof]",
                "quartus_full_compile.required_outputs",
            ),
            "reload traversal": (
                "required_outputs: [frog_cpu_de10_lite.asm.rpt, frog_cpu_de10_lite.sof]",
                "required_outputs: [../../victim.txt, frog_cpu_de10_lite.sof]",
                "mif_reload.required_outputs",
            ),
        }
        for name, (declared, weakened, message) in cases.items():
            with self.subTest(name=name):
                manifest_path.write_text(
                    original.replace(declared, weakened), encoding="utf-8"
                )
                with self.assertRaisesRegex(quartus_flow.QuartusFlowError, message):
                    quartus_flow.build_plan(
                        self.repo, "fpga-demo", "quartus_full_compile"
                    )
        manifest_path.write_text(original, encoding="utf-8")

    def test_manifest_rejects_missing_eram_configuration(self):
        qsf = self.board / "frog_cpu_de10_lite.qsf"
        qsf.write_text(
            qsf.read_text(encoding="utf-8").replace(
                'set_global_assignment -name INTERNAL_FLASH_UPDATE_MODE "SINGLE IMAGE WITH ERAM"\n',
                "",
            ),
            encoding="utf-8",
        )
        with self.assertRaisesRegex(quartus_flow.QuartusFlowError, "SINGLE IMAGE WITH ERAM"):
            quartus_flow.build_plan(self.repo, "fpga-demo", "quartus_full_compile")

    def test_manifest_rejects_missing_vga_lane_binding(self):
        source = self.repo / "src" / "rtl" / "rv_vga_text_ram.sv"
        source.write_text(
            source.read_text(encoding="utf-8").replace(
                '.INIT_FILE_3  ("mif/frog_cpu_de10_lite.vga_text.lane3.mif")',
                '.INIT_FILE_3  ("UNUSED")',
            ),
            encoding="utf-8",
        )
        with self.assertRaisesRegex(quartus_flow.QuartusFlowError, "every vga_text RAM lane"):
            quartus_flow.build_plan(self.repo, "fpga-demo", "quartus_full_compile")

    def test_manifest_rejects_missing_memory_instance_binding(self):
        source = self.repo / "src" / "rtl" / "rv_imem.sv"
        source.write_text("module rv_imem; endmodule\n", encoding="utf-8")
        with self.assertRaisesRegex(quartus_flow.QuartusFlowError, "does not instantiate"):
            quartus_flow.build_plan(self.repo, "fpga-demo", "quartus_full_compile")

    def test_manifest_rejects_wrong_memory_init_file(self):
        source = self.repo / "src" / "rtl" / "rv_imem.sv"
        source.write_text(
            'module rv_imem; frog_quartus_imem #(\n'
            '    .INIT_FILE  ("mif/wrong.mif")\n'
            ') u_ram (); endmodule\n',
            encoding="utf-8",
        )
        with self.assertRaisesRegex(quartus_flow.QuartusFlowError, "does not bind every imem"):
            quartus_flow.build_plan(self.repo, "fpga-demo", "quartus_full_compile")

    def test_successful_quartus_without_ram_summary_bindings_fails(self):
        def unbound_runner(command, cwd, timeout):
            output = cwd / "output_files"
            output.mkdir(parents=True)
            (output / "frog_cpu_de10_lite.map.rpt").write_text(
                "Analysis successful but MIFs are only project files\n",
                encoding="utf-8",
            )
            return {"command": command, "ok": True, "returncode": 0, "output": "done\n"}

        report = quartus_flow.run(
            self.repo, "fpga-demo", "quartus_synth", self._software_image,
            tool_resolver=lambda _name: "quartus_map", command_runner=unbound_runner,
        )
        self.assertFalse(report["ok"], report)
        self.assertFalse(report["memory_initialization"]["ok"])
        self.assertIn("did not prove selected-image RAM initialization", report["reason"])

    def test_successful_quartus_with_partial_vga_lane_bindings_fails(self):
        def partial_runner(command, cwd, timeout):
            output = cwd / "output_files"
            output.mkdir(parents=True)
            summary = "\n".join(
                line for line in self._ram_summary().splitlines()
                if "vga_font.lane3.mif" not in line
            ) + "\n"
            (output / "frog_cpu_de10_lite.map.rpt").write_text(summary, encoding="utf-8")
            return {"command": command, "ok": True, "returncode": 0, "output": "done\n"}

        report = quartus_flow.run(
            self.repo, "fpga-demo", "quartus_synth", self._software_image,
            tool_resolver=lambda _name: "quartus_map", command_runner=partial_runner,
        )
        self.assertFalse(report["ok"], report)
        self.assertIn("vga_font.lane3.mif", report["reason"])

    def test_successful_quartus_with_wrong_or_crossed_ram_hierarchy_fails(self):
        wrong_hierarchy = self._ram_summary().replace(
            "rv_imem:u_rv_imem|frog_quartus_imem:u_frog_quartus_imem|",
            "rv_dmem_ram:u_rv_dmem_ram|frog_quartus_dmem:u_frog_quartus_dmem|",
        )
        crossed = self._ram_summary()
        crossed = crossed.replace(
            "frog_cpu_de10_lite.imem.mif", "frog_cpu_de10_lite.swap.mif"
        ).replace(
            "frog_cpu_de10_lite.dmem.mif", "frog_cpu_de10_lite.imem.mif"
        ).replace(
            "frog_cpu_de10_lite.swap.mif", "frog_cpu_de10_lite.dmem.mif"
        )
        cases = {
            "wrong hierarchy": wrong_hierarchy,
            "crossed bindings": crossed,
        }
        for name, summary in cases.items():
            with self.subTest(name=name):
                def runner(command, cwd, timeout, report_text=summary):
                    output = cwd / "output_files"
                    output.mkdir(parents=True)
                    (output / "frog_cpu_de10_lite.map.rpt").write_text(
                        report_text, encoding="utf-8"
                    )
                    return {
                        "command": command, "ok": True,
                        "returncode": 0, "output": "done\n",
                    }

                report = quartus_flow.run(
                    self.repo, "fpga-demo", "quartus_synth", self._software_image,
                    tool_resolver=lambda _name: "quartus_map", command_runner=runner,
                )
                self.assertFalse(report["ok"], report)
                self.assertIn("under expected hierarchy", report["reason"])

    def test_successful_quartus_with_mif_width_truncation_warning_fails(self):
        def truncating_runner(command, cwd, timeout):
            output = cwd / "output_files"
            output.mkdir(parents=True)
            (output / "frog_cpu_de10_lite.map.rpt").write_text(
                self._ram_summary()
                + "Warning (113018): Width of data items in MIF is greater than memory width\n",
                encoding="utf-8",
            )
            return {"command": command, "ok": True, "returncode": 0, "output": "done\n"}

        report = quartus_flow.run(
            self.repo, "fpga-demo", "quartus_synth", self._software_image,
            tool_resolver=lambda _name: "quartus_map", command_runner=truncating_runner,
        )
        self.assertFalse(report["ok"], report)
        self.assertIn("truncated initialization data", report["reason"])

    def test_successful_command_with_missing_report_fails(self):
        def incomplete_runner(command, cwd, timeout):
            output = cwd / "output_files"
            output.mkdir(parents=True)
            (output / "frog_cpu_de10_lite.map.rpt").write_text(
                "generated\n", encoding="utf-8"
            )
            return {"command": command, "ok": True, "returncode": 0, "output": "done\n"}

        report = quartus_flow.run(
            self.repo,
            "fpga-demo",
            "quartus_full_compile",
            self._software_image,
            tool_resolver=lambda _name: "quartus_sh",
            command_runner=incomplete_runner,
        )
        self.assertFalse(report["ok"])
        self.assertIn("frog_cpu_de10_lite.sof", report["missing_artifacts"])
        self.assertIn("required outputs are missing", report["reason"])

    def test_full_compile_rejects_timing_failure_evidence(self):
        def timing_failure_runner(command, cwd, timeout):
            output = cwd / "output_files"
            output.mkdir(parents=True)
            contents = {
                "frog_cpu_de10_lite.map.rpt": self._ram_summary(),
                "frog_cpu_de10_lite.fit.rpt": "Fitter successful\n",
                "frog_cpu_de10_lite.sta.rpt": (
                    "Info: Quartus Prime Timing Analyzer was successful\n"
                    "Worst-case setup slack is -0.125\n"
                    "Worst-case hold slack is 0.100\n"
                    "Worst-case recovery slack is 1.000\n"
                    "Worst-case removal slack is 1.000\n"
                    "Worst-case minimum pulse width slack is 2.000\n"
                    "Timing requirements not met\n"
                ),
                "frog_cpu_de10_lite.flow.rpt": "; Flow Status ; Successful - now ;\n",
                "frog_cpu_de10_lite.sof": "generated\n",
            }
            for name, text in contents.items():
                (output / name).write_text(text, encoding="utf-8")
            return {
                "command": command,
                "ok": True,
                "returncode": 0,
                "output": "Critical Warning: Timing requirements not met\n",
            }

        report = quartus_flow.run(
            self.repo,
            "fpga-demo",
            "quartus_full_compile",
            self._software_image,
            tool_resolver=lambda _name: "quartus_sh",
            command_runner=timing_failure_runner,
        )
        self.assertFalse(report["ok"], report)
        self.assertEqual(report["status"], "failed")
        self.assertTrue(report["timing"]["checked"])
        self.assertFalse(report["timing"]["ok"])
        self.assertIn("timing-failure evidence", report["reason"])

    def test_full_compile_rejects_non_authoritative_timing_files(self):
        def invalid_runner(command, cwd, timeout):
            output = cwd / "output_files"
            output.mkdir(parents=True)
            for name in (
                "frog_cpu_de10_lite.map.rpt",
                "frog_cpu_de10_lite.fit.rpt",
                "frog_cpu_de10_lite.sta.rpt",
                "frog_cpu_de10_lite.flow.rpt",
                "frog_cpu_de10_lite.sof",
            ):
                (output / name).write_text("generated\n", encoding="utf-8")
            return {"command": command, "ok": True, "returncode": 0, "output": "done\n"}

        report = quartus_flow.run(
            self.repo, "fpga-demo", "quartus_full_compile", self._software_image,
            tool_resolver=lambda _name: "quartus_sh", command_runner=invalid_runner,
        )
        self.assertFalse(report["ok"], report)
        self.assertIn("timing analyzer summary was not found", report["reason"])
        self.assertIn("successful flow status was not found", report["reason"])

    def test_full_compile_rejects_zero_exit_with_quartus_table_negative_slack(self):
        def negative_table_runner(command, cwd, timeout):
            output = cwd / "output_files"
            output.mkdir(parents=True)
            contents = {
                "frog_cpu_de10_lite.map.rpt": self._ram_summary(),
                "frog_cpu_de10_lite.fit.rpt": "Fitter successful\n",
                "frog_cpu_de10_lite.sta.rpt": (
                    "Info: Quartus Prime Timing Analyzer was successful\n"
                    "Worst-case setup slack is -0.912\n"
                    "Worst-case hold slack is 0.120\n"
                    "Worst-case recovery slack is 15.546\n"
                    "Worst-case removal slack is 0.494\n"
                    "Worst-case minimum pulse width slack is 9.263\n"
                ),
                "frog_cpu_de10_lite.flow.rpt": (
                    "; Flow Status ; Successful - now ;\n"
                ),
                "frog_cpu_de10_lite.sof": "generated\n",
            }
            for name, content in contents.items():
                (output / name).write_text(content, encoding="utf-8")
            return {"command": command, "ok": True, "returncode": 0, "output": "done\n"}

        report = quartus_flow.run(
            self.repo, "fpga-demo", "quartus_full_compile", self._software_image,
            tool_resolver=lambda _name: "quartus_sh",
            command_runner=negative_table_runner,
        )
        self.assertFalse(report["ok"], report)
        self.assertEqual(report["timing"]["slacks"]["setup"], -0.912)
        self.assertIn("negative worst-case timing slack", report["reason"])

    def test_full_compile_rejects_earlier_negative_multicorner_slack(self):
        def multicorner_runner(command, cwd, timeout):
            output = cwd / "output_files"
            output.mkdir(parents=True)
            contents = {
                "frog_cpu_de10_lite.map.rpt": self._ram_summary(),
                "frog_cpu_de10_lite.fit.rpt": "Fitter successful\n",
                "frog_cpu_de10_lite.sta.rpt": (
                    "Info: Quartus Prime Timing Analyzer was successful\n"
                    "Worst-case setup slack is -0.050\n"
                    "Worst-case setup slack is 4.000\n"
                    "Worst-case hold slack is 0.100\n"
                    "Worst-case recovery slack is 1.000\n"
                    "Worst-case removal slack is 1.000\n"
                    "Worst-case minimum pulse width slack is 2.000\n"
                ),
                "frog_cpu_de10_lite.flow.rpt": "; Flow Status ; Successful - now ;\n",
                "frog_cpu_de10_lite.sof": "generated\n",
            }
            for name, content in contents.items():
                (output / name).write_text(content, encoding="utf-8")
            return {"command": command, "ok": True, "returncode": 0, "output": "done\n"}

        report = quartus_flow.run(
            self.repo, "fpga-demo", "quartus_full_compile", self._software_image,
            tool_resolver=lambda _name: "quartus_sh", command_runner=multicorner_runner,
        )
        self.assertFalse(report["ok"], report)
        self.assertEqual(report["timing"]["slacks"]["setup"], -0.05)

    def test_full_compile_accepts_real_quartus_table_and_records_constraint_warning(self):
        def real_table_runner(command, cwd, timeout):
            database = cwd / "db"
            database.mkdir(parents=True)
            (database / "fit-database.bin").write_text(
                "compatible-fit\n", encoding="utf-8"
            )
            output = cwd / "output_files"
            output.mkdir(parents=True)
            contents = {
                "frog_cpu_de10_lite.map.rpt": self._ram_summary(),
                "frog_cpu_de10_lite.fit.rpt": "Fitter successful\n",
                "frog_cpu_de10_lite.sta.rpt": (
                    "Info: Quartus Prime Timing Analyzer was successful\n"
                    "Worst-case setup slack is 0.125\n"
                    "Worst-case hold slack is 0.120\n"
                    "Worst-case recovery slack is 15.546\n"
                    "Worst-case removal slack is 0.494\n"
                    "Worst-case minimum pulse width slack is 9.263\n"
                    "Design is not fully constrained for setup requirements\n"
                ),
                "frog_cpu_de10_lite.flow.rpt": (
                    "; Flow Status ; Successful - now ;\n"
                ),
                "frog_cpu_de10_lite.sof": "generated\n",
            }
            for name, content in contents.items():
                (output / name).write_text(content, encoding="utf-8")
            return {"command": command, "ok": True, "returncode": 0, "output": "done\n"}

        report = quartus_flow.run(
            self.repo, "fpga-demo", "quartus_full_compile", self._software_image,
            tool_resolver=lambda _name: "quartus_sh",
            command_runner=real_table_runner,
        )
        self.assertTrue(report["ok"], report)
        self.assertEqual(report["timing"]["slacks"]["setup"], 0.125)
        self.assertIn("not fully constrained", report["timing"]["warnings"][0])

    def test_new_real_attempt_invalidates_previous_success_evidence(self):
        expected_outputs = (
            "frog_cpu_de10_lite.map.rpt",
            "frog_cpu_de10_lite.fit.rpt",
            "frog_cpu_de10_lite.sta.rpt",
            "frog_cpu_de10_lite.flow.rpt",
            "frog_cpu_de10_lite.sof",
        )

        def successful_runner(command, cwd, timeout):
            database = cwd / "db"
            database.mkdir(parents=True)
            (database / "fit-database.bin").write_text(
                "compatible-fit\n", encoding="utf-8"
            )
            output = cwd / "output_files"
            output.mkdir(parents=True)
            contents = {
                name: "generated\n" for name in expected_outputs
            }
            contents["frog_cpu_de10_lite.map.rpt"] = self._ram_summary()
            contents["frog_cpu_de10_lite.sta.rpt"] = (
                "Info: Quartus Prime Timing Analyzer was successful\n"
                "Worst-case setup slack is 0.125\n"
                "Worst-case hold slack is 0.100\n"
                "Worst-case recovery slack is 1.000\n"
                "Worst-case removal slack is 1.000\n"
                "Worst-case minimum pulse width slack is 2.000\n"
            )
            contents["frog_cpu_de10_lite.flow.rpt"] = (
                "; Flow Status ; Successful - now ;\n"
            )
            for name, text in contents.items():
                (output / name).write_text(text, encoding="utf-8")
            return {
                "command": command,
                "ok": True,
                "returncode": 0,
                "output": "done\n",
            }

        first = quartus_flow.run(
            self.repo,
            "fpga-demo",
            "quartus_full_compile",
            self._software_image,
            tool_resolver=lambda _name: "quartus_sh",
            command_runner=successful_runner,
        )
        self.assertTrue(first["ok"], first)
        flow_root = (
            self.repo / "workdir" / "fpga" / "rv_cpu" / "de10_lite"
            / "fpga-demo" / "quartus_full_compile"
        )
        self.assertTrue(flow_root.is_dir())

        second = quartus_flow.run(
            self.repo,
            "fpga-demo",
            "quartus_full_compile",
            self._software_image,
            tool_resolver=lambda _name: None,
        )
        self.assertFalse(second["ok"])
        self.assertTrue(second["invalidated_previous_output"])
        self.assertFalse(flow_root.exists())

    def test_output_invalidation_rejects_mocked_reparse_ancestor(self):
        flow_root = quartus_flow._flow_root_for_attempt(
            self.repo, "c-smoke", "quartus_synth"
        )
        flow_root.mkdir(parents=True)
        reparse_ancestor = self.repo / quartus_flow.GENERATED_ROOT
        real_stat = os.stat

        def fake_stat(candidate, *args, **kwargs):
            real_stat(candidate, *args, **kwargs)
            attributes = 0
            if candidate == reparse_ancestor:
                attributes = quartus_flow.stat.FILE_ATTRIBUTE_REPARSE_POINT
            return mock.Mock(st_file_attributes=attributes)

        with mock.patch.object(quartus_flow.os, "name", "nt"), \
                mock.patch.object(Path, "is_symlink", return_value=False), \
                mock.patch.object(
                    quartus_flow.os, "stat", autospec=True, side_effect=fake_stat
                ) as stat_call:
            with self.assertRaisesRegex(quartus_flow.QuartusFlowError, "reparse"):
                quartus_flow._invalidate_previous_output(
                    self.repo, {"flow_root": flow_root}
                )
        self.assertTrue(flow_root.is_dir())
        self.assertTrue(
            any(
                call.args[0] == reparse_ancestor
                and call.kwargs.get("follow_symlinks") is False
                for call in stat_call.call_args_list
            )
        )

    def test_real_attempt_invalidates_stale_evidence_before_plan_failure(self):
        flow_root = (
            self.repo / "workdir" / "fpga" / "rv_cpu" / "de10_lite"
            / "fpga-demo" / "quartus_full_compile"
        )
        reports = flow_root / "reports"
        reports.mkdir(parents=True)
        (reports / "quartus_full_compile.json").write_text(
            '{"status":"success"}\n', encoding="utf-8"
        )
        (self.board / "frog_cpu_de10_lite.qsf").write_text("", encoding="utf-8")

        report = quartus_flow.run(
            self.repo,
            "fpga-demo",
            "quartus_full_compile",
            self._software_image,
            tool_resolver=lambda _name: "quartus_sh",
        )
        self.assertFalse(report["ok"])
        self.assertTrue(report["invalidated_previous_output"])
        self.assertIn("SINGLE IMAGE WITH ERAM", report["reason"])
        self.assertFalse(flow_root.exists())

    def test_missing_quartus_is_actionable_and_does_not_build_image(self):
        action = mock.Mock(side_effect=self._software_image)
        report = quartus_flow.run(
            self.repo,
            "c-smoke",
            "quartus_synth",
            action,
            tool_resolver=lambda _name: None,
        )
        self.assertFalse(report["ok"])
        self.assertIn("runner:self-hosted", report["reason"])
        action.assert_called_once_with(
            selector="c-smoke", dry_run=True, toolchain_backend="native"
        )

    def test_software_build_failure_prevents_quartus_execution(self):
        action = mock.Mock(side_effect=[
            self._software_image(
                selector="c-smoke", dry_run=True, toolchain_backend="wsl"
            ),
            {
                "target": "software_image",
                "selector": "c-smoke",
                "dry_run": False,
                "ok": False,
                "compiler": "not-found",
                "toolchain_backend": "wsl",
                "reason": "complete WSL toolchain not found",
                "artifacts": {},
            },
        ])
        runner = mock.Mock()
        report = quartus_flow.run(
            self.repo,
            "c-smoke",
            "quartus_synth",
            action,
            software_toolchain="wsl",
            tool_resolver=lambda _name: "quartus_map",
            command_runner=runner,
        )
        self.assertFalse(report["ok"])
        self.assertIn("software image build failed", report["reason"])
        runner.assert_not_called()


    def test_materialization_rejects_corrupt_mif_and_backend_mismatch(self):
        for mutation, expected in (("mif", "stale"), ("backend", "backend")):
            with self.subTest(mutation=mutation):
                report = self._software_image(
                    selector="c-smoke", dry_run=False, toolchain_backend="wsl"
                )
                if mutation == "mif":
                    (self.repo / report["artifacts"]["imem_mif"]).write_text(
                        "corrupt\n", encoding="utf-8"
                    )
                else:
                    manifest_path = self.repo / report["artifacts"]["image_manifest"]
                    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                    manifest["toolchain"]["backend"] = "native"
                    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
                plan = quartus_flow.build_plan(self.repo, "c-smoke", "quartus_synth")
                with self.assertRaisesRegex(quartus_flow.QuartusFlowError, expected):
                    quartus_flow._materialize(
                        self.repo, plan, report, "wsl"
                    )

    def test_materialization_rejects_report_and_manifest_that_both_mismatch_request(self):
        report = self._software_image(
            selector="c-smoke", dry_run=False, toolchain_backend="native"
        )
        plan = quartus_flow.build_plan(self.repo, "c-smoke", "quartus_synth")
        with self.assertRaisesRegex(quartus_flow.QuartusFlowError, "backend"):
            quartus_flow._materialize(self.repo, plan, report, "wsl")

    def test_output_invalidation_rejects_symlink_ancestor(self):
        outside = self.repo / "outside"
        outside_flow = outside / "c-smoke" / "quartus_synth"
        outside_flow.mkdir(parents=True)
        sentinel = outside_flow / "sentinel.txt"
        sentinel.write_text("preserve\n", encoding="utf-8")
        generated_parent = self.repo / "workdir" / "fpga" / "rv_cpu"
        generated_parent.mkdir(parents=True)
        link = generated_parent / "de10_lite"
        try:
            link.symlink_to(outside, target_is_directory=True)
        except OSError as exc:
            self.skipTest(f"directory symlinks are unavailable: {exc}")

        report = quartus_flow.run(
            self.repo,
            "c-smoke",
            "quartus_synth",
            self._software_image,
            tool_resolver=lambda _name: "quartus_map",
        )
        self.assertFalse(report["ok"], report)
        self.assertIn("refuses symlink ancestor", report["reason"])
        self.assertTrue(sentinel.is_file())

    def test_nonzero_quartus_result_fails_even_with_required_artifact(self):
        def failed_runner(command, cwd, timeout):
            output = cwd / "output_files"
            output.mkdir(parents=True)
            (output / "frog_cpu_de10_lite.map.rpt").write_text(
                "Analysis failed\n", encoding="utf-8"
            )
            return {"command": command, "ok": False, "returncode": 1, "output": "failed\n"}

        report = quartus_flow.run(
            self.repo, "c-smoke", "quartus_synth", self._software_image,
            tool_resolver=lambda _name: "quartus_map", command_runner=failed_runner,
        )
        self.assertFalse(report["ok"], report)
        self.assertEqual(report["returncode"], 1)
        self.assertEqual(report["missing_artifacts"], [])

    def test_command_timeout_terminates_descendant_process_tree(self):
        command = [
            sys.executable,
            "-c",
            (
                "import subprocess, sys, time; "
                "subprocess.Popen([sys.executable, '-c', "
                "'import time; time.sleep(30)']); time.sleep(30)"
            ),
        ]
        started = time.monotonic()
        report = quartus_flow._run_command(command, self.repo, 0.1)
        elapsed = time.monotonic() - started

        self.assertFalse(report["ok"])
        self.assertIsNone(report["returncode"])
        self.assertTrue(report["timed_out"])
        self.assertTrue(report["cleanup_ok"], report)
        self.assertIn("timed out after 0.1 seconds", report["output"])
        self.assertLess(elapsed, 10)

    def test_timed_out_descendant_cannot_create_late_artifact(self):
        late_artifact = self.repo / "late-artifact.txt"
        child = (
            "import pathlib, time; time.sleep(1); "
            f"pathlib.Path({str(late_artifact)!r}).write_text('late')"
        )
        command = [
            sys.executable, "-c",
            "import subprocess, sys; "
            f"subprocess.Popen([sys.executable, '-c', {child!r}]); sys.exit(0)",
        ]
        report = quartus_flow._run_command(command, self.repo, 0.1)
        self.assertFalse(report["ok"])
        self.assertTrue(report["cleanup_ok"], report)
        time.sleep(1.2)
        self.assertFalse(late_artifact.exists())


    def _changed_software_image(self, **kwargs):
        report = self._software_image(**kwargs)
        if kwargs["dry_run"]:
            return report
        path = self.repo / report["artifacts"]["imem_mif"]
        path.write_text(
            "WIDTH=32;\nDEPTH=1;\nADDRESS_RADIX=HEX;\n"
            "DATA_RADIX=HEX;\nCONTENT BEGIN\n"
            "    0000 : A5A55A5A;\nEND;\n",
            encoding="utf-8",
        )
        manifest_path = self.repo / report["artifacts"]["image_manifest"]
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["artifacts"]["imem_mif"]["sha256"] = _sha256(path)
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        return report

    def test_mif_reload_updates_all_bound_mifs_and_assembles_fresh_sof(self):
        base = self._create_full_compile_base()
        calls = []

        def fake_runner(command, cwd, timeout):
            calls.append((command, timeout))
            self.assertTrue((cwd / "db" / "fit-database.bin").is_file())
            if "--update_mif" in command:
                self.assertEqual(timeout, 900)
                return {"ok": True, "returncode": 0, "output": self._reload_mif_output()}
            self.assertEqual(timeout, 900)
            self._write_reload_outputs(cwd)
            return {"ok": True, "returncode": 0, "output": "Assembler successful\n"}

        report = quartus_flow.run_mif_reload(
            self.repo, "fpga-demo", self._changed_software_image,
            tool_resolver=lambda name: f"X:/quartus/{name}",
            command_runner=fake_runner,
        )
        self.assertTrue(report["ok"], report)
        self.assertEqual(report["status"], "success")
        self.assertTrue(report["base_compatibility"]["ok"])
        self.assertTrue(report["memory_initialization"]["payload_changed"])
        self.assertNotEqual(
            report["memory_initialization"]["base_sof_sha256"],
            report["memory_initialization"]["reloaded_sof_sha256"],
        )
        self.assertEqual(len(calls), 2)
        self.assertIn("--update_mif", calls[0][0])
        self.assertEqual(Path(calls[1][0][0]).name, "quartus_asm")
        materialization = json.loads(
            (self.repo / report["materialization_manifest"]).read_text(encoding="utf-8")
        )
        self.assertEqual(
            materialization["schema"], quartus_flow.RELOAD_MATERIALIZATION_SCHEMA
        )
        self.assertEqual(sum(map(len, materialization["bound_mifs"].values())), 10)
        self.assertEqual(
            (self.repo / base["project_dir"] / "output_files" /
             "frog_cpu_de10_lite.sof").read_text(encoding="utf-8"),
            "base-sof\n",
        )

    def test_cross_selector_reload_and_safe_program_preserve_explicit_base(self):
        self._create_full_compile_base(selector="frog-welcome")

        def reload_runner(command, cwd, timeout):
            del timeout
            if "--update_mif" in command:
                return {
                    "ok": True,
                    "returncode": 0,
                    "cleanup_ok": True,
                    "output": self._reload_mif_output(),
                }
            self._write_reload_outputs(cwd)
            return {
                "ok": True,
                "returncode": 0,
                "cleanup_ok": True,
                "output": "Assembler successful\n",
            }

        reload_report = quartus_flow.run_mif_reload(
            self.repo,
            "fpga-demo",
            self._changed_software_image,
            base_selector="frog-welcome",
            tool_resolver=lambda name: f"X:/quartus/{name}",
            command_runner=reload_runner,
        )
        self.assertTrue(reload_report["ok"], reload_report)
        self.assertEqual(reload_report["base_selector"], "frog-welcome")
        self.assertEqual(
            reload_report["base_compatibility"]["selector"], "frog-welcome"
        )
        materialization = json.loads(
            (self.repo / reload_report["materialization_manifest"]).read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(materialization["selector"], "fpga-demo")
        self.assertEqual(materialization["base_selector"], "frog-welcome")

        program_report = fpga_program.run(
            self.repo,
            "fpga-demo",
            lambda selector: self._changed_software_image(
                selector=selector, dry_run=False
            ),
            artifact_flow="reload",
            base_selector="frog-welcome",
            quartus_pgm=str(self._fake_programmer()),
            command_runner=self._successful_program_runner,
        )
        self.assertTrue(program_report["ok"], program_report)
        self.assertEqual(program_report["base_selector"], "frog-welcome")

        report_path = self.repo / reload_report["log"]
        report_path = report_path.parent / "mif_reload.json"
        tampered_report = json.loads(report_path.read_text(encoding="utf-8"))
        tampered_report["base_compatibility"]["selector"] = "fpga-demo"
        report_path.write_text(json.dumps(tampered_report), encoding="utf-8")
        tampered_program = fpga_program.run(
            self.repo,
            "fpga-demo",
            lambda selector: self._changed_software_image(
                selector=selector, dry_run=False
            ),
            artifact_flow="reload",
            base_selector="frog-welcome",
            quartus_pgm=str(self._fake_programmer()),
            command_runner=mock.Mock(),
        )
        self.assertFalse(tampered_program["ok"])
        self.assertIn(
            "reload base compatibility selector is stale or substituted",
            tampered_program["reason"],
        )

        wrong_base = fpga_program.run(
            self.repo,
            "fpga-demo",
            lambda selector: self._changed_software_image(
                selector=selector, dry_run=False
            ),
            artifact_flow="reload",
            base_selector="fpga-demo",
            quartus_pgm=str(self._fake_programmer()),
            command_runner=mock.Mock(),
        )
        self.assertFalse(wrong_base["ok"])
        self.assertIn("base full-compile report", wrong_base["reason"])

    def test_mif_reload_rejects_paths_reported_only_by_warnings(self):
        self._create_full_compile_base()
        calls = []

        def fake_runner(command, cwd, timeout):
            del cwd, timeout
            calls.append(command)
            warnings = []
            for line in self._reload_mif_output().splitlines():
                path = line.split("Processed Memory Initialization File ", 1)[1]
                warnings.append(f"Warning: skipped MIF {path}")
            return {"ok": True, "returncode": 0, "output": "\n".join(warnings)}

        report = quartus_flow.run_mif_reload(
            self.repo, "fpga-demo", self._software_image,
            tool_resolver=lambda name: f"X:/quartus/{name}",
            command_runner=fake_runner,
        )
        self.assertFalse(report["ok"], report)
        self.assertEqual(len(calls), 1)
        self.assertIn("--update_mif", calls[0])
        self.assertIn("did not report processing bound MIF", report["reason"])

    def test_mif_reload_rejects_extra_affirmative_processed_mif_record(self):
        self._create_full_compile_base()
        calls = []

        def fake_runner(command, cwd, timeout):
            del cwd, timeout
            calls.append(command)
            return {
                "ok": True,
                "returncode": 0,
                "output": (
                    self._reload_mif_output()
                    + "Info (39025): Processed Memory Initialization File "
                    "mif/unexpected.mif\n"
                ),
            }

        report = quartus_flow.run_mif_reload(
            self.repo, "fpga-demo", self._software_image,
            tool_resolver=lambda name: f"X:/quartus/{name}",
            command_runner=fake_runner,
        )
        self.assertFalse(report["ok"], report)
        self.assertEqual(len(calls), 1)
        self.assertIn("--update_mif", calls[0])

    def test_mif_reload_rejects_affirmative_paths_from_other_project(self):
        self._create_full_compile_base()
        calls = []

        def fake_runner(command, cwd, timeout):
            del cwd, timeout
            calls.append(command)
            records = []
            for line in self._reload_mif_output().splitlines():
                path = line.split("Processed Memory Initialization File ", 1)[1]
                wrong_path = f"C:/copied/wrong-selector/{path}"
                records.append(
                    "Info (39025): Processed Memory Initialization File "
                    f"{wrong_path} File: {wrong_path} Line: 0"
                )
            return {
                "ok": True,
                "returncode": 0,
                "output": "\n".join(records) + "\n",
            }

        report = quartus_flow.run_mif_reload(
            self.repo, "fpga-demo", self._software_image,
            tool_resolver=lambda name: f"X:/quartus/{name}",
            command_runner=fake_runner,
        )
        self.assertFalse(report["ok"], report)
        self.assertEqual(len(calls), 1)
        self.assertIn("--update_mif", calls[0])
        self.assertIn("did not report processing bound MIF", report["reason"])

    def test_mif_reload_rejects_empty_or_error_assembler_evidence(self):
        cases = ("empty", "error")
        for case in cases:
            with self.subTest(case=case):
                self._create_full_compile_base()

                def fake_runner(command, cwd, timeout, mode=case):
                    del timeout
                    if "--update_mif" in command:
                        return {
                            "ok": True, "returncode": 0,
                            "output": self._reload_mif_output(),
                        }
                    output = cwd / "output_files"
                    output.mkdir(parents=True, exist_ok=True)
                    if mode == "empty":
                        (output / "frog_cpu_de10_lite.asm.rpt").write_bytes(b"")
                        (output / "frog_cpu_de10_lite.sof").write_bytes(b"")
                    else:
                        self._write_reload_outputs(
                            cwd,
                            report_text=(
                                "Assembler report for frog_cpu_de10_lite\n"
                                "; Assembler Status ; Failed ;\n"
                                "Error (1): assembly failed\n"
                            ),
                        )
                    return {"ok": True, "returncode": 0, "output": "done\n"}

                report = quartus_flow.run_mif_reload(
                    self.repo, "fpga-demo", self._software_image,
                    tool_resolver=lambda name: f"X:/quartus/{name}",
                    command_runner=fake_runner,
                )
                self.assertFalse(report["ok"], report)
                self.assertFalse(report["assembler"]["ok"])
                self.assertTrue(report["assembler"]["failures"])

    def test_mif_reload_rejects_assembler_failure_or_timeout(self):
        cases = {
            "nonzero": {
                "ok": False, "returncode": 1, "output": "Error (1): failed\n"
            },
            "timeout": {
                "ok": False, "returncode": None, "timed_out": True,
                "cleanup_ok": True, "output": "timed out\n",
            },
        }
        for name, assembler_result in cases.items():
            with self.subTest(name=name):
                self._create_full_compile_base()
                calls = []

                def fake_runner(command, cwd, timeout, result=assembler_result):
                    del cwd, timeout
                    calls.append(command)
                    if "--update_mif" in command:
                        return {
                            "ok": True, "returncode": 0,
                            "output": self._reload_mif_output(),
                        }
                    return dict(result)

                report = quartus_flow.run_mif_reload(
                    self.repo, "fpga-demo", self._software_image,
                    tool_resolver=lambda tool: f"X:/quartus/{tool}",
                    command_runner=fake_runner,
                )
                self.assertFalse(report["ok"], report)
                self.assertEqual(len(calls), 2)

    def test_mif_reload_rejects_substituted_base_database_and_artifact(self):
        cases = ("database", "sof")
        for case in cases:
            with self.subTest(case=case):
                base = self._create_full_compile_base()
                if case == "database":
                    target = (
                        self.repo / base["project_dir"] / "db"
                        / "fit-database.bin"
                    )
                    expected_reason = "database is stale or substituted"
                else:
                    target = (
                        self.repo / base["project_dir"] / "output_files"
                        / "frog_cpu_de10_lite.sof"
                    )
                    expected_reason = "artifact is missing or stale"
                target.write_text(f"substituted-{case}\n", encoding="utf-8")
                runner = mock.Mock()
                report = quartus_flow.run_mif_reload(
                    self.repo, "fpga-demo", self._software_image,
                    tool_resolver=lambda name: f"X:/quartus/{name}",
                    command_runner=runner,
                )
                self.assertFalse(report["ok"], report)
                self.assertIn(expected_reason, report["reason"])
                runner.assert_not_called()

    def test_mif_reload_rechecks_base_after_software_build_before_execution(self):
        base = self._create_full_compile_base()
        action = mock.Mock(side_effect=self._software_image)
        original = action.side_effect

        def mutate_after_validation(**kwargs):
            result = original(**kwargs)
            if not kwargs["dry_run"]:
                database = (
                    self.repo / base["project_dir"] / "db" / "fit-database.bin"
                )
                database.write_text("raced-fit\n", encoding="utf-8")
            return result

        action.side_effect = mutate_after_validation
        runner = mock.Mock()
        report = quartus_flow.run_mif_reload(
            self.repo, "fpga-demo", action,
            tool_resolver=lambda name: f"X:/quartus/{name}",
            command_runner=runner,
        )
        self.assertFalse(report["ok"], report)
        self.assertIn("isolated base-project copy", report["reason"])
        runner.assert_not_called()

    def test_mif_reload_rejects_generated_mif_substitution_during_copy(self):
        self._create_full_compile_base()
        original_copy = quartus_flow.shutil.copy2

        def substituting_copy(source, destination, *args, **kwargs):
            result = original_copy(source, destination, *args, **kwargs)
            if Path(source).name == "fpga-demo.imem.mif":
                Path(destination).write_text("substituted\n", encoding="utf-8")
            return result

        runner = mock.Mock()
        with mock.patch.object(
            quartus_flow.shutil, "copy2", side_effect=substituting_copy
        ):
            report = quartus_flow.run_mif_reload(
                self.repo, "fpga-demo", self._software_image,
                tool_resolver=lambda name: f"X:/quartus/{name}",
                command_runner=runner,
            )
        self.assertFalse(report["ok"], report)
        self.assertIn("staged imem MIF differs", report["reason"])
        runner.assert_not_called()

    def test_mif_reload_normalizes_malformed_nested_base_report(self):
        base = self._create_full_compile_base()
        report_path = self.repo / base["project_dir"]
        report_path = (
            report_path.parents[4] / "reports" / "quartus_full_compile.json"
        )
        payload = json.loads(report_path.read_text(encoding="utf-8"))
        payload["timing"] = []
        report_path.write_text(json.dumps(payload), encoding="utf-8")
        report = quartus_flow.run_mif_reload(
            self.repo, "fpga-demo", self._software_image,
            tool_resolver=lambda name: f"X:/quartus/{name}",
        )
        self.assertFalse(report["ok"], report)
        self.assertIn("timing evidence must be a mapping", report["reason"])

    def test_mif_reload_rejects_incomplete_quartus_processed_mif_evidence(self):
        self._create_full_compile_base()
        missing = "mif/frog_cpu_de10_lite.vga_font.lane3.mif"
        calls = []

        def fake_runner(command, cwd, timeout):
            calls.append(command)
            del timeout
            if "--update_mif" in command:
                return {
                    "ok": True,
                    "returncode": 0,
                    "output": self._reload_mif_output(missing=missing),
                }
            output = cwd / "output_files"
            (output / "frog_cpu_de10_lite.asm.rpt").write_text(
                "Assembler successful\n", encoding="utf-8"
            )
            (output / "frog_cpu_de10_lite.sof").write_text(
                "refreshed-sof\n", encoding="utf-8"
            )
            return {"ok": True, "returncode": 0, "output": "assembled\n"}

        report = quartus_flow.run_mif_reload(
            self.repo, "fpga-demo", self._software_image,
            tool_resolver=lambda name: f"X:/quartus/{name}",
            command_runner=fake_runner,
        )
        self.assertFalse(report["ok"])
        self.assertEqual(len(calls), 1)
        self.assertIn("--update_mif", calls[0])
        self.assertIn(
            "did not report processing bound MIF", report["reason"]
        )
        self.assertFalse(
            report["memory_initialization"]["bindings"]["vga_font"][3]
            ["quartus_cdb_processed"]
        )

    def test_mif_reload_dry_run_is_write_free_without_base_compile(self):
        report = quartus_flow.run_mif_reload(
            self.repo, "fpga-demo", self._software_image,
            dry_run=True, tool_resolver=lambda _name: None,
        )
        self.assertTrue(report["ok"], report)
        self.assertEqual(report["status"], "planned")
        self.assertFalse(report["base_compatibility"]["checked"])
        self.assertEqual(report["written"], [])
        self.assertFalse((self.repo / "workdir").exists())

    def test_mif_reload_refuses_missing_same_selector_base(self):
        action = mock.Mock(side_effect=self._software_image)
        report = quartus_flow.run_mif_reload(
            self.repo, "c-smoke", action,
            tool_resolver=lambda name: f"X:/quartus/{name}",
        )
        self.assertFalse(report["ok"])
        self.assertIn("base full-compile report", report["reason"])
        action.assert_called_once_with(
            selector="c-smoke", dry_run=True, toolchain_backend="native"
        )

    def test_mif_reload_refuses_missing_fitted_database(self):
        self._create_full_compile_base()
        database = (
            self.repo / "workdir" / "fpga" / "rv_cpu" / "de10_lite"
            / "fpga-demo" / "quartus_full_compile" / "project" / "src"
            / "fpga" / "rv_cpu" / "de10_lite" / "db"
        )
        (database / "fit-database.bin").unlink()
        report = quartus_flow.run_mif_reload(
            self.repo, "fpga-demo", self._software_image,
            tool_resolver=lambda name: f"X:/quartus/{name}",
        )
        self.assertFalse(report["ok"])
        self.assertIn("fitted database is missing or empty", report["reason"])

    def test_mif_reload_rejects_unapproved_post_quartus_qsf_change(self):
        base = self._create_full_compile_base()
        qsf = self.repo / base["project_dir"] / "frog_cpu_de10_lite.qsf"
        with qsf.open("a", encoding="utf-8") as stream:
            stream.write(
                '\nset_global_assignment -name OPTIMIZATION_MODE "AGGRESSIVE"\n'
            )
        action = mock.Mock(side_effect=self._software_image)
        report = quartus_flow.run_mif_reload(
            self.repo, "fpga-demo", action,
            tool_resolver=lambda name: f"X:/quartus/{name}",
        )
        self.assertFalse(report["ok"])
        self.assertIn(
            "changes beyond allowed Quartus-managed metadata", report["reason"]
        )
        action.assert_called_once_with(
            selector="fpga-demo", dry_run=True, toolchain_backend="native"
        )

    def test_mif_reload_refuses_base_after_structural_source_change(self):
        self._create_full_compile_base()
        (self.repo / "src" / "rtl" / "pkg.sv").write_text(
            "package pkg; localparam int CHANGED = 1; endpackage\n",
            encoding="utf-8",
        )
        action = mock.Mock(side_effect=self._software_image)
        report = quartus_flow.run_mif_reload(
            self.repo, "fpga-demo", action,
            tool_resolver=lambda name: f"X:/quartus/{name}",
        )
        self.assertFalse(report["ok"])
        self.assertIn("base design input changed", report["reason"])
        action.assert_called_once_with(
            selector="fpga-demo", dry_run=True, toolchain_backend="native"
        )

    def test_mif_reload_never_assembles_after_database_update_failure(self):
        self._create_full_compile_base()
        runner = mock.Mock(return_value={
            "ok": False, "returncode": 1, "output": "Error (1): update failed\n"
        })
        report = quartus_flow.run_mif_reload(
            self.repo, "fpga-demo", self._software_image,
            tool_resolver=lambda name: f"X:/quartus/{name}",
            command_runner=runner,
        )
        self.assertFalse(report["ok"])
        self.assertEqual(runner.call_count, 1)
        self.assertNotIn("assembler", {
            stage for stage, result in report["commands"].items() if "ok" in result
        })
        self.assertIn("frog_cpu_de10_lite.sof", report["missing_artifacts"])

    def test_mif_reload_rejects_stale_sof_when_payload_changed(self):
        unchanged_sof = b"unchanged-sof\n" * 128
        base = self._create_full_compile_base(
            sof_text=unchanged_sof.decode("utf-8")
        )
        unchanged_sof = (
            self.repo / base["project_dir"] / "output_files"
            / "frog_cpu_de10_lite.sof"
        ).read_bytes()

        def fake_runner(command, cwd, timeout):
            del timeout
            if "--update_mif" in command:
                return {"ok": True, "returncode": 0, "output": self._reload_mif_output()}
            self._write_reload_outputs(cwd, sof_payload=unchanged_sof)
            return {"ok": True, "returncode": 0, "output": "assembled\n"}

        report = quartus_flow.run_mif_reload(
            self.repo, "fpga-demo", self._changed_software_image,
            tool_resolver=lambda name: f"X:/quartus/{name}",
            command_runner=fake_runner,
        )
        self.assertFalse(report["ok"])
        self.assertIn("SOF hash did not change", report["reason"])

    def test_mif_reload_rejects_quartus_missing_mif_warning(self):
        self._create_full_compile_base()
        runner = mock.Mock(return_value={
            "ok": True,
            "returncode": 0,
            "output": "Warning: Cannot find Memory Initialization File - setting all initial values to 0\n",
        })
        report = quartus_flow.run_mif_reload(
            self.repo, "fpga-demo", self._software_image,
            tool_resolver=lambda name: f"X:/quartus/{name}",
            command_runner=runner,
        )
        self.assertFalse(report["ok"])
        self.assertEqual(runner.call_count, 1)
        self.assertIn("clean update_mif", "; ".join(
            report["memory_initialization"]["failures"]
        ))


class QuartusBuilderCliTests(unittest.TestCase):

    def test_direct_safe_program_dispatches_all_safety_selectors(self):
        planned = {
            "schema": fpga_program.PROGRAM_SCHEMA,
            "target": "safe_program",
            "selector": "fpga-demo",
            "dry_run": True,
            "ok": True,
            "status": "planned",
        }
        with mock.patch.object(
            frog_builder, "run_safe_program", return_value=planned
        ) as run:
            stdout = io.StringIO()
            with mock.patch("sys.stdout", stdout):
                rc = frog_builder.main([
                    "-safe_program",
                    "-selector", "fpga-demo",
                    "-base_selector", "frog-welcome",
                    "-artifact_flow", "reload",
                    "-quartus_pgm", "workdir/build/quartus/bin/quartus_pgm",
                    "-cable", "USB-Blaster [USB-0]",
                    "-dry_run",
                    "-json",
                ])
        self.assertEqual(rc, 0)
        run.assert_called_once_with(
            selector="fpga-demo",
            dry_run=True,
            artifact_flow="reload",
            quartus_pgm_path="workdir/build/quartus/bin/quartus_pgm",
            cable="USB-Blaster [USB-0]",
            base_selector="frog-welcome",
        )
        self.assertEqual(json.loads(stdout.getvalue())["status"], "planned")

    def test_direct_safe_program_rejects_unknown_selector_and_bad_flags(self):
        stdout = io.StringIO()
        with mock.patch("sys.stdout", stdout):
            rc = frog_builder.main([
                "-safe_program", "-selector", "not-registered",
                "-dry_run", "-json",
            ])
        self.assertEqual(rc, 1)
        report = json.loads(stdout.getvalue())
        self.assertFalse(report["ok"])
        self.assertIn("unsupported FPGA image selector", report["reason"])

        with mock.patch.object(frog_builder, "run_safe_program") as run:
            with mock.patch("sys.stderr", io.StringIO()):
                rc = frog_builder.main(["-safe_program", "-unknown"])
        self.assertEqual(rc, 2)
        run.assert_not_called()
    def test_direct_quartus_actions_dispatch_selector_and_dry_run(self):
        planned = {
            "target": "quartus_synth",
            "selector": "c-smoke",
            "ok": True,
            "status": "planned",
            "dry_run": True,
            "reason": "planned",
            "written": [],
        }
        with mock.patch.object(
            frog_builder, "run_quartus_synth", return_value=planned
        ) as action, mock.patch("sys.stdout", new_callable=io.StringIO) as output:
            result = frog_builder.main([
                "-quartus_synth", "-selector", "c-smoke",
                "-software_toolchain", "wsl", "-dry_run", "-json",
            ])
        self.assertEqual(result, 0)
        self.assertEqual(json.loads(output.getvalue())["status"], "planned")
        action.assert_called_once_with(
            selector="c-smoke",
            dry_run=True,
            software_toolchain="wsl",
        )

    def test_direct_mif_reload_dispatches_selector_backend_and_dry_run(self):
        planned = {
            "target": "mif_reload",
            "selector": "fpga-demo",
            "ok": True,
            "status": "planned",
            "dry_run": True,
            "reason": "planned",
            "written": [],
        }
        with mock.patch.object(
            frog_builder, "run_mif_reload", return_value=planned
        ) as action, mock.patch(
            "sys.stdout", new_callable=io.StringIO
        ) as output:
            result = frog_builder.main([
                "-mif_reload", "-selector", "fpga-demo",
                "-base_selector", "frog-welcome",
                "-software_toolchain", "wsl", "-dry_run", "-json",
            ])
        self.assertEqual(result, 0)
        self.assertEqual(json.loads(output.getvalue())["target"], "mif_reload")
        action.assert_called_once_with(
            selector="fpga-demo",
            dry_run=True,
            software_toolchain="wsl",
            base_selector="frog-welcome",
        )

    def test_direct_quartus_actions_share_manifest_default_selector(self):
        planned = {
            "target": "quartus_synth",
            "selector": quartus_flow.DEFAULT_SELECTOR,
            "ok": True,
            "status": "planned",
            "dry_run": True,
            "reason": "planned",
            "written": [],
        }
        with mock.patch.object(
            frog_builder, "run_quartus_synth", return_value=planned
        ) as action, mock.patch("sys.stdout", new_callable=io.StringIO):
            result = frog_builder.main([
                "-quartus_synth", "-dry_run", "-json",
            ])
        self.assertEqual(result, 0)
        action.assert_called_once_with(
            selector=quartus_flow.DEFAULT_SELECTOR,
            dry_run=True,
            software_toolchain="native",
        )

    def test_direct_quartus_actions_reject_bad_flags_without_running(self):
        cases = (
            (["-quartus_synth", "-dry_rum"], 2),
            (["-quartus_synth", "-selector"], 2),
            (["-quartus_full_compile", "-bogus", "-dry_run"], 2),
            (["-quartus_full_compile", "--help"], 0),
            (["-mif_reload", "-unknown"], 2),
        )
        for argv, expected in cases:
            with self.subTest(argv=argv), mock.patch.object(
                frog_builder, "run_quartus_synth"
            ) as synth, mock.patch.object(
                frog_builder, "run_quartus_full_compile"
            ) as full, mock.patch.object(
                frog_builder, "run_mif_reload"
            ) as reload_action, mock.patch(
                "sys.stdout", new_callable=io.StringIO
            ), mock.patch(
                "sys.stderr", new_callable=io.StringIO
            ):
                self.assertEqual(frog_builder.main(argv), expected)
                synth.assert_not_called()
                full.assert_not_called()
                reload_action.assert_not_called()

    def test_checked_in_quartus_plan_contains_csr_dependency(self):
        plan = quartus_flow.build_plan(
            frog_builder.REPO_ROOT, "c-smoke", "quartus_synth"
        )
        sources = {
            path.relative_to(frog_builder.REPO_ROOT).as_posix()
            for path in plan["source_paths"]
        }
        self.assertIn("src/rtl/rv_cpu/rv_csr.sv", sources)

    def test_target_taxonomy_marks_quartus_actions_implemented(self):
        targets = {target.name: target for target in frog_builder.TARGETS}
        for name in (
            "quartus_synth", "quartus_full_compile", "mif_reload",
            "safe_program",
        ):
            self.assertEqual(targets[name].status, "implemented")
            self.assertEqual(targets[name].runner, "self-hosted")

    def test_config_qa_includes_quartus_board_manifest_contract(self):
        report = frog_builder.run_config_qa()
        checks = {check["path"]: check for check in report["checks"]}
        board = checks["src/fpga/rv_cpu/de10_lite/build.yaml"]
        self.assertTrue(board["ok"], board)
        markers = frog_builder.CONFIG_REQUIREMENTS[board["path"]]
        self.assertIn("tool: quartus_map", markers)
        self.assertIn("tool: quartus_sh", markers)
        self.assertIn("mif_reload:", markers)
        self.assertIn("tool: quartus_cdb", markers)
        self.assertIn("assembler: quartus_asm", markers)


if __name__ == "__main__":
    unittest.main()
