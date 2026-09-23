# Tool Specification: wiki-creator

This specification defines the deterministic Python generator, source routing,
rendering, validation, generated artifacts, and hosted automation for the F.R.O.G
GitHub Pages site. It implements the paired
`wiki/tools/wiki-creator/PRD.md` and the approved information architecture in
issue #92.

## Ownership And Boundaries

The builder remains the supported entry point and imports
`tools/wiki_creator/wiki_creator.py`. Permanent presentation sources live in
`tools/wiki_creator/templates/` and `tools/wiki_creator/assets/`. Generated HTML,
CSS, JavaScript, and copied documentation assets live only under ignored
`workdir/` or a CI Pages artifact.

Issue #93 owns generator infrastructure. It does not create the four section
README files owned by #97, rewrite technical Markdown, perform the #95 rollout,
or replace the custom generator with a documentation framework.

## Dependency

`tools/wiki_creator/requirements.txt` pins `Markdown==3.8.2`. Python-Markdown is
used for standards-compliant Markdown parsing with the `extra`, `sane_lists`,
`toc`, and `attr_list` extensions. Repository-specific discovery, routing,
introduction resolution, link rewriting, validation, navigation, and output
remain custom code. Raw embedded HTML inside Markdown is not treated as a public authoring channel, keeping Markdown conversion safe and deterministic. Standalone checked-in `.html` files beneath approved Wiki roots are a separate trusted source type.

This pinned release requires Python 3.9 or newer. That requirement applies to
the wiki-generation target only; it does not change the builder bootstrap's
existing repository-wide Python baseline.

The hosted pull-request atlas renderer regression also requires Node.js to
execute the exact client-side JavaScript extracted from the maintained HTML
template. Node.js is test-only: Wiki generation and Pages runtime do not depend
on it.

## Canonical Inputs

| Input | Publication role |
| --- | --- |
| `wiki/README.md` | `index.html`, F.R.O.G Overview, no sidebar |
| `AGENTS.md` | Agents main page |
| `wiki/project/**/*.md` | Project tree |
| `wiki/cfg/**/*.md` | Project > Configuration tree |
| `wiki/presentations/**/*.{md,html}` | Presentations hub and standalone decks |
| `wiki/src/**/*.md` | Source tree |
| `wiki/tools/**/*.md` | Tools tree |
| `wiki/devops/**/*.md` | Agents > DevOps tree |
| `wiki/issues/**/*.md` | Agents > Git Issues tree |

Standalone HTML sources publish at their repository-relative paths, remain byte-for-byte source-oriented except for deterministic links to other public pages, and appear in the same navigation tree as neighboring Markdown. Their `<title>` supplies the navigation title, with the first H1 and then the filename as fallbacks. Root `README.md` and `.agents/skills/**/SKILL.md` are excluded and not generated.
Recursive `.md` and `.html` discovery is alphabetical and automatic beneath the seven wiki roots.
The top navbar is an explicit constant and cannot be extended by discovery.
No visibility metadata is implemented.

## Routing And URL Contract

`wiki/README.md` uniquely maps to `index.html`. Other source pages retain the
existing normalized path-based names, such as
`wiki-project-bkm-project.html`; `AGENTS.md` remains `agents.html`. Neutral
main-section fallbacks use `project-intro.html`, `source-intro.html`,
`devops-intro.html`, and `git-issues-intro.html`. A source has exactly one
generated canonical output.

The former `wiki-readme.html` URL is preserved as a generated compatibility
redirect to `index.html`. It contains only a canonical link, immediate meta
refresh, and normal fallback link; it contains no Markdown-derived article
content. It is reported separately under `compatibility_routes` and is excluded
from the content-page manifest, normal page count, navbar, sidebars, breadcrumbs,
and local table of contents. Other ordinary path-derived URLs remain unchanged.

Markdown links to public Markdown are rewritten to generated output names and
anchors. External links are preserved. Links to excluded or missing Markdown,
missing files, and missing anchors are validation errors.

## Navbar And Sidebars

The navbar is exactly:

1. F.R.O.G Overview
2. Execution Atlas
3. Presentations
4. Project
5. Source
6. Tools
7. Agents
8. GitHub (`https://github.com/amichai-bd/frog-bui`)

