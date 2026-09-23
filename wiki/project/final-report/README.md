# FROG final-project report

This is the maintained editable document-generation master for the English
academic report, tracked by issue #276. It documents source snapshot
`4261cd4e25f0ed9685a068f5d381d78727bcbf02`, including the approved final overview
merged through PR #273. It is independent of the presentation-refinement work.

The master consists of `chapters/*.md`, `build_report.py`, `figures.py`,
`references.json`, `evidence.json` and `submission.json`. These are document
sources; they do not change engineering behavior. Generated PDFs and page
renders belong under ignored `workdir/final-report/`.

## Build

From this worktree/repository root (or the extracted source ZIP root), with
Python 3.11 or later and the packages in `requirements.txt` installed:

```text
python wiki/project/final-report/build_report.py --output workdir/final-report --require-pages 50
```

The repository build reads cited snippets and curated assets from the pinned
Git snapshot. The delivered ZIP includes these inputs and a SHA-256 manifest;
when present, the builder verifies and uses them without Git history. Fonts
are loaded from the operating system; no font files are redistributed. Windows
Times New Roman, Arial and Consolas are the reviewed and required local fonts.

The output includes `FROG_Final_Project_Report.pdf`, every-page PNG renders,
page/figure/heading metadata in `validation.json`. Run the supplementary
structural checks with:

```text
python wiki/project/final-report/validate_report.py --output workdir/final-report
```

These checks do not substitute for reading every rendered page. The build does
not invoke Quartus, a simulator or the UART transport. To regenerate the source
ZIP from the repository, run `python wiki/project/final-report/package_source.py`.
The ZIP is ignored output and contains no fonts, caches, PDFs or page renders.

## Evidence and submission

`evidence.json` maps report claims and illustrations to code, specifications,
historical records and explicit limitations. A retained report is evidence of
its own build, not a fresh build of the report snapshot. Local raw Quartus
reports were inspected read-only in the primary checkout and their hashes
checked against the maintained overview provenance.

Submission metadata is separated from report content. The report can be
technically complete while mandatory university details remain unresolved;
the separate handoff must identify this and must not call it submission-ready.

Governing contracts: `AGENTS.md`, `wiki/issues/BKM-issues.md`,
`wiki/devops/BKM-gh.md`, `wiki/project/root-layout.md` and discipline BKMs cited
in issue #276. No generated output is committed. Leave the PR unmerged for
human review.
