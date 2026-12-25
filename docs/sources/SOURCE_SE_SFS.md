# SOURCE_SE_SFS.md — Ravel

Sweden's statutes and ordinances in their consolidated wording (Svensk författningssamling):
corpus `se_sfs`, profile `se_sfs@1.0`, dialect `sfs@1.0`. `SOURCES_NEXT.md` #25. The law beside
the Riksdag's documents (`se_riksdagen`). Read by the generic `xml` extractor; one generic
rule was added, `document.blank_lines` (§3). Built by the process in `ADDING_A_SOURCE.md`.

## 1. The source

| | |
|---|---|
| publisher | Sveriges riksdag, Riksdagens öppna data (data.riksdagen.se); the text is the Government Offices' (rkrattsbaser.gov.se) |
| format | one XML per statute, its text twice: plain (`text`) and as escaped HTML (`html`), which is read |
| size | 11,616 search results on 2026-12-25; 11,464 distinct statutes under an `sfs-` id |
| licence | Riksdagens öppna data: free to use and redistribute, naming the source |
| status | ✗ the official text, which is the printed Svensk författningssamling |

## 2. Fetch (`kind: json_api`)

    ravel sources fetch se_sfs   # one file per statute, two at a time, a second apart

- **A search answers its first 10,000 results only** (a page past them is HTTP 400), so the
  list is read in three ranges of date.
- **133 listed documents are scans** of regulations printed from 1867 to the 1950s, read by OCR,
  under ids of their own (`c0s0riksb`): left out (`item_skip`).
- An id may hold a space (`sfs-1905-38 s.1`), which the fetcher now accepts inside a name.
- **Six resolutions of 1878-1901 are named and not served** (`sfs-1878-bih. 56 s. 1`: `404` at
  every address), so they are left out by name: 11,458 files, 351.6 MB in 3 h (2026-12-25).

## 3. Extract (`xml`, dialect `sfs`)

- **Repealed statutes are left out.** The Riksdag keeps them beside those in force, each with
  the day its repeal took effect (`<kod>upphavd</kod>`): 23 of the 51 statutes of the trial.
  One repealed as of a day still to come is law until then.
- **The HTML is flat**: a chapter's `<h3>`, a section's `<a class="paragraf">` and the headings
  between them are siblings in one `<div>`, read as headings that run to the next
  (`units.flat`), told apart by their own text (`2 kap.`, `3 a §`).
- **`blank_lines: false`.** Two `<br>` stand before a chapter. Read as a blank line that starts
  a paragraph, the paragraph held the chapter's heading and closed it: 160 of the 2,126 blocks
  of the Criminal Code were cited without their chapter.

- **A whole future wording is cited as that.** ! The Instrument of Government, the Freedom of
  the Press Act and the Freedom of Expression Act print their text from 2027 after the one in
  force, behind a bare line, `/Omtryck träder i kraft I:2027-04-01`; it was first cited as the
  law today. The line is read as a heading (`document.marked_lines`) and its sections as
  `SFS 1974:152 2 kap. 1 § (lydelse från 2027-04-01)`.
- Five statutes print `1 KAP.` in capitals; the Riksdag Act's sections had lost their chapter.

## 4. Known

- **A section in force and the wording that replaces it are both printed** under one number,
  each saying which it is (`/Upphör att gälla U:2027-01-01/`, `/Träder i kraft I:2027-01-01/`).
  Both are kept, and both carry the same citation.
- `effective_date` is the day the statute was issued, ✗ the day it came into force.
- `SFS 2023:179` holds a reprint in force since 2024-02-01, cited `(lydelse från 2024-02-01)`,
  beside the wording it replaced; five more sections state an end date already past.
- 3,154 sections are a line saying they were repealed (`Har upphävts genom lag (2015:760).`).

## 5. Build

2026-12-25: 11,458 files; 5,376 statutes in force, 6,082 left out (repealed or no text), 0
failed, no unknown element; 125,171 chunks, 21,470,721 tokens, the largest 4,092; every chunk
cited.

Embedded in 25 min. References: 96,559 named, 85,248 resolved. Published 2026-12-25 as `Azzindani/SE_LAWS_2612`, with vectors; the raw files are in
`Azzindani/RAW_SE_SFS`. Both were read back: every file at its size and hash.
