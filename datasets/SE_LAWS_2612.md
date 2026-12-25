---
license: other
license_name: riksdagens-oppna-data
license_link: https://data.riksdagen.se/
language:
  - sv
pretty_name: Swedish statutes in force (Svensk författningssamling, 2026-12-25)
size_categories:
  - 100K<n<1M
task_categories:
  - text-retrieval
  - question-answering
tags:
  - legal
  - legislation
  - statutes
  - sweden
  - swedish
  - rag
  - embeddings
configs:
  - config_name: default
    data_files:
      - split: train
        path: data/train-*.parquet
---

# Swedish statutes and ordinances in force (Svensk författningssamling), 2026-12-25

## At a glance

Sweden's laws and government ordinances in their consolidated wording, the four constitutional laws among
them, one passage per section (§), as the Riksdag's open data serves them.

| | |
|---|---|
| **kind of material** | Legislation. **No court decisions** |
| **jurisdiction** | Sweden, national |
| **language** | Swedish |
| **as of** | 2026-12-25; the newest statute was issued on 2026-12-17 |
| **size** | 125,171 passages from 5,376 statutes |
| **one row is** | one section with its citation (`SFS 2008:962 7 kap. 7 §`), the headings above it, a link to its file and its embedding |
| **embeddings** | Qwen3-Embedding-0.6B, 1,024 dimensions, float16 (see Embeddings) |
| **official text?** | No. The printed Svensk författningssamling is authentic |
| **licence** | Riksdagens öppna data: free to use and redistribute, naming the source ("Source: The Swedish Parliament") |
| **source** | Sveriges riksdag, Riksdagens öppna data (`data.riksdagen.se`); the text is the Government Offices' |

**What is not in it**

- Bills, reports and debates: they are in `SE_PARLIAMENT_2612` (below).
- Statutes already repealed on 2026-12-25, and files with no text: 6,082.
- 133 scans of regulations printed from 1867 on, and six resolutions of 1878-1901 the Riksdag lists and does not serve.

**What you can use it for**

- **Look up a section by its citation**, or search by meaning.
- **Answer with a citation a reader can check.**
- **Follow a law back to its making**: pair it with the parliamentary record below.

**Good to know**

- **Some text is not yet the law.** The Instrument of Government, the Freedom of the Press Act and the Freedom of Expression Act print their whole wording from 2027 after the one in force; its passages say so in the citation: `SFS 1974:152 2 kap. 1 § (lydelse från 2027-04-01)`, 527 in all.
- A single section about to change is printed twice under one citation; each text opens by saying which it is (`/Upphör att gälla U:2027-01-01/`, `/Träder i kraft I:2027-01-01/`).
- 3,154 passages only say that a section was repealed.
- It is a snapshot and not legal advice.

## Details

11,458 XML files, read by Ravel's generic extractor with the `sfs@1.0` dialect: 5,376 read, 6,082 left out (repealed, or no text), 0
failed. Of the statutes read, 2,829 are ordinances (förordning) and 1,551 Acts (lag) by the first word of their title.

- **Passages of at most 4,096 tokens**, counted in Qwen3's tokenizer. Every corpus in this family is built to
  the same standard (Ravel `docs/pipeline/STANDARD.md`).

## Columns

