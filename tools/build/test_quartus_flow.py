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
            output = cwd / "output_files"
            output.mkdir(parents=True)
            contents = {
                "frog_cpu_de10_lite.map.rpt": "Analysis successful\n",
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

    def test_full_compile_rejects_timing_failure_evidence(self):
        def timing_failure_runner(command, cwd, timeout):
            output = cwd / "output_files"
            output.mkdir(parents=True)
            contents = {
                "frog_cpu_de10_lite.map.rpt": "Analysis successful\n",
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
                "frog_cpu_de10_lite.map.rpt": "Analysis successful\n",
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
                "frog_cpu_de10_lite.map.rpt": "Analysis successful\n",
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
            output = cwd / "output_files"
            output.mkdir(parents=True)
            contents = {
                "frog_cpu_de10_lite.map.rpt": "Analysis successful\n",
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
            output = cwd / "output_files"
            output.mkdir(parents=True)
            contents = {
                name: "generated\n" for name in expected_outputs
            }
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
        self.assertIn("does not declare any", report["reason"])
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
        )
        for argv, expected in cases:
            with self.subTest(argv=argv), mock.patch.object(
                frog_builder, "run_quartus_synth"
            ) as synth, mock.patch.object(
                frog_builder, "run_quartus_full_compile"
            ) as full, mock.patch(
                "sys.stdout", new_callable=io.StringIO
            ), mock.patch(
                "sys.stderr", new_callable=io.StringIO
            ):
                self.assertEqual(frog_builder.main(argv), expected)
                synth.assert_not_called()
                full.assert_not_called()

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
