---
license: other
license_name: riksdagens-oppna-data
license_link: https://data.riksdagen.se/
language:
  - sv
pretty_name: Swedish parliamentary record (Riksdagens öppna data, 2026-12-05)
size_categories:
  - 1M<n<10M
task_categories:
  - text-retrieval
  - question-answering
tags:
  - legal
  - parliament
  - legislative-history
  - sweden
  - swedish
  - rag
configs:
  - config_name: default
    data_files:
      - split: train
        path: data/train-*.parquet
---

# Swedish parliamentary record (Riksdagens öppna data), snapshot 2026-12-05

## At a glance

The documents Swedish law is made through: government bills, committee reports, motions,
chamber records, official inquiries and questions to ministers, as the Riksdag publishes
them as open data.

| | |
|---|---|
| **kind of material** | Parliamentary and preparatory documents (förarbeten). **Not legislation, and no court decisions** |
| **jurisdiction** | Sweden, national |
| **language** | Swedish |
| **as of** | 2026-12-05 |
| **size** | 1,536,952 passages from 306,324 documents, 1960 to 2026 |
| **one row is** | one passage of a document, in reading order, with its citation (`prop 1989/90:50`), a link to the document and its date |
| **embeddings** | **none**: this dataset carries text only. Embed it with any model, or with the family's model (below) to search it beside the other datasets |
| **official text?** | No. Statutes are authentic in Svensk författningssamling |
| **licence** | Riksdagens öppna data: free to use and redistribute, naming the source ("Source: The Swedish Parliament") |
| **source** | Sveriges riksdag, open data (`data.riksdagen.se`) |

**What is not in it**

- Swedish statutes themselves (SFS) and court decisions.
- The agenda and speaker lists, the Riksdag's registry, and the EU Commission's own documents.
- An embedding column (see above).

**What you can use it for**

- **Read why a law says what it says.** A bill (`prop`), its committee report (`bet`) and
  the Riksdag's communication (`rskr`) are the förarbeten Swedish courts read a statute by.
- **Answer with a citation a reader can check.** Each passage names its document
  (`identifier`) and links to it (`source_url`).
- **Follow the legislative chain**: `riksdag_references` lists the bills, reports and
  motions a passage cites, and `sfs_references` the statutes.
- **Study parliament as data**: documents by type, year, party and committee.

**Good to know**

- It holds members' names and speeches, personal data the GDPR governs. Use it for what the
  Riksdag published it for.
- It is a snapshot and not legal advice.

## Details

Every document of the types below in the Riksdag's open-data archives on 2026-12-05,
125 archives, one `<dokumentstatus>` XML per document, read by Ravel's generic XML
extractor with the `riksdagen@1.1` dialect. 381,255 documents were read; 74,931 state no
text (a register entry, a document published only as a scanned PDF) and are counted empty.

| type | documents | passages |
|---|---|---|
| motions (`mot`) | 129,692 | 189,629 |
| written questions and answers (`fr`, `frs`) | 81,138 | 81,798 |
| interpellations (`ip`) | 15,758 | 15,808 |
| committee terms of reference (`dir`) | 14,604 | 23,402 |
| committee minutes (`uprotokoll`, `kusprot`) | 14,298 | 57,861 |
| committee reports (`bet`) | 12,923 | 118,511 |
| communications to the government (`rskr`) | 8,930 | 8,933 |
| government bills (`prop`) | 7,887 | 494,344 |
| chamber records (`prot`) | 4,812 | 94,973 |
| official inquiries (`sou`) | 4,211 | 341,464 |
| ministry memoranda (`ds`) | 1,543 | 70,396 |
| others (`komm`, `fpm`, `yttr`, `frsrdg`, `ku-anm`, `uverkber`, …) | 10,330 | 38,826 |

- **Passages of at most 4,096 tokens**, counted in Qwen3's tokenizer, cut on paragraph
  boundaries. The Riksdag marks no paragraphs in its older reports (the text is one
  `<pre>` block) and none in the cells of its committee minutes: there a blank line ends a
  paragraph, and a paragraph or a table row still over the budget is cut after a
  sentence's end (Ravel `params.long_blocks`, `params.long_rows`). Every corpus in this
  family is built to the same standard (Ravel `docs/pipeline/STANDARD.md`).