F.R.O.G Overview is visually emphasized. The current section and page are
marked active. GitHub has no internal page or sidebar.

Configuration pages keep the stable Project top-navbar selection and use their own
Configuration tree; no new top-navbar entry is introduced. Sidebars are directory trees. Child directories sort alphabetically before
pages, which then sort by user-facing title. The active branch opens
automatically. Directories remain expandable without an introduction, but only
directories with an introduction are clickable. Mobile view exposes the tree
through an accessible collapsible panel.

## Directory Introduction Resolution

| Tree | Root introduction | Descendant introduction |
| --- | --- | --- |
| Project | `wiki/project/README.md` or neutral warning fallback | local `README.md` |
| Presentations | required `wiki/presentations/README.md` | local `README.md` |
| Source | `wiki/src/README.md` or neutral warning fallback | local `README.md`, then case-insensitive `BKM-dirname.md` fallback |
| Tools | required `wiki/tools/BKM-tools.md` | case-insensitive `BKM-dirname.md` |
| DevOps | `wiki/devops/README.md` or neutral warning fallback | local `README.md` |
| Git Issues | `wiki/issues/README.md` or neutral warning fallback | local `README.md` |

For Source descendants, a local `README.md` takes precedence when both forms
exist. An introduction is removed from ordinary leaf listings. Multiple
case-insensitive matches are an ambiguity error. Missing descendant
introductions warn and stay non-clickable; the generator does not fabricate
internal placeholder content.

## Titles, Breadcrumbs, And TOC

The first H1 is the page title. If absent, separators in the filename are
normalized into a readable title and a warning is emitted. Source paths,
filenames, and `.md` are absent from normal chrome. Breadcrumbs follow the
approved information hierarchy. Python-Markdown supplies a local table of
contents for pages with linkable section headings.

`TLDR` has no generator-specific meaning: Markdown headings are rendered
literally. Published source pages therefore use concise prose immediately after
H1 and omit a visible `TLDR` heading. Mechanically derived directory labels and
breadcrumbs apply the canonical presentation spellings DV, FPGA, RTL, MAS, TB,
Software, DE10-Lite, UART CLI, and UART GUI; this mapping changes no source
path, route, command, or identifier. When a directory introduction uses the
same simple title as its directory label, breadcrumbs show that label once.

## Markdown, Code, Images, And Mermaid

The enabled Markdown extensions cover H1-H6, paragraphs, bold, italic, inline
code, fenced code with language classes, ordered/unordered and nested lists,
links, images, tables, blockquotes, horizontal rules, and compatible extended
syntax. Code preserves whitespace, scrolls horizontally, and is styled for
light/dark themes. Syntax language classes are emitted; a client-side syntax
highlighter is intentionally not required in this slice.

Standalone HTML may reference diffable local assets: CSS, JavaScript, JSON, SVG, TXT, or XML. The only raster exception is the four curated images, from the exact System Overview source, listed in the final-overview contract below. These assets retain repository-relative output paths; missing, escaping, or non-diffable HTML references fail generation. HTML links to public Markdown or HTML sources are rewritten to their generated routes. The Presentations hub recognizes the exact generator-owned `[[frog-presentations-gallery]]` directive and replaces it with nine whole-card links covering the six architecture lectures, both BASIC lectures, and the physical PS/2 setup guide. Concise hub labels do not change standalone deck titles or routes. The gallery counts `<section class="slide...">` elements in each maintained source and reports the resulting main-slide count; a source with no main slide is invalid. The original six architecture decks reference shared `frog-presentation-series.css`; the overview uses its local semantic navigation controller and the other five use `frog-presentation-series.js` for responsive layout, Previous/Next controls, counter/progress, hash and keyboard navigation, and browser fullscreen. The 30-slide System Overview, ten-slide VGA Architecture deck, and focused 11-slide stdio deck each use local diffable CSS/JavaScript to open accessible presenter guides and selected implementation deep dives in one reusable dialog; every main slide in those decks owns exactly one presenter guide. Every main slide in the series retains a hidden `[Sources]` evidence note. Other decks retain the no-raster contract; no deck requires an external presentation framework; the original proof of concept remains a secondary legacy link.
Referenced SVG, PNG, JPG/JPEG, and WebP assets from Markdown are copied to
`assets/<repository-relative-path>` and references are rewritten. Empty alt text
warns; missing or unsupported images fail. An image title is converted to a
`figure` caption.

