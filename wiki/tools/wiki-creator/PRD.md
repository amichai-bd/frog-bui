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

- Read `wiki/README.md` as the focused F.R.O.G landing page.
- Navigate the stable Overview, Project, Source, Tools, Agents, and GitHub areas
  without seeing repository filenames or paths as presentation labels.
- Follow deep, hierarchical documentation trees without manually maintained page
  lists.
- Read common Markdown, technical tables, code, images, and Mermaid diagrams in a
  responsive light or dark interface.
- Receive actionable validation errors before a broken site is published.
- Keep generated HTML, CSS, JavaScript, and copied assets as disposable output.

## Public Content Model

The public inputs are `wiki/README.md`, `AGENTS.md`, and recursive Markdown under
`wiki/project/`, `wiki/src/`, `wiki/tools/`, `wiki/devops/`, and `wiki/issues/`.
Root `README.md` and `.agents/skills/**/SKILL.md` are deliberately excluded.
New Markdown under an approved tree is discovered automatically and inherits its
section; discovery never creates a top-navbar entry.

## Navigation Experience

The explicit top navbar order is F.R.O.G Overview, Project, Source, Tools,
Agents, and the external GitHub repository link. Overview has no sidebar.
Project, Source, and Tools use hierarchical section trees. Agents renders
`AGENTS.md` and presents exactly DevOps and Git Issues as its sidebar groups.

Directory introductions orient readers without appearing twice:

- Project, DevOps, and Git Issues use a local `README.md`.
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

On desktop, prose uses a deliberate readable measure that is wider than the
original layout without filling the entire article shell. Breadcrumbs align
with the article, while tables, Mermaid diagrams, code blocks, and figures may
use the wider content column. Narrow viewports constrain all content safely
without changing sidebar or navigation behavior.

Published pages place concise introductory prose directly below their H1 rather
than displaying a `TLDR` heading. Navigation and breadcrumbs preserve canonical
technical capitalization such as DV, FPGA, RTL, MAS, TB, DE10-Lite, UART CLI,
and UART GUI
without requiring presentation-only file or directory renames.

## Rendering And Assets

The renderer supports headings, emphasis, inline and fenced code, language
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

Full content rewriting, search, previous/next navigation, mandatory front matter,
and final visual acceptance remain outside this infrastructure issue.
