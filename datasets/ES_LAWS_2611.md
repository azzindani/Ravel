---
license: other
license_name: boe-open-data-reuse-rd-1495-2011
language:
  - es
pretty_name: Spanish consolidated legislation, state and regional (BOE, 2026-11-28)
size_categories:
  - 100K<n<1M
task_categories:
  - text-retrieval
  - feature-extraction
  - question-answering
tags:
  - legal
  - regulations
  - legislation
  - spain
  - spanish
  - rag
  - embeddings
configs:
  - config_name: default
    data_files:
      - split: train
        path: data/train-*.parquet
---

# Spanish consolidated legislation (BOE), snapshot 2026-11-28

Every law the Agencia Estatal Boletín Oficial del Estado consolidates, state and regional,
in Spanish, as its [open-data API](https://www.boe.es/datosabiertos/) serves it
(`legislacion-consolidada`). The data is split into retrieval-ready chunks. Each chunk
carries its citation, the law it belongs to, its location in that law and the URL it was
read from, plus the laws it cites.

- **525,866 chunks** from **12,498 laws**: 3,814 Leyes, 3,550 Reales Decretos, 2,422
  Órdenes, 842 Resoluciones, 322 Reales Decretos-leyes, 290 Decretos-leyes, 254
  international agreements, 207 Leyes Forales, 184 Leyes Orgánicas and the rest (Circulares,
  Decretos, Instrucciones …). 8,873 are state law (`ámbito` Estatal) and 3,625 regional
  (Autonómico).
- By unit: 363,712 article chunks (`Artículo`, or `Primero`, `Segundo` … in an Orden),
  92,847 dispositions (`Disposición adicional`, `transitoria`, `derogatoria`, `final`),
  39,084 annexes, 10,752 chunks of text a heading holds itself, and 19,471 chunks of a law's
  own text outside these (preamble, signatures, editor's notes).
- **One chunk per unit.** A unit is split only when it is longer than 4,096 tokens,
  counted in the embedder's own tokenizer (Qwen3); 21,813 chunks are one part of several.
  Every corpus in this family is built to the same standard (Ravel
  `docs/pipeline/STANDARD.md`).
- Every chunk has a citation (`identifier`, e.g. `Ley Orgánica 3/2018, Artículo 6`).
- The text is the wording in force: the BOE keeps every version of each article, and the
  newest is the one read. Each law is at its latest consolidation as of 2026-11-28.

**Not the official text.** The consolidated text has no legal value; only the Boletín
Oficial del Estado (or the regional gazette) as published does.

## Columns

| column | example | meaning |
|---|---|---|
| `identifier` | `Ley Orgánica 3/2018, Artículo 6` · `Real Decreto 1347/1992, ANEXO A` · `Orden de 2 de junio de 1994, Primero` | the citation of the article, disposition or annex the chunk is from; a law with no official number cites by its date |
| `body` | `1. De conformidad con lo dispuesto en el artículo 4.11 del Reglamento (UE) 2016/679, ...` | the text, verbatim from the XML |
| `part_n`, `part_of` | `1`, `3` | a unit longer than 4,096 tokens is split on paragraph boundaries, a long table by rows; 21,813 chunks are one part of several |
| `heading_path` | `Ley Orgánica 3/2018, de 5 de diciembre, de Protección de Datos ... › TÍTULO II Principios de protección de datos › Artículo 6. ...` | full location, joined by ` › ` |
| `regulation_type` | `Ley`, `Real Decreto`, `Orden`, `Ley Orgánica`, `Real Decreto-ley`, `Acuerdo Internacional` | the law's rank as the BOE states it (`rango`) |
| `regulation_number` | `3/2018`, `SCO/2088/2006` | the official number (`numero_oficial`); 91.1% of chunks, the rest have none |
| `about` | `de 5 de diciembre, de Protección de Datos Personales y garantía de los derechos digitales.` | the law's title after its rank and number (98.0%) |
| `year`, `effective_date` | `2018`, `2018-12-05` | the law's date (`fecha_disposicion`) |
| `enacting_body` | `Jefatura del Estado` | the department that issued it (`departamento`) |
| `chapter` | `TÍTULO II Principios de protección de datos` | the outermost heading the chunk is in, where the law has one (60.6%) |
| `article` | `Artículo 6` | the article or disposition (95.4%) |
| `locator_section` | `Artículo 6. Tratamiento basado en el consentimiento del afectado` | the chunk's own heading |
| `source_url` | `https://www.boe.es/datosabiertos/api/legislacion-consolidada/id/BOE-A-2018-16673` | the API document the law was read from |
| `source_sha256` | | SHA-256 of the XML file |
| `source_title` | | the file: `<id>/<consolidation date>.xml` |
| `attrs` | `{"unit": "article"}` | JSON: `law`, `article`, `disposition`, `annex`, `division1`-`division5` (libro, título, capítulo, sección, subsección) |
| `id`, `doc_id`, `seq`, `block_ids`, `token_count` | | deterministic chunk id, source hash, order and blocks within the law, token count (Qwen3's tokenizer) |
| `chunker`, `chunker_version`, `config_hash`, `profile` | `markup`, `1.2`, ..., `es_boe@1.0` | how it was built |
| `locator_page` | | empty: not read from this source |
| `embedding` | 1,024 x float16 | the chunk's dense vector, unit length (see Embeddings) |

### Signals

Read from each chunk's own text by a rule declared in the profile. The list is distinct, in
order of first appearance; an empty list means none was found.

| column | type | example | share of chunks |
|---|---|---|---|
| `regulation_references` | list | `["Ley 39/2015", "Real Decreto 203/2021"]`: laws cited by rank and number | 32.9% |

`paragraph_first` and `paragraph_last` are empty: the profile's paragraph pattern finds no
numbered paragraph in this source.

`sources/manifest.jsonl` lists every file used (path, URL, bytes, SHA-256), and
`sources/current.txt` is the snapshot list.

## Not included

- Earlier wordings of an article (the BOE keeps them; this dataset reads the one in force).
- The analysis section (subjects, references to other laws) and the ELI metadata.

## Embeddings

Every chunk carries its embedding (added 2026-12-05, same rows and ids). `embedding` is the
vector of exactly this text:

```
Citation: {identifier}
Location: {heading_path}

{body}
```

| | |
|---|---|
| model | [`Qwen/Qwen3-Embedding-0.6B`](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B) at revision `97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3` |
| pooling | last token, left padding, L2-normalised; max length 8,192 tokens (1 chunk is longer and is embedded cut to it) |
| documents | embedded bare, no instruction |
| queries | prefix `Instruct: Given a legal or regulatory question, retrieve passages that answer it\nQuery: ` (the model card's format) |
| precision | float16 |
| served by | vLLM, checked against the `transformers` reference (float32, on the CPU) on this corpus's chunks before the run: min cosine 1.00000 |

The vectors are unit length, so cosine similarity is a dot product. They are in the same
space as `Azzindani/CA_LAWS_2611`, `Azzindani/US_CFR_2611`, `Azzindani/JP_LAWS_2611`,
`Azzindani/DE_LAWS_2611`, `Azzindani/EU_LAWS_2611`, `Azzindani/US_FR_2611`,
`Azzindani/FR_LAWS_2611` and `Azzindani/ID_REG_RAG_2611`, so one index can hold them all.

## Technical details

| | |
|---|---|
| build | Ravel bundle `8f771b90994e`, manifest SHA-256 `03b941a93fad6234…`, source manifest `b45897b413ce213c…`, vectors `dc36e77a9eef`; chunker `markup 1.2`, profile `es_boe@1.0`, dialect `boe@1.0` |
| size | 525,866 chunks, 12,498 laws, 250,535,057 tokens (Qwen3) |
| chunk length (Qwen3 tokens) | median 206 · p90 1,029 · p99 4,008 · max 9,037 |
| over the budget | 1 chunk is longer than 4,096 tokens (and 8,192): a single paragraph with nowhere to split |
| files | `data/train-*.parquet`, 9 shards; `embedding` is a fixed-size list of 1,024 float16 |
| sparse index | the build also fits BM25 (20,000 terms, k1 1.5, b 0.75, over 525,801 chunks) for hybrid search. It is not in this dataset |

## How it was built

Built with [Ravel](https://github.com/azzindani/Ravel):

```
ravel sources fetch es_boe     # the API's listing, then one XML per law: 12,498 fetched, 0 failed
ravel build es_boe --no-fetch -w work/std --out work/std/bundles/es_boe --base-url http://localhost:8000/v1 --queue
                               # extract (12,498, 0 failed) · chunk (markup, es_boe@1.0, 4,096 Qwen3 tokens)
                               # · signals · sparse · verify-backend, then queued
ravel queue run -w work/std --follow   # embed (vLLM) · bundle, one corpus at a time
ravel publish es_boe -w work/std --repo Azzindani/ES_LAWS_2611   # this dataset
```

There is no code specific to Spain. Every element name, heading rule and number pattern is
declared in YAML (`registry/dialects/boe@1.0.yaml`), and the citation forms and the signal
pattern are in the profile (`registry/profiles/es_boe@1.0.yaml`). The method is in Ravel's
`docs/sources/SOURCE_ES_BOE.md`.
