# ARCHITECTURE.md — Ravel

Full system design. For the intermediate representation see `CANONICAL_FORMAT.md`; for
the output contract see `BUNDLE.md`. For the order of layers -- knowledge base first, then
the embedding and keyword indexes -- and what each may write, see `PIPELINE.md`; where it
disagrees with the stage graph below, `PIPELINE.md` is current.

---

## 1. The problem Ravel solves

A legal corpus built by hand (notebooks, cells run in order, cleanup applied ad hoc) cannot
be regenerated, cannot survive a dead run, and cannot be compared against a second build
with different chunking. Indonesia's first corpus was all three (`ABSORPTION.md`). Ravel
removes those defects for any publisher: **reproducible** (same inputs, same bundle),
**resumable** (a dead run costs minutes), **comparable** (two variants scored on one set).
It has built 13 corpora from 13 publishers this way, 5,127,705 chunks, all served by Vera
(`PROGRESS.md`).

---

## 2. The stage graph

```
  corpora/<corpus>.yaml        where the publisher is, its profile, its vector space
          │
  FETCH          the publisher's declared bulk source → sources/<ROOT>/, never overwritten
  SCAN           hash every file → source manifest                     key: sha256(bytes)
          │
  EXTRACT        PHASE A · per document · cached · deterministic
                 XML by a dialect (registry/dialects), PDF by docling, native text
                 → canonical document (blocks, headings, tables)        key: bytes + extractor + profile
          │ ════════ hard artifact boundary ════════
  CHUNK          PHASE B · per chunk · cheap · per variant
                 → chunks with provenance, heading path, identifier     key: canonical + chunker config
  SIGNALS        citations, references, relations, document status     (sidecars, disposable)
  SPARSE         one BM25 vocabulary over the corpus → corpus.bm25.json + sparse vectors
  EMBED          vLLM, verified against the reference first; one corpus at a time (`ravel queue run`)
          │
  BUNDLE         PHASE C · whole corpus
                 parquet shards + manifest + generated schema + reference vector
                 + failed.jsonl / empty.jsonl
          │
  DB PREPARE     at deploy: a Postgres schema of its own → clusters and parents, load with
                 each row's cluster, chunk_vectors in cluster order, indexes, canary, verify
  DB CALIBRATE   the domain gate's floor, on the corpus's own training questions
  PUBLISH        Azzindani/<NAME> on the Hub, with its card from datasets/
          │
        Vera
```

`ravel build <corpus>` runs fetch to bundle in one command; `--queue` stops before the embed
and queues it. Every stage is a pure function of its inputs plus a version, which is what
makes the cache keys sound, and the cache keys are what make resume and variants possible.

---

## 3. The three phases and why they differ

| | Phase A: extract | Phase B: chunk, signals, sparse, embed | Phase C: bundle, deploy |
|---|---|---|---|
| unit of work | one document | one chunk | the whole corpus |
| shape | streaming | streaming | batch, blocking |
| cost | CPU (XML, native text) or GPU (docling) | GPU for the embed, CPU for the rest | minutes to an hour |
| re-run | when the source or profile changes | every variant | every variant and every deploy |
| failure cost | hours | hours | minutes |

**The boundary between A and B is the most important line in the project.** If chunking
could trigger re-extraction, every experiment would cost a full re-run and experiments
would stop. So the canonical format is rich enough that no chunker ever needs the original
file (`CANONICAL_FORMAT.md` §5).

**Clusters are fitted at deploy**, ✗ in the bundle (`CLAUDE.md` §5.17): `db prepare` fits
them for the database the corpus is loaded into, so the same bundle can be served at
another probe width or another `k` without a rebuild.

**CPU stages run in parallel across corpora; the GPU embed runs one corpus at a time.**
Several `ravel build --queue` runs extract and chunk side by side, and one `ravel queue run`
embeds what they queue, in order.

---

## 4. Artifact layout

