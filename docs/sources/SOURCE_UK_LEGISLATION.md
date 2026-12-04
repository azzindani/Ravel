# SOURCE_UK_LEGISLATION.md — Ravel

The UK's Public General Acts at their latest revision, in English: corpus `uk_legislation`.
`SOURCES_NEXT.md` #2. **In progress**: the fetch runs; the CLML dialect and profile are the
next step (§3). Built by the process in `ADDING_A_SOURCE.md`.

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

## 3. Extract (next)

CLML: `Legislation` › `Primary` › `Body` › `Part` › `Chapter` › `Pblock` › `P1group` › `P1`
(the section, `Pnumber`), `P2` subsections, `Schedules`; `Commentary` holds the
annotations a revision adds (`F1 Words in s. 2 substituted …`), referenced inline by
`CommentaryRef`; `BlockAmendment` is quoted text inserted into another Act. The dialect
(`uk_clml@1.0`) and the profile are written against 40 fetched Acts, as §2 of the
procedure asks, once the fetch has them.

## 4. Progress

| date | |
|---|---|
| 2026-12-04 | fetch started in the background: index pages first, then the Acts. Restarted the same evening with the in-force filter; the 121 pages already read came from `listing/` |
