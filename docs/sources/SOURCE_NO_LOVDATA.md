# SOURCE_NO_LOVDATA.md — Ravel

Norway's laws and central regulations in force, in Norwegian: corpus `no_lovdata`, profile
`no_lovdata@1.0`, dialect `lovdata@1.0`. `SOURCES_NEXT.md` #10. Read by the generic `xml`
extractor; four generic rules were added to it (§3), the rest is YAML. Built by the process
in `ADDING_A_SOURCE.md`.

## 1. The source

| | |
|---|---|
| publisher | Stiftelsen Lovdata, public data API `api.lovdata.no/v1/publicData` (keyless) |
| index | `publicData/list`: JSON, one `{"filename", "sizeBytes", "lastModified"}` per archive, six on 2026-12-04 |
| format | `gjeldende-lover.tar.bz2` (5.8 MB, 753 laws) and `gjeldende-sentrale-forskrifter.tar.bz2` (21.6 MB, 5,174 texts): one XHTML file per text |
| licence | Norsk lisens for offentlige data (NLOD) 2.0 |
| status | ✗ not the official text. The official publication is Norsk Lovtidend |
| updates | in place, nightly (`lastModified`); no version in the file name |

The other four archives are Norsk Lovtidend, the gazette as published, every amending act
included: they would repeat the consolidated text, and are not taken.

## 2. Fetch (`kind: listing`)

    ravel sources fetch no_lovdata

The JSON list is read and every `filename` matched by `fetch.links` is downloaded. **A
listing may name its files relative to `files`**: Lovdata's list says
`gjeldende-lover.tar.bz2`, served at `.../publicData/get/gjeldende-lover.tar.bz2`, so a
match is resolved against `fetch.files` (`urljoin`; an absolute link is unchanged). The
fetch day is the edition, `<yyyymmdd>/<archive>`, as for `de_gii`.

- Each archive is unpacked beside itself; `fetch.paths: ["*/*.xml"]`. The folder is the
  kind of text: `nl/` laws, `sf/` regulations, `del/` delegations, `ins/` instructions,
  `stv/` Storting resolutions.
- **A text is cited as the archive it was read from**:
  `https://api.lovdata.no/v1/publicData/get/gjeldende-lover.tar.bz2#nl/nl-20050520-028.xml`.
- `delay_s: 1.0`, `concurrency: 1`: the API states `X-RateLimit-Limit: 200`, and a fetch
  is three requests.

## 3. Extract (`xml`, dialect `lovdata`)

The XHTML states its meaning in `class`, not in its tags: a paragraph, a provision and an
amendment note are all `<article>`. **`names: {attr: class}`** renames each element
`tag.<first class>` before the walk (`article.legalArticle`, `section.section`), so the
dialect names them as any other; `names.keep` leaves the table elements alone, whose
classes (`<tr class="startGroup">`) say nothing.

| element | read as |
|---|---|
| `html` | the unit `law`: `header.documentHeader`'s `dl` gives `legacyID` (`LOV-2005-05-20-28`), `titleShort`, `title`, `refid` (`lov/…`, the type), `ministry`, `dateInForce` |
| `section.section` | `division1`..`division7`, nested up to seven deep; heading `h2`..`h6`, or `div role="heading"` past `h6` |
| `article.legalArticle` | the unit `article`; its marker is `span.legalArticleValue` (`§ 4`, `Artikkel 6`), its name `span.legalArticleTitle` |
| `article.legalP`, `li`, `p`, … | paragraphs |
| `article.changesToParent` | kind `amendment_note`: `Endret ved lover 17 juni 2005 nr. 90 …` |
| `footer.footnotes` | kind `footnote` |
| `article.futureLegalArticle`, `article.document-change` | skipped: wording not yet in force |

The generic rules it needed, each opt-in and named for what the markup does:

- **`names`** (above).
- **`text.mixed`**: a container whose text runs between block children
  (`<article class="legalP">Den gjelder også for handlinger foretatt<ol>…</ol></article>`)
  is read as runs, each run a paragraph, each block child walked in place. Without it the
  link in `jf. <a>lov 27. februar 1930 nr. 3</a>.` became a paragraph of its own.
- **`text.markers`**: a list item's number is in an attribute, `<li data-name="a.">`, and
  printed by the stylesheet. `markers: {li: data-name}` writes it before the item's text.
- **`text.break_before_tail`**: `VEDLEGG III<br/>Sammenligningstabell` read as
  `VEDLEGG IIISammenligningstabell`, the break's space written after the element's tail.
  Opt-in, because fixing it everywhere moves published builds (`de_gii` has the same bug);
  every existing profile's `structure_hash` is unchanged with these rules in.

**Repealed.** A provision headed `§ 5. (Opphevet)` with nothing under it is counted in
`reserved` (150) and not emitted. One that prints its repeal note,
`Opphevet ved lov 25 juni 1965 nr. 1.`, is kept: 2,579 chunks, all of them with the note,
which is what a reader asks it for. Three texts state only their title and are counted as
empty, ✗ failed (`document.empty_when_bare`).