The generator creates `execution-atlas.html` as a dedicated top-level Wiki tab and wrapper around `frog-execution-atlas.html`; the Overview contains no atlas iframe. The wrapper offers normal embedded viewing plus an in-page expanded mode implemented with a fixed CSS overlay, scroll locking, an Exit button, Escape handling, and focus restoration. It does not call the browser Fullscreen API. `tools/wiki_creator/templates/frog-execution-atlas.html` is permanent presentation source. Every clickable file block declares a repository-relative `data-file`; dry-run and full generation reject missing, unsafe, duplicate-node, and duplicate-file declarations and inject HTML-escaped complete file contents from the current checkout. The file overlay must preserve that complete text character-for-character after browser parsing, including whitespace, blank lines, terminal newlines, comments, quoted strings, numeric literals, and HTML-sensitive characters. Syntax-color markup and CSS-generated line numbers are presentation only and must not replace, prepend, or otherwise alter the source text. The generated atlas and its code snapshots are disposable output, not checked-in mirrors.

The template contains one `FROG_DV_FILE_MAP` marker. At generation time the
atlas renderer expands an explicit, ordered selection of representative `.sv`,
`.json`, `.S`, `.py`, and `.md` files. It does not recursively publish every DV
test. The stable top-level hierarchy is:

| Expandable section | Representative content |
| --- | --- |
| CPU architectural checking flow | Suite/case JSON, one readable assembly program, conformance top, typed interface, and the package containing the environment, retirement tracker, independent model hook, and scoreboard |
| Directed CPU and component smoke | CPU DV orientation, one descriptor/top pair, and the Python-generated compatibility smoke |
| Executable SoC software test | One software-test selector/top pair plus the shared image-loading harness and testbench package |
| UART component verification | Orientation, descriptor, top, passive monitor, and checker |
| PS/2 component verification | Orientation, descriptor, and top as a compact second peripheral pattern |

The generated DV buttons participate in the same path validation, dependency
report, complete-source injection, and overlay rendering as the maintained
template buttons. The renderer fails on a missing, unsafe, or duplicated
selected source but deliberately permits unselected DV files. Every selected
button displays its file type and role. Each top-level section uses native
`details`/`summary` disclosure; only the CPU architectural path is initially
open. Role cards and file grids collapse responsively within the full-width DV
lane. Adding a DV file does not change the atlas automatically. Maintainers
update the explicit set only when it improves representative coverage or the
reading flow, while keeping each repository path unique.

The atlas contains no guided-story rail, selected-flow/overview controls,
relation SVG, relationship labels, or active-node muting.

Atlas presentation source is restricted to diffable text formats: Markdown, HTML, CSS, JavaScript, and XML-based SVG. SVG may be inline or repository-owned; raster references such as PNG, JPEG, WebP, GIF, BMP, and TIFF are rejected while rendering the atlas. This atlas-specific rule does not remove the general wiki renderer's existing support for raster images in unrelated Markdown pages.

Fenced `mermaid` blocks become Mermaid containers. The template loads pinned
Mermaid 11.16.0 as an ES module with strict security mode. The generator tests
the integration transformation. Local Mermaid grammar validation is deferred:
adding a Node validation toolchain only for diagram syntax is disproportionate,
so browser rendering reports diagram syntax failures during author preview.

## Source Template And Theme

### Recorded SVG Sessions

`assets/frog-basic-session.svg` is curated, diffable presentation evidence:
101 complete 80x30 UART text-memory snapshots from 19 keyboard commands on
5 September 2026. Printable ASCII rows are stored once as editable SVG text,
with trailing spaces omitted and unchanged rows reused. Discrete SMIL visibility
changes animate each row position. Browser monospace text preserves characters
and 80-column placement, not the physical FPGA font's exact pixels. There are
no pixel-derived glyph paths or raster payloads.
Its 67.85-second loop retimes snapshots for readability; it is not real-time
video, an atomic framebuffer capture, or a browser interpreter. SVG metadata
records capture times, per-frame hashes, playback holds, commands and firmware
identity. Four original RAM files were backed up and restored byte-for-byte.

