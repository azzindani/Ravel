# SOURCE_UK_LEGISLATION.md — Ravel

The UK's Public General Acts at their latest revision, in English: corpus `uk_legislation`.
Profile `uk_legislation@1.0`, dialect `uk_clml@1.0`. `SOURCES_NEXT.md` #2. **Built**
(2026-12-05, §6): 3,470 Acts in force, 250,244 chunks. Read by the generic `xml` extractor;
six generic rules were added to it, the rest is YAML. Built by the process in
`ADDING_A_SOURCE.md`. Statutory instruments (`uksi`) are next, the same way.

## 1. The source

| | |
|---|---|
| publisher | The National Archives, legislation.gov.uk |
| index | the Atom feed `ukpga/data.feed`, 20 entries a page; it links one feed per year (`<leg:facetYear year="1813" total="189" href=".../ukpga/1813/data.feed"/>`), 226 years, 17,561 Acts on 2026-12-04 |
| format | CLML XML, one file per Act at a dated revision: `ukpga/2010/15/2026-10-30/data.xml` (the Equality Act 2010, 3.6 MB) |
| licence | Open Government Licence v3.0 |
| status | ✗ not the official print. The revised text is the Statute Law Database's |
| updates | a new dated URL per revision; a published revision never changes |

**No bulk download.** research.legislation.gov.uk's packaged sets answer 401 without an
account from The National Archives. The public API is open: `robots.txt` asks
`Crawl-delay: 5` and disallows only `data.pdf`, `data.docx` and `/defralex`; the fair-use
policy caps a client at 1,500 requests per 5 minutes. So the corpus is fetched
**incrementally**, one request every 5 s (60 per 5 minutes), in the background, over more
than a day, and resumed by running the same command again.

## 2. Fetch (`kind: listing`, `follow`)

    ravel sources fetch uk_legislation      # rerun to resume; log: work/uk/fetch.log

**The index is paged.** The root feed stops after 13 pages (`<leg:morePages>12`), far short
of 17,561 Acts, so it is read through the feed of each year, and each year's feed through
its `rel="next"` pages (at most 10: no year holds more than 189 Acts). **`fetch.follow`**,
new and generic, is a list of regexes whose `url` group names a further page of the same
index:

```yaml
follow:
  - 'href="(?P<url>http://www\.legislation\.gov\.uk/ukpga/\d{4}/data\.feed)"'
  - 'rel="next" type="application/atom\+xml" href="(?P<url>[^"]+/ukpga/\d{4}/data\.feed\?[^"]*)"'
links: 'type="application/xml" href="(?P<url>http://www\.legislation\.gov\.uk/ukpga/[^"]+/data\.xml)"'
```

- Each page is read once (`&amp;` read as `&`), `delay_s` apart, as files are. The root's
  own `next` pages are not followed: they repeat what the year feeds list.
- **Resumable.** The edition is dated (`edition: "20261204"`), not `latest`: each page read
  is kept under `sources/UK_LEGISLATION/listing/20261204/`, and a rerun plans from there
  without asking the publisher again. Every Act fetched is a file that is never
  overwritten, so a rerun fetches only what is missing. The snapshot list
  (`current.txt`) and the url map are written once every Act is present.
- **An Act is the XML its entry links**, the latest revision by date
  (`.../ukpga/2010/15/2026-10-30/data.xml`), saved at that path below the edition and
  cited at that URL. A later update fetches only the Acts revised since.
- **Only an Act in force is fetched**, by the `links` regex alone. An Act wholly repealed
  says so in its feed title (`Badgers Act 1973 (repealed 16.10.1992)`). One repealed
  before the revised database began in 1991 has only its `enacted` XML (`Sale of Goods Act
  1893`, `Copyright Act 1956`, `Town and Country Planning Act 1971`: all 36 such entries
  in the first 2,900 read are long repealed) or only a PDF (an `Army and Air Force (Annual)
  Act 1929`). The regex takes an entry whose title does not say `(repealed` and whose XML
  is a dated revision: 1,246 of the first ~2,900 entries.
- About 1,100 index pages at ~9 s each (5 s delay and the response), then the Acts in
  force at 5 s each.

## 3. Extract (`xml`, dialect `uk_clml`)

