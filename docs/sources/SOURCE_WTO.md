# SOURCE_WTO.md — Ravel

The agreements of the World Trade Organization in force: corpus `wto`, profile `wto@1.0`,
dialect `wto_legal@1.0`.

## 1. The source

| | |
|---|---|
| publisher | World Trade Organization, www.wto.org, `docs_e/legal_e` |
| format | web pages: `<h1>` parts, `<h2>` articles |
| size | 40 pages, 2.6 MB (2026-12-26): the Marrakesh Agreement, GATT, 13 agreements on goods, GATS, TRIPS as amended, dispute settlement, trade facilitation, fisheries subsidies, procurement, civil aircraft |
| licence | "Unrestricted official WTO documents and legal texts are free for public use" (`info_e/copyrights_permissions_e.htm`). Its `robots.txt` admits AI crawlers by name |

## 2. Fetch (`kind: listing`)

    ravel sources fetch wto

The index links one page an agreement; the amended TRIPS is a page a part, reached through its
contents page. ✗ Taken: texts replaced or expired (textiles, bovine meat, dairy, and TRIPS, the
procurement agreement and the review mechanism before their amendment).

## 3. Extract and identity

Each article is a chunk: `Agreement on Safeguards, Article 6`. ! GATT and GATS lay paragraphs
out in tables; a row is read as a paragraph, or an article's paragraphs leave their order. The
amended TRIPS is cited as `AMENDED TRIPS, Article 31`, since each of its pages is titled by its
part.

## 4. The build

`ravel trial wto --n 60` (2026-12-26): 40 extracted, 0 failed, 551 chunks, every one with an
identifier, the longest 4,073 tokens.
