#!/usr/bin/env python3
"""Generate a small static HTML site from the checked-in FROG wiki tree."""

from __future__ import annotations

import argparse
import html
import json
import re
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUTPUT = REPO_ROOT / "workdir" / "wiki_site"

NAV_ROOTS = [
    ("Project", REPO_ROOT / "wiki" / "project"),
    ("Issues", REPO_ROOT / "wiki" / "issues"),
    ("RTL", REPO_ROOT / "wiki" / "src" / "rtl"),
    ("DV", REPO_ROOT / "wiki" / "src" / "dv"),
    ("SW", REPO_ROOT / "wiki" / "src" / "sw"),
    ("FPGA", REPO_ROOT / "wiki" / "src" / "fpga"),
    ("DevOps", REPO_ROOT / "wiki" / "devops"),
    ("Tools", REPO_ROOT / "wiki" / "tools"),
    ("Skills", REPO_ROOT / ".agents" / "skills"),
]

REQUIRED_INPUTS = [
    REPO_ROOT / "wiki",
    REPO_ROOT / ".agents" / "skills",
    REPO_ROOT / "AGENTS.md",
]


@dataclass(frozen=True)
class Page:
    source: Path
    output_name: str
    title: str


def _rel(path: Path) -> str:
    return path.relative_to(REPO_ROOT).as_posix()


def _page_id(path: Path) -> str:
    rel = _rel(path.with_suffix(""))
    return re.sub(r"[^A-Za-z0-9]+", "-", rel).strip("-").lower()


def _title_for(path: Path) -> str:
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    if path.name == "SKILL.md":
        return path.parent.name
    return path.stem.replace("-", " ").replace("_", " ").title()


def collect_pages() -> list[Page]:
    markdown = [REPO_ROOT / "AGENTS.md"]
    markdown.extend(sorted((REPO_ROOT / "wiki").rglob("*.md")))
    markdown.extend(sorted((REPO_ROOT / ".agents" / "skills").rglob("SKILL.md")))

    pages = []
    seen: dict[str, Path] = {}
    for path in markdown:
        page_id = _page_id(path)
        if page_id in seen:
            raise ValueError(
                "duplicate page id "
                f"'{page_id}' for {_rel(seen[page_id])} and {_rel(path)}"
            )
        seen[page_id] = path
        pages.append(Page(path.resolve(), f"{page_id}.html", _title_for(path)))
    return pages


def _resolve_href(target: str, page_by_source: dict[Path, Page], source: Path) -> str:
    if re.match(r"^[a-z]+:", target) or target.startswith("#"):
        return target

    path_part, sep, anchor = target.partition("#")
    if not path_part:
        return target

    resolved = (source.parent / path_part).resolve()
    if resolved.is_dir():
        resolved = resolved / "README.md"
    if resolved.suffix.lower() == ".md" and resolved in page_by_source:
        href = page_by_source[resolved].output_name
        return href + (sep + anchor if sep else "")
    return target


def _inline(text: str, page_by_source: dict[Path, Page], source: Path) -> str:
    escaped = html.escape(text)
    escaped = re.sub(r"`([^`]+)`", r"<code>\1</code>", escaped)

    def repl(match: re.Match[str]) -> str:
        label = match.group(1)
        target = html.unescape(match.group(2))
        href = _resolve_href(target, page_by_source, source)
        return f'<a href="{html.escape(href, quote=True)}">{label}</a>'

    return re.sub(r"\[([^\]]+)\]\(([^)]+)\)", repl, escaped)


def render_markdown(path: Path, page_by_source: dict[Path, Page]) -> str:
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    out: list[str] = []
    in_code = False
    in_ul = False
    in_ol = False
    para: list[str] = []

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

    for line in lines:
        if line.startswith("```"):
            flush_para()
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
            close_lists()
            continue

        heading = re.match(r"^(#{1,6})\s+(.*)$", line)
        if heading:
            flush_para()
            close_lists()
            level = len(heading.group(1))
            text = _inline(heading.group(2).strip(), page_by_source, path)
            out.append(f"<h{level}>{text}</h{level}>")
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

        if line.startswith("|") and line.endswith("|"):
            flush_para()
            close_lists()
            cells = [c.strip() for c in line.strip("|").split("|")]
            if all(set(c) <= {"-", ":"} for c in cells):
                continue
            out.append(
                '<div class="table-row">'
                + "".join(f"<span>{_inline(c, page_by_source, path)}</span>" for c in cells)
                + "</div>"
            )
            continue

        para.append(line.strip())

    flush_para()
    close_lists()
    if in_code:
        out.append("</code></pre>")
    return "\n".join(out)


