# SOURCE_HCCH.md — Ravel

The Hague Conventions on private international law: corpus `hcch`, profile `hcch@1.0`, dialect
`hcch_page@1.0`. Whose court and whose law, when a family, a will or a contract crosses a border.

## 1. The source

| | |
|---|---|
| publisher | Hague Conference on Private International Law, www.hcch.net |
| format | a web page per instrument |
| size | 40 instruments, no. 2 (1954) to no. 41 (2019) (2026-12-26) |
| licence | reproduction authorised, except for commercial purposes, with the source acknowledged |
| limit | `Crawl-delay: 10` |

## 2. Fetch (`kind: listing`)

    ravel sources fetch hcch

! The index of conventions links the full text of 24, mostly old ones. Those in wide use (child
abduction, adoption, apostille, service, child support) have a section of their own, which
links it: `follow` reads those sections. An address with a query (`full-text/?cid=24`) is saved
as `_cid=24.html` and cited as it is.

## 3. Extract and identity

Its chapters and articles are centred paragraphs, `Article 3` or `Article 1 Scope`, told from
one that begins `Article 5 shall apply`. Each article is a chunk: `Convention of 25 October 1980
on the Civil Aspects of International Child Abduction, Article 3`.

## 4. The build

`ravel trial hcch --n 60` (2026-12-26): 40 extracted, 0 empty, 0 failed, 1,321 chunks, every one
with an identifier, none shared, the longest 4,048 tokens.
