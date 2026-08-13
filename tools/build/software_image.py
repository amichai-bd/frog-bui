"""Deterministic freestanding RISC-V software-image generation."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import uuid
from pathlib import Path
from typing import Optional

from tools.build import process_runner


TOOL_PREFIXES = ("riscv64-unknown-elf-", "riscv32-unknown-elf-")
TOOLCHAIN_BACKENDS = ("native", "wsl")
_REQUIRED_TOOLS = ("gcc", "objcopy", "objdump", "size")
_DISCOVERED_TOOLS = (*_REQUIRED_TOOLS, "nm")


def run(command: list[str], cwd: Path, timeout: int = 120) -> dict:
    return process_runner.run_command(command, cwd, timeout)


def find_toolchain(
    backend: str = "native", repo_root: Optional[Path] = None
) -> Optional[dict[str, str]]:
    """Return one complete native or default-distribution WSL toolchain."""
    if backend not in TOOLCHAIN_BACKENDS:
        raise ValueError(
            f"unsupported software toolchain backend '{backend}'; supported: "
            + ", ".join(TOOLCHAIN_BACKENDS)
        )
    if backend == "native":
        for prefix in TOOL_PREFIXES:
            tools = {
                name: shutil.which(prefix + name)
                for name in _DISCOVERED_TOOLS
            }
            if all(tools[name] for name in _REQUIRED_TOOLS):
                return {"backend": "native", "prefix": prefix, **tools}
        return None

    launcher = shutil.which("wsl.exe") or shutil.which("wsl")
    if launcher is None:
        return None
    cwd = (repo_root or Path.cwd()).resolve()
    root_result = run(
        [launcher, "--exec", "wslpath", "-a", str(cwd)], cwd
    )
    wsl_root = root_result.get("output", "").strip()
    if not root_result.get("ok") or not wsl_root.startswith("/"):
        return None
    setsid_result = run(
        [launcher, "--exec", "sh", "-lc", "command -v setsid"], cwd
    )
    setsid_lines = setsid_result.get("output", "").strip().splitlines()
    if not setsid_result.get("ok") or not setsid_lines:
        return None
    setsid = setsid_lines[-1]

    for prefix in TOOL_PREFIXES:
        tools = {}
        for name in _DISCOVERED_TOOLS:
            executable = prefix + name
            result = run(
                [
                    launcher,
                    "--exec",
                    "sh",
                    "-lc",
                    f"command -v {executable}",
                ],
                cwd,
            )
            value = result.get("output", "").strip().splitlines()
            tools[name] = value[-1] if result.get("ok") and value else None
        if all(tools[name] for name in _REQUIRED_TOOLS):
            return {
                "backend": "wsl",
                "launcher": launcher,
                "setsid": setsid,
                "wsl_root": wsl_root.rstrip("/"),
                "prefix": prefix,
                **tools,
            }
    return None


def _wslize_argument(argument: str, repo_root: Path, wsl_root: str) -> str:
    """Translate an embedded repository-local Windows path for a WSL command."""
    native_root = str(repo_root.resolve())
    index = argument.lower().find(native_root.lower())
    if index < 0:
        return argument
    suffix = argument[index + len(native_root):].replace("\\", "/")
    return argument[:index] + wsl_root + suffix


def _run_toolchain_command(
    command: list[str],
    cwd: Path,
    repo_root: Path,
    toolchain: dict[str, str],
    timeout: int = 120,
) -> dict:
    if toolchain.get("backend", "native") != "wsl":
        return run(command, cwd, timeout=timeout)
    wsl_root = toolchain["wsl_root"]
    wsl_cwd = _wslize_argument(str(cwd.resolve()), repo_root, wsl_root)
    pid_path = cwd / f".frog-wsl-{uuid.uuid4().hex}.pid"
    wsl_pid_path = _wslize_argument(str(pid_path.resolve()), repo_root, wsl_root)
    wsl_command = [
        toolchain["launcher"],
        "--cd",
        wsl_cwd,
        "--exec",
        toolchain["setsid"],
        "--fork",
        "--wait",
        "sh",
        "-c",
        'printf "%s\n" "$$" > "$1"; shift; exec "$@"',
        "frog-wsl-tool",
        wsl_pid_path,
        *[
            _wslize_argument(str(argument), repo_root, wsl_root)
            for argument in command
        ],
    ]

    def cleanup(process: subprocess.Popen) -> dict:
        messages: list[str] = []
        linux_ok = False
        try:
            pid = int(pid_path.read_text(encoding="utf-8").strip())
        except (OSError, ValueError) as exc:
            messages.append(f"unable to identify WSL process group: {exc}")
        else:
            kill_result = subprocess.run(
                [
                    toolchain["launcher"], "--exec", "kill", "-KILL", "--",
                    f"-{pid}",
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                timeout=30,
                check=False,
            )
            if kill_result.stdout:
                messages.append(kill_result.stdout.strip())
            probe = subprocess.run(
                [
                    toolchain["launcher"], "--exec", "sh", "-c",
                    'kill -0 -- -"$1" 2>/dev/null', "frog-wsl-probe", str(pid),
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                timeout=30,
                check=False,
            )
            linux_ok = probe.returncode != 0
            if not linux_ok:
                messages.append(f"WSL process group {pid} is still alive")
        native = process_runner.terminate_process_tree(process)
        if native.get("output"):
            messages.append(native["output"])
        # The WSL process group is verified independently above. If killing it
        # caused the native wsl.exe launcher to exit before taskkill observed it,
        # the native half of cleanup is complete despite taskkill's nonzero code.
        native_ok = bool(native.get("ok")) or process.poll() is not None
        return {
            "ok": linux_ok and native_ok,
            "output": "\n".join(messages),
        }

    try:
        return process_runner.run_command(
            wsl_command, repo_root, timeout, timeout_cleanup=cleanup
        )
    finally:
        pid_path.unlink(missing_ok=True)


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


def _parse_objdump_metadata(output: str) -> tuple[int, dict[str, dict[str, int]]]:
    entry_match = re.search(r"start address 0x([0-9a-fA-F]+)", output)
    if entry_match is None:
        raise ValueError("objdump output did not contain an ELF start address")
    sections: dict[str, dict[str, int]] = {}
    for line in output.splitlines():
        fields = line.split()
        if len(fields) >= 7 and fields[0].isdigit() and fields[1].startswith("."):
            try:
                sections[fields[1]] = {
                    "size": int(fields[2], 16),
                    "vma": int(fields[3], 16),
                    "lma": int(fields[4], 16),
                }
            except ValueError:
                continue
    return int(entry_match.group(1), 16), sections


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


def declared_paths(output_dir: Path, selector: str) -> dict[str, Path]:
    return {
        "elf": output_dir / f"{selector}.elf",
        "map": output_dir / f"{selector}.map",
        "size": output_dir / f"{selector}.size",
        "symbols": output_dir / f"{selector}.symbols",
        "disassembly": output_dir / f"{selector}.disassembly",
        "bin": output_dir / f"{selector}.bin",
        "hex": output_dir / f"{selector}.hex",
        "imem_bin": output_dir / f"{selector}.imem.bin",
        "dmem_bin": output_dir / f"{selector}.dmem.bin",
        "vga_text_bin": output_dir / f"{selector}.vga_text.bin",
        "vga_font_bin": output_dir / f"{selector}.vga_font.bin",
        "imem_mif": output_dir / f"{selector}.imem.mif",
        "dmem_mif": output_dir / f"{selector}.dmem.mif",
        "vga_text_mif": output_dir / f"{selector}.vga_text.mif",
        "vga_font_mif": output_dir / f"{selector}.vga_font.mif",
        "manifest": output_dir / f"{selector}.image.json",
    }


def clear_declared_outputs(output_dir: Path, selector: str) -> None:
    for path in declared_paths(output_dir, selector).values():
        path.unlink(missing_ok=True)


def build(
    repo_root: Path,
    manifest_path: Path,
    output_dir: Path,
    toolchain_backend: str = "native",
) -> dict:
    """Build one checked-in selector manifest into the declared artifact set."""
    if toolchain_backend not in TOOLCHAIN_BACKENDS:
        raise ValueError(
            f"unsupported software toolchain backend '{toolchain_backend}'"
        )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    selector = manifest["selector"]
    output_dir.mkdir(parents=True, exist_ok=True)
    paths = declared_paths(output_dir, selector)
    required_inputs = [*manifest["sources"], manifest["linker_script"], manifest["memory_map"]]
    missing_inputs = [item for item in required_inputs if not (repo_root / item).is_file()]
    if missing_inputs:
        clear_declared_outputs(output_dir, selector)
        return {
            "ok": False,
            "compiler": "not-run",
            "toolchain_backend": toolchain_backend,
            "reason": "missing required software-image input: " + ", ".join(missing_inputs),
            "commands": [],
            "written": [],
        }
    toolchain = find_toolchain(toolchain_backend, repo_root)
    if toolchain is None:
        reason = (
            "RISC-V bare-metal GCC toolchain not found on PATH; install "
            "riscv64-unknown-elf or riscv32-unknown-elf tools"
            if toolchain_backend == "native"
            else "complete RISC-V bare-metal GCC toolchain not found in the "
            "default WSL distribution; verify wsl.exe and the "
            "riscv64-unknown-elf or riscv32-unknown-elf GCC/binutils tools"
        )
        return {
            "ok": False,
            "compiler": "not-found",
            "toolchain_backend": toolchain_backend,
            "reason": reason,
            "commands": [],
            "written": [],
        }
    compiler = toolchain["prefix"] + "gcc"

    # Discovery failures are not rebuild attempts: preserve a previously
    # generated image so a second host can hash-verify and simulate it. Once a
    # usable compiler is present, clear every declared output before rebuilding.
    clear_declared_outputs(output_dir, selector)
    scratch_dir = output_dir.parent / f".{selector}-objects"
    scratch_dir.mkdir(parents=True, exist_ok=True)
    for stale_object in scratch_dir.glob("*.o"):
        stale_object.unlink()
    compile_flags = [
        f"-march={manifest['architecture']}", f"-mabi={manifest['abi']}",
        "-ffreestanding", "-fno-builtin", "-Os", "-g",
        f"-ffile-prefix-map={repo_root}=.", f"-fdebug-prefix-map={repo_root}=.",
        f"-I{repo_root / 'src' / 'sw' / 'include'}",
    ]
    commands = []
    objects = []
    for index, source in enumerate(manifest["sources"]):
        object_name = f"{index:02d}-{Path(source).stem}.o"
        objects.append(object_name)
        command = [toolchain["gcc"], *compile_flags, "-c", str(repo_root / source),
                   "-o", object_name]
        commands.append(
            _run_toolchain_command(command, scratch_dir, repo_root, toolchain)
        )
        if not commands[-1]["ok"]:
            return {"ok": False, "compiler": compiler,
                    "toolchain_backend": toolchain_backend,
                    "reason": f"compile failed for {source}", "commands": commands,
                    "written": []}

    link_flags = [
        f"-march={manifest['architecture']}", f"-mabi={manifest['abi']}",
        "-nostdlib", "-nostartfiles",
        f"-Wl,-Map={paths['map']}", "-Wl,--build-id=none",
        f"-T{repo_root / manifest['linker_script']}",
    ]
    gcc_command = [toolchain["gcc"], *link_flags, "-o", str(paths["elf"]), *objects]
    commands.append(
        _run_toolchain_command(gcc_command, scratch_dir, repo_root, toolchain)
    )
    if not commands[-1]["ok"]:
        return {"ok": False, "compiler": compiler,
                "toolchain_backend": toolchain_backend,
                "reason": "compile/link failed", "commands": commands, "written": []}

    command_specs = [
        ([toolchain["objcopy"], "-O", "binary", "--only-section=.text", str(paths["elf"]), str(paths["bin"])], None),
        ([toolchain["objcopy"], "-O", "ihex", str(paths["elf"]), str(paths["hex"])], None),
        ([toolchain["objcopy"], "-O", "binary", "--only-section=.text", str(paths["elf"]), str(paths["imem_bin"])], None),
        ([toolchain["objcopy"], "-O", "binary", "--only-section=.data", str(paths["elf"]), str(paths["dmem_bin"])], None),
        ([toolchain["objcopy"], "-O", "binary", "--only-section=.vga_text", str(paths["elf"]), str(paths["vga_text_bin"])], None),
        ([toolchain["objcopy"], "-O", "binary", "--only-section=.vga_font", str(paths["elf"]), str(paths["vga_font_bin"])], None),
        ([toolchain["size"], "-A", str(paths["elf"])], paths["size"]),
        ([toolchain["objdump"], "-d", "-S", str(paths["elf"])], paths["disassembly"]),
        ([toolchain["objdump"], "-f", "-h", str(paths["elf"])], None),
    ]
    for command, output_path in command_specs:
        result = _run_toolchain_command(command, repo_root, repo_root, toolchain)
        commands.append(result)
        if output_path is not None:
            _write_command_output(result, output_path)
        if not result["ok"]:
            return {"ok": False, "compiler": compiler,
                    "toolchain_backend": toolchain_backend,
                    "reason": "required artifact command failed", "commands": commands,
                    "written": []}
    metadata_result = commands[-1]
    try:
        entry_address, sections = _parse_objdump_metadata(metadata_result["output"])
    except ValueError as exc:
        return {"ok": False, "compiler": compiler,
                "toolchain_backend": toolchain_backend,
                "reason": str(exc), "commands": commands, "written": []}

    symbol_note = "symbols extracted with nm"
    if toolchain.get("nm"):
        symbol_result = _run_toolchain_command(
            [toolchain["nm"], "-n", str(paths["elf"])],
            repo_root,
            repo_root,
            toolchain,
        )
    else:
        symbol_result = {"ok": False, "output": "nm is unavailable", "command": []}
    commands.append(symbol_result)
    if symbol_result["ok"]:
        paths["symbols"].write_text(symbol_result["output"], encoding="utf-8")
    else:
        fallback = _run_toolchain_command(
            [toolchain["objdump"], "-t", str(paths["elf"])],
            repo_root,
            repo_root,
            toolchain,
        )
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
    paths["vga_text_mif"].write_text(
        binary_to_mif(
            paths["vga_text_bin"].read_bytes(), memory["vga_text"]["size"] // 4
        ),
        encoding="utf-8",
    )
    paths["vga_font_mif"].write_text(
        binary_to_mif(
            paths["vga_font_bin"].read_bytes(), memory["vga_font"]["size"] // 4
        ),
        encoding="utf-8",
    )
    generated = {name: {"path": path.relative_to(repo_root).as_posix(),
                        "bytes": path.stat().st_size, "sha256": _sha256(path)}
                 for name, path in paths.items() if name != "manifest" and path.exists()}
    version_result = _run_toolchain_command(
        [toolchain["gcc"], "--version"], repo_root, repo_root, toolchain
    )
    commands.append(version_result)
    compiler_version = version_result["output"].splitlines()[0] if version_result["ok"] else "unavailable"
    source_inputs = [
        {"path": source, "bytes": (repo_root / source).stat().st_size,
         "sha256": _sha256(repo_root / source)}
        for source in manifest["sources"]
    ]
    selected_sections = {
        name: sections[name]
        for name in (".text", ".data", ".bss", ".vga_text", ".vga_font")
        if name in sections
    }
    payload = {
        "schema": "frog.generated_software_image.v1",
        "status": "success",
        "selector": selector,
        "sources": source_inputs,
        "linker_script": manifest["linker_script"],
        "memory_map": manifest["memory_map"],
        "isa": manifest["architecture"],
        "abi": manifest["abi"],
        "entry": manifest["entry"],
        "entry_address": entry_address,
        "toolchain": {
            "backend": toolchain_backend,
            "compiler": compiler,
            "version": compiler_version,
            "compile_flags": compile_flags,
            "link_flags": link_flags,
        },
        "memory_regions": {
            name: memory[name] for name in manifest["memory_regions"]
        },
        "sections": selected_sections,
        "memory_outputs": {
            "imem": generated["imem_mif"]["path"],
            "dmem": generated["dmem_mif"]["path"],
            "vga_text": generated["vga_text_mif"]["path"],
            "vga_font": generated["vga_font_mif"]["path"],
        },
        "symbol_note": symbol_note,
        "diagnostics": [symbol_note],
        "artifacts": generated,
    }
    paths["manifest"].write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return {"ok": True, "compiler": payload["toolchain"]["compiler"],
            "toolchain_backend": toolchain_backend, "reason": "software image built",
            "commands": commands,
            "written": [path.relative_to(repo_root).as_posix() for path in paths.values()]}