The BASIC computer exposes this replay on slide 9. The C/BASIC deck uses a
42-frame edit/save/reopen/run excerpt (`frog-basic-edit.svg`) on slide 2,
explicitly a PRINT program rather than Snake gameplay. Both use the existing
deep-dive dialog. `frog-svg-replay.js` controls a same-origin SVG iframe using
the native SVG animation clock, with play/pause, replay and seek controls.
Closing the dialog or hiding the browser pauses playback. Reduced motion
defaults to a static poster, including standalone/image SVG use; an explicit
Play or seek can display the selected animation frame. No external library,
raster image, embedded script or network dependency is inside the SVG.

Use HTTP for interactive local preview (same-origin iframe access); file URLs
can show SVG animation but may prevent its parent playback controls. A clear
fallback message and standalone SVG link remain available in that case.

The deterministic authoring helper renders supplied capture JSON (frames with
30 rows of 80 printable ASCII byte values, positive hold_ms, chapter and action).
Non-ASCII recordings fail explicitly rather than silently changing characters.
Generated output stays under workdir. Promotion of this reviewed SVG is
an explicit evidence exception, like the existing curated screen/font assets;
raw captures, backups, binaries and reports remain ignored.

```text
python tools/wiki_creator/basic_session_svg.py --recording workdir/session-capture/recording.json --output workdir/basic-session.svg --dry-run --json
python tools/wiki_creator/basic_session_svg.py --recording workdir/session-capture/recording.json --output workdir/basic-session.svg --json
python -m unittest tools.wiki_creator.test_basic_session_svg -v
```

Validation checks SVG references, deterministic rendering, geometry, discrete
frame timing, character-exact reconstruction against all 101 captured frame hashes,
complete recording metadata, publication of the SVG iframe asset,
and browser playback/seek/pause/reduced-motion behavior in both decks.

### CLI Replay Integration

Replay placement is an editorial contract, verified by tests:

| Lecture | Slide | Evidence and learning objective |
| --- | --- | --- |
| System Overview | 14: C build; 18: scanf; 20: BASIC; 30: builder; 39: closing | Existing load, keyboard, BASIC session, validation and connect SVGs; retain their historical provenance and evidence boundaries. |
| Chip Design | 7: Memory and MMIO | `frog-cli-memory.svg`: instruction RAM versus a board switch register, without halting. |
| CPU Software Stack | 10: From Reset to Application | `frog-cli-load.svg`: real C source, WSL build, UART load, application prompt. |
| stdio | 10: frog_scanf | `frog-cli-keyboard.svg`: waiting prompt, acknowledged Ada/Enter key events, greeting. |
| VGA | 4: What the VGA Memories Store | `frog-cli-screen.svg`: packed character words, A glyph row bytes, complete text grid. |
| DevOps | 5: One CLI, Many Engineering Flows | `frog-cli-validation.svg`: host checks and explicitly dry-run Full Compile. |
| DevOps | 13: Debug and Deployment Surfaces | `frog-cli-run-inspect.svg`: source/build/load, prompt, zero marker, input, greeting, success marker, interpretation. |
| C/BASIC Snake | 2: Where Do the Game Rules Live? | `frog-basic-edit.svg`: source changes without rebuilding the interpreter. |
| BASIC Computer | 9: Typed Source Runs on the FPGA | `frog-basic-session.svg`: complete create/edit/save/open/run workflow. |

No replay launches from a title slide. Each `data-replay-open` button opens a native dialog, lazily clones
its iframe template, and reuses `frog-svg-replay.js`. Closing removes the iframe,
pauses playback, and restores focus; dialog keys do not navigate the lecture.

The same authoring helper also accepts a `steps` transcript: `title`, capture
date, source revision, note, and steps containing `command`, `output`, `label`,
`mode` (`live`, `host`, `dry-run`), and integer `exit_code`. It wraps printable
ASCII into 96-column, 36-row pages, preserves output order, and reveals command
and output pages with teaching holds. This is not a recording of terminal
timing. Explicit output excerpt markers and escaped non-ASCII characters remain
visible. Frame recordings default to 80x30 but can declare bounded `columns`
(1..160) and `height` (1..60). Existing BASIC recordings remain unchanged.

