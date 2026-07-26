#!/usr/bin/env python3
"""Generate a static HTML site from the checked-in FROG wiki tree."""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import shutil
import stat
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional
from urllib.parse import unquote, urlsplit

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUTPUT = REPO_ROOT / "workdir" / "wiki_site"
GITHUB_PAGES_URL = "https://amichai-bd.github.io/frog-bui/"
GITHUB_REPO_URL = "https://github.com/amichai-bd/frog-bui"

NAV_ROOTS = [
    ("DevOps", REPO_ROOT / "wiki" / "devops"),
    ("Issues", REPO_ROOT / "wiki" / "issues"),
    ("Project", REPO_ROOT / "wiki" / "project"),
    ("Src", REPO_ROOT / "wiki" / "src"),
    ("Tools", REPO_ROOT / "wiki" / "tools"),
]

REQUIRED_INPUTS = [
    REPO_ROOT / "README.md",
    REPO_ROOT / "wiki",
    REPO_ROOT / ".agents" / "skills",
    REPO_ROOT / "AGENTS.md",
]


@dataclass(frozen=True)
class Page:
    source: Path
    output_name: str
    title: str
    section: str
    anchors: frozenset[str]
    nav_visible: bool = True


@dataclass
class NavNode:
    name: str
    path: str
    page: Optional[Page] = None
    children: dict[str, "NavNode"] = field(default_factory=dict)


@dataclass(frozen=True)
class Link:
    source: Path
    label: str
    target: str
    line: int


def _rel(path: Path) -> str:
    return path.resolve().relative_to(REPO_ROOT).as_posix()


def _page_id(path: Path) -> str:
    rel = _rel(path.with_suffix(""))
    return re.sub(r"[^A-Za-z0-9]+", "-", rel).strip("-").lower()


def _slug(text: str) -> str:
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"`([^`]+)`", r"\1", text)
    text = re.sub(r"[^\w\s-]", "", text, flags=re.UNICODE)
    text = re.sub(r"\s+", "-", text.strip().lower())
    return text


def _title_for(path: Path) -> str:
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    if path.name == "SKILL.md":
        return path.parent.name
    return path.stem.replace("-", " ").replace("_", " ").title()


def _anchors_for(path: Path) -> frozenset[str]:
    anchors = set()
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        heading = re.match(r"^(#{1,6})\s+(.*)$", line)
        if heading:
            anchor = _slug(heading.group(2))
            if anchor:
                anchors.add(anchor)
    return frozenset(anchors)


def _section_for(path: Path) -> str:
    if path == (REPO_ROOT / "README.md").resolve():
        return "Home"
    if path == (REPO_ROOT / "AGENTS.md").resolve():
        return "Agents"
    for name, root in NAV_ROOTS:
        try:
            path.relative_to(root.resolve())
            return name
        except ValueError:
            continue
    return "Other"


def _section_root_for(page: Page) -> Optional[Path]:
    for name, root in NAV_ROOTS:
        if name == page.section:
            return root.resolve()
    return None


def _markdown_inputs() -> list[Path]:
    markdown = [REPO_ROOT / "README.md", REPO_ROOT / "AGENTS.md"]
    markdown.extend(sorted((REPO_ROOT / "wiki").rglob("*.md")))
    markdown.extend(sorted((REPO_ROOT / ".agents" / "skills").rglob("SKILL.md")))
    return [path.resolve() for path in markdown]


def collect_pages() -> list[Page]:
    pages = []
    seen: dict[str, Path] = {}
    for path in _markdown_inputs():
        page_id = _page_id(path)
        if page_id in seen:
            raise ValueError(
                "duplicate page id "
                f"'{page_id}' for {_rel(seen[page_id])} and {_rel(path)}"
            )
        seen[page_id] = path
        pages.append(
            Page(
                source=path,
                output_name=f"{page_id}.html",
                title=_title_for(path),
                section=_section_for(path),
                anchors=_anchors_for(path),
                nav_visible=_is_nav_visible(path),
            )
        )
    return pages


