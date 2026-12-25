---
license: other
license_name: data-gov-hk-terms
license_link: https://data.gov.hk/en/terms-and-conditions
language:
  - en
pretty_name: Hong Kong's legislation in force, in English (Hong Kong e-Legislation, 2026-12-05)
size_categories:
  - 10K<n<100K
task_categories:
  - text-retrieval
  - feature-extraction
  - question-answering
tags:
  - legal
  - regulations
  - legislation
  - hong-kong
  - english
  - rag
  - embeddings
configs:
  - config_name: default
    data_files:
      - split: train
        path: data/train-*.parquet
---

# Hong Kong's legislation in force, in English (Hong Kong e-Legislation), snapshot 2026-12-05

## At a glance

Hong Kong's legislation in force, in English: Ordinances (Cap.), subsidiary legislation and the constitutional instruments, the Basic Law among them.

| | |
|---|---|
| **kind of material** | Legislation and regulations. **No court decisions or case law** |
| **jurisdiction** | Hong Kong SAR |
| **language** | English |
| **as of** | 2026-12-05 |
| **size** | 93,523 passages from 2,356 chapters and instruments |
| **one row is** | one section, rule or schedule paragraph, or one part of a long one, with its citation (`Cap. 622 s. 1`), its place in the text, a link to the source file and its embedding |
| **official text?** | No. The verified copies on Hong Kong e-Legislation are |
| **licence** | DATA.GOV.HK terms and conditions |
| **source** | Department of Justice, Hong Kong e-Legislation (DATA.GOV.HK) |

**What is not in it**

- Court decisions, judgments or case law of any court.
- The Chinese text.
- Repealed, expired or not-yet-in-operation legislation.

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

- Only the current version; repealed, expired and past versions are not included.
- It is a snapshot: the law changes after the date above.
- It is not the official text and not legal advice. Check the official publication before
  relying on a provision.

## Details

