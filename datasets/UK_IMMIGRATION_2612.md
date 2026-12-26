---
license: other
license_name: ogl-uk-3.0
license_link: https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/
language:
  - en
pretty_name: "The UK's Immigration Rules (GOV.UK, 2026-12-26)"
size_categories:
  - 1K<n<10K
task_categories:
  - text-retrieval
  - question-answering
tags:
  - legal
  - immigration
  - visa
  - united-kingdom
  - rag
  - embeddings
configs:
  - config_name: default
    data_files:
      - split: train
        path: data/train-*.parquet
---

# The UK's Immigration Rules (GOV.UK, 2026-12-26)

## At a glance

Who may visit, work, study, join family or settle in the United Kingdom: every part and appendix of the Immigration Rules, as the Home Office publishes them.

| | |
|---|---|
| **kind of material** | Rules laid before Parliament under the Immigration Act 1971. **Not an Act, and no court decisions** |
| **jurisdiction** | United Kingdom |
| **language** | English |
| **as of** | 2026-12-26 |
| **size** | 2,414 passages from 99 parts and appendices |
| **one row is** | one headed section of a part or appendix, or one part of a long one, with its citation, a link to its page and its embedding. A passage is one chunk |
| **embeddings** | Qwen3-Embedding-0.6B, 1,024 dimensions, float16 (see Embeddings) |
| **official text?** | No: a copy of the published pages |
| **licence** | Open Government Licence v3.0 |
| **source** | Home Office, through the GOV.UK content API |

**What is not in it**

- The Acts and regulations on immigration: the Acts are in `UK_LAWS_2612` (below).
- The Home Office's guidance for its caseworkers.

**What you can use it for**

- **Find the requirement for a visa or for settlement**, with its amounts, periods and exceptions.
- **Answer with a citation a reader can check**: each passage links to its page on GOV.UK.

**Good to know**

- The Rules change several times a year. `effective_date` is the day the page was last updated.
- Three headings stand in two or three places of Appendix FM; `heading_path` tells them apart.
- It is a snapshot and not legal advice.

## Columns

| column | example | meaning |
|---|---|---|
| `identifier` | `Immigration Rules Appendix Student, …` | part or appendix, and heading (100%) |
| `regulation_type` | `Immigration Rules` |  |
| `about`, `regulation_number`, `chapter` | `Immigration Rules Appendix Short-term Student (English language)` | the part or appendix (100%) |
| `article`, `locator_section` | `Validity requirements for a Short-term Student` | the heading (67.5%, 100%) |
| `enacting_body` | `Home Office` |  |
| `year`, `effective_date` | `2025`, `2025-11-11` | the day the page was last updated (100%) |
| `heading_path` | | where the passage stands, joined by ` › ` (100%) |
| `body` | | the text, verbatim |
| `source_url`, `source_title` | | its page |
| `embedding` | 1,024 x float16 | the passage's dense vector, unit length (see Embeddings) |
| `part_n`, `part_of` | `1`, `1` | the passage's place among the parts of a long unit |
| `source_sha256` | | SHA-256 of the source file |
| `attrs` | `{"unit": "division1"}` | JSON: the kind of unit; `kind: table` on a table (139 passages) |
| `id`, `doc_id`, `seq`, `block_ids`, `token_count` | | deterministic passage id, source hash, order and blocks within the document, token count (Qwen3's tokenizer) |
| `chunker`, `chunker_version`, `config_hash`, `profile` | `markup`, `1.2`, ..., `uk_immigration@1.0` | how it was built |
| `locator_page` | | empty: not read from this source |

### Signals

| column | type | example | share of passages |
|---|---|---|---|
| `rule_paragraphs` | list | `["ECAA 1.1", "ECAA 1.2"]`: the numbered rules a passage holds | 61.3% |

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
| build | chunks `727be300c0c3`; chunker `markup 1.2`, profile `uk_immigration@1.0`, dialect `govuk_rules@1.0` |
| size | 2,414 passages, 576,040 tokens (Qwen3) |
| passage length (Qwen3 tokens) | median 91 · p90 497 · p99 3,817 · max 4,048 |
| files | `data/train-*.parquet` |

`sources/` lists every file used (URL, bytes, SHA-256). The files themselves are in
[`RAW_UK_IMMIGRATION`](https://huggingface.co/datasets/Azzindani/RAW_UK_IMMIGRATION).

## How it was built

Built with [Ravel](https://github.com/azzindani/Ravel):

```
ravel sources fetch uk_immigration
ravel build uk_immigration --no-fetch -w work/std --queue   # extract · chunk (markup, uk_immigration@1.0) · signals · sparse
ravel queue run -w work/std        # embed (vLLM) · bundle
ravel publish uk_immigration -w work/std --repo Azzindani/UK_IMMIGRATION_2612   # this dataset
```

There is no code specific to this source: element names are in `registry/dialects/govuk_rules@1.0.yaml`, citation
forms and signal patterns in `registry/profiles/uk_immigration@1.0.yaml`.

Source: Home Office, Immigration Rules, fetched from GOV.UK on 2026-12-26.
Contains public sector information licensed under the Open Government Licence v3.0.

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
| [`UK_IMMIGRATION_2612`](https://huggingface.co/datasets/Azzindani/UK_IMMIGRATION_2612) | United Kingdom: the Immigration Rules, every part and appendix (GOV.UK) (this dataset) |
| [`UK_TAX_TREATIES_2612`](https://huggingface.co/datasets/Azzindani/UK_TAX_TREATIES_2612) | United Kingdom: double taxation treaties in force (GOV.UK) |
| [`HAGUE_CONVENTIONS_2612`](https://huggingface.co/datasets/Azzindani/HAGUE_CONVENTIONS_2612) | International: the Hague Conventions on private international law (HCCH) |
| [`BASEL_FRAMEWORK_2612`](https://huggingface.co/datasets/Azzindani/BASEL_FRAMEWORK_2612) | International: the Basel Framework, standards for banks (BIS) |
| [`US_TAX_2612`](https://huggingface.co/datasets/Azzindani/US_TAX_2612) | United States: the Internal Revenue Manual, the six parts on dealing with taxpayers (IRS) |
| [`WTO_AGREEMENTS_2612`](https://huggingface.co/datasets/Azzindani/WTO_AGREEMENTS_2612) | International: the WTO agreements in force (World Trade Organization) |