def _is_nav_visible(path: Path) -> bool:
    if path == (REPO_ROOT / "README.md").resolve():
        return False
    if path == (REPO_ROOT / "AGENTS.md").resolve():
        return True
    try:
        path.relative_to((REPO_ROOT / "wiki").resolve())
        return True
    except ValueError:
        return False


def collect_markdown_links(pages: list[Page]) -> list[Link]:
    links: list[Link] = []
    for page in pages:
        fenced = False
        for line_no, line in enumerate(page.source.read_text(encoding="utf-8-sig").splitlines(), 1):
            if line.startswith("```"):
                fenced = not fenced
                continue
            if fenced:
                continue
            for match in re.finditer(r"(?<!!)\[([^\]]+)\]\(([^)]+)\)", line):
                links.append(Link(page.source, match.group(1), match.group(2).strip(), line_no))
    return links


def _is_external(target: str) -> bool:
    parsed = urlsplit(target)
    return bool(parsed.scheme) or target.startswith("mailto:")


def _resolve_target_path(source: Path, target: str) -> tuple[Optional[Path], str]:
    path_part, _, anchor = target.partition("#")
    path_part = unquote(path_part)
    if not path_part:
        return source, anchor

    candidate = (source.parent / path_part).resolve()
    if candidate.is_dir():
        candidate = candidate / "README.md"
    return candidate, anchor


def validate_links(pages: list[Page]) -> list[str]:
    page_by_source = {page.source: page for page in pages}
    repo_files = {path.resolve() for path in REPO_ROOT.rglob("*") if path.is_file()}
    errors = []
    for link in collect_markdown_links(pages):
        if _is_external(link.target):
            continue
        path_part = link.target.partition("#")[0]
        if path_part.startswith("/"):
            errors.append(
                f"broken link in {_rel(link.source)}:{link.line}: "
                f"absolute repo/web link '{link.target}' is not portable"
            )
            continue

        target_path, anchor = _resolve_target_path(link.source, link.target)
        if target_path is None:
            continue
        if target_path.suffix.lower() == ".md":
            target_page = page_by_source.get(target_path)
            if target_page is None:
                errors.append(
                    f"broken markdown link in {_rel(link.source)}:{link.line}: "
                    f"'{link.target}' does not resolve to a generated page"
                )
                continue
            if anchor and anchor not in target_page.anchors:
                errors.append(
                    f"broken heading link in {_rel(link.source)}:{link.line}: "
                    f"'{link.target}' anchor '#{anchor}' was not found"
                )
            continue

        if target_path not in repo_files:
            errors.append(
                f"broken file link in {_rel(link.source)}:{link.line}: "
                f"'{link.target}' does not exist"
            )
    return errors


def _resolve_href(target: str, page_by_source: dict[Path, Page], source: Path) -> str:
    if _is_external(target) or target.startswith("#"):
        return target

    target_path, anchor = _resolve_target_path(source, target)
    if target_path and target_path.suffix.lower() == ".md" and target_path in page_by_source:
        href = page_by_source[target_path].output_name
        return href + (f"#{anchor}" if anchor else "")
    return target


def _inline(text: str, page_by_source: dict[Path, Page], source: Path) -> str:
    escaped = html.escape(text)
    escaped = re.sub(r"`([^`]+)`", r"<code>\1</code>", escaped)

    def repl(match: re.Match[str]) -> str:
        label = match.group(1)
        target = html.unescape(match.group(2))
        href = _resolve_href(target, page_by_source, source)
        return f'<a href="{html.escape(href, quote=True)}">{label}</a>'

    return re.sub(r"(?<!!)\[([^\]]+)\]\(([^)]+)\)", repl, escaped)


def _table_html(rows: list[list[str]], source: Path, page_by_source: dict[Path, Page]) -> str:
    if not rows:
        return ""
    header = rows[0]
    body = rows[1:]
    head = "".join(f"<th>{_inline(cell, page_by_source, source)}</th>" for cell in header)
    body_rows = []
    for row in body:
        cells = "".join(f"<td>{_inline(cell, page_by_source, source)}</td>" for cell in row)
        body_rows.append(f"<tr>{cells}</tr>")
    return "<table><thead><tr>" + head + "</tr></thead><tbody>" + "".join(body_rows) + "</tbody></table>"


