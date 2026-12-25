---
license: other
license_name: licence-ouverte-2.0
license_link: https://www.etalab.gouv.fr/licence-ouverte-open-licence/
language:
  - fr
pretty_name: Decisions of the French data-protection authority (DILA CNIL, dump of 2026-11-08)
size_categories:
  - 10K<n<100K
task_categories:
  - text-retrieval
  - feature-extraction
  - question-answering
tags:
  - legal
  - data-protection
  - gdpr
  - regulator
  - france
  - french
  - rag
  - embeddings
configs:
  - config_name: default
    data_files:
      - split: train
        path: data/train-*.parquet
---

# Decisions of the French data-protection authority (DILA CNIL), dump of 2026-11-08

## At a glance

The deliberations of the Commission nationale de l'informatique et des libertés (CNIL):
its opinions, authorisations, sanctions, formal notices, standards and recommendations, as
the DILA publishes them behind Légifrance.

| | |
|---|---|
| **kind of material** | Decisions and opinions of a regulator. **Not legislation, not court decisions** |
| **jurisdiction** | France |
| **language** | French |
| **as of** | the DILA dump of 2026-11-08 |
| **size** | 14,675 passages from 9,937 deliberations, 1979 to 2026 |
| **one row is** | one deliberation, or one part of a long one, with its citation (`Délibération 94-053 du 21 juin 1994`), its type, date and embedding |
| **embeddings** | Qwen3-Embedding-0.6B, 1,024 dimensions, float16 (see Embeddings) |
| **official text?** | No. The reference is Légifrance and the Journal officiel |
| **licence** | Licence Ouverte / Open Licence 2.0 (Etalab) |
| **source** | DILA, open data CNIL |

**What is not in it**

- What the CNIL publishes only on its own site (guides, news, its sanction summaries).
- A web page per deliberation: `source_url` points into the DILA bulk archive. The
  Légifrance page is found by its id (`source_title`, e.g. `CNILTEXT000017652446`).

**What you can use it for**

- **Find how the regulator applied data-protection law** to a kind of processing.
- **Follow a decision to the law it applies**: `text_references`, `code_references` and
  `eu_references` (the GDPR, the 1995 directive) name what it cites.

**Good to know**

- Sanctions may name organisations. It is a snapshot and not legal advice.

## Details

| type | deliberations | passages |
|---|---|---|
| other authorisations | 3,322 | 5,408 |
| opinions (`Avis`) | 2,895 | 3,653 |
| transfer authorisations | 1,163 | 1,691 |
| research authorisations | 1,112 | 1,668 |
| standards and model regulations | 319 | 569 |
| sanctions | 249 | 655 |
| certifications and labels | 235 | 235 |
| internal CNIL decisions | 188 | 224 |
| evaluation authorisations | 138 | 138 |
| formal notices (`Mise en demeure`) | 122 | 170 |
| recommendations and guidelines | 101 | 142 |
| others | 93 | 122 |

- **Passages of at most 4,096 tokens**, cut on paragraph boundaries; 2,494 passages are one
  part of several, 23 exceed 4,096 tokens (one paragraph over the budget), 2 exceed 8,192.

## Columns

