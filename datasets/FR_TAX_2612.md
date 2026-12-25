---
license: other
license_name: licence-ouverte-2.0
license_link: https://www.etalab.gouv.fr/licence-ouverte-open-licence/
language:
  - fr
pretty_name: French official tax commentary in force (BOFiP-Impôts, 2026-12-25)
size_categories:
  - 10K<n<100K
task_categories:
  - text-retrieval
  - question-answering
tags:
  - legal
  - tax
  - guidance
  - france
  - french
  - bofip
  - rag
  - embeddings
configs:
  - config_name: default
    data_files:
      - split: train
        path: data/train-*.parquet
---

# French official tax commentary in force (BOFiP-Impôts), 2026-12-25

## At a glance

How the French tax administration reads and applies tax law: every commentary in force of the Bulletin
officiel des finances publiques - Impôts, one passage per numbered paragraph.

| | |
|---|---|
| **kind of material** | Official guidance. **Not legislation, and no court decisions** |
| **jurisdiction** | France, national |
| **language** | French |
| **as of** | the open-data export of 2026-12-25; the last publication is of 2026-12-23 |
| **size** | 95,092 passages from 5,819 publications, 2012-09-12 to 2026-12-23 |
| **one row is** | one numbered paragraph with its citation (`BOI-ENR-DG-50-20-50, § 280`), its headings, a link to its page and its embedding |
| **embeddings** | Qwen3-Embedding-0.6B, 1,024 dimensions, float16 (see Embeddings) |
| **official text?** | No: a copy of the open data. The commentary itself binds the administration (art. L. 80 A du livre des procédures fiscales) |
| **licence** | Licence Ouverte / Open Licence 2.0 (Etalab) |
| **source** | Direction générale des Finances publiques, through `data.economie.gouv.fr` (dataset `bofip-vigueur`) |

**What is not in it**

- The tax code itself (Code général des impôts): it is in `FR_LAWS_2611` (below).
- **Commentary the administration has withdrawn.** The export still holds those pages; they and pages with no text, 558, are left out.
- The 2,819 announcements (`Actualité`) of what a publication changed.

**What you can use it for**

- **Find how a tax rule is applied**, with thresholds, examples and exceptions.
- **Answer with a citation a reader can check**: each passage links to its page on bofip.impots.gouv.fr.
- **Join it to the law**: `cgi_references` lists the articles of the tax code a paragraph cites.

**Good to know**

- It is guidance on the law, ✗ the law: cite both.
- Rates and thresholds change every year. `effective_date` is the day this version was published.
- A publication that withdraws only some of its paragraphs is kept whole.
- It is a snapshot and not legal advice.

## Details

One JSON export of 9,196 entries, of which 6,377 are commentary; 5,819 read, 558 left out, 0 failed, by Ravel's generic
extractor with the `bofip@1.0` dialect. The largest series are BIC (13,168 passages), IF (9,250), TVA (9,078), IS (8,327) and IR
(6,795). 2,188 passages are tables.

- **Passages of at most 4,096 tokens**, counted in Qwen3's tokenizer. Every corpus in this family is built to
  the same standard (Ravel `docs/pipeline/STANDARD.md`).

## Columns

