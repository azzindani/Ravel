# SOURCE_AT_RIS.md — Ravel

Austria's federal law in force, consolidated, in German: corpus `at_ris`, profile
`at_ris@1.0`, dialect `ris@1.0`. `SOURCES_NEXT.md` #11. **Published** as `Azzindani/AT_LAWS_2612` with embeddings
and served in Vera's database `std` (§6). Read by the generic `xml`
extractor; nothing in it is specific to Austria but YAML. Built by the process in
`ADDING_A_SOURCE.md`.

## 1. The source

| | |
|---|---|
| publisher | Bundeskanzleramt, Rechtsinformationssystem des Bundes (RIS), open-data API `data.bka.gv.at/ris/api/v2.6` (keyless) |
| index | `Bundesrecht?Applikation=BrKons`: 442,465 provision documents, every version since 1811; with `Fassung.FassungVom=2026-12-05`, **158,977 in force** that day |
| format | one XML per provision (`risdok`, namespace `http://www.bka.gv.at`) at `ogd.ris.bka.gv.at/Dokumente/Bundesnormen/<NOR id>/<NOR id>.xml`, 2-10 KB |
| licence | CC BY 4.0 |
| status | ✗ not the official text: only the Bundesgesetzblatt as published is authentic |
| updates | a document changed in RIS has a new `Geaendert` date |

**No bulk download.** The OGD API has no archive; each provision is its own file. The web
front end (`www.ris.bka.gv.at`) answers automated clients with a security check and is not
used. `data.bka.gv.at`'s `robots.txt` names one crawler and disallows nothing else.

## 2. Fetch (`kind: json_api`)

    ravel sources fetch at_ris      # rerun to resume; log: work/at/fetch.log

The listing is the API's own search, read page by page. It needed four generic additions
to `json_api`, which the BOE's paging (`limit`/`offset`) did not:

- **`paging: page`**: `Seitennummer` counts pages from 1, ✗ items skipped.
- **`page_size_value`**: the size is sent as the API names it, `DokumenteProSeite=OneHundred`
  (its largest page); `page_size: 100` is what a full page holds.
