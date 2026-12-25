---
license: other
license_name: commission-decision-2011-833-eu
language:
  - en
pretty_name: EU treaties and Charter of Fundamental Rights, in English (OJ C 202, 2016)
size_categories:
  - n<1K
task_categories:
  - text-retrieval
  - question-answering
tags:
  - legal
  - treaties
  - constitution
  - european-union
  - eur-lex
  - fundamental-rights
  - rag
  - embeddings
configs:
  - config_name: default
    data_files:
      - split: train
        path: data/train-*.parquet
---

# EU treaties and the Charter of Fundamental Rights, consolidated 2016 (OJ C 202, 7 June 2016)

## At a glance

The European Union's primary law: the Treaty on European Union, the Treaty on the Functioning of the
European Union, their protocols and annexes, and the Charter of Fundamental Rights, one passage per article.

| | |
|---|---|
| **kind of material** | Treaties. **No regulations or directives, and no court decisions** |
| **jurisdiction** | European Union |
| **language** | English |
| **as of** | the consolidation of Official Journal C 202, 2016-06-07, read on 2026-12-25 |
| **size** | 809 passages from 46 texts |
| **one row is** | one article with its citation (`TFEU, Article 101`, `Charter, Article 8`), the headings above it and its embedding |
| **embeddings** | Qwen3-Embedding-0.6B, 1,024 dimensions, float16 (see Embeddings) |
| **official text?** | No: a consolidation for information; the treaties as signed are authentic |
| **licence** | Reuse authorised by Commission Decision 2011/833/EU, with the source acknowledged |
| **source** | Publications Office of the European Union, Cellar (`12016ME/TXT`, `12016P/TXT`), Formex XML |

**What is not in it**

- Regulations, directives and decisions: they are in `EU_LAWS_2611` (below). Judgments: `EU_CASELAW_2612`.
- The Euratom Treaty, accession treaties, and earlier versions.
- Tables of equivalences, footnotes of the Journal, and two draft decisions annexed to a declaration whose dates have passed.

**What you can use it for**

- **Cite the treaty article an EU act or judgment rests on.**
- **Find a fundamental right by meaning** in the Charter.

**Good to know**

- Articles 1 to 55 of the TEU, 1 to 358 of the TFEU and 1 to 54 of the Charter; 37 protocols.
- The protocols on the United Kingdom are printed as they stood in 2016.
- An annex is cited with the text it belongs to (`Protocol (No 3), Annex I, Article 1`; `TFEU, Annex I`).
- It is a snapshot and not legal advice.

## Details

Two Formex packages, read by Ravel's generic XML extractor with the `eu_treaty@1.0` dialect: 46 texts read, 7 left out (contents
pages, tables of equivalences, drafts), 0 failed. The TFEU is 360 passages, the TEU 57, the Charter 56, the Statute of the Court of
Justice (Protocol No 3) 70.

- **Passages of at most 4,096 tokens**, counted in Qwen3's tokenizer. Every corpus in this family is built to
  the same standard (Ravel `docs/pipeline/STANDARD.md`).

## Columns

