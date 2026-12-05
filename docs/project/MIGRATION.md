# MIGRATION.md — Ravel

What Ravel absorbed from the code before it, and the rules for porting anything more. What the
incumbent corpus taught is `ABSORPTION.md`.

---

## 1. What was absorbed

| from | became |
|---|---|
| `Vera/dev_tools/pre_embed/` (`sparse.py`, `batching.py`, `ingest.py`'s invariants) | `src/enrich/sparse*.py`, `src/runtime/batching.py`, the manifest, ledger and preflight |
| `notebooks/docling/` (SmolDocling, docling runners, the regulation parsers) | `src/extract/` (`docling_pdf`, native) and `registry/profiles/id_regulation*.yaml` |
| `notebooks/preprocess/`, `06_ID_Legal/core/legal_vocab.py` | profile vocabularies and lexicons in `registry/` |
| `notebooks/embedding/` | `src/embed/`, embedding through vLLM |
| `06_ID_Legal/document_parser/` | the shape of the extractor interface; the code rewritten |

Not absorbed: crawling (`Krawl`), serving and UI (Vera and the agents), fine-tuning, and
`06_ID_Legal/config.py`, which was read for its domain knowledge and re-expressed as registry
data.

---

## 2. Porting rules

A notebook is not a stage. Porting means extracting the logic and discarding the workflow
around it.

1. **One notebook → one registered component** (extractor, cleanup, chunker, enricher,
   embedder) with an `id` and a `version`.
2. **Parameters become config.** Every hardcoded path, batch size, model name, threshold and
   regex moves into config or the registry. Anything left hardcoded is invisible to the
   cache key, and therefore a correctness bug (`LOOPHOLES.md` §1).
3. **Output is validated.** An extractor's output passes `canon validate` or it does not
   ship. Output that "looked right" is not evidence.
4. **No cell-order dependence.** A component is a pure function of its inputs.
5. **Progress and checkpoints come from the runtime**, ✗ the component: no loops, retries,
   progress bars or file writing inside it.
6. **Port the latest working version, review the earlier ones**: they often handle cases the
   latest quietly dropped.
7. **Validate a port by output equivalence on a fixture**, ✗ by "it runs".

---

## 3. What stays in Vera

- **The query embedder** (`Vera/dev_tools/pre_embed/server.py`): the query side of the space,
  on the serving box. Corpora are embedded here.
- **The fixtures and a few eval tools** still import Vera's old `pre_embed` ingest path; it
  builds no corpus. Its `batching.py` is frozen; Ravel's copy is the one maintained.
- **The labelled questions.** Vera's `dev_tools/eval/` holds every question set and is the
  origin. Ravel's `eval/id_legal/queries@v1.jsonl` is an import of the first 50
  (`tools/import_vera_queries.py`), chunk ids dropped because a re-chunk changes them. Edit
  labels in Vera.
- **The schema is Ravel's.** Vera's `migrations/` holds only post-ingest SQL applied by hand;
  `src/bundle/schema.py` generates the corpus schema from the manifest.

---

## 4. The acceptance test, and how it closed

The plan was to load the incumbent as a baseline bundle, score it, rebuild Indonesia, and
promote the rebuild only if it beat the baseline. **✗ run as written:** the incumbent could not
load into a schema that requires provenance (`ABSORPTION.md` §3), and it was retired without a
bundle score. Indonesia is judged instead on Vera's labelled sets: `id_reg_markdown` scores
88.5% at @25 on its 468 fresh questions in Vera's `std` (Vera `SCALING.md` §4), against a
target of 95%.