- **Dotted fields**: `id_field: Data.Metadaten.Technisch.ID`, `edition_field:
  Data.Metadaten.Allgemein.Geaendert`. A page holding one item holds it as an object, ✗ a
  list (the API's JSON is converted XML), and is read as a list of one.
- **Pages `delay_s` apart, kept for a dated edition**: the 1,590 pages are kept under
  `sources/AT_RIS/listing/20261205/`, so a rerun plans without asking again (the same rule
  as `listing`'s `follow`, `SOURCE_UK_LEGISLATION.md` §2).

A provision is saved as `<NOR id>/<Geaendert>.xml` and cited at its XML URL through the url
map. The API publishes no limit. The listing answers in about 6 s a page, so planning alone
takes ~3 h. The files were first read one at a time (`concurrency: 1`, `delay_s: 1.0`): 1.7 s
a file, the pause and a 0.7 s answer, which is 2.9 days for 159k files of 2-10 KB. The
pacing, ✗ the bandwidth (~3 KB/s), set the time, so the fetch was resumed at
`concurrency: 4`, each request still a second apart: 2.1 files a second, 0 errors in an hour.
Then at `concurrency: 8`. A resume fetches only the files missing; one cut off mid-download
is a `.part`, never kept.

## 3. Extract (`xml`, dialect `ris`)

**The file is one provision, and flat.** `nutzdaten/abschnitt` holds, in order:

| element | read as |
|---|---|
| `kzinhalt`, `fzinhalt` | skipped: the printed page's header and footer |
| `<ueberschrift typ="titel">` + `<absatz ct="…">` | the file's own metadata, a label and its value: skipped as text, read as attributes |
| `absatz ct="kurztitel"` | the law's heading (`Allgemeines bürgerliches Gesetzbuch`) |
| `absatz ct="artikel_anlage"` | the provision's heading and marker (`§ 20`, `Art. 7`, `Anl. 1`) |
| `absatz ct="kundmachungsorgan"` | `regulation_number`: the first promulgation (`JGS Nr. 946/1811`), ✗ `zuletzt geändert durch …` |
| `<absatz ct="text">`, `<ueberschrift ct="text">` | the provision's text and the headings printed above it (`TEIL III`, `Artikel 6`) |
| `liste` › `literaliste`/`aufzaehlung`/… › `listelem` | items; `<symbol>a)</symbol>` opens the item with a space |
| `table` | an html table, a chunk of its own |

The dialect names every element by its `ct` as well as its tag (`names: {attr: ct}`, the
rule Lovdata needed): a metadata value is `absatz.kurztitel`, the text `absatz.text`, a
metadata label a bare `ueberschrift`. Then `skip` lists the metadata, and the text is read.

Tried on 40 provisions from five spread listing pages and the ABGB, StGB and B-VG: 0
failed, 0 unknown elements, 41 chunks.

**A provision with no text is `empty`, ✗ failed.** The first full run failed 1,357 files
(0.9%, over the 0.1% tolerance): each holds its metadata and nothing else, a norm RIS lists
in force but prints no text for. The dialect says so (`document: empty_when_no_leaf: true`):
a file with no leaf element is recorded `empty`, while one with leaves that yield no text
still fails.

| stage | result |
|---|---|
| extract | 158,976 files: **157,619 extracted, 1,357 empty, 0 failed**, 47 min |
| chunk | **173,875 chunks**, 1.1 per document, median 223 tokens, 100% with locator and identifier, 10 min |
| signals | gazette 26,492 (15.2%), law 13,953 (8.0%), EU 7,447 (4.3%), 59 s |

## 4. Identity

| field | value |
|---|---|
| `identifier` | `§ 20 Allgemeines bürgerliches Gesetzbuch` · `§ 19a Strafgesetzbuch` · `Art. 16 Bundes-Verfassungsgesetz` · `Anl. 2 Abkommen über die Internationale Bank für Wiederaufbau und Wirtschaftsförderung` |
| `regulation_type` | the RIS type, where the file states it (`BG`, `V`, `Vertrag – Schweiz`: 21 of 40) |
| `regulation_number` | the first promulgation, `BGBl. Nr. 60/1974` |
| `about` | the short title |
| `year` | of the first promulgation |

! **By the short title, ✗ the abbreviation.** A file states its `Abkürzung` or not as RIS
kept it: 4 of 40, and ABGB's § 20 does while StGB's § 19a does not. Cited by abbreviation
where stated, one law would be cited two ways.

**1,118 identifiers are shared, by 3,706 documents** (155,031 distinct over 157,619).
Different norms under one short title: the Verfassungsgerichtshof's competence findings,
for one, are each a norm whose short title is the same, 71 of them with one identifier.
Accepted, as Hong Kong's 2.6% is (`SOURCE_HK_ELEGISLATION.md`): the chunk id, ✗ the
identifier, is the key, and the exact-identifier arm returns every document that holds
the name.

## 5. Signals

| column | read from |
|---|---|
| `law_references` | `§ 1330 ABGB`, `§ 5 Abs. 2 StGB`: a provision with a law's abbreviation |
| `gazette_references` | `BGBl. I Nr. 148/2020` |
| `eu_references` | `Richtlinie 2000/31/EG`, `Verordnung (EU) 2016/679` |

## 6. Progress

| date | |
|---|---|
| 2026-12-05 | fetch: the listing (1,590 pages), then 158,976 provisions |
| 2026-12-05 | extract (1,357 empty, `empty_when_no_leaf`), chunk 173,875, signals; `ravel build --queue` |
| 2026-12-05 | embedded (`ravel queue run`, 125.3 min, vectors `809f56300a99`; the last chunks ~3.7k tokens each ran at 3/s with the GPU at 86 °C); bundle `c3901fc20249`, 0 failed; 5 rows re-embedded from the card's template at cosine 1.00000 |
| 2026-12-05 | `ravel db prepare` into `std`, schema `at_ris`: 173,875 servable, 87 clusters, 4 min; Vera's 14th domain, canary 1.00000 |
| 2026-12-06 | published as `Azzindani/AT_LAWS_2612` (card: `datasets/AT_LAWS_2612.md`), Hub commit ea6d15d: 3 shards |
