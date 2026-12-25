---
license: other
license_name: commission-decision-2011-833-eu
language:
  - en
pretty_name: EU case law, Court of Justice and General Court, in English (Cellar, 2026-12-05)
size_categories:
  - 100K<n<1M
task_categories:
  - text-retrieval
  - feature-extraction
  - question-answering
tags:
  - legal
  - case-law
  - court-decisions
  - european-union
  - english
  - rag
  - embeddings
configs:
  - config_name: default
    data_files:
      - split: train
        path: data/train-*.parquet
---

# EU case law: judgments of the Court of Justice and the General Court, in English (Cellar), 2026-12-05

## At a glance

The judgments of the Court of Justice of the European Union and the General Court, with
the Reports for the Hearing and Advocate General views the Publications Office keeps in
English Formex.

| | |
|---|---|
| **kind of material** | Court decisions. **Not legislation** (see EU_LAWS_2611) |
| **jurisdiction** | European Union |
| **language** | English |
| **as of** | 2026-12-05 |
| **size** | 210,871 passages from 17,595 documents, 1954 to 2026 |
| **one row is** | one section of a judgment, or one part of a long one, with its citation (`Judgment of the General Court (Third Chamber, Extended Composition), 2021-02-24, T-161/18`), the section it sits in and its embedding |
| **embeddings** | Qwen3-Embedding-0.6B, 1,024 dimensions, float16 (see Embeddings) |
| **official text?** | No. Only the European Court Reports and the Official Journal are authentic |
| **licence** | Reuse authorised by Commission Decision 2011/833/EU, with the source acknowledged |
| **source** | Publications Office of the European Union, Cellar (CELEX sector 6) |

**What is not in it**

- Judgments with no English Formex in the Cellar: 22,927 had one when listed on
  2026-12-05, and 17,595 documents were read.
- Most Advocate General opinions: only 4 opinions and 7 views are in it.
- The text of the acts a judgment interprets (see EU_LAWS_2611).

**What you can use it for**

- **Find how the Court read a provision**: `eu_references` and `treaty_references` name the
  acts and Treaty or Charter articles a passage discusses.
- **Follow the case law**: `case_references` lists the cases cited.
- **Answer with a citation a reader can check**: each passage names its court, date, case
  number and section.

**Good to know**

- It is a snapshot and not legal advice.

## Details

| | documents | passages |
|---|---|---|
| judgments | 16,161 | 197,951 |
| Reports for the Hearing | 1,355 | 12,231 |
| views, opinions and untyped | 79 | 689 |

| court | documents |
|---|---|
| Court of Justice | 13,275 |
| General Court | 2,884 |
| no court stated | 1,414 |
| Civil Service Tribunal | 13 |

- **Passages of at most 4,096 tokens**, cut at the judgment's own sections (`section1` to
  `section4`, the operative part as `decision`), then on paragraphs.

## Columns

| column | example | meaning |
|---|---|---|
| `identifier` | `Judgment of the General Court (Third Chamber, Extended Composition), 2021-02-24, T-161/18, …` | the citation (100%) |
| `body` | | the text, verbatim |
| `part_n`, `part_of` | `1`, `2` | the passage's place among its section's parts |
| `regulation_type` | `Judgment`, `Report for the Hearing` | the document type |
| `regulation_number` | `T-161/18` | the case number (100%) |
| `about`, `article` | `Judgment of the General Court (Third Chamber, Extended Composition)` | the document's title |
| `enacting_body` | `General Court` | the court, where stated (93%) |
| `year`, `effective_date` | `2021`, `2021-02-24` | the date of the judgment, where stated (93%) |
| `chapter` | `JUDGMENT` | the part of the document |
| `heading_path`, `locator_section` | `… › Law › Standing to bring proceedings` | the headings the passage sits under |
| `source_url` | `http://publications.europa.eu/resource/cellar/01aca825-…` | the Cellar manifestation |
| `source_title` | `ECR_62018TJ0161_EN_01` | the Formex file (the CELEX number inside it) |
| `id`, `doc_id`, `seq`, `block_ids`, `token_count` | | deterministic passage id, source hash, order and blocks within the document, token count (Qwen3's tokenizer) |
| `source_sha256` | | SHA-256 of the source file |
| `attrs` | `{"unit": "section2"}` | JSON |
| `chunker`, `chunker_version`, `config_hash`, `profile` | `markup`, `1.2`, ..., `eu_curia@1.0` | how it was built |
| `embedding` | 1,024 x float16 | the passage's dense vector, unit length (see Embeddings) |
| `locator_page` | | empty: not read from this source |

### Signals

| column | type | example | share of passages |
|---|---|---|---|
| `eu_references` | list | `["Directive 98/6/EC"]`: EU acts cited | 43.8% |
| `treaty_references` | list | `["Article 52(1) of the Charter"]`: Treaty and Charter articles cited | 18.4% |
| `case_references` | list | `["T-362/04"]`: cases cited | 13.7% |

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
| pooling | last token, left padding, L2-normalised; max length 8,192 tokens |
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
| build | chunks `5bfb1c877ceb`; chunker `markup 1.2`, profile `eu_curia@1.0` |
| size | 210,871 passages, 17,595 documents, 152,279,501 tokens (Qwen3) |
| passage length (Qwen3 tokens) | median 420 · p90 1,805 · p99 3,953 · max 4,088 |
| files | `data/train-*.parquet` |

## How it was built

Built with [Ravel](https://github.com/azzindani/Ravel):

```
ravel sources fetch eu_curia       # listed by the Cellar's SPARQL endpoint, one Formex package per judgment
ravel build eu_curia --no-fetch -w work/std --queue   # extract · chunk (markup, eu_curia@1.0) · signals · sparse
ravel queue run -w work/std        # embed (vLLM) · bundle
ravel publish eu_curia -w work/std --repo Azzindani/EU_CASELAW_2612   # this dataset
```

There is no code specific to the Court: Formex is read as for EU_LAWS_2611, and the
citation forms and signal patterns are in the profile (`registry/profiles/eu_curia@1.0.yaml`).

Source: © European Union, Publications Office of the European Union (Cellar), reused under
Commission Decision 2011/833/EU.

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
| [`EU_CASELAW_2612`](https://huggingface.co/datasets/Azzindani/EU_CASELAW_2612) | European Union: judgments of the Court of Justice and the General Court, in English (Cellar) (this dataset) |
| [`FR_CNIL_2611`](https://huggingface.co/datasets/Azzindani/FR_CNIL_2611) | France: decisions of the data-protection authority, CNIL (DILA) |
| [`FI_LAWS_2612`](https://huggingface.co/datasets/Azzindani/FI_LAWS_2612) | Finland: statutes never amended, in Finnish (Finlex); a partial set, replaced by FI_STATUTES_2612 |
| [`FI_STATUTES_2612`](https://huggingface.co/datasets/Azzindani/FI_STATUTES_2612) | Finland: every statute in force with a consolidated text, in Finnish (Finlex) |
