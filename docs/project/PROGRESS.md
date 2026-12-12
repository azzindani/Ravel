# PROGRESS.md — Ravel

What is built, what is not, and where every corpus stands. As of 2026-12-06 (v0.1.0).

## Corpora

**Served by Vera** (database `std`, one schema each) **and published** as `Azzindani/<NAME>`
with embeddings, every one built to the 1.0 standard (`STANDARD.md`):

| corpus | dataset | chunks |
|---|---|---|
| `id_reg_markdown` | `ID_REG_RAG_2611` | 1,286,238 |
| `fr_legi` | `FR_LAWS_2611` | 787,485 |
| `us_fr` | `US_FR_2611` | 532,017 |
| `es_boe` | `ES_LAWS_2611` | 525,866 |
| `jp_egov` | `JP_LAWS_2611` | 519,066 |
| `eu_lex` | `EU_LAWS_2611` | 290,367 |
| `us_cfr` | `US_CFR_2611` | 275,628 |
| `uk_legislation` | `UK_LAWS_2612` | 250,244 |
| `tw_law` | `TW_LAWS_2612` | 170,329 |
| `ca_laws` | `CA_LAWS_2611` | 154,094 |
| `de_gii` | `DE_LAWS_2611` | 126,041 |
| `no_lovdata` | `NO_LAWS_2612` | 116,807 |
| `fr_kali` | `FR_AGREEMENTS_2611` | 216,697 |
| `at_ris` | `AT_LAWS_2612` | 173,875 |
| `hk_elegislation` | `HK_LAWS_2612` | 93,523 |
| **15** | | **5,518,277** |

**In progress**, toward 10M chunks of legal and government records:

| corpus | what | stage |
|---|---|---|
| `fr_juri` | France, case law (JADE, CASS, CAPP, INCA, CONSTIT) | embedding (1.44M chunks), first in the queue |
| `se_riksdagen` | Sweden, Riksdag documents | published text only (`SE_PARLIAMENT_2612`); embedding queued after `fr_juri` |
| `fr_jorf` | France, the Journal officiel | published as `FR_GAZETTE_2611`, with embeddings (2026-12-12) |
| `fi_finlex` | Finland, statutes (Akoma Ntoso) | served with the never-amended statutes only; every version refetched, rebuild next |
| `fr_cnil` | France, the CNIL's deliberations | built (9,937 deliberations, 14,675 chunks); embedding queued |
| `eu_curia` | EU case law (Court of Justice, General Court) | building (18,620 documents) |
| `at_judikatur` · `jp_kokkai` · `de_rii` | Austrian case law, the Diet's record, German federal case law | fetching; profiles next |

The order of new sources and why: `SOURCES_NEXT.md`.

## The pipeline

- [x] Fetch kinds: `archive_index`, `archive_url`, `listing`, `json_api`, `sparql`,
      `github`, `govinfo_cfr`, `govinfo_tree`, `ecfr`, `local`, with url maps so every
      document cites its own address — `src/sources/`
- [x] Extractors: XML with dialects in YAML (one per publisher), docling for PDF, native
      text, HTML and markdown; profile-driven structuring; a three-way text-quality gate —
      `src/extract/`, `registry/dialects/`
- [x] A document that states it holds nothing (not in force, metadata only) is recorded
      `empty`, bundled apart, ✗ counted as a failure
- [x] Chunker registry and the profile-driven `unit` chunker with provenance; CJK counted
      by character — `src/chunk/`
- [x] Signals, citations, relations (revokes / replaces / amends) and the document status
      Vera's currency rule reads; BM25 vocabulary and sparse vectors — `src/enrich/`
- [x] Embedding through the docker vLLM server, checked by `verify-backend` against the
      model's reference first; one corpus at a time through `ravel queue run` — `src/embed/`
- [x] Bundle: manifest, generated schema, parquet shards, inventory, `failed.jsonl` /
      `empty.jsonl` — `src/bundle/`
- [x] `ravel build` (from nothing), `ravel update` (a new snapshot as a delta, vectors
      reused by text), `ravel publish` (a dataset with its card) — `src/cli.py`
- [x] `ravel db prepare` into a schema of a shared database: clusters and parents,
      `chunk_vectors` in cluster order, provenance guard, BM25 and RUM indexes, canary,
      verify; `ravel db calibrate` writes the gate floor — `src/db/`
- [x] Published registry files frozen by test — `registry/published.yaml`
- [x] Every CPU stage in worker processes, the same output at any count: scan, extract,
      chunk, signals, sparse (`CLAUDE.md` §5.21, `ravel bench-workers`); a resume skips what
      is done, empty or quarantined, and checks a linked text by hashing the files it read
- [x] CI: ruff, `mypy --strict`, the suite on three platforms, generated SQL against real
      pgvector
- [ ] OCR for scanned pages: deferred documents are counted, ✗ yet read
- [ ] Scoring tables (authority, structural) in the 1.0 profiles, for Vera's metadata prior
- [ ] MCP authoring server; the HTTP parse service
- [ ] Remote working state (R2) for builds on rented GPU
