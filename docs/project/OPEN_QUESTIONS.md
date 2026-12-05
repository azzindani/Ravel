# OPEN_QUESTIONS.md — Ravel

Decisions not yet made, each with a leaning and what would settle it. A settled one keeps its
number and says in a line what was decided and where it lives now.

---

## 1. ~~First embedding model~~ · settled

Qwen3-Embedding-0.6B at 1024 dimensions, for every corpus built (`registry/embedders/`). It
fits the 8 GB local GPU through vLLM, and Vera serves 13 corpora in that one space, so a query
is embedded once. A larger model would re-embed every corpus and move Vera's query embedder
off a 2-vCPU box; nothing measured asks for it.

## 2. Checkpoint store

Must survive a rented box's death (`EXECUTION.md` §4). Today working state is local
(`work/`) and published bundles go to Hugging Face datasets (`Azzindani/*`), which serves
versioning and sharing well.

**Leaning:** R2 for working state if a build moves to rented GPU again; HF for published
bundles, as now. **Settles it:** the first build that has to survive a reclaimed box.

## 3. Page rasters for the omni path

Does the canonical document keep page images, or a recipe to regenerate them
(`CANONICAL_FORMAT.md` §7)? **Leaning:** the recipe, with sources hash-verified.
**Settles it:** whether an omni embedder enters the plan.

## 4. ~~SmolDocling on Indonesian pages~~ · reframed, settled

Typography does not encode structure in Indonesian regulations (2.7% of markers bold), so
headings come from profile patterns. PDFs are extracted by docling (`docling_pdf`), with the
text layer used when it is good (`EXTRACTION.md`, `ABSORPTION.md` §16).

## 5. Document factors: denormalized or joined?

Type, status, hierarchy, dates (`ENRICHMENT.md` §3). Status lives in a sidecar
(`doc_status`) that Vera reads per pool, which handles revocation without a rewrite.
**Open:** whether type and hierarchy are copied onto chunks for scoring tables, now that
Vera ranks every `std` domain without a metadata prior (Vera `SCORING.md` §8).
**Settles it:** the first scoring table declared in a 1.0 bundle, and its cost on 2 vCPU.

## 6. Overlap and heading prepending

**Leaning:** no overlap for structure-chunked corpora, `path+body` as the template, as every
1.0 corpus is built (`STANDARD.md`). **Settles it:** a sweep that shows otherwise.

## 7. ~~Corpus size for Indonesia~~ · settled

Measured (`ABSORPTION.md` §1), then rebuilt: `id_reg_markdown`, 1,286,238 chunks.

## 8. ~~Who writes Vera's schema~~ · settled

Ravel generates the corpus schema inside `ravel db prepare`, one Postgres schema per corpus.
Vera's `migrations/` keeps only post-ingest SQL a table generator cannot express (the
provenance trigger, indexes added later), applied by hand.

## 9. Does `score_sample` belong in the MCP surface?

**Leaning:** include it, hard-capped at sample size, the cap not raisable from the tool.
**Settles it:** the MCP authoring server being built (✗ yet).

## 10. Several boxes on one build

The content-addressed ledger gives resume for free but does not let two boxes share a build
without racing. Embedding runs through one local queue (`ravel queue run`), one corpus at a
time. **Leaning:** partition by shard range per box. **Settles it:** the first build that
wants two boxes.

## 11. HTTP endpoint auth

**Leaning:** internal only, no auth, not exposed; sandbox extraction if it ever faces
untrusted input. **Settles it:** a real external consumer.
