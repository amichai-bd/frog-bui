"""Deterministic freestanding RISC-V software-image generation."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
from pathlib import Path
from typing import Optional

from tools.build import memory_map, process_runner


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
    timeout_result = run(
        [launcher, "--exec", "sh", "-lc", "command -v timeout"], cwd
    )
    timeout_lines = timeout_result.get("output", "").strip().splitlines()
    if not timeout_result.get("ok") or not timeout_lines:
        return None
    timeout_tool = timeout_lines[-1]
    kill_result = run(
        [
            launcher,
            "--exec",
            "sh",
            "-lc",
            'IFS=:; for directory in $PATH; do '
            'test -n "$directory" || directory=.; '
            'if test -x "$directory/kill"; then '
            'printf "%s\n" "$directory/kill"; exit 0; fi; '
            'done; exit 1',
        ],
        cwd,
    )
    kill_lines = kill_result.get("output", "").strip().splitlines()
    if not kill_result.get("ok") or not kill_lines:
        return None
    kill_tool = kill_lines[-1]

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
                "timeout": timeout_tool,
                "kill": kill_tool,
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
    # The worker enters its own Linux session, writes that stable process-
    # group id before exec, and runs GNU timeout in foreground mode. The outer
    # shell always kills and verifies the complete group after the direct tool
    # returns, including the parent-exits-first/background-child case.
    linux_timeout = f"{timeout}s"
    watchdog_script = r"""
duration=$1
timeout_tool=$2
setsid_tool=$3
kill_tool=$4
shift 4
pgid_file="${TMPDIR:-/tmp}/frog-wsl-pgid-$$"
worker_pgid=

cleanup_file() {
    rm -f "$pgid_file"
}

cleanup_group() {
    if test -z "$worker_pgid"; then
        return 1
    fi
    "$kill_tool" -KILL -- "-$worker_pgid" 2>/dev/null || :
    attempts=0
    while "$kill_tool" -0 -- "-$worker_pgid" 2>/dev/null; do
        attempts=$((attempts + 1))
        if test "$attempts" -ge 100; then
            return 1
        fi
        sleep 0.01
    done
    return 0
}

abort_cleanup() {
    cleanup_group || :
    cleanup_file
    exit 125
}
trap abort_cleanup HUP INT TERM

"$setsid_tool" --fork --wait sh -c '
pgid_file=$1
duration=$2
timeout_tool=$3
shift 3
printf "%s\n" "$$" > "$pgid_file" || exit 125
exec "$timeout_tool" --foreground --signal=KILL --kill-after=1s "$duration" "$@"
' frog-wsl-command "$pgid_file" "$duration" "$timeout_tool" "$@" &
supervisor=$!

while ! test -s "$pgid_file"; do
    if ! kill -0 "$supervisor" 2>/dev/null; then
        break
    fi
    sleep 0.01
done
wait "$supervisor"
status=$?

if test -s "$pgid_file"; then
    IFS= read -r worker_pgid < "$pgid_file"
fi
if cleanup_group; then
    cleanup_status=0
else
    cleanup_status=1
fi
cleanup_file
trap - HUP INT TERM
printf "FROG_TIMEOUT_STATUS:%s\n" "$status"
printf "FROG_CLEANUP_STATUS:%s\n" "$cleanup_status"
if test "$cleanup_status" -ne 0; then
    exit 125
