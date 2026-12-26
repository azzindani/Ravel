# SOURCE_UK_IMMIGRATION.md — Ravel

The United Kingdom's Immigration Rules: corpus `uk_immigration`, profile `uk_immigration@1.0`,
dialect `govuk_rules@1.0`. Who may enter, work, study, join family and settle.

## 1. The source

| | |
|---|---|
| publisher | Home Office, www.gov.uk |
| format | JSON per part from the content API, the text as HTML in `details.body` |
| size | 100 parts and appendices, 2.85M characters of text (2026-12-26) |
| licence | Open Government Licence v3.0 |

## 2. Fetch (`kind: json_api`)

    ravel sources fetch uk_immigration

GOV.UK's search API lists the parts (`filter_manual`), each fetched from the content API and
cited at the page a reader opens. The index, a table of links, is skipped: 99 files. One
address begins with a dash (`/-immigration-rules-appendix-ecaa-settlement-…`), so an id may.

## 3. Extract and identity

`<h2>` to `<h4>` are its headings, each a chunk, cited by appendix and heading: `Immigration
Rules Appendix FM: family members, Financial requirements`. Three such names stand in two or
three places of Appendix FM; the heading path tells them apart.

## 4. The build

`ravel trial uk_immigration --n 99` (2026-12-26): 99 extracted, 0 empty, 0 failed, every chunk
with an identifier, the longest 4,048 tokens. `ravel build`: 2,414 chunks.
