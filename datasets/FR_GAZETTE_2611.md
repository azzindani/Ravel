---
license: other
license_name: licence-ouverte-2.0
license_link: https://www.etalab.gouv.fr/licence-ouverte-open-licence/
language:
  - fr
pretty_name: French Official Journal, texts as published (DILA JORF, dump of 2026-11-08)
size_categories:
  - 1M<n<10M
task_categories:
  - text-retrieval
  - feature-extraction
  - question-answering
tags:
  - legal
  - government
  - official-journal
  - gazette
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

# French Official Journal, texts as published (DILA JORF), dump of 2026-11-08

## At a glance

Every text the Journal officiel de la République française (JORF) has published since 1990,
as it was published: laws, ordinances, decrees, ministerial orders, decisions, notices,
parliamentary information and results.

| | |
|---|---|
| **kind of material** | The official gazette: legislation and regulations **as published on the day**, appointments, decisions of authorities (CSA/Arcom, CNIL …), notices, parliamentary information. **No court judgments** (the decisions of the Conseil constitutionnel it prints aside) |
| **jurisdiction** | France |
| **language** | French |
| **as of** | 2026-11-08 (DILA's JORF dump of that day) |
| **size** | 2,578,614 passages from 966,585 texts (555,157 arrêtés, 138,748 décrets, 122,003 avis, 84,711 décisions, 3,232 lois, 1,284 ordonnances …) |
| **one row is** | one article of a text, or one part of a long one, with its citation (`Décret n° 2007-1629 du 19 novembre 2007 relatif à …, art. 1`), its place in the text, a link to the source file and its embedding |
| **official text?** | No. The authenticated electronic Journal officiel on Légifrance is the official publication |
| **licence** | Licence Ouverte / Open Licence 2.0 (Etalab) |
| **source** | DILA, JORF open data (the Journal officiel texts behind Légifrance) |

**What is not in it**

- Judgments of the courts: see the French case-law datasets of this family when published.
- The law **as amended and in force**: a text here is the wording of the day it was
  published. For the consolidated codes and laws, see
  [`FR_LAWS_2611`](https://huggingface.co/datasets/Azzindani/FR_LAWS_2611).
- The issues themselves (summaries, page layout), and images.

**What you can use it for**

- **Search the Journal officiel by meaning.** Every row already carries its embedding, so a
  semantic search or a retrieval-augmented (RAG) assistant needs no embedding run over the
  corpus: only the questions go through the model (see *Use* below).
- **Find the text that made a change**, and when: the decree, order or law as published,
  beside the consolidated law in `FR_LAWS_2611`, which shares the vector space.
- **Answer with a citation a reader can check.** Each passage names its text and article
  (`identifier`) and links to the file it was read from (`source_url`).
- **Study what the State publishes as data**: counts by kind and year, and the Code
  articles, laws, decrees and EU acts the texts cite (*Signals*).

**Good to know**

- The wording is that of publication: a text later amended or repealed is here as first
  published, with no mark that it changed.
- It is a snapshot: the Journal officiel is published every day.
- It is not the official text and not legal advice.

## Details

Every text of DILA's JORF dump that has text, in French: the published texts (`TEXTELR`)
and their articles and sections, read from `jorf/global/texte`, `article` and `section_ta`.
The issue containers (`conteneur`) are fetched but not read.

- **2,578,614 chunks** from **966,585 texts**. By kind of text: 555,157 `ARRETE`, 138,748
  `DECRET`, 122,003 `AVIS`, 84,711 `DECISION`, 22,857 `INFORMATIONS_PARLEMENTAIRES`, 10,859
  `RESULTATS`, 6,522 `DELIBERATION`, 4,956 `LISTE`, 3,531 `ANNONCES`, 3,232 `LOI`, 2,246
  `RAPPORT`, 1,482 `INFORMATIONS_DIVERSES`, 1,284 `ORDONNANCE`, and others; 1,864 texts
  state no kind.
- By unit: 1,501,998 article chunks, 796,844 chunks of a text's own text (a notice or a
  decision without articles is one), 279,772 chunks of text a section holds outside any
  article. 286,553 chunks are tables.
- By decade of publication: 192,593 chunks in the 1990s, 709,616 in the 2000s, 954,147 in
  the 2010s, 721,633 since 2020.
- **One chunk per article.** An article is split only when it is longer than 4,096 tokens,
  counted in the embedder's own tokenizer (Qwen3); 105,041 chunks are one part of several.
  Every corpus in this family is built to the same standard (Ravel
  `docs/pipeline/STANDARD.md`).
- Every chunk has a citation (`identifier`): the text's title and the article.
- The snapshot is DILA's full dump `Freemium_jorf_global_20261108-140000`: 1,278,325 texts,
  of which 311,737 hold no text (a title only, or an image) and are left out, and 3 failed
  to read (a `NaN` where a number belongs).

**Citations that repeat.** 98,037 citations are each shared by several chunks (413,469
chunks, tables and parts aside, 18.7%): the Journal officiel publishes many texts under one
title (`Avis de déclaration d'exploiter des installations de production d'électricité`,
5,304; `Avis relatif aux prix de spécialités pharmaceutiques`, 3,466; `Ordre du jour`,
2,499). Use `regulation_number`, `effective_date` and `source_url` to tell them apart.

**Dates.** `year` and `effective_date` are the text's date of publication. 623 chunks (53
texts) carry the year `2999`, as DILA states it for a text with no date; kept as stated.

