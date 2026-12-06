# SOURCE_FI_FINLEX.md — Ravel

Finland's consolidated statutes in force, in Finnish: corpus `fi_finlex`, profile
`fi_finlex@1.0`, dialect `akn_finlex@1.0`. Read by the generic `xml` extractor; the fetch
needed cursor paging and two-segment ids (§2), the rest is YAML. Built by the process in
`ADDING_A_SOURCE.md`.

## 1. The source

| | |
|---|---|
| publisher | Ministry of Justice, Finlex open-data API (`opendata.finlex.fi/finlex/avoindata/v1`, keyless) |
| format | Akoma Ntoso 3.0 XML, one consolidated statute (ajantasainen lainsäädäntö) per file |
| index | `statute-consolidated/list?isInForce=true&langAndVersion=fin@`: 31,837 statutes on 2026-12-05, 10 per page |
| licence | Finnish statutes are not subject to copyright (Tekijänoikeuslaki 404/1961, 9 §) |
| status | ✗ not the official text. The Finnish Statute Book (Suomen säädöskokoelma) is |

## 2. Fetch (`kind: json_api`, `paging: cursor`)

    ravel sources fetch fi_finlex

The list is paged by the last item's address (`lastSeen=/akn/fi/act/…/1910/10/fin@`), 10 at
a time, the most the API serves; an item's id is two segments, `1910/10`, written as
`1910/10.xml`. `concurrency: 4`, `delay_s: 1.0`: at 6 the API answered `429`. Re-reading the
list costs about an hour (3,184 pages), so a rerun for a few files takes as long.
2026-12-05/06: 31,833 on the first run, the last 4 (`2006/17`, `170`, `171`, `172`) after a
`429`, on a rerun.

## 3. Extract (`xml`, dialect `akn_finlex`)

`<act>` holds `<meta>` (FRBR identification and Finlex's `proprietary` facts: year, type,
ministry), `<preface>` (`729/2018` and the title) and `<body>`: part › chapter › section (§)
› subsection › paragraph, inside `hcontainer`s told apart by `name` (`names.attr: name`).

- **Most statutes Finlex lists in force have no consolidated text**: a body of one
  `<hcontainer name="contentAbsent"/>`, 343 of 400 sampled (older acts and decrees above
  all). `document.empty_when_bare: [act.main/body]` counts them as empty, ✗ failed.
- `statuteTextWrapper` (a statute printed as text with no sections), `tblock`,
  `blockContainer`, `block.repeals` (its own repeal of earlier acts) and `entryIntoForce`
  (its own entry into force) are its text. The preparatory works, signatures and the
  entry-into-force provisions of the acts that amended it are skipped: about the statute,
  ✗ its text.

## 4. Identity

`{serial}/{year} {chapter} {section}`, as Finnish practice cites a provision: `729/2018 1 §`,
`729/2018 2 luku 3 §`; the statute alone, `729/2018`, for its own text. `regulation_type` is
Finlex's type (`act`, `decree`, `decision`), `enacting_body` the ministry's branch.

## 5. Trial

`ravel trial fi_finlex` (2026-12-06): a random 300, 36 extracted and 264 empty (no
consolidated text), 0 failed, 498 chunks. Of statutes with text (`--grep
'statuteProvisionsWrapper|statuteTextWrapper'`, seeds 9 and 13): 80 and 80 extracted, 966
and 805 chunks, 100% with an identifier, none over 4,096 tokens, no unknown element.

## 6. Build

Not yet built.
