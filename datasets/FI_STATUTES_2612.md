---
license: other
license_name: not-copyrighted-fi-tekijanoikeuslaki-404-1961-9
language:
  - fi
pretty_name: Finnish statutes in force, consolidated, in Finnish (Finlex open data, 2026-12-25)
size_categories:
  - 100K<n<1M
task_categories:
  - text-retrieval
  - feature-extraction
  - question-answering
tags:
  - legal
  - legislation
  - finland
  - finnish
  - rag
  - embeddings
configs:
  - config_name: default
    data_files:
      - split: train
        path: data/train-*.parquet
---

# Finnish statutes in force, in Finnish (Finlex open data), 2026-12-25

## At a glance

Every Finnish statute in force that Finlex publishes as a consolidated text (ajantasainen lainsäädäntö): Acts,
decrees and decisions, each as it reads today, with every amendment worked in.

| | |
|---|---|
| **kind of material** | Legislation, national statutes (laki, asetus, päätös) |
| **jurisdiction** | Finland, national |
| **language** | Finnish |
| **as of** | 2026-12-25 |
| **size** | 102,148 passages from 5,379 statutes, 1734 to 2026 |
| **one row is** | one section (pykälä) of a statute, or one part of a long one, with its citation (`55/2001 2 luku 2 §`) and its embedding |
| **embeddings** | Qwen3-Embedding-0.6B, 1,024 dimensions, float16 (see Embeddings) |
| **official text?** | No. The official publication is the Statute Book of Finland (Suomen säädöskokoelma) |
| **licence** | Statutes are not subject to copyright (Tekijänoikeuslaki 404/1961, 9 §); the open-data pages state no licence of their own |
| **source** | Ministry of Justice of Finland, Finlex open data (opendata.finlex.fi) |

**What you can use it for**

- Finding the Finnish rule on a question, section by section, with a citation a person can check.
- Retrieval and question answering in Finnish, beside the other datasets of the family.

**What is not in it**

- 33,567 of the 38,946 statutes Finlex lists as in force: it gives no consolidated text for them (mostly older acts and decrees).
- The Swedish-language texts, case law, preparatory works, and what amending acts say of their own entry into force.

**Good to know**

- **A change to come is printed beside the law today.** `609/1986 6 § (voimaan 1.1.2027)` is the wording from that date,
  `609/1986 6 §` the one in force; `(ennen 1.1.2026)` marks one that has been replaced. 963 and 96 passages.
- A repealed section stays as one line that says so and by which act.
- It is a snapshot and not legal advice. [`FI_LAWS_2612`](https://huggingface.co/datasets/Azzindani/FI_LAWS_2612), the never-amended
  statutes alone, is an earlier, partial set; use this one.

## Details

| unit | passages |
|---|---|
| sections (`§`) | 92,782 |
| statutes with no sections, and their own text | 6,497 |
| appendices | 1,546 |
| chapters, headings, parts | 1,323 |

- **Passages of at most 4,096 tokens**; a section is one unit, and 386 passages are one part
  of several.

## Columns

| column | example | meaning |
|---|---|---|
| `identifier` | `55/2001 2 luku 2 §` | the citation: number/year, chapter, section (100%) |
| `body` | | the text, verbatim |
| `part_n`, `part_of` | `1`, `1` | the passage's place among its section's parts |
| `regulation_number` | `55/2001` | the statute's number (100%) |
| `about` | `Työsopimuslaki` | the title (100%) |
| `year`, `effective_date` | `2001`, `2001-01-26` | the year and date of the statute (100%, 96.6%) |
| `chapter` | `2 luku Työnantajan velvollisuudet` | the chapter, where there is one (60.0%) |
| `article` | `2 §` | the section (90.8%) |
| `heading_path`, `locator_section` | `Työsopimuslaki › 2 luku … › 2 § Tasapuolinen kohtelu ja syrjintäkielto` | the headings the passage sits under |
| `source_url` | `https://opendata.finlex.fi/finlex/avoindata/v1/akn/fi/act/statute-consolidated/2001/55/fin@20260412` | the statute's address in the API |
| `source_title` | `20260412` | the version of the text: the last amending act, `412/2026` (`current`: never amended) |
| `id`, `doc_id`, `seq`, `block_ids`, `token_count` | | deterministic passage id, source hash, order and blocks within the document, token count (Qwen3's tokenizer) |
| `source_sha256` | | SHA-256 of the source file |
| `attrs` | `{"unit": "section"}` | JSON |
| `chunker`, `chunker_version`, `config_hash`, `profile` | `markup`, `1.2`, ..., `fi_finlex@1.1` | how it was built |
| `embedding` | 1,024 x float16 | the passage's dense vector, unit length (see Embeddings) |
| `regulation_type` | `act` | act, decree, decision, … (100%) |
| `enacting_body` | `ministry-of-economic-affairs-and-employment` | the ministry responsible (99.8%) |
| `locator_page` | | empty: the source has no pages |

### Signals

| column | type | example | share of passages |
|---|---|---|---|
| `section_references` | list | `["13 §"]`: sections cited | 43.0% |
| `statute_references` | list | `["585/1986"]`: statutes cited by number | 21.5% |
| `eu_references` | list | `["asetuksen (EU) 2020/689"]`: EU acts cited | 2.4% |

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
| build | chunks `23346090c49b`; chunker `markup 1.2`, profile `fi_finlex@1.1` |
| size | 102,148 passages, 5,379 statutes, 28,343,325 tokens (Qwen3) |
| passage length (Qwen3 tokens) | median 182 · p90 583 · p99 1,639 · max 4,095 |
| files | `data/train-*.parquet` |

## How it was built

Built with [Ravel](https://github.com/azzindani/Ravel):

```
ravel sources fetch fi_finlex      # Akoma Ntoso XML, one file per statute
ravel build fi_finlex --no-fetch -w work/std --queue   # extract · chunk (markup, fi_finlex@1.1) · signals · sparse
ravel queue run -w work/std        # embed (vLLM) · bundle
ravel publish fi_finlex -w work/std --repo Azzindani/FI_STATUTES_2612   # this dataset
```

The method is in Ravel's `docs/sources/SOURCE_FI_FINLEX.md`.

Source: Ministry of Justice of Finland, Finlex open data (opendata.finlex.fi).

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
| [`FR_CNIL_2611`](https://huggingface.co/datasets/Azzindani/FR_CNIL_2611) | France: decisions of the data-protection authority, CNIL (DILA) |
| [`FI_LAWS_2612`](https://huggingface.co/datasets/Azzindani/FI_LAWS_2612) | Finland: statutes never amended, in Finnish (Finlex); a partial set, replaced by FI_STATUTES_2612 |
| [`FI_STATUTES_2612`](https://huggingface.co/datasets/Azzindani/FI_STATUTES_2612) | Finland: every statute in force with a consolidated text, in Finnish (Finlex) (this dataset) |
