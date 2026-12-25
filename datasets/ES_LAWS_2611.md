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

## At a glance

Spain's consolidated legislation, state and regional: Leyes, Leyes Orgánicas, Reales Decretos, Órdenes, international agreements and the laws of the autonomous communities.

| | |
|---|---|
| **kind of material** | Legislation and regulations. **No court decisions or case law** |
| **jurisdiction** | Spain, state (8,873 laws) and autonomous communities (3,625) |
| **language** | Spanish |
| **as of** | 2026-11-28 |
| **size** | 525,866 passages from 12,498 laws |
| **one row is** | one article, disposition or annex, or one part of a long one, with its citation (`Ley Orgánica 3/2018, Artículo 6`), its place in the text, a link to the source file and its embedding |
| **official text?** | No. The consolidated text has no legal value; the BOE or regional gazette as published does |
| **licence** | The BOE's open-data reuse conditions (Real Decreto 1495/2011) |
| **source** | Agencia Estatal Boletín Oficial del Estado, open-data API |

**What is not in it**

- Court decisions, judgments or case law of any court (Tribunal Supremo, Tribunal Constitucional).
- Earlier wordings of an article.
- Laws the BOE does not consolidate.

**What you can use it for**

- **Search the law by meaning.** Every row already carries its embedding, so a semantic
  search or a retrieval-augmented (RAG) assistant needs no embedding run over the corpus:
  only the questions go through the model (see *Use* below).
- **Answer with a citation a reader can check.** Each passage names its provision
  (`identifier`) and links to the file it was read from (`source_url`).
- **Look up a provision by its citation**: filter `identifier`, then read its neighbours
  in order with `doc_id` and `seq`.
- **Put several jurisdictions in one index.** Every dataset in this family (below) is
  embedded with the same model, so their vectors can be searched together.
- **Study legislation as data**: counts by type, year and structure, and the references between texts in the signal columns (*Signals*).
- **Build or test legal NLP**: pair passages with questions to train or evaluate a
  retriever.

**Good to know**

- Only the wording in force; the BOE keeps earlier wordings, this dataset reads the newest.
- It is a snapshot: the law changes after the date above.
- It is not the official text and not legal advice. Check the official publication before
  relying on a provision.

## Details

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

### Use

Search by meaning with the stored vectors (only the question is embedded):

```python
from datasets import load_dataset
from sentence_transformers import SentenceTransformer
import numpy as np

ds = load_dataset("Azzindani/ES_LAWS_2611", split="train")
model = SentenceTransformer("Qwen/Qwen3-Embedding-0.6B")
q = model.encode(["Instruct: Given a legal or regulatory question, retrieve passages that answer it\n"
                  "Query: protección de datos personales de los trabajadores"], normalize_embeddings=True)
E = np.asarray(ds["embedding"], dtype=np.float32)          # 525,866 x 1,024
for i in np.argsort(-(E @ q[0]))[:5]:
    print(ds[int(i)]["identifier"], "·", ds[int(i)]["source_url"])
```

Look up a provision by its citation, and read it in its place:

```python
from datasets import load_dataset

ds = load_dataset("Azzindani/ES_LAWS_2611", split="train")
hit = ds.filter(lambda x: x == "Ley Orgánica 3/2018, Artículo 6", input_columns="identifier")
for row in hit:
    print(row["heading_path"])
    print(row["body"])
```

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

## Other datasets in this family

