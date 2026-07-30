# wiki_creator

This directory owns the builder-invoked static wiki generator.

Permanent generator sources are split by responsibility:

- `wiki_creator.py` — discovery, routing, rendering, validation, and generation.
- `templates/page.html` — semantic generated-page shell.
- `assets/style.css` and `assets/site.js` — responsive theme and interaction.
- `requirements.txt` — pinned lightweight Markdown renderer.
- `test_wiki_creator.py` — focused generator contract tests.

Requirements and technical contract:

- `wiki/tools/wiki-creator/PRD.md` — user-facing requirements.
- `wiki/tools/wiki-creator/specs.md` — input tree, output/Pages contract,
  navigation roots, CLI behavior, and failure modes.

Wiki generation is a builder-owned action invoked through the Python builder /
repo-local wrappers, not a standalone human-entrypoint tool:

```text
python -m pip install -r tools/wiki_creator/requirements.txt
python -m unittest tools.wiki_creator.test_wiki_creator -v
python tools/build/frog_builder.py -wiki_generation -dry_run -json
python tools/build/frog_builder.py -wiki_generation -output workdir/wiki_site
```

Markdown remains canonical. Everything written under `workdir/wiki_site/` is
generated output and must not be edited or committed. See
`wiki/project/root-layout.md` and `wiki/tools/BKM-tools.md`.
