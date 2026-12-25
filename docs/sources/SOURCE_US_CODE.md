# SOURCE_US_CODE.md — Ravel

The United States Code: corpus `us_code`, profile `us_code@1.0`, dialect `usc_uslm@1.0`.
`SOURCES_NEXT.md` B6. The statutes behind `us_cfr` and `us_fr`. Read by the generic `xml`
extractor; one generic rule was added, `names.by_tag` (§3). Built by the process in
`ADDING_A_SOURCE.md`.

## 1. The source

| | |
|---|---|
| publisher | Office of the Law Revision Counsel (OLRC), United States House of Representatives, uscode.house.gov |
| format | USLM 1.0 XML, one file per title or title appendix: 58 files, 698 MB, in one zip of 108.8 MB |
| edition | the release point Public Law 119-162 (2026-12-17), except for Public Law 119-155 |
| licence | public domain (17 U.S.C. 105) |
| status | a title enacted as positive law is legal evidence of the law, any other is prima facie evidence (1 U.S.C. 204); `meta/property` states which |
| updates | a new release point after each batch of public laws, at a new URL, read off the download page |

## 2. Fetch (`kind: archive_url`)

    ravel sources fetch us_code   # 1 archive, 108.8 MB; 58 files (2026-12-25, 62 s)

## 3. Extract (`xml`, dialect `usc_uslm`)

- **A title orders its divisions as it likes**: a part holds chapters in Title 18, a
  chapter's subchapter holds parts in Title 42. Inside a chapter, `part`, `subpart`,
  `division` and `subdivision` are units of their own (`units.inside`).
- **What is no longer law is left out**: a section states `status` `repealed` (5,143),
  `omitted` (2,043), `transferred` (1,914), `renumbered` (368), `vacant` or `reserved`; 60,516
  sections in all.
- **The Office's notes are left out** (`notes`): amendment history, effective dates, short
  titles, about 40% of the characters in four titles sampled. ! So is a statute set out only
  as a note (`42 U.S.C. 1395 note`). The credits (`sourceCredit`, 6%) are left out too.
- **Footnotes to the print** (`So in original.`) and their numbers are dropped from the text:
  `names.by_tag: {ref: class}` names a footnote's `<ref class="footnoteRef">` apart from a
  reference that is text, while every other element is named by its `status`.
- **An appendix** holds the federal courts' rules, cited by their own name (`FEDERAL RULES OF
  EVIDENCE Rule 401`), the reorganization plans, and a few Acts (`18 U.S.C. App., CLASSIFIED
  INFORMATION PROCEDURES ACT, § 1`). Title 50's appendix was eliminated and is counted empty.

## 4. Known

- 17 citations name two places in the trial: Congress enacted two sections 5757 of Title 5,
  and the supplemental rules for social-security cases are numbered from 1 again under the
  Rules of Civil Procedure.
- `effective_date` is the day the Office made the title's file, ✗ the day a section came into
  force.

Published 2026-12-25 as `Azzindani/US_CODE_2612`, with vectors; the raw files are in
`Azzindani/RAW_US_CODE`. Both were read back: every file at its size and hash.