- Long documents make long passages: median 1,046 tokens, p90 4,031. A bill or an inquiry
  runs to hundreds of passages; 629,401 passages are one part of several.
- One test record of the publisher (`fpm 2020/21:FPM9999`, dated 2099) is kept as published.

## Columns

| column | example | meaning |
|---|---|---|
| `identifier` | `prop 1989/90:50` · `bet 2021/22:FiU49` | the document's citation, its type and number (100%) |
| `body` | | the text, verbatim |
| `part_n`, `part_of` | `3`, `41` | the passage's place among its document's parts |
| `regulation_type` | `prop`, `bet`, `mot` | the document type (`doktyp`) |
| `regulation_number` | `1999/2000:1118` | the Riksdag year and number (100%) |
| `about` | `rätt att reklamera högre utbildning` | the title (100%) |
| `year` | `2000` | of the document's date |
| `effective_date` | `2000-06-21` | the document's date, ✗ a date anything came into force |
| `enacting_body` | `fp`, `FiU` | the party of a motion's authors or the committee responsible, where stated (60.6%) |
| `heading_path`, `article`, `locator_section` | `rätt att reklamera högre utbildning` | the title the passage sits under |
| `source_url` | `https://data.riksdagen.se/dokument/GN121118` | the document's page |
| `source_title` | `GN121118` | the Riksdag's document id |
| `source_sha256` | | SHA-256 of the document's XML |
| `attrs` | `{"unit": "document"}` | JSON |
| `id`, `doc_id`, `seq`, `block_ids`, `token_count` | | deterministic passage id, source hash, order and blocks within the document, token count (Qwen3's tokenizer) |
| `chunker`, `chunker_version`, `config_hash`, `profile` | `markup`, `1.2`, ..., `se_riksdagen@1.0` | how it was built |
| `chapter`, `locator_page` | | empty: not read from this source |

### Signals

Read from each passage's own text by a rule declared in the profile. A list is distinct, in
order of first appearance; an empty list means none was found.

| column | type | example | share of passages |
|---|---|---|---|
| `riksdag_references` | list | `["prop 1989/90:50"]`: bills, reports, motions and other Riksdag documents cited | 20.1% |
| `sfs_references` | list | `["SFS 1989:960"]`: statutes cited by their SFS number | 0.9% |

`sources/manifest.jsonl` lists every file used (path, URL, bytes, SHA-256), and
`sources/current.txt` is the snapshot list.

## Technical details

| | |
|---|---|
| build | chunks `686ce8716b36`; chunker `markup 1.2`, profile `se_riksdagen@1.0`, dialect `riksdagen@1.1` |
| size | 1,536,952 passages, 306,324 documents, 2,908,527,567 tokens (Qwen3) |
| passage length (Qwen3 tokens) | median 1,046 · p90 4,031 · p99 4,069 · max 4,096 |
| files | `data/train-*.parquet` |

## How it was built

Built with [Ravel](https://github.com/azzindani/Ravel):

```
ravel sources fetch se_riksdagen   # 125 archives, 381,255 documents
ravel extract se_riksdagen -w work/std    # xml, riksdagen@1.1: 306,324 with text, 74,931 empty, 0 failed
ravel chunk se_riksdagen -w work/std      # markup, se_riksdagen@1.0, 4,096 Qwen3 tokens
ravel signals se_riksdagen -w work/std
ravel publish se_riksdagen -w work/std --repo Azzindani/SE_PARLIAMENT_2612 --no-vectors
```

There is no code specific to Sweden. Every element name and heading rule is declared in
YAML (`registry/dialects/riksdagen@1.1.yaml`), and the citation forms and signal patterns
are in the profile (`registry/profiles/se_riksdagen@1.0.yaml`). The method is in Ravel's
`docs/sources/SOURCE_SE_RIKSDAGEN.md`.

Source: The Swedish Parliament (Sveriges riksdag), Riksdagens öppna data.

## Other datasets in this family

Built the same way by [Ravel](https://github.com/azzindani/Ravel), with the same core
columns. All but this one carry embeddings from one model (`Qwen/Qwen3-Embedding-0.6B`).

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
| [`SE_PARLIAMENT_2612`](https://huggingface.co/datasets/Azzindani/SE_PARLIAMENT_2612) | Sweden: parliamentary record, bills, committee reports, motions (Riksdagen), no embeddings (this dataset) |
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
