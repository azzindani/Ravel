# Currency — what ended or changed each document, from the publisher's record

> Layer: **enrichment**, read after chunking and changing no chunk. Writes the same two
> sidecars as `RELATIONS.md` (`relations.parquet`, `doc_status.parquet`), so the bundle, the
> load plan and Vera's ordering and labels (Vera `SCORING.md` §11) take them unchanged.

## 1. Why a second source of the same tables

`RELATIONS.md` reads a revocation from the sentence that makes it, because Indonesia's
regulations have no other record. Some publishers keep one. The BOE records, per consolidated
law, every later act that repealed (`SE DEROGA`) or amended (`SE MODIFICA`) it, by id, and the
part it touched (`el art. 15.1.d), por Ley 43/2006`) or none (`, por Real Decreto Legislativo
2/2015`). That is exact where a parser guesses.

Measured first (Vera `HUMAN.md` §7, 2026-12-19): no corpus in `std` had a status row; 19.3% of
es_boe laws are no longer in force, and one ranks above the answer in 19 of 88 article
questions. The agent cited the repealed 1995 Workers' Statute beside the 2015 one.

## 2. How it runs

```
uv run ravel currency es_boe --bundle work/std/bundles/es_boe
```

1. Each document's publisher id is read from its `source_url` (`currency.id_pattern`).
2. Each id's record (`currency.url`) is fetched into `work/std/currency/<id>/records/`, one
   XML per document, written to a temporary name and renamed. Resumable; `--refetch` reads
   them all again. An error page served as HTTP 200 fails the XML parse and is not cached.
3. Every `currency.edge` (`posterior`) is read: its act (`target`), what it did (`relation`),
   to what (`text`). `revokes` and `amends` say which relations count; others are ignored.
4. `whole` decides a repeal's reach: a `text` naming no part is the whole law (`revoked`,
   the act in `revoked_by`); anything else is partial (`partially_revoked`, the act in
   `amended_by`), which Vera labels and never demotes.

All of it is the corpus file's `currency:` block (`corpora/es_boe.yaml`); outside
`config_hash`, since no chunk depends on it.

Into a corpus already loaded, only the two tables change:

```
uv run ravel db currency es_boe --from work/std/currency/es_boe --dsn "..."
```

`load/currency.py` stages both files with the load plan's own COPY, refuses if any row names
a document that is not loaded for the corpus, then deletes the corpus's old rows and inserts
the new ones, all in one transaction. Chunks and vectors are untouched.

## 3. Limits

* **An act outside the corpus is counted, ✗ linked.** The status still says `revoked`, but
  `revoked_by` names only documents the engine can title.
* **No record, or an empty one, is no finding.** No row is written; `none_known` is the
  engine's default and never a claim of validity.
* **The record is the publisher's at fetch time.**