| element | read as |
|---|---|
| `Legislation` | the unit `law`: `dc:title` (`Civil Liability (Contribution) Act 1978`), `ukm:Year`, `ukm:Number`, `ukm:EnactmentDate`; its text is the long title |
| `Part`, `Chapter` | `part`, `chapter`: `Number` + `Title` (`PART 1 Preliminary`) |
| `Pblock`, `PsubBlock` | `crossheading`, `subheading`: a heading over a run of sections |
| `P1group` | the unit `section`: `P1/Pnumber` + `Title` (`1 Entitlement to contribution.`) |
| `P1` | the same section's text inside a `P1group`; a section of its own outside one |
| `Schedule` | `schedule`: `Number` + `TitleBlock/Title`; inside it a section is a `paragraph`, a Part a `schedule_part` |
| `P2`..`P6`, `P`, lists | paragraphs; each `Pnumber` opens its first paragraph as `(1)`, `(a)`, `(i)` |
| `BlockAmendment`, `BlockExtract` | quoted: text inserted into another Act is read as text, never as a section |
| `table` (XHTML) | an html table |
| `Commentaries`, `Versions`, `ukm:Metadata` | skipped: a revision's annotations (`F1 Words substituted by …`), other extents' wording, the metadata |

The generic rules it needed, each opt-in and outside every other dialect's dump:

- **`namespaces`**: URI -> prefix, `""` for the local name alone. Applied after the root
  picks the dialect. `_`, ✗ `:`, joins a prefix: ElementTree reads `dc:title` in a path as
  a prefix to look up.
- **`units.inside` -> `""`**: a unit inside another is no unit there and is read as a
  container. `{section: {section: ""}}` makes a `P1group`'s `P1` that section's text,
  while a `P1` with no group stays a section.
- **`label.format`**: how a label is printed. `Pnumber` holds `1`; the stylesheet prints
  `(1)`. With `suffix: ""` every short `Pnumber` labels the paragraph after it.
- **`reserved.body`**: a unit whose text past its heading is all this pattern. A section
  repealed whole prints its heading and `. . .`; it is counted in `reserved`, not emitted.
  On the 15 samples: 63 sections and 154 schedule paragraphs.

Every existing profile's `structure_hash` is unchanged with these rules in (12 of 12).

The full build needed two more, both in the walk, ✗ the dialect model:

- **A composed source takes a pattern**: `+{a}{b}~pattern` applies `pattern` (and its `value`
  group) to the whole. CLML prints part of a number in an attribute:
  `<Pnumber PuncAfter=".1.">33</Pnumber>` is rule 33.1, `PuncAfter="—12."` sections 1 to 12,
  `Work No` + `. 1A—` Work No. 1A. `number: '+{P1/Pnumber}{P1/Pnumber@PuncAfter}~^(?P<value>.*[0-9A-Za-z])'`
  reads them; with `PuncAfter` empty or absent the source is missing and the label's
  number stands.
- **A unit's attributes are read from the element as printed**: what its heading `take`s
  is put back while they are read (`_restored`). A `P1group`'s heading takes `P1/Pnumber`,
  which its number is read from.

Proved on 54 files of 9 other corpora (`scratchpad/golden.py`: CFR, FR, EU, Canada, Germany,
Japan, France, Norway, Spain), extracted with the code before and after: byte for byte
identical.

The full build also named 14 elements the 15 samples did not hold, each read from the
markup: `P2group`/`P3group` (a subsection under its own title), `Where` (the terms of a
formula), `TableText` (the line over a table), `Form`, `FragmentTitle`/`FragmentNumber` and
`EUSection`/`EUChapter` (inside an amendment, so quoted) are containers; `Subtitle` (a note
under a schedule's title) is text; `EnactingTextOmitted` and `Abstract` (an editor's
`Schedules` or `. . .` standing for omitted text) are skipped; `IncludedDocument` (a scanned
document) is a graphic.

**Concurrent versions.** A provision whose wording differs by extent is printed twice, each
`Concurrent="true"` with its `RestrictExtent` (`5 Rehabilitation periods …` for E+W, `5
Disclosure periods …` for S). Both are law, and both cite as `s. 5`. The extents'
alternatives kept apart in `Versions` are skipped.

## 4. Identity

| field | value |
|---|---|
| `identifier` | `Equality Act 2010 s. 1` · `Equality Act 2010 Sch. 1 para. 3` · `Industry Act 1975 Sch. 8` · `Trade Union and Labour Relations (Consolidation) Act 1992 Pt. I` · `Sheriff Courts (Scotland) Act 1907 Sch. 1 para. 33.1` · `Geneva Conventions Act 1957 Sch. FIRST` · the Act alone for its long title |
| `regulation_type` | `Public General Act` |
| `regulation_number` | `2010 c. 15`: the year and the chapter (`ukm:Year`, `ukm:Number`), ✗ the printed `1978 c.47`, spaced as each era printed it |
| `about` | the short title |
| `year` | of the Act: `ukm:Year`, ✗ the enactment date's, which the extractor also reads and which is mistyped once (`Date="0196-05-16"` for the Tattooing of Minors Act 1969) |

