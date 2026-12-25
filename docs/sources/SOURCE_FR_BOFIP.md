# SOURCE_FR_BOFIP.md — Ravel

France's official commentary on its tax law, in French: corpus `fr_bofip`, profile
`fr_bofip@1.0`, dialect `bofip@1.0`. The *Bulletin officiel des finances publiques - Impôts*
binds the administration that writes it (article L. 80 A du livre des procédures fiscales).
It is guidance on the law, ✗ the law: the Code général des impôts is in `fr_legi`.

## 1. The source

| | |
|---|---|
| publisher | Direction générale des Finances publiques, through data.economie.gouv.fr |
| format | one JSON export, 221.7 MB: 9,196 publications, the text as HTML in `contenu_html` |
| licence | Licence Ouverte 2.0 |
| updates | the export is of the day; a rerun on another day is a new edition |

! The portal's robots.txt keeps crawlers out of `/api/`, where the export is served. It is
the address data.gouv.fr gives as the dataset's download, so it is fetched as that: one file,
once, ✗ page by page.

## 2. Fetch (`kind: archive_url`, `fetch.records` on a `.json` member)

    ravel sources fetch fr_bofip   # 1 file, 221.7 MB; 6,377 publications (2026-12-25)

- **`Actualité` is left out** (2,819 entries): announcements since 2012 of what a publication
  changed. The publications in force state the result.
- Each publication is a file of its own, cited at its page on bofip.impots.gouv.fr.

## 3. Extract (`xml`, dialect `bofip`)

- **Withdrawn commentary is left out.** ! The export "in force" keeps pages that say `Les
  commentaires contenus dans le présent BOI sont retirés`, some beside the publication that
  replaced them under the same reference. A page that withdraws only a part (`le présent I
  § 30 à 70`) stays.
- **Every numbered paragraph is a unit**: its number stands in a `<p>` of its own (`10`) before
  its text, 90,349 of them. Headings `<h1>` to `<h6>` are the divisions above it.
- The export doubles each quote of an attribute (`colspan=""2""`), read as one
  (`document.doubled_quotes`).

## 4. Identity

`BOI-IS-BASE-35, § 10`; the reference alone for text before the first number.

## 5. Trial

2026-12-25, a random 150: 136 extracted, 14 left out (withdrawn or no text), 0 failed, 2,529
chunks, all cited, the largest 2,868 tokens. 8 citations named two places.

## 6. Signals and references

- `cgi_references` (`CGI art. 53 A`, `CGI ann. III art. 344 C`), in 31% of chunks;
  `boi_references`, in 19%; `law_references`, 6%; `lpf_references`, 3% (`ravel signals`,
  2026-12-25). A list (`articles 16, 17 et 20 du CGI`) gives only its last number.
- References are the publication's own paragraphs (`au II-A § 120`); another publication's
  are in `boi_references`.

## 7. Build

2026-12-25: 5,819 documents, 558 left out (withdrawn or no text), 0 failed, no unknown
element; 95,092 chunks, 18,842,183 tokens, the largest 4,060; every chunk cited. Embedded in
28 min. 1,616 citations name more than one chunk: a paragraph split into parts, its tables,
and text under a heading before its first number.

Published 2026-12-25 as `Azzindani/FR_TAX_2612`, with vectors; the raw files are in
`Azzindani/RAW_FR_BOFIP`. Both were read back: every file at its size and hash.
