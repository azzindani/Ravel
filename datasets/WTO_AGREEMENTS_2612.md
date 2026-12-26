---
license: other
license_name: wto-legal-texts-free-for-public-use
license_link: https://www.wto.org/english/info_e/copyrights_permissions_e.htm
language:
  - en
pretty_name: "The WTO agreements in force (WTO, 2026-12-26)"
size_categories:
  - n<1K
task_categories:
  - text-retrieval
  - question-answering
tags:
  - legal
  - treaties
  - trade
  - wto
  - rag
  - embeddings
configs:
  - config_name: default
    data_files:
      - split: train
        path: data/train-*.parquet
---

# The WTO agreements in force (WTO, 2026-12-26)

## At a glance

The rules of world trade: goods, services, patents and copyright, food safety, technical barriers, dumping, subsidies, safeguards, customs, procurement, and how disputes are settled.

| | |
|---|---|
| **kind of material** | International treaties. **They bind the WTO's members, ✗ a person or a company directly** |
| **jurisdiction** | International |
| **language** | English |
| **as of** | 2026-12-26 |
| **size** | 579 passages from 43 pages: the agreements, understandings and annexes in force |
| **one row is** | one article or annex, or one part of a long one, with its citation, a link to its page and its embedding. A passage is one chunk |
| **embeddings** | Qwen3-Embedding-0.6B, 1,024 dimensions, float16 (see Embeddings) |
| **official text?** | No: a copy of the published pages |
| **licence** | "Unrestricted official WTO documents and legal texts are free for public use" (WTO) |
| **source** | World Trade Organization (wto.org) |

**What is not in it**

- Texts expired or replaced: textiles, bovine meat, dairy, and TRIPS, the procurement agreement and the review mechanism as they stood before their amendment.
- Members' schedules of tariffs and services, and the reports of panels and the Appellate Body.

**What you can use it for**

- **Find the rule on a trade measure**, by agreement and article.
- **Answer with a citation a reader can check**: each passage links to its page on wto.org.

**Good to know**

- TRIPS is given as amended and cited as `TRIPS, Article 31`. ! Article 31bis is not in it, only the annex on it: the site gives the article in its Word and PDF files alone.
- **Corrected 2026-12-27**: the first version (551 passages, 2026-12-26) lacked TRIPS Articles 22 to 40 and called it `AMENDED TRIPS`. If you took that one, take this one.
- The originals kept by the WTO Secretariat in Geneva are the authentic ones.
- It is a snapshot and not legal advice.

## Columns

| column | example | meaning |
|---|---|---|
| `identifier` | `Agreement on Safeguards, Article 6` | agreement and article (100%) |
| `regulation_type` | `WTO agreement` |  |
| `about`, `regulation_number` | `General Agreement on Tariffs and Trade (GATT 1947 )` | the agreement (100%) |
| `chapter` | `PART III` | (60.6%) |
| `article`, `locator_section` | `Article XXVIII bis` | (73.7%, 100%) |
| `enacting_body` | `World Trade Organization` |  |
| `heading_path` | | where the passage stands, joined by ` › ` (100%) |
| `body` | | the text, verbatim |
| `source_url`, `source_title` | | its page |
| `embedding` | 1,024 x float16 | the passage's dense vector, unit length (see Embeddings) |
| `part_n`, `part_of` | `1`, `1` | the passage's place among the parts of a long unit |
| `source_sha256` | | SHA-256 of the source file |
| `attrs` | `{"unit": "article"}` | JSON: the kind of unit |
| `id`, `doc_id`, `seq`, `block_ids`, `token_count` | | deterministic passage id, source hash, order and blocks within the document, token count (Qwen3's tokenizer) |
| `chunker`, `chunker_version`, `config_hash`, `profile` | `markup`, `1.2`, ..., `wto@1.1` | how it was built |
| `year`, `effective_date`, `locator_page` | | empty: not read from this source |

### Signals

| column | type | example | share of passages |
|---|---|---|---|
| `article_references` | list | `["Article XIV"]`: articles a passage names | 59.6% |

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
| build | chunks `0adf6c69d544`; chunker `markup 1.2`, profile `wto@1.1`, dialect `wto_legal@1.1` |
| size | 579 passages, 241,284 tokens (Qwen3) |
| passage length (Qwen3 tokens) | median 253 · p90 1,022 · p99 2,317 · max 4,073 |
| files | `data/train-*.parquet` |

`sources/` lists every file used (URL, bytes, SHA-256). The files themselves are in
[`RAW_WTO`](https://huggingface.co/datasets/Azzindani/RAW_WTO).

## How it was built

Built with [Ravel](https://github.com/azzindani/Ravel):

```
ravel sources fetch wto
ravel build wto --no-fetch -w work/std --queue   # extract · chunk (markup, wto@1.1) · signals · sparse
ravel queue run -w work/std        # embed (vLLM) · bundle
ravel publish wto -w work/std --repo Azzindani/WTO_AGREEMENTS_2612   # this dataset
```

There is no code specific to this source: element names are in `registry/dialects/wto_legal@1.1.yaml`, citation
forms and signal patterns in `registry/profiles/wto@1.1.yaml`.

Source: World Trade Organization, www.wto.org, fetched on 2026-12-26. © World Trade Organization.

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
| [`US_TAX_2612`](https://huggingface.co/datasets/Azzindani/US_TAX_2612) | United States: the Internal Revenue Manual, the six parts on dealing with taxpayers (IRS) |
| [`WTO_AGREEMENTS_2612`](https://huggingface.co/datasets/Azzindani/WTO_AGREEMENTS_2612) | International: the WTO agreements in force (World Trade Organization) (this dataset) |
