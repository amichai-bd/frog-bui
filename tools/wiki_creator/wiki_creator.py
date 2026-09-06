#!/usr/bin/env python3
"""Generate the F.R.O.G static documentation site from approved Markdown and HTML."""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import shutil
import stat
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from typing import Iterable, Optional
from urllib.parse import unquote, urlsplit

try:
    import markdown
except ImportError as exc:  # pragma: no cover - exercised by the CLI environment
    raise RuntimeError(
        "wiki generation requires tools/wiki_creator/requirements.txt; "
        "run 'python -m pip install -r tools/wiki_creator/requirements.txt'"
    ) from exc

try:
    from .execution_atlas import OUTPUT_NAME as EXECUTION_ATLAS_OUTPUT
    from .execution_atlas import render_execution_atlas
    from .html_source import inspect_html, render_html_source, validate_html_sources
except ImportError:  # pragma: no cover - direct-script execution
    from execution_atlas import OUTPUT_NAME as EXECUTION_ATLAS_OUTPUT
    from execution_atlas import render_execution_atlas
    from html_source import inspect_html, render_html_source, validate_html_sources

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL_ROOT = Path(__file__).resolve().parent
DEFAULT_OUTPUT = REPO_ROOT / "workdir" / "wiki_site"
GITHUB_PAGES_URL = "https://amichai-bd.github.io/frog-bui/"
GITHUB_REPO_URL = "https://github.com/amichai-bd/frog-bui"
COMPATIBILITY_ROUTES = {"wiki-readme.html": "index.html"}

APPROVED_ROOTS = {
    "Project": REPO_ROOT / "wiki" / "project",
    "Configuration": REPO_ROOT / "wiki" / "cfg",
    "Presentations": REPO_ROOT / "wiki" / "presentations",
    "Source": REPO_ROOT / "wiki" / "src",
    "Tools": REPO_ROOT / "wiki" / "tools",
    "DevOps": REPO_ROOT / "wiki" / "devops",
    "Git Issues": REPO_ROOT / "wiki" / "issues",
}
TOP_NAV = ("F.R.O.G Overview", "Execution Atlas", "Presentations", "Project", "Source", "Tools", "Agents", "GitHub")
REQUIRED_INPUTS = [REPO_ROOT / "wiki" / "README.md", REPO_ROOT / "AGENTS.md", *APPROVED_ROOTS.values()]
ASSET_SUFFIXES = {".svg", ".png", ".jpg", ".jpeg", ".webp"}
MARKDOWN_EXTENSIONS = ["extra", "sane_lists", "toc", "attr_list"]
LINK_PATTERN = re.compile(r"(?P<image>!)?\[(?P<label>[^]]*)\]\((?P<target>[^)]+)\)")
HEADING_PATTERN = re.compile(r"^(#{1,6})\s+(.+?)\s*$", re.MULTILINE)
EXECUTION_ATLAS_TEMPLATE = TOOL_ROOT / "templates" / "frog-execution-atlas.html"
EXECUTION_ATLAS_PAGE_OUTPUT = "execution-atlas.html"
PRESENTATIONS_DIRECTIVE = "[[frog-presentations-gallery]]"
PRESENTATION_SERIES = (
    (
        "FROG System Overview",
        "Start Here",
        "How the CPU, software, I/O, and tools form one computer.",
        "frog-system-overview.html",
        "overview",
    ),
    (
        "Chip Design",
        "RTL + Verification",
        "CPU pipeline, peripherals, clocks, and verification.",
        "frog-chip-design.html",
        "chip",
    ),
    (
        "Build & Deployment",
        "Build + CI + Automation",
        "From issues and CI to FPGA deployment and published docs.",
        "frog-devops-engineering-infrastructure.html",
        "devops",
    ),
    (
        "CPU Software Stack",
        "Runtime + Libraries",
        "Startup, linking, libraries, MMIO, and program images.",
        "frog-cpu-software-stack.html",
        "software",
    ),
    (
        "VGA Architecture",
        "Display Pipeline",
        "From text memory and font glyphs to pixels on screen.",
        "frog-vga-architecture.html",
        "vga",
    ),
    (
        "Keyboard & Text I/O",
        "C I/O + FPGA Interfaces",
        "Follow FROG printf and scanf through software and hardware.",
        "frog-stdio-hardware-software-architecture.html",
        "stdio",
    ),
    (
        "C vs. BASIC Snake",
        "Compiled + Interpreted",
        "One game and CPU, two ways to execute: compiled C or BASIC.",
        "frog-snake-execution-models.html",
        "snake",
    ),
    (
        "The BASIC Computer",
        "Edit + Save + Run",
        "A self-contained editor, RAM files, and BASIC interpreter.",
        "frog-basic-computer.html",
        "basic",
    ),
    (
        "PS/2 Keyboard Setup",
        "Wiring + Bring-Up",
        "Connect a real keyboard: pins, voltage levels, and first input.",
        "frog-ps2-keyboard-setup.html",
        "stdio",
    ),
)


