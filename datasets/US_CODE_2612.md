---
license: other
license_name: us-government-work
license_link: https://www.usa.gov/government-copyright
language:
  - en
pretty_name: United States Code in force (release point 119-162, 2026-12-17)
size_categories:
  - 10K<n<100K
task_categories:
  - text-retrieval
  - question-answering
tags:
  - legal
  - legislation
  - statutes
  - us-code
  - united-states
  - rag
  - embeddings
configs:
  - config_name: default
    data_files:
      - split: train
        path: data/train-*.parquet
---

# United States Code, release point 119-162 (2026-12-17)

## At a glance

The general and permanent laws of the United States: every title of the United States Code, one passage
per section, as the House of Representatives' Office of the Law Revision Counsel publishes it.

| | |
|---|---|
| **kind of material** | Statutes. **No regulations and no court decisions** |
| **jurisdiction** | United States, federal |
| **language** | English |
| **as of** | Public Law 119-162 (2026-12-17), except for Public Law 119-155 |
| **size** | 53,274 passages from 57 files (53 titles and their appendices) |
| **one row is** | one section (or a part of a long one), with its citation (`17 U.S.C. § 107`), the headings above it and its embedding |
| **embeddings** | Qwen3-Embedding-0.6B, 1,024 dimensions, float16 (see Embeddings) |
| **official text?** | In part: a title enacted as positive law is legal evidence of the law, any other is prima facie evidence (1 U.S.C. 204) |
| **licence** | Public domain, a work of the US Government (17 U.S.C. 105) |
| **source** | Office of the Law Revision Counsel (`uscode.house.gov`), USLM XML |

**What is not in it**

- Regulations: they are in `US_CFR_2611` (below). The Constitution: `US_CONSTITUTION_2612`.
- Sections repealed, omitted, transferred, renumbered or reserved.
- The Office's editorial notes and source credits, and so any statute set out only as a note (`42 U.S.C. 1395 note`).

**What you can use it for**

- **Look up a section by its citation**, or search by meaning.
- **Answer with a citation a reader can check**: each passage names its section (`identifier`).
- **Follow a statute to its rules**: pair it with the CFR and the Federal Register below.

**Good to know**

- Appendices hold the federal courts' rules (`FEDERAL RULES OF EVIDENCE Rule 401`), reorganization plans and a few Acts.
- 16 citations name two places: Congress enacted two sections 5757 of Title 5, and some court rules are numbered from 1 again.
- `source_url` is the release point's archive and the file in it (`…xml_uscAll@119-162not155.zip#usc17.xml`), ✗ a page for the section.
- It is a snapshot and not legal advice.

## Details

58 XML files at one release point, read by Ravel's generic XML extractor with the `usc_uslm@1.0` dialect: 57 read,
one empty (the eliminated appendix of Title 50), 0 failed. The largest titles are 42 (7,157 passages), 16 (4,517), 10 (3,557),
22 (3,001) and 15 (2,600). 197 passages are tables.

- **Passages of at most 4,096 tokens**, counted in Qwen3's tokenizer. Every corpus in this family is built to
  the same standard (Ravel `docs/pipeline/STANDARD.md`).

## Columns

| column | example | meaning |
|---|---|---|
| `identifier` | `16 U.S.C. § 773b` | the citation (100%) |
| `regulation_type` | `U.S.C.` | |
| `regulation_number` | `16 U.S.C.` | the title |
| `about` | `CONSERVATION` | the title's name |
| `chapter` | `CHAPTER 10— NORTHERN PACIFIC HALIBUT FISHING` | 99.0% |
| `article`, `locator_section` | `§ 773b` | the section (99.7%) |
| `heading_path` | `Title 16— CONSERVATION › CHAPTER 10— … › …` | every heading above it |
| `year`, `effective_date` | `2026`, `2026-12-08` | the day the Office made the title's file, ✗ the day a section came into force |
| `source_url`, `source_title` | `https://uscode.house.gov/…`, `usc16` | the file it was read from |
| `body` | | the text, verbatim |
| `embedding` | 1,024 x float16 | the passage's dense vector, unit length (see Embeddings) |
| `part_n`, `part_of` | `1`, `1` | the passage's place among the parts of a long provision |
| `source_sha256` | | SHA-256 of the source file |
| `attrs` | `{"unit": "section"}` | JSON: the kind of unit |
| `id`, `doc_id`, `seq`, `block_ids`, `token_count` | | deterministic passage id, source hash, order and blocks within the document, token count (Qwen3's tokenizer) |
| `chunker`, `chunker_version`, `config_hash`, `profile` | `markup`, `1.2`, ..., `us_code@1.0` | how it was built |
| `enacting_body`, `locator_page` | | empty: not read from this source |

### Signals

| column | type | example | share of passages |
|---|---|---|---|
| `usc_references` | list | `["1 U.S.C. 106b"]`: sections of the Code cited | 46.9% |
| `public_laws` | list | `["Pub. L. 89–90"]` | 3.2% |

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
| build | chunks `7302e0635183`; chunker `markup 1.2`, profile `us_code@1.0`, dialect `usc_uslm@1.0` |
| size | 53,274 passages, 57 files, 31,776,492 tokens (Qwen3) |
| passage length (Qwen3 tokens) | median 265 · p90 1,534 · p99 4,010 · max 4,086 |
| files | `data/train-*.parquet` |

`sources/` lists every file used (URL, bytes, SHA-256). The files themselves are in
[`RAW_US_CODE`](https://huggingface.co/datasets/Azzindani/RAW_US_CODE).

## How it was built

Built with [Ravel](https://github.com/azzindani/Ravel):

```
ravel sources fetch us_code
ravel build us_code --no-fetch -w work/std --queue   # extract · chunk (markup, us_code@1.0) · signals · sparse
ravel queue run -w work/std        # embed (vLLM) · bundle
ravel publish us_code -w work/std --repo Azzindani/US_CODE_2612   # this dataset
```

There is no code specific to this source: element names are in `registry/dialects/usc_uslm@1.0.yaml`, citation
forms and signal patterns in `registry/profiles/us_code@1.0.yaml`.

Source: Office of the Law Revision Counsel, United States House of Representatives.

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
| [`US_CODE_2612`](https://huggingface.co/datasets/Azzindani/US_CODE_2612) | United States: the United States Code, every title in force (OLRC) (this dataset) |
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