Every Ordinance, every piece of subsidiary legislation and every constitutional instrument
in force in Hong Kong, in English, at its current version, as the Department of Justice's
Hong Kong e-Legislation ([elegislation.gov.hk](https://www.elegislation.gov.hk/)) serves it
in bulk on DATA.GOV.HK (dataset `hk-doj-hkel-legislation-current`, four zip archives of
HKLM XML). The data is split into retrieval-ready chunks. Each chunk carries its citation,
the chapter it belongs to, its location in that chapter and the archive member it was read
from, plus the chapters, Ordinances and sections it cites.

- **93,523 chunks** from **2,356 chapters and instruments**: 727 Ordinances (`cap`), 1,570
  pieces of subsidiary legislation (`sub. leg.`, `Cap. 102A`) and 59 instruments (the Basic
  Law, `Cap. A101`, and the other constitutional instruments). The 817 files the archives
  hold whose `docStatus` is not `In effect` are left out: 640 `Repealed`, 82 `Omitted as
  expired`, 35 `Not adopted as the Laws of the HKSAR`, 24 `Not yet in operation` and 36 of
  eight other statuses.
- By unit: 52,293 section chunks (`s. 27`), 20,037 of a section in a schedule, 2,126 of a
  rule within an Order of court (`O. 1 r. 1`), and the rest a chapter, Part, Division,
  Subdivision or schedule holding text of its own (a long title, a table, a schedule with
  no sections).
- **One chunk per provision.** A provision is split only when it is longer than 4,096
  tokens, counted in the embedder's own tokenizer (Qwen3), into `part n of m` on paragraph
  boundaries; a table is a chunk of its own (8,491). Every corpus in this family is built
  to the same standard (Ravel `docs/pipeline/STANDARD.md`).
- Every chunk has a citation (`identifier`), as Hong Kong practice writes it: `Cap. 622 s.
  27`, `Cap. 102A s. 1`, `Cap. 622 Sch. 1 s. 1`, `Cap. 4A O. 1 r. 1`, `Cap. 622 Pt. 2`.
- Provisions repealed, omitted as spent or expired in place are left out.

**Identifiers that repeat.** 74,507 are distinct. Beyond the parts of a split provision
(433), 8,536 chunks are one provision whose table, or a block after it, is a chunk of its
own, and 11,979 are text a schedule, Part or chapter holds itself. **2,473 (2.6%) are
different provisions under one citation**: a schedule whose paragraphs are numbered in a
form the citation does not take (`1-2.`, `(1)`, `一、`, `*`), mostly treaties scheduled to
the Inland Revenue Ordinance (`Cap. 112AY Sch. Pt. 1`). Use `heading_path` to tell them
apart.

**Not the official text.** The verified copies on Hong Kong e-Legislation are; this XML is
not marked as one.

## Columns

| column | example | meaning |
|---|---|---|
| `identifier` | `Cap. 622 Sch. 1 s. 1` · `Cap. 4A O. 1 r. 1` · `Cap. 102A s. 1` | the citation of the provision, or of the heading the chunk is. A schedule's sections are cited within the schedule (and its Part, where its sections restart in each) |
| `body` | `(1) In this Schedule— ...` | the text, verbatim from the XML, NFKC-normalised; source notes such as `(Amended 35 of 2018 s. 85)` are kept |
| `part_n`, `part_of` | `1`, `1` | a provision longer than 4,096 tokens is split on paragraph boundaries (669 chunks are parts) |
| `heading_path` | `Cap. 622 Companies Ordinance › Schedule 1 Parent Undertakings and Subsidiary Undertakings › 1. Interpretation` | full location, joined by ` › ` |
| `regulation_type` | `cap`, `sub. leg.`, `instrument` | an Ordinance, subsidiary legislation or a constitutional instrument |
| `regulation_number` | `622`, `102A`, `A101` | the chapter, as `Cap. 622` cites it (100%) |
| `about` | `Companies Ordinance` | the short title (99.6%) |
| `year` | `2026` | the year the current version starts (`dc:date`), ✗ the year it was enacted (100%) |
| `effective_date` | `2026-11-16` | the day the current version starts (100%) |
| `enacting_body` | | empty: the XML does not state one |
| `chapter` | `Part 1 Preliminary` | the Part the chunk is in (the Basic Law's Chapters) (45.3%: most subsidiary legislation has no Parts) |
| `article` | `27` | the section, schedule section or rule number (79.6%) |
| `locator_section` | `1. Interpretation` | the chunk's own heading |
| `source_url` | `https://resource.data.one.gov.hk/doj/data/hkel_c_leg_cap_601_cap_end_en.zip#cap_622_en_c/cap_622_20261116000000_en_c.xml` | the archive the file was read from and the file in it: the only URL its bytes came from |
| `source_sha256` | | SHA-256 of the file |
| `source_title` | `cap_622_20261116000000_en_c` | the file, named by the chapter and the date of its version |
| `attrs` | `{"unit": "schedule_section"}` | JSON: the unit (`section`, `schedule_section`, `rule`, `part`, …); `kind: table` on a table chunk |
| `id`, `doc_id`, `seq`, `block_ids`, `token_count` | | deterministic chunk id, source hash, order and blocks within the chapter, token count (Qwen3's tokenizer) |
| `chunker`, `chunker_version`, `config_hash`, `profile` | `markup`, `1.2`, ..., `hk_elegislation@1.0` | how it was built |
| `locator_page` | | empty: not read from this source |
| `embedding` | 1,024 x float16 | the chunk's dense vector, unit length (see Embeddings) |

### Signals

Read from each chunk's own text by a rule declared in the profile. A list is distinct, in
order of first appearance; an empty list means none was found.

| column | type | example | share of chunks |
|---|---|---|---|
| `chapter_references` | list | `["Cap. 32"]`: chapters cited by number (`Cap. 32`, `(Cap. 1001A)`) | 11.1% |
| `ordinance_references` | list | `["Companies Ordinance"]`: Ordinances, Regulations, Rules and Orders cited by name | 14.3% |
| `section_references` | list | `["s. 27", "s. 15(2)"]`: sections cited by number | 29.4% |

`sources/manifest.jsonl` lists every file used (path, URL, bytes, SHA-256), and
`sources/current.txt` is the snapshot list.

## Not included

- Legislation not in effect (repealed, expired, spent, or not yet in operation), and past
  versions of a chapter.
- The Chinese text (DATA.GOV.HK publishes it in archives of its own) and the images beside
  the XML.
- Repealed, omitted or expired provisions inside a chapter in force.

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
| pooling | last token, left padding, L2-normalised; max length 8,192 tokens (3 chunks are longer and are embedded cut to it) |
| documents | embedded bare, no instruction |
| queries | prefix `Instruct: Given a legal or regulatory question, retrieve passages that answer it\nQuery: ` (the model card's format) |
| precision | float16 |
| served by | vLLM, checked against the `transformers` reference (float32, on the CPU) on this corpus's chunks before the run: min cosine 1.00000 |

The vectors are unit length, so cosine similarity is a dot product. They are in the same
space as the other datasets of this family (`Azzindani/CA_LAWS_2611`, `US_CFR_2611`,
`JP_LAWS_2611`, `DE_LAWS_2611`, `EU_LAWS_2611`, `FR_LAWS_2611`, `ES_LAWS_2611`,
`US_FR_2611`, `NO_LAWS_2612`, `UK_LAWS_2612`, `TW_LAWS_2612`, `ID_REG_RAG_2611`), so one
index can hold them all.

## Technical details

| | |
|---|---|
| build | Ravel bundle `89d0323c4680`, manifest SHA-256 `942534e601a2aac2…`, source manifest `bd51798c1dde0434…`, vectors `15d6988bb839`; chunker `markup 1.2`, profile `hk_elegislation@1.0`, dialect `hklm@1.0` |
| size | 93,523 chunks, 2,356 chapters and instruments, 21,894,381 tokens (Qwen3) |
| chunk length (Qwen3 tokens) | median 115 · p90 506 · p99 2,176 · max 15,655 |
| over the budget | 3 chunks are longer than 4,096 tokens, all 3 longer than 8,192: text three constitutional instruments hold at their own level (`Cap. A1`, `Cap. A7`, `Cap. A101`), with no paragraph boundary to split on |
| files | `data/train-*.parquet`, 2 shards; `embedding` is a fixed-size list of 1,024 float16 |
| sparse index | the build also fits BM25 (20,000 terms, k1 1.5, b 0.75, over 93,065 chunks) for hybrid search. It is not in this dataset |

### Use

Search by meaning with the stored vectors (only the question is embedded):

```python
from datasets import load_dataset
from sentence_transformers import SentenceTransformer
import numpy as np

ds = load_dataset("Azzindani/HK_LAWS_2612", split="train")
model = SentenceTransformer("Qwen/Qwen3-Embedding-0.6B")
q = model.encode(["Instruct: Given a legal or regulatory question, retrieve passages that answer it\n"
                  "Query: minimum wage for employees"], normalize_embeddings=True)
E = np.asarray(ds["embedding"], dtype=np.float32)          # 93,523 x 1,024
for i in np.argsort(-(E @ q[0]))[:5]:
    print(ds[int(i)]["identifier"], "·", ds[int(i)]["source_url"])
```

Look up a provision by its citation, and read it in its place:

```python
from datasets import load_dataset

ds = load_dataset("Azzindani/HK_LAWS_2612", split="train")
hit = ds.filter(lambda x: x == "Cap. 622 s. 1", input_columns="identifier")
for row in hit:
    print(row["heading_path"])
    print(row["body"])
```

## How it was built

Built with [Ravel](https://github.com/azzindani/Ravel):

```
ravel sources fetch hk_elegislation   # 4 archives, 977.7 MB, 3,173 files
ravel build hk_elegislation --no-fetch -w work/std --out work/std/bundles/hk_elegislation --base-url http://localhost:8000/v1 --queue
                                      # extract (2,356 in effect, 817 not, 0 failed) · chunk (markup,
                                      # hk_elegislation@1.0, 4,096 Qwen3 tokens) · signals · sparse
                                      # · verify-backend, then queued
ravel queue run -w work/std           # embed (vLLM) · bundle, one corpus at a time
ravel publish hk_elegislation -w work/std --repo Azzindani/HK_LAWS_2612   # this dataset
```

There is no code specific to Hong Kong. Every element name, status and number pattern is
declared in YAML (`registry/dialects/hklm@1.0.yaml`), and the citation forms and the
signal patterns are in the profile (`registry/profiles/hk_elegislation@1.0.yaml`). The
method is in Ravel's `docs/sources/SOURCE_HK_ELEGISLATION.md`.

Contains data from the Department of Justice of the Hong Kong Special Administrative Region,
Hong Kong e-Legislation, obtained from DATA.GOV.HK and used under its terms and conditions.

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
| [`AT_LAWS_2612`](https://huggingface.co/datasets/Azzindani/AT_LAWS_2612) | Austria: federal laws, ordinances and treaties in force (RIS) |
| [`TW_LAWS_2612`](https://huggingface.co/datasets/Azzindani/TW_LAWS_2612) | Taiwan: laws and orders in force (全國法規資料庫) |
| [`CA_LAWS_2611`](https://huggingface.co/datasets/Azzindani/CA_LAWS_2611) | Canada: consolidated federal Acts and regulations, in English (Justice Laws) |
| [`DE_LAWS_2611`](https://huggingface.co/datasets/Azzindani/DE_LAWS_2611) | Germany: federal laws and ordinances in force (Gesetze im Internet) |
| [`NO_LAWS_2612`](https://huggingface.co/datasets/Azzindani/NO_LAWS_2612) | Norway: laws and central regulations in force (Lovdata) |
| [`HK_LAWS_2612`](https://huggingface.co/datasets/Azzindani/HK_LAWS_2612) | Hong Kong: Ordinances, subsidiary legislation and the Basic Law in force, in English (this dataset) |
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
