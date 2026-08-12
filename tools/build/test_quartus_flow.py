"""Tests for the builder-owned Quartus synthesis and full-compile flow."""

import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools.build import frog_builder, quartus_flow


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class QuartusFlowTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.addCleanup(self.tempdir.cleanup)
        self.repo = Path(self.tempdir.name)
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
        (self.board / "frog_cpu_de10_lite.qpf").write_text(
            'PROJECT_REVISION = "frog_cpu_de10_lite"\n', encoding="utf-8"
        )
        (self.board / "frog_cpu_de10_lite.qsf").write_text(
            "\n".join([
                "set_global_assignment -name SYSTEMVERILOG_FILE top.sv",
                "set_global_assignment -name SYSTEMVERILOG_FILE ../../../rtl/pkg.sv",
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
software_image:
  default_selector: fpga-demo
  manifest_schema: frog.generated_software_image.v1
  required_memories: [imem, dmem, vga_text, vga_font]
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
generated_root: workdir/fpga/rv_cpu/de10_lite
generated_ignored:
  - db/
  - output_files/
""",
            encoding="utf-8",
        )

    def _software_image(self, *, selector, dry_run):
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
                path.write_text("WIDTH=8;\nDEPTH=1;\n", encoding="utf-8")
                generated[key] = {
                    "path": artifacts[key],
                    "sha256": _sha256(path),
                }
            manifest_path.write_text(
                json.dumps({
                    "schema": quartus_flow.GENERATED_IMAGE_SCHEMA,
                    "status": "success",
                    "selector": selector,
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
            "reason": "planned" if dry_run else "built",
            "artifacts": artifacts,
        }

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
        self.assertFalse((self.repo / "workdir").exists())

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
            output = cwd / "output_files"
            output.mkdir(parents=True)
            for name in expected_outputs:
                (output / name).write_text("generated\n", encoding="utf-8")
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
        self.assertEqual(report["status"], "success")
        self.assertEqual(report["missing_artifacts"], [])
        materialization = json.loads(
            (self.repo / report["materialization_manifest"]).read_text(encoding="utf-8")
        )
        self.assertEqual(materialization["schema"], quartus_flow.MATERIALIZATION_SCHEMA)
        self.assertEqual(set(materialization["staged_mifs"]), {
            "imem", "dmem", "vga_text", "vga_font",
        })
        materialized_qsf = (
            self.repo / report["project_dir"] / "frog_cpu_de10_lite.qsf"
        ).read_text(encoding="utf-8")
        self.assertEqual(materialized_qsf.count("MIF_FILE"), 4)
        for source in materialization["sources"]:
            self.assertEqual(
                source["sha256"],
                _sha256(self.repo / source["materialized"]),
            )
        self.assertTrue(all(item["present"] for item in report["artifacts"].values()))
        self.assertTrue(any(path.endswith("quartus_full_compile.json") for path in report["written"]))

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
        action.assert_called_once_with(selector="c-smoke", dry_run=True)


class QuartusBuilderCliTests(unittest.TestCase):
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
                "-quartus_synth", "-selector", "c-smoke", "-dry_run", "-json",
            ])
        self.assertEqual(result, 0)
        self.assertEqual(json.loads(output.getvalue())["status"], "planned")
        action.assert_called_once_with(selector="c-smoke", dry_run=True)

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
            selector=quartus_flow.DEFAULT_SELECTOR, dry_run=True
        )

    def test_target_taxonomy_marks_quartus_actions_implemented(self):
        targets = {target.name: target for target in frog_builder.TARGETS}
        for name in ("quartus_synth", "quartus_full_compile"):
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


if __name__ == "__main__":
    unittest.main()