def render_markdown(path: Path, page_by_source: dict[Path, Page]) -> str:
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    out: list[str] = []
    in_code = False
    in_ul = False
    in_ol = False
    para: list[str] = []
    table_rows: list[list[str]] = []

    def flush_para() -> None:
        nonlocal para
        if para:
            out.append("<p>" + _inline(" ".join(para), page_by_source, path) + "</p>")
            para = []

    def close_lists() -> None:
        nonlocal in_ul, in_ol
        if in_ul:
            out.append("</ul>")
            in_ul = False
        if in_ol:
            out.append("</ol>")
            in_ol = False

    def flush_table() -> None:
        nonlocal table_rows
        if table_rows:
            out.append(_table_html(table_rows, path, page_by_source))
            table_rows = []

    for line in lines:
        if line.startswith("```"):
            flush_para()
            flush_table()
            close_lists()
            if in_code:
                out.append("</code></pre>")
                in_code = False
            else:
                out.append("<pre><code>")
                in_code = True
            continue

        if in_code:
            out.append(html.escape(line) + "\n")
            continue

        if not line.strip():
            flush_para()
            flush_table()
            close_lists()
            continue

        table_line = line.startswith("|") and line.endswith("|")
        if table_line:
            flush_para()
            close_lists()
            cells = [c.strip() for c in line.strip("|").split("|")]
            if not all(set(c) <= {"-", ":"} for c in cells):
                table_rows.append(cells)
            continue
        flush_table()

        heading = re.match(r"^(#{1,6})\s+(.*)$", line)
        if heading:
            flush_para()
            close_lists()
            level = len(heading.group(1))
            text = heading.group(2).strip()
            anchor = _slug(text)
            out.append(
                f'<h{level} id="{html.escape(anchor, quote=True)}">'
                f"{_inline(text, page_by_source, path)}</h{level}>"
            )
            continue

        bullet = re.match(r"^\s*[-*]\s+(.*)$", line)
        if bullet:
            flush_para()
            if not in_ul:
                close_lists()
                out.append("<ul>")
                in_ul = True
            out.append("<li>" + _inline(bullet.group(1), page_by_source, path) + "</li>")
            continue

        numbered = re.match(r"^\s*\d+\.\s+(.*)$", line)
        if numbered:
            flush_para()
            if not in_ol:
                close_lists()
                out.append("<ol>")
                in_ol = True
            out.append("<li>" + _inline(numbered.group(1), page_by_source, path) + "</li>")
            continue

        para.append(line.strip())

    flush_para()
    flush_table()
    close_lists()
    if in_code:
        out.append("</code></pre>")
    return "\n".join(out)


def _display_path(page: Page) -> str:
    if page.source == (REPO_ROOT / "README.md").resolve():
        return "README.md"
    if page.source == (REPO_ROOT / "AGENTS.md").resolve():
        return "AGENTS.md"
    return _rel(page.source)


def build_nav_tree(pages: list[Page]) -> NavNode:
    root = NavNode("FROG Wiki", "")
    for name, root_path in NAV_ROOTS:
        root.children.setdefault(name, NavNode(name, root_path.relative_to(REPO_ROOT).as_posix()))

    for page in pages:
        if not page.nav_visible:
            continue

        section = root.children.setdefault(page.section, NavNode(page.section, page.section))
        section_root = _section_root_for(page)
        if section_root is not None:
            rel_parts = page.source.relative_to(section_root).parts
        else:
            rel_parts = page.source.relative_to(REPO_ROOT).parts
            if rel_parts[0] == "wiki":
                rel_parts = rel_parts[1:]
        node = section
        for part in rel_parts[:-1]:
            key = part.replace("_", " ")
            node = node.children.setdefault(key, NavNode(key, "/".join(rel_parts)))
        leaf_name = page.title
        node.children[leaf_name] = NavNode(leaf_name, _display_path(page), page)
    return root