- **A schedule's number as printed**: `SCHEDULE 1`, `Schedule 7A`, `SCHEDULE (B.)`, `SCHEDULE
  IV`, and before the 1960s `FIRST SCHEDULE`, cited `Sch. FIRST` as legislation.gov.uk
  addresses it (`…/schedule/FIRST`). A bare `SCHEDULE` and its title (`SCHEDULE Enactments
  repealed`) has none: `Sch.`, ✗ `Sch. E`.
- **Text a cross-heading holds itself** is cited as what is around it: the schedule (and
  its Part), else the Act's Part, else the Act.

## 5. Signals

| column | read from | share, 15 samples (1,342 chunks) |
|---|---|---|
| `act_references` | `the Fatal Accidents Act 1976`, `Housing Act 1985`; a word that opens a sentence is not the title's (`In the Limitation Act 1980`) | 25.4% |
| `section_references` | `section 12A`, `s. 3(1)` | 50.9% |
| `si_references` | `S.I. 2010/2128` | 1.0% |
| `eu_references` | `Regulation (EU) 2016/679`, `Directive 2005/60/EC` | 1.0% |

## 6. The first build (2026-12-05)

```bash
ravel sources fetch uk_legislation                 # 991 index pages, 3,470 Acts in force, 1,662 MB, 0 failed, 9.9 h
W=work/std
ravel extract uk_legislation -w $W --force         # 3,470 extracted, 0 failed, 0 unknown elements, 362 s
ravel chunk   uk_legislation -w $W --enforce       # 250,244 chunks, 100% with an identifier, 349 s
ravel signals uk_legislation -w $W                 # 65 s
```

! `--force`: the extraction is cached by the dialect and the profile, ✗ by the code, so a
rerun after a change to `xml.py` alone reads the cache.

| | |
|---|---|
| Acts | 3,470 Public General Acts in force, 1801 to 2026 |
| units | 136,398 sections, 150,335 schedule paragraphs, 11,448 schedules, 86,892 cross-headings, 6,009 Parts, 3,239 Chapters |
| reserved | 47,608 repealed whole (`. . .`) and not emitted: 18,189 sections, 27,762 schedule paragraphs, 981 schedules |
| skipped | 0 unknown elements; 1,938 graphics (images, formulae, scanned documents) |
| chunks | 250,244; 65,846,487 tokens (Qwen3); median 142 · p90 591 · p99 1,896 · max 4,096: none over the budget |
| coverage | identifier, `regulation_number`, `heading_path` 100%; `article` 91.6% |
| identifiers | 235,987 distinct. 1,425 chunks are parts of one unit. 18,505 share an identifier otherwise: 6,220 are one provision whose table, or a block after it, is a chunk of its own; 8,023 are text a schedule, Part or cross-heading holds itself, cited as it, as the procedure intends. **4,262 (1.7%) are different provisions under one number**: a schedule numbering its paragraphs again in each Part (`Channel Tunnel Act 1987 Sch. 7` Pt. I and Pt. II, each `para. 5`), or a section printed once per extent (concurrent versions, §3), 2,676; a treaty in a schedule whose Articles are cross-headings over numbered paragraphs (`Geneva Conventions Act 1957 Sch. FIFTH para. 1`, under each Article), 1,586 |
| `act_references` | 78,069 chunks (31.2%) |
| `section_references` | 132,167 (52.8%) |
| `si_references` | 3,862 (1.5%) |
| `eu_references` | 789 (0.3%) |

Before the two rules of §3 and the schedule label, 20,744 chunks shared an identifier:
`Sch. 1993 para. 33` for every rule of chapter 33, `para. Work No` for every work.

## 7. Progress

| date | |
|---|---|
| 2026-12-04 | fetch started in the background: index pages first, then the Acts. Restarted the same evening with the in-force filter; the 121 pages already read came from `listing/`. Dialect and profile tried on 15 Acts: 0 failed, 0 unknown elements, no repeated identifier but concurrent versions |
| 2026-12-05 | fetch done (9.9 h). Built (§6) |
| 2026-12-05 | embedded (`ravel queue run`, 82.1 min, vectors `86342a28b9f1`; 5 rows re-embedded from the card's template at cosine 1.00000), published with vectors, loaded into Vera's database `std` (125 clusters) and served |

Published with vectors as `Azzindani/UK_LAWS_2612` (card: `datasets/UK_LAWS_2612.md`), Hub
commit ff782b9: 250,244 rows and 33 columns in 4 shards, read back from the parquet metadata.
Loaded into Vera's database `std` (`ravel db prepare`: load 35.6 min, layout 48.3 min, while
other scans shared the database; 125 clusters) and served (canary 1.00000). No eval set exists
yet: "determined, ✗ measured".