def _presentation_slide_count(source: Path) -> int:
    """Count maintained main slides for gallery metadata."""
    count = source.read_text(encoding="utf-8").count('<section class="slide')
    if count <= 0:
        raise ValueError(f"presentation has no main slides: {_rel(source)}")
    return count


@dataclass
class Page:
    source: Optional[Path]
    output_name: str
    title: str
    section: str
    tree_group: Optional[str]
    relative_parts: tuple[str, ...]
    anchors: frozenset[str] = frozenset()
    virtual_body: Optional[str] = None
    is_introduction: bool = False


@dataclass
class TreeNode:
    name: str
    key: str
    introduction: Optional[Page] = None
    pages: list[Page] = field(default_factory=list)
    children: dict[str, "TreeNode"] = field(default_factory=dict)


@dataclass(frozen=True)
class Reference:
    source: Path
    label: str
    target: str
    line: int
    image: bool


def _rel(path: Path) -> str:
    return path.resolve().relative_to(REPO_ROOT).as_posix()


def _slug(text: str) -> str:
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"`([^`]+)`", r"\1", text)
    text = re.sub(r"[^\w\s-]", "", text, flags=re.UNICODE)
    return re.sub(r"\s+", "-", text.strip().lower())


def _page_id(path: Path) -> str:
    if path == (REPO_ROOT / "wiki" / "README.md").resolve():
        return "index"
    rel = _rel(path.with_suffix(""))
    return re.sub(r"[^A-Za-z0-9]+", "-", rel).strip("-").lower()


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig")


def _readable_filename(path: Path) -> str:
    words = re.sub(r"[-_]+", " ", path.stem).strip()
    return " ".join(word.upper() if word.lower() in {"rtl", "dv", "fpga", "uart", "cpu", "mas", "has", "prd"} else word.capitalize() for word in words.split())


def _title_and_warning(path: Path) -> tuple[str, Optional[str]]:
    if path.suffix.lower() == ".html":
        document, _ = inspect_html(path)
        title = document.title or document.h1
        if title:
            return title, None
        derived = _readable_filename(path)
        return derived, f"{_rel(path)} has no HTML title or H1; using derived title '{derived}'"
    match = re.search(r"^#\s+(.+?)\s*$", _read(path), re.MULTILINE)
    if match:
        return re.sub(r"\s+#+$", "", match.group(1)).strip(), None
    title = _readable_filename(path)
    return title, f"{_rel(path)} has no H1; using derived title '{title}'"


def _anchors(path: Path) -> frozenset[str]:
    if path.suffix.lower() == ".html":
        document, _ = inspect_html(path)
        return document.anchors
    return frozenset(filter(None, (_slug(match.group(2)) for match in HEADING_PATTERN.finditer(_read(path)))))


def _section_for(path: Path) -> tuple[str, Optional[str], tuple[str, ...]]:
    if path == (REPO_ROOT / "wiki" / "README.md").resolve():
        return "F.R.O.G Overview", None, ()
    if path == (REPO_ROOT / "AGENTS.md").resolve():
        return "Agents", None, ()
    for group, root in APPROVED_ROOTS.items():
        try:
            parts = path.relative_to(root.resolve()).parts
        except ValueError:
            continue
        if group in {"DevOps", "Git Issues"}:
            section = "Agents"
        elif group == "Configuration":
            section = "Project"
        else:
            section = group
        return section, group, parts
    raise ValueError(f"unsupported public documentation input: {_rel(path)}")


def markdown_inputs(repo_root: Optional[Path] = None) -> list[Path]:
    repo_root = REPO_ROOT if repo_root is None else repo_root
    roots = {
        "Project": repo_root / "wiki" / "project",
        "Configuration": repo_root / "wiki" / "cfg",
        "Presentations": repo_root / "wiki" / "presentations",
        "Source": repo_root / "wiki" / "src",
        "Tools": repo_root / "wiki" / "tools",
        "DevOps": repo_root / "wiki" / "devops",
        "Git Issues": repo_root / "wiki" / "issues",
    }
    paths = [repo_root / "wiki" / "README.md", repo_root / "AGENTS.md"]
    for root in roots.values():
        paths.extend(sorted((*root.rglob("*.md"), *root.rglob("*.html")), key=lambda item: item.as_posix().lower()))
    return [path.resolve() for path in paths]


