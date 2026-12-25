---
license: other
license_name: licence-ouverte-2.0
license_link: https://www.etalab.gouv.fr/licence-ouverte-open-licence/
language:
  - fr
pretty_name: French case law (DILA JADE, CASS, INCA, CAPP, CONSTIT, dumps of 2026-11-08)
size_categories:
  - 1M<n<10M
task_categories:
  - text-retrieval
  - feature-extraction
  - question-answering
tags:
  - legal
  - case-law
  - court-decisions
  - france
  - french
  - rag
  - embeddings
configs:
  - config_name: default
    data_files:
      - split: train
        path: data/train-*.parquet
---

# French case law (DILA open data: JADE, CASS, INCA, CAPP, CONSTIT), dumps of 2026-11-08

## At a glance

French court decisions as the DILA publishes them behind Légifrance: the administrative
courts, the Cour de cassation (published and unpublished), a selection of courts of appeal,
and the Conseil constitutionnel.

| | |
|---|---|
| **kind of material** | Court decisions. **Not legislation** |
| **jurisdiction** | France, national courts |
| **language** | French |
| **as of** | the DILA dumps of 2026-11-08 |
| **size** | 1,444,545 passages from 1,187,092 decisions, 1805 to 2026 |
| **one row is** | one decision, or one part of a long one, with its citation (`Cour d'appel d'Angers, du 10 septembre 2001, 2000/00529`), the court, the date and its embedding |
| **embeddings** | Qwen3-Embedding-0.6B, 1,024 dimensions, float16 (see Embeddings) |
| **official text?** | No. The reference is Légifrance and each court's own publication |
| **licence** | Licence Ouverte / Open Licence 2.0 (Etalab) |
| **source** | DILA (Direction de l'information légale et administrative), open data JADE, CASS, INCA, CAPP, CONSTIT |

**What is not in it**

- Decisions the DILA does not publish in these five dumps: most first-instance judgments
  and most courts of appeal (CAPP is a selection, 1996 to 2023).
- A web page per decision: `source_url` points into the DILA bulk archive. The Légifrance
  page is found by the decision's id (`source_title`, e.g. `JURITEXT000006937892`).

**What you can use it for**

- **Find the decisions on a question of law** by meaning, without an embedding run.
- **Follow a decision to the law it applies**: `code_references` and `text_references`
  name the articles and statutes cited.
- **Answer with a citation a reader can check**: each passage names its court, date and number.

**Good to know**

- The decisions describe people's situations. Use them for what they are published for.
- It is a snapshot and not legal advice.

## Details

| fund | what it holds | decisions | passages | years |
|---|---|---|---|---|
| JADE | Conseil d'État, administrative courts of appeal, some administrative tribunals | 573,344 | 702,929 | 1873-2026 |
| INCA | Cour de cassation, decisions not published in its bulletin | 387,902 | 458,127 | 1900-2026 |
| CASS | Cour de cassation, decisions published in its bulletin | 145,420 | 164,665 | 1805-2026 |
| CAPP | a selection of courts of appeal | 73,003 | 109,744 | 1996-2023 |
| CONSTIT | Conseil constitutionnel | 7,423 | 9,080 | 1958-2026 |

- **Passages of at most 4,096 tokens**, counted in Qwen3's tokenizer, cut on paragraph
  boundaries. A decision is one unit: 452,505 passages are one part of several. 2,790
  passages exceed 4,096 tokens (one paragraph longer than the budget), 163 exceed 8,192.
- `regulation_type` is the DILA's nature of the decision where it states one (`ARRET`,
  `ORDONNANCE`, `QPC`, `DC`, …); it is empty for 583,426 decisions.

## Columns