Built the same way by [Ravel](https://github.com/azzindani/Ravel), with the same core columns
and the same embedding model, so they can be loaded side by side or into one index. All
are legislation, regulations or collective agreements; none holds court decisions.

| dataset | what it holds |
|---|---|
| [`ID_REG_RAG_2611`](https://huggingface.co/datasets/Azzindani/ID_REG_RAG_2611) | Indonesia: national and regional regulations (Undang-Undang, PP, Perpres, Perda, Perbup …) |
| [`FR_LAWS_2611`](https://huggingface.co/datasets/Azzindani/FR_LAWS_2611) | France: codes, laws, decrees and arrêtés in force (Légifrance / LEGI) |
| [`FR_AGREEMENTS_2611`](https://huggingface.co/datasets/Azzindani/FR_AGREEMENTS_2611) | France: collective labour agreements in force and their extension orders (KALI) |
| [`FR_GAZETTE_2611`](https://huggingface.co/datasets/Azzindani/FR_GAZETTE_2611) | France: the Journal officiel, every text as published since 1990 (JORF) |
| [`US_FR_2611`](https://huggingface.co/datasets/Azzindani/US_FR_2611) | United States: Federal Register 2017-2025 (rules, proposed rules, notices) |
| [`ES_LAWS_2611`](https://huggingface.co/datasets/Azzindani/ES_LAWS_2611) | Spain: consolidated state and regional legislation (BOE) (this dataset) |
| [`JP_LAWS_2611`](https://huggingface.co/datasets/Azzindani/JP_LAWS_2611) | Japan: Acts, Cabinet orders and ministerial ordinances in force (e-Gov) |
| [`EU_LAWS_2611`](https://huggingface.co/datasets/Azzindani/EU_LAWS_2611) | European Union: regulations, directives and decisions in force, in English (EUR-Lex) |
| [`US_CFR_2611`](https://huggingface.co/datasets/Azzindani/US_CFR_2611) | United States: Code of Federal Regulations, official annual edition, all titles |
| [`UK_LAWS_2612`](https://huggingface.co/datasets/Azzindani/UK_LAWS_2612) | United Kingdom: Public General Acts in force (legislation.gov.uk) |
| [`AT_LAWS_2612`](https://huggingface.co/datasets/Azzindani/AT_LAWS_2612) | Austria: federal laws, ordinances and treaties in force (RIS) |
| [`TW_LAWS_2612`](https://huggingface.co/datasets/Azzindani/TW_LAWS_2612) | Taiwan: laws and orders in force (全國法規資料庫) |
| [`CA_LAWS_2611`](https://huggingface.co/datasets/Azzindani/CA_LAWS_2611) | Canada: consolidated federal Acts and regulations, in English (Justice Laws) |
| [`DE_LAWS_2611`](https://huggingface.co/datasets/Azzindani/DE_LAWS_2611) | Germany: federal laws and ordinances in force (Gesetze im Internet) |
| [`NO_LAWS_2612`](https://huggingface.co/datasets/Azzindani/NO_LAWS_2612) | Norway: laws and central regulations in force (Lovdata) |
| [`HK_LAWS_2612`](https://huggingface.co/datasets/Azzindani/HK_LAWS_2612) | Hong Kong: Ordinances, subsidiary legislation and the Basic Law in force, in English |
| [`SE_PARLIAMENT_2612`](https://huggingface.co/datasets/Azzindani/SE_PARLIAMENT_2612) | Sweden: parliamentary record, bills, committee reports, motions (Riksdagen), no embeddings |
| [`JP_PARLIAMENT_2612`](https://huggingface.co/datasets/Azzindani/JP_PARLIAMENT_2612) | Japan: minutes of the National Diet, every sitting of both Houses since 1947 (NDL) |
| [`US_CODE_2612`](https://huggingface.co/datasets/Azzindani/US_CODE_2612) | United States: the United States Code, every title in force (OLRC) |
| [`US_CONSTITUTION_2612`](https://huggingface.co/datasets/Azzindani/US_CONSTITUTION_2612) | United States: the Constitution and its 27 amendments (National Archives) |
| [`EU_TREATIES_2612`](https://huggingface.co/datasets/Azzindani/EU_TREATIES_2612) | European Union: TEU, TFEU, protocols and the Charter of Fundamental Rights, in English (Cellar) |
| [`SE_LAWS_2612`](https://huggingface.co/datasets/Azzindani/SE_LAWS_2612) | Sweden: statutes and ordinances in force, in Swedish (SFS, Riksdagen) |
| [`FR_TAX_2612`](https://huggingface.co/datasets/Azzindani/FR_TAX_2612) | France: the tax administration's official commentary on tax law (BOFiP-Impôts) |
| [`UK_TAX_2612`](https://huggingface.co/datasets/Azzindani/UK_TAX_2612) | United Kingdom: HM Revenue and Customs' internal manuals, guidance on tax law (GOV.UK) |
| [`FR_CASELAW_2611`](https://huggingface.co/datasets/Azzindani/FR_CASELAW_2611) | France: court decisions, Conseil d'État, Cour de cassation, courts of appeal, Conseil constitutionnel (DILA) |
| [`EU_CASELAW_2612`](https://huggingface.co/datasets/Azzindani/EU_CASELAW_2612) | European Union: judgments of the Court of Justice and the General Court, in English (Cellar) |
| [`FR_CNIL_2611`](https://huggingface.co/datasets/Azzindani/FR_CNIL_2611) | France: decisions of the data-protection authority, CNIL (DILA) |
| [`FI_LAWS_2612`](https://huggingface.co/datasets/Azzindani/FI_LAWS_2612) | Finland: statutes never amended, in Finnish (Finlex); a partial set, replaced by FI_STATUTES_2612 |
| [`FI_STATUTES_2612`](https://huggingface.co/datasets/Azzindani/FI_STATUTES_2612) | Finland: every statute in force with a consolidated text, in Finnish (Finlex) |
