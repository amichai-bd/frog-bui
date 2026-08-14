#!/usr/bin/env python3
"""Hosted-safe structural checks for synthesizable FROG SystemVerilog."""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple


SCHEMA = "frog.rtl_structure_report.v1"
DEFAULT_SOURCE_ROOTS = ("src/rtl", "src/fpga")
EXCEPTION_TAG = "FROG_RTL_EXCEPTION:"


@dataclass(order=True)
class Diagnostic:
    path: str
    line: int
    rule: str
    message: str
    remediation: str


def _repo_relative(path: Path, repo_root: Path) -> str:
    return path.resolve().relative_to(repo_root.resolve()).as_posix()


def _line_number(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def _mask_comments_and_strings(text: str) -> str:
    """Replace comments and strings with spaces while preserving line offsets."""
    chars = list(text)
    index = 0
    state = "code"
    while index < len(chars):
        char = chars[index]
        nxt = chars[index + 1] if index + 1 < len(chars) else ""
        if state == "code":
            if char == "/" and nxt == "/":
                chars[index] = chars[index + 1] = " "
                index += 2
                state = "line_comment"
                continue
            if char == "/" and nxt == "*":
                chars[index] = chars[index + 1] = " "
                index += 2
                state = "block_comment"
                continue
            if char == '"':
                chars[index] = " "
                index += 1
                state = "string"
                continue
        elif state == "line_comment":
            if char == "\n":
                state = "code"
            else:
                chars[index] = " "
        elif state == "block_comment":
            if char == "*" and nxt == "/":
                chars[index] = chars[index + 1] = " "
                index += 2
                state = "code"
                continue
            if char != "\n":
                chars[index] = " "
        elif state == "string":
            if char == "\\" and index + 1 < len(chars):
                chars[index] = " "
                if chars[index + 1] != "\n":
                    chars[index + 1] = " "
                index += 2
                continue
            if char == '"':
                chars[index] = " "
                state = "code"
            elif char != "\n":
                chars[index] = " "
        index += 1
    return "".join(chars)


def _balanced_end(text: str, start: int, opener: str = "(", closer: str = ")") -> Optional[int]:
    if start >= len(text) or text[start] != opener:
        return None
    depth = 0
    for index in range(start, len(text)):
        if text[index] == opener:
            depth += 1
        elif text[index] == closer:
            depth -= 1
            if depth == 0:
                return index
    return None


def _split_top_level(text: str) -> List[str]:
    parts: List[str] = []
    start = 0
    paren = bracket = brace = 0
    for index, char in enumerate(text):
        if char == "(":
            paren += 1
        elif char == ")":
            paren -= 1
        elif char == "[":
            bracket += 1
        elif char == "]":
            bracket -= 1
        elif char == "{":
            brace += 1
        elif char == "}":
            brace -= 1
        elif char == "," and paren == bracket == brace == 0:
            parts.append(text[start:index])
            start = index + 1
    parts.append(text[start:])
    return parts


def _source_files(repo_root: Path, roots: Sequence[str]) -> List[Path]:
    files: Set[Path] = set()
    for root_text in roots:
        root = Path(root_text)
        if not root.is_absolute():
            root = repo_root / root
        if root.is_file() and root.suffix == ".sv":
            files.add(root)
        elif root.is_dir():
            files.update(root.rglob("*.sv"))
    return sorted(files, key=lambda path: _repo_relative(path, repo_root))


def _declarations(masked: str) -> List[Tuple[str, str, int]]:
    pattern = re.compile(r"\b(module|package)\s+([A-Za-z_][A-Za-z0-9_]*)")
    return [(match.group(1), match.group(2), match.start()) for match in pattern.finditer(masked)]


def _package_symbols(masked: str) -> Set[str]:
    symbols: Set[str] = set()
    symbols.update(re.findall(r"\}\s*(t_[A-Za-z0-9_]+)\s*;", masked))
    symbols.update(re.findall(
        r"\btypedef\s+(?!struct\b|enum\b)[^;{}]+\b(t_[A-Za-z0-9_]+)\s*;",
        masked,
    ))
    for match in re.finditer(r"\b(?:parameter|localparam)\b(.*?);", masked, re.DOTALL):
        symbols.update(re.findall(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*=", match.group(1)))
    for match in re.finditer(r"\btypedef\s+enum\b.*?\{(.*?)\}\s*[A-Za-z_]\w*\s*;", masked, re.DOTALL):
        symbols.update(re.findall(r"(?m)^\s*([A-Z][A-Z0-9_]*)\s*(?:=|,|$)", match.group(1)))
    function_pattern = re.compile(
        r"\bfunction\s+automatic\b(?:(?!\().)*\b([A-Za-z_][A-Za-z0-9_]*)\s*\(",
        re.DOTALL,
    )
    symbols.update(match.group(1) for match in function_pattern.finditer(masked))
    return symbols


def _has_exception_tag(original: str, line: int) -> bool:
    lines = original.splitlines()
    index = max(0, line - 1)
    for candidate in range(index, max(-1, index - 4), -1):
        stripped = lines[candidate].strip()
        if EXCEPTION_TAG in stripped:
            return True
        if candidate == index:
            continue
        if stripped and not stripped.startswith(("//", "/*", "*", "*/")):
            break
    return False


def _module_port_count(masked: str, declaration_offset: int) -> int:
    cursor = masked.find("(", declaration_offset)
    if cursor < 0:
        return 0
    before = masked[declaration_offset:cursor]
    if "#" in before:
        parameter_end = _balanced_end(masked, cursor)
        if parameter_end is None:
            return 0
        cursor = masked.find("(", parameter_end + 1)
        if cursor < 0:
            return 0
    port_end = _balanced_end(masked, cursor)
    if port_end is None:
        return 0
    return len(re.findall(r"\b(?:input|output|inout)\b", masked[cursor + 1:port_end]))


def _find_instances(
    masked: str,
    module_names: Set[str],
) -> Iterable[Tuple[str, str, int, str]]:
    if not module_names:
        return []
    pattern = re.compile(r"\b(" + "|".join(re.escape(name) for name in sorted(module_names, key=len, reverse=True)) + r")\b")
    instances: List[Tuple[str, str, int, str]] = []
    for match in pattern.finditer(masked):
        if re.search(r"\bmodule\s*$", masked[max(0, match.start() - 32):match.start()]):
            continue
        cursor = match.end()
        while cursor < len(masked) and masked[cursor].isspace():
            cursor += 1
        if cursor < len(masked) and masked[cursor] == "#":
            cursor += 1
            while cursor < len(masked) and masked[cursor].isspace():
                cursor += 1
            parameter_end = _balanced_end(masked, cursor)
            if parameter_end is None:
                continue
            cursor = parameter_end + 1
            while cursor < len(masked) and masked[cursor].isspace():
                cursor += 1
        instance_match = re.match(r"([A-Za-z_][A-Za-z0-9_]*)", masked[cursor:])
        if not instance_match:
            continue
        instance_name = instance_match.group(1)
        cursor += instance_match.end()
        while cursor < len(masked) and masked[cursor].isspace():
            cursor += 1
        if cursor >= len(masked) or masked[cursor] != "(":
            continue
        port_end = _balanced_end(masked, cursor)
        if port_end is None:
            continue
        terminator = port_end + 1
        while terminator < len(masked) and masked[terminator].isspace():
            terminator += 1
        if terminator >= len(masked) or masked[terminator] != ";":
            continue
        instances.append((match.group(1), instance_name, match.start(), masked[cursor + 1:port_end]))
    return instances


def run_check(
    repo_root: Path,
    source_roots: Sequence[str] = DEFAULT_SOURCE_ROOTS,
    check_ledger: bool = True,
) -> dict:
    repo_root = repo_root.resolve()
    files = _source_files(repo_root, source_roots)
    sources: Dict[Path, Tuple[str, str]] = {}
    declarations: Dict[Path, List[Tuple[str, str, int]]] = {}
    diagnostics: List[Diagnostic] = []

    for path in files:
        original = path.read_text(encoding="utf-8")
        masked = _mask_comments_and_strings(original)
        sources[path] = (original, masked)
        declarations[path] = _declarations(masked)

    modules = {
        name
        for items in declarations.values()
        for kind, name, _ in items
        if kind == "module"
    }
    packages: Dict[str, Set[str]] = {}
    package_paths: Set[Path] = set()
    for path, items in declarations.items():
        for kind, name, _ in items:
            if kind == "package":
                package_paths.add(path)
                packages[name] = _package_symbols(sources[path][1])

    symbol_owner: Dict[str, str] = {}
    for package, symbols in sorted(packages.items()):
        for symbol in sorted(symbols):
            previous = symbol_owner.get(symbol)
            if previous and previous != package:
                path = next(path for path in package_paths if path.stem == package)
                diagnostics.append(Diagnostic(
                    _repo_relative(path, repo_root), 1, "RTL012",
                    f"public package symbol {symbol} is owned by both {previous} and {package}",
                    "keep each synthesizable public symbol in exactly one package",
                ))
            else:
                symbol_owner[symbol] = package

    module_inventory: List[dict] = []
    array_inventory: List[dict] = []
    exception_inventory: List[dict] = []
    dependency_inventory: Dict[str, List[str]] = {}

    public_symbol_pattern = None
    if symbol_owner:
        public_symbol_pattern = re.compile(
            r"\b(" + "|".join(re.escape(symbol) for symbol in sorted(symbol_owner, key=len, reverse=True)) + r")\b"
        )

    array_pattern = re.compile(
        r"(?m)^\s*(?:\(\*[^\n]*\*\)\s*)?"
        r"(?:(?:input|output|inout)\s+)?"
        r"(?:logic|bit|reg|wire|[A-Za-z_]\w*::t_[A-Za-z0-9_]+|t_[A-Za-z0-9_]+)\b\s+"
        r"(?:signed\s+)?(?:\[[^\]\n]+\]\s+)?"
        r"([A-Za-z_]\w*)\s*\[([^\]\n]+)\]"
    )

    for path in files:
        original, masked = sources[path]
        relative = _repo_relative(path, repo_root)
        items = declarations[path]
        if len(items) != 1:
            diagnostics.append(Diagnostic(
                relative, 1, "RTL003",
                f"expected one primary module/package, found {len(items)}",
                "keep one primary declaration per .sv file",
            ))
        for kind, name, offset in items:
            if name != path.stem:
                diagnostics.append(Diagnostic(
                    relative, _line_number(masked, offset), "RTL003",
                    f"{kind} {name} does not match file stem {path.stem}",
                    f"rename the declaration or file so both are {path.stem}",
                ))
            if kind == "module":
                module_inventory.append({
                    "module": name,
                    "path": relative,
                    "ports": _module_port_count(masked, offset),
                })

        for match in re.finditer(r"\bimport\s+([A-Za-z_]\w*)::\*\s*;", masked):
            diagnostics.append(Diagnostic(
                relative, _line_number(masked, match.start()), "RTL001",
                f"wildcard import from {match.group(1)} hides symbol ownership",
                "remove the import and use package::symbol qualification",
            ))

        for match in re.finditer(r"\b[A-Za-z_]\w*_(?:P\d+|D(?:\d+H?)?|d)\b", masked):
            diagnostics.append(Diagnostic(
                relative, _line_number(masked, match.start()), "RTL002",
                f"legacy timing/next-state identifier {match.group(0)}",
                "use local _Q1H/_Q2H timing or next_<state> per BKM-RTL.md",
            ))

        if path not in package_paths and public_symbol_pattern:
            for match in public_symbol_pattern.finditer(masked):
                prefix = masked[max(0, match.start() - 2):match.start()]
                if prefix == "::" or prefix.endswith("."):
                    continue
                symbol = match.group(1)
                owner = symbol_owner[symbol]
                diagnostics.append(Diagnostic(
                    relative, _line_number(masked, match.start()), "RTL010",
                    f"public symbol {symbol} is not qualified by owner {owner}",
                    f"spell the reference {owner}::{symbol}",
                ))

        for module_name, instance_name, offset, port_text in _find_instances(masked, modules):
            expected = f"u_{module_name}"
            if instance_name != expected and not instance_name.startswith(expected + "_"):
                diagnostics.append(Diagnostic(
                    relative, _line_number(masked, offset), "RTL004",
                    f"instance {instance_name} shortens module owner {module_name}",
                    f"use {expected} or {expected}_<role>",
                ))
            parts = [part.strip() for part in _split_top_level(port_text) if part.strip()]
            if any(not re.match(r"^\.[A-Za-z_]\w*\s*\(", part) for part in parts):
                diagnostics.append(Diagnostic(
                    relative, _line_number(masked, offset), "RTL005",
                    f"instance {instance_name} uses positional or implicit port connections",
                    "connect every normal RTL port by name",
                ))

        direct_pattern = re.compile(r"\b(initial|always_ff|always)\b")
        for match in direct_pattern.finditer(masked):
            line = _line_number(masked, match.start())
            exception_inventory.append({"path": relative, "line": line, "kind": match.group(1)})
            if not _has_exception_tag(original, line):
                diagnostics.append(Diagnostic(
                    relative, line, "RTL006",
                    f"direct {match.group(1)} block has no checked exception tag",
                    f"use a shared macro or add an immediately preceding {EXCEPTION_TAG} reason backed by the owning MAS",
                ))

        for match in array_pattern.finditer(masked):
            name, unpacked_range = match.group(1), match.group(2).strip()
            line = _line_number(masked, match.start(1))
            array_inventory.append({
                "path": relative,
                "line": line,
                "name": name,
                "range": unpacked_range,
            })
            if not re.search(r"(?<!:):(?!:)", unpacked_range):
                diagnostics.append(Diagnostic(
                    relative, line, "RTL007",
                    f"unpacked array {name} uses implicit range [{unpacked_range}]",
                    "use an explicit unpacked range such as [0:DEPTH-1]",
                ))

        for generate_match in re.finditer(r"\bgenerate\b(.*?)\bendgenerate\b", masked, re.DOTALL):
            region = generate_match.group(1)
            region_offset = generate_match.start(1)
            for begin_match in re.finditer(r"\bbegin\b(?:\s*:\s*([A-Za-z_]\w*))?", region):
                name = begin_match.group(1)
                line = _line_number(masked, region_offset + begin_match.start())
                if not name:
                    diagnostics.append(Diagnostic(
                        relative, line, "RTL008",
                        "generate begin block is unnamed",
                        "name the block gen_<role>",
                    ))
                elif not re.fullmatch(r"gen_[a-z][a-z0-9_]*", name):
                    diagnostics.append(Diagnostic(
                        relative, line, "RTL008",
                        f"generate block {name} is not a meaningful gen_<role> name",
                        "use lower snake case beginning with gen_ and a non-numeric role",
                    ))

        cdc_names = set(re.findall(r"\b([A-Za-z_]\w*_(?:meta_Q1H|sync_Q2H))\b", masked))
        for name in sorted(cdc_names):
            declaration_match = re.search(
                r"(?m)^([^\n;]*\b" + re.escape(name) + r"\b[^\n;]*;)",
                original,
            )
            if declaration_match and not re.search(r"ASYNC_REG\s*=\s*\"TRUE\"", declaration_match.group(1)):
                diagnostics.append(Diagnostic(
                    relative, _line_number(original, declaration_match.start()), "RTL011",
                    f"CDC stage {name} is missing ASYNC_REG=TRUE",
                    "mark both metastability and synchronized stages with the synthesis attribute",
                ))
        meta_names = {name for name in cdc_names if name.endswith("_meta_Q1H")}
        sync_names = {name for name in cdc_names if name.endswith("_sync_Q2H")}
        for meta_name in meta_names:
            sync_name = meta_name[:-len("_meta_Q1H")] + "_sync_Q2H"
            if sync_name not in sync_names or not re.search(
                r"\b" + re.escape(sync_name) + r"\s*<=\s*" + re.escape(meta_name) + r"\b",
                masked,
            ):
                diagnostics.append(Diagnostic(
                    relative, 1, "RTL011",
                    f"CDC pair {meta_name}/{sync_name} is incomplete or not directly connected",
                    "use a two-stage direct meta-to-sync topology with no combinational logic between stages",
                ))

        dependencies = sorted(set(re.findall(r"\b([A-Za-z_]\w*)::[A-Za-z_]\w*", masked)))
        dependency_inventory[relative] = dependencies

    if check_ledger:
        ledger = repo_root / "wiki" / "src" / "rtl" / "MAS" / "module-interface-ledger.md"
        mas_root = ledger.parent
        ledger_text = ledger.read_text(encoding="utf-8") if ledger.exists() else ""
        mas_text = "\n".join(
            path.read_text(encoding="utf-8")
            for path in sorted(mas_root.glob("MAS_*.md"))
        ) if mas_root.exists() else ""
        module_path = {entry["module"]: entry["path"] for entry in module_inventory}
        for module_name in sorted(modules):
            if f"`{module_name}`" not in ledger_text or f"`{module_name}`" not in mas_text:
                diagnostics.append(Diagnostic(
                    module_path.get(module_name, "wiki/src/rtl/MAS/module-interface-ledger.md"),
                    1,
                    "RTL009",
                    f"implemented module {module_name} is missing from the ledger or active MAS set",
                    "add the exact backticked module name to its ledger row and owning MAS",
                ))

    diagnostics.sort()
    report = {
        "schema": SCHEMA,
        "target": "rtl_structure_check",
        "ok": not diagnostics,
        "summary": {
            "files": len(files),
            "modules": len(modules),
            "packages": len(packages),
            "package_symbols": sum(len(symbols) for symbols in packages.values()),
            "arrays": len(array_inventory),
            "direct_exceptions": len(exception_inventory),
            "diagnostics": len(diagnostics),
        },
        "diagnostics": [asdict(item) for item in diagnostics],
        "inventory": {
            "modules": sorted(module_inventory, key=lambda item: item["module"]),
            "packages": {name: sorted(symbols) for name, symbols in sorted(packages.items())},
            "package_dependencies": dependency_inventory,
            "arrays": array_inventory,
            "direct_exceptions": exception_inventory,
        },
    }
    return report


def _render_text(report: dict) -> str:
    summary = report["summary"]
    lines = [
        "RTL structure check: " + ("PASS" if report["ok"] else "FAIL"),
        (
            f"files={summary['files']} modules={summary['modules']} "
            f"packages={summary['packages']} symbols={summary['package_symbols']} "
            f"arrays={summary['arrays']} exceptions={summary['direct_exceptions']}"
        ),
    ]
    for item in report["diagnostics"]:
        lines.append(
            f"{item['path']}:{item['line']}: {item['rule']}: {item['message']}; "
            f"remediation: {item['remediation']}"
        )
    lines.append("RESULT: " + ("PASS" if report["ok"] else "FAIL"))
    return "\n".join(lines)


def _parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument(
        "--source-root",
        action="append",
        dest="source_roots",
        help="Repository-relative source root or .sv file; repeatable",
    )
    parser.add_argument("--skip-ledger", action="store_true", help="Skip ledger/MAS coverage (fixture use)")
    parser.add_argument("-json", "--json", action="store_true", dest="json_output")
    return parser.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = _parse_args(argv)
    roots = tuple(args.source_roots or DEFAULT_SOURCE_ROOTS)
    report = run_check(args.repo_root, roots, check_ledger=not args.skip_ledger)
    if args.json_output:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print(_render_text(report))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
