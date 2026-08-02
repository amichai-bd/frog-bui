"""Deterministic freestanding RISC-V software-image generation."""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
from pathlib import Path
from typing import Optional


TOOL_PREFIXES = ("riscv64-unknown-elf-", "riscv32-unknown-elf-")


def find_toolchain() -> Optional[dict[str, str]]:
    """Return one complete bare-metal GCC toolchain from PATH."""
    for prefix in TOOL_PREFIXES:
        tools = {
            name: shutil.which(prefix + name)
            for name in ("gcc", "objcopy", "objdump", "size", "nm")
        }
        if all(tools[name] for name in ("gcc", "objcopy", "objdump", "size")):
            return {"prefix": prefix, **tools}
    return None


def run(command: list[str], cwd: Path, timeout: int = 120) -> dict:
    try:
        completed = subprocess.run(
            command,
            cwd=str(cwd),
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            check=False,
            timeout=timeout,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"command": command, "ok": False, "returncode": None,
                "output": str(exc)}
    return {"command": command, "ok": completed.returncode == 0,
            "returncode": completed.returncode, "output": completed.stdout}


def binary_to_mif(data: bytes, depth_words: int) -> str:
    """Convert little-endian bytes into a deterministic 32-bit Quartus MIF."""
    if len(data) > depth_words * 4:
        raise ValueError("binary content exceeds declared MIF depth")
    padded = data + bytes((-len(data)) % 4)
    lines = [
        "WIDTH=32;",
        f"DEPTH={depth_words};",
        "ADDRESS_RADIX=HEX;",
        "DATA_RADIX=HEX;",
        "CONTENT BEGIN",
    ]
    for address in range(0, len(padded), 4):
        word = int.from_bytes(padded[address:address + 4], "little")
        lines.append(f"    {address // 4:04X} : {word:08X};")
    if len(padded) // 4 < depth_words:
        lines.append(f"    [{len(padded) // 4:04X}..{depth_words - 1:04X}] : 00000000;")
    lines.extend(["END;", ""])
    return "\n".join(lines)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_command_output(result: dict, path: Path) -> None:
    if result["ok"]:
        path.write_text(result["output"], encoding="utf-8")


def load_memory_regions(path: Path) -> dict[str, dict[str, int]]:
    """Read region base/size pairs from the deliberately simple checked-in YAML."""
    regions: dict[str, dict[str, int]] = {}
    current: Optional[str] = None
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        stripped = raw_line.strip()
        if stripped.startswith("- name:"):
            current = stripped.split(":", 1)[1].strip()
            regions[current] = {}
        elif current and stripped.startswith(("base:", "size:")):
            key, value = stripped.split(":", 1)
            regions[current][key] = int(value.strip(), 0)
    return regions