def render_nav_node(node: NavNode, active: Page, depth: int = 0) -> str:
    children = sorted(node.children.values(), key=lambda child: (child.page is not None, child.name.lower()))
    if node.page:
        active_class = " active" if node.page == active else ""
        return (
            f'<li class="depth-{depth}"><a class="nav-page{active_class}" '
            f'href="{node.page.output_name}"><span>{html.escape(node.name)}</span>'
            f"<small>{html.escape(_display_path(node.page))}</small></a></li>"
        )

    rendered_children = "".join(render_nav_node(child, active, depth + 1) for child in children)
    if depth == 0:
        return f'<ul class="nav-tree">{rendered_children}</ul>'
    open_attr = " open" if _node_contains_page(node, active) else ""
    return (
        f'<li class="depth-{depth}"><details{open_attr}><summary>{html.escape(node.name)}</summary>'
        f"<ul>{rendered_children}</ul></details></li>"
    )


def _node_contains_page(node: NavNode, page: Page) -> bool:
    if node.page == page:
        return True
    return any(_node_contains_page(child, page) for child in node.children.values())


def first_page_for_section(pages: list[Page], section: str) -> Optional[Page]:
    for page in pages:
        if page.nav_visible and page.section == section:
            return page
    return None


def render_shell(page: Page, pages: list[Page], body: str) -> str:
    active_section = page.section if page.section != "Home" else "Project"
    visible_pages = [item for item in pages if item.nav_visible]
    tree = build_nav_tree([item for item in visible_pages if item.section == active_section])
    section_node = tree.children.get(active_section)
    nav = render_nav_node(section_node, page) if section_node else '<ul class="nav-tree"></ul>'
    landing = next(item for item in pages if item.source == (REPO_ROOT / "README.md").resolve())
    agents = next(item for item in pages if item.source == (REPO_ROOT / "AGENTS.md").resolve())
    first_page_by_section = {
        name: first_page_for_section(pages, name)
        for name, _ in NAV_ROOTS
    }
    top_link_items = [
        ("Human README", "index.html", page.source == landing.source),
        ("Agent README", agents.output_name, page.source == agents.source),
    ]
    top_link_items.extend(
        (name, first_page.output_name, page.section == name)
        for name, first_page in first_page_by_section.items()
        if first_page is not None
    )
    top_links = "\n".join(
        f'<a class="{"active" if is_active else ""}" href="{href}">{html.escape(label)}</a>'
        for label, href, is_active in top_link_items
    )
    source = _display_path(page)
    return f"""<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>{html.escape(page.title)} - frog-bui</title>
    <link rel="stylesheet" href="style.css">
    <script src="site.js" defer></script>
  </head>
  <body>
    <header>
      <a class="brand" href="index.html">frog-bui wiki</a>
      <nav aria-label="Top sections">{top_links}</nav>
      <div class="actions">
        <button id="theme-toggle" type="button" aria-label="Toggle dark mode">Dark</button>
        <a class="github-link" href="{GITHUB_REPO_URL}">GitHub</a>
      </div>
    </header>
    <main>
      <aside aria-label="Wiki navigation">{nav}</aside>
      <article>
        <p class="source">{html.escape(source)}</p>
        {body}
      </article>
    </main>
  </body>
</html>
"""