| column | example | meaning |
|---|---|---|
| `identifier`, `heading_path`, `article`, `locator_section` | `Délibération 94-053 du 21 juin 1994` | the citation (100%) |
| `body` | | the text, verbatim |
| `part_n`, `part_of` | `1`, `2` | the passage's place among its deliberation's parts |
| `about` | `Délibération portant avis sur le projet d'arrêté …` | the title (100%) |
| `regulation_type` | `Avis`, `Sanction` | the nature of the deliberation (100%) |
| `regulation_number` | `94-053` | its number (100%) |
| `enacting_body` | `Commission nationale de l'informatique et des libertés` | (100%) |
| `year`, `effective_date` | `1994`, `1994-06-21` | the date of the deliberation |
| `source_url` | `https://echanges.dila.gouv.fr/OPENDATA/CNIL/Freemium_cnil_global_20261108-140000.tar.gz#…` | the archive and the file in it |
| `source_title` | `CNILTEXT000017652446` | the DILA's id |
| `id`, `doc_id`, `seq`, `block_ids`, `token_count` | | deterministic passage id, source hash, order and blocks within the document, token count (Qwen3's tokenizer) |
| `source_sha256` | | SHA-256 of the source file |
| `attrs` | `{"unit": "decision"}` | JSON |
| `chunker`, `chunker_version`, `config_hash`, `profile` | `markup`, `1.2`, ..., `fr_cnil@1.0` | how it was built |
| `embedding` | 1,024 x float16 | the passage's dense vector, unit length (see Embeddings) |
| `chapter`, `locator_page` | | empty: not read from this source |

### Signals

| column | type | example | share of passages |
|---|---|---|---|
| `text_references` | list | `["loi n° 78-17", "décret n° 2005-1309"]`: statutes and decrees cited | 62.8% |
| `eu_references` | list | `["directive 95/46/CE"]`: EU acts cited | 48.3% |
| `code_references` | list | `["articles R. 5 et R. 60 du code électoral"]`: code articles cited | 20.9% |

## Embeddings

Every passage carries its embedding. `embedding` is the vector of exactly this text:

```
Citation: {identifier}
Location: {heading_path}

{body}
```

| | |
|---|---|
| model | [`Qwen/Qwen3-Embedding-0.6B`](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B) at revision `97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3` |
| pooling | last token, left padding, L2-normalised; max length 8,192 tokens (2 passages are longer and are embedded cut to it) |
| documents | embedded bare, no instruction |
| queries | prefix `Instruct: Given a legal or regulatory question, retrieve passages that answer it\nQuery: ` (the model card's format) |
| precision | float16 |
| served by | vLLM, checked against the `transformers` reference on this corpus's passages before the run: min cosine 1.00000 |

The vectors are unit length, so cosine similarity is a dot product. They are in the same
space as every other dataset of this family (below) that carries embeddings, so one index
can hold them all.

## Technical details

| | |
|---|---|
| build | chunks `a69abae8d99b`; chunker `markup 1.2`, profile `fr_cnil@1.0` |
| size | 14,675 passages, 9,937 deliberations, 19,546,384 tokens (Qwen3) |
| passage length (Qwen3 tokens) | median 843 · p90 3,845 · p99 4,042 · max 21,284 |
| files | `data/train-*.parquet` |

## How it was built

Built with [Ravel](https://github.com/azzindani/Ravel):

```
ravel sources fetch fr_cnil        # Freemium_cnil_global_20261108-140000.tar.gz
ravel build fr_cnil --no-fetch -w work/std --queue   # extract · chunk (markup, fr_cnil@1.0) · signals · sparse
ravel queue run -w work/std        # embed (vLLM) · bundle
ravel publish fr_cnil -w work/std --repo Azzindani/FR_CNIL_2611   # this dataset
```

Source: DILA, open data CNIL (echanges.dila.gouv.fr/OPENDATA/CNIL), under the Licence
Ouverte / Open Licence 2.0 (https://www.etalab.gouv.fr/licence-ouverte-open-licence/).

## Other datasets in this family

Built the same way by [Ravel](https://github.com/azzindani/Ravel), with the same core columns
and the same embedding model, so they can be loaded side by side or into one index
(SE_PARLIAMENT_2612 alone carries no embeddings).

| dataset | what it holds |
|---|---|
| [`ID_REG_RAG_2611`](https://huggingface.co/datasets/Azzindani/ID_REG_RAG_2611) | Indonesia: national and regional regulations (Undang-Undang, PP, Perpres, Perda, Perbup …) |
| [`FR_LAWS_2611`](https://huggingface.co/datasets/Azzindani/FR_LAWS_2611) | France: codes, laws, decrees and arrêtés in force (Légifrance / LEGI) |
| [`FR_AGREEMENTS_2611`](https://huggingface.co/datasets/Azzindani/FR_AGREEMENTS_2611) | France: collective labour agreements in force and their extension orders (KALI) |
| [`FR_GAZETTE_2611`](https://huggingface.co/datasets/Azzindani/FR_GAZETTE_2611) | France: the Journal officiel, every text as published since 1990 (JORF) |
| [`US_FR_2611`](https://huggingface.co/datasets/Azzindani/US_FR_2611) | United States: Federal Register 2017-2025 (rules, proposed rules, notices) |
| [`ES_LAWS_2611`](https://huggingface.co/datasets/Azzindani/ES_LAWS_2611) | Spain: consolidated state and regional legislation (BOE) |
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
| [`FR_CNIL_2611`](https://huggingface.co/datasets/Azzindani/FR_CNIL_2611) | France: decisions of the data-protection authority, CNIL (DILA) (this dataset) |
| [`FI_LAWS_2612`](https://huggingface.co/datasets/Azzindani/FI_LAWS_2612) | Finland: statutes never amended, in Finnish (Finlex); a partial set, replaced by FI_STATUTES_2612 |
| [`FI_STATUTES_2612`](https://huggingface.co/datasets/Azzindani/FI_STATUTES_2612) | Finland: every statute in force with a consolidated text, in Finnish (Finlex) |
