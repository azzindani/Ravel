---
license: other
license_name: licence-ouverte-2.0
license_link: https://www.etalab.gouv.fr/licence-ouverte-open-licence/
language:
  - fr
pretty_name: French collective labour agreements in force (DILA KALI, dump of 2026-11-08)
size_categories:
  - 100K<n<1M
task_categories:
  - text-retrieval
  - feature-extraction
  - question-answering
tags:
  - legal
  - labour-law
  - collective-agreements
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

# French collective labour agreements in force (DILA KALI), dump of 2026-11-08

## At a glance

France's collective labour agreements in force (conventions collectives and the accords, avenants and annexes concluded under them) and the ministerial orders that extend them to a whole industry.

| | |
|---|---|
| **kind of material** | Collective labour agreements negotiated by employers' organisations and unions, and the ministerial extension orders (arrêtés d'extension) that make them binding on a whole branch. **No court decisions or case law** |
| **jurisdiction** | France: national, regional and departmental agreements |
| **language** | French |
| **as of** | 2026-11-08 (DILA's KALI dump of that day) |
| **size** | 216,697 passages from 31,213 texts (8,889 extension orders, 8,696 avenants, 7,643 accords, 317 national conventions …) |
| **one row is** | one article of an agreement, or one part of a long one, with its citation (`Convention collective nationale des hôtels, cafés restaurants (HCR) du 30 avril 1997, art. 1er`), its place in the text, a link to the source file and its embedding |
| **official text?** | No. Légifrance is the official reading; an extension order is published officially in the Journal officiel |
| **licence** | Licence Ouverte / Open Licence 2.0 (Etalab) |
| **source** | DILA, KALI open data (the collective agreements behind Légifrance) |

**What is not in it**

- Court decisions, judgments or case law of any court.
- The Code du travail and other legislation: see [`FR_LAWS_2611`](https://huggingface.co/datasets/Azzindani/FR_LAWS_2611).
- Company-level agreements (accords d'entreprise), which KALI does not hold.
- Agreements and articles no longer in force, and earlier versions of an article.

**What you can use it for**

- **Search the agreements by meaning.** Every row already carries its embedding, so a
  semantic search or a retrieval-augmented (RAG) assistant needs no embedding run over the
  corpus: only the questions go through the model (see *Use* below).
- **Answer with a citation a reader can check.** Each passage names its agreement and
  article (`identifier`) and links to the file it was read from (`source_url`).
- **Find what a branch's agreement says** on pay, notice, leave, working time or
  classification, beside the law it builds on: load it with `FR_LAWS_2611`, which shares
  the vector space.
- **Look up an article by its citation**: filter `identifier`, then read its neighbours in
  order with `doc_id` and `seq`.
- **Study collective bargaining as data**: counts by kind, year and branch, and the Code du
  travail articles and laws the agreements cite (*Signals*).

**Good to know**

- Only the wording in force on the snapshot date; earlier versions are not included.
- It is a snapshot: agreements are signed, amended and extended every week.
- Whether an agreement binds a given employer depends on its scope and on extension; this
  dataset states what the agreements say, not to whom they apply.
- It is not the official text and not legal advice.

## Details

Every collective agreement **in force** in KALI, in French, as DILA publishes it behind
Légifrance: the conventions collectives (national, regional, departmental), the accords,
avenants, protocols, annexes and adhesions concluded under them, and the ministerial orders
that extend them. Only the version of each article in force is read: an article is in force
as `VIGUEUR`, `VIGUEUR_ETEN` (extended to every employer of the branch) or `VIGUEUR_NON_ETEN`
(binding on the signatories' members only).

- **216,697 chunks** from **31,213 texts**: 8,889 `ARRETE` (extension orders), 8,696
  `Avenant` and 1,745 `AVENANT`, 7,643 `Accord` and 1,328 `ACCORD`, 481 `Annexe`, 340
  `Adhésion par lettre`, 317 `Convention collective nationale`, and others. KALI writes a
  kind in capitals or not, as each text came to it; kept as stated.
- By unit: 175,834 article chunks, 31,722 chunks of text a section holds outside any
  article (annexes, salary grids), 9,141 chunks of a text's own text. 25,555 chunks are
  tables (salary grids and classifications above all).
- **One chunk per article.** An article is split only when it is longer than 4,096 tokens,
  counted in the embedder's own tokenizer (Qwen3); 2,693 chunks are one part of several.
  Every corpus in this family is built to the same standard (Ravel
  `docs/pipeline/STANDARD.md`).
- Every chunk has a citation (`identifier`): the text's full title and the article.
- The snapshot is DILA's full dump `Freemium_kali_global_20261108-140000`: 45,129 texts, of
  which 13,916 hold no article in force and are left out. None failed.

**Citations that repeat.** 8,762 citations are each shared by several chunks (21,743 chunks,
tables and parts aside, 10.0%): an agreement that numbers its articles again in each annex,
and texts with one title. Use `heading_path` and `source_url` to tell them apart.

**Dates past the snapshot.** `year` and `effective_date` are the text's last modification as
KALI states it. 1,584 chunks (48 texts) carry a date after 2026: 46 texts in 2027-2028, and
two typed wrongly at the source (`2207-03-05` for an avenant of 5 March 2007, and one
`2999`). Kept as stated.

**Not the official text.** Légifrance is the official reading, and the Journal officiel the
official publication of an extension order.

## Columns

| column | example | meaning |
|---|---|---|
| `identifier` | `Convention collective nationale des hôtels, cafés restaurants (HCR) du 30 avril 1997, art. 1er` · `Convention collective nationale du commerce de détail et de gros à prédominance alimentaire du 12 juillet 2001, art. 7.2` | the text's full title and the article; a section's chunk cites the sections over it; a text's own text cites the text |
| `body` | `L'ordre des départs en congé est établi par l'employeur …` | the text, verbatim from the XML, with the article's `Nota` |
| `part_n`, `part_of` | `1`, `1` | an article longer than 4,096 tokens is split on paragraph boundaries; 2,693 chunks are one part of several |
| `heading_path` | `Convention collective nationale du commerce de détail … du 12 juillet 2001 › Titre VII : Congés payés et absences › Chapitre Ier : Congés payés et jours fériés › Ordre des départs en congés payés › 7.2` | full location, joined by ` › ` |
| `regulation_type` | `Convention collective nationale`, `Accord`, `Avenant`, `ARRETE` … | the text's kind as KALI states it (100%) |
| `regulation_number` | `KALITEXT000005640939` | the text's KALI id, what Légifrance names it by (100%) |
| `about` | `Convention collective nationale des hôtels, cafés restaurants (HCR) du 30 avril 1997` | the text's full title (`TITREFULL`) |
| `chapter` | `Titre VII : Congés payés et absences` | the outermost section the chunk is in (47.2%) |
| `article` | `7.2` · `1er` | the article's number (81.1%) |
| `locator_section` | `7.2` | the chunk's own heading |
| `year`, `effective_date` | `2024`, `2024-02-11` | the text's last modification (`DERNIERE_MODIFICATION`), ✗ the day it was signed, which is in its title |
| `source_url` | `https://echanges.dila.gouv.fr/OPENDATA/KALI/Freemium_kali_global_20261108-140000.tar.gz#kali/global/texte/struct/KALI/TEXT/00/00/05/64/09/KALITEXT000005640939.xml` | the dump the text was read from and its table of contents in it |
| `source_sha256` | | SHA-256 of the text as read: its table of contents and every file it links |
| `source_title` | `KALITEXT000005640939` | the text's file |
| `attrs` | `{"unit": "article"}` or `{"unit": "section1", "kind": "table", "table_id": "t0000"}` | JSON; `unit` is `article`, `section1` .. `section5` or `text`; tables are their own chunks, rendered as Markdown |
| `id`, `doc_id`, `seq`, `block_ids`, `token_count` | | deterministic chunk id, source hash, order and blocks within the text, token count (Qwen3's tokenizer) |
| `chunker`, `chunker_version`, `config_hash`, `profile` | `markup`, `1.2`, ..., `fr_kali@1.0` | how it was built |
| `enacting_body`, `locator_page` | | empty: not read from this source |
| `embedding` | 1,024 x float16 | the chunk's dense vector, unit length (see Embeddings) |

### Signals

Read from each chunk's own text by rules declared in the profile. Lists are distinct, in
order of first appearance; an empty list means none was found.

| column | type | example | share of chunks |
|---|---|---|---|
| `article_references` | list | `["L132-23"]`: Code articles cited by number (`article L. 2261-15` becomes `L2261-15`) | 23.3% |
| `law_references` | list | `["Loi n° 2008-789"]`: laws, ordinances and decrees cited by number | 3.9% |
| `eu_references` | list | `["directive 91/533"]`: EU acts cited by number | 100 chunks |
| `nota` | text | the `Nota` under the chunk's citation: `Champ d'application du présent accord déterminé par l'avenant n° 1 du 26 octobre 2005.` | 1.2% |

`sources/manifest.jsonl` lists every file used (path, URL, bytes, SHA-256), and
`sources/current.txt` is the snapshot list.

## Not included

- The 13,916 texts KALI lists whose every article and section is out of force.
- Every version of an article that is not the one in force.
- The daily increments published after the dump.
- Visas and signatories, and images, which have no text.

## Embeddings

Every chunk carries its embedding (2026-12-06). `embedding` is the vector of exactly this text:

```
Citation: {identifier}
Location: {heading_path}

{body}
```

| | |
|---|---|
| model | [`Qwen/Qwen3-Embedding-0.6B`](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B) at revision `97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3` |
| pooling | last token, left padding, L2-normalised; max length 8,192 tokens (1 chunk is longer and is embedded cut to it) |
| documents | embedded bare, no instruction |
| queries | prefix `Instruct: Given a legal or regulatory question, retrieve passages that answer it\nQuery: ` (the model card's format) |
| precision | float16 |
| served by | vLLM, checked against the `transformers` reference (float32, on the CPU) on this corpus's chunks before the run: min cosine 1.00000 |

The vectors are unit length, so cosine similarity is a dot product. They are in the same
space as every other dataset of this family (below), so one index can hold them all.

## Technical details

| | |
|---|---|
| build | extraction `66fdf6bde3ff`; Ravel bundle run `c08e752432a3`, manifest SHA-256 `b122897f135b738c…`, source manifest `cff443d9cb017e93…`, vectors `4f167a48c66e`; chunker `markup 1.2`, profile `fr_kali@1.0`, dialect `kali@1.0` |
| size | 216,697 chunks, 31,213 texts, 73,253,184 tokens (Qwen3) |
| chunk length (Qwen3 tokens) | median 168 · p90 730 · p99 3,309 · max 15,109 |
| over the budget | 1 chunk is longer than 4,096 tokens, and longer than 8,192: an agreement's scope printed as one block with nowhere to split (`Accord national du 16 janvier 1979 relatif au champ d'application …`, 15,109) |
| files | `data/train-*.parquet`; `embedding` is a fixed-size list of 1,024 float16 |
| sparse index | the build also fits BM25 (20,000 terms, k1 1.5, b 0.75, over 216,673 chunks) for hybrid search. It is not in this dataset |

### Use

Search by meaning with the stored vectors (only the question is embedded):

```python
from datasets import load_dataset
from sentence_transformers import SentenceTransformer
import numpy as np

ds = load_dataset("Azzindani/FR_AGREEMENTS_2611", split="train")
model = SentenceTransformer("Qwen/Qwen3-Embedding-0.6B")
q = model.encode(["Instruct: Given a legal or regulatory question, retrieve passages that answer it\n"
                  "Query: préavis de démission dans la restauration"], normalize_embeddings=True)
E = np.asarray(ds["embedding"], dtype=np.float32)          # 216,697 x 1,024
for i in np.argsort(-(E @ q[0]))[:5]:
    print(ds[int(i)]["identifier"], "·", ds[int(i)]["source_url"])
```

Look up an article by its citation, and read it in its place:

```python
from datasets import load_dataset

ds = load_dataset("Azzindani/FR_AGREEMENTS_2611", split="train")
cite = "Convention collective nationale des hôtels, cafés restaurants (HCR) du 30 avril 1997, art. 1er"
for row in ds.filter(lambda x: x == cite, input_columns="identifier"):
    print(row["heading_path"])
    print(row["body"])
```

## How it was built

Built with [Ravel](https://github.com/azzindani/Ravel):

```
ravel sources fetch fr_kali           # Freemium_kali_global_20261108-140000.tar.gz: 45,129 texts
ravel build fr_kali --no-fetch -w work/std --out work/std/bundles/fr_kali --base-url http://localhost:8000/v1 --queue
                                      # extract (31,213, 13,916 empty, 0 failed) · chunk (markup,
                                      # fr_kali@1.0, 4,096 Qwen3 tokens) · signals · sparse · queued
ravel queue run -w work/std           # embed (vLLM) · bundle, one corpus at a time
ravel publish fr_kali -w work/std --repo Azzindani/FR_AGREEMENTS_2611   # this dataset
```

There is no code specific to KALI. Its files are LEGI's schema, read with the links
`FR_LAWS_2611` declared; every element name and state of force is in YAML
(`registry/dialects/kali@1.0.yaml`), and the citation forms and signal patterns are in the
profile (`registry/profiles/fr_kali@1.0.yaml`). The method is in Ravel's
`docs/sources/SOURCE_FR_KALI.md`.

Source: DILA (Direction de l'information légale et administrative), KALI open data
(echanges.dila.gouv.fr/OPENDATA/KALI), under the Licence Ouverte / Open Licence 2.0
(https://www.etalab.gouv.fr/licence-ouverte-open-licence/).

## Other datasets in this family

Built the same way by [Ravel](https://github.com/azzindani/Ravel), with the same core columns
and the same embedding model, so they can be loaded side by side or into one index. All
are legislation, regulations or, here, collective agreements; none holds court decisions.

| dataset | what it holds |
|---|---|
| [`ID_REG_RAG_2611`](https://huggingface.co/datasets/Azzindani/ID_REG_RAG_2611) | Indonesia: national and regional regulations (Undang-Undang, PP, Perpres, Perda, Perbup …) |
| [`FR_LAWS_2611`](https://huggingface.co/datasets/Azzindani/FR_LAWS_2611) | France: codes, laws, decrees and arrêtés in force (Légifrance / LEGI) |
| [`FR_AGREEMENTS_2611`](https://huggingface.co/datasets/Azzindani/FR_AGREEMENTS_2611) | France: collective labour agreements in force and their extension orders (KALI) (this dataset) |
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
| [`FI_STATUTES_2612`](https://huggingface.co/datasets/Azzindani/FI_STATUTES_2612) | Finland: every statute in force with a consolidated text, in Finnish (Finlex) |
