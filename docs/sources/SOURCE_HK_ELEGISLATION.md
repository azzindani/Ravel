# SOURCE_HK_ELEGISLATION.md — Ravel

Hong Kong's legislation in force, in English: corpus `hk_elegislation`, profile
`hk_elegislation@1.0`, dialect `hklm@1.0`. `SOURCES_NEXT.md` #34. Read by the generic `xml`
extractor. Two generic rules were added: `document.in_force` (§3) and citing an archive's
members through `url_map` (§2). The rest is YAML. Built by the process in
`ADDING_A_SOURCE.md`.

## 1. The source

| | |
|---|---|
| publisher | Department of Justice of the Hong Kong SAR, Hong Kong e-Legislation (www.elegislation.gov.hk), bulk XML on DATA.GOV.HK, dataset `hk-doj-hkel-legislation-current` |
| format | four zip archives of HKLM 1.0 XML, one file per chapter or instrument at its current version: Cap. 1 to 300 (236 MB), 301 to 600 (561 MB), 601 to the end (129 MB), the instruments (52 MB), on 2026-12-05 |
| licence | DATA.GOV.HK terms and conditions |
| status | ✗ not the official text. The verified copies on Hong Kong e-Legislation are; this XML is not marked as one |
| updates | in place; the archives carry no date in their names (`Last-Modified` 2026-11-30). Each file is named by the day its version starts (`cap_622_20261116000000_en_c.xml`) |

## 2. Fetch (`kind: archive_url`)

    ravel sources fetch hk_elegislation   # 4 archives, 977.7 MB; 3,173 files

The fetch day is the edition (`cap_1_300_<yyyymmdd>/`), as for `tw_law`; the three further
archives are `fetch.archives`. **Citations.** An archive is saved under its name and the
day, so `base_url` + the path would cite `cap_1_300_20261205.zip`, which the publisher does
not serve. The corpus names `provenance.url_map`, and the fetch writes each member there as
`<archive url>#<member>`, the URL `fetch.jsonl` records
(`https://resource.data.one.gov.hk/doj/data/hkel_c_leg_cap_601_cap_end_en.zip#cap_622_en_c/…`).
The loader refuses `fetch.archives` without a url map. This applies to `archive_index` too
(`fr_juri`).

## 3. Extract (`xml`, dialect `hklm`)

| element | read as |
|---|---|
| `ordinance`, `subLeg`, `lawDoc`, `resolution` | the unit `law`: `meta/docNumber` (`622`, `102A`, `A101`), `meta/docType`, `meta/docName` (`sub. leg.`), `meta/dc_date`; its heading the number and the short title (a subsidiary's `docTitle`, an Ordinance's `shortTitle`, else its long title) |
| `part`, `division`, `subdivision`, `chapter` | headings: `Part 1 Preliminary`, `Part IVA`, `STATUTE III` |
| `section` | the unit `section`, `27. Registrar must keep records of companies` |
| `schedule` and its `section`, `part`, `division` | `schedule`, `schedule_section`, `schedule_part`, `schedule_division` (`units.inside`) |
| `section` within a `section` | a `rule` within its Order (`Order 1` › `2.`, Cap. 4A and Cap. 336H) |
| `article` | the Basic Law's articles |
| `meta`, `del`, pending or suspended wording | skipped: the text read is the law in force |

**In force.** `document.in_force` names a path and a regex the document must match in
full: `meta/docStatus: 'In effect'`. A document that fails it is counted as empty (not in
force), not failed: 817 of 3,173 on 2026-12-05 (640 `Repealed`, 82 `Omitted as expired`, 35
`Not adopted as the Laws of the HKSAR`, 24 `Not yet in operation`, 36 of eight other
statuses).

**Status of a part.** Each structural element states its own `status` (`operational`,
`repealed`, `omitted`, `expiredSpent`, `superseded`, `pending`, …); `names: {attr: status}`
renames it `section.repealed` before any rule reads it, so a repealed Part is a heading and
a pending section is skipped. A section repealed or omitted in place prints only its number
and `(Repealed 31 of 2025 s. 238)`: counted in `reserved`, not emitted.

## 4. Identity

| field | value |
|---|---|
| `identifier` | `Cap. 622 s. 27` · `Cap. 102A s. 1` · `Cap. 622 Sch. 1 s. 1` · `Cap. 4A O. 1 r. 1` · `Cap. 622 Pt. 2 Div. 1` · `Cap. A101 art. 18` |
| `regulation_type` | `cap`, `sub. leg.`, `instrument` |
| `regulation_number` | `622`, `102A`, `A101` |
| `about` | the short title |
| `year`, `effective_date` | the day the current version starts (`dc:date`), ✗ the day it was made |
| `chapter` | the Part (the Basic Law's Chapters) |

A schedule's sections restart in each of its Parts, where it has them, so they are cited
within the Part (identifier templates are lists tried in order). 2,473 chunks (2.6%) are
still different provisions under one citation: schedule paragraphs numbered `1-2.`, `(1)`,
`一、` or `*`, which the section label does not read, mostly treaties scheduled to Cap. 112.
`heading_path` tells them apart.

## 5. Signals

| column | read from |
|---|---|
| `chapter_references` | `Cap. 32`, `(Cap. 1001A)` |
| `ordinance_references` | `Companies Ordinance`, `Waterworks Regulations`: a capitalised name ending in Ordinance, Regulation(s), Rules, Order or By-law(s), not opened by `This`, `The`, `Schedule`, an ordinal … |
| `section_references` | `section 27`, `sections 15(2)` → `s. 27`, `s. 15(2)` |

## 6. The first build (2026-12-05)

```bash
ravel sources fetch hk_elegislation                 # 4 archives, 977.7 MB; 3,173 files
W=work/std
ravel extract hk_elegislation -w $W                 # 2,356 extracted, 817 not in force, 0 failed
ravel chunk   hk_elegislation -w $W --enforce       # 93,523 chunks, 100% with an identifier
ravel signals hk_elegislation -w $W
ravel build   hk_elegislation --no-fetch -w $W --out $W/bundles/hk_elegislation --base-url http://localhost:8000/v1 --queue
```

| | |
|---|---|
| texts | 2,356: 727 `cap`, 1,570 `sub. leg.`, 59 `instrument` |
| units | 52,293 sections, 20,037 schedule sections, 2,126 rules; 7,984 schedule, 4,489 schedule part, 3,397 law, 2,121 Part, 695 Division chunks and fewer of the others |
| chunks | 93,523 (49,858 `sub. leg.`, 43,073 `cap`, 592 `instrument`); 8,491 tables; median 115 tokens; 3 over 8,192 |
| identifiers | 100%; 74,507 distinct (the card, `datasets/HK_LAWS_2612.md`, breaks the repeats down) |
| `chapter_references` | 10,415 chunks (11.1%) |
| `ordinance_references` | 13,372 (14.3%) |
| `section_references` | 27,488 (29.4%) |

The first embed (2026-12-05, 29.7 min) cited each file at `base_url` + its local path; the
url map (§2) replaced it, and the corpus was rebuilt and embedded again before publishing.

Embedded again (`ravel queue run`, 29.8 min, vectors `15d6988bb839`; 5 rows re-embedded from
the card's template at cosine 1.00000) and published with its `embedding` column as
`Azzindani/HK_LAWS_2612` (card: `datasets/HK_LAWS_2612.md`), Hub commit ca49fcc: 93,523
rows and 32 columns in 2 shards, read back from the parquet metadata.