| column | example | meaning |
|---|---|---|
| `identifier` | `TFEU, Article 212` | the citation (100%) |
| `regulation_type` | `Treaty` | |
| `regulation_number` | `TFEU` | the short name: `TEU`, `TFEU`, `Charter`, `Protocol (No 7)` |
| `about` | `Consolidated version of the Treaty on the Functioning of the European Union` | the text's title |
| `chapter` | `TITLE III COOPERATION WITH THIRD COUNTRIES AND HUMANITARIAN AID` | 79.0% |
| `article`, `locator_section` | `Article 212` | 93.8% |
| `heading_path` | `… › PART FIVE … › TITLE III … › Article 212` | every heading above it |
| `year`, `effective_date` | `2016`, `2016-06-07` | the day of the Journal, ✗ the day the treaty came into force |
| `source_url`, `source_title` | `http://publications.europa.eu/resource/cellar/…/zip#C_2016202EN.01004701.xml` | the package and the file in it |
| `body` | | the text, verbatim |
| `embedding` | 1,024 x float16 | the passage's dense vector, unit length (see Embeddings) |
| `part_n`, `part_of` | `1`, `1` | the passage's place among the parts of a long provision |
| `source_sha256` | | SHA-256 of the source file |
| `attrs` | `{"unit": "article"}` | JSON: the kind of unit |
| `id`, `doc_id`, `seq`, `block_ids`, `token_count` | | deterministic passage id, source hash, order and blocks within the document, token count (Qwen3's tokenizer) |
| `chunker`, `chunker_version`, `config_hash`, `profile` | `markup`, `1.2`, ..., `eu_treaties@1.0` | how it was built |
| `enacting_body`, `locator_page` | | empty: not read from this source |

### Signals

| column | type | example | share of passages |
|---|---|---|---|
| `regulation_references` | list | `["Directive 95/46/EC"]` | 0.1% |
| `paragraph_first`, `paragraph_last` | string | `(a)`, `(f)`: the paragraphs a passage covers | 10.9% |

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
| build | chunks `80adcafce117`; chunker `markup 1.2`, profile `eu_treaties@1.0`, dialect `eu_treaty@1.0` |
| size | 809 passages, 46 texts, 133,403 tokens (Qwen3) |
| passage length (Qwen3 tokens) | median 107 · p90 349 · p99 855 · max 4,023 |
| files | `data/train-*.parquet` |

`sources/` lists every file used (URL, bytes, SHA-256). The files themselves are in
[`RAW_EU_TREATIES`](https://huggingface.co/datasets/Azzindani/RAW_EU_TREATIES).

## How it was built

Built with [Ravel](https://github.com/azzindani/Ravel):

```
ravel sources fetch eu_treaties
ravel build eu_treaties --no-fetch -w work/std --queue   # extract · chunk (markup, eu_treaties@1.0) · signals · sparse
ravel queue run -w work/std        # embed (vLLM) · bundle
ravel publish eu_treaties -w work/std --repo Azzindani/EU_TREATIES_2612   # this dataset
```

There is no code specific to this source: element names are in `registry/dialects/eu_treaty@1.0.yaml`, citation
forms and signal patterns in `registry/profiles/eu_treaties@1.0.yaml`.

Source: Publications Office of the European Union, EUR-Lex. © European Union.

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
| [`EU_TREATIES_2612`](https://huggingface.co/datasets/Azzindani/EU_TREATIES_2612) | European Union: TEU, TFEU, protocols and the Charter of Fundamental Rights, in English (Cellar) (this dataset) |
| [`SE_LAWS_2612`](https://huggingface.co/datasets/Azzindani/SE_LAWS_2612) | Sweden: statutes and ordinances in force, in Swedish (SFS, Riksdagen) |
| [`FR_TAX_2612`](https://huggingface.co/datasets/Azzindani/FR_TAX_2612) | France: the tax administration's official commentary on tax law (BOFiP-Impôts) |
| [`UK_TAX_2612`](https://huggingface.co/datasets/Azzindani/UK_TAX_2612) | United Kingdom: HM Revenue and Customs' internal manuals, guidance on tax law (GOV.UK) |
| [`FR_CASELAW_2611`](https://huggingface.co/datasets/Azzindani/FR_CASELAW_2611) | France: court decisions, Conseil d'État, Cour de cassation, courts of appeal, Conseil constitutionnel (DILA) |
| [`EU_CASELAW_2612`](https://huggingface.co/datasets/Azzindani/EU_CASELAW_2612) | European Union: judgments of the Court of Justice and the General Court, in English (Cellar) |
| [`FR_CNIL_2611`](https://huggingface.co/datasets/Azzindani/FR_CNIL_2611) | France: decisions of the data-protection authority, CNIL (DILA) |
| [`FI_LAWS_2612`](https://huggingface.co/datasets/Azzindani/FI_LAWS_2612) | Finland: statutes never amended, in Finnish (Finlex); a partial set, replaced by FI_STATUTES_2612 |
| [`FI_STATUTES_2612`](https://huggingface.co/datasets/Azzindani/FI_STATUTES_2612) | Finland: every statute in force with a consolidated text, in Finnish (Finlex) |
