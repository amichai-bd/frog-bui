from __future__ import annotations

import html
import json
import shutil
import subprocess
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path

from tools.wiki_creator.execution_atlas import (
    CODE_TEMPLATES_MARKER,
    DV_SECTIONS,
    DV_FILE_MAP_MARKER,
    curated_dv_sources,
    discover_dv_sources,
    render_execution_atlas,
)


TEMPLATE_PATH = Path(__file__).parent / "templates" / "frog-execution-atlas.html"
RENDERER_START = "// FROG_ATLAS_FILE_RENDERER_START"
RENDERER_END = "// FROG_ATLAS_FILE_RENDERER_END"


class _SourceLineParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.lines: list[str] = []
        self._depth = 0
        self._parts: list[str] = []

    def handle_starttag(self, tag: str, attributes: list[tuple[str, str | None]]) -> None:
        if self._depth:
            self._depth += 1
            return
        attrs = dict(attributes)
        if tag == "span" and "line-source" in (attrs.get("class") or "").split():
            self._depth = 1
            self._parts = []

    def handle_data(self, data: str) -> None:
        if self._depth:
            self._parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        if not self._depth:
            return
        self._depth -= 1
        if not self._depth:
            self.lines.append("".join(self._parts))

    @property
    def source(self) -> str:
        return "\n".join(self.lines)