| column | example | meaning |
|---|---|---|
| `identifier`, `about`, `heading_path`, `article`, `locator_section` | `Cour d'appel d'Angers, du 10 septembre 2001, 2000/00529` | the decision's citation: court, date, number (100%) |
| `body` | | the text, verbatim |
| `part_n`, `part_of` | `2`, `3` | the passage's place among its decision's parts |
| `enacting_body` | `Cour d'appel d'Angers` | the court (100%) |
| `regulation_number` | `2000/00529` | the case number, where stated |
| `regulation_type` | `ARRET`, `QPC` | the nature of the decision, where stated |
| `year`, `effective_date` | `2001`, `2001-09-10` | the date of the decision |
| `source_url` | `https://echanges.dila.gouv.fr/OPENDATA/CAPP/Freemium_capp_global_20261108-140000.tar.gz#…` | the archive and the file in it |
| `source_title` | `JURITEXT000006937892` | the DILA's decision id |
| `id`, `doc_id`, `seq`, `block_ids`, `token_count` | | deterministic passage id, source hash, order and blocks within the document, token count (Qwen3's tokenizer) |
| `source_sha256` | | SHA-256 of the source file |
| `attrs` | `{"unit": "decision"}` | JSON |
| `chunker`, `chunker_version`, `config_hash`, `profile` | `markup`, `1.2`, ..., `fr_juri@1.0` | how it was built |
| `embedding` | 1,024 x float16 | the passage's dense vector, unit length (see Embeddings) |
| `chapter`, `locator_page` | | empty: not read from this source |

### Signals

| column | type | example | share of passages |
|---|---|---|---|
| `code_references` | list | `["article L.112-7 du code de l'urbanisme"]`: code articles cited | 77.8% |
| `text_references` | list | `["loi n° 83-634"]`: statutes and decrees cited | 27.0% |
| `decision_references` | list | `["n° 841112"]`: other decisions cited by number | 5.3% |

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
| pooling | last token, left padding, L2-normalised; max length 8,192 tokens (163 passages are longer and are embedded cut to it) |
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
| build | chunks `f099cef65804`; chunker `markup 1.2`, profile `fr_juri@1.0` |
| size | 1,444,545 passages, 1,187,092 decisions, 3,068,009,616 tokens (Qwen3) |
| passage length (Qwen3 tokens) | median 1,904 · p90 3,955 · p99 4,057 · max 30,001 |
| files | `data/train-*.parquet` |

## How it was built

Built with [Ravel](https://github.com/azzindani/Ravel):

```
ravel sources fetch fr_juri        # five DILA dumps of 2026-11-08
ravel build fr_juri --no-fetch -w work/std --queue   # extract · chunk (markup, fr_juri@1.0) · signals · sparse
ravel queue run -w work/std        # embed (vLLM) · bundle
ravel publish fr_juri -w work/std --repo Azzindani/FR_CASELAW_2611   # this dataset
```

There is no code specific to French case law: element names are in YAML, and the citation
forms and signal patterns are in the profile (`registry/profiles/fr_juri@1.0.yaml`). The
method is in Ravel's `docs/sources/SOURCE_FR_JURI.md`.

Source: DILA, open data JADE, CASS, INCA, CAPP and CONSTIT (echanges.dila.gouv.fr/OPENDATA),
under the Licence Ouverte / Open Licence 2.0 (https://www.etalab.gouv.fr/licence-ouverte-open-licence/).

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
| [`FR_CASELAW_2611`](https://huggingface.co/datasets/Azzindani/FR_CASELAW_2611) | France: court decisions, Conseil d'État, Cour de cassation, courts of appeal, Conseil constitutionnel (DILA) (this dataset) |
| [`EU_CASELAW_2612`](https://huggingface.co/datasets/Azzindani/EU_CASELAW_2612) | European Union: judgments of the Court of Justice and the General Court, in English (Cellar) |
| [`FR_CNIL_2611`](https://huggingface.co/datasets/Azzindani/FR_CNIL_2611) | France: decisions of the data-protection authority, CNIL (DILA) |
| [`FI_LAWS_2612`](https://huggingface.co/datasets/Azzindani/FI_LAWS_2612) | Finland: statutes never amended, in Finnish (Finlex); a partial set, replaced by FI_STATUTES_2612 |
| [`FI_STATUTES_2612`](https://huggingface.co/datasets/Azzindani/FI_STATUTES_2612) | Finland: every statute in force with a consolidated text, in Finnish (Finlex) |
