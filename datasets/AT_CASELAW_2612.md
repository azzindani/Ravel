---
license: cc-by-4.0
language:
  - de
pretty_name: Austrian court decisions and headnotes (RIS Judikatur, 2026-12-05)
size_categories:
  - 1M<n<10M
task_categories:
  - text-retrieval
  - question-answering
tags:
  - legal
  - case-law
  - court-decisions
  - austria
  - german
  - rag
configs:
  - config_name: default
    data_files:
      - split: train
        path: data/train-*.parquet
---

# Austrian court decisions and headnotes (RIS Judikatur), snapshot 2026-12-05

> **No embeddings.** This dataset carries text only, with no `embedding` column. They may be
> added later. Until then, embed it with any model, or with the family's model
> (`Qwen/Qwen3-Embedding-0.6B`) to search it beside the other datasets.

## At a glance

Decisions of Austria's administrative courts, and the headnotes (Rechtssätze) of its supreme
courts, as the Rechtsinformationssystem des Bundes (RIS) publishes them as open data.

| | |
|---|---|
| **kind of material** | Case law. **Not legislation** (that is `AT_LAWS_2612`) |
| **jurisdiction** | Austria |
| **language** | German |
| **as of** | 2026-12-05 |
| **size** | 2,571,122 passages from 799,718 documents, 1913 to 2026 |
| **one row is** | one headnote, or one passage of a decision in reading order, with its citation (`Bundesverwaltungsgericht 26.11.2020, W139 2237193-3`) and a link to the source file |
| **embeddings** | **none** |
| **official text?** | No. The court's own copy is authentic |
| **licence** | CC BY 4.0 (RIS open data) |
| **source** | Rechtsinformationssystem des Bundes (RIS), Bundeskanzleramt |

**What is not in it**

- **Full decisions of the supreme courts.** For the Verfassungsgerichtshof, the
  Verwaltungsgerichtshof and the ordinary courts (OGH and below) it holds headnotes; 4 full
  decisions are the only exceptions.
- An embedding column.
- Legislation, and the decisions of authorities other than courts.

**What you can use it for**

- **Find how the courts read a provision.** A headnote states one point of law in a few
  sentences.
- **Answer with a citation a reader can check.** Each passage names its court, date and case
  number (`identifier`) and links to its file (`source_url`).
- **Study case law as data**: decisions by court and year, and the gazette numbers they cite.

**Good to know**

- RIS publishes decisions anonymised. They still concern real people, asylum cases among
  them: do not try to identify anyone.
- A headnote may be overtaken by later decisions or a change of the law.
- It is a snapshot and not legal advice.

## Details

RIS lists 893,467 documents for the five courts below; 799,718 of them hold text. The rest are
almost all headnotes of the Verwaltungsgerichtshof that only point to the headnote they repeat
(`Hinweis auf Stammrechtssatz`), and are left out as empty.

| court (RIS application) | full decisions | headnotes | passages |
|---|---|---|---|
| Bundesverwaltungsgericht (`Bvwg`, from 2014) | 292,233 | 987 | 1,971,467 |
| Verwaltungsgerichtshof (`Vwgh`) | 1 | 264,756 | 264,775 |
| Landesverwaltungsgerichte (`Lvwg`) | 45,611 | 33,394 | 172,048 |
| OGH and the other ordinary courts (`Justiz`) | | 138,523 | 138,525 |
| Verfassungsgerichtshof (`Vfgh`) | 3 | 24,210 | 24,307 |

- **A passage is one chunk**, of at most 4,096 tokens, counted in Qwen3's tokenizer, cut on paragraph
  boundaries; a paragraph over the budget is cut after a sentence's end. 1,947,828 passages are
  one part of several. Every corpus in this family is built to the same standard (Ravel
  `docs/pipeline/STANDARD.md`).
- **One court under two names.** The Bundesverwaltungsgericht stands in `enacting_body` as
  `Bundesverwaltungsgericht` (1,207,176 passages) or `BVwG` (764,291), as its files state it.
