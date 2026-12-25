---
license: cc-by-4.0
language:
  - de
pretty_name: Austria's federal law in force, consolidated (RIS Bundesrecht, 2026-12-05)
size_categories:
  - 100K<n<1M
task_categories:
  - text-retrieval
  - feature-extraction
  - question-answering
tags:
  - legal
  - regulations
  - legislation
  - austria
  - german
  - rag
  - embeddings
configs:
  - config_name: default
    data_files:
      - split: train
        path: data/train-*.parquet
---

# Austria's federal law in force, consolidated (RIS Bundesrecht), snapshot 2026-12-05

## At a glance

Every provision of Austrian federal law in force, consolidated with its amendments: Acts (the ABGB, the B-VG, the StGB …), ordinances, and treaties.

| | |
|---|---|
| **kind of material** | Legislation and regulations. **No court decisions or case law** |
| **jurisdiction** | Austria, federal level |
| **language** | German |
| **as of** | 2026-12-05 |
| **size** | 173,875 passages from 157,619 provisions |
| **one row is** | one provision (§, Artikel, Anlage), or one part of a long one, with its citation (`§ 20 Allgemeines bürgerliches Gesetzbuch`), its place in the text, a link to the source file and its embedding |
| **official text?** | No. Only the Bundesgesetzblatt as published is authentic |
| **licence** | CC BY 4.0 (RIS open data) |
| **source** | Rechtsinformationssystem des Bundes (RIS), Bundeskanzleramt |

**What is not in it**

- Court decisions, judgments or case law of any court (RIS publishes them as Judikatur, a separate application).
- The law of the nine Länder (Landesrecht), and the Bundesgesetzblatt itself.
- Provisions not in force, and earlier versions.

**What you can use it for**

- **Search the law by meaning.** Every row already carries its embedding, so a semantic
  search or a retrieval-augmented (RAG) assistant needs no embedding run over the corpus:
  only the questions go through the model (see *Use* below).
- **Answer with a citation a reader can check.** Each passage names its provision
  (`identifier`) and links to the file it was read from (`source_url`).
- **Look up a provision by its citation**: filter `identifier`, then read its neighbours
  in order with `doc_id` and `seq`.
- **Put several jurisdictions in one index.** Every dataset in this family (below) is
  embedded with the same model, so their vectors can be searched together.
- **Study legislation as data**: counts by type, year and structure, and the references between texts in the signal columns (*Signals*).
- **Build or test legal NLP**: pair passages with questions to train or evaluate a
  retriever.

**Good to know**

- Only the wording in force on the snapshot date; earlier versions are not included.
- It is a snapshot: the law changes after the date above.
- It is not the official text and not legal advice. Check the official publication before
  relying on a provision.

## Details

Every provision of Austrian federal law in force on 2026-12-05, consolidated, in German, as
the Bundeskanzleramt's Rechtsinformationssystem des Bundes (RIS) serves it through its
open-data API ([data.bka.gv.at/ris/api/v2.6](https://data.bka.gv.at/ris/api/v2.6/),
`Bundesrecht`, `Applikation=BrKons`, `Fassung.FassungVom=2026-12-05`). RIS keeps one XML
per provision (§, Artikel, Anlage); the data is split into retrieval-ready chunks. Each
chunk carries its citation, the law it belongs to, its first promulgation and the XML it was
read from, plus the gazette, law and EU citations it makes.

- **173,875 chunks** from **157,619 provisions** of federal laws, ordinances and treaties
  (`BG`, `V`, `BVG`, `Vertrag – …`, `Vereinbarung gem. Art. 15a B-VG`, …), the oldest first
  promulgated in 1811 (ABGB, `JGS Nr. 946/1811`). 1,357 more provisions RIS lists in force
  hold metadata and no text, and are left out.
- By unit: 170,210 chunks of a provision, and 3,665 of a law that is one text with no
  provisions of its own; 11,411 are a table, a chunk of its own.
- **One chunk per provision.** A provision is split only when it is longer than 4,096
  tokens, counted in the embedder's own tokenizer (Qwen3), into `part n of m` on paragraph
  boundaries (7,245 chunks are parts). Every corpus in this family is built to the same
  standard (Ravel `docs/pipeline/STANDARD.md`).
- Every chunk has a citation (`identifier`): the provision's marker and the law's short
  title, `§ 20 Allgemeines bürgerliches Gesetzbuch`, `§ 19a Strafgesetzbuch`, `Art. 16
  Bundes-Verfassungsgesetz`, `Anl. 2 …`, as the file's own marker states it (`§ 0` where RIS
  gives a text that one).