def build(repo_root: Path, manifest_path: Path, output_dir: Path) -> dict:
    """Build one checked-in selector manifest into the declared artifact set."""
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    selector = manifest["selector"]
    toolchain = find_toolchain()
    if toolchain is None:
        return {
            "ok": False,
            "compiler": "not-found",
            "reason": "RISC-V bare-metal GCC toolchain not found on PATH; install riscv64-unknown-elf or riscv32-unknown-elf tools",
            "commands": [],
            "written": [],
        }

    output_dir.mkdir(parents=True, exist_ok=True)
    paths = {
        "elf": output_dir / f"{selector}.elf",
        "map": output_dir / f"{selector}.map",
        "size": output_dir / f"{selector}.size",
        "symbols": output_dir / f"{selector}.symbols",
        "disassembly": output_dir / f"{selector}.disassembly",
        "bin": output_dir / f"{selector}.bin",
        "hex": output_dir / f"{selector}.hex",
        "imem_bin": output_dir / f"{selector}.imem.bin",
        "dmem_bin": output_dir / f"{selector}.dmem.bin",
        "imem_mif": output_dir / f"{selector}.imem.mif",
        "dmem_mif": output_dir / f"{selector}.dmem.mif",
        "manifest": output_dir / f"{selector}.image.json",
    }
    sources = [str(repo_root / source) for source in manifest["sources"]]
    gcc_command = [
        toolchain["gcc"], "-march=rv32i", "-mabi=ilp32", "-nostdlib",
        "-nostartfiles", "-ffreestanding", "-fno-builtin", "-Os", "-g",
        f"-ffile-prefix-map={repo_root}=.", f"-fdebug-prefix-map={repo_root}=.",
        f"-I{repo_root / 'src' / 'sw' / 'include'}",
        f"-Wl,-Map={paths['map']}", "-Wl,--build-id=none",
        f"-T{repo_root / manifest['linker_script']}",
        "-o", str(paths["elf"]), *sources,
    ]
    commands = [run(gcc_command, repo_root)]
    if not commands[-1]["ok"]:
        return {"ok": False, "compiler": toolchain["prefix"] + "gcc",
                "reason": "compile/link failed", "commands": commands, "written": []}

    command_specs = [
        ([toolchain["objcopy"], "-O", "binary", "--only-section=.text", str(paths["elf"]), str(paths["bin"])], None),
        ([toolchain["objcopy"], "-O", "ihex", str(paths["elf"]), str(paths["hex"])], None),
        ([toolchain["objcopy"], "-O", "binary", "--only-section=.text", str(paths["elf"]), str(paths["imem_bin"])], None),
        ([toolchain["objcopy"], "-O", "binary", "--only-section=.data", str(paths["elf"]), str(paths["dmem_bin"])], None),
        ([toolchain["size"], "-A", str(paths["elf"])], paths["size"]),
        ([toolchain["objdump"], "-d", "-S", str(paths["elf"])], paths["disassembly"]),
    ]
    for command, output_path in command_specs:
        result = run(command, repo_root)
        commands.append(result)
        if output_path is not None:
            _write_command_output(result, output_path)
        if not result["ok"]:
            return {"ok": False, "compiler": toolchain["prefix"] + "gcc",
                    "reason": "required artifact command failed", "commands": commands,
                    "written": []}

    symbol_note = "symbols extracted with nm"
    if toolchain.get("nm"):
        symbol_result = run([toolchain["nm"], "-n", str(paths["elf"])], repo_root)
    else:
        symbol_result = {"ok": False, "output": "nm is unavailable", "command": []}
    commands.append(symbol_result)
    if symbol_result["ok"]:
        paths["symbols"].write_text(symbol_result["output"], encoding="utf-8")
    else:
        fallback = run([toolchain["objdump"], "-t", str(paths["elf"])], repo_root)
        commands.append(fallback)
        if not fallback["ok"]:
            symbol_note = "nm failed or was blocked; objdump -t fallback also failed"
            paths["symbols"].write_text(
                symbol_note + "\n" + fallback.get("output", ""), encoding="utf-8"
            )
        else:
            symbol_note = "nm failed or was blocked; symbols extracted with objdump -t"
            paths["symbols"].write_text(symbol_note + "\n\n" + fallback["output"], encoding="utf-8")

    memory = load_memory_regions(repo_root / manifest["memory_map"])
    paths["imem_mif"].write_text(
        binary_to_mif(paths["imem_bin"].read_bytes(), memory["imem"]["size"] // 4),
        encoding="utf-8",
    )
    paths["dmem_mif"].write_text(
        binary_to_mif(paths["dmem_bin"].read_bytes(), memory["dmem"]["size"] // 4),
        encoding="utf-8",
    )
    generated = {name: {"path": path.relative_to(repo_root).as_posix(),
                        "bytes": path.stat().st_size, "sha256": _sha256(path)}
                 for name, path in paths.items() if name != "manifest" and path.exists()}
    payload = {
        "schema": "frog.generated_software_image.v1",
        "selector": selector,
        "entry": manifest["entry"],
        "compiler": toolchain["prefix"] + "gcc",
        "symbol_note": symbol_note,
        "artifacts": generated,
    }
    paths["manifest"].write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return {"ok": True, "compiler": payload["compiler"], "reason": "software image built",
            "commands": commands,
            "written": [path.relative_to(repo_root).as_posix() for path in paths.values()]}
