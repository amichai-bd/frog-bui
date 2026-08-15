from __future__ import annotations

import html
import tempfile
import unittest
from pathlib import Path

from tools.wiki_creator.execution_atlas import CODE_TEMPLATES_MARKER, render_execution_atlas


class ExecutionAtlasTests(unittest.TestCase):
    def test_populates_complete_current_repository_content(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "src" / "demo.c"
            source.parent.mkdir(parents=True)
            source.write_text('int main(void) { return 0; }\n// <current> & exact\n', encoding="utf-8")
            template = root / "atlas.html"
            template.write_text(
                '<button class="file-node" data-node="demo" data-file="src/demo.c"></button>\n'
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
                    template.write_text(body + CODE_TEMPLATES_MARKER, encoding="utf-8")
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
                f"{CODE_TEMPLATES_MARKER}",
                encoding="utf-8",
            )
            render_execution_atlas(root, template)

            template.write_text(
                '<img src="architecture.png" alt="Architecture">'
                '<button class="file-node" data-node="demo" data-file="demo.c"></button>'
                f"{CODE_TEMPLATES_MARKER}",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "raster image references are not allowed"):
                render_execution_atlas(root, template)


if __name__ == "__main__":
    unittest.main()
