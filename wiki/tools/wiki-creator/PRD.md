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
- See all nine current presentations together in the initial desktop hub viewport, including both BASIC lectures, and open each deck through its whole-tile link.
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

The explicit top navbar order is F.R.O.G Overview, Execution Atlas, Presentations, Project, Source, Tools, Agents, and the external GitHub repository link. Overview, Execution Atlas, and Presentations have no sidebar. The atlas tab owns a dedicated wrapper page with normal embedded and webpage-expanded views. The Presentations tab owns a Markdown hub whose nine whole-card links open the system overview, chip design, build and deployment, CPU software, VGA, text I/O, C versus BASIC Snake, self-contained BASIC computer, and PS/2 keyboard setup decks.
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

Each lecture offers evidence at the slide that explains it, not a generic
opening-slide demo. Instruction/MMIO inspection belongs beside memory ownership;
actual C build/load belongs beside startup; typed input belongs beside
frog_scanf; character/font reads belong beside VGA storage. DevOps separates
host checks and dry-run planning from a complete live run-inspect-verify loop. Replays
show captured commands and results as compact ASCII SVG, not screenshots.
LIVE, HOST, and DRY-RUN labels distinguish board access, local execution, and
plans. No dry-run loading or synthesis result is presented as FPGA execution.

The BASIC computer lecture offers a recorded edit/save/open/edit/run session;
the C/BASIC lecture uses only the source-change excerpt, explicitly identified
as a small PRINT program, not Snake gameplay. Both use
animated SVG rather than a binary GIF or video. Screen rows must be editable
ASCII SVG text, reused across frames, not pixels encoded as glyph paths or raster
images. Viewers can pause, replay, and
seek through complete text-screen snapshots. The standalone SVG loops, while
reduced-motion preferences select a static first frame until the viewer starts
playback explicitly. The replay is clearly distinguished from a live FPGA link.
Unexpected captured state must not be removed to make a demo appear successful.
Any CP437-to-ASCII glyph substitutions are labeled; full-grid readback is not
claimed to be an atomic capture or a photograph of physical pixels.

The C/BASIC execution-model and BASIC-computer lectures are full members of the
main presentation series. Their diagrams, concise teaching language, presenter
guides, implementation deep dives, progress and fullscreen controls match the
established lectures. Interactive state traces distinguish source text, VM
state and file/editor copies without pretending to execute on a live FPGA.

Readers can open named implementation files from these lectures without losing
their slide. The execution-model lecture also compares the complete C and BASIC
Snake sources in the presentation, with a state/behavior crosswalk so readers
can relate the two implementations rather than only visit separate files.

The site uses restrained technical styling, readable typography and line length,
responsive images/tables/code, keyboard-visible focus, active navigation states,
a mobile sidebar panel, light/dark themes, and print-friendly articles. The
palette is intentionally adjustable for the #94 pilot.

At standard 1366×768 and 1920×1080 desktop viewports, the Presentations hub
shows its complete nine-card gallery and legacy link without vertical scrolling.
The same applies at 1280x720. Concise titles, subject descriptions, and slide
counts distinguish the decks; the system overview comes first. No filters or
separate below-gallery lists are needed to discover current presentations.
Narrower layouts remain responsive and may scroll rather than shrinking text
below a readable size.

Published pages place concise introductory prose directly below their H1 rather
than displaying a `TLDR` heading. Navigation and breadcrumbs preserve canonical
technical capitalization such as DV, FPGA, RTL, MAS, TB, DE10-Lite, UART CLI,
and UART GUI
without requiring presentation-only file or directory renames.

## Rendering And Assets

Checked-in `.html` files beneath approved Wiki roots are trusted, diffable standalone pages. They are discovered automatically, retain their scripts and styles, appear in the relevant navigation tree, and publish at their repository-relative path. Their local page links are rewritten deterministically; referenced local assets must be diffable text such as CSS, JavaScript, JSON, XML, or SVG, except the four explicitly curated System Overview images specified below. The original six `wiki/presentations/` lectures share responsive CSS; the overview has its own semantic navigation controller and the other five share the series JavaScript with click, keyboard, hash, progress, and fullscreen navigation. Decks may choose the main-slide count required by their teaching story, and the hub reports that count from maintained source. The System Overview, VGA Architecture, and focused stdio lectures add accessible presenter guidance and selected implementation deep dives without exposing the learning material on the calm main canvas. The generated hub links the decks without committing generated site output or incidental raster snapshots; the original proof of concept remains available as legacy evidence.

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
curated learning map rather than a complete test inventory. Its collapsible
hierarchy presents representative CPU architectural checking, directed smoke,
executable SoC software, UART, and PS/2 paths. Within each path, smaller role
groups distinguish documentation, descriptors, programs, testbench tops,
interfaces, environments/models/scoreboards, monitors, and checkers. The main
CPU path is expanded by default and orders its examples from declared intent to
committed-instruction comparison.