Curated CLI SVGs total under 220 KB, use text rows rather than glyph paths,
and carry frame hashes, commands, revision and capture provenance. The real
hello-name session used COM4 at 1 Mbaud, a WSL software build, and live UART
load-image (not Quartus programming). `basic_computer_board.py --screen-only`
reads all 2400 visible text bytes without reloading or stopping the program.
The Set-2 keyboard sequence typed Ada and Enter; VGA contained Hello Ada!
and the symbol-pinned DMEM marker changed from zero to `0x48454c4f`.

The readbacks also contained old Snake cells. These are retained, not cleaned
away: in the explicitly labeled ASCII view, CP437 DB maps to # and 04 to *;
every other cell is unchanged. Hashes describe these displayed ASCII grids,
not the original CP437 bytes. The final DevOps frame separates passing input/
output checks from this unresolved display-state observation. Packet success
alone does not prove a clean display. UART injection does not test the physical
PS/2 serial receiver. Full Compile remains an explicitly dry-run capture.
Original BASIC firmware, all four RAM file names/sources and the Snake start
screen were restored and verified byte-for-byte. Raw transcripts, backups and
local capture scripts remain ignored evidence.

Validation includes every curated SVG frame hash, all seven CLI asset links,
the source-change excerpt, slide-specific launch locations, terminal
pagination/escaping/modes, wiki generation, and browser playback, keyboard
isolation, seek, replay, focus restoration, mobile layout and reduced motion.

### BASIC Lecture Integration

Named source files in both BASIC lectures, including presenter guides and deep
dives, are explicit links to the corresponding repository file on GitHub main.
They open a new tab with `rel="noopener"`, retaining the lecture slide and
dialog state. The link title includes the full repository path and new-tab
notice. Underlining and keyboard focus make the action discoverable. Code
examples and existing links are not rewritten. Tests validate each source-file
target against the repository and guard the pictured C/BASIC file mapping.

The execution-model lecture's slide 2 deep dive compares the complete C and
BASIC game-rule sources in two independently scrollable, keyboard-focusable
panes (stacked on narrow screens). A crosswalk relates state fields, functions
and BASIC program labels. Embedded code is escaped text, never executed, and
tests require exact parity with the repository files. This compares
`src/sw/runtime/snake_compare_c.c` with `src/sw/assets/snake.bas`, not the
separate editable BASIC-computer Snake.

Both ten-slide BASIC lectures belong to the main series, with no separate
experiments section. They use the dark series palette, diagram-led main slides,
source notes on every slide, and one presenter guide plus a focused deep dive
per slide. The standard hub link, progress bar, previous/next, hash navigation,
keyboard controls and fullscreen remain available.

`frog-basic-learning.css` scopes the BASIC layouts without changing the other
six decks. The existing `frog-vga-learning.js` controller is reused for its
generic template/dialog contract: modal focus, Escape, return focus, and G for
the active guide. `frog-basic-learning.js` adds bounded previous/next stages to
the statement and editor-copy teaching traces. These are illustrative traces,
not a browser interpreter or live FPGA session. Native focused control
activation must not also advance the enclosing presentation.

Recorded FPGA screen/font illustrations and numerical measurements remain
source-backed and explicitly dated. Refactoring the presentation does not claim
a new board test. Desktop slides must fit at 1280x720 and 1366x768; mobile slides
may scroll vertically but keep controls reachable and text free of overlap.
Validate every guide/deep-dive target, all navigation modes, focus restoration,
both teaching traces and nonblank evidence canvases in a browser.

`templates/page.html` owns the semantic shell. `assets/style.css` owns CSS
variables, responsive layout, active/focus states, technical tables/code,
image sizing, light/dark palettes, and print behavior. `assets/site.js` owns the
persistent theme toggle and mobile sidebar. All locations resolve relative to
the generator module, independent of the caller's working directory.

The approved page shell does not include a local `On this page` table-of-contents
panel. Documentation pages use only their hierarchical directory sidebar and
the article consumes the remaining content area. F.R.O.G Overview has neither
a directory sidebar nor a local table of contents; its article uses the full
available content area subject to the shared readable maximum width. The
Presentations hub also omits the directory sidebar and uses the full article
width. At widths of 64rem and above, its nine maintained deck cards form a
compact four-column, three-row grid. Both BASIC decks belong to this same
gallery. The card set and legacy link fit at 1280x720, 1366x768, and 1920x1080
at 100% zoom. Intermediate layouts use two columns; narrow layouts use compact
rows and may scroll to preserve readable text. Each entire card is a native
link with a visible keyboard focus state, concise title, subject description,
and source-derived slide count. No content is clipped or hidden to fit a screen.
The registry must cover every presentation HTML source except the separately
linked legacy proof of concept; a regression catches missing gallery entries.

