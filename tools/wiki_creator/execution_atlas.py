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
class DvGroup:
    slug: str
    title: str
    description: str
    files: tuple[str, ...]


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


def _dv_group_for(repository_path: str) -> str:
    if repository_path.startswith("src/dv/ps2_keyboard/"):
        return "ps2"
    if repository_path.startswith("src/dv/uart_ctrl/"):
        return "uart"
    if "/tests/rv32i_conformance/" in repository_path or "/smoke/rv32i/" in repository_path:
        return "conformance"
    if repository_path.startswith("src/dv/rv_cpu/tb/") or repository_path == "src/dv/rv_cpu/README.md":
        return "cpu-environment"
    if repository_path.startswith("src/dv/rv_cpu/tests/"):
        return "soc-software"
    if repository_path.startswith("src/dv/rv_cpu/smoke/"):
        return "cpu-directed"
    raise ValueError(f"DV source does not match a file-map group: {repository_path}")


def _dv_groups(repo_root: Path) -> tuple[DvGroup, ...]:
    definitions = (
        (
            "cpu-environment",
            "CPU environment + architectural checking",
            "Interfaces, retire events, the independent RV32I reference model, "
            "scoreboards, and shared SoC harness.",
        ),
        (
            "cpu-directed",
            "CPU directed + component smoke",
            "Focused descriptors and testbenches for control, datapath, CSR/traps, "
            "memories, MMIO, regfile, and VGA.",
        ),
        (
            "conformance",
            "RV32I conformance",
            "The generated compatibility smoke plus focused assembly programs, "
            "descriptors, suite policy, and conformance harness.",
        ),
        (
            "soc-software",
            "Executable SoC software tests",
            "Descriptors and testbench tops that run built software images on the "
            "RTL SoC and check public effects.",
        ),
        (
            "uart",
            "UART component DV",
            "Packet monitor/checker infrastructure and the directed UART/debug "
            "transport smoke.",
        ),
        (
            "ps2",
            "PS/2 component DV",
            "Serialized keyboard stimulus, FIFO/MMIO checks, and the PS/2 smoke descriptor.",
        ),
    )
    grouped: dict[str, list[str]] = {slug: [] for slug, _, _ in definitions}
    for repository_path in discover_dv_sources(repo_root):
        grouped[_dv_group_for(repository_path)].append(repository_path)
    return tuple(
        DvGroup(slug, title, description, tuple(grouped[slug]))
        for slug, title, description in definitions
    )


def _dv_node_id(repository_path: str) -> str:
    return "dv-" + re.sub(r"[^a-z0-9]+", "-", repository_path.lower()).strip("-")


def _dv_display_path(repository_path: str) -> str:
    return repository_path.removeprefix("src/dv/")


def _render_dv_file_map(repo_root: Path) -> str:
    groups: list[str] = []
    for group in _dv_groups(repo_root):
        buttons = []
        for repository_path in group.files:
            escaped_path = html.escape(repository_path, quote=True)
            display_path = html.escape(_dv_display_path(repository_path))
            buttons.append(
                f'<button type="button" class="file-node" data-kind="dv" '
                f'data-node="{_dv_node_id(repository_path)}" data-file="{escaped_path}">'
                f'<span class="node-copy"><span class="node-name">{display_path}</span></span></button>'
            )
        groups.append(
            f'<section class="dv-group" data-dv-group="{group.slug}">'
            f'<h3 class="dv-group-title">{html.escape(group.title)}</h3>'
            f'<p class="dv-group-note">{html.escape(group.description)}</p>'
            f'<div class="dv-file-grid">{"".join(buttons)}</div></section>'
        )
    return "\n      ".join(groups)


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

    discovered_dv = discover_dv_sources(repo_root)
    mapped_dv = sorted(path for path in repository_paths if path.startswith("src/dv/"))
    if mapped_dv != discovered_dv:
        missing = sorted(set(discovered_dv) - set(mapped_dv))
        extra = sorted(set(mapped_dv) - set(discovered_dv))
        raise ValueError(f"atlas DV file map is incomplete; missing={missing}, extra={extra}")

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