def collect_pages() -> tuple[list[Page], list[str]]:
    pages: list[Page] = []
    warnings: list[str] = []
    outputs: dict[str, Path] = {}
    for path in markdown_inputs():
        title, warning = _title_and_warning(path)
        if warning:
            warnings.append(warning)
        page_id = _page_id(path)
        output_name = _rel(path) if path.suffix.lower() == ".html" else ("index.html" if page_id == "index" else f"{page_id}.html")
        if output_name.lower() in outputs:
            raise ValueError(f"duplicate generated output '{output_name}' for {_rel(outputs[output_name.lower()])} and {_rel(path)}")
        outputs[output_name.lower()] = path
        section, group, parts = _section_for(path)
        pages.append(Page(path, output_name, title, section, group, parts, _anchors(path)))
    return pages, warnings


def _matching_bkm(directory: Path) -> list[Path]:
    expected = f"bkm-{directory.name}.md".lower()
    return [path for path in directory.glob("*.md") if path.name.lower() == expected]


CANONICAL_LABELS = {
    "de10_lite": "DE10-Lite",
    "dv": "DV",
    "fpga": "FPGA",
    "rtl": "RTL",
    "mas": "MAS",
    "sw": "Software",
    "tb": "TB",
    "uart-cli": "UART CLI",
    "uart-gui": "UART GUI",
}


def _presentation_label(value: str) -> str:
    """Return a human-facing directory label without changing path identity."""
    return CANONICAL_LABELS.get(value.lower(), value.replace("_", " ").replace("-", " ").title())


def _introduction_for(group: str, directory: Path, is_root: bool) -> tuple[Optional[Path], Optional[str]]:
    if group in {"Project", "Presentations", "DevOps", "Git Issues"}:
        candidate = directory / "README.md"
        return (candidate.resolve(), None) if candidate.is_file() else (None, None)
    if group == "Source" and is_root:
        candidate = directory / "README.md"
        return (candidate.resolve(), None) if candidate.is_file() else (None, None)
    if group == "Tools" and is_root:
        candidate = directory / "BKM-tools.md"
        return (candidate.resolve(), None) if candidate.is_file() else (None, f"required Tools introduction is missing: {_rel(candidate)}")
    if group == "Source":
        candidate = directory / "README.md"
        if candidate.is_file():
            return candidate.resolve(), None
    matches = _matching_bkm(directory)
    if len(matches) > 1:
        return None, f"ambiguous directory introductions in {_rel(directory)}: {', '.join(_rel(path) for path in matches)}"
    return (matches[0].resolve(), None) if matches else (None, None)


def _fallback_page(group: str) -> Page:
    labels = {"Project": "Project Intro", "Source": "Source Intro", "DevOps": "DevOps Intro", "Git Issues": "Git Issues Intro"}
    title = labels[group]
    section = "Agents" if group in {"DevOps", "Git Issues"} else group
    return Page(None, f"{group.lower().replace(' ', '-')}-intro.html", title, section, group, (), virtual_body=f"<h1>{html.escape(title)}</h1>", is_introduction=True)


def build_trees(pages: list[Page]) -> tuple[dict[str, TreeNode], list[Page], list[str], list[str]]:
    by_source = {page.source: page for page in pages if page.source}
    trees: dict[str, TreeNode] = {}
    virtual: list[Page] = []
    warnings: list[str] = []
    errors: list[str] = []
    for group, root_path in APPROVED_ROOTS.items():
        root = TreeNode(group, group.lower().replace(" ", "-"))
        trees[group] = root
        intro_path, error = _introduction_for(group, root_path, True)
        if error:
            errors.append(error)
        if intro_path:
            root.introduction = by_source[intro_path]
            root.introduction.is_introduction = True
        elif group in {"Project", "Source", "DevOps", "Git Issues"}:
            root.introduction = _fallback_page(group)
            virtual.append(root.introduction)
            warnings.append(f"missing section introduction: {_rel(root_path / 'README.md')}; generated neutral {root.introduction.title}")
        for page in [item for item in pages if item.tree_group == group]:
            directory_parts = page.relative_parts[:-1]
            node = root
            current_dir = root_path
            for part in directory_parts:
                current_dir = current_dir / part
                node = node.children.setdefault(part.lower(), TreeNode(_presentation_label(part), part))
            if page is not root.introduction:
                node.pages.append(page)
        _assign_nested_introductions(root, root_path, group, by_source, warnings, errors)
    return trees, virtual, warnings, errors