**Not the official text.** The authenticated electronic Journal officiel on Légifrance is
the official publication.

## Columns

| column | example | meaning |
|---|---|---|
| `identifier` | `Décret n° 2007-1629 du 19 novembre 2007 relatif à l'apport des biens, droits et obligations de l'Agence de l'innovation industrielle à l'établissement public industriel et commercial OSEO …, art. 1` | the text's title and the article; a section's chunk cites the sections over it; a text's own text cites the text |
| `body` | | the text, verbatim from the XML |
| `part_n`, `part_of` | `1`, `1` | an article longer than 4,096 tokens is split on paragraph boundaries; 105,041 chunks are one part of several |
| `heading_path` | | full location, joined by ` › ` |
| `regulation_type` | `ARRETE`, `DECRET`, `AVIS`, `DECISION`, `LOI` … | the text's kind as JORF states it (99.8%) |
| `regulation_number` | `JORFTEXT000000158256` | the text's JORF id, what Légifrance names it by (100%) |
| `about` | `Décret n° 2007-1629 du 19 novembre 2007 relatif à …` | the text's full title |
| `chapter` | | the outermost section the chunk is in (23.0%) |
| `article` | `1` · `unique` | the article's number (58.2%) |
| `locator_section` | | the chunk's own heading |
| `year`, `effective_date` | `2007`, `2007-11-20` | the text's date of publication in the Journal officiel |
| `source_url` | `https://echanges.dila.gouv.fr/OPENDATA/JORF/Freemium_jorf_global_20261108-140000.tar.gz#jorf/global/texte/struct/JORF/TEXT/00/00/00/15/82/JORFTEXT000000158256.xml` | the dump the text was read from and its table of contents in it |
| `source_sha256` | | SHA-256 of the text as read: its table of contents and every file it links |
| `source_title` | `JORFTEXT000000158256` | the text's file |
| `attrs` | `{"unit": "article"}` or `{"unit": "article", "kind": "table", "table_id": "t0000"}` | JSON; `unit` is `article`, `section1` .. `section12` or `text`; tables are their own chunks, rendered as Markdown |
| `id`, `doc_id`, `seq`, `block_ids`, `token_count` | | deterministic chunk id, source hash, order and blocks within the text, token count (Qwen3's tokenizer) |
| `chunker`, `chunker_version`, `config_hash`, `profile` | `markup`, `1.2`, ..., `fr_jorf@1.0` | how it was built |
| `enacting_body`, `locator_page` | | empty: not read from this source |
| `embedding` | 1,024 x float16 | the chunk's dense vector, unit length (see Embeddings) |

### Signals

Read from each chunk's own text by rules declared in the profile. Lists are distinct, in
order of first appearance; an empty list means none was found.

| column | type | example | share of chunks |
|---|---|---|---|
| `article_references` | list | `["L4"]`: Code articles cited by number (`article L. 233-3` becomes `L233-3`) | 13.0% |
| `law_references` | list | `["Décret n° 97-1235"]`: laws, ordinances and decrees cited by number | 6.4% |
| `eu_references` | list | `["règlement 510/2006"]`: EU acts cited by number | 0.9% |
| `nota` | text | a `Nota` under the chunk's citation | none: JORF texts carry none |

`sources/manifest.jsonl` lists every file used (path, URL, bytes, SHA-256), and
`sources/current.txt` is the snapshot list.

## Not included

- The 311,737 texts JORF lists with no text to read.
- The issue containers, their summaries and page numbers.
- The daily increments published after the dump.
- Images, which have no text.

## Embeddings

Every chunk carries its embedding (2026-12-12). `embedding` is the vector of exactly this text:

```
Citation: {identifier}
Location: {heading_path}

{body}
```

| | |
|---|---|
| model | [`Qwen/Qwen3-Embedding-0.6B`](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B) at revision `97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3` |
| pooling | last token, left padding, L2-normalised; max length 8,192 tokens (60 chunks are longer and are embedded cut to it) |
| documents | embedded bare, no instruction |
| queries | prefix `Instruct: Given a legal or regulatory question, retrieve passages that answer it\nQuery: ` (the model card's format) |
| precision | float16 |
| served by | vLLM, checked against the `transformers` reference (float32, on the CPU) on this corpus's chunks before the run: min cosine 1.00000 |

The vectors are unit length, so cosine similarity is a dot product. They are in the same
space as every other dataset of this family (below), so one index can hold them all.

## Technical details

| | |
|---|---|
| build | extraction `4739ba86e005`; Ravel bundle run `53e372231e83`, manifest SHA-256 `310dea4e22c8bddb…`, source manifest `a4efc38bdfece262…`, vectors `03c2ef30d260`; chunker `markup 1.2`, profile `fr_jorf@1.0`, dialect `jorf@1.0` |
| size | 2,578,614 chunks, 966,585 texts, 977,241,723 tokens (Qwen3) |
| chunk length (Qwen3 tokens) | median 124 · p90 783 · p99 3,997 · max 27,391 |
| over the budget | 179 chunks are longer than 4,096 tokens, 60 of them longer than 8,192: single blocks with nowhere to split, tables above all (the longest, 27,391, is the table of an arrêté of 14 September 2026 on electronic voting in the education ministries' staff elections) |
| files | `data/train-*.parquet`; `embedding` is a fixed-size list of 1,024 float16 |
| sparse index | the build also fits BM25 (20,000 terms, k1 1.5, b 0.75, over 2,575,584 chunks) for hybrid search. It is not in this dataset |

### Use

Search by meaning with the stored vectors (only the question is embedded). At 2.58M rows
the embeddings are 5.3 GB as float16: load them in that type, or a year at a time.

```python
from datasets import load_dataset
from sentence_transformers import SentenceTransformer
import numpy as np

ds = load_dataset("Azzindani/FR_GAZETTE_2611", split="train")
model = SentenceTransformer("Qwen/Qwen3-Embedding-0.6B")
q = model.encode(["Instruct: Given a legal or regulatory question, retrieve passages that answer it\n"
                  "Query: arrêté fixant le montant de la prime de fin d'année"], normalize_embeddings=True)
E = np.asarray(ds["embedding"], dtype=np.float16)          # 2,578,614 x 1,024
for i in np.argsort(-(E @ q[0].astype(np.float16)))[:5]:
    print(ds[int(i)]["identifier"], "·", ds[int(i)]["source_url"])
```

Look up a text by its JORF id, and read it in order:

```python
from datasets import load_dataset

ds = load_dataset("Azzindani/FR_GAZETTE_2611", split="train")
for row in ds.filter(lambda x: x == "JORFTEXT000000158256", input_columns="regulation_number"):
    print(row["identifier"])
    print(row["body"])
```

## How it was built

Built with [Ravel](https://github.com/azzindani/Ravel):

```
ravel sources fetch fr_jorf           # Freemium_jorf_global_20261108-140000.tar.gz: 1,278,325 texts
ravel build fr_jorf --no-fetch -w work/std --out work/std/bundles/fr_jorf --base-url http://localhost:8000/v1 --queue
                                      # extract (966,585, 311,737 empty, 3 failed) · chunk (markup,
                                      # fr_jorf@1.0, 4,096 Qwen3 tokens) · signals · sparse · queued
ravel queue run -w work/std           # embed (vLLM) · bundle, one corpus at a time
ravel publish fr_jorf -w work/std --repo Azzindani/FR_GAZETTE_2611   # this dataset
```

There is no code specific to JORF. Its files are LEGI's schema; every element name is in
YAML (`registry/dialects/jorf@1.0.yaml`), and the citation forms and signal patterns are in
the profile (`registry/profiles/fr_jorf@1.0.yaml`).

Source: DILA (Direction de l'information légale et administrative), JORF open data
(echanges.dila.gouv.fr/OPENDATA/JORF), under the Licence Ouverte / Open Licence 2.0
(https://www.etalab.gouv.fr/licence-ouverte-open-licence/).

## Other datasets in this family

Built the same way by [Ravel](https://github.com/azzindani/Ravel), with the same core columns
and the same embedding model, so they can be loaded side by side or into one index.

| dataset | what it holds |
|---|---|
| [`ID_REG_RAG_2611`](https://huggingface.co/datasets/Azzindani/ID_REG_RAG_2611) | Indonesia: national and regional regulations (Undang-Undang, PP, Perpres, Perda, Perbup …) |
| [`FR_LAWS_2611`](https://huggingface.co/datasets/Azzindani/FR_LAWS_2611) | France: codes, laws, decrees and arrêtés in force (Légifrance / LEGI) |
| [`FR_AGREEMENTS_2611`](https://huggingface.co/datasets/Azzindani/FR_AGREEMENTS_2611) | France: collective labour agreements in force and their extension orders (KALI) |
| [`FR_GAZETTE_2611`](https://huggingface.co/datasets/Azzindani/FR_GAZETTE_2611) | France: the Journal officiel, every text as published since 1990 (JORF) (this dataset) |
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
| [`FI_STATUTES_2612`](https://huggingface.co/datasets/Azzindani/FI_STATUTES_2612) | Finland: every statute in force with a consolidated text, in Finnish (Finlex) |
