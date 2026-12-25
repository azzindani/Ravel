# Ravel

[![CI](https://github.com/azzindani/Ravel/actions/workflows/ci.yml/badge.svg)](https://github.com/azzindani/Ravel/actions/workflows/ci.yml)

**Unravel documents into threads; ravel the threads into a corpus.** The offline compiler
that turns a publisher's legal and government documents into a versioned, verifiable corpus
bundle, which [Vera](https://github.com/azzindani/Vera) serves and the Hugging Face Hub
publishes.

`ravel` is a contranym: it means both *to tangle* and *to untangle*. Both halves are the job:
pull documents apart into clean structured threads (headings, provisions, tables,
citations), then weave them into one searchable fabric.

---

## What it has built · 2026-12-25 · v0.1.0

21 corpora of 14 jurisdictions, **10,601,347 chunks**, each published as `Azzindani/<NAME>`
with embeddings and loaded in one Vera database:

| | | | |
|---|---|---|---|
| Indonesia · 1,286,238 | France · 787,485 | US Federal Register · 532,017 | Spain · 525,866 |
| Japan · 519,066 | European Union · 290,367 | US CFR · 275,628 | United Kingdom · 250,244 |
| French collective agreements · 216,697 | Austria · 173,875 | Taiwan · 170,329 | Canada · 154,094 |
| Germany · 126,041 | Norway · 116,807 | Hong Kong · 93,523 | Finland, statutes never amended · 47,244 |
| French official journal · 2,578,614 | French case law · 1,444,545 | Minutes of Japan's Diet · 787,121 | EU case law · 210,871 |
| French CNIL decisions · 14,675 | | | |

Published and not loaded yet, 345,250 chunks: the United States Code (53,274) and Constitution (102),
the EU treaties and Charter (809), Sweden's statutes (125,171), and the tax guidance of France (95,092) and the United Kingdom (70,802).

In progress: Sweden's Riksdag, Austrian case law and all of Finland's statutes ([docs/project/PROGRESS.md](docs/project/PROGRESS.md)).
What each release holds: [CHANGELOG.md](CHANGELOG.md).

## What it does

```
fetch → scan → extract → canonical document → chunk → signals → sparse → embed → bundle
                └── cached, built once ──┘    └──────── re-run per variant ────────┘
                                                        → db prepare → calibrate → publish
```

A corpus is one YAML file (`corpora/`) naming its publisher's bulk source, its profile and its
vector space. Everything specific to a publisher (its XML elements, its citation patterns,
its document types) is data in `registry/`, never code. The output is a **bundle**: parquet
shards plus a manifest pinning the model, instructions, pooling, chunker and source hashes
that produced it. `ravel db prepare` turns a bundle into a Postgres schema Vera serves.

## What it is not

- **Not a crawler.** It downloads only a publisher's declared bulk source, to the
  publisher's own paths, and never scrapes.
- **Not a search engine.** Ravel writes; Vera reads.
- **Not a notebook.** Every stage is resumable, idempotent, and keyed by content hash.

## Run it

```bash
ravel build <corpus> -w work/std --out work/std/bundles/<corpus> --base-url http://localhost:8000/v1 --queue
ravel queue run -w work/std --follow           # the GPU embed, one corpus at a time
ravel db prepare work/std/bundles/<corpus> --dsn "…dbname=std options=-csearch_path=<corpus>,public"
ravel publish <corpus> -w work/std --repo Azzindani/<NAME>
```

The embedding server is the docker vLLM container (`docker/compose.vllm.yml`), checked with
`ravel verify-backend` before anything is embedded through it. The whole lifecycle is in
[CLAUDE.md](CLAUDE.md) §6.

## Design principles

1. **Extract once, chunk many.** Extraction is expensive and deterministic; chunking is cheap
   and experimental. Never re-extract to re-chunk.
2. **Provenance is immutable; enrichment is disposable.** They never share a table.
3. **Corpus knowledge is data.** A new publisher is a corpus YAML, a profile and a dialect,
   following [docs/sources/ADDING_A_SOURCE.md](docs/sources/ADDING_A_SOURCE.md).
4. **Resume is the execution model.** A run is killed and resumed with no work lost.
5. **A variant is a first-class object.** Two corpora that cannot be scored against each
   other cannot be improved.

## Docs

[docs/README.md](docs/README.md) indexes everything. Start with
[docs/design/ARCHITECTURE.md](docs/design/ARCHITECTURE.md) (the stage graph, what crosses to
Vera) and [docs/pipeline/PIPELINE.md](docs/pipeline/PIPELINE.md) (the layers, in order).

## Relationship to Vera

```
Ravel (offline, GPU, transient)          Vera (online, CPU, always-on)
─────────────────────────────────        ─────────────────────────────
sources → bundle → Postgres schema ────► query → gate → route → search → cite
    owns the schema                          reads the schema
```

Ravel owns the schema because Ravel is the only thing that writes. The seam is the
**`corpus_meta` row**: Ravel stamps the manifest and the calibrated gate into it, Vera reads
it at startup and builds its query embedder to match, and Vera's canary refuses a space it
cannot reproduce. The bundle, ✗ the database, is the authoritative record of how a corpus
was made. Vera holds the labelled question sets that judge every corpus.

Vera: **[github.com/azzindani/Vera](https://github.com/azzindani/Vera)**

Family: Folio · Pipeline · Sift · Vera · **Ravel**.