def _assign_nested_introductions(node: TreeNode, directory: Path, group: str, by_source: dict[Optional[Path], Page], warnings: list[str], errors: list[str]) -> None:
    for child in node.children.values():
        child_dir = directory / child.key
        intro_path, error = _introduction_for(group, child_dir, False)
        if error:
            errors.append(error)
        if intro_path:
            intro = by_source.get(intro_path)
            if intro is None:
                errors.append(f"directory introduction is not a generated page: {_rel(intro_path)}")
            else:
                child.introduction = intro
                intro.is_introduction = True
                child.pages = [page for page in child.pages if page is not intro]
        else:
            warnings.append(f"directory has no introduction and remains non-clickable: {_rel(child_dir)}")
        _assign_nested_introductions(child, child_dir, group, by_source, warnings, errors)


def references(pages: Iterable[Page]) -> list[Reference]:
    found: list[Reference] = []
    for page in pages:
        if not page.source or page.source.suffix.lower() != ".md":
            continue
        fenced = False
        for number, line in enumerate(_read(page.source).splitlines(), 1):
            if line.lstrip().startswith("```") or line.lstrip().startswith("~~~"):
                fenced = not fenced
                continue
            if fenced:
                continue
            for match in LINK_PATTERN.finditer(line):
                target = match.group("target").strip().split(maxsplit=1)[0].strip("<>")
                found.append(Reference(page.source, match.group("label"), target, number, bool(match.group("image"))))
    return found


def _external(target: str) -> bool:
    return bool(urlsplit(target).scheme) or target.startswith(("mailto:", "tel:"))


def _target_path(source: Path, target: str) -> tuple[Path, str]:
    path_part, _, anchor = unquote(target).partition("#")
    if not path_part:
        return source, anchor
    candidate = (source.parent / path_part).resolve()
    if candidate.is_dir():
        candidate = candidate / "README.md"
    return candidate, anchor


def validate_references(pages: list[Page]) -> tuple[list[str], list[str], dict[Path, str]]:
    by_source = {page.source: page for page in pages if page.source}
    errors: list[str] = []
    warnings: list[str] = []
    assets: dict[Path, str] = {}
    for ref in references(pages):
        if _external(ref.target) or ref.target.startswith("#"):
            continue
        target, anchor = _target_path(ref.source, ref.target)
        if ref.image:
            if not ref.label.strip():
                warnings.append(f"image in {_rel(ref.source)}:{ref.line} has empty alternative text")
            if target.suffix.lower() not in ASSET_SUFFIXES:
                errors.append(f"unsupported image type in {_rel(ref.source)}:{ref.line}: '{ref.target}'")
            elif not target.is_file():
                errors.append(f"missing image in {_rel(ref.source)}:{ref.line}: '{ref.target}'")
            else:
                assets[target] = "assets/" + _rel(target)
            continue
        if target.suffix.lower() == ".md":
            target_page = by_source.get(target)
            if not target_page:
                errors.append(f"broken internal link in {_rel(ref.source)}:{ref.line}: '{ref.target}' is not public or does not exist")
            elif anchor and anchor not in target_page.anchors:
                errors.append(f"broken heading link in {_rel(ref.source)}:{ref.line}: '#{anchor}' was not found")
        elif not target.is_file():
            errors.append(f"broken file link in {_rel(ref.source)}:{ref.line}: '{ref.target}'")
    return errors, warnings, assets


def _rewrite_references(text: str, source: Path, page_by_source: dict[Path, Page], assets: dict[Path, str]) -> str:
    def replace(match: re.Match[str]) -> str:
        target_text = match.group("target").strip()
        target_url = target_text.split(maxsplit=1)[0].strip("<>")
        if _external(target_url) or target_url.startswith("#"):
            return match.group(0)
        target, anchor = _target_path(source, target_url)
        if match.group("image"):
            rewritten = assets.get(target, target_url)
        elif target in page_by_source:
            rewritten = page_by_source[target].output_name + (f"#{anchor}" if anchor else "")
        else:
            rewritten = target_url
        suffix = target_text[len(target_url):]
        prefix = "!" if match.group("image") else ""
        return f"{prefix}[{match.group('label')}]({rewritten}{suffix})"
    return LINK_PATTERN.sub(replace, text)


