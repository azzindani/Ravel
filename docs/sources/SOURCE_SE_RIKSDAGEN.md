# SOURCE_SE_RIKSDAGEN.md — Ravel

Sweden's parliamentary record, in Swedish: corpus `se_riksdagen`, profile
`se_riksdagen@1.0`, dialect `riksdagen@1.0`. Not legislation: the bills, committee reports,
motions, chamber records and inquiries a law is made through. Read by the generic `xml`
extractor; two generic rules were added to it (§3), the rest is YAML. Built by the process
in `ADDING_A_SOURCE.md`.

## 1. The source

| | |
|---|---|
| publisher | Sveriges riksdag, Riksdagens öppna data (`data.riksdagen.se`) |
| format | one zip per document type and period (`prop-2022-2025.xml.zip`), each holding one `<dokumentstatus>` XML per document |
| taken | 125 archives, 381,255 documents on 2026-12-05: propositioner (`prop`), betänkanden (`bet`), SOU, Ds, motions (`mot`), protokoll (`prot`), interpellations (`ip`), written questions and answers (`fr`, `frs`), riksdagsskrivelser (`rskr`), yttranden (`yttr`), faktapromemorior (`fpm`), framställningar and redogörelser (`frsrdg`), committee documents, the inquiries register |
| left out | the agenda and speaker lists, the Riksdag's registry, the EU Commission's own documents, and open-ended periods overlapping a closed one (`corpora/se_riksdagen.yaml`) |
| licence | free to use and redistribute with the source named ("Source: The Swedish Parliament"); it holds personal data (members' names, speeches) the GDPR governs |
| status | ✗ not an official publication; statutes are authentic in Svensk författningssamling |

## 2. Fetch (`kind: archive_url`)

    ravel sources fetch se_riksdagen

Each archive is unpacked, and each document written as its `<dokument>` element
(`fetch.records`), cited at its own page (`https://data.riksdagen.se/dokument/HA03143`).
The fetch day is the edition: the zips are rebuilt in place. **A member name may hold a
character Windows forbids** (`gub1136\x15.xml`, utr 1961-): the stored path replaces it
with `_` and the URL keeps the original (`fetch.py` `_UNSAFE_NAME`). 7,745 s on 2026-12-05.

## 3. Extract (`xml`, dialect `riksdagen`)

The `<dokument>` states the document's identity, title, author (`organ`) and date as
elements, and its text in `<html>`, as **escaped HTML**. Two generic rules, both declared in
the dialect's `document`:

- **`embedded_html`**: the named element's text is read as HTML (`extract/html_tree.py`,
  Python's own `html.parser`) into elements every other rule reads. The builder is lenient
  as a browser is: void elements, unclosed `<p>`, `<td>`, `<tr>`; `head`, `style`,
  `script`, `title` dropped. Two forms the HTML takes are read as paragraphs: a run of two
  or more `<br>` ends one (a document typed as lines), and text with no tag at all is plain
  text whose blank lines end one (`text/tml`, a 2002 skrivelse of 121,528 characters that
  was otherwise one block of 40,048 tokens).
- **`exclude`**: path → regex; a full match leaves the document out, counted as empty. A
  **scan read by OCR is left out**, by any of three marks: `htmlformat` `skanning2007` or
  `skanning2016`; the publisher's own notice in the text (`Observera att dokumentet är
  inskannat och fel kan förekomma.`), which a motion of 1974 filed as `html` carries; and
  the page layout of a scan (`<div class="sida">` of positioned blocks), which a committee
  report of 1972 filed as `html-ec` has. Its OCR errors (`regeringsprotokoilet`) would be
  embedded as text.
  A document never converted is left out too: its title and `[konvertering pågår]`
  ("conversion in progress"), EU memoranda filed as `base64` (`H606FPM1`, 2019).

The HTML has four forms: a PDF converted to positioned paragraphs (`html-ec`, BCL
easyConverter), a Word export (`html`), lines (`text/tml`), and the 1990s snabbprotokoll in
`<pre>`. None states a structure a rule could trust across them, so **a document is one
unit**, split into parts on paragraph boundaries when longer than 4,096 tokens, as a
Federal Register document is (`SOURCE_US_FR.md`).

## 4. Identity

`{doktyp} {rm}:{beteckning}`, as the Riksdag files them: `prop 2022/23:143`, `bet
2022/23:AU1`, `mot 1991/92:Sk362`, `sou 2007:95`. `typrubrik` (`Proposition 2022/23:143`)
is stated on 162 of 300 sampled documents only, so it is not the citation. `about` is the
title, `enacting_body` the ministry, committee or party (`organ`), `year` and
`effective_date` the document's date.

Signals: `sfs_references` (`SFS 2010:800`) and `riksdag_references` (`prop. 2013/14:1`,
`SOU 2021:12`), from the text.

## 5. Trial

`ravel trial se_riksdagen --n 80 --seed 11` (2026-12-06): 80 sampled, 66 extracted, 14
left out as scans, 0 failed, 1,817 chunks, 100% with an identifier, 1 over 4,096 tokens
(5,920: one paragraph). `--seed 23`: 64 extracted, 16 scans, 909 chunks, none over budget.
In a random 300, the formats were `html` 147, unstated 121, `html-ec` 17, `skanning*` 14,
`text/tml` 1, and the types `mot` 155, `frs` 26, `bet` 24, `fr` 20, `ip` 14, `prop` 13.

## 6. Build

2026-12-06, generation `d093c86f6a20`: 381,255 considered, 306,324 extracted, 74,587 empty,
**344 failed (0.1%), over the tolerance of 0.1%**, so nothing was chunked. Every failure was
a document with no text: 272 records of metadata alone, every field empty and no `<html>`
(`GD01SkU31`), and scans served as page images only, a style sheet and one `<IMG>` per page
(`GEB429`, a Ds of 1990 filed as `html-ec`). Both now count as empty: an `<html>` absent
altogether is as bare as an empty one (`empty_when_bare` names the dialect's `top`), and an
`<html>` whose text is blank is excluded as a scan. Rebuilt the same day.

The rebuild extracted 381,255 files with 0 failed and chunked them into **3,063,748
chunks, median 61-89 tokens**: held from embedding. In every tenth chunk shard, 215,984 of
321,026 chunks were tables and 154,889 were tables under 100 tokens (48%), most a page's
running header that a PDF converted to HTML (`html-ec`) sets as a one-row table, once per
page: `| SOU 2004:12 | Bilaga 3 |`, `| 2013/14:KU20 | BILAGA B | UTFRÅGNINGAR |`. The next
most common were the column headings of a law's comparison, `| Nuvarande lydelse |
Föreslagen lydelse |` (1,323 in a sixth of the documents), whose columns the conversion
read as paragraphs, and signatures, `| Stockholm den 27 september 2013 | Name (M) |`.

The dialect now states both (`tables.running_header`, `tables.inline_cells`): a table of
at most 3 cells with text, one of them a designation in full (`SOU 2004:12`,
`2013/14:KU20`), is dropped and counted in `extraction.params.skipped`; any other table of
at most 4 cells is read as one paragraph. `SFS 2014:836` is not a designation of the
Riksdag's, so a table of the laws a bill amends stays a table. The same `--seed 11` trial:
66 extracted, **661 chunks, was 1,817**, the same one over budget.