**By the short title, ✗ the abbreviation.** A RIS file states the law's abbreviation (ABGB,
StGB) or not as RIS kept it, so citing by it would cite one law two ways.

**Identifiers that repeat.** 155,031 are distinct. **1,118 are shared by 3,706 provisions**
(2.1% of chunks): different norms under one short title, such as the Verfassungsgerichtshof's
competence findings, each a norm with the same short title. Use `heading_path` and
`source_url` to tell them apart.

**Not the official text.** Only the Bundesgesetzblatt as published is authentic.

## Columns

| column | example | meaning |
|---|---|---|
| `identifier` | `§ 20 Allgemeines bürgerliches Gesetzbuch` · `Art. 16 Bundes-Verfassungsgesetz` | the provision's marker and the law's short title |
| `body` | `(1) …` | the text, verbatim from the XML, NFKC-normalised; the headings printed above a provision are kept |
| `part_n`, `part_of` | `1`, `1` | a provision longer than 4,096 tokens is split on paragraph boundaries (7,245 chunks are parts) |
| `heading_path` | `Allgemeines bürgerliches Gesetzbuch › § 20` | full location, joined by ` › ` |
| `regulation_type` | `BG`, `V`, `Vertrag – Multilateral` | the RIS type, where the file states it (63.5%). RIS writes some treaty types with a dash and some with a hyphen (`Vertrag – Multilateral` 15,838, `Vertrag - Multilateral` 4,172), kept as stated |
| `regulation_number` | `BGBl. Nr. 60/1974` · `RGBl. Nr. 250/1853` | the first promulgation, ✗ the latest amendment (100%) |
| `about` | `Allgemeines bürgerliches Gesetzbuch` | the short title (100%) |
| `year` | `1974` | the year of the first promulgation (100%; 1811-2026) |
| `effective_date`, `enacting_body`, `chapter` | | empty: the files do not state them as fields |
| `article` | `§ 20` · `Art. 16` · `Anl. 2` | the provision's marker (97.9%) |
| `locator_section` | `§ 20` | the chunk's own heading |
| `source_url` | `https://ogd.ris.bka.gv.at/Dokumente/Bundesnormen/NOR11000002/NOR11000002.xml` | the RIS XML the provision was read from |
| `source_sha256` | | SHA-256 of the file |
| `source_title` | | the file |
| `attrs` | `{"unit": "article"}` | JSON: the unit (`article`, `law`); `kind: table` on a table chunk |
| `id`, `doc_id`, `seq`, `block_ids`, `token_count` | | deterministic chunk id, source hash, order and blocks within the provision, token count (Qwen3's tokenizer) |
| `chunker`, `chunker_version`, `config_hash`, `profile` | `markup`, `1.2`, ..., `at_ris@1.0` | how it was built |
| `locator_page` | | empty: not read from this source |
| `embedding` | 1,024 x float16 | the chunk's dense vector, unit length (see Embeddings) |

### Signals

Read from each chunk's own text by a rule declared in the profile. A list is distinct, in
order of first appearance; an empty list means none was found.

| column | type | example | share of chunks |
|---|---|---|---|
| `gazette_references` | list | `["BGBl. I Nr. 148/2020"]`: Federal Law Gazette citations | 15.2% |
| `law_references` | list | `["§ 1330 ABGB", "§ 5 Abs. 2 StGB"]`: provisions cited with a law's abbreviation | 8.0% |
| `eu_references` | list | `["Verordnung 2016/679", "Richtlinie 2000/31/EG"]`: EU acts | 4.3% |

`sources/manifest.jsonl` lists every file used (path, URL, bytes, SHA-256), and
`sources/current.txt` is the snapshot list.

## Not included

- Provisions not in force on 2026-12-05, and past versions.
- The 1,357 provisions RIS lists in force with metadata and no text.
- The nine states' law (Landesrecht), the Bundesgesetzblatt itself and case law
  (Judikatur): RIS publishes each as an application of its own.

## Embeddings

Every chunk carries its embedding (2026-12-05). `embedding` is the vector of exactly this text:

```
Citation: {identifier}
Location: {heading_path}

{body}
```

| | |
|---|---|
| model | [`Qwen/Qwen3-Embedding-0.6B`](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B) at revision `97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3` |
| pooling | last token, left padding, L2-normalised; max length 8,192 tokens (5 chunks are longer and are embedded cut to it) |
| documents | embedded bare, no instruction |
| queries | prefix `Instruct: Given a legal or regulatory question, retrieve passages that answer it\nQuery: ` (the model card's format) |
| precision | float16 |
| served by | vLLM, checked against the `transformers` reference (float32, on the CPU) on this corpus's chunks before the run: min cosine 1.00000 |

The vectors are unit length, so cosine similarity is a dot product. They are in the same
space as the other datasets of this family (`Azzindani/CA_LAWS_2611`, `US_CFR_2611`,
`JP_LAWS_2611`, `DE_LAWS_2611`, `EU_LAWS_2611`, `FR_LAWS_2611`, `ES_LAWS_2611`,
`US_FR_2611`, `NO_LAWS_2612`, `UK_LAWS_2612`, `TW_LAWS_2612`, `HK_LAWS_2612`,
`ID_REG_RAG_2611`), so one index can hold them all.

## Technical details

| | |
|---|---|
| build | Ravel bundle `c3901fc20249`, manifest SHA-256 `996e7a0114c60373…`, source manifest `7d8deb96b0c1cb70…`, vectors `809f56300a99`; chunker `markup 1.2`, profile `at_ris@1.0`, dialect `ris@1.0` |
| size | 173,875 chunks, 157,619 provisions, 85,461,181 tokens (Qwen3) |
| chunk length (Qwen3 tokens) | median 223 · p90 1,052 · p99 4,001 · max 25,965 |
| over the budget | 23 chunks are longer than 4,096 tokens, 5 of them longer than 8,192: a treaty or ordinance printed as one block with no paragraph boundary to split on (the Chicago Convention on civil aviation, 25,965; the Montreal Protocol, 15,031) |
| files | `data/train-*.parquet`, 3 shards; `embedding` is a fixed-size list of 1,024 float16 |
| sparse index | the build also fits BM25 (20,000 terms, k1 1.5, b 0.75, over 173,833 chunks) for hybrid search. It is not in this dataset |

### Use

Search by meaning with the stored vectors (only the question is embedded):

```python
from datasets import load_dataset
from sentence_transformers import SentenceTransformer
import numpy as np

ds = load_dataset("Azzindani/AT_LAWS_2612", split="train")
model = SentenceTransformer("Qwen/Qwen3-Embedding-0.6B")
q = model.encode(["Instruct: Given a legal or regulatory question, retrieve passages that answer it\n"
                  "Query: Kündigungsfrist im Mietrecht"], normalize_embeddings=True)
E = np.asarray(ds["embedding"], dtype=np.float32)          # 173,875 x 1,024
for i in np.argsort(-(E @ q[0]))[:5]:
    print(ds[int(i)]["identifier"], "·", ds[int(i)]["source_url"])
```

Look up a provision by its citation, and read it in its place:

```python
from datasets import load_dataset

ds = load_dataset("Azzindani/AT_LAWS_2612", split="train")
hit = ds.filter(lambda x: x == "§ 20 Allgemeines bürgerliches Gesetzbuch", input_columns="identifier")
for row in hit:
    print(row["heading_path"])
    print(row["body"])
```

## How it was built

Built with [Ravel](https://github.com/azzindani/Ravel):

```
ravel sources fetch at_ris            # the API's listing (1,590 pages), then 158,976 provisions
ravel build at_ris --no-fetch -w work/std --out work/std/bundles/at_ris --base-url http://localhost:8000/v1
                                      # extract (157,619, 1,357 empty, 0 failed) · chunk (markup,
                                      # at_ris@1.0, 4,096 Qwen3 tokens) · signals · sparse
ravel queue add at_ris -w work/std    # verify-backend, then queued
ravel queue run -w work/std           # embed (vLLM) · bundle, one corpus at a time
ravel publish at_ris -w work/std --repo Azzindani/AT_LAWS_2612   # this dataset
```

There is no code specific to Austria. Every element name is declared in YAML
(`registry/dialects/ris@1.0.yaml`), and the citation forms and the signal patterns are in
the profile (`registry/profiles/at_ris@1.0.yaml`). The method is in Ravel's
`docs/sources/SOURCE_AT_RIS.md`.

Source: Rechtsinformationssystem des Bundes (RIS), Bundeskanzleramt der Republik Österreich,
open-data API, licensed under CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/).

## Other datasets in this family

Built the same way by [Ravel](https://github.com/azzindani/Ravel), with the same core columns
and the same embedding model, so they can be loaded side by side or into one index. All
are legislation, regulations or collective agreements; none holds court decisions.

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
| [`AT_LAWS_2612`](https://huggingface.co/datasets/Azzindani/AT_LAWS_2612) | Austria: federal laws, ordinances and treaties in force (RIS) (this dataset) |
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