def render_markdown(page: Page, page_by_source: dict[Path, Page], assets: dict[Path, str]) -> str:
    if page.virtual_body is not None:
        return page.virtual_body
    assert page.source is not None
    source = _rewrite_references(_read(page.source), page.source, page_by_source, assets)
    try:
        converter = markdown.Markdown(extensions=MARKDOWN_EXTENSIONS, extension_configs={"toc": {"permalink": False}})
        # Public documentation is Markdown, not an arbitrary-HTML publishing
        # channel. Disabling raw HTML keeps rendering deterministic and prevents
        # template placeholders such as <issue> from becoming unsafe markup.
        converter.preprocessors.deregister("html_block")
        converter.inlinePatterns.deregister("html")
        body = converter.convert(source)
    except Exception as exc:
        raise ValueError(f"Markdown conversion failed for {_rel(page.source)}: {exc}") from exc
    body = re.sub(r'<pre><code class="language-mermaid">(.*?)</code></pre>', lambda m: '<pre class="mermaid">' + html.unescape(m.group(1)) + '</pre>', body, flags=re.DOTALL)
    body = re.sub(
        r'<p><img (?P<before>[^>]*?)title="(?P<title>[^"]+)"(?P<after>[^>]*)\s*/?></p>',
        lambda match: '<figure><img ' + match.group("before") + match.group("after") + '><figcaption>' + html.escape(match.group("title")) + '</figcaption></figure>',
        body,
    )
    body = re.sub(r"<li>\[ \]\s*", '<li class="task-list-item"><input type="checkbox" disabled> ', body)
    body = re.sub(r"<li>\[[xX]\]\s*", '<li class="task-list-item"><input type="checkbox" checked disabled> ', body)
    if page.source == (REPO_ROOT / "wiki" / "presentations" / "README.md").resolve():
        cards = []
        for title, discipline, description, filename, accent in PRESENTATION_SERIES:
            presentation_source = (REPO_ROOT / "wiki" / "presentations" / filename).resolve()
            slide_count = _presentation_slide_count(presentation_source)
            presentation_output = page_by_source[presentation_source].output_name
            cards.append(
                f'<a class="presentation-card presentation-card--{accent}" href="{presentation_output}">'
                f'<div class="presentation-card-meta"><span class="presentation-label">{html.escape(discipline)}</span>'
                f'<span>{slide_count} slides</span></div>'
                f'<h2>{html.escape(title)}</h2>'
                f'<p>{html.escape(description)}</p>'
                '</a>'
            )
        legacy_source = (REPO_ROOT / "wiki" / "presentations" / "frog-platform-poc.html").resolve()
        legacy_output = page_by_source[legacy_source].output_name
        body = body.replace(
            f"<p>{PRESENTATIONS_DIRECTIVE}</p>",
            '<section class="presentation-gallery" aria-label="F.R.O.G technical presentation series">'
            + "".join(cards)
            + '</section>'
            '<p class="presentation-legacy">Looking for the original proof of concept? '
            f'<a href="{legacy_output}">Open F.R.O.G — From Source to FPGA</a>.</p>',
        )
    return body


def execution_atlas_page() -> Page:
    body = (
        '<section class="atlas-page">'
        '<div class="atlas-page-heading">'
        '<h1>Execution Atlas</h1>'
        '<p>Explore the checked-in program, software platform, build flow, and RTL hierarchy. '
        'Select a stage, hover for technical context, or open any file to inspect its complete current source.</p>'
        '<button id="atlas-expand" class="atlas-view-button" type="button" '
        'aria-controls="atlas-viewer" aria-expanded="false">Expand view</button>'
        '</div>'
        '<div id="atlas-viewer" class="atlas-viewer" data-atlas-viewer role="region" '
        'aria-label="Interactive source-to-FPGA execution atlas">'
        '<div class="atlas-expanded-bar">'
        '<strong>Execution Atlas</strong>'
        '<button id="atlas-exit" class="atlas-view-button" type="button" hidden>Exit expanded view</button>'
        '</div>'
        f'<iframe class="execution-atlas-frame" src="{EXECUTION_ATLAS_OUTPUT}" '
        'title="Interactive FROG source-to-FPGA execution atlas"></iframe>'
        '</div>'
        '</section>'
    )
    return Page(None, EXECUTION_ATLAS_PAGE_OUTPUT, "Execution Atlas", "Execution Atlas", None, (), virtual_body=body)


def render_page(page: Page, pages: list[Page], trees: dict[str, TreeNode], assets: dict[Path, str]) -> str:
    page_by_source = {item.source: item for item in pages if item.source}
    if page.source and page.source.suffix.lower() == ".html":
        source_to_output = {source: item.output_name for source, item in page_by_source.items()}
        return render_html_source(page.source, page.output_name, source_to_output)
    return render_shell(page, pages, trees, render_markdown(page, page_by_source, assets))


def _contains(node: TreeNode, page: Page) -> bool:
    return node.introduction is page or page in node.pages or any(_contains(child, page) for child in node.children.values())


