# SOURCE_FI_FINLEX.md — Ravel

Finland's consolidated statutes in force, in Finnish: corpus `fi_finlex`, profile
`fi_finlex@1.1`, dialect `akn_finlex@1.1` (`1.0` is frozen: `FI_LAWS_2612`, the statutes never
amended, was published with it). Read by the generic `xml` extractor; the fetch
needed cursor paging and two-segment ids (§2), the rest is YAML. Built by the process in
`ADDING_A_SOURCE.md`.

## 1. The source

| | |
|---|---|
| publisher | Ministry of Justice, Finlex open-data API (`opendata.finlex.fi/finlex/avoindata/v1`, keyless) |
| format | Akoma Ntoso 3.0 XML, one consolidated statute (ajantasainen lainsäädäntö) per file |
| index | `statute-consolidated/list?isInForce=true`: every version of every statute in force, in Finnish and Swedish, 10 per page |
| licence | Finnish statutes are not subject to copyright (Tekijänoikeuslaki 404/1961, 9 §) |
| status | ✗ not the official text. The Finnish Statute Book (Suomen säädöskokoelma) is |

## 2. Fetch (`kind: json_api`, `paging: cursor`)

    ravel sources fetch fi_finlex

The list is paged by the last item's address (`lastSeen=/akn/fi/act/…/1910/10/fin@`), 10 at
a time, the most the API serves (`limit=100` returns nothing). It names a statute once per
version and language: `…/2001/55/fin@20150418`, `…/fin@20160102`, `…/fin@20160448`,
`…/swe@20160448`. The newest Finnish version is the text in force, fetched as
`2001/55/20160448.xml` (an `id_pattern` `edition` group); the Swedish ones are not
(`item_skip`); a statute never amended has no version (`fin@`), saved as
`1920/100/current.xml`. All three versions of 55/2001 state `dateConsolidated` 2026-05-29;
the newest has one section more.

! **The first fetch (2026-12-05) filtered the list by `langAndVersion=fin@`**, which names
only the never-amended statutes: 31,837 of them, 3,927 with text, and none of the acts that
matter. The Employment Contracts Act 55/2001, the Criminal Code 39/1889, the Administrative
Procedure Act 434/2003, the Consumer Protection Act 38/1978 and the Companies Act 624/2006
were missing, each `404` at `…/fin@` and present at its newest version. Found by looking for
them in the built bundle (2026-12-06), ✗ by any count: 47,244 chunks looked like a corpus. `concurrency: 4`, `delay_s: 1.0`: at 6 the API answered `429`. Re-reading the
list costs about an hour (3,184 pages), so a rerun for a few files takes as long.
2026-12-25, every statute in force: 38,946 listed, 38,842 on the first run and 104 refused
(`429`). The index took five hours, so the snapshot is dated (`edition`) and its pages are kept;
a refusal is now waited out as long as its `Retry-After` asks. The 104 came on a rerun, none refused (2026-12-26).
2026-12-05/06: 31,833 on the first run, the last 4 (`2006/17`, `170`, `171`, `172`) after a
`429`, on a rerun.

## 3. Extract (`xml`, dialect `akn_finlex`)

`<act>` holds `<meta>` (FRBR identification and Finlex's `proprietary` facts: year, type,
ministry), `<preface>` (`729/2018` and the title) and `<body>`: part › chapter › section (§)
› subsection › paragraph, inside `hcontainer`s told apart by `name` (`names.attr: name`).

- **Most statutes Finlex lists in force have no consolidated text**: a body of one
  `<hcontainer name="contentAbsent"/>`, 343 of 400 sampled (older acts and decrees above
  all). `document.empty_when_bare: [act.main/body]` counts them as empty, ✗ failed.
- **A section with a change to come is printed twice**: the coming wording, then `L:lla
  1165/2026 muutettu 6 § tulee voimaan 1.1.2027. Aiempi sanamuoto kuuluu:`, then the law today.
  2,628 such notes in 383 statutes (2026-12-25). `document.notes` moves a note into the section
  or annex it dates, and the citation says it: `609/1986 6 § (voimaan 1.1.2027)` beside
  `609/1986 6 §`, the law in force; `(ennen 1.1.2026)` for a wording a later one has replaced.
  A note on a subsection stands inside its section's text already.
- `statuteTextWrapper` (a statute printed as text with no sections), `tblock`,
  `blockContainer`, `block.repeals` (its own repeal of earlier acts) and `entryIntoForce`
  (its own entry into force) are its text. The preparatory works, signatures and the
  entry-into-force provisions of the acts that amended it are skipped: about the statute,
  ✗ its text.

## 4. Identity

`{serial}/{year} {chapter} {section}`, as Finnish practice cites a provision: `729/2018 1 §`,
`729/2018 2 luku 3 §`, `729/2018 Liite 3.1`. Several old statutes can share one number: Finlex's
`39-001` is the one the number names (the Criminal Code, `39/1889`), the others keep Finlex's own
(`39-101/1889`, its enforcement decree). The statute alone, `729/2018`, for its own text. `regulation_type` is
Finlex's type (`act`, `decree`, `decision`), `enacting_body` the ministry's branch.

## 5. Trial

`ravel trial fi_finlex` (2026-12-06): a random 300, 36 extracted and 264 empty (no
consolidated text), 0 failed, 498 chunks. Of statutes with text (`--grep
'statuteProvisionsWrapper|statuteTextWrapper'`, seeds 9 and 13): 80 and 80 extracted, 966
and 805 chunks, 100% with an identifier, none over 4,096 tokens, no unknown element.

## 6. Build

2026-12-26, every statute in force (`fi_finlex@1.1`): 5,379 documents with text, 33,567 without, 0 failed; **102,148 chunks**, 28.3M tokens,
every one with a citation, `regulation_type` 100%, `enacting_body` 99.8%; 78 citations stand over several places. Read back by name:
55/2001, 39/1889, 434/2003, 38/1978, 624/2006, 731/1999. Dataset `FI_STATUTES_2612`, beside the older `FI_LAWS_2612`.

2026-12-06, the never-amended statutes only (§2): 3,927 documents, 47,244 chunks, 27,910
empty, 0 failed; loaded in Vera `std` (24 clusters) and replaced when the full corpus is
built. Not published.
It also had no `regulation_type` or `enacting_body` on any row: the dialect read
`refersTo` as `type-statute.act` and `organization_fi.…`, where the files say `#act` and
`#fi.ministry-of-justice` (`bundle stats`: 0.0% filled). Fixed in the dialect before the
full build.
