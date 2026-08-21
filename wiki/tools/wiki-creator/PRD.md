# Tool PRD: wiki-creator

`wiki-creator` turns the checked-in F.R.O.G Markdown knowledge base into a clear,
professional, static GitHub Pages site while keeping Markdown as the permanent
editable source.

## Purpose

The generated site should help a first-time project reviewer understand F.R.O.G
and help a technical reader move from system context into implementation,
verification, tools, and project methodology. Generation must be deterministic,
hosted-runner safe, and automatic for new Markdown beneath approved documentation
roots.

## User Goals

- Read `wiki/README.md` as the focused F.R.O.G landing page without embedding the execution atlas.
- Open the execution atlas from its dedicated top-level tab and expand it within the webpage when more canvas space is useful.
- Browse maintainable HTML/CSS presentations from a dedicated top-level hub, view them inline, or open a deck as a standalone page.
- Navigate the stable Overview, Project, Source, Tools, Agents, and GitHub areas
  without seeing repository filenames or paths as presentation labels.
- Follow deep, hierarchical documentation trees without manually maintained page
  lists.
- Read common Markdown, technical tables, code, images, and Mermaid diagrams in a
  responsive light or dark interface.
- Receive actionable validation errors before a broken site is published.
- Keep generated HTML, CSS, JavaScript, and copied assets as disposable output.
- Explore a file-map-first execution atlas whose RTL, DV/testbench, software,
  build, FPGA, and debug blocks open the exact source from the repository
  revision used for Wiki generation.

## Public Content Model

The public inputs are `wiki/README.md`, `AGENTS.md`, and recursive Markdown or standalone HTML under
`wiki/project/`, `wiki/cfg/`, `wiki/presentations/`, `wiki/src/`, `wiki/tools/`, `wiki/devops/`, and `wiki/issues/`.
Root `README.md` and `.agents/skills/**/SKILL.md` are deliberately excluded.
New Markdown or HTML under an approved tree is discovered automatically and inherits its
section; discovery never creates a top-navbar entry.

## Navigation Experience

The explicit top navbar order is F.R.O.G Overview, Execution Atlas, Presentations, Project, Source, Tools, Agents, and the external GitHub repository link. Overview, Execution Atlas, and Presentations have no sidebar. The atlas tab owns a dedicated wrapper page with normal embedded and webpage-expanded views. The Presentations tab owns a Markdown hub that embeds checked-in standalone HTML decks and may reserve clearly labeled future slots.
Project, Configuration (within the Project section), Source, and Tools use hierarchical section trees. Agents renders
`AGENTS.md` and presents exactly DevOps and Git Issues as its sidebar groups.

Directory introductions orient readers without appearing twice:

- Project, Presentations, DevOps, and Git Issues use a local `README.md`.
- Configuration publishes `wiki/cfg/` inside the Project section without adding a top-navbar item.
- Source uses `wiki/src/README.md` at its root. Descendant directories prefer a
  local `README.md`, then fall back to a matching case-insensitive
  `BKM-dirname.md` file.
- Tools uses `wiki/tools/BKM-tools.md` at its root and matching
  `BKM-dirname.md` files below it.
- Nested Project, DevOps, and Git Issues directories may use `README.md`.

Missing main-section README files produce neutral, content-free introduction
pages and warnings until issue #97 supplies them. Internal directories without
an introduction remain expandable and non-clickable.

## Presentation And Accessibility

The site uses restrained technical styling, readable typography and line length,
responsive images/tables/code, keyboard-visible focus, active navigation states,
a mobile sidebar panel, light/dark themes, and print-friendly articles. The
palette is intentionally adjustable for the #94 pilot.

Published pages place concise introductory prose directly below their H1 rather
than displaying a `TLDR` heading. Navigation and breadcrumbs preserve canonical
technical capitalization such as DV, FPGA, RTL, MAS, TB, DE10-Lite, UART CLI,
and UART GUI
without requiring presentation-only file or directory renames.

## Rendering And Assets

Checked-in `.html` files beneath approved Wiki roots are trusted, diffable standalone pages. They are discovered automatically, retain their scripts and styles, appear in the relevant navigation tree, and publish at their repository-relative path. Their local page links are rewritten deterministically; referenced local assets must be diffable text such as CSS, JavaScript, JSON, XML, or SVG. The `wiki/presentations/` proof of concept uses this contract for a responsive deck with click and keyboard navigation; the generated hub embeds it without committing generated slide output or raster snapshots.

The Markdown renderer supports headings, emphasis, inline and fenced code, language
classes, lists, links, images, tables, blockquotes, horizontal rules, and common
extended Markdown. Repository-owned SVG, PNG, JPEG, and WebP images referenced by
public Markdown are validated and copied; unrelated files are not copied. An
image title provides an optional caption. Mermaid fences are enabled for future
factual diagrams through a pinned static-site integration.

## Workflows And Acceptance

- Dry-run validates sources, navigation, links, images, templates, paths, and
  rendering without writing output.
- Local generation writes only beneath ignored `workdir/`.
- Pull-request CI installs the pinned renderer, runs unit tests, and performs
  dry-run and full generation.
- GitHub Pages uses the same builder-owned generation command and publishes the
  generated artifact on `main`.
- Missing introductions and H1 headings warn; broken internal links, missing
  images/assets, ambiguous introductions, duplicate outputs, conversion failure,
  missing generator resources, and unsafe output locations fail.

A dedicated generator-owned Execution Atlas page embeds the standalone atlas
output; the Overview landing content does not. Its version-controlled HTML
template owns the RTL, software, tool, FPGA, and debug layout. The DV lane is a
complete deterministic inventory of maintained text sources under `src/dv/`,
grouped by CPU environment/architectural checking, directed component smoke,
RV32I conformance, executable SoC software, UART, and PS/2. Generation validates
every selected path and injects the complete current file contents into the
disposable atlas output. It fails when a DV source is omitted, duplicated, or
cannot be assigned to a documented group.

All blocks have equal default emphasis. Guided flow steps, relationship arrows,
active/inactive muting, and selected-flow controls are intentionally deferred so
the current atlas optimizes for locating and reading files. The wrapper may
expand with webpage CSS and JavaScript, but never invokes browser or
operating-system fullscreen. Ordinary source edits require no atlas snapshot
update, and new maintained DV files appear automatically once their path fits a
declared DV group.

The execution atlas must remain reviewable as text. Its permanent sources are Markdown, HTML, CSS, JavaScript, and, when a drawn image is useful, XML-based SVG. Static PNG, JPEG, WebP, or other raster snapshots are not atlas source and must not be required to understand, review, or maintain it.

Full content rewriting, search, previous/next navigation, mandatory front matter,
and final visual acceptance remain outside this infrastructure issue.