class ExecutionAtlasTests(unittest.TestCase):
    def test_client_file_renderer_round_trips_complete_source(self) -> None:
        node = shutil.which("node")
        self.assertIsNotNone(node, "atlas client renderer regression requires Node.js")
        template = TEMPLATE_PATH.read_text(encoding="utf-8")
        self.assertEqual(template.count(RENDERER_START), 1)
        self.assertEqual(template.count(RENDERER_END), 1)
        renderer = template.split(RENDERER_START, 1)[1].split(RENDERER_END, 1)[0]
        source = (
            '# Python comment with 123 and <tag>\n'
            'message = "quoted 456 & value"\n'
            "logic [7:0] sample = 8'h2a; // RTL comment 789\n"
            "/* multi-line <comment>\n"
            "   with 0x20 & a blank line below */\n"
            "\n"
            "if (sample > 0) return 'x';\n"
        )
        script = (
            f"{renderer}\n"
            "const rendered = renderFile(JSON.parse(process.argv[1]));\n"
            "process.stdout.write(JSON.stringify(rendered));\n"
        )

        completed = subprocess.run(
            [node, "-e", script, json.dumps(source)],
            check=True,
            capture_output=True,
            text=True,
        )
        rendered = json.loads(completed.stdout)
        parser = _SourceLineParser()
        parser.feed(rendered["html"])

        self.assertEqual(parser.source, source)
        self.assertEqual(rendered["lineCount"], 7)
        self.assertNotIn('class="line-number"', rendered["html"])
        self.assertEqual(rendered["html"].count('class="code-line"'), 8)
        for token_class in ("tok-comment", "tok-string", "tok-keyword", "tok-number"):
            self.assertIn(f'class="{token_class}"', rendered["html"])

    def test_populates_complete_current_repository_content(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "src" / "demo.c"
            source.parent.mkdir(parents=True)
            source.write_text('int main(void) { return 0; }\n// <current> & exact\n', encoding="utf-8")
            template = root / "atlas.html"
            template.write_text(
                '<button class="file-node" data-node="demo" data-file="src/demo.c"></button>\n'
                f'{DV_FILE_MAP_MARKER}\n'
                f'<div class="code-bank">{CODE_TEMPLATES_MARKER}</div>\n',
                encoding="utf-8",
            )

            rendered, dependencies = render_execution_atlas(root, template)

            expected = html.escape(source.read_text(encoding="utf-8"), quote=False)
            self.assertIn(f'<template data-code-for="demo"><pre>{expected}</pre></template>', rendered)
            self.assertNotIn(CODE_TEMPLATES_MARKER, rendered)
            self.assertEqual(dependencies, ["src/demo.c"])

    def test_rejects_missing_unsafe_and_duplicate_sources(self) -> None:
        cases = {
            "missing": '<button class="file-node" data-node="x" data-file="missing.c"></button>',
            "unsafe": '<button class="file-node" data-node="x" data-file="../outside.c"></button>',
            "duplicate": (
                '<button class="file-node" data-node="x" data-file="one.c"></button>'
                '<button class="file-node" data-node="x" data-file="two.c"></button>'
            ),
        }
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "one.c").write_text("one\n", encoding="utf-8")
            (root / "two.c").write_text("two\n", encoding="utf-8")
            for name, body in cases.items():
                with self.subTest(name=name):
                    template = root / f"{name}.html"
                    template.write_text(
                        body + DV_FILE_MAP_MARKER + CODE_TEMPLATES_MARKER,
                        encoding="utf-8",
                    )
                    with self.assertRaises(ValueError):
                        render_execution_atlas(root, template)


    def test_rejects_raster_presentation_assets_but_allows_inline_svg(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "demo.c"
            source.write_text("int main(void) { return 0; }\n", encoding="utf-8")
            template = root / "atlas.html"
            template.write_text(
                '<svg xmlns="http://www.w3.org/2000/svg"><path d="M0 0h1"/></svg>'
                '<button class="file-node" data-node="demo" data-file="demo.c"></button>'
                f"{DV_FILE_MAP_MARKER}{CODE_TEMPLATES_MARKER}",
                encoding="utf-8",
            )
            render_execution_atlas(root, template)

            template.write_text(
                '<img src="architecture.png" alt="Architecture">'
                '<button class="file-node" data-node="demo" data-file="demo.c"></button>'
                f"{DV_FILE_MAP_MARKER}{CODE_TEMPLATES_MARKER}",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "raster image references are not allowed"):
                render_execution_atlas(root, template)

    def test_real_dv_file_map_is_curated_hierarchical_and_representative(self) -> None:
        repo_root = Path(__file__).resolve().parents[2]
        discovered = discover_dv_sources(repo_root)
        self.assertGreater(len(discovered), 60)
        curated = curated_dv_sources()
        self.assertEqual(len(curated), 23)
        self.assertEqual(len(curated), len(set(curated)))
        self.assertLess(len(curated), len(discovered) / 2)
        self.assertTrue(set(curated) < set(discovered))

        rendered, dependencies = render_execution_atlas(repo_root, TEMPLATE_PATH)
        for repository_path in curated:
            self.assertEqual(rendered.count(f'data-file="{repository_path}"'), 1)
            self.assertEqual(dependencies.count(repository_path), 1)
        omitted = sorted(set(discovered) - set(curated))
        self.assertGreater(len(omitted), 40)
        for repository_path in omitted:
            self.assertNotIn(f'data-file="{repository_path}"', rendered)

        for heading in (
            "CPU architectural checking flow",
            "Directed CPU and component smoke",
            "Executable SoC software test",
            "UART component verification",
            "PS/2 component verification",
        ):
            self.assertIn(heading, rendered)
        self.assertEqual(rendered.count('class="dv-section"'), len(DV_SECTIONS))
        self.assertEqual(rendered.count('class="dv-section" data-dv-section="cpu-architectural" open'), 1)
        self.assertEqual(rendered.count('class="dv-section" data-dv-section='), len(DV_SECTIONS))
        for file_type in ("SV", "JSON", "ASM", "PY", "MD"):
            self.assertIn(f'>{file_type}</span>', rendered)
        for role in (
            "case intent + expected checks",
            "representative RV32I program",
            "conformance testbench top",
            "environment + model + scoreboard",
            "passive packet monitor",
            "transaction checker",
        ):
            self.assertIn(role, rendered)
        self.assertIn("A curated reading map, not a test inventory.", rendered)
        for removed_ui in (
            'id="frog-overview-toggle"',
            'class="step-rail"',
            'class="connections"',
            'id="frog-relation-labels"',
            "const steps = {",
            "const relations = [",
            "function drawRelations()",
            "function setStep(",
        ):
            self.assertNotIn(removed_ui, rendered)

    def test_rejects_duplicate_file_paths(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "one.c").write_text("one\n", encoding="utf-8")
            template = root / "atlas.html"
            template.write_text(
                '<button class="file-node" data-node="one" data-file="one.c"></button>'
                '<button class="file-node" data-node="two" data-file="one.c"></button>'
                f"{DV_FILE_MAP_MARKER}{CODE_TEMPLATES_MARKER}",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "atlas data-file is duplicated"):
                render_execution_atlas(root, template)

    def test_rejects_a_missing_curated_dv_example(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            selected = curated_dv_sources()
            for repository_path in selected[1:]:
                source = root / repository_path
                source.parent.mkdir(parents=True, exist_ok=True)
                source.write_text("representative source\n", encoding="utf-8")
            template = root / "atlas.html"
            template.write_text(
                f"{DV_FILE_MAP_MARKER}{CODE_TEMPLATES_MARKER}",
                encoding="utf-8",
            )

            with self.assertRaisesRegex(
                ValueError,
                f"atlas data-file does not exist: {selected[0]}",
            ):
                render_execution_atlas(root, template)


if __name__ == "__main__":
    unittest.main()