Generation validates every selected path and injects the complete current file
contents into the disposable atlas output. It fails when a selected source is
missing, unsafe, or duplicated. Ordinary edits to a selected source require no
atlas snapshot update. New DV files do not appear automatically: maintainers
change the curated set only when a new file is a clearer representative of a
role or flow. Regression manifests and DV specifications—not the atlas—remain
the complete test and coverage references.

Guided story controls, relationship arrows, and active/inactive muting remain
outside this file-map experience. The wrapper may expand with webpage CSS and
JavaScript, but never invokes browser or operating-system fullscreen.

The execution atlas must remain reviewable as text. Its permanent sources are Markdown, HTML, CSS, JavaScript, and, when a drawn image is useful, XML-based SVG. Static PNG, JPEG, WebP, or other raster snapshots are not atlas source and must not be required to understand, review, or maintain it.

Full content rewriting, search, previous/next navigation, mandatory front matter,
and final visual acceptance remain outside this infrastructure issue.


## Final Project Presentation

The maintained FROG System Overview is the complete university project story,
not a short introduction or concatenation of lectures. It preserves the established deck and has 30 main slides for
a 40–45-minute talk, with English teaching visuals and English/LTR Presenter Guides.
The story covers implemented architecture, UART/PS2/VGA, substantial stdio,
C and interpreted BASIC, FPGA implementation, verification, tools, controlled
AI/GitHub engineering, source/resource measurements and an end-to-end closing.
Every slide answers a question or establishes a clear claim. Selected steps,
code comparisons and original recorded replays help explain mechanisms; the
main talk must work without opening every learning layer. Numerical claims
retain revision, date, method and evidence limits. Preserve the existing overview
route and all other gallery entries while replacing the former nine-slide brief.


### Targeted refinement and curated images

Issue #272 explicitly promotes three byte-preserved images under
`wiki/presentations/assets/`: `frog-setup-keyboard.png`, `frog-setup-board.png`,
and `frog-gui-disconnected.png`. The presenter’s Issue #274 follow-up also
promotes `frog-pipeline-reference.png`, the supplied pipeline screenshot.
The HTML publisher accepts these exact paths
only when referenced by `wiki/presentations/frog-system-overview.html`; other
raster names and use by other HTML sources remain rejected. Generation copies
the originals without transforming them. `frog-overview-provenance.json` records
their SHA-256 hashes, receipt/capture date, origin and limits. The two supplied
photos give physical context; their capture dates and loaded firmware are
unknown. They do not prove wiring values or successful operation. The third
image captures the actual current GUI on 18 September 2026 while disconnected,
with CPU status unknown. No board command was issued to obtain it.

The earlier requested GitHub screenshot was not among the supplied images.
The launcher callout and source preview show actual `run_gui.cmd` delegation
code within the GUI demonstration; they do not impersonate GitHub UI.
Slide 4 displays the byte-preserved pipeline screenshot beneath its unchanged
title and subtitle. Five keyboard-accessible heading buttons open the existing
Fetch, Decode, Execute, Memory access and Write back source previews. The image
is a supplied reference with unknown capture date and revision; current RTL
governs stage ownership and timing. The unused breadboard close-up adds no
distinct teaching evidence.

Focused source previews embed 71 bounded excerpts with actual path, line range,
inspected revision and an Open full source link. Their text is checked against
the maintained files. Syntax coloring preserves the text, and tabbed previews
keep related excerpts separate. Editable teaching examples use Adi. Original
recordings, test stimuli and expected results retain Ada and are labeled as
historical evidence or actual source. The 50 MHz timing-difficulty rationale is
presenter-supplied context, not a verified historical timing report; the current
25 MHz configuration and 59.5238095 Hz calculation remain source-backed.