## Warning And Error Contract

Warnings do not fail generation:

- any #97 main-section README is absent;
- a descendant directory has no recognized introduction;
- a page lacks H1 and uses a derived title;
- an image has empty alt text.

Errors fail dry-run and generation:

- required source, template, or static asset is missing;
- internal link, heading anchor, file, or referenced image is missing;
- image type is unsupported;
- generated output names collide;
- directory-introduction matches are ambiguous;
- Markdown conversion fails;
- navigation lacks a required landing;
- output is outside repository `workdir/`.

Reports include `ok`, inputs, excluded inputs, output, pages, copied assets,
compatibility routes, warnings, errors, and dry-run state. Exit `0` means success; validation or
operational failure returns `1`; argument parsing returns `2`.
Normal text projects that report into the shared human-first summary: dry-run
is `PLANNED`, successful generation is `PASS`, and validation/generation error
is `FAIL`. It names the output directory as the selected artifact only after a
successful non-dry run and never implies board access. The report dictionary
and `-json` shape remain unchanged; dry-run continues to write nothing and has
no detailed report/log path.


## Commands And Automation

```text
python -m pip install -r tools/wiki_creator/requirements.txt
python -m unittest tools.wiki_creator.test_wiki_creator -v
python tools/build/frog_builder.py -wiki_generation -dry_run -json
python tools/build/frog_builder.py -wiki_generation -output workdir/wiki_site
```

Dry-run reports `execution_atlas_sources` and the generated asset name without writing output. Full generation writes the standalone atlas and its dedicated `execution-atlas.html` wrapper beside `index.html`, so generated-reference validation covers the wrapper iframe and the top-level tab.

Pull-request CI runs all four stages on `ubuntu-latest`. Pages installs the same
pinned dependency, invokes the same full-generation command, uploads
`workdir/wiki_site`, and deploys through the existing GitHub Pages actions.
The CI workflow also uploads successful PR output as a seven-day
`wiki-site-<run-id>` review artifact; the artifact is not source control.

## Validation Coverage

Focused fixtures cover approved/excluded discovery, Configuration-to-Project routing, presentation hub/deck publication, recursive pages and
directories, README and BKM introductions, non-clickable directories, exact
navbar order, landing/sidebar behavior, absence of local table-of-contents
panels, canonical acronym labels, absence of published TLDR headings,
user-facing labels, bold/code/tables,
Mermaid transformation, image validation/copy/rewrite/caption behavior, broken
links, duplicate outputs, warnings, output-path safety, and client-side atlas
file rendering. The atlas renderer regression executes the JavaScript used by
the overlay and verifies that representative Python/RTL comments, strings,
numbers, multiline text, blank lines, and HTML-sensitive characters round-trip
without token-placeholder corruption. Atlas curation tests require the selected
set to be unique, materially smaller than fresh `src/dv/` discovery, and
representative of SystemVerilog, JSON, assembly, Python, and Markdown. They also
verify the stable expandable hierarchy, default-open CPU path, role labels,
dependencies, duplicate-path rejection, and absence of the deferred guided-flow
controls and relation DOM.
Real-repository tests
also build and inspect the current corpus without changing its technical content.

## Deferred Work

Issue #94 owns representative visual/design acceptance. Issue #95 owns broad
content and contributor-workflow rollout. Full-site search, previous/next links,
page-type icons, mandatory front matter, a client-side syntax-highlighting
dependency, and local Mermaid grammar validation are optional future work.


## Final University System Overview