def render_shell(page: Page, pages: list[Page], body: str) -> str:
    nav = "\n".join(
        f'<a class="{"active" if item == page else ""}" href="{item.output_name}">'
        f"<span>{html.escape(item.title)}</span><small>{html.escape(_rel(item.source))}</small></a>"
        for item in pages
    )
    roots = "\n".join(f"<span>{html.escape(name)}</span>" for name, _ in NAV_ROOTS)
    return f"""<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>{html.escape(page.title)} - frog-bui</title>
    <link rel="stylesheet" href="style.css">
  </head>
  <body>
    <header>
      <a class="brand" href="index.html">frog-bui wiki</a>
      <nav>{roots}</nav>
    </header>
    <main>
      <aside>{nav}</aside>
      <article>
        <p class="source">{html.escape(_rel(page.source))}</p>
        {body}
      </article>
    </main>
  </body>
</html>
"""


def stylesheet() -> str:
    return """body {
  margin: 0;
  color: #20242b;
  background: #f5f7f8;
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
  background: #ffffff;
  border-bottom: 1px solid #d9dee5;
}
.brand {
  color: #0f5132;
  font-weight: 700;
  text-decoration: none;
  white-space: nowrap;
}
header nav {
  display: flex;
  gap: 10px;
  overflow-x: auto;
  color: #4f5b66;
  font-size: 13px;
}
main {
  display: grid;
  grid-template-columns: minmax(220px, 320px) minmax(0, 1fr);
  min-height: calc(100vh - 57px);
}
aside {
  padding: 18px;
  border-right: 1px solid #d9dee5;
  background: #eef2f3;
  overflow: auto;
}
aside a {
  display: block;
  padding: 8px 10px;
  border-radius: 6px;
  color: #24313f;
  text-decoration: none;
}
aside a.active, aside a:hover {
  background: #dbe8e1;
}
aside small {
  display: block;
  margin-top: 2px;
  color: #687480;
  font-size: 11px;
}
article {
  max-width: 980px;
  padding: 32px;
  background: #ffffff;
}
.source {
  color: #687480;
  font-size: 13px;
}
h1, h2, h3 {
  color: #18202a;
}
p, li {
  line-height: 1.58;
}
code, pre {
  background: #eef2f3;
  border-radius: 4px;
}
code {
  padding: 2px 4px;
}
pre {
  overflow: auto;
  padding: 14px;
}
.table-row {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
  border-top: 1px solid #d9dee5;
}
.table-row span {
  padding: 8px;
  border-left: 1px solid #d9dee5;
}
@media (max-width: 780px) {
  main {
    display: block;
  }
  aside {
    max-height: 260px;
    border-right: 0;
    border-bottom: 1px solid #d9dee5;
  }
  article {
    padding: 22px;
  }
}
"""


def validate_inputs() -> list[str]:
    errors = []
    for path in REQUIRED_INPUTS:
        if not path.exists():
            errors.append(f"missing input: {_rel(path)}")
    return errors


def build_site(output: Path, dry_run: bool) -> dict:
    errors = validate_inputs()
    pages: list[Page] = []
    if not errors:
        try:
            pages = collect_pages()
        except ValueError as exc:
            errors.append(str(exc))

    report = {
        "ok": not errors,
        "input_roots": [_rel(path) for path in REQUIRED_INPUTS],
        "output": _rel(output.resolve()),
        "pages": [
            {"source": _rel(page.source), "output": page.output_name, "title": page.title}
            for page in pages
        ],
        "errors": errors,
        "dry_run": dry_run,
    }
    if errors or dry_run:
        return report

    if REPO_ROOT not in output.resolve().parents:
        raise ValueError(f"output must be inside repo: {output}")
    if output.exists():
        shutil.rmtree(output)
    output.mkdir(parents=True)

    page_by_source = {page.source: page for page in pages}
    for page in pages:
        body = render_markdown(page.source, page_by_source)
        (output / page.output_name).write_text(
            render_shell(page, pages, body),
            encoding="utf-8",
        )
    (output / "style.css").write_text(stylesheet(), encoding="utf-8")
    index = page_by_source[(REPO_ROOT / "wiki" / "README.md").resolve()]
    shutil.copyfile(output / index.output_name, output / "index.html")
    return report


def render_report(report: dict) -> str:
    lines = ["FROG wiki generation"]
    lines.append(f"output: {report['output']}")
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