| column | example | meaning |
|---|---|---|
| `identifier` | `BOI-ENR-DG-50-20-50, § 280` | the citation; the reference alone for text before the first number (100%) |
| `regulation_type`, `regulation_number` | `BOFiP`, `BOI-ENR-DG-50-20-50` | the publication |
| `about` | `ENR - Dispositions générales - Paiement des droits - …` | its title |
| `enacting_body` | `Direction générale des Finances publiques` | |
| `chapter` | `II. Taux des intérêts de crédit` | the first heading above it (88.5%) |
| `article`, `locator_section` | `280` | the paragraph's number (95.2%) |
| `heading_path` | | every heading above it |
| `year`, `effective_date` | `2016`, `2016-02-03` | the day this version was published |
| `source_url`, `source_title` | `https://bofip.impots.gouv.fr/bofip/2147-PGP.html/…` | its page |
| `body` | | the text, verbatim |
| `embedding` | 1,024 x float16 | the passage's dense vector, unit length (see Embeddings) |
| `part_n`, `part_of` | `1`, `1` | the passage's place among the parts of a long provision |
| `source_sha256` | | SHA-256 of the source file |
| `attrs` | `{"unit": "paragraph"}` | JSON: the kind of unit |
| `id`, `doc_id`, `seq`, `block_ids`, `token_count` | | deterministic passage id, source hash, order and blocks within the document, token count (Qwen3's tokenizer) |
| `chunker`, `chunker_version`, `config_hash`, `profile` | `markup`, `1.2`, ..., `fr_bofip@1.0` | how it was built |
| `locator_page` | | empty: not read from this source |

### Signals

| column | type | example | share of passages |
|---|---|---|---|
| `cgi_references` | list | `["CGI art. 293 B", "CGI art. 287"]`: articles of the tax code and its annexes | 31.3% |
| `boi_references` | list | `["BOI-TVA-DECLA-20-20-30-10"]`: other publications | 18.6% |
| `law_references` | list | `["Loi n° 2019-1479"]` | 6.5% |
| `lpf_references` | list | `["LPF art. L. 281"]`: the tax procedure code | 3.1% |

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
| build | chunks `164f8eeef164`; chunker `markup 1.2`, profile `fr_bofip@1.0`, dialect `bofip@1.0` |
| size | 95,092 passages, 5,819 publications, 18,842,183 tokens (Qwen3) |
| passage length (Qwen3 tokens) | median 142 · p90 394 · p99 971 · max 4,060 |
| files | `data/train-*.parquet` |

`sources/` lists every file used (URL, bytes, SHA-256). The files themselves are in
[`RAW_FR_BOFIP`](https://huggingface.co/datasets/Azzindani/RAW_FR_BOFIP).

## How it was built

Built with [Ravel](https://github.com/azzindani/Ravel):

```
ravel sources fetch fr_bofip
ravel build fr_bofip --no-fetch -w work/std --queue   # extract · chunk (markup, fr_bofip@1.0) · signals · sparse
ravel queue run -w work/std        # embed (vLLM) · bundle
ravel publish fr_bofip -w work/std --repo Azzindani/FR_TAX_2612   # this dataset
```

There is no code specific to this source: element names are in `registry/dialects/bofip@1.0.yaml`, citation
forms and signal patterns in `registry/profiles/fr_bofip@1.0.yaml`.

Source: Direction générale des Finances publiques, BOFiP-Impôts, Licence Ouverte 2.0; export of 2026-12-25.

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
| [`FR_TAX_2612`](https://huggingface.co/datasets/Azzindani/FR_TAX_2612) | France: the tax administration's official commentary on tax law (BOFiP-Impôts) (this dataset) |
| [`UK_TAX_2612`](https://huggingface.co/datasets/Azzindani/UK_TAX_2612) | United Kingdom: HM Revenue and Customs' internal manuals, guidance on tax law (GOV.UK) |
| [`FR_CASELAW_2611`](https://huggingface.co/datasets/Azzindani/FR_CASELAW_2611) | France: court decisions, Conseil d'État, Cour de cassation, courts of appeal, Conseil constitutionnel (DILA) |
| [`EU_CASELAW_2612`](https://huggingface.co/datasets/Azzindani/EU_CASELAW_2612) | European Union: judgments of the Court of Justice and the General Court, in English (Cellar) |
| [`FR_CNIL_2611`](https://huggingface.co/datasets/Azzindani/FR_CNIL_2611) | France: decisions of the data-protection authority, CNIL (DILA) |
| [`FI_LAWS_2612`](https://huggingface.co/datasets/Azzindani/FI_LAWS_2612) | Finland: statutes never amended, in Finnish (Finlex); a partial set, replaced by FI_STATUTES_2612 |
| [`FI_STATUTES_2612`](https://huggingface.co/datasets/Azzindani/FI_STATUTES_2612) | Finland: every statute in force with a consolidated text, in Finnish (Finlex) |