def stylesheet() -> str:
    return """:root {
  color-scheme: light;
  --bg: #f6f7f9;
  --panel: #ffffff;
  --panel-soft: #eef1f4;
  --text: #20242b;
  --muted: #5f6b78;
  --border: #d7dde4;
  --accent: #1f6f5b;
  --accent-soft: #dcebe5;
  --link: #245e9d;
  --code: #eef2f3;
}
html[data-theme="dark"] {
  color-scheme: dark;
  --bg: #151719;
  --panel: #1e2226;
  --panel-soft: #252b30;
  --text: #e8edf2;
  --muted: #a6b0ba;
  --border: #394149;
  --accent: #60c49f;
  --accent-soft: #244538;
  --link: #8fbff4;
  --code: #2b3137;
}
body {
  margin: 0;
  color: var(--text);
  background: var(--bg);
  font-family: Arial, Helvetica, sans-serif;
}
header {
  position: sticky;
  top: 0;
  z-index: 1;
  display: flex;
  gap: 24px;
  align-items: center;
  min-height: 56px;
  padding: 0 24px;
  background: var(--panel);
  border-bottom: 1px solid var(--border);
}
.brand {
  color: var(--accent);
  font-weight: 700;
  text-decoration: none;
  white-space: nowrap;
}
header nav {
  display: flex;
  gap: 12px;
  overflow-x: auto;
  color: var(--muted);
  font-size: 13px;
  flex: 1;
}
header nav a {
  color: var(--muted);
  text-decoration: none;
  padding: 8px 9px;
  border-radius: 6px;
}
header nav a.active,
header nav a:hover {
  color: var(--text);
  background: var(--panel-soft);
}
.actions {
  display: flex;
  align-items: center;
  gap: 8px;
}
.actions button,
.github-link {
  border: 1px solid var(--border);
  border-radius: 6px;
  background: var(--panel-soft);
  color: var(--text);
  cursor: pointer;
  font: inherit;
  font-size: 13px;
  padding: 7px 10px;
  text-decoration: none;
}
main {
  display: grid;
  grid-template-columns: minmax(260px, 360px) minmax(0, 1fr);
  min-height: calc(100vh - 57px);
}
aside {
  padding: 14px;
  border-right: 1px solid var(--border);
  background: var(--panel-soft);
  overflow: auto;
}
.nav-tree,
.nav-tree ul {
  margin: 0;
  padding: 0;
  list-style: none;
}
.nav-tree details > ul {
  margin: 2px 0 6px 13px;
  padding-left: 12px;
  border-left: 1px solid var(--border);
}
.nav-tree li {
  margin: 2px 0;
}
summary {
  cursor: pointer;
  padding: 6px 8px;
  color: var(--text);
  font-weight: 700;
  border-radius: 6px;
}
summary:hover {
  background: var(--accent-soft);
}
.nav-page {
  display: block;
  padding: 7px 9px;
  border-radius: 6px;
  color: var(--text);
  text-decoration: none;
}
.nav-page.active,
.nav-page:hover {
  background: var(--accent-soft);
}
.nav-page small {
  display: block;
  margin-top: 2px;
  color: var(--muted);
  font-size: 11px;
}
article {
  max-width: 1040px;
  padding: 32px;
  background: var(--panel);
}
.source {
  color: var(--muted);
  font-size: 13px;
}
h1,
h2,
h3 {
  color: var(--text);
}
a {
  color: var(--link);
}
p,
li {
  line-height: 1.58;
}
code,
pre {
  background: var(--code);
  border-radius: 4px;
}
code {
  padding: 2px 4px;
}
pre {
  overflow: auto;
  padding: 14px;
}
table {
  width: 100%;
  border-collapse: collapse;
  margin: 16px 0;
  font-size: 14px;
}
th,
td {
  border: 1px solid var(--border);
  padding: 8px;
  vertical-align: top;
}
th {
  background: var(--panel-soft);
  text-align: left;
}
@media (max-width: 780px) {
  header {
    align-items: flex-start;
    flex-wrap: wrap;
    padding: 10px 16px;
  }
  .actions {
    width: 100%;
  }
  main {
    display: block;
  }
  aside {
    max-height: 300px;
    border-right: 0;
    border-bottom: 1px solid var(--border);
  }
  article {
    padding: 22px;
  }
}
"""


def script() -> str:
    return """(() => {
  const root = document.documentElement;
  const button = document.getElementById("theme-toggle");
  const saved = localStorage.getItem("frog-theme");
  const prefersDark = window.matchMedia("(prefers-color-scheme: dark)").matches;
  const initial = saved || (prefersDark ? "dark" : "light");

  function setTheme(theme) {
    root.dataset.theme = theme;
    if (button) button.textContent = theme === "dark" ? "Light" : "Dark";
    localStorage.setItem("frog-theme", theme);
  }

  setTheme(initial);
  if (button) {
    button.addEventListener("click", () => {
      setTheme(root.dataset.theme === "dark" ? "light" : "dark");
    });
  }
})();
"""