`wiki/presentations/frog-system-overview.html` replaces the former nine-slide
brief at the same route. The mentor refinement preserves the established design
and consolidates 45 slides into 30 for a 44-minute-15-second talk, including
selected interactions, BASIC editing, GUI operation and the Wiki transition.
The exact numbered title/semantic-ID contract is maintained in
`wiki/presentations/assets/frog-overview-slides.json`; the English content map
records old-to-new mapping, explicit requests, editorial choices and source
reconciliation. The English demo run-sheet supplies the three-tab operator plan.
No private speaking script or Word export is a deliverable.
The overview stays one of nine maintained gallery entries; preserve every other
lecture and the separate legacy proof-of-concept link.

Each slide has an English/LTR Presenter Guide with four keyboard-accessible tabs:
Explain, Terms / visual, Sources, and Demo / limits. The main explanation is
usually 40–80 words. Main slides and focused Deep Dives are English.
Guides cite the inspected revision; a source link alone is not execution proof.
The local controller provides instruction-hazard, printf journey and 16-row glyph steps,
focused mechanism/source comparisons, a slide index, native dialog focus and
Escape behavior, and keyboard isolation from the overview slide navigator. Semantic hashes are canonical;
legacy-shaped numeric hashes select the new 30-slide route, not old rehearsal numbers.
Nested source/replay layers return focus to the current slide; footprint tabs keep
source size and FPGA resources separate. The workflow has nine stages and three
selectable return-to-fix paths.
Focused controls retain native Space/Enter behavior. G opens the current guide;
F toggles fullscreen when focus is on the slide. The main talk remains readable
without opening optional layers.

The overview reuses five original SVG recordings without modifying their frames
or metadata. Its replay panels display selected original text rows at readable
size, synchronized to the recording timeline. An inline JSON projection retains
selected text rows, original frame metadata and the source SVG hash. The overview
player reads these frames directly, so Play/Pause, seek and restart work on both
file:// and HTTP without iframe access. Other decks keep their shared player. Selections explicitly label omitted
rows and retain the stale Snake text in greeting readbacks. The full original SVG
and metadata remain linked. Host execution, hardware sessions and dry-runs retain
their distinct labels; selected lines are not a new hardware capture.

Desktop main slides must fit 1366x768 and 1920x1080 at 100% browser zoom, also in
browser fullscreen. Review every slide, all step states, guide tabs, Deep Dives
and replay controls. Check hashes, progress, navigation, modal focus restoration,
Escape/Close, reduced motion and console/network errors. Narrow screens may
scroll to retain legible typography. The slide index may scroll; explanatory
Deep Dives remain focused and guides divide content into tabs.

The curated diffable `assets/frog-overview-provenance.json` records the source
revision, code-count definition, authentic report excerpts/hashes, source-match
attribution, clocks/refresh calculation, and unchanged recording provenance.
This issue explicitly promotes that compact evidence metadata as maintained
presentation source. Raw reports, vendor databases, generated sites, incidental
screenshots and review scripts remain ignored `workdir/` output. The narrow
curated-image exception below does not change the atlas or other-deck policies. No new board programming,
firmware load, RAM write or physical capture is part of this presentation change.

Code scale is a reproducible count of nonblank physical lines including comments
in selected tracked RTL, software and DV file types; generated memory-map blocks,
the generated software map header and curated font data are excluded. It is not
an authored-code, complexity or whole-repository count. The report asset gives
precise filters and a reproducible test command. Statistics checks require an
explicit snapshot refresh when the measured source changes.

The FPGA resource snapshot is the authentic 7 September 2026 fit report whose
staged source matches `33ea8f1`, before the latest PS/2 diagnostic. It distinguishes
logical memory bits from allocated M9K capacity, records the external-I/O timing
warning, and makes no ASIC-cell or complete timing-closure claim. Its revision is
an attribution by source comparison, not a SHA recorded by the original report.
The current board clock calculation uses source at `82a6afb`: 50 MHz reference,
25 MHz shared CPU/pixel clock, 800x525 total raster, 59.5238095 Hz refresh.

The AI/GitHub chapter explains bounded delegation, isolated worktrees, aligned
code/specs, checks, PR review and human decisions. It does not claim that agents
ran in parallel on this replacement. The optional diagnostic #269/#270 case retains its
explicit human-approved independent-review exception and distinguishes a
user-reported keyboard result from a captured electrical measurement or proven
root-cause fix. No workflow reference image was supplied for this revision; the
visual implements the brief’s textual sequence and loops. Configured CI is
automatic; AI-assisted review is requested work, not a configured CI job.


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
