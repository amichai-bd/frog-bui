"""Generate the interactive FROG execution atlas from its maintained template."""

from __future__ import annotations

import html
import re
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath


OUTPUT_NAME = "frog-execution-atlas.html"
CODE_TEMPLATES_MARKER = "<!-- FROG_CODE_TEMPLATES -->"
RASTER_REFERENCE_RE = re.compile(
    r"\.(?:png|jpe?g|webp|gif|bmp|tiff?)(?:[\"'?#)\s]|$)",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class AtlasFile:
    node_id: str
    repository_path: str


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

    parser = _FileNodeParser()
    parser.feed(template)
    if not parser.files:
        raise ValueError("atlas template does not contain any file-node buttons")
    node_ids = [item.node_id for item in parser.files]
    if len(node_ids) != len(set(node_ids)):
        duplicate = next(node_id for node_id in node_ids if node_ids.count(node_id) > 1)
        raise ValueError(f"atlas data-node is duplicated: {duplicate}")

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
