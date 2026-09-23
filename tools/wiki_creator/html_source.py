"""Validation and publication helpers for trusted, checked-in Wiki HTML."""

from __future__ import annotations

import html
import posixpath
import re
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urlsplit


DIFFABLE_ASSET_SUFFIXES = {".css", ".js", ".json", ".svg", ".txt", ".xml"}
# Issues #272 / #274 promote these byte-preserved photos, UI capture and diagram.
# This exception belongs to this presentation, not to every HTML page or the atlas.
OVERVIEW_SOURCE = "wiki/presentations/frog-system-overview.html"
CURATED_OVERVIEW_IMAGES = {
    "wiki/presentations/assets/frog-setup-keyboard.png",
    "wiki/presentations/assets/frog-setup-board.png",
    "wiki/presentations/assets/frog-gui-disconnected.png",
    "wiki/presentations/assets/frog-pipeline-reference.png",
}
ATTRIBUTE_PATTERN = re.compile(
    r"(?P<prefix>\b(?:href|src)\s*=\s*)(?P<quote>[\"'])(?P<target>.*?)(?P=quote)",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class HtmlDocument:
    title: str | None
    h1: str | None
    anchors: frozenset[str]


@dataclass(frozen=True)
class HtmlReference:
    target: str
    line: int


class _HtmlSourceParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title_parts: list[str] = []
        self.h1_parts: list[str] = []
        self.anchors: set[str] = set()
        self.references: list[HtmlReference] = []
        self._capture: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        if tag in {"title", "h1"} and self._capture is None:
            self._capture = tag
        anchor = values.get("id")
        if anchor:
            self.anchors.add(anchor)
        attribute = "href" if tag in {"a", "link"} else "src" if tag in {"img", "script", "iframe"} else None
        if attribute and values.get(attribute):
            self.references.append(HtmlReference(values[attribute] or "", self.getpos()[0]))

    def handle_endtag(self, tag: str) -> None:
        if tag == self._capture:
            self._capture = None

    def handle_data(self, data: str) -> None:
        if self._capture == "title":
            self.title_parts.append(data)
        elif self._capture == "h1":
            self.h1_parts.append(data)


def inspect_html(path: Path) -> tuple[HtmlDocument, list[HtmlReference]]:
    parser = _HtmlSourceParser()
    parser.feed(path.read_text(encoding="utf-8-sig"))
    title = " ".join("".join(parser.title_parts).split()) or None
    h1 = " ".join("".join(parser.h1_parts).split()) or None
    return HtmlDocument(title, h1, frozenset(parser.anchors)), parser.references


def _external(target: str) -> bool:
    return bool(urlsplit(target).scheme) or target.startswith(("mailto:", "tel:", "#", "//"))


def _target_path(source: Path, target: str) -> Path:
    path_part = unquote(target.partition("#")[0])
    return (source.parent / path_part).resolve()


def validate_html_sources(
    repo_root: Path,
    source_to_output: dict[Path, str],
) -> tuple[list[str], dict[Path, str]]:
    """Validate local references and return diffable or explicitly curated assets."""
    errors: list[str] = []
    assets: dict[Path, str] = {}
    root = repo_root.resolve()
    for source in sorted((path for path in source_to_output if path.suffix.lower() == ".html"), key=str):
        _, references = inspect_html(source)
        for reference in references:
            if _external(reference.target):
                continue
            target = _target_path(source, reference.target)
            if target != root and root not in target.parents:
                errors.append(f"HTML reference escapes the repository in {source.relative_to(root).as_posix()}:{reference.line}: '{reference.target}'")
                continue
            if target in source_to_output:
                continue
            if not target.is_file():
                errors.append(f"broken HTML reference in {source.relative_to(root).as_posix()}:{reference.line}: '{reference.target}'")
                continue
            curated_overview_image = (
                source.relative_to(root).as_posix() == OVERVIEW_SOURCE
                and target.relative_to(root).as_posix() in CURATED_OVERVIEW_IMAGES
            )
            if target.suffix.lower() not in DIFFABLE_ASSET_SUFFIXES and not curated_overview_image:
                errors.append(f"non-diffable HTML asset in {source.relative_to(root).as_posix()}:{reference.line}: '{reference.target}'")
                continue
            assets[target] = target.relative_to(root).as_posix()
    return errors, assets


def render_html_source(
    source: Path,
    output_name: str,
    source_to_output: dict[Path, str],
) -> str:
    """Publish trusted HTML verbatim except for deterministic public-page links."""
    text = source.read_text(encoding="utf-8-sig")
    output_parent = PurePosixPath(output_name).parent

    def replace(match: re.Match[str]) -> str:
        target_url = html.unescape(match.group("target"))
        if _external(target_url):
            return match.group(0)
        target = _target_path(source, target_url)
        public_output = source_to_output.get(target)
        if public_output is None:
            return match.group(0)
        anchor = target_url.partition("#")[2]
        rewritten = posixpath.relpath(public_output, str(output_parent))
        if anchor:
            rewritten += f"#{anchor}"
        return f"{match.group('prefix')}{match.group('quote')}{html.escape(rewritten, quote=True)}{match.group('quote')}"

    return ATTRIBUTE_PATTERN.sub(replace, text)