| column | example | meaning |
|---|---|---|
| `identifier` | `SFS 2008:962 7 kap. 7 §` | the citation (100%) |
| `regulation_type`, `regulation_number` | `SFS`, `2008:962` | the statute's number |
| `about` | `Lag (2008:962) om valfrihetssystem` | its title |
| `enacting_body` | `Finansdepartementet OU` | the ministry responsible |
| `chapter` | `7 kap. Uteslutning av sökande` | 46.5%: many statutes have no chapters |
| `article`, `locator_section` | `7 §` | the section (92.4%) |
| `heading_path` | `Lag (2008:962) om valfrihetssystem › 7 kap. … › 7 §` | every heading above it |
| `year`, `effective_date` | `2008`, `2008-11-20` | the day the statute was issued, ✗ the day it came into force |
| `source_url`, `source_title` | `https://data.riksdagen.se/dokument/sfs-2008-962.xml` | its file |
| `body` | | the text, verbatim |
| `embedding` | 1,024 x float16 | the passage's dense vector, unit length (see Embeddings) |
| `part_n`, `part_of` | `1`, `1` | the passage's place among the parts of a long provision |
| `source_sha256` | | SHA-256 of the source file |
| `attrs` | `{"unit": "section"}` | JSON: the kind of unit |
| `id`, `doc_id`, `seq`, `block_ids`, `token_count` | | deterministic passage id, source hash, order and blocks within the document, token count (Qwen3's tokenizer) |
| `chunker`, `chunker_version`, `config_hash`, `profile` | `markup`, `1.2`, ..., `se_sfs@1.0` | how it was built |
| `locator_page` | | empty: not read from this source |

### Signals

| column | type | example | share of passages |
|---|---|---|---|
| `sfs_references` | list | `["SFS 1933:269"]`: statutes cited by number, the amending ones among them | 54.5% |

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
| build | chunks `8bf520d80d71`; chunker `markup 1.2`, profile `se_sfs@1.0`, dialect `sfs@1.0` |
| size | 125,171 passages, 5,376 statutes, 21,470,721 tokens (Qwen3) |
| passage length (Qwen3 tokens) | median 115 · p90 319 · p99 1,043 · max 4,092 |
| files | `data/train-*.parquet` |

`sources/` lists every file used (URL, bytes, SHA-256). The files themselves are in
[`RAW_SE_SFS`](https://huggingface.co/datasets/Azzindani/RAW_SE_SFS).

## How it was built

Built with [Ravel](https://github.com/azzindani/Ravel):

```
ravel sources fetch se_sfs
ravel build se_sfs --no-fetch -w work/std --queue   # extract · chunk (markup, se_sfs@1.0) · signals · sparse
ravel queue run -w work/std        # embed (vLLM) · bundle
ravel publish se_sfs -w work/std --repo Azzindani/SE_LAWS_2612   # this dataset
```

There is no code specific to this source: element names are in `registry/dialects/sfs@1.0.yaml`, citation
forms and signal patterns in `registry/profiles/se_sfs@1.0.yaml`.

Source: The Swedish Parliament (Sveriges riksdag), Riksdagens öppna data.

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
| [`SE_LAWS_2612`](https://huggingface.co/datasets/Azzindani/SE_LAWS_2612) | Sweden: statutes and ordinances in force, in Swedish (SFS, Riksdagen) (this dataset) |
| [`FR_TAX_2612`](https://huggingface.co/datasets/Azzindani/FR_TAX_2612) | France: the tax administration's official commentary on tax law (BOFiP-Impôts) |
| [`UK_TAX_2612`](https://huggingface.co/datasets/Azzindani/UK_TAX_2612) | United Kingdom: HM Revenue and Customs' internal manuals, guidance on tax law (GOV.UK) |
| [`FR_CASELAW_2611`](https://huggingface.co/datasets/Azzindani/FR_CASELAW_2611) | France: court decisions, Conseil d'État, Cour de cassation, courts of appeal, Conseil constitutionnel (DILA) |
| [`EU_CASELAW_2612`](https://huggingface.co/datasets/Azzindani/EU_CASELAW_2612) | European Union: judgments of the Court of Justice and the General Court, in English (Cellar) |
| [`FR_CNIL_2611`](https://huggingface.co/datasets/Azzindani/FR_CNIL_2611) | France: decisions of the data-protection authority, CNIL (DILA) |
| [`FI_LAWS_2612`](https://huggingface.co/datasets/Azzindani/FI_LAWS_2612) | Finland: statutes never amended, in Finnish (Finlex); a partial set, replaced by FI_STATUTES_2612 |
| [`FI_STATUTES_2612`](https://huggingface.co/datasets/Azzindani/FI_STATUTES_2612) | Finland: every statute in force with a consolidated text, in Finnish (Finlex) |
