# PROGRESS.md — Ravel

What is built, what is not, and where every corpus stands. As of 2026-12-25 (v0.1.0).

## Corpora

**Loaded in Vera's database** (`std`, one schema each) **and published** as `Azzindani/<NAME>`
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
| `fr_jorf` | `FR_GAZETTE_2611` | 2,578,614 |
| `fr_juri` | `FR_CASELAW_2611` | 1,444,545 |
| `jp_kokkai` | `JP_PARLIAMENT_2612` | 787,121 |
| `eu_curia` | `EU_CASELAW_2612` | 210,871 |
| `fi_finlex` | `FI_STATUTES_2612` | 102,148 |
| `fr_cnil` | `FR_CNIL_2611` | 14,675 |
| `se_sfs` | `SE_LAWS_2612` | 125,171 |
| `fr_bofip` | `FR_TAX_2612` | 95,092 |
| `uk_hmrc` | `UK_TAX_2612` | 70,802 |
| `us_code` | `US_CODE_2612` | 53,274 |
| `eu_treaties` | `EU_TREATIES_2612` | 809 |
| `us_constitution` | `US_CONSTITUTION_2612` | 102 |
| **27** | | **11,001,501** |

`jp_kokkai` is served when a question names it. `fi_finlex` replaced the statutes never amended (`FI_LAWS_2612`,
47,244 chunks, still published) on 2026-12-26.

**In progress**:

| corpus | what | stage |
|---|---|---|
| `se_riksdagen` | Sweden, Riksdag documents | published text only (`SE_PARLIAMENT_2612`); 1,536,952 chunks, embedding |
| `at_judikatur` | Austria, case law | built (2,571,122 chunks); published text only (`AT_CASELAW_2612`), ✗ embedded: held out of the queue (2026-12-26). Its raw files: `RAW_AT_JUDIKATUR`. To embed it from the dataset: `ravel pull-dataset at_judikatur --from Azzindani/AT_CASELAW_2612 -w work/std`, `ravel sparse`, `ravel queue add` |
| `us_irm` | United States, the Internal Revenue Manual | 41,552 chunks, published with embeddings (`US_TAX_2612`); ✗ loaded in Vera |
| `wto` | the WTO agreements | 551 chunks, published with embeddings (`WTO_AGREEMENTS_2612`); ✗ loaded in Vera |
| `uk_immigration` | United Kingdom, the Immigration Rules | 2,414 chunks, published with embeddings (`UK_IMMIGRATION_2612`); loaded in Vera, ✗ served: its test is not finished |
| `uk_tax_treaties` | United Kingdom, double taxation treaties | 4,506 chunks, published with embeddings (`UK_TAX_TREATIES_2612`); loaded in Vera, ✗ served: its test is not finished |
| `hcch` | the Hague Conventions | 1,321 chunks, published with embeddings (`HAGUE_CONVENTIONS_2612`); loaded in Vera, ✗ served: its test is not finished |
| `basel` | the Basel Framework | 4,742 chunks, published with embeddings (`BASEL_FRAMEWORK_2612`); loaded in Vera, ✗ served: its test is not finished |
| `de_rii` | Germany, federal case law | closed 2026-12-26: the site's `robots.txt` shuts our fetcher out (`SOURCES_NEXT.md`) |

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
