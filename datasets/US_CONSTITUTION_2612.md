---
license: other
license_name: us-government-work
license_link: https://www.usa.gov/government-copyright
language:
  - en
pretty_name: Constitution of the United States and its amendments (National Archives, 2026-12-25)
size_categories:
  - n<1K
task_categories:
  - text-retrieval
  - question-answering
tags:
  - legal
  - constitution
  - united-states
  - rag
  - embeddings
configs:
  - config_name: default
    data_files:
      - split: train
        path: data/train-*.parquet
---

# Constitution of the United States and its amendments, read 2026-12-25

## At a glance

The Constitution of 1787, the Bill of Rights and Amendments XI to XXVII, one passage per section, from the
National Archives' transcriptions.

| | |
|---|---|
| **kind of material** | Constitution. **No statutes and no court decisions** |
| **jurisdiction** | United States, federal |
| **language** | English, in the original spelling (`defence`, `chuse`) |
| **as of** | 2026-12-25; the last amendment was ratified on 1992-05-07 |
| **size** | 102 passages from 3 web pages |
| **one row is** | one section, or an article or amendment that has none, with its citation (`U.S. Const. amend. XIV, § 1`) and its embedding |
| **embeddings** | Qwen3-Embedding-0.6B, 1,024 dimensions, float16 (see Embeddings) |
| **official text?** | No: a transcription by the agency that keeps the documents |
| **licence** | Public domain, a work of the US Government (17 U.S.C. 105) |
| **source** | National Archives and Records Administration (`archives.gov`) |

**What is not in it**

- Decisions that interpret it, and any annotation.
- Amendments proposed and never ratified, except the one in the joint resolution of 1789 (below).

**What you can use it for**

- **Cite a clause's section exactly**, or find it by meaning.
- **Join it to the statutes and rules** of the United States below: one index can hold them all.

**Good to know**

- An amendment's passage keeps the Archives' note on what it changed and its dates of passage and ratification.
- **Superseded text is still there**, as in the document: Amendment XVIII is repealed by XXI, and Article I, § 3 is changed by XVII.
- The twelve amendments as Congress proposed them in 1789 are one passage, cited as that joint resolution, ✗ as amendments.
- The signers, by State, are 12 passages (`U.S. Const., signers`).
- It is a snapshot and not legal advice.

## Details

Three pages, read by Ravel's generic extractor with the `nara_page@1.0` dialect: 0 failed. 54 passages are sections, 27 open an
amendment, 3 are articles with no section.

- **Passages of at most 4,096 tokens**, counted in Qwen3's tokenizer. Every corpus in this family is built to
  the same standard (Ravel `docs/pipeline/STANDARD.md`).

## Columns

| column | example | meaning |
|---|---|---|
| `identifier` | `U.S. Const. amend. XXII, § 1` | the citation (100%) |
| `regulation_type`, `regulation_number` | `Constitution`, `U.S. Const.` | |
| `about` | `The Constitution: Amendments 11-27` | the page's title |
| `chapter` | `AMENDMENT XXII` | the article or amendment (82.4%) |
| `article`, `locator_section` | `Section 1` | the section (52.9%) |
| `heading_path` | `The Constitution: Amendments 11-27 › AMENDMENT XXII › Section 1.` | every heading above it |
| `source_url`, `source_title` | `https://www.archives.gov/founding-docs/amendments-11-27` | the page |
| `body` | | the text, verbatim |
| `embedding` | 1,024 x float16 | the passage's dense vector, unit length (see Embeddings) |
| `part_n`, `part_of` | `1`, `1` | the passage's place among the parts of a long provision |
| `source_sha256` | | SHA-256 of the source file |
| `attrs` | `{"unit": "section"}` | JSON: the kind of unit |
| `id`, `doc_id`, `seq`, `block_ids`, `token_count` | | deterministic passage id, source hash, order and blocks within the document, token count (Qwen3's tokenizer) |
| `chunker`, `chunker_version`, `config_hash`, `profile` | `markup`, `1.2`, ..., `us_constitution@1.0` | how it was built |
| `enacting_body`, `year`, `effective_date`, `locator_page` | | empty: not read from this source |

### Signals

| column | type | example | share of passages |
|---|---|---|---|
| `constitution_references` | list | `["U.S. Const. art. III, § 2"]`: the provision an amendment changed, from the Archives' note | 7.8% |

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
| build | chunks `dffd6a007538`; chunker `markup 1.2`, profile `us_constitution@1.0`, dialect `nara_page@1.0` |
| size | 102 passages, 3 pages, 11,172 tokens (Qwen3) |
| passage length (Qwen3 tokens) | median 52 · p90 265 · p99 778 · max 1,039 |
| files | `data/train-*.parquet` |

`sources/` lists every file used (URL, bytes, SHA-256). The files themselves are in
[`RAW_US_CONSTITUTION`](https://huggingface.co/datasets/Azzindani/RAW_US_CONSTITUTION).

## How it was built

Built with [Ravel](https://github.com/azzindani/Ravel):

```
ravel sources fetch us_constitution
ravel build us_constitution --no-fetch -w work/std --queue   # extract · chunk (markup, us_constitution@1.0) · signals · sparse
ravel queue run -w work/std        # embed (vLLM) · bundle
ravel publish us_constitution -w work/std --repo Azzindani/US_CONSTITUTION_2612   # this dataset
```

There is no code specific to this source: element names are in `registry/dialects/nara_page@1.0.yaml`, citation
forms and signal patterns in `registry/profiles/us_constitution@1.0.yaml`.

Source: National Archives and Records Administration.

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
| [`US_CONSTITUTION_2612`](https://huggingface.co/datasets/Azzindani/US_CONSTITUTION_2612) | United States: the Constitution and its 27 amendments (National Archives) (this dataset) |
| [`EU_TREATIES_2612`](https://huggingface.co/datasets/Azzindani/EU_TREATIES_2612) | European Union: TEU, TFEU, protocols and the Charter of Fundamental Rights, in English (Cellar) |
| [`SE_LAWS_2612`](https://huggingface.co/datasets/Azzindani/SE_LAWS_2612) | Sweden: statutes and ordinances in force, in Swedish (SFS, Riksdagen) |
| [`FR_TAX_2612`](https://huggingface.co/datasets/Azzindani/FR_TAX_2612) | France: the tax administration's official commentary on tax law (BOFiP-Impôts) |
| [`UK_TAX_2612`](https://huggingface.co/datasets/Azzindani/UK_TAX_2612) | United Kingdom: HM Revenue and Customs' internal manuals, guidance on tax law (GOV.UK) |
| [`FR_CASELAW_2611`](https://huggingface.co/datasets/Azzindani/FR_CASELAW_2611) | France: court decisions, Conseil d'État, Cour de cassation, courts of appeal, Conseil constitutionnel (DILA) |
| [`EU_CASELAW_2612`](https://huggingface.co/datasets/Azzindani/EU_CASELAW_2612) | European Union: judgments of the Court of Justice and the General Court, in English (Cellar) |
| [`FR_CNIL_2611`](https://huggingface.co/datasets/Azzindani/FR_CNIL_2611) | France: decisions of the data-protection authority, CNIL (DILA) |
| [`FI_LAWS_2612`](https://huggingface.co/datasets/Azzindani/FI_LAWS_2612) | Finland: statutes never amended, in Finnish (Finlex); a partial set, replaced by FI_STATUTES_2612 |
| [`FI_STATUTES_2612`](https://huggingface.co/datasets/Azzindani/FI_STATUTES_2612) | Finland: every statute in force with a consolidated text, in Finnish (Finlex) |
