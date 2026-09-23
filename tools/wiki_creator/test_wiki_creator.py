from __future__ import annotations

import html
import json
import re
import tempfile
import unittest
from contextlib import contextmanager
from html.parser import HTMLParser
from pathlib import Path

from tools.wiki_creator import wiki_creator as wc


class WikiCreatorTests(unittest.TestCase):
    def test_ps2_setup_matches_board_contract(self):
        deck = (wc.REPO_ROOT / "wiki/presentations/frog-ps2-keyboard-setup.html").read_text()
        qsf = (wc.REPO_ROOT / "src/fpga/rv_cpu/de10_lite/frog_cpu_de10_lite.qsf").read_text()
        self.assertEqual(deck.count("<section class=\"slide"), 8)
        self.assertEqual(deck.count("[Sources]"), 8)
        self.assertIn("Main Circuit: Two Pull-Up Resistors", deck)
        self.assertIn("The Resistors Pull Up, Not Down", deck)
        self.assertNotIn("Preferred: 5 V Keyboard", deck)
        for pin, port in (("V10", "PS2_CLK"), ("W10", "PS2_DAT")):
            self.assertIn(f"set_location_assignment PIN_{pin} -to {port}", qsf)
            self.assertIn(port, deck)
            self.assertIn(pin, deck)
        for boundary in ("Power off", "never 5 V", "No 5 V connection",
                         "not a record of physical keyboard acceptance",
                         "does not validate the physical PS/2"):
            self.assertIn(boundary, deck)

    def test_basic_decks_share_series_learning_contract(self) -> None:
        class Elements(HTMLParser):
            def __init__(self) -> None:
                super().__init__()
                self.elements = []

            def handle_starttag(self, tag, attrs) -> None:
                self.elements.append((tag, dict(attrs)))

        for filename in ("frog-snake-execution-models.html", "frog-basic-computer.html"):
            with self.subTest(deck=filename):
                source = (wc.REPO_ROOT / "wiki/presentations" / filename).read_text(encoding="utf-8")
                parser = Elements()
                parser.feed(source)
                entries = parser.elements
                ids = [attrs["id"] for _, attrs in entries if "id" in attrs]
                self.assertEqual(len(ids), len(set(ids)))
                slides = [attrs for _, attrs in entries if "data-slide" in attrs]
                self.assertEqual(len(slides), 10)
                self.assertEqual(source.count("[Sources]"), 10)
                self.assertEqual(sum("data-walk-step" in attrs for _, attrs in entries), 4)
                templates = {attrs["id"] for tag, attrs in entries if tag == "template"}
                self.assertEqual({slide["data-guide"] for slide in slides}, {f"guide-{i}" for i in range(1, 11)})
                for _, attrs in entries:
                    for key in ("data-guide", "data-deep-dive"):
                        if key in attrs:
                            self.assertIn(attrs[key], templates)
                for control in ("previous", "next", "counter", "progress-bar", "presenter-guide", "fullscreen", "learning-dialog", "learning-dialog-close"):
                    self.assertIn(control, ids)
                for script in ("frog-presentation-series.js", "frog-vga-learning.js", "frog-basic-learning.js"):
                    self.assertIn(f'src="assets/{script}"', source)
                self.assertIn('href="README.md"', source)
                self.assertNotIn("basic-toolbar", source)

    def test_human_report_distinguishes_planned_pass_and_fail(self) -> None:
        base = {
            "output": "workdir/wiki_site",
            "page_url": "https://example.invalid/wiki",
            "pages": [],
            "assets": [],
            "generated_assets": [],
            "warnings": [],
            "errors": [],
        }
        planned = wc.render_report({**base, "ok": True, "dry_run": True})
        passed = wc.render_report({**base, "ok": True, "dry_run": False})
        failed = wc.render_report({
            **base, "ok": False, "dry_run": False,
            "errors": ["broken link"],
        })

        self.assertIn("RESULT: PLANNED", planned)
        self.assertNotIn("RESULT: PASS", planned)
        self.assertIn("ARTIFACT: NOT_APPLICABLE", planned)
        self.assertIn("RESULT: PASS", passed)
        self.assertIn("ARTIFACT: workdir/wiki_site", passed)
        self.assertIn("RESULT: FAIL", failed)

    def test_rendering_does_not_change_machine_report(self) -> None:
        report = {
            "ok": True,
            "dry_run": True,
            "output": "workdir/wiki_site",
            "page_url": "https://example.invalid/wiki",
            "pages": [],
            "assets": [],
            "generated_assets": [],
            "warnings": [],
            "errors": [],
        }
        before = json.dumps(report, sort_keys=True)

        wc.render_report(report)

        self.assertEqual(json.dumps(report, sort_keys=True), before)
        self.assertNotIn("human_summary", report)

    def test_approved_repository_discovery(self) -> None:
        paths = wc.markdown_inputs()
        rels = {path.relative_to(wc.REPO_ROOT).as_posix() for path in paths}
        self.assertIn("wiki/README.md", rels)
        self.assertIn("AGENTS.md", rels)
        self.assertNotIn("README.md", rels)
        self.assertFalse(any(path.startswith(".agents/skills/") for path in rels))
        for root in ("wiki/project/", "wiki/cfg/", "wiki/src/", "wiki/tools/", "wiki/devops/", "wiki/issues/"):
            self.assertTrue(any(path.startswith(root) for path in rels))

    def test_html_sources_are_discovered_and_published_with_diffable_assets(self) -> None:
        extra = {
            "wiki/src/interactive/atlas.html": (
                "<!doctype html><html><head><title>Interactive Atlas</title>"
                '<link rel="stylesheet" href="atlas.css"></head><body>'
                '<a href="../base.md">Source</a>'
                '<img src="diagram.svg" alt="Diagram"><script>window.ready = true;</script>'
                '<h1 id="atlas">Atlas</h1></body></html>'
            ),
            "wiki/src/interactive/atlas.css": "body { color: #123; }\n",
            "wiki/src/interactive/diagram.svg": '<svg xmlns="http://www.w3.org/2000/svg"></svg>\n',
        }
        with self.fixture_repo(extra) as root:
            pages, warnings = wc.collect_pages()
            atlas = next(page for page in pages if page.source and page.source.name == "atlas.html")
            self.assertEqual(atlas.title, "Interactive Atlas")
            self.assertEqual(atlas.output_name, "wiki/src/interactive/atlas.html")
            self.assertIn("atlas", atlas.anchors)
            source_to_output = {page.source: page.output_name for page in pages if page.source}
            errors, assets = wc.validate_html_sources(root, source_to_output)
            self.assertEqual(errors, [])
            self.assertEqual(
                set(assets.values()),
                {"wiki/src/interactive/atlas.css", "wiki/src/interactive/diagram.svg"},
            )
            rendered = wc.render_html_source(atlas.source, atlas.output_name, source_to_output)
            self.assertIn('href="../../../wiki-src-base.html"', rendered)
            self.assertIn("window.ready = true", rendered)

    def test_html_sources_reject_raster_or_missing_assets(self) -> None:
        with self.fixture_repo({
            "wiki/src/bad.html": '<title>Bad</title><img src="snapshot.png"><script src="missing.js"></script>',
            "wiki/src/snapshot.png": "not-a-text-source",
        }) as root:
            pages, _ = wc.collect_pages()
            source_to_output = {page.source: page.output_name for page in pages if page.source}
            errors, _ = wc.validate_html_sources(root, source_to_output)
            self.assertTrue(any("non-diffable HTML asset" in error for error in errors))
            self.assertTrue(any("broken HTML reference" in error for error in errors))

    def test_only_overview_can_publish_the_curated_images(self) -> None:
        from tools.wiki_creator.html_source import CURATED_OVERVIEW_IMAGES, OVERVIEW_SOURCE
        images = {path: "fixture-image" for path in CURATED_OVERVIEW_IMAGES}
        links = ''.join(f'<img src="assets/{Path(path).name}">' for path in images)
        with self.fixture_repo({**images, OVERVIEW_SOURCE: '<title>Overview</title>' + links}) as root:
            source = root / OVERVIEW_SOURCE
            errors, assets = wc.validate_html_sources(root, {source: OVERVIEW_SOURCE})
            self.assertEqual(errors, [])
            self.assertEqual(set(assets.values()), set(images))
            source.write_text(links + '<img src="assets/unapproved.png">', encoding="utf-8")
            (source.parent / "assets/unapproved.png").write_bytes(b"fixture")
            errors, _ = wc.validate_html_sources(root, {source: OVERVIEW_SOURCE})
            self.assertEqual(len(errors), 1)
            self.assertIn("non-diffable HTML asset", errors[0])
            other = source.with_name("another-deck.html")
            other.write_text(links, encoding="utf-8")
            errors, assets = wc.validate_html_sources(root, {other: "another-deck.html"})
            self.assertEqual(len(errors), len(images))
            self.assertFalse(assets)

    def test_published_pages_use_introductory_prose_without_tldr_headings(self) -> None:
        published = wc.markdown_inputs()
        offenders = [
            path.relative_to(wc.REPO_ROOT).as_posix()
            for path in published
            if "## TLDR" in path.read_text(encoding="utf-8")
        ]
        self.assertEqual(offenders, [])

    def test_canonical_directory_presentation_labels(self) -> None:
        expected = {
            "de10_lite": "DE10-Lite",
            "dv": "DV",
            "fpga": "FPGA",
            "rtl": "RTL",
            "MAS": "MAS",
            "sw": "Software",
            "tb": "TB",
            "uart-cli": "UART CLI",
            "uart-gui": "UART GUI",
            "platform-stack": "Platform Stack",
        }
        for source, label in expected.items():
            with self.subTest(source=source):
                self.assertEqual(wc._presentation_label(source), label)

        pages, _ = wc.collect_pages()
        trees, virtual, warnings, errors = wc.build_trees(pages)
        self.assertFalse(errors)
        pages.extend(virtual)
        self.assertEqual(trees["Source"].children["dv"].name, "DV")
        self.assertEqual(trees["Source"].children["fpga"].name, "FPGA")
        self.assertEqual(trees["Source"].children["fpga"].children["de10_lite"].name, "DE10-Lite")
        rtl = trees["Source"].children["rtl"]
        self.assertEqual(rtl.name, "RTL")
        self.assertEqual(rtl.children["mas"].name, "MAS")
        self.assertEqual(trees["Tools"].children["uart-cli"].name, "UART CLI")
        self.assertEqual(trees["Tools"].children["uart-gui"].name, "UART GUI")
        self.assertEqual(trees["Source"].children["sw"].name, "Software")
        self.assertEqual(trees["Source"].children["dv"].children["tb"].name, "TB")

        dv_intro = trees["Source"].children["dv"].introduction
        self.assertIsNotNone(dv_intro)
        dv_breadcrumbs = wc.breadcrumbs_html(dv_intro, pages, trees)
        self.assertEqual(dv_breadcrumbs.count(">DV<"), 1)

        config_page = next(page for page in pages if page.source and page.source.as_posix().endswith("wiki/cfg/memory-map.md"))
        self.assertEqual((config_page.section, config_page.tree_group), ("Project", "Configuration"))
        config_breadcrumbs = wc.breadcrumbs_html(config_page, pages, trees)
        self.assertIn(">Project</a>", config_breadcrumbs)
        self.assertIn("Configuration", config_breadcrumbs)

        uart_cli_page = next(page for page in pages if page.source and page.source.as_posix().endswith("wiki/tools/uart-cli/PRD.md"))
        breadcrumbs = wc.breadcrumbs_html(uart_cli_page, pages, trees)
        self.assertIn(">UART CLI<span", breadcrumbs)
        self.assertNotIn(">Uart Cli<span", breadcrumbs)

    def test_real_site_contract_and_warnings(self) -> None:
        with tempfile.TemporaryDirectory(dir=wc.REPO_ROOT / "workdir") as temp:
            report = wc.build_site(Path(temp), dry_run=True)
        self.assertTrue(report["ok"], report["errors"])
        self.assertEqual(report["excluded_inputs"], ["README.md", ".agents/skills/**/SKILL.md"])
        self.assertEqual(report["generated_assets"], ["frog-execution-atlas.html"])
        self.assertGreaterEqual(len(report["execution_atlas_sources"]), 60)
        for section in ("project", "src", "devops", "issues"):
            self.assertFalse(any(
                f"wiki/{section}/README.md" in item for item in report["warnings"]
            ))

    def test_full_generation_navigation_and_rendering(self) -> None:
        output = wc.REPO_ROOT / "workdir" / "wiki_test_site"
        try:
            report = wc.build_site(output, dry_run=False)
            self.assertTrue(report["ok"], report["errors"])
            landing = (output / "index.html").read_text(encoding="utf-8")
            atlas = (output / "frog-execution-atlas.html").read_text(encoding="utf-8")
            atlas_page = (output / "execution-atlas.html").read_text(encoding="utf-8")
            presentations = (output / "wiki-presentations-readme.html").read_text(encoding="utf-8")
            deck_names = (
                "frog-system-overview.html",
                "frog-chip-design.html",
                "frog-devops-engineering-infrastructure.html",
                "frog-cpu-software-stack.html",
                "frog-vga-architecture.html",
                "frog-stdio-hardware-software-architecture.html",
            )
            presentation_decks = {
                name: (output / "wiki" / "presentations" / name).read_text(encoding="utf-8")
                for name in deck_names
            }
            slide_counts = {
                "frog-system-overview.html": 30,
                "frog-chip-design.html": 12,
                "frog-devops-engineering-infrastructure.html": 15,
                "frog-cpu-software-stack.html": 10,
                "frog-stdio-hardware-software-architecture.html": 11,
                "frog-vga-architecture.html": 10,
            }
            series_css = (output / "wiki" / "presentations" / "assets" / "frog-presentation-series.css").read_text(encoding="utf-8")
            series_js = (output / "wiki" / "presentations" / "assets" / "frog-presentation-series.js").read_text(encoding="utf-8")
            overview_css = (output / "wiki" / "presentations" / "assets" / "frog-system-overview.css").read_text(encoding="utf-8")
            overview_js = (output / "wiki" / "presentations" / "assets" / "frog-system-overview.js").read_text(encoding="utf-8")
            stdio_css = (output / "wiki" / "presentations" / "assets" / "frog-stdio-learning.css").read_text(encoding="utf-8")
            stdio_js = (output / "wiki" / "presentations" / "assets" / "frog-stdio-learning.js").read_text(encoding="utf-8")
            vga_css = (output / "wiki" / "presentations" / "assets" / "frog-vga-learning.css").read_text(encoding="utf-8")
            vga_js = (output / "wiki" / "presentations" / "assets" / "frog-vga-learning.js").read_text(encoding="utf-8")
            architecture = (output / "wiki-project-system-architecture.html").read_text(encoding="utf-8")
            rtl_has = (output / "wiki-src-rtl-has.html").read_text(encoding="utf-8")
            devops_bkm = (output / "wiki-devops-bkm-gh.html").read_text(encoding="utf-8")
            agents = (output / "agents.html").read_text(encoding="utf-8")
            tools = (output / "wiki-tools-bkm-tools.html").read_text(encoding="utf-8")
            project_intro = (output / "wiki-project-readme.html").read_text(encoding="utf-8")
            source_intro = (output / "wiki-src-readme.html").read_text(encoding="utf-8")
            devops_intro = (output / "wiki-devops-readme.html").read_text(encoding="utf-8")
            issues_intro = (output / "wiki-issues-readme.html").read_text(encoding="utf-8")
            redirect = (output / "wiki-readme.html").read_text(encoding="utf-8")
            expected = ["F.R.O.G Overview", "Execution Atlas", "Presentations", "Project", "Source", "Tools", "Agents", "GitHub"]
            positions = [landing.index(f">{label}<") for label in expected]
            self.assertEqual(positions, sorted(positions))
            self.assertNotIn('id="sidebar"', landing)
            self.assertNotIn("On this page", landing)
            self.assertIn('<div class="site-layout">', landing)
            self.assertIn('href="https://github.com/amichai-bd/frog-bui"', landing)
            self.assertNotIn(">README.md<", landing)
            self.assertNotIn(">AGENTS.md<", landing)
            self.assertIn('href="wiki-tools-bkm-tools.html">Tools</a>', landing)
            self.assertIn('href="wiki-project-readme.html">Project</a>', landing)
            self.assertIn('href="wiki-src-readme.html">Source</a>', landing)
            self.assertIn("<table>", landing)
            self.assertNotIn('class="execution-atlas-frame"', landing)
            self.assertNotIn('src="frog-execution-atlas.html"', landing)
            self.assertIn('href="execution-atlas.html">Execution Atlas</a>', landing)
            self.assertIn('id="atlas-expand"', atlas_page)
            self.assertIn('id="atlas-viewer"', atlas_page)
            self.assertIn('id="atlas-exit"', atlas_page)
            self.assertIn('src="frog-execution-atlas.html"', atlas_page)
            self.assertIn('href="wiki-presentations-readme.html">Presentations</a>', landing)
            self.assertNotIn('id="sidebar"', presentations)
            self.assertIn('<div class="site-layout presentations-layout">', presentations)
            self.assertIn('<main id="article" class="article-shell presentations-shell">', presentations)
            self.assertEqual(presentations.count('<a class="presentation-card presentation-card--'), 9)
            gallery_counts = [wc._presentation_slide_count(wc.REPO_ROOT / "wiki/presentations" / entry[3]) for entry in wc.PRESENTATION_SERIES]
            for count in set(gallery_counts):
                expected_cards = gallery_counts.count(count)
                self.assertEqual(presentations.count(f'<span>{count} slides</span>'), expected_cards)
            presentation_root = wc.REPO_ROOT / "wiki/presentations"
            deck_files = {p.relative_to(presentation_root).as_posix() for p in presentation_root.rglob("*.html")}
            self.assertEqual({entry[3] for entry in wc.PRESENTATION_SERIES}, deck_files - {"frog-platform-poc.html"})
            for entry in wc.PRESENTATION_SERIES:
                self.assertEqual(presentations.count(f'href="wiki/presentations/{entry[3]}"'), 1)
            self.assertNotIn("Software Experiments", presentations)
            self.assertNotIn("<iframe", presentations)
            for name, title in (
                ("frog-system-overview.html", "FROG System Overview"),
                ("frog-chip-design.html", "Chip Design"),
                ("frog-devops-engineering-infrastructure.html", "Build &amp; Deployment"),
                ("frog-cpu-software-stack.html", "CPU Software Stack"),
                ("frog-vga-architecture.html", "VGA Architecture"),
                ("frog-stdio-hardware-software-architecture.html", "Keyboard &amp; Text I/O"),
                ("frog-snake-execution-models.html", "C vs. BASIC Snake"),
                ("frog-basic-computer.html", "The BASIC Computer"),
            ):
                self.assertIn(f'href="wiki/presentations/{name}"', presentations)
                self.assertIn(title, presentations)
            self.assertIn('href="wiki/presentations/frog-platform-poc.html"', presentations)
            for name, deck in presentation_decks.items():
                expected_count = slide_counts[name]
                self.assertEqual(deck.count('<section class="slide'), expected_count, name)
                self.assertEqual(deck.count('<aside class="speaker-notes">[Sources]'), expected_count, name)
                self.assertIn('href="assets/frog-presentation-series.css"', deck)
                self.assertIn('src="assets/frog-system-overview.js"' if name == "frog-system-overview.html"
                              else 'src="assets/frog-presentation-series.js"', deck)
                self.assertIn('id="previous"', deck)
                self.assertIn('id="next"', deck)
                self.assertIn('id="counter"', deck)
                self.assertIn('id="progress-bar"', deck)
                self.assertIn('id="fullscreen"', deck)
                self.assertIn('href="../../wiki-presentations-readme.html"', deck)
                if name != "frog-system-overview.html":
                    self.assertNotIn("<img", deck)
            self.assertNotIn("frog-autonomous-ai-loop.html", presentations)
            self.assertNotIn("Autonomous AI-to-FPGA Loop", presentations)
            overview_deck = presentation_decks["frog-system-overview.html"]
            guide_targets = re.findall(r'data-guide="([^"]+)"', overview_deck)
            guide_templates = set(re.findall(r'<template id="(guide-[^"]+)"', overview_deck))
            deep_dive_targets = re.findall(r'data-deep-dive="([^"]+)"', overview_deck)
            deep_dive_templates = set(re.findall(r'<template id="(deep-[^"]+)"', overview_deck))
            document_ids = re.findall(r'\sid="([^"]+)"', overview_deck)
            self.assertEqual(len(guide_targets), 30)
            self.assertEqual(set(guide_targets), guide_templates)
            self.assertEqual(len(deep_dive_templates), 70)
            self.assertEqual(set(deep_dive_targets), deep_dive_templates)
            self.assertEqual(len(document_ids), len(set(document_ids)))
            self.assertIn("Building a Complete Computer on an FPGA", overview_deck)
            self.assertIn("FROG Project Summary: Built, Demonstrated and Learned", overview_deck)
            self.assertIn('aria-valuemax="30"', overview_deck)
            self.assertIn('id="learning-dialog"', overview_deck)
            self.assertIn('id="presenter-guide"', overview_deck)
            self.assertIn('href="assets/frog-system-overview.css"', overview_deck)
            self.assertIn('src="assets/frog-system-overview.js"', overview_deck)
            self.assertNotIn("Autonomous AI-to-FPGA Loop", overview_deck)
            self.assertIn("showModal", overview_js)
            self.assertIn("dataset.deepDive", overview_js)
            self.assertIn("returnFocus", overview_js)
            self.assertIn("#learning-dialog", overview_css)
            from tools.wiki_creator.html_source import CURATED_OVERVIEW_IMAGES
            for image_path in CURATED_OVERVIEW_IMAGES:
                self.assertEqual((output / image_path).read_bytes(),
                                 (wc.REPO_ROOT / image_path).read_bytes())
            stdio_deck = presentation_decks["frog-stdio-hardware-software-architecture.html"]
            self.assertEqual(stdio_deck.count('class="presenter-guide"'), 11)
            self.assertGreaterEqual(stdio_deck.count('data-deep-dive="'), 12)
            self.assertIn('id="learning-dialog"', stdio_deck)
            self.assertIn('id="presenter-guide"', stdio_deck)
            self.assertIn('href="assets/frog-stdio-learning.css"', stdio_deck)
            self.assertIn('src="assets/frog-stdio-learning.js"', stdio_deck)
            self.assertIn('data-title="Deep Dive · The real frog_printf call chain"', stdio_deck)
            self.assertIn('data-title="Deep Dive · Line collection and typed parsing"', stdio_deck)
            self.assertIn('data-title="Deep Dive · Walk a complete real program"', stdio_deck)
            self.assertIn('src/sw/runtime/hello_name_minimal.c', stdio_deck)
            self.assertIn('Learning challenge: what would Hebrew require?', stdio_deck)
            self.assertIn('showModal', stdio_js)
            self.assertIn('dataset.deepDive', stdio_js)
            self.assertIn('.learning-dialog', stdio_css)
            vga_deck = presentation_decks["frog-vga-architecture.html"]
            vga_guide_targets = re.findall(r'data-guide="([^"]+)"', vga_deck)
            vga_guide_templates = set(re.findall(
                r'<template class="presenter-guide" id="([^"]+)"', vga_deck
            ))
            vga_deep_dive_targets = re.findall(r'data-deep-dive="([^"]+)"', vga_deck)
            vga_deep_dive_templates = set(re.findall(
                r'<template class="deep-dive" id="([^"]+)"', vga_deck
            ))
            vga_document_ids = re.findall(r'\sid="([^"]+)"', vga_deck)
            self.assertEqual(len(vga_guide_targets), 10)
            self.assertEqual(set(vga_guide_targets), vga_guide_templates)
            self.assertEqual(len(vga_deep_dive_targets), 5)
            self.assertEqual(set(vga_deep_dive_targets), vga_deep_dive_templates)
            self.assertEqual(len(vga_document_ids), len(set(vga_document_ids)))
            for deep_dive_title in (
                "Real Text RAM Access",
                "Font RAM Stores One Row Byte",
                "How 0x41 'A' Is Stored",
                "Maintained Font Source versus Generated Font MIF",
                "From Glyph Row to Pixel",
            ):
                self.assertIn(f">{deep_dive_title}</button>", vga_deck)
                self.assertIn(f'data-title="Deep Dive · {deep_dive_title}"', vga_deck)
            for title in (
                "FROG VGA Architecture",
                "VGA Requires a Continuous Pixel Stream",
                "The FROG VGA Subsystem",
                "What the VGA Memories Store",
                "One Character in FROG Memory",
                "From Screen Coordinates to a Glyph Row",
                "From One Glyph Bit to RGB",
                "Timing and Data Must Stay Aligned",
                "Font Initialization and Runtime Rendering",
                "One ‘A’, End to End",
            ):
                self.assertIn(title, vga_deck)
            for guide_section in (
                "Purpose",
                "Suggested opening sentence",
                "Explanation order",
                "Definitions",
                "How to read the visual",
                "Transition from previous",
                "Transition to next",
                "Real source evidence",
                "Likely audience questions",
                "Do not explain live unless asked",
            ):
                self.assertEqual(vga_deck.count(f"<h3>{guide_section}</h3>"), 10)
            self.assertIn('href="assets/frog-vga-learning.css"', vga_deck)
            self.assertIn('src="assets/frog-vga-learning.js"', vga_deck)
            self.assertIn('aria-valuemax="10"', vga_deck)
            self.assertIn("Font RAM byte offset</strong><code>0x412", vga_deck)
            self.assertIn("MIF word address</strong><code>0x104", vga_deck)
            self.assertIn("Mapped byte address</strong><code>0x20002412", vga_deck)
            self.assertIn("0104 : 24180000;", vga_deck)
            self.assertIn("The VGA hardware does not open the MIF for every pixel.", vga_deck)
            self.assertIn("showModal", vga_js)
            self.assertIn("dataset.deepDive", vga_js)
            self.assertIn("returnFocus", vga_js)
            self.assertIn('.learning-dialog', vga_css)
            self.assertIn("ArrowRight", series_js)
            self.assertIn("PageDown", series_js)
            self.assertIn('event.key === "Home"', series_js)
            self.assertIn('event.key === "End"', series_js)
            self.assertIn("requestFullscreen", series_js)
            self.assertIn("@media (max-width: 52rem)", series_css)
            self.assertNotIn("FROG_CODE_TEMPLATES", atlas)
            self.assertIn('data-file="tools/build/memory_map.py"', atlas)
            self.assertIn('data-file="src/rtl/rv_cpu/rv_uart_host_ctrl.sv"', atlas)
            self.assertIn('data-file="src/rtl/uart_ctrl/uart_ctrl_packet_rx.sv"', atlas)
            current_memory_map = (wc.REPO_ROOT / "tools/build/memory_map.py").read_text(encoding="utf-8")
            self.assertIn(html.escape(current_memory_map, quote=False), atlas)

            for pilot in (architecture, rtl_has, devops_bkm):
                self.assertIn('<div class="site-layout with-sidebar">', pilot)
                self.assertIn('class="sidebar-toggle"', pilot)
                self.assertIn('aria-controls="sidebar"', pilot)
                self.assertIn('<nav class="breadcrumbs" aria-label="Breadcrumbs">', pilot)
                self.assertIn("<table>", pilot)
            self.assertIn('href="wiki-project-readme.html">Project</a>', architecture)
            self.assertIn('href="wiki-src-readme.html">Source</a>', rtl_has)
            self.assertIn('href="agents.html">Agents</a>', devops_bkm)
            self.assertIn('href="wiki-devops-readme.html">DevOps</a>', devops_bkm)
            self.assertIn('class="language-text"', rtl_has)
            self.assertIn("<strong>", devops_bkm)

            generated_css = (output / "style.css").read_text(encoding="utf-8")
            generated_js = (output / "site.js").read_text(encoding="utf-8")
            self.assertIn('content: " ↗"', generated_css)
            self.assertIn("a:focus-visible, button:focus-visible, summary:focus-visible", generated_css)
            self.assertIn("@media (max-width: 48rem)", generated_css)
            self.assertIn("#sidebar.open { display: block; }", generated_css)
            self.assertIn(".site-layout.presentations-layout { min-height: 0; }", generated_css)
            self.assertIn(".presentations-shell { padding-block: var(--space-3); }", generated_css)
            self.assertIn(".presentation-card:hover, .presentation-card:focus-visible", generated_css)
            self.assertIn(".presentation-gallery { grid-template-columns: repeat(4, minmax(0, 1fr)); }", generated_css)
            self.assertIn(".presentation-gallery { grid-template-columns: repeat(2, minmax(0, 1fr)); }", generated_css)
            self.assertIn('sidebarButton.setAttribute("aria-expanded", String(open))', generated_js)
            self.assertIn('atlasViewer.classList.toggle("is-expanded", expanded)', generated_js)
            self.assertIn('event.key === "Escape"', generated_js)
            self.assertNotIn("requestFullscreen", generated_js)
            self.assertNotIn("exitFullscreen", generated_js)
            self.assertIn("<strong>", agents)
            self.assertIn("DevOps", agents)
            self.assertIn("Git Issues", agents)
            self.assertEqual(agents.count('id="sidebar"'), 1)
            self.assertIn('<div class="site-layout with-sidebar">', agents)
            self.assertNotIn("On this page", agents)
            self.assertNotIn('class="page-toc"', agents)
            self.assertNotIn("Project</summary>", agents)
            self.assertNotIn("class=\"source\"", agents)
            self.assertNotIn('>Tool Best Known Methodology</a></li>', tools)
            for rendered, heading in (
                (project_intro, "Project"), (source_intro, "Source"),
                (devops_intro, "DevOps"), (issues_intro, "Git Issues"),
            ):
                article = rendered.split('<article class="article">', 1)[1].split("</article>", 1)[0]
                self.assertIn(f">{heading}</h1>", article)
                self.assertNotIn(">README.md<", rendered)
            page_sources = {page["source"] for page in report["pages"] if page["source"]}
            expected_sources = {
                path.relative_to(wc.REPO_ROOT).as_posix()
                for path in wc.markdown_inputs()
            }
            self.assertEqual(page_sources, expected_sources)
            page_outputs = {page["output"] for page in report["pages"]}
            self.assertIn("wiki-project-dictionary.html", page_outputs)
            self.assertIn("wiki-src-sw-platform-stack-csr-and-traps.html", page_outputs)
            self.assertNotIn("wiki-readme.html", {page["output"] for page in report["pages"]})
            self.assertEqual(report["compatibility_routes"], [{"output": "wiki-readme.html", "target": "index.html"}])
            self.assertIn('<link rel="canonical" href="index.html">', redirect)
            self.assertIn('<meta http-equiv="refresh" content="0; url=index.html">', redirect)
            self.assertIn('<a href="index.html">F.R.O.G Overview</a>', redirect)
            self.assertNotIn('class="top-nav"', redirect)
            self.assertNotIn('class="article"', redirect)
            for generated_page in report["pages"]:
                generated_html = (output / generated_page["output"]).read_text(encoding="utf-8")
                self.assertNotIn('class="page-toc"', generated_html)
                self.assertNotIn('aria-label="On this page"', generated_html)
            self.assertEqual(agents.count("<aside"), 1)
            self.assertIn('<aside id="sidebar" aria-label="Section navigation">', agents)
        finally:
            if output.exists():
                import shutil
                shutil.rmtree(output)

    def test_markdown_features(self) -> None:
        with self.fixture_repo({"wiki/src/README.md": "# Source\n\n**bold** and *italic*.\n\n```systemverilog\nmodule x;\nendmodule\n```\n\n| A | B |\n|---|---|\n| 1 | 2 |\n\n> quote\n\n- [x] done\n- [ ] open\n\n---\n"}) as root:
            pages, _ = wc.collect_pages()
            trees, virtual, _, errors = wc.build_trees(pages)
            self.assertFalse(errors)
            pages.extend(virtual)
            page = next(item for item in pages if item.source == root / "wiki/src/README.md")
            body = wc.render_markdown(page, {p.source: p for p in pages if p.source}, {})
            self.assertIn("<strong>bold</strong>", body)
            self.assertIn("<em>italic</em>", body)
            self.assertIn('class="language-systemverilog"', body)
            self.assertIn("<table>", body)
            self.assertIn("<blockquote>", body)
            self.assertIn('type="checkbox" checked disabled', body)
            self.assertIn("<hr", body)

    def test_mermaid_integration(self) -> None:
        with self.fixture_repo({"wiki/src/README.md": "# Source\n\n```mermaid\ngraph TD\n A-->B\n```\n"}):
            pages, _ = wc.collect_pages()
            page = next(p for p in pages if p.source and p.source.name == "README.md" and p.tree_group == "Source")
            body = wc.render_markdown(page, {p.source: p for p in pages if p.source}, {})
            self.assertIn('<pre class="mermaid">', body)
            template = (wc.TOOL_ROOT / "templates/page.html").read_text(encoding="utf-8")
            self.assertIn("mermaid@11.16.0", template)
            self.assertIn('securityLevel: "strict"', template)

    def test_recursive_fixture_and_introductions(self) -> None:
        extra = {
            "wiki/project/README.md": "# Project Home\n",
            "wiki/project/new_area/README.md": "# New Area\n",
            "wiki/project/new_area/new_page.md": "# New Page\n",
            "wiki/src/rtl/BKM-RTL.md": "# RTL Intro\n",
            "wiki/src/rtl/deep.md": "# Deep Page\n",
            "wiki/tools/BKM-tools.md": "# Tools\n",
        }
        with self.fixture_repo(extra):
            pages, _ = wc.collect_pages()
            trees, virtual, warnings, errors = wc.build_trees(pages)
            self.assertFalse(errors)
            project = trees["Project"]
            self.assertEqual(project.introduction.title, "Project Home")
            new_area = project.children["new_area"]
            self.assertEqual(new_area.introduction.title, "New Area")
            self.assertEqual([page.title for page in new_area.pages], ["New Page"])
            rtl = trees["Source"].children["rtl"]
            self.assertEqual(rtl.introduction.title, "RTL Intro")
            self.assertNotIn(rtl.introduction, rtl.pages)
            self.assertFalse(any(page.title == "New Area" for page in new_area.pages))

    def test_source_introduction_precedence_fallback_and_missing_behavior(self) -> None:
        extra = {
            "wiki/src/dv/BKM-dv.md": "# DV\n",
            "wiki/src/dv/regression/README.md": "# Regression Overview\n",
            "wiki/src/dv/regression/level0.md": "# Level 0 Fast Regression\n",
            "wiki/src/rtl/BKM-RTL.md": "# RTL\n",
            "wiki/src/mixed/README.md": "# Mixed Overview\n",
            "wiki/src/mixed/BKM-mixed.md": "# Mixed Methodology\n",
            "wiki/src/plain/page.md": "# Plain Page\n",
        }
        with self.fixture_repo(extra):
            pages, _ = wc.collect_pages()
            trees, virtual, warnings, errors = wc.build_trees(pages)
            self.assertFalse(errors)
            pages.extend(virtual)

            regression = trees["Source"].children["dv"].children["regression"]
            self.assertEqual(regression.introduction.title, "Regression Overview")
            self.assertEqual([page.title for page in regression.pages], ["Level 0 Fast Regression"])

            rtl = trees["Source"].children["rtl"]
            self.assertEqual(rtl.introduction.title, "RTL")

            mixed = trees["Source"].children["mixed"]
            self.assertEqual(mixed.introduction.title, "Mixed Overview")
            self.assertEqual([page.title for page in mixed.pages], ["Mixed Methodology"])

            plain = trees["Source"].children["plain"]
            self.assertIsNone(plain.introduction)
            self.assertTrue(any("wiki/src/plain" in warning and "non-clickable" in warning for warning in warnings))

    def test_regression_landing_navigation_breadcrumbs_and_routes(self) -> None:
        pages, _ = wc.collect_pages()
        trees, virtual, warnings, errors = wc.build_trees(pages)
        self.assertFalse(errors)
        pages.extend(virtual)

        regression = trees["Source"].children["dv"].children["regression"]
        landing = regression.introduction
        self.assertIsNotNone(landing)
        self.assertEqual(landing.source, (wc.REPO_ROOT / "wiki/src/dv/regression/README.md").resolve())
        self.assertEqual(landing.output_name, "wiki-src-dv-regression-readme.html")
        self.assertNotIn(landing, regression.pages)

        level0 = next(page for page in regression.pages if page.source and page.source.name == "level0.md")
        self.assertEqual(level0.title, "Level 0 Fast Regression")
        self.assertEqual(level0.output_name, "wiki-src-dv-regression-level0.html")

        landing_sidebar = wc.sidebar_html(landing, trees)
        self.assertIn('<details open><summary><a class="tree-directory active" href="wiki-src-dv-regression-readme.html">Regression</a>', landing_sidebar)
        self.assertNotIn('class="tree-page active" href="wiki-src-dv-regression-readme.html"', landing_sidebar)
        child_sidebar = wc.sidebar_html(level0, trees)
        self.assertIn('<details open><summary><a class="tree-directory" href="wiki-src-dv-regression-readme.html">Regression</a>', child_sidebar)
        self.assertIn('class="tree-page active" href="wiki-src-dv-regression-level0.html">Level 0 Fast Regression</a>', child_sidebar)

        landing_breadcrumbs = wc.breadcrumbs_html(landing, pages, trees)
        self.assertIn("DV<span", landing_breadcrumbs)
        self.assertIn("Regression<span", landing_breadcrumbs)
        self.assertIn(">Regression Overview<", landing_breadcrumbs)
        child_breadcrumbs = wc.breadcrumbs_html(level0, pages, trees)
        self.assertIn("Regression<span", child_breadcrumbs)
        self.assertIn(">Level 0 Fast Regression<", child_breadcrumbs)

    def test_directory_without_introduction_is_non_clickable(self) -> None:
        with self.fixture_repo({"wiki/tools/BKM-tools.md": "# Tools\n", "wiki/tools/plain/page.md": "# Page\n"}):
            pages, _ = wc.collect_pages()
            trees, virtual, warnings, errors = wc.build_trees(pages)
            self.assertFalse(errors)
            node = trees["Tools"].children["plain"]
            self.assertIsNone(node.introduction)
            markup = wc._tree_html(trees["Tools"], node.pages[0], True)
            self.assertIn('<span class="tree-directory">Plain</span>', markup)
            self.assertTrue(any("non-clickable" in warning for warning in warnings))

    def test_images_are_validated_rewritten_and_copied(self) -> None:
        extra = {
            "wiki/src/README.md": "# Source\n\n![Block diagram](img/block.svg \"Caption\")\n",
            "wiki/src/img/block.svg": "<svg xmlns=\"http://www.w3.org/2000/svg\"></svg>\n",
        }
        with self.fixture_repo(extra):
            pages, _ = wc.collect_pages()
            errors, warnings, assets = wc.validate_references(pages)
            self.assertFalse(errors)
            self.assertEqual(len(assets), 1)
            page = next(p for p in pages if p.source and p.source.name == "README.md" and p.tree_group == "Source")
            body = wc.render_markdown(page, {p.source: p for p in pages if p.source}, assets)
            self.assertIn('src="assets/wiki/src/img/block.svg"', body)
            self.assertIn("<figcaption>Caption</figcaption>", body)

    def test_missing_image_and_broken_link_fail(self) -> None:
        extra = {"wiki/src/README.md": "# Source\n\n![Missing](missing.png)\n\n[Broken](missing.md)\n"}
        with self.fixture_repo(extra):
            pages, _ = wc.collect_pages()
            errors, _, _ = wc.validate_references(pages)
            self.assertTrue(any("missing image" in error for error in errors))
            self.assertTrue(any("broken internal link" in error for error in errors))

    def test_duplicate_output_fails(self) -> None:
        with self.fixture_repo({"wiki/src/a-b.md": "# One\n", "wiki/src/a_b.md": "# Two\n"}):
            with self.assertRaisesRegex(ValueError, "duplicate generated output"):
                wc.collect_pages()

    def test_output_path_guard(self) -> None:
        with self.assertRaisesRegex(ValueError, "output must be under"):
            wc._assert_output_location(wc.REPO_ROOT / "docs")

    def test_generated_navigation_missing_page_fails(self) -> None:
        with tempfile.TemporaryDirectory(dir=wc.REPO_ROOT / "workdir") as temp:
            output = Path(temp)
            (output / "index.html").write_text('<a href="missing.html">Missing</a>', encoding="utf-8")
            self.assertIn("missing.html", wc.validate_generated_site(output)[0])

    def test_compatibility_redirect_is_content_free(self) -> None:
        redirect = wc.compatibility_redirect_html("index.html")
        self.assertEqual(redirect.count("index.html"), 3)
        self.assertIn('rel="canonical"', redirect)
        self.assertIn('http-equiv="refresh"', redirect)
        self.assertIn("F.R.O.G Overview", redirect)
        self.assertNotIn("<article", redirect)
        self.assertNotIn("<nav", redirect)

    @contextmanager
    def fixture_repo(self, extra: dict[str, str]):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            baseline = {
                "wiki/README.md": "# Overview\n",
                "AGENTS.md": "# Agents\n",
                "wiki/project/base.md": "# Base\n",
                "wiki/cfg/base.md": "# Configuration\n",
                "wiki/presentations/README.md": "# Presentations\n",
                "wiki/src/base.md": "# Base\n",
                "wiki/tools/BKM-tools.md": "# Tools\n",
                "wiki/devops/base.md": "# Base\n",
                "wiki/issues/base.md": "# Base\n",
            }
            baseline.update(extra)
            for name, content in baseline.items():
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content, encoding="utf-8")
            old = (wc.REPO_ROOT, wc.APPROVED_ROOTS, wc.REQUIRED_INPUTS)
            wc.REPO_ROOT = root
            wc.APPROVED_ROOTS = {
                "Project": root / "wiki/project", "Configuration": root / "wiki/cfg",
                "Presentations": root / "wiki/presentations",
                "Source": root / "wiki/src", "Tools": root / "wiki/tools",
                "DevOps": root / "wiki/devops", "Git Issues": root / "wiki/issues",
            }
            wc.REQUIRED_INPUTS = [root / "wiki/README.md", root / "AGENTS.md", *wc.APPROVED_ROOTS.values()]
            try:
                yield root
            finally:
                wc.REPO_ROOT, wc.APPROVED_ROOTS, wc.REQUIRED_INPUTS = old


if __name__ == "__main__":
    unittest.main()
