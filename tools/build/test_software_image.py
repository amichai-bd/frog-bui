"""Focused tests for software-image generation."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools.build import software_image


class SoftwareImageTests(unittest.TestCase):
    def test_binary_to_mif_uses_little_endian_words(self):
        mif = software_image.binary_to_mif(bytes.fromhex("1301000047465246"), 3)
        self.assertIn("0000 : 00000113;", mif)
        self.assertIn("0001 : 46524647;", mif)
        self.assertIn("[0002..0002] : 00000000;", mif)

    def test_missing_toolchain_is_actionable(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            manifest = root / "source.json"
            manifest.write_text(json.dumps({"selector": "c-smoke"}), encoding="utf-8")
            with mock.patch.object(software_image, "find_toolchain", return_value=None):
                result = software_image.build(root, manifest, root / "workdir")
        self.assertFalse(result["ok"])
        self.assertIn("not found on PATH", result["reason"])

    def test_nm_failure_uses_objdump_fallback_and_keeps_outputs(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for source in ("crt0.S", "runtime.c", "c_smoke.c", "frog.ld"):
                (root / source).write_text("source", encoding="utf-8")
            manifest = root / "source.json"
            manifest.write_text(json.dumps({
                "selector": "c-smoke",
                "entry": "_start",
                "sources": ["crt0.S", "runtime.c", "c_smoke.c"],
                "linker_script": "frog.ld",
                "memory_map": "memory_map.yaml",
                "memory_regions": {
                    "imem": {"size": 16}, "dmem": {"size": 16}
                },
            }), encoding="utf-8")
            (root / "memory_map.yaml").write_text(
                "regions:\n  - name: imem\n    base: 0x0\n    size: 0x10\n"
                "  - name: dmem\n    base: 0x10000000\n    size: 0x10\n",
                encoding="utf-8",
            )
            output = root / "workdir" / "c-smoke"
            tools = {"prefix": "riscv64-unknown-elf-", "gcc": "gcc",
                     "objcopy": "objcopy", "objdump": "objdump",
                     "size": "size", "nm": "nm"}

            def fake_run(command, _cwd, timeout=120):
                del timeout
                if command[0] == "gcc":
                    Path(command[command.index("-o") + 1]).write_bytes(b"ELF")
                    map_arg = next(item for item in command if item.startswith("-Wl,-Map="))
                    Path(map_arg.split("=", 1)[1]).write_text("map\n", encoding="utf-8")
                elif command[0] == "objcopy":
                    Path(command[-1]).write_bytes(bytes.fromhex("13010000"))
                elif command[0] == "nm":
                    return {"command": command, "ok": False, "returncode": 1,
                            "output": "blocked"}
                output_text = "symbol table\n" if command[:2] == ["objdump", "-t"] else "ok\n"
                return {"command": command, "ok": True, "returncode": 0,
                        "output": output_text}

            with mock.patch.object(software_image, "find_toolchain", return_value=tools), \
                    mock.patch.object(software_image, "run", side_effect=fake_run):
                result = software_image.build(root, manifest, output)

            self.assertTrue(result["ok"])
            self.assertIn("objdump -t", (output / "c-smoke.symbols").read_text(encoding="utf-8"))
            self.assertTrue((output / "c-smoke.imem.mif").exists())
            self.assertTrue((output / "c-smoke.dmem.mif").exists())
            self.assertTrue((output / "c-smoke.image.json").exists())


if __name__ == "__main__":
    unittest.main()