## 4. Identity

| field | value |
|---|---|
| `identifier` | `LOV-2005-05-20-28 § 4` · `FOR-2016-04-15-370 Artikkel 3` · `FOR-2010-02-17-187 RÅDSFORORDNING (EF) nr. 1924/2006 Artikkel 1` · `LOV-1999-05-21-30 emkn Protokoll nr. 4 Art 2` · `LOV-2005-05-20-28` |
| `regulation_type` | `lov`, `forskrift` (from `refid`) |
| `regulation_number` | Lovdata's id, `LOV-2005-05-20-28`: unique where short titles are not |
| `about` | the title, `Lov om straff (straffeloven)` |
| `year` | of the id, the day it was given; ✗ the day it came into force |
| `effective_date` | the first date of `dateInForce` (a text in force in stages states several) |
| `enacting_body` | the ministry that administers it |

**An EEA act or a protocol printed in full** numbers its articles from 1 again. Its
articles are cited within the innermost section that names one (`units.attrs.divisionN.act`,
a regex over the heading for `forordning|direktiv|beslutning|vedtak (EU|EF|…) nr. N/YYYY`
and `(tilleggs)protokoll nr. N`), and within Lovdata's own prefix when it states one
(`data-name="emkn/a1"`: `article.within`). Identifier templates are lists tried in order; one
with a missing value is skipped.

## 5. Signals

| column | read from |
|---|---|
| `law_references` | `lov 27. februar 1930 nr. 3`, `lover 17 juni 2005 nr. 90` |
| `regulation_references` | `forskrift 6. april 1995 nr. 353`, `res. 26 jan 2007 nr. 88` |
| `eu_references` | `forordning (EU) 2016/679`, `direktiv 2005/60/EF` |
| `article_references` | `§ 15`, `§§ 15 og 16`, `§ 3-2` |
| `amendments` | the provision's `amendment_note` blocks |

## 6. The first build (2026-12-04)

```bash
ravel sources fetch no_lovdata                     # 2 archives, 27.4 MB; 5,927 texts unpacked
W=work/std
ravel extract no_lovdata -w $W                     # 5,924 extracted, 3 empty, 0 failed, 106 s
ravel chunk   no_lovdata -w $W --enforce           # 116,807 chunks, 100% with an identifier, 215 s
ravel signals no_lovdata -w $W                     # 27 s
```

| | |
|---|---|
| texts | 5,924: 752 laws (`lov`), 5,172 regulations, delegations, instructions and resolutions (`forskrift`); the 3 empty are one law and two regulations |
| units | 95,773 provisions; 28,719 sections (14,388 / 5,671 / 3,064 / 2,712 / 1,643 / 1,032 / 209 at depth 1 to 7) |
| skipped | 175 future provisions, 177 pending changes, 33 future titles; 0 unknown elements; 111 images (graphics, no text) |
| chunks | 116,807 (86,848 `forskrift`, 29,959 `lov`); median 174 tokens; 4 over 4,096, 2 over 8,192 |
| identifiers | 100%; 105,984 distinct. 6,021 chunks share one as parts of one unit. 7,507 more are unmarked text cited as the section around it, as the procedure intends. 798 are real repeats in 15 texts: the Constitution's Bokmål and Nynorsk in one file (`LOV-1814-05-17`, 242), conventions printed with protocols whose sections name no distinct act (`LOV-1999-05-21-30` 246, `LOV-2010-11-12-58` 124), Norske Lov 1687 |
| `law_references` | 17,574 chunks (15.0%) |
| `regulation_references` | 41,279 (35.3%) |
| `eu_references` | 6,583 (5.6%) |
| `article_references` | 40,817 (34.9%) |
| `amendments` | 45,943 (39.3%) |

```bash
ravel build no_lovdata --no-fetch -w work/std --out work/std/bundles/no_lovdata   --base-url http://localhost:8000/v1 --queue      # sparse (20,000 terms), verify-backend
                                                   # (min cosine 1.00000), queued #4
ravel publish no_lovdata -w work/std --repo Azzindani/NO_LAWS_2612 --no-vectors
```

Published without vectors as `Azzindani/NO_LAWS_2612` (card: `datasets/NO_LAWS_2612.md`),
Hub commit 706cd07: 116,807 rows and 33 columns read back from the parquet metadata.

Embedded 2026-12-05 (`ravel queue run`, 46.2 min, vectors `9c22970f5a9a`; 5 rows re-embedded
from the card's template at cosine 1.00000) and republished with its `embedding` column, Hub
commit cdf8bc2: 116,807 rows in 2 shards. Loaded into Vera's database `std`
(`ravel db prepare`, 58 clusters) and served (Vera `68617f3`, canary 1.00000). No eval set
exists yet: "determined, ✗ measured".