def _tree_html(node: TreeNode, active: Page, root: bool = False) -> str:
    items: list[str] = []
    for child in sorted(node.children.values(), key=lambda item: item.name.lower()):
        open_attr = " open" if _contains(child, active) else ""
        if child.introduction:
            active_class = " active" if child.introduction is active else ""
            label = f'<a class="tree-directory{active_class}" href="{child.introduction.output_name}">{html.escape(child.name)}</a>'
        else:
            label = f'<span class="tree-directory">{html.escape(child.name)}</span>'
        items.append(f'<li><details{open_attr}><summary>{label}</summary>{_tree_html(child, active)}</details></li>')
    for page in sorted(node.pages, key=lambda item: (item.relative_parts[-1].lower() if item.relative_parts else item.title.lower())):
        active_class = " active" if page is active else ""
        items.append(f'<li><a class="tree-page{active_class}" href="{page.output_name}">{html.escape(page.title)}</a></li>')
    css = "tree-root" if root else "tree-branch"
    return f'<ul class="{css}">' + "".join(items) + "</ul>"


def sidebar_html(page: Page, trees: dict[str, TreeNode]) -> str:
    if page.section in {"F.R.O.G Overview", "Execution Atlas", "Presentations"}:
        return ""
    if page.section == "Agents":
        groups = []
        for name in ("DevOps", "Git Issues"):
            root = trees[name]
            active = page.tree_group == name
            intro = root.introduction
            assert intro is not None
            groups.append(f'<li><details{" open" if active else ""}><summary><a class="tree-directory" href="{intro.output_name}">{html.escape(name)}</a></summary>{_tree_html(root, page)}</details></li>')
        return '<ul class="tree-root">' + "".join(groups) + "</ul>"
    group = page.tree_group or page.section
    root = trees[group]
    return _tree_html(root, page, True)


def _landing_for(name: str, pages: list[Page], trees: dict[str, TreeNode]) -> str:
    if name == "F.R.O.G Overview":
        return "index.html"
    if name == "Agents":
        return next(page.output_name for page in pages if page.source == (REPO_ROOT / "AGENTS.md").resolve())
    if name == "Execution Atlas":
        return EXECUTION_ATLAS_PAGE_OUTPUT
    intro = trees[name].introduction
    if not intro:
        raise ValueError(f"generated navigation has no landing page for {name}")
    return intro.output_name


def top_nav_html(page: Page, pages: list[Page], trees: dict[str, TreeNode]) -> str:
    links = []
    for name in TOP_NAV:
        if name == "GitHub":
            links.append(f'<a class="top-link external" href="{GITHUB_REPO_URL}">GitHub<span class="sr-only"> (external)</span></a>')
            continue
        active = page.section == name
        emphasis = " overview" if name == "F.R.O.G Overview" else ""
        links.append(f'<a class="top-link{emphasis}{" active" if active else ""}" href="{_landing_for(name, pages, trees)}">{html.escape(name)}</a>')
    return "".join(links)


def breadcrumbs_html(page: Page, pages: list[Page], trees: dict[str, TreeNode]) -> str:
    if page.section in {"F.R.O.G Overview", "Execution Atlas", "Presentations"}:
        return ""
    crumbs = [('<a href="index.html">F.R.O.G Overview</a>')]
    if page.section == "Agents":
        agents_href = _landing_for("Agents", pages, trees)
        crumbs.append("Agents" if page.tree_group is None else f'<a href="{agents_href}">Agents</a>')
    if page.section == "Project" and page.tree_group == "Configuration":
        project_href = _landing_for("Project", pages, trees)
        crumbs.append(f'<a href="{project_href}">Project</a>')
    if page.tree_group:
        root_intro = trees[page.tree_group].introduction
        if root_intro and root_intro is not page:
            crumbs.append(f'<a href="{root_intro.output_name}">{html.escape(page.tree_group)}</a>')
        else:
            crumbs.append(html.escape(page.tree_group))
        for part in page.relative_parts[:-1]:
            crumbs.append(html.escape(_presentation_label(part)))
    elif page.section != "Agents":
        crumbs.append(html.escape(page.section))
    is_nested_intro_duplicate = (
        page.is_introduction
        and len(page.relative_parts) > 1
        and page.title == _presentation_label(page.relative_parts[-2])
    )
    if ((page.tree_group and trees[page.tree_group].introduction is not page) or (not page.tree_group and page.section != "Agents")) and not is_nested_intro_duplicate:
        crumbs.append(html.escape(page.title))
    return '<nav class="breadcrumbs" aria-label="Breadcrumbs">' + '<span aria-hidden="true"> / </span>'.join(crumbs) + '</nav>'


def render_shell(page: Page, pages: list[Page], trees: dict[str, TreeNode], body: str) -> str:
    template = (TOOL_ROOT / "templates" / "page.html").read_text(encoding="utf-8")
    sidebar = sidebar_html(page, trees)
    sidebar_block = "" if not sidebar else f'<button class="sidebar-toggle" type="button" aria-expanded="false" aria-controls="sidebar">Contents</button><aside id="sidebar" aria-label="Section navigation">{sidebar}</aside>'
    return template.format(
        title=html.escape(page.title),
        top_nav=top_nav_html(page, pages, trees),
        sidebar=sidebar_block,
        layout_class=(" with-sidebar" if sidebar else "") + (
            " presentations-layout" if page.section == "Presentations" else ""
        ),
        shell_class=" presentations-shell" if page.section == "Presentations" else "",
        breadcrumbs=breadcrumbs_html(page, pages, trees),
        article_class=(
            " atlas-article" if page.section == "Execution Atlas"
            else " presentations-article" if page.section == "Presentations"
            else ""
        ),
        body=body,
    )


