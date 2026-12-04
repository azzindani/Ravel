# SOURCE_UK_LEGISLATION.md — Ravel

The UK's Public General Acts at their latest revision, in English: corpus `uk_legislation`.
Profile `uk_legislation@1.0`, dialect `uk_clml@1.0`. `SOURCES_NEXT.md` #2. **In progress**:
the fetch runs (§2); the dialect is written and tried on 15 Acts (§3). Read by the generic
`xml` extractor; four generic rules were added to it, the rest is YAML. Built by the process
in `ADDING_A_SOURCE.md`.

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

**Concurrent versions.** A provision whose wording differs by extent is printed twice, each
`Concurrent="true"` with its `RestrictExtent` (`5 Rehabilitation periods …` for E+W, `5
Disclosure periods …` for S). Both are law, and both cite as `s. 5`. The extents'
alternatives kept apart in `Versions` are skipped.

## 4. Identity

| field | value |
|---|---|
| `identifier` | `Equality Act 2010 s. 1` · `Equality Act 2010 Sch. 1 para. 3` · `Industry Act 1975 Sch. 8` · `Trade Union and Labour Relations (Consolidation) Act 1992 Pt. I` · the Act alone for its long title |
| `regulation_type` | `Public General Act` |
| `regulation_number` | `2010 c. 15`: the year and the chapter (`ukm:Year`, `ukm:Number`), ✗ the printed `1978 c.47`, spaced as each era printed it |
| `about` | the short title |
| `year` | of the Act |

## 5. Signals

| column | read from | share, 15 samples (1,342 chunks) |
|---|---|---|
| `act_references` | `the Fatal Accidents Act 1976`, `Housing Act 1985`; a word that opens a sentence is not the title's (`In the Limitation Act 1980`) | 25.4% |
| `section_references` | `section 12A`, `s. 3(1)` | 50.9% |
| `si_references` | `S.I. 2010/2128` | 1.0% |
| `eu_references` | `Regulation (EU) 2016/679`, `Directive 2005/60/EC` | 1.0% |

## 6. Progress

| date | |
|---|---|
| 2026-12-04 | fetch started in the background: index pages first, then the Acts. Restarted the same evening with the in-force filter; the 121 pages already read came from `listing/`. Dialect and profile tried on 15 Acts: 0 failed, 0 unknown elements, no repeated identifier but concurrent versions |