fi
exit "$status"
"""
    wsl_command = [
        toolchain["launcher"],
        "--cd",
        wsl_cwd,
        "--exec",
        "sh",
        "-c",
        watchdog_script,
        "frog-wsl-watchdog",
        linux_timeout,
        toolchain["timeout"],
        toolchain["setsid"],
        toolchain["kill"],
        *[
            _wslize_argument(str(argument), repo_root, wsl_root)
            for argument in command
        ],
    ]
    # Give Linux group cleanup a small opportunity to publish both markers
    # before the native Job Object enforces the outer deadline.
    result = process_runner.run_command(wsl_command, repo_root, timeout + 2)
    output = result.get("output", "")
    status_match = re.search(r"FROG_TIMEOUT_STATUS:(\d+)", output)
    cleanup_match = re.search(r"FROG_CLEANUP_STATUS:(\d+)", output)
    cleanup_ok = bool(cleanup_match and int(cleanup_match.group(1)) == 0)
    result["cleanup_ok"] = cleanup_ok
    if not cleanup_ok:
        result["ok"] = False
        result["output"] = "\n".join(
            item for item in (
                output.strip(),
                "WSL process-group cleanup could not be verified",
            ) if item
        )
    if status_match and int(status_match.group(1)) in (124, 137):
        result["timed_out"] = True
        result["ok"] = False
        result["output"] = "\n".join(
            item for item in (
                f"command timed out after {timeout} seconds",
                result.get("output", "").strip(),
            ) if item
        )
    return result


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


def provenance_dependency_paths(
    repo_root: Path, manifest_path: Path, manifest: dict
) -> list[str]:
    """Return the conservative repository inputs that can affect an image."""
    paths = {
        manifest_path.resolve().relative_to(repo_root.resolve()).as_posix(),
        manifest["linker_script"],
        manifest["memory_map"],
    }
    include_root = repo_root / "src" / "sw" / "include"
    if include_root.is_dir():
        paths.update(
            path.relative_to(repo_root).as_posix()
            for path in include_root.rglob("*.h")
            if path.is_file()
        )
    return sorted(paths)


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
    compile_defines: tuple[str, ...] = (),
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
    try:
        model = memory_map.load_repo_model(repo_root)
        memory_map.validate_selector_manifest(
            manifest, model, source=manifest_path.relative_to(repo_root).as_posix()
        )
        contract_report = memory_map.check_contract(repo_root)
        if not contract_report["ok"]:
            raise memory_map.MemoryMapError(
                "generated-drift",
                "generated memory-map consumers are stale",
                yaml_key=contract_report["diagnostics"][0].get("yaml_key", "generated-consumer"),
            )
    except memory_map.MemoryMapError as exc:
        clear_declared_outputs(output_dir, selector)
        return {
            "ok": False,
            "compiler": "not-run",
            "toolchain_backend": toolchain_backend,
            "reason": f"memory-map contract failure: {exc.message}",
            "diagnostics": [exc.diagnostic()],
            "commands": [],
            "written": [],
        }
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

    invalid_defines = [
        item for item in compile_defines
        if not isinstance(item, str) or
        re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*(?:=[A-Za-z0-9_]+)?", item) is None
    ]
    if invalid_defines:
        clear_declared_outputs(output_dir, selector)
        return {
            "ok": False, "compiler": compiler,
            "toolchain_backend": toolchain_backend,
            "reason": "invalid compile define: " + ", ".join(map(str, invalid_defines)),
            "commands": [], "written": [],
        }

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
        *(f"-D{item}" for item in compile_defines),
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
    if symbol_result.get("cleanup_ok") is False:
        return {
            "ok": False,
            "compiler": compiler,
            "toolchain_backend": toolchain_backend,
            "reason": "symbol extraction process cleanup failed",
            "commands": commands,
            "written": [],
        }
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
            return {
                "ok": False,
                "compiler": compiler,
                "toolchain_backend": toolchain_backend,
                "reason": "required symbols extraction failed",
                "commands": commands,
                "written": [],
            }
        else:
            symbol_note = "nm failed or was blocked; symbols extracted with objdump -t"
            paths["symbols"].write_text(symbol_note + "\n\n" + fallback["output"], encoding="utf-8")

    memory = model.metadata()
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
    if version_result.get("cleanup_ok") is False:
        return {
            "ok": False,
            "compiler": compiler,
            "toolchain_backend": toolchain_backend,
            "reason": "compiler version process cleanup failed",
            "commands": commands,
            "written": [],
        }
    compiler_version = version_result["output"].splitlines()[0] if version_result["ok"] else "unavailable"
    source_inputs = [
        {"path": source, "bytes": (repo_root / source).stat().st_size,
         "sha256": _sha256(repo_root / source)}
        for source in manifest["sources"]
    ]
    dependency_inputs = [
        {"path": relative_path,
         "bytes": (repo_root / relative_path).stat().st_size,
         "sha256": _sha256(repo_root / relative_path)}
        for relative_path in provenance_dependency_paths(
            repo_root, manifest_path, manifest
        )
    ]
    selected_sections = {
        name: sections[name]
        for name in (".text", ".data", ".bss", ".vga_text", ".vga_font")
        if name in sections
    }
    expected_signature = manifest.get("expected_signature")
    if isinstance(expected_signature, dict):
        expected_signature = dict(expected_signature)
        if {"address", "region", "offset"}.intersection(expected_signature):
            expected_signature["address"] = memory_map.resolve_region_reference(
                expected_signature, model, key="expected_signature"
            )
    payload = {
        "schema": "frog.generated_software_image.v1",
        "status": "success",
        "selector": selector,
        "sources": source_inputs,
        "dependencies": dependency_inputs,
        "linker_script": manifest["linker_script"],
        "memory_map": manifest["memory_map"],
        "memory_map_schema": memory_map.MODEL_SCHEMA,
        "memory_map_sha256": model.canonical_sha256,
        "isa": manifest["architecture"],
        "abi": manifest["abi"],
        "entry": manifest["entry"],
        "entry_address": entry_address,
        "expected_signature": expected_signature,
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
