"""Generate the interactive FROG execution atlas from its maintained template."""

from __future__ import annotations

import html
import re
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath


OUTPUT_NAME = "frog-execution-atlas.html"
CODE_TEMPLATES_MARKER = "<!-- FROG_CODE_TEMPLATES -->"
DV_FILE_MAP_MARKER = "<!-- FROG_DV_FILE_MAP -->"
RASTER_REFERENCE_RE = re.compile(
    r"\.(?:png|jpe?g|webp|gif|bmp|tiff?)(?:[\"'?#)\s]|$)",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class AtlasFile:
    node_id: str
    repository_path: str


@dataclass(frozen=True)
class DvExample:
    repository_path: str
    role: str
    file_type: str


@dataclass(frozen=True)
class DvRoleGroup:
    title: str
    description: str
    files: tuple[DvExample, ...]


@dataclass(frozen=True)
class DvSection:
    slug: str
    title: str
    description: str
    groups: tuple[DvRoleGroup, ...]
    expanded: bool = False


DV_SECTIONS = (
    DvSection(
        "cpu-architectural",
        "CPU architectural checking flow",
        "Follow one RV32I program from declared intent through retirement, independent prediction, and comparison.",
        (
            DvRoleGroup(
                "1 · Select the case",
                "JSON separates shared suite policy from the checks owned by one focused program.",
                (
                    DvExample("src/dv/rv_cpu/tests/rv32i_conformance/suite.json", "shared conformance policy", "JSON"),
                    DvExample("src/dv/rv_cpu/tests/rv32i_conformance/branch-jump/test.json", "case intent + expected checks", "JSON"),
                ),
            ),
            DvRoleGroup(
                "2 · Run readable stimulus",
                "Assembly makes the architectural behavior under test explicit.",
                (
                    DvExample("src/dv/rv_cpu/tests/rv32i_conformance/branch-jump/program.S", "representative RV32I program", "ASM"),
                ),
            ),
            DvRoleGroup(
                "3 · Connect the DUT",
                "The top wires the program and public CPU interface into the reusable environment.",
                (
                    DvExample("src/dv/rv_cpu/tests/rv32i_conformance/tb_rv32i_conformance.sv", "conformance testbench top", "SV"),
                    DvExample("src/dv/rv_cpu/tb/rv_cpu_tb_if.sv", "typed DUT + retire interface", "SV"),
                ),
            ),
            DvRoleGroup(
                "4 · Predict and compare retirement",
                "The package contains the environment, retirement tracker, independent model hook, and scoreboard.",
                (
                    DvExample("src/dv/rv_cpu/tb/rv_cpu_tb_pkg.sv", "environment + model + scoreboard", "SV"),
                ),
            ),
        ),
        expanded=True,
    ),
    DvSection(
        "cpu-directed",
        "Directed CPU and component smoke",
        "Compare a modern descriptor/top pair with the small Python-generated compatibility smoke.",
        (
            DvRoleGroup(
                "Focused CSR/trap example",
                "A descriptor records intent and policy; its SystemVerilog top owns the directed checks.",
                (
                    DvExample("src/dv/rv_cpu/smoke/csr-trap-smoke.dv.json", "builder-visible smoke descriptor", "JSON"),
                    DvExample("src/dv/rv_cpu/smoke/tb_csr_smoke.sv", "focused component testbench", "SV"),
                ),
            ),
            DvRoleGroup(
                "Generated compatibility example",
                "This legacy smoke shows a Python program generator and the top that consumes its output.",
                (
                    DvExample("src/dv/rv_cpu/smoke/rv32i/gen_program.py", "directed program generator", "PY"),
                    DvExample("src/dv/rv_cpu/smoke/rv32i/tb_rv32i_smoke.sv", "compatibility smoke top", "SV"),
                ),
            ),
        ),
    ),
    DvSection(
        "soc-software",
        "Executable SoC software test",
        "See how a built software image reaches the RTL SoC and is checked through shared harness infrastructure.",
        (
            DvRoleGroup(
                "Orientation",
                "Start with the software-image test boundary and shared-harness policy.",
                (DvExample("src/dv/rv_cpu/tests/README.md", "software-image test guide", "MD"),),
            ),
            DvRoleGroup(
                "Select one software image",
                "The selector declares the image, timeout, signature, and public oracles.",
                (
                    DvExample("src/dv/rv_cpu/tests/console-demo.software-test.json", "software-test selector", "JSON"),
                    DvExample("src/dv/rv_cpu/tests/tb_soc_software_console_demo.sv", "scenario-specific SoC top", "SV"),
                ),
            ),
            DvRoleGroup(
                "Reuse image and checking infrastructure",
                "The harness centralizes controlled memory loading; the package composes common software-test behavior.",
                (
                    DvExample("src/dv/rv_cpu/tb/soc_software_harness.sv", "memory + peripheral harness", "SV"),
                    DvExample("src/dv/rv_cpu/tb/soc_software_tb_pkg.sv", "shared software-test environment", "SV"),
                ),
            ),
        ),
    ),
    DvSection(
        "uart-component",
        "UART component verification",
        "A complete peripheral example: orientation, selection, testbench top, passive observation, and checking.",
        (
            DvRoleGroup(
                "Intent and entrypoint",
                "Documentation and JSON describe the boundary; the top assembles the executable test.",
                (
                    DvExample("src/dv/uart_ctrl/README.md", "component DV guide", "MD"),
                    DvExample("src/dv/uart_ctrl/uart-host-smoke.dv.json", "component smoke descriptor", "JSON"),
                    DvExample("src/dv/uart_ctrl/tb/tb_uart_host_smoke.sv", "UART host/control testbench top", "SV"),
                ),
            ),
            DvRoleGroup(
                "Observe and decide",
                "The monitor publishes transactions without driving; the checker owns expected-versus-observed results.",
                (
                    DvExample("src/dv/uart_ctrl/tb/uart_ctrl_monitor.sv", "passive packet monitor", "SV"),
                    DvExample("src/dv/uart_ctrl/tb/uart_ctrl_checker.sv", "transaction checker", "SV"),
                ),
            ),
        ),
    ),
    DvSection(
        "ps2-component",
        "PS/2 component verification",
        "A compact second peripheral example showing the same guide, descriptor, and testbench-top pattern.",
        (
            DvRoleGroup(
                "Representative component slice",
                "Use this smaller example to compare the shared peripheral-DV organization with UART.",
                (
                    DvExample("src/dv/ps2_keyboard/README.md", "component DV guide", "MD"),
                    DvExample("src/dv/ps2_keyboard/ps2-keyboard-smoke.dv.json", "component smoke descriptor", "JSON"),
                    DvExample("src/dv/ps2_keyboard/tb/tb_ps2_keyboard_smoke.sv", "PS/2 testbench top", "SV"),
                ),
            ),
        ),
    ),
)


def discover_dv_sources(repo_root: Path) -> list[str]:
    """Return every maintained, browser-readable DV source in stable path order."""
    dv_root = repo_root / "src" / "dv"
    if not dv_root.is_dir():
        return []
    return sorted(
        path.relative_to(repo_root).as_posix()
        for path in dv_root.rglob("*")
        if path.is_file()
    )


def curated_dv_sources() -> list[str]:
    """Return the intentionally selected DV examples in their reading order."""
    return [
        example.repository_path
        for section in DV_SECTIONS
        for group in section.groups
        for example in group.files
    ]


def _dv_node_id(repository_path: str) -> str:
    return "dv-" + re.sub(r"[^a-z0-9]+", "-", repository_path.lower()).strip("-")


def _render_dv_file_map(repo_root: Path) -> str:
    if not (repo_root / "src" / "dv").is_dir():
        return ""

    sections: list[str] = []
    for section in DV_SECTIONS:
        role_groups: list[str] = []
        file_count = sum(len(group.files) for group in section.groups)
        for group in section.groups:
            buttons: list[str] = []
            for example in group.files:
                escaped_path = html.escape(example.repository_path, quote=True)
                display_path = html.escape(example.repository_path.removeprefix("src/dv/"))
                role = html.escape(example.role)
                file_type = html.escape(example.file_type)
                tooltip = html.escape(f"{example.file_type} — {example.role}", quote=True)
                buttons.append(
                    f'<button type="button" class="file-node" data-kind="dv" '
                    f'data-node="{_dv_node_id(example.repository_path)}" data-file="{escaped_path}" '
                    f'data-lang="{example.file_type.lower()}" data-tooltip="{tooltip}">'
                    f'<span class="dv-type-badge" aria-hidden="true">{file_type}</span>'
                    f'<span class="node-copy"><span class="node-name">{display_path}</span>'
                    f'<span class="node-role">{role}</span></span></button>'
                )
            role_groups.append(
                '<section class="dv-role-group">'
                f'<h4 class="dv-role-title">{html.escape(group.title)}</h4>'
                f'<p class="dv-role-note">{html.escape(group.description)}</p>'
                f'<div class="dv-file-grid">{"".join(buttons)}</div></section>'
            )
        open_attribute = " open" if section.expanded else ""
        sections.append(
            f'<details class="dv-section" data-dv-section="{section.slug}"{open_attribute}>'
            '<summary class="dv-section-summary">'
            '<span class="dv-section-copy">'
            f'<span class="dv-section-title">{html.escape(section.title)}</span>'
            f'<span class="dv-section-note">{html.escape(section.description)}</span>'
            '</span>'
            f'<span class="dv-section-count">{file_count} examples</span>'
            '</summary>'
            f'<div class="dv-section-body">{"".join(role_groups)}</div></details>'
        )
    return "\n      ".join(sections)


class _FileNodeParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.files: list[AtlasFile] = []

    def handle_starttag(self, tag: str, attributes: list[tuple[str, str | None]]) -> None:
        if tag != "button":
            return
        attrs = dict(attributes)
        if "file-node" not in (attrs.get("class") or "").split():
            return
        node_id = attrs.get("data-node")
        repository_path = attrs.get("data-file")
        if not node_id or not repository_path:
            raise ValueError("every atlas file-node button requires data-node and data-file")
        self.files.append(AtlasFile(node_id=node_id, repository_path=repository_path))


def _source_path(repo_root: Path, repository_path: str) -> Path:
    relative = PurePosixPath(repository_path)
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError(f"atlas data-file must be a safe repository-relative path: {repository_path}")
    root = repo_root.resolve()
    source = (root / Path(*relative.parts)).resolve()
    if source != root and root not in source.parents:
        raise ValueError(f"atlas data-file escapes the repository: {repository_path}")
    if not source.is_file():
        raise ValueError(f"atlas data-file does not exist: {repository_path}")
    return source


def render_execution_atlas(repo_root: Path, template_path: Path) -> tuple[str, list[str]]:
    """Render one full HTML page and return its checked-in source dependencies."""
    template = template_path.read_text(encoding="utf-8")
    if RASTER_REFERENCE_RE.search(template):
        raise ValueError(
            "atlas presentation source must remain diffable; raster image references are not allowed"
        )
    marker_count = template.count(CODE_TEMPLATES_MARKER)
    if marker_count != 1:
        raise ValueError(
            f"atlas template must contain exactly one {CODE_TEMPLATES_MARKER} marker; found {marker_count}"
        )
    dv_marker_count = template.count(DV_FILE_MAP_MARKER)
    if dv_marker_count != 1:
        raise ValueError(
            f"atlas template must contain exactly one {DV_FILE_MAP_MARKER} marker; found {dv_marker_count}"
        )
    template = template.replace(DV_FILE_MAP_MARKER, _render_dv_file_map(repo_root))

    parser = _FileNodeParser()
    parser.feed(template)
    if not parser.files:
        raise ValueError("atlas template does not contain any file-node buttons")
    node_ids = [item.node_id for item in parser.files]
    if len(node_ids) != len(set(node_ids)):
        duplicate = next(node_id for node_id in node_ids if node_ids.count(node_id) > 1)
        raise ValueError(f"atlas data-node is duplicated: {duplicate}")
    repository_paths = [item.repository_path for item in parser.files]
    if len(repository_paths) != len(set(repository_paths)):
        duplicate = next(path for path in repository_paths if repository_paths.count(path) > 1)
        raise ValueError(f"atlas data-file is duplicated: {duplicate}")

    templates: list[str] = []
    dependencies: list[str] = []
    for item in parser.files:
        source = _source_path(repo_root, item.repository_path)
        code = html.escape(source.read_text(encoding="utf-8"), quote=False)
        templates.append(
            f'<template data-code-for="{html.escape(item.node_id, quote=True)}"><pre>{code}</pre></template>'
        )
        dependencies.append(item.repository_path)

    rendered = template.replace(CODE_TEMPLATES_MARKER, "\n  ".join(templates))
    return rendered, dependencies
