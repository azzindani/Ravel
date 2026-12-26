---
license: other
license_name: us-government-work
license_link: https://www.usa.gov/government-works
language:
  - en
pretty_name: "US tax guidance: the Internal Revenue Manual (IRS, 2026-12-26)"
size_categories:
  - 10K<n<100K
task_categories:
  - text-retrieval
  - question-answering
tags:
  - legal
  - tax
  - guidance
  - united-states
  - irs
  - rag
  - embeddings
configs:
  - config_name: default
    data_files:
      - split: train
        path: data/train-*.parquet
---

# US tax guidance: the Internal Revenue Manual (IRS, 2026-12-26)

## At a glance

How the Internal Revenue Service tells its own staff to deal with a taxpayer: examining a return, collecting a debt, appeals, penalties and interest, customer accounts.

| | |
|---|---|
| **kind of material** | Official guidance to the agency's staff. **Not law, and no court decisions** |
| **jurisdiction** | United States, federal |
| **language** | English |
| **as of** | 2026-12-26 |
| **size** | 41,552 passages from 719 sections of 6 parts of the manual (4, 5, 8, 20, 21, 25) |
| **one row is** | one headed subsection, one table, or one part of a long one, with its citation, a link to its page and its embedding. A passage is one chunk |
| **embeddings** | Qwen3-Embedding-0.6B, 1,024 dimensions, float16 (see Embeddings) |
| **official text?** | No: a copy of the published pages |
| **licence** | a work of the United States Government, public domain in the United States |
| **source** | Internal Revenue Service (irs.gov/downloads/irm) |

**What is not in it**

- The Internal Revenue Code and the regulations: they are in `US_CODE_2612` and `US_CFR_2611` (below).
- The parts that run the agency: its computers, returns processing, staff and offices.
- 56 sections withdrawn whole, and the words the IRS withholds inside a section.

**What you can use it for**

- **Find how the IRS applies a rule** on penalties, collection, audits or appeals, with its steps and exceptions.
- **Join it to the law**: `code_references` lists the provisions a passage cites.
- **Answer with a citation a reader can check**: each passage names its section and links to its file.

**Good to know**

- It is the IRS's instruction to its staff, ✗ the law: cite both.
- The files give a subsection no number (the printed manual does, `4.8.11.1.6`), and none is made up: it is cited by section and heading.
- A subsection and its tables share a citation, so citations repeat (31,493 are distinct); `heading_path` and `seq` tell them apart.
- 6 passages are longer than the 4,096-token budget.
- It is a snapshot and not legal advice.

## Columns

| column | example | meaning |
|---|---|---|
| `identifier` | `IRM 4.81.12, Terms and Acronyms` | section and heading (100%) |
| `regulation_type` | `Internal Revenue Manual` |  |
| `regulation_number` | `4.81.12` | the section (100%) |
| `about`, `chapter` | `Compliance Review of Form 8038-CP` | the section's title (100%) |
| `article`, `locator_section` | `Program Scope and Objectives` | the headings (93.6%, 100%) |
| `enacting_body` | `Internal Revenue Service` |  |
| `year`, `effective_date` | `2026`, `2026-06-12` | the section's edition (100%) |
| `heading_path` | | where the passage stands, joined by ` › ` (100%) |
| `body` | | the text, verbatim |
| `source_url`, `source_title` | | its page |
| `embedding` | 1,024 x float16 | the passage's dense vector, unit length (see Embeddings) |
| `part_n`, `part_of` | `1`, `1` | the passage's place among the parts of a long unit |
| `source_sha256` | | SHA-256 of the source file |
| `attrs` | `{"unit": "subsection2"}` | JSON: the kind of unit; `kind: table` on a table (9,645 passages) |
| `id`, `doc_id`, `seq`, `block_ids`, `token_count` | | deterministic passage id, source hash, order and blocks within the document, token count (Qwen3's tokenizer) |
| `chunker`, `chunker_version`, `config_hash`, `profile` | `markup`, `1.2`, ..., `us_irm@1.0` | how it was built |
| `locator_page` | | empty: not read from this source |

### Signals

| column | type | example | share of passages |
|---|---|---|---|
| `manual_references` | list | `["IRM 1.1.16.5.5.3"]`: other sections of the manual | 44.5% |
| `code_references` | list | `["26 U.S.C. 6213"]`: provisions of the Internal Revenue Code | 19.2% |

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
| served by | vLLM, checked against the reference before the run: worst cosine 1.00000 |

The vectors are unit length, so cosine similarity is a dot product. They are in the same
space as every other dataset of this family (below) that carries embeddings, so one index
can hold them all.

## Technical details

| | |
|---|---|
| build | chunks `71c35be85de3`; chunker `markup 1.2`, profile `us_irm@1.0`, dialect `irs_irm@1.0` |
| size | 41,552 passages, 15,981,190 tokens (Qwen3) |
| passage length (Qwen3 tokens) | median 227 · p90 841 · p99 2,770 · max 6,118 |
| files | `data/train-*.parquet` |

`sources/` lists every file used (URL, bytes, SHA-256). The files themselves are in
[`RAW_US_IRM`](https://huggingface.co/datasets/Azzindani/RAW_US_IRM).

## How it was built

Built with [Ravel](https://github.com/azzindani/Ravel):

```
ravel sources fetch us_irm
ravel build us_irm --no-fetch -w work/std --queue   # extract · chunk (markup, us_irm@1.0) · signals · sparse
ravel queue run -w work/std        # embed (vLLM) · bundle
ravel publish us_irm -w work/std --repo Azzindani/US_TAX_2612   # this dataset
```

There is no code specific to this source: element names are in `registry/dialects/irs_irm@1.0.yaml`, citation
forms and signal patterns in `registry/profiles/us_irm@1.0.yaml`.

Source: Internal Revenue Service, Internal Revenue Manual, fetched from www.irs.gov on 2026-12-26.

## Other datasets in this family

Built the same way by [Ravel](https://github.com/azzindani/Ravel), with the same core columns
and the same embedding model, so they can be loaded side by side or into one index. All
are legislation, regulations, court decisions, parliamentary records or official guidance.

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
| [`AT_CASELAW_2612`](https://huggingface.co/datasets/Azzindani/AT_CASELAW_2612) | Austria: court decisions and headnotes, in German (RIS Judikatur), no embeddings |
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
| [`US_TAX_2612`](https://huggingface.co/datasets/Azzindani/US_TAX_2612) | United States: the Internal Revenue Manual, the six parts on dealing with taxpayers (IRS) (this dataset) |
| [`WTO_AGREEMENTS_2612`](https://huggingface.co/datasets/Azzindani/WTO_AGREEMENTS_2612) | International: the WTO agreements in force (World Trade Organization) |
