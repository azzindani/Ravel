# Pages — where a person reads each document

> Layer: **enrichment**, read after chunking and changing no chunk. Writes
> `work/std/pages/<id>/doc_pages.parquet`, loaded into its own table `doc_pages`; Vera sends it
> as `source.page` and links it in the citation block (Vera `OUTPUT_CONTRACT.md`).

## 1. Why

`source_url` is provenance: where the bytes came from, a bulk archive member
(`...legi_global.tar.gz#legi/...`) or an API (`.../legislacion-consolidada/id/BOE-A-...`).
Right for a machine verifying a chunk, useless as the link in an answer a person reads. Most
publishers also serve each law as a page, at an address built from the same id
(`https://www.boe.es/buscar/act.php?id=BOE-A-2015-11430`). It is never synthesised at query
time (Vera `CLAUDE.md` §7.8): it is built here, from the document's own columns, and checked.

## 2. How it runs

```
uv run ravel pages es_boe --bundle work/std/bundles/es_boe
PGPASSWORD=... uv run ravel db pages es_boe --from work/std/pages/es_boe/doc_pages.parquet \
    --dsn "host=... dbname=std user=vera options=-csearch_path=es_boe,public"
```

1. Each document's first chunk gives its columns (`source_url`, `regulation_type`,
   `regulation_number`, `year`, `doc_id`, `source_title`).
2. `pages.template` is filled from `pages.fields`: each field a column, a `pattern` (group 1
   if it has one) and an optional `map`. A field that is absent or does not match gives the
   document **no page**, never a guess.
3. `pages.verify` pages (default 20) are fetched at random, `pause_s` apart. The template is
   **refused** unless every one answers below 400. 429 and a 5xx are retried with a growing
   pause; a bot check (Cloudflare's "Just a moment...", RIS's "Security Check") is reported as
   **blocked**, which is unverifiable and refused too: a link that leads nowhere is worse in an
   answer than no link.
4. `ravel db pages` replaces the corpus's rows in one transaction, refusing a document the
   database does not hold.

All of it is the corpus file's `pages:` block; outside `config_hash`, since no chunk depends
on it.

## 3. Measured (2026-12-19, 20 pages each)

| corpus | pages | verified |
|---|---|---|
| es_boe | 12,498 of 12,498 | 20 of 20 |
| de_gii | 6,146 of 6,146 | 20 of 20 |
| jp_egov | 8,994 of 8,994 | 20 of 20 |
| no_lovdata | 5,924 of 5,924 | 20 of 20 |
| us_cfr | 246 of 246 | 20 of 20 |
| us_fr | 2,243 of 2,243 | 20 of 20 |
| uk_legislation | 3,390 of 3,470 | 20 of 20, at `pause_s: 3` (6 of 20 refused at 1 s: rate limit) |
| hk_elegislation | 2,297 of 2,356 | 20 of 20 |
| tw_law | 8,283 of 8,283 | 20 of 20, with the system's certificates (Python's bundle lacks the site's intermediate) |
| fr_legi, fr_kali, fr_jorf, fr_cnil | — | blocked: Légifrance answers every script with a Cloudflare check, a browser too |
| ca_laws | — | blocked: Cloudflare, a browser too |
| at_ris | — | blocked: RIS "Security Check" |

A blocked corpus keeps its provenance link only, until a check can reach its pages.