def validate_inputs() -> list[str]:
    errors = []
    for path in REQUIRED_INPUTS:
        if not path.exists():
            errors.append(f"missing input: {_rel(path)}")
    return errors


def _assert_output_location(output: Path) -> None:
    resolved = output.resolve()
    workdir = (REPO_ROOT / "workdir").resolve()
    if not (resolved == workdir or workdir in resolved.parents):
        raise ValueError(f"output must be under ignored workdir/: {_rel(resolved)}")


def _make_writable_and_retry(function, path, _exc_info) -> None:
    os.chmod(path, stat.S_IWRITE)
    function(path)


def _replace_output_dir(output: Path) -> None:
    if output.exists():
        shutil.rmtree(output, onerror=_make_writable_and_retry)
    output.mkdir(parents=True)


def build_site(output: Path, dry_run: bool) -> dict:
    errors = validate_inputs()
    pages: list[Page] = []
    if not errors:
        try:
            pages = collect_pages()
            errors.extend(validate_links(pages))
        except ValueError as exc:
            errors.append(str(exc))

    report = {
        "ok": not errors,
        "input_roots": [_rel(path) for path in REQUIRED_INPUTS],
        "output": _rel(output.resolve()),
        "page_url": GITHUB_PAGES_URL,
        "pages": [
            {
                "source": _display_path(page),
                "output": page.output_name,
                "title": page.title,
                "section": page.section,
            }
            for page in pages
        ],
        "errors": errors,
        "dry_run": dry_run,
    }
    if errors or dry_run:
        return report

    _assert_output_location(output)
    _replace_output_dir(output)

    page_by_source = {page.source: page for page in pages}
    landing = next(page for page in pages if page.source == (REPO_ROOT / "README.md").resolve())
    (output / "index.html").write_text(
        render_shell(landing, pages, render_markdown(landing.source, page_by_source)),
        encoding="utf-8",
    )
    for page in pages:
        if page.source == landing.source:
            continue
        body = render_markdown(page.source, page_by_source)
        (output / page.output_name).write_text(
            render_shell(page, pages, body),
            encoding="utf-8",
        )
    (output / "style.css").write_text(stylesheet(), encoding="utf-8")
    (output / "site.js").write_text(script(), encoding="utf-8")
    (output / ".nojekyll").write_text("", encoding="utf-8")
    return report


def render_report(report: dict) -> str:
    lines = ["FROG wiki generation"]
    lines.append(f"output: {report['output']}")
    lines.append(f"page_url: {report['page_url']}")
    lines.append(f"pages: {len(report['pages'])}")
    if report["dry_run"]:
        lines.append("dry-run: no files written")
    for error in report["errors"]:
        lines.append(f"ERROR: {error}")
    lines.append("RESULT: " + ("pass" if report["ok"] else "FAIL"))
    return "\n".join(lines)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="wiki_generation",
        description="Generate the FROG static wiki site from checked-in Markdown.",
    )
    parser.add_argument("-output", "--output", default=str(DEFAULT_OUTPUT),
                        help="Output directory (default: workdir/wiki_site).")
    parser.add_argument("-json", "--json", action="store_true", dest="as_json",
                        help="Emit machine-readable JSON.")
    parser.add_argument("-dry_run", "--dry-run", action="store_true",
                        dest="dry_run",
                        help="Validate inputs and report planned pages without writing.")
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    try:
        report = build_site(Path(args.output), args.dry_run)
    except Exception as exc:  # pragma: no cover - last-resort CLI guard
        report = {
            "ok": False,
            "input_roots": [_rel(path) for path in REQUIRED_INPUTS],
            "output": args.output,
            "page_url": GITHUB_PAGES_URL,
            "pages": [],
            "errors": [str(exc)],
            "dry_run": args.dry_run,
        }
    if args.as_json:
        print(json.dumps(report, indent=2))
    else:
        print(render_report(report))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
