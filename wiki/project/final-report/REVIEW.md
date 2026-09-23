# Report validation record

Reviewed on 23 September 2026 for issue #276. This is a document review record,
not independent engineering approval or a new physical experiment.

- Source snapshot: `4261cd4e25f0ed9685a068f5d381d78727bcbf02`, the approved
  PR #273 merge. Historical experiments retain their own source/date boundaries.
- Export: exactly 50 physical A4 pages, including cover, front matter,
  references and appendix. No official university counting rule was supplied.
- Content: 27 figures, six numbered tables, four exact source excerpts,
  30 references and approximately 14,700 chapter-source words.
- Navigation: 67 PDF bookmarks and 281 internal/external links. Figure, table
  and contents destinations were checked against build page metadata.
- Typography: 11-point Times New Roman body with 15.1-point leading;
  22 mm side margins. Visible Arial, Times New Roman and Consolas fonts are
  embedded. No typography font files are distributed with the master.

## Checks performed

```text
python wiki/project/final-report/build_report.py --output workdir/final-report --require-pages 50
python wiki/project/final-report/validate_report.py --output workdir/final-report
python wiki/project/final-report/package_source.py
git diff --check
```

All commands passed. The build rendered each page at 1.5 pixels per PDF point
(approximately 894 by 1263 pixels). Every page, 1 through 50, was visually read
and inspected at normal reading size. Revisions corrected detached table
captions, overflow in source excerpts, diagram labels, replay-frame selection,
and figure spacing. Affected pages were inspected again after rebuilding.
No clipped text, overlapping labels, detached captions, broken glyphs or blank
filler pages remain in the reviewed export. The narrative and captions were
reviewed for repetition, terminology and evidence qualifications.

The structural validator reported zero failures: A4 size, exact page count,
selectable text on every page, safe text bounds, visible-font embedding,
internal destinations, numbered captions/references and no PDF JavaScript.
These automated checks supplement the visual review; they do not claim to
detect every layout or factual issue.

The source ZIP was extracted under ignored output and rebuilt without using
Git inputs. Its 48 bundled source inputs are SHA-256 checked. All 50 rendered
pages were byte-identical to the repository build's PNGs. PDF metadata can
change between builds, so this is a layout/content comparison rather than a
claim of byte-identical PDF files. All 22 repository-path bibliography targets
exist at the selected snapshot; figure input paths and hashes are recorded in
`evidence.json` and the bundle manifest.

The delivered export's SHA-256 is
`9319c6af666fe69d99af3675afb0369021bdb3147898064c289f9335e670769f`.
Generated validation JSON, PNGs, the PDF and the source ZIP stay in ignored
`workdir/final-report/`. Product tests, hardware programming, live memory writes,
simulation and Quartus compilation were not run for this report-only change.
CLI help and dry-run checks are identified as such in the evidence ledger.

## Submission boundary

The cover was updated with the user-supplied names and student IDs for Keren
Sharon and Hila Avisar, "Mentored by Amichai Ben David" and "Date: September".
The cover's source-edition line was removed. Page 1 was rendered and visually
reviewed again; rendered pages 2-50 are byte-identical to the previous reviewed
export. The report remains exactly 50 pages and structural validation passes.

The technical report is complete, but it is not labeled submission-ready.
Institution, department, degree and any official template, declaration or
AI-disclosure rule remain unconfirmed in `submission.json`. No academic titles
or approvals are invented. An official template or declaration may require a
controlled repagination and another complete document review.