```
sources/<ROOT>/                    read-only inputs, as the publisher names them
<workspace>/                       e.g. work/std
├── canon/<corpus>/                PHASE A: canonical documents, sharded parquet, shared by every variant
├── chunks/<corpus>/               PHASE B
├── signals/<corpus>/
├── sparse/<corpus>/
├── vectors/<corpus>/
├── state/                         the ledger (SQLite): what is done, failed, empty, deferred
├── queue/                         embed jobs waiting for the GPU
└── bundles/<corpus>/              PHASE C: the deliverable
    ├── manifest.json              model, instructions, pooling, chunker, source hashes
    ├── schema.sql · indexes.sql   generated from the manifest
    ├── chunks/ signals/ sparse/ vectors/   parquet shards
    ├── corpus.bm25.json           the BM25 vocabulary Vera loads
    ├── reference.txt · reference.npy       the canary's sentence and vector
    └── failed.jsonl · empty.jsonl
```

`canon/` sits outside every variant: "extract once, chunk many" made physical. Canonical
documents are sharded parquet, one row per document, never one file per document. Every path
is a URI (`file://`, `s3://`, `hf://`), so a build on another machine is configuration.

---

## 5. What crosses the boundary to Vera

One **Postgres schema per corpus**, written by `ravel db prepare` into the serving database
(`DATABASE.md`):

| table | holds | mutability |
|---|---|---|
| `chunks` | body, provenance, metadata, `tsv`, sparse vector, `indexable` | immutable after load (a trigger) |
| `chunk_vectors` | `(cluster_id, id, dense)`, sorted by cluster | rebuilt with the clusters |
| `clusters` (+ parents) | centroids, Vera's routing | replaced by a new deploy |
| `corpus_meta` | the manifest: vector space, instructions, scoring vocabulary, calibrated gate | written once, gate by `db calibrate` |
| `corpus_canary` | the reference sentence and vector | written once |
| `doc_status`, `doc_relations` | revoked / amended, and by what | sidecars, rebuildable |
| `doc_quality`, `corpus_regions` | the quality verdict, the regions named | sidecars, rebuildable |

Plus `corpus.bm25.json`, which Vera's engine loads for the domain. A new edition is a schema
built beside the live one and swapped by rename; nothing is mutated in place.

---

## 6. Where Ravel does not go

- **Collection.** No crawling, no site-specific scrapers. Sources arrive as files. `Krawl`
  owns that. The exception is a declared publisher bulk listing (`fetch:` in a corpus):
  the exact files it names, to the publisher's paths, so provenance is exact by
  construction (`SOURCE_US_CFR.md` §2).
- **Serving.** No query path, no API, no MCP surface. Vera owns that.
- **Generation.** Ravel may call an LLM as an *enricher* (summaries, QA pairs, entity
  extraction), and that output is a disposable signal — never a substitute for the
  source text, never part of provenance.

---

## 7. End-to-end trace · Hong Kong, 2026-12-05

```
1. ravel build hk_elegislation -w work/std --out work/std/bundles/hk_elegislation \
     --base-url http://localhost:8000/v1 --queue
                                   fetch the e-Legislation dumps (url map: every file cites
                                   its own address) → scan → extract by the hklm dialect
                                   → chunk → signals → sparse → queue the embed
2. ravel queue run -w work/std     verify the vLLM server against the reference, embed
                                   93,523 chunks, bundle (817 documents not in force → empty.jsonl)
3. ravel publish hk_elegislation -w work/std --repo Azzindani/HK_LAWS_2612
4. ravel db prepare work/std/bundles/hk_elegislation \
     --dsn "…dbname=std options=-csearch_path=hk_elegislation,public"
                                   47 clusters, load, chunk_vectors, provenance guard,
                                   BM25 and RUM indexes, canary 1.00000, verify: ready
5. Vera: add the domain to config/domains.std.json, restart; the canary passes, it serves
```

Steps 1-2 are the expensive ones and resume from wherever they died.
