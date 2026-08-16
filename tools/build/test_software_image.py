"""Focused tests for software-image generation."""

import json
import os
import time
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools.build import memory_map, software_image


class _CanonicalContractFixture:
    def setUp(self):
        repo_root = Path(__file__).resolve().parents[2]
        model = memory_map.load_repo_model(repo_root)
        report = {
            "schema": memory_map.REPORT_SCHEMA,
            "ok": True,
            "action": "check",
            "model": {
                "schema": memory_map.MODEL_SCHEMA,
                "sha256": model.canonical_sha256,
            },
            "consumers": [],
            "diagnostics": [],
        }
        patches = [
            mock.patch.object(software_image.memory_map, "load_repo_model", return_value=model),
            mock.patch.object(software_image.memory_map, "check_contract", return_value=report),
            mock.patch.object(software_image.memory_map, "validate_selector_manifest"),
        ]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)


class SoftwareImageTests(_CanonicalContractFixture, unittest.TestCase):
    def test_binary_to_mif_uses_little_endian_words(self):
        mif = software_image.binary_to_mif(bytes.fromhex("1301000047465246"), 3)
        self.assertIn("0000 : 00000113;", mif)
        self.assertIn("0001 : 46524647;", mif)
        self.assertIn("[0002..0002] : 00000000;", mif)

    def test_missing_toolchain_is_actionable(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            manifest = root / "source.json"
            (root / "frog.ld").write_text("linker", encoding="utf-8")
            (root / "memory.yaml").write_text("regions: []", encoding="utf-8")
            manifest.write_text(json.dumps({
                "selector": "c-smoke", "sources": [],
                "linker_script": "frog.ld", "memory_map": "memory.yaml",
            }), encoding="utf-8")
            with mock.patch.object(software_image, "find_toolchain", return_value=None):
                result = software_image.build(root, manifest, root / "workdir")
        self.assertFalse(result["ok"])
        self.assertIn("not found on PATH", result["reason"])

    def test_wsl_toolchain_discovery_requires_complete_gcc_and_binutils(self):
        launcher = "C:\\Windows\\System32\\wsl.exe"

        def fake_run(command, cwd, timeout=120):
            if command[2:4] == ["wslpath", "-a"]:
                return {
                    "command": command, "ok": True, "returncode": 0,
                    "output": "/mnt/c/repo\n",
                }
            if command[-1] == "command -v setsid":
                return {
                    "command": command, "ok": True, "returncode": 0,
                    "output": "/usr/bin/setsid\n",
                }
            if command[-1] == "command -v timeout":
                return {
                    "command": command, "ok": True, "returncode": 0,
                    "output": "/usr/bin/timeout\n",
                }
            if 'directory/kill' in command[-1]:
                return {
                    "command": command, "ok": True, "returncode": 0,
                    "output": "/usr/bin/kill\n",
                }
            executable = command[-1].split()[-1]
            return {
                "command": command, "ok": True, "returncode": 0,
                "output": f"/usr/bin/{executable}\n",
            }

        with mock.patch.object(
            software_image.shutil,
            "which",
            side_effect=lambda name: launcher if name == "wsl.exe" else None,
        ), mock.patch.object(software_image, "run", side_effect=fake_run):
            tools = software_image.find_toolchain("wsl", Path("C:/repo"))

        self.assertIsNotNone(tools)
        self.assertEqual(tools["backend"], "wsl")
        self.assertEqual(tools["gcc"], "/usr/bin/riscv64-unknown-elf-gcc")
        self.assertEqual(tools["objcopy"], "/usr/bin/riscv64-unknown-elf-objcopy")
        self.assertEqual(tools["timeout"], "/usr/bin/timeout")
        self.assertEqual(tools["kill"], "/usr/bin/kill")
        self.assertEqual(tools["wsl_root"], "/mnt/c/repo")

    def _discover_wsl_with_missing_watchdog_tool(self, missing):
        launcher = "C:\\Windows\\System32\\wsl.exe"

        def fake_run(command, cwd, timeout=120):
            del cwd, timeout
            if command[2:4] == ["wslpath", "-a"]:
                return {"ok": True, "output": "/mnt/c/repo\n"}
            if command[-1] == "command -v setsid":
                return {"ok": True, "output": "/usr/bin/setsid\n"}
            if command[-1] == "command -v timeout":
                return {
                    "ok": missing != "timeout",
                    "output": "" if missing == "timeout" else "/usr/bin/timeout\n",
                }
            if 'directory/kill' in command[-1]:
                return {
                    "ok": missing != "kill",
                    "output": "" if missing == "kill" else "/usr/bin/kill\n",
                }
            return {"ok": True, "output": "/usr/bin/tool\n"}

        with mock.patch.object(
            software_image.shutil,
            "which",
            side_effect=lambda name: launcher if name == "wsl.exe" else None,
        ), mock.patch.object(software_image, "run", side_effect=fake_run):
            return software_image.find_toolchain("wsl", Path("C:/repo"))

    def test_wsl_toolchain_discovery_requires_timeout(self):
        self.assertIsNone(
            self._discover_wsl_with_missing_watchdog_tool("timeout")
        )

    def test_wsl_toolchain_discovery_requires_external_kill(self):
        self.assertIsNone(
            self._discover_wsl_with_missing_watchdog_tool("kill")
        )

    def test_wsl_command_translates_repo_paths_and_keeps_native_outputs(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            cwd = root / "workdir" / "objects"
            cwd.mkdir(parents=True)
            command = [
                "/usr/bin/riscv64-unknown-elf-gcc",
                f"-I{root / 'src' / 'sw' / 'include'}",
                str(root / "src" / "sw" / "main.c"),
            ]
            toolchain = {
                "backend": "wsl",
                "launcher": "C:\\Windows\\System32\\wsl.exe",
                "setsid": "/usr/bin/setsid",
                "timeout": "/usr/bin/timeout",
                "kill": "/usr/bin/kill",
                "wsl_root": "/mnt/c/repo",
            }
            successful = {
                "command": [], "ok": True, "returncode": 0,
                "output": "FROG_TIMEOUT_STATUS:0\nFROG_CLEANUP_STATUS:0\n",
            }
            with mock.patch.object(
                software_image.process_runner, "run_command", return_value=successful
            ) as runner:
                result = software_image._run_toolchain_command(
                    command, cwd, root, toolchain
                )
            self.assertTrue(result["ok"])
            called = runner.call_args.args[0]
            self.assertEqual(called[:5], [
                "C:\\Windows\\System32\\wsl.exe",
                "--cd", "/mnt/c/repo/workdir/objects", "--exec", "sh",
            ])
            self.assertIn("/usr/bin/riscv64-unknown-elf-gcc", called)
            self.assertIn("-I/mnt/c/repo/src/sw/include", called)
            self.assertIn("sh", called)
            self.assertTrue(any("FROG_TIMEOUT_STATUS" in item for item in called))
            self.assertTrue(any("FROG_CLEANUP_STATUS" in item for item in called))
            self.assertIn("/usr/bin/timeout", called)
            self.assertIn("/usr/bin/setsid", called)
            self.assertIn("/usr/bin/kill", called)

    def test_wsl_command_rejects_failed_cleanup_verification(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            cwd = root / "workdir"
            cwd.mkdir()
            toolchain = {
                "backend": "wsl",
                "launcher": "wsl.exe",
                "setsid": "/usr/bin/setsid",
                "timeout": "/usr/bin/timeout",
                "kill": "/usr/bin/kill",
                "wsl_root": "/mnt/c/repo",
            }
            incomplete = {
                "command": [], "ok": True, "returncode": 0,
                "output": "FROG_TIMEOUT_STATUS:0\nFROG_CLEANUP_STATUS:1\n",
            }
            with mock.patch.object(
                software_image.process_runner, "run_command", return_value=incomplete
            ):
                result = software_image._run_toolchain_command(
                    ["/usr/bin/tool"], cwd, root, toolchain
                )
            self.assertFalse(result["ok"], result)
            self.assertFalse(result["cleanup_ok"], result)
            self.assertIn("cleanup could not be verified", result["output"])

    @unittest.skipUnless(os.name == "nt", "WSL timeout cleanup requires Windows")
    def test_wsl_timeout_terminates_linux_descendant_before_late_artifact(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as temporary:
            root = Path(temporary).resolve()
            toolchain = software_image.find_toolchain("wsl", root)
            if toolchain is None:
                self.skipTest("complete WSL RISC-V toolchain is unavailable")
            late_artifact = root / "late-wsl-artifact.txt"
            wsl_artifact = software_image._wslize_argument(
                str(late_artifact), root, toolchain["wsl_root"]
            )
            result = software_image._run_toolchain_command(
                [
                    "/bin/sh", "-c",
                    f"sleep 1; printf late > '{wsl_artifact}'",
                ],
                root,
                root,
                toolchain,
                timeout=0.1,
            )
            self.assertFalse(result["ok"], result)
            self.assertTrue(result["timed_out"], result)
            self.assertTrue(result["cleanup_ok"], result)
            time.sleep(1.2)
            self.assertFalse(late_artifact.exists())

    @unittest.skipUnless(os.name == "nt", "WSL cleanup requires Windows")
    def test_wsl_parent_exit_kills_background_descendant_before_success(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as temporary:
            root = Path(temporary).resolve()
            toolchain = software_image.find_toolchain("wsl", root)
            if toolchain is None:
                self.skipTest("complete WSL RISC-V toolchain is unavailable")
            late_artifact = root / "late-parent-exit-artifact.txt"
            wsl_artifact = software_image._wslize_argument(
                str(late_artifact), root, toolchain["wsl_root"]
            )
            result = software_image._run_toolchain_command(
                [
                    "/usr/bin/python3", "-c",
                    "import os, subprocess, sys; "
                    "subprocess.Popen(['sh', '-c', "
                    "'sleep 1; printf late > \"$1\"', "
                    "'frog-child', sys.argv[1]], stdin=subprocess.DEVNULL, "
                    "stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); "
                    "os._exit(0)",
                    wsl_artifact,
                ],
                root,
                root,
                toolchain,
                timeout=5,
            )
            self.assertTrue(result["ok"], result)
            self.assertTrue(result["cleanup_ok"], result)
            time.sleep(1.2)
            self.assertFalse(late_artifact.exists())

    def test_missing_wsl_toolchain_is_actionable(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            manifest = root / "source.json"
            (root / "frog.ld").write_text("linker", encoding="utf-8")
            (root / "memory.yaml").write_text("regions: []", encoding="utf-8")
            manifest.write_text(json.dumps({
                "selector": "c-smoke", "sources": [],
                "linker_script": "frog.ld", "memory_map": "memory.yaml",
            }), encoding="utf-8")
            with mock.patch.object(software_image, "find_toolchain", return_value=None):
                result = software_image.build(
                    root, manifest, root / "workdir", toolchain_backend="wsl"
                )
        self.assertFalse(result["ok"])
        self.assertIn("default WSL distribution", result["reason"])
        self.assertEqual(result["toolchain_backend"], "wsl")

    def test_nm_failure_uses_objdump_fallback_and_keeps_outputs(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for source in ("crt0.S", "runtime.c", "c_smoke.c", "frog.ld"):
                (root / source).write_text("source", encoding="utf-8")
            manifest = root / "source.json"
            manifest.write_text(json.dumps({
                "selector": "c-smoke",
                "entry": "_start",
                "architecture": "rv32i",
                "abi": "ilp32",
                "sources": ["crt0.S", "runtime.c", "c_smoke.c"],
                "linker_script": "frog.ld",
                "memory_map": "memory_map.yaml",
                "memory_regions": {
                    "imem": {"size": 16}, "dmem": {"size": 16},
                    "vga_text": {"size": 16}, "vga_font": {"size": 16}
                },
            }), encoding="utf-8")
            (root / "memory_map.yaml").write_text(
                "regions:\n  - name: imem\n    base: 0x0\n    size: 0x10\n"
                "  - name: dmem\n    base: 0x10000000\n    size: 0x10\n"
                "  - name: vga_text\n    base: 0x20001000\n    size: 0x10\n"
                "  - name: vga_font\n    base: 0x20002000\n    size: 0x10\n",
                encoding="utf-8",
            )
            output = root / "workdir" / "c-smoke"
            tools = {"prefix": "riscv64-unknown-elf-", "gcc": "gcc",
                     "objcopy": "objcopy", "objdump": "objdump",
                     "size": "size", "nm": "nm"}

            def fake_run(command, command_cwd, timeout=120):
                del timeout
                if command == ["gcc", "--version"]:
                    return {"command": command, "ok": True, "returncode": 0,
                            "output": "fake gcc 1.0\n"}
                if command[0] == "gcc":
                    output_path = Path(command[command.index("-o") + 1])
                    if not output_path.is_absolute():
                        output_path = command_cwd / output_path
                    output_path.write_bytes(b"ELF")
                    map_args = [item for item in command if item.startswith("-Wl,-Map=")]
                    if map_args:
                        Path(map_args[0].split("=", 1)[1]).write_text("map\n", encoding="utf-8")
                elif command[0] == "objcopy":
                    Path(command[-1]).write_bytes(bytes.fromhex("13010000"))
                elif command[0] == "nm":
                    return {"command": command, "ok": False, "returncode": 1,
                            "output": "blocked"}
                if command[:3] == ["objdump", "-f", "-h"]:
                    output_text = (
                        "start address 0x00000000\n"
                        "  0 .text 00000004 00000000 00000000 00001000 2**2\n"
                        "  1 .data 00000004 10000000 10000000 00002000 2**2\n"
                        "  2 .bss 00000000 10000004 10000004 00002004 2**2\n"
                        "  3 .vga_text 00000004 20001000 20001000 00003000 2**2\n"
                        "  4 .vga_font 00000004 20002000 20002000 00004000 2**2\n"
                    )
                elif command[:2] == ["objdump", "-t"]:
                    output_text = "symbol table\n"
                else:
                    output_text = "ok\n"
                return {"command": command, "ok": True, "returncode": 0,
                        "output": output_text}

            with mock.patch.object(software_image, "find_toolchain", return_value=tools), \
                    mock.patch.object(software_image, "run", side_effect=fake_run):
                result = software_image.build(root, manifest, output)

            self.assertTrue(result["ok"])
            self.assertIn("objdump -t", (output / "c-smoke.symbols").read_text(encoding="utf-8"))
            self.assertTrue((output / "c-smoke.imem.mif").exists())
            self.assertTrue((output / "c-smoke.dmem.mif").exists())
            self.assertTrue((output / "c-smoke.vga_text.mif").exists())
            self.assertTrue((output / "c-smoke.vga_font.mif").exists())
            self.assertTrue((output / "c-smoke.image.json").exists())
            generated_manifest = json.loads(
                (output / "c-smoke.image.json").read_text(encoding="utf-8")
            )
            self.assertEqual(
                set(generated_manifest["memory_outputs"]),
                {"imem", "dmem", "vga_text", "vga_font"},
            )
            self.assertEqual(
                {record["path"] for record in generated_manifest["dependencies"]},
                {"source.json", "frog.ld", "memory_map.yaml"},
            )


    def test_nm_and_objdump_fallback_failure_rejects_build(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for source in ("crt0.S", "runtime.c", "c_smoke.c", "frog.ld"):
                (root / source).write_text("source", encoding="utf-8")
            manifest = root / "source.json"
            manifest.write_text(json.dumps({
                "selector": "c-smoke", "entry": "_start",
                "architecture": "rv32i", "abi": "ilp32",
                "sources": ["crt0.S", "runtime.c", "c_smoke.c"],
                "linker_script": "frog.ld", "memory_map": "memory_map.yaml",
                "memory_regions": {
                    "imem": {"size": 16}, "dmem": {"size": 16},
                    "vga_text": {"size": 16}, "vga_font": {"size": 16},
                },
            }), encoding="utf-8")
            (root / "memory_map.yaml").write_text(
                "regions:\n  - name: imem\n    base: 0x0\n    size: 0x10\n"
                "  - name: dmem\n    base: 0x10000000\n    size: 0x10\n"
                "  - name: vga_text\n    base: 0x20001000\n    size: 0x10\n"
                "  - name: vga_font\n    base: 0x20002000\n    size: 0x10\n",
                encoding="utf-8",
            )
            output = root / "workdir" / "c-smoke"
            tools = {"prefix": "riscv64-unknown-elf-", "gcc": "gcc",
                     "objcopy": "objcopy", "objdump": "objdump",
                     "size": "size", "nm": "nm"}

            def fake_run(command, command_cwd, timeout=120):
                del timeout
                if command == ["gcc", "--version"]:
                    return {"command": command, "ok": True, "returncode": 0,
                            "output": "fake gcc 1.0\n"}
                if command[0] == "gcc":
                    output_path = Path(command[command.index("-o") + 1])
                    if not output_path.is_absolute():
                        output_path = command_cwd / output_path
                    output_path.write_bytes(b"ELF")
                    for item in command:
                        if item.startswith("-Wl,-Map="):
                            Path(item.split("=", 1)[1]).write_text(
                                "map\n", encoding="utf-8"
                            )
                elif command[0] == "objcopy":
                    Path(command[-1]).write_bytes(bytes.fromhex("13010000"))
                elif command[0] == "nm" or command[:2] == ["objdump", "-t"]:
                    return {"command": command, "ok": False, "returncode": 1,
                            "output": "forced symbols failure"}
                if command[:3] == ["objdump", "-f", "-h"]:
                    output_text = (
                        "start address 0x00000000\n"
                        "  0 .text 00000004 00000000 00000000 00001000 2**2\n"
                        "  1 .data 00000004 10000000 10000000 00002000 2**2\n"
                        "  2 .bss 00000000 10000004 10000004 00002004 2**2\n"
                        "  3 .vga_text 00000004 20001000 20001000 00003000 2**2\n"
                        "  4 .vga_font 00000004 20002000 20002000 00004000 2**2\n"
                    )
                else:
                    output_text = "ok\n"
                return {"command": command, "ok": True, "returncode": 0,
                        "output": output_text}

            with mock.patch.object(software_image, "find_toolchain", return_value=tools), \
                    mock.patch.object(software_image, "run", side_effect=fake_run):
                result = software_image.build(root, manifest, output)

            self.assertFalse(result["ok"], result)
            self.assertEqual(result["reason"], "required symbols extraction failed")
            self.assertFalse((output / "c-smoke.image.json").exists())

    def _mock_complete_build_with_failure(self, failed_command):
        temporary = tempfile.TemporaryDirectory()
        root = Path(temporary.name)
        for source in ("crt0.S", "program.c", "frog.ld"):
            (root / source).write_text("source", encoding="utf-8")
        (root / "memory.yaml").write_text(
            "regions:\n  - name: imem\n    base: 0\n    size: 16\n"
            "  - name: dmem\n    base: 16\n    size: 16\n"
            "  - name: vga_text\n    base: 32\n    size: 16\n"
            "  - name: vga_font\n    base: 48\n    size: 16\n",
            encoding="utf-8",
        )
        manifest = root / "source.json"
        manifest.write_text(json.dumps({
            "selector": "cleanup", "entry": "_start",
            "architecture": "rv32i", "abi": "ilp32",
            "sources": ["crt0.S", "program.c"],
            "linker_script": "frog.ld", "memory_map": "memory.yaml",
            "memory_regions": ["imem", "dmem", "vga_text", "vga_font"],
        }), encoding="utf-8")
        tools = {"prefix": "riscv64-unknown-elf-", "gcc": "gcc",
                 "objcopy": "objcopy", "objdump": "objdump",
                 "size": "size", "nm": "nm", "backend": "wsl"}

        def fake_command(command, command_cwd, repo_root, toolchain, timeout=120):
            del repo_root, toolchain, timeout
            if command == failed_command:
                return {"command": command, "ok": False, "returncode": 125,
                        "output": "cleanup failed", "cleanup_ok": False}
            if command[0] == "gcc" and "-o" in command:
                output_path = Path(command[command.index("-o") + 1])
                if not output_path.is_absolute():
                    output_path = command_cwd / output_path
                output_path.write_bytes(b"ELF")
                for item in command:
                    if item.startswith("-Wl,-Map="):
                        Path(item.split("=", 1)[1]).write_text("map\n", encoding="utf-8")
            if command[0] == "objcopy":
                Path(command[-1]).write_bytes(bytes.fromhex("13010000"))
            if command[:3] == ["objdump", "-f", "-h"]:
                output = (
                    "start address 0x00000000\n"
                    "  0 .text 00000004 00000000 00000000 00001000 2**2\n"
                    "  1 .data 00000004 00000010 00000010 00002000 2**2\n"
                    "  2 .vga_text 00000004 00000020 00000020 00003000 2**2\n"
                    "  3 .vga_font 00000004 00000030 00000030 00004000 2**2\n"
                )
            elif command == ["gcc", "--version"]:
                output = "fake gcc 1.0\n"
            else:
                output = "ok\n"
            return {"command": command, "ok": True, "returncode": 0,
                    "output": output, "cleanup_ok": True}
        return temporary, root, manifest, tools, fake_command

    def test_nm_cleanup_failure_is_not_absorbed_by_objdump_fallback(self):
        temporary, root, manifest, tools, fake = self._mock_complete_build_with_failure([])
        try:
            def fail_nm(command, *args, **kwargs):
                if command[0] == "nm":
                    return {"command": command, "ok": False, "returncode": 125,
                            "output": "cleanup failed", "cleanup_ok": False}
                return fake(command, *args, **kwargs)
            with mock.patch.object(software_image, "find_toolchain", return_value=tools), \
                    mock.patch.object(software_image, "_run_toolchain_command", side_effect=fail_nm):
                result = software_image.build(root, manifest, root / "out")
            self.assertFalse(result["ok"], result)
            self.assertEqual(result["reason"], "symbol extraction process cleanup failed")
            self.assertFalse((root / "out" / "cleanup.image.json").exists())
            self.assertFalse(any(item.get("command", [None])[:2] == ["objdump", "-t"]
                                 for item in result["commands"]))
        finally:
            temporary.cleanup()

    def test_compiler_version_cleanup_failure_rejects_success_manifest(self):
        temporary, root, manifest, tools, fake = self._mock_complete_build_with_failure(
            ["gcc", "--version"]
        )
        try:
            with mock.patch.object(software_image, "find_toolchain", return_value=tools), \
                    mock.patch.object(software_image, "_run_toolchain_command", side_effect=fake):
                result = software_image.build(root, manifest, root / "out")
            self.assertFalse(result["ok"], result)
            self.assertEqual(result["reason"], "compiler version process cleanup failed")
            self.assertFalse((root / "out" / "cleanup.image.json").exists())
        finally:
            temporary.cleanup()

    def test_missing_source_removes_stale_success_manifest(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "frog.ld").write_text("linker", encoding="utf-8")
            (root / "memory.yaml").write_text("regions: []", encoding="utf-8")
            manifest = root / "source.json"
            manifest.write_text(json.dumps({
                "selector": "bad", "sources": ["missing.c"],
                "linker_script": "frog.ld", "memory_map": "memory.yaml",
            }), encoding="utf-8")
            output = root / "workdir" / "bad"
            output.mkdir(parents=True)
            stale_manifest = output / "bad.image.json"
            stale_manifest.write_text('{"status":"success"}\n', encoding="utf-8")
            result = software_image.build(root, manifest, output)
            self.assertFalse(result["ok"])
            self.assertIn("missing.c", result["reason"])
            self.assertFalse(stale_manifest.exists())

    def test_required_artifact_failure_does_not_write_manifest(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for source in ("crt0.S", "program.c", "frog.ld", "memory.yaml"):
                (root / source).write_text("source", encoding="utf-8")
            manifest = root / "source.json"
            manifest.write_text(json.dumps({
                "selector": "bad-artifact", "entry": "_start",
                "architecture": "rv32i", "abi": "ilp32",
                "sources": ["crt0.S", "program.c"],
                "linker_script": "frog.ld", "memory_map": "memory.yaml",
                "memory_regions": {"imem": {}, "dmem": {}},
            }), encoding="utf-8")
            output = root / "workdir" / "bad-artifact"
            tools = {"prefix": "riscv64-unknown-elf-", "gcc": "gcc",
                     "objcopy": "objcopy", "objdump": "objdump",
                     "size": "size", "nm": "nm"}

            def fail_objcopy(command, command_cwd, timeout=120):
                del timeout
                if command[0] == "gcc":
                    output_path = Path(command[command.index("-o") + 1])
                    if not output_path.is_absolute():
                        output_path = command_cwd / output_path
                    output_path.write_bytes(b"ELF")
                    for item in command:
                        if item.startswith("-Wl,-Map="):
                            Path(item.split("=", 1)[1]).write_text("map\n", encoding="utf-8")
                    return {"command": command, "ok": True, "returncode": 0,
                            "output": ""}
                return {"command": command, "ok": False, "returncode": 7,
                        "output": "forced objcopy failure"}

            with mock.patch.object(software_image, "find_toolchain", return_value=tools), \
                    mock.patch.object(software_image, "run", side_effect=fail_objcopy):
                result = software_image.build(root, manifest, output)
            self.assertFalse(result["ok"])
            self.assertEqual(result["reason"], "required artifact command failed")
            self.assertIn("forced objcopy failure", result["commands"][-1]["output"])
            self.assertFalse((output / "bad-artifact.image.json").exists())


@unittest.skipUnless(software_image.find_toolchain(), "RISC-V toolchain not on PATH")
class SoftwareImageToolchainNegativeTests(_CanonicalContractFixture, unittest.TestCase):
    def _fixture(self, program_name, program_text):
        temporary = tempfile.TemporaryDirectory()
        root = Path(temporary.name)
        (root / "crt0.S").write_text(
            '.section .text.start,"ax"\n.global _start\n_start:\n call main\n1: j 1b\n',
            encoding="utf-8",
        )
        (root / program_name).write_text(program_text, encoding="utf-8")
        (root / "frog.ld").write_text(
            "OUTPUT_ARCH(riscv)\nENTRY(_start)\n"
            "MEMORY {\n IMEM (rx) : ORIGIN = 0, LENGTH = 0x10000\n"
            " DMEM (rw) : ORIGIN = 0x10000000, LENGTH = 0x10000\n}\n"
            "SECTIONS {\n .text : { *(.text*) } > IMEM\n"
            " .data : { *(.data*) } > DMEM\n .bss : { *(.bss*) } > DMEM\n}\n",
            encoding="utf-8",
        )
        (root / "memory.yaml").write_text(
            "regions:\n  - name: imem\n    base: 0x0\n    size: 0x10000\n"
            "  - name: dmem\n    base: 0x10000000\n    size: 0x10000\n",
            encoding="utf-8",
        )
        manifest = root / "source.json"
        manifest.write_text(json.dumps({
            "selector": "negative", "entry": "_start", "architecture": "rv32i",
            "abi": "ilp32", "sources": ["crt0.S", program_name],
            "linker_script": "frog.ld", "memory_map": "memory.yaml",
            "memory_regions": {"imem": {"section": ".text"},
                               "dmem": {"section": ".data"}},
        }), encoding="utf-8")
        return temporary, root, manifest

    def _assert_link_failure(self, program_name, program_text, expected):
        temporary, root, manifest = self._fixture(program_name, program_text)
        try:
            output = root / "workdir" / "negative"
            result = software_image.build(root, manifest, output)
            self.assertFalse(result["ok"])
            combined_output = "\n".join(item.get("output", "") for item in result["commands"])
            self.assertIn(expected, combined_output)
            self.assertFalse((output / "negative.image.json").exists())
        finally:
            temporary.cleanup()

    def test_unresolved_symbol_fails_without_manifest(self):
        self._assert_link_failure(
            "program.c", "extern void missing_symbol(void); int main(void){missing_symbol();return 0;}",
            "undefined reference to `missing_symbol'",
        )

    def test_imem_overflow_fails_without_manifest(self):
        self._assert_link_failure(
            "overflow.S", '.section .text.payload,"ax"\n.space 70000\n.global main\nmain: ret\n',
            "will not fit in region `IMEM'",
        )

    def test_dmem_overflow_fails_without_manifest(self):
        self._assert_link_failure(
            "overflow.S", '.section .data.payload,"aw"\n.space 70000\n.section .text\n.global main\nmain: ret\n',
            "region `DMEM' overflowed",
        )


if __name__ == "__main__":
    unittest.main()
