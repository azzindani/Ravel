---
license: other
license_name: ogl-uk-3.0
license_link: https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/
language:
  - en
pretty_name: UK tax guidance, HMRC internal manuals (GOV.UK, 2026-12-25)
size_categories:
  - 10K<n<100K
task_categories:
  - text-retrieval
  - question-answering
tags:
  - legal
  - tax
  - guidance
  - united-kingdom
  - hmrc
  - rag
  - embeddings
configs:
  - config_name: default
    data_files:
      - split: train
        path: data/train-*.parquet
---

# UK tax guidance: HMRC's internal manuals, 2026-12-25

## At a glance

How HM Revenue and Customs tells its own staff to read and apply tax law: 224 manuals, as published on GOV.UK.

| | |
|---|---|
| **kind of material** | Official guidance. **Not legislation, and no court decisions** |
| **jurisdiction** | United Kingdom |
| **language** | English |
| **as of** | fetched on 2026-12-25; the last update is of 2026-12-24 |
| **size** | 70,802 passages from 62,216 sections of 224 manuals |
| **one row is** | one section with its reference (`HMRC CG64200`), or a part of a long one, its manual and title, a link to its page and its embedding |
| **embeddings** | Qwen3-Embedding-0.6B, 1,024 dimensions, float16 (see Embeddings) |
| **official text?** | No: a copy of the published pages |
| **licence** | Open Government Licence v3.0 |
| **source** | HM Revenue and Customs, through the GOV.UK content API |

**What is not in it**

- The Acts themselves: they are in `UK_LAWS_2612` (below).
- 23,914 of the 86,130 pages: contents pages, and pages whose whole text says they were archived, moved or withdrawn, or
  are withheld under the Freedom of Information Act 2000.
- The words withheld inside a page that is otherwise published: the notice stands in their place.

**What you can use it for**

- **Find how HMRC applies a tax rule**, with thresholds, examples and exceptions.
- **Answer with a reference a reader can check**: each passage links to its page on GOV.UK.
- **Join it to the law**: `act_references` lists the provisions a passage cites.

**Good to know**

- It is HMRC's view of the law, ✗ the law: cite both.
- The manuals are written for HMRC's staff: some sections are instructions on its systems and forms.
- Rates and thresholds change every year. `effective_date` is the day the page was last updated.
- It is a snapshot and not legal or tax advice.

## Details

86,130 pages from the content API, one JSON file each; 62,216 read, 23,914 left out, 0 failed, by Ravel's generic extractor
with the `hmrc_manual@1.0` dialect. The largest manuals are Capital Gains (3,350 passages), International (3,346),
Inheritance Tax (3,262), Employment Income (3,226) and Debt Management and Banking (2,879). 8,573 passages hold a table.

- **Passages of at most 4,096 tokens**, counted in Qwen3's tokenizer. Every corpus in this family is built to
  the same standard (Ravel `docs/pipeline/STANDARD.md`).

## Columns

| column | example | meaning |
|---|---|---|
| `identifier` | `HMRC INTM422110` | the reference HMRC and advisers cite (100%) |
| `regulation_type`, `regulation_number` | `HMRC manual`, `INTM422110` | the section |
| `about`, `heading_path`, `article`, `locator_section` | `international—Transfer pricing: methodologies: …` | its manual and title (100%) |
| `enacting_body` | `HM Revenue and Customs` | |
| `year`, `effective_date` | `2023`, `2023-08-18` | the day the page was last updated |
| `source_url`, `source_title` | `https://www.gov.uk/hmrc-internal-manuals/international-manual/intm422110` | its page |
| `body` | | the text, verbatim |
| `embedding` | 1,024 x float16 | the passage's dense vector, unit length (see Embeddings) |
| `part_n`, `part_of` | `1`, `1` | the passage's place among the parts of a long section |
| `source_sha256` | | SHA-256 of the source file |
| `attrs` | `{"unit": "section"}` | JSON: the kind of unit |
| `id`, `doc_id`, `seq`, `block_ids`, `token_count` | | deterministic passage id, source hash, order and blocks within the document, token count (Qwen3's tokenizer) |
| `chunker`, `chunker_version`, `config_hash`, `profile` | `markup`, `1.2`, ..., `uk_hmrc@1.0` | how it was built |
| `chapter`, `locator_page` | | empty: not read from this source |

### Signals

| column | type | example | share of passages |
|---|---|---|---|
| `manual_references` | list | `["HMRC BIM45032"]`: other sections | 55.1% |
| `act_references` | list | `["CTA 2009 s. 54"]`: provisions as the manual names the Act | 12.1% |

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
| served by | vLLM; random rows embedded again from the finished bundle: cosine 1.00000 for 8 of 8 |

The vectors are unit length, so cosine similarity is a dot product. They are in the same
space as every other dataset of this family (below) that carries embeddings, so one index
can hold them all.

## Technical details

| | |
|---|---|
| build | chunks `37a7b37c9ef7`; chunker `markup 1.2`, profile `uk_hmrc@1.0`, dialect `hmrc_manual@1.0` |
| size | 70,802 passages, 62,216 sections, 28,466,333 tokens (Qwen3) |
| passage length (Qwen3 tokens) | median 258 · p90 837 · p99 2,731 · max 4,077 |
| files | `data/train-*.parquet` |

`sources/` lists every file used (URL, bytes, SHA-256). The files themselves are in
[`RAW_UK_HMRC`](https://huggingface.co/datasets/Azzindani/RAW_UK_HMRC).

## How it was built

Built with [Ravel](https://github.com/azzindani/Ravel):

```
ravel sources fetch uk_hmrc
ravel build uk_hmrc --no-fetch -w work/std --queue   # extract · chunk (markup, uk_hmrc@1.0) · signals · sparse
ravel queue run -w work/std        # embed (vLLM) · bundle
ravel publish uk_hmrc -w work/std --repo Azzindani/UK_TAX_2612   # this dataset
```

There is no code specific to this source: element names are in `registry/dialects/hmrc_manual@1.0.yaml`, citation
forms and signal patterns in `registry/profiles/uk_hmrc@1.0.yaml`.

Source: HM Revenue and Customs, HMRC internal manuals, fetched from GOV.UK on 2026-12-25.
Contains public sector information licensed under the Open Government Licence v3.0.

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
| [`UK_TAX_2612`](https://huggingface.co/datasets/Azzindani/UK_TAX_2612) | United Kingdom: HM Revenue and Customs' internal manuals, guidance on tax law (GOV.UK) (this dataset) |
| [`FR_CASELAW_2611`](https://huggingface.co/datasets/Azzindani/FR_CASELAW_2611) | France: court decisions, Conseil d'État, Cour de cassation, courts of appeal, Conseil constitutionnel (DILA) |
| [`EU_CASELAW_2612`](https://huggingface.co/datasets/Azzindani/EU_CASELAW_2612) | European Union: judgments of the Court of Justice and the General Court, in English (Cellar) |
| [`FR_CNIL_2611`](https://huggingface.co/datasets/Azzindani/FR_CNIL_2611) | France: decisions of the data-protection authority, CNIL (DILA) |
| [`FI_LAWS_2612`](https://huggingface.co/datasets/Azzindani/FI_LAWS_2612) | Finland: statutes never amended, in Finnish (Finlex); a partial set, replaced by FI_STATUTES_2612 |
| [`FI_STATUTES_2612`](https://huggingface.co/datasets/Azzindani/FI_STATUTES_2612) | Finland: every statute in force with a consolidated text, in Finnish (Finlex) |
