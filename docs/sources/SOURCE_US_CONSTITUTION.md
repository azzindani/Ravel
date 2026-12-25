# SOURCE_US_CONSTITUTION.md — Ravel

The Constitution of the United States with its 27 amendments: corpus `us_constitution`,
profile `us_constitution@1.0`, dialect `nara_page@1.0`. The United States Code (`us_code`)
does not hold it in its XML. Read by the generic `xml` extractor; two generic rules were
added (§2, §3).

## 1. The source

| | |
|---|---|
| publisher | National Archives and Records Administration, archives.gov |
| format | three web pages: the Constitution of 1787, the Bill of Rights, Amendments XI to XXVII |
| licence | public domain, a work of the United States Government |
| text | transcriptions in the original spelling (`defence`, `chuse`) |
| rejected | govinfo's H. Doc. 110-50 (plain text, footnotes between rules, no markup); constitution.congress.gov answers our fetcher `403` |

## 2. Fetch (`kind: listing`)

    ravel sources fetch us_constitution   # 3 pages, 0.2 MB, 43 s (2026-12-25)

robots.txt asks for `Crawl-delay: 10`, which `delay_s` keeps. The pages' addresses end in no
suffix, so `fetch.suffix: .html` names the saved file; each page is cited at its own address.

## 3. Extract (`xml`, dialect `nara_page`)

- **A web page is read as a browser reads it** (`.html`, `.htm` in the `xml` extractor):
  tags left open and a bare `&` are not errors. Only the page's content section is read, ✗
  the menus, side bar and footer (`document.top`).
- `<h2>` is an article or amendment, `<h3>` a section. The date of ratification and the
  Archives' note on what an amendment changed are kept, under the amendment.
- The page of the Bill of Rights prints the twelve amendments Congress proposed in 1789
  before the ten ratified. They are cited as that joint resolution, ✗ as amendments.

## 4. Identity

`U.S. Const. art. I, § 8`, `U.S. Const. amend. XIV, § 1`, `U.S. Const. amend. I`.

## 5. Build

2026-12-25: 3 documents, 102 chunks, 11,172 tokens, the largest 1,039; every chunk cited.

## 6. Signals and references

`constitution_references`: the provision an amendment changed, from the Archives' note (`U.S.
Const. art. III, § 2`), 8 chunks. References resolve by article or amendment (`references.within`).

Published 2026-12-25 as `Azzindani/US_CONSTITUTION_2612`, with vectors; the raw files are in
`Azzindani/RAW_US_CONSTITUTION`. Both were read back: every file at its size and hash.