def validate_inputs() -> list[str]:
    errors = []
    for path in REQUIRED_INPUTS:
        if not path.exists():
            errors.append(f"missing required input: {_rel(path)}")
    for path in (
        TOOL_ROOT / "templates" / "page.html",
        EXECUTION_ATLAS_TEMPLATE,
        TOOL_ROOT / "assets" / "style.css",
        TOOL_ROOT / "assets" / "site.js",
    ):
        if not path.is_file():
            errors.append(f"missing required generator asset: {_rel(path)}")
    return errors


def _assert_output_location(output: Path) -> None:
    resolved = output.resolve()
    workdir = (REPO_ROOT / "workdir").resolve()
    if resolved != workdir and workdir not in resolved.parents:
        raise ValueError(f"output must be under ignored workdir/: {resolved}")


def _make_writable_and_retry(function, path, _exc_info) -> None:
    os.chmod(path, stat.S_IWRITE)
    function(path)


def _replace_output(output: Path) -> None:
    if output.exists():
        shutil.rmtree(output, onerror=_make_writable_and_retry)
    output.mkdir(parents=True)


def _copy_assets(output: Path, assets: dict[Path, str]) -> None:
    shutil.copy2(TOOL_ROOT / "assets" / "style.css", output / "style.css")
    shutil.copy2(TOOL_ROOT / "assets" / "site.js", output / "site.js")
    for source, relative in assets.items():
        destination = output / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)


def compatibility_redirect_html(target: str) -> str:
    """Return a content-free compatibility redirect to a canonical route."""
    escaped = html.escape(target, quote=True)
    return f"""<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <meta name="robots" content="noindex">
    <link rel="canonical" href="{escaped}">
    <meta http-equiv="refresh" content="0; url={escaped}">
    <title>F.R.O.G documentation moved</title>
  </head>
  <body>
    <p>This compatibility URL has moved to <a href="{escaped}">F.R.O.G Overview</a>.</p>
  </body>
</html>
"""


class _GeneratedReferenceParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.targets: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, Optional[str]]]) -> None:
        attribute = "href" if tag in {"a", "link"} else "src" if tag in {"img", "script", "iframe"} else None
        if attribute:
            value = dict(attrs).get(attribute)
            if value:
                self.targets.append(value)


def validate_generated_site(output: Path) -> list[str]:
    """Verify every local navigation/asset reference resolves in the artifact."""
    errors: list[str] = []
    for page in sorted(output.rglob("*.html")):
        parser = _GeneratedReferenceParser()
        parser.feed(page.read_text(encoding="utf-8"))
        for target in parser.targets:
            if _external(target) or target.startswith("#"):
                continue
            path_part = unquote(target.partition("#")[0])
            if path_part and not (page.parent / path_part).resolve().is_file():
                errors.append(f"generated reference in {page.relative_to(output).as_posix()} points to missing '{path_part}'")
    return errors