- **Citations that repeat.** A decision can yield several headnotes under one citation; use
  `source_url` to tell them apart. There are 618,010 distinct citations.
- One document is dated 2027 by its publisher and is kept as published.

## Columns

| column | example | meaning |
|---|---|---|
| `identifier` | `Bundesverwaltungsgericht 26.11.2020, W139 2237193-3` | court, date and case number (100%) |
| `body` | | the text, verbatim |
| `part_n`, `part_of` | `3`, `41` | the passage's place among its document's parts |
| `regulation_type`, `enacting_body` | `Verwaltungsgerichtshof` | the court (100%) |
| `regulation_number` | `W139 2237193-3` | the case number (Geschäftszahl) (100%) |
| `about` | `Bundesverwaltungsgericht 26.11.2020, W139 2237193-3` | the citation again |
| `year` | `2020` | of the decision |
| `heading_path`, `article`, `locator_section` | `Bundesverwaltungsgericht W139 2237193-3` | court and case number |
| `source_url` | `https://ogd.ris.bka.gv.at/Dokumente/Bvwg/BVWGT_…/BVWGT_….xml` | the RIS XML it was read from |
| `source_title` | `2021-02-12` | the file's edition: when RIS last changed it |
| `source_sha256` | | SHA-256 of the file |
| `attrs` | `{"unit": "decision"}` | JSON; `kind: table` on a table passage |
| `id`, `doc_id`, `seq`, `block_ids`, `token_count` | | deterministic passage id, source hash, order and blocks within the document, token count (Qwen3's tokenizer) |
| `chunker`, `chunker_version`, `config_hash`, `profile` | `markup`, `1.2`, ..., `at_judikatur@1.0` | how it was built |
| `effective_date`, `chapter`, `locator_page` | | empty: not read from this source |

### Signals

Read from each passage's own text by a rule declared in the profile. A list is distinct, in
order of first appearance; an empty list means none was found.

| column | type | example | share of passages |
|---|---|---|---|
| `gazette_references` | list | `["BGBl. I Nr. 126/2011"]`: Federal Law Gazette numbers cited | 13.1% |

`sources/manifest.jsonl` lists every file used (path, URL, bytes, SHA-256), and
`sources/current.txt` is the snapshot list. The raw XML files are in
[`RAW_AT_JUDIKATUR`](https://huggingface.co/datasets/Azzindani/RAW_AT_JUDIKATUR).

## Technical details

| | |
|---|---|
| build | chunks `cb43d55a3201`; chunker `markup 1.2`, profile `at_judikatur@1.0`, dialect `ris_judikatur@1.0` |
| size | 2,571,122 passages, 799,718 documents, 7,400,634,501 tokens (Qwen3) |
| passage length (Qwen3 tokens) | median 3,874 · p90 4,047 · p99 4,077 · max 4,096 |
| files | `data/train-*.parquet` |

## How it was built

Built with [Ravel](https://github.com/azzindani/Ravel):

```
ravel sources fetch at_judikatur          # five listings, 893,467 documents
ravel extract at_judikatur -w work/std    # xml, ris_judikatur@1.0
ravel chunk at_judikatur -w work/std      # markup, at_judikatur@1.0, 4,096 Qwen3 tokens
ravel signals at_judikatur -w work/std
ravel publish at_judikatur -w work/std --repo Azzindani/AT_CASELAW_2612 --no-vectors
```

There is no code specific to Austria. Every element name is declared in YAML
(`registry/dialects/ris_judikatur@1.0.yaml`), and the citation form and the signal pattern are
in the profile (`registry/profiles/at_judikatur@1.0.yaml`).

Source: Rechtsinformationssystem des Bundes (RIS), Bundeskanzleramt der Republik Österreich,
open-data API, licensed under CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/).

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
| [`AT_CASELAW_2612`](https://huggingface.co/datasets/Azzindani/AT_CASELAW_2612) | Austria: court decisions and headnotes, in German (RIS Judikatur), no embeddings (this dataset) |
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