def build_site(output: Path, dry_run: bool) -> dict:
    errors = validate_inputs()
    warnings: list[str] = []
    pages: list[Page] = []
    trees: dict[str, TreeNode] = {}
    assets: dict[Path, str] = {}
    execution_atlas_html = ""
    execution_atlas_sources: list[str] = []
    if not errors:
        try:
            execution_atlas_html, execution_atlas_sources = render_execution_atlas(
                REPO_ROOT, EXECUTION_ATLAS_TEMPLATE
            )
            pages, title_warnings = collect_pages()
            pages.append(execution_atlas_page())
            warnings.extend(title_warnings)
            trees, virtual, tree_warnings, tree_errors = build_trees(pages)
            pages.extend(virtual)
            warnings.extend(tree_warnings)
            errors.extend(tree_errors)
            ref_errors, ref_warnings, assets = validate_references([page for page in pages if page.source])
            errors.extend(ref_errors)
            warnings.extend(ref_warnings)
            source_to_output = {page.source: page.output_name for page in pages if page.source}
            html_errors, html_assets = validate_html_sources(REPO_ROOT, source_to_output)
            errors.extend(html_errors)
            assets.update(html_assets)
            if not errors:
                for page in pages:
                    render_page(page, pages, trees, assets)
                    top_nav_html(page, pages, trees)
        except (KeyError, ValueError, OSError) as exc:
            errors.append(str(exc))
    report = {
        "ok": not errors,
        "input_roots": [_rel(path) for path in REQUIRED_INPUTS],
        "excluded_inputs": ["README.md", ".agents/skills/**/SKILL.md"],
        "output": str(output.resolve().relative_to(REPO_ROOT.resolve())).replace("\\", "/") if output.resolve() == REPO_ROOT.resolve() or REPO_ROOT.resolve() in output.resolve().parents else str(output.resolve()),
        "page_url": GITHUB_PAGES_URL,
        "pages": [{"source": _rel(page.source) if page.source else None, "output": page.output_name, "title": page.title, "section": page.section} for page in pages],
        "assets": sorted(assets.values()),
        "generated_assets": [EXECUTION_ATLAS_OUTPUT] if execution_atlas_html else [],
        "execution_atlas_sources": execution_atlas_sources,
        "compatibility_routes": [
            {"output": output_name, "target": target}
            for output_name, target in COMPATIBILITY_ROUTES.items()
        ],
        "warnings": warnings,
        "errors": errors,
        "dry_run": dry_run,
    }
    if errors or dry_run:
        return report
    _assert_output_location(output)
    _replace_output(output)
    _copy_assets(output, assets)
    for page in pages:
        destination = output / page.output_name
        if destination.exists():
            raise ValueError(f"duplicate generated output path: {page.output_name}")
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(render_page(page, pages, trees, assets), encoding="utf-8")
    for output_name, target in COMPATIBILITY_ROUTES.items():
        (output / output_name).write_text(compatibility_redirect_html(target), encoding="utf-8")
    (output / EXECUTION_ATLAS_OUTPUT).write_text(execution_atlas_html, encoding="utf-8")
    (output / ".nojekyll").write_text("", encoding="utf-8")
    generated_errors = validate_generated_site(output)
    if generated_errors:
        report["errors"].extend(generated_errors)
        report["ok"] = False
    return report


def render_report(report: dict) -> str:
    state = "PLANNED" if report["dry_run"] and report["ok"] else (
        "PASS" if report["ok"] else "FAIL"
    )
    outcome = {
        "PASS": "completed successfully",
        "FAIL": "failed",
        "PLANNED": "planned only; nothing was written",
    }[state]
    next_action = {
        "PASS": "Open the generated site or continue with the next workflow step.",
        "FAIL": "Correct the reported errors, then rerun this target.",
        "PLANNED": "Run again without -dry_run to generate the site.",
    }[state]
    artifact = (
        report["output"]
        if not report["dry_run"] and report["ok"] else "NOT_APPLICABLE"
    )
    summary = [
        f"FROG wiki generation: {outcome}",
        f"RESULT: {state}",
        "TARGET: wiki_generation",
        "HARDWARE: NOT_APPLICABLE (no board access for this action)",
        f"ARTIFACT: {artifact}",
        f"NEXT: {next_action}",
        "DETAILS: NOT_APPLICABLE",
    ]
    lines = [
        "FROG wiki generation",
        f"output: {report['output']}",
        f"page_url: {report['page_url']}",
        f"pages: {len(report['pages'])}",
        f"assets: {len(report['assets'])}",
        f"generated assets: {len(report['generated_assets'])}",
    ]
    if report["dry_run"]:
        lines.append("dry-run: no files written")
    lines.extend(f"WARNING: {warning}" for warning in report["warnings"])
    lines.extend(f"ERROR: {error}" for error in report["errors"])
    return "\n".join(summary + ["", "Technical details:"] + lines)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="wiki_generation", description="Generate the F.R.O.G static site from approved Markdown and HTML sources.")
    parser.add_argument("-output", "--output", default=str(DEFAULT_OUTPUT), help="Output directory under workdir/ (default: workdir/wiki_site).")
    parser.add_argument("-json", "--json", action="store_true", dest="as_json", help="Emit machine-readable JSON.")
    parser.add_argument("-dry_run", "--dry-run", action="store_true", dest="dry_run", help="Validate and report without writing output.")
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    args = _parser().parse_args(argv)
    try:
        _assert_output_location(Path(args.output))
        report = build_site(Path(args.output), args.dry_run)
    except Exception as exc:  # pragma: no cover - final CLI guard
        report = {"ok": False, "input_roots": [], "excluded_inputs": [], "output": args.output, "page_url": GITHUB_PAGES_URL, "pages": [], "assets": [], "generated_assets": [], "execution_atlas_sources": [], "compatibility_routes": [], "warnings": [], "errors": [str(exc)], "dry_run": args.dry_run}
    print(json.dumps(report, indent=2) if args.as_json else render_report(report))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
