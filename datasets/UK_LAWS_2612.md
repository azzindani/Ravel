---
license: other
license_name: ogl-uk-3.0
license_link: https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/
language:
  - en
pretty_name: UK Public General Acts in force (legislation.gov.uk, 2026-12-04)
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
  - united-kingdom
  - uk
  - english
  - rag
  - embeddings
configs:
  - config_name: default
    data_files:
      - split: train
        path: data/train-*.parquet
---

# UK Public General Acts in force (legislation.gov.uk), snapshot 2026-12-04

## At a glance

Every UK Public General Act (Act of the Westminster Parliament) in force, 1801 to 2026, at its latest revision.

| | |
|---|---|
| **kind of material** | Legislation (primary). **No court decisions or case law** |
| **jurisdiction** | United Kingdom (Westminster Acts, with their own extents) |
| **language** | English |
| **as of** | 2026-12-04 |
| **size** | 250,244 passages from 3,470 Acts |
| **one row is** | one section or schedule paragraph, or one part of a long one, with its citation (`Equality Act 2010 s. 13`), its place in the text, a link to the source file and its embedding |
| **official text?** | No. The revised text of the Statute Law Database, as legislation.gov.uk publishes it |
| **licence** | Open Government Licence v3.0 |
| **source** | The National Archives, legislation.gov.uk |

**What is not in it**

- Court decisions, judgments or case law of any court.
- Statutory instruments (secondary legislation), Local and Private Acts.
- Acts of the Scottish Parliament, the Senedd and the Northern Ireland Assembly.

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

- Only the revision current on the snapshot date; repealed provisions are left out.
- It is a snapshot: the law changes after the date above.
- It is not the official text and not legal advice. Check the official publication before
  relying on a provision.

## Details

Every UK Public General Act in force, at its latest revision, in English, as The National
Archives publishes it on [legislation.gov.uk](https://www.legislation.gov.uk/) in Crown
Legislation Markup Language (CLML). The data is split into retrieval-ready chunks. Each chunk
carries its citation, the Act it belongs to, its location in that Act and the URL it was read
from, plus the Acts, statutory instruments, EU acts and sections it cites.

- **250,244 chunks** from **3,470 Acts** in force, 1801 to 2026.
- By unit: 105,656 section chunks (`s. 13`), 123,682 schedule paragraph chunks (`Sch. 1
  para. 3`), and 20,906 chunks of text a schedule, Part, cross-heading or the Act itself holds
  (its long title, a schedule's table).
- **One chunk per provision.** A provision is split only when it is longer than 4,096
  tokens, counted in the embedder's own tokenizer (Qwen3); 1,425 chunks are one part of
  several. A table is a chunk of its own, cited as the provision it is in (8,813 chunks).
  Every corpus in this family is built to the same standard (Ravel `docs/pipeline/STANDARD.md`).
- Every chunk has a citation (`identifier`, e.g. `Equality Act 2010 s. 13`), as UK practice
  cites a provision: the Act's short title and the section, or the schedule and paragraph.
- The text is the revision current on 2026-12-04. A section or paragraph repealed whole
  (`. . .`) is left out (47,608 of them), as are a revision's annotations (`F1 Words
  substituted by …`).

**Not the official print.** The revised text is the Statute Law Database's, as
legislation.gov.uk publishes it.

## Columns

| column | example | meaning |
|---|---|---|
| `identifier` | `Equality Act 2010 s. 13` · `Equality Act 2010 Sch. 1 para. 3` · `Sheriff Courts (Scotland) Act 1907 Sch. 1 para. 33.1` · `Geneva Conventions Act 1957 Sch. FIRST` · `Equality Act 2010` | the citation of the provision the chunk is from. A schedule is numbered as printed (`FIRST SCHEDULE` before the 1960s); text a cross-heading holds is cited as the schedule or Part around it |
| `body` | `(1) A person (A) discriminates against another (B) if, because of a protected characteristic, A treats B less favourably than A treats or would treat others.` | the text, verbatim from the XML; a subsection opens with its number as printed, `(1)`, `(a)`, `(i)` |
| `part_n`, `part_of` | `1`, `3` | a provision longer than 4,096 tokens is split on paragraph boundaries; 1,425 chunks are one part of several |
| `heading_path` | `Equality Act 2010 › Part 2 Equality: key concepts › Chapter 2 Prohibited conduct › Discrimination › 13 Direct discrimination` | full location, joined by ` › ` |
| `regulation_type` | `Public General Act` | every chunk |
| `regulation_number` | `2010 c. 15` | the year and chapter number, as legislation.gov.uk cites an Act (100%) |
| `about` | `Equality Act 2010` | the short title (100%) |
| `year` | `2010` | the year the Act is numbered in (100%) |
| `chapter` | `Part 2 Equality: key concepts` | the outermost Part the chunk is in, where the Act has one (33.6%) |
| `article` | `13`, `33.1` | the section or paragraph number (91.6%) |
| `locator_section` | `13 Direct discrimination` | the chunk's own heading |
| `source_url` | `http://www.legislation.gov.uk/ukpga/2010/15/2026-10-30/data.xml` | the revision the Act was read from |
| `source_sha256` | | SHA-256 of the XML file |
| `source_title` | `data` | the file |
| `attrs` | `{"unit": "section"}` | JSON: `law`, `part`, `chapter`, `crossheading`, `subheading`, `section`, `schedule`, `schedule_part`, `schedule_chapter`, `paragraph`; a table adds `"kind": "table"` |
| `id`, `doc_id`, `seq`, `block_ids`, `token_count` | | deterministic chunk id, source hash, order and blocks within the Act, token count (Qwen3's tokenizer) |
| `chunker`, `chunker_version`, `config_hash`, `profile` | `markup`, `1.2`, ..., `uk_legislation@1.0` | how it was built |
| `effective_date`, `enacting_body`, `locator_page` | | empty: not read from this source |
| `embedding` | 1,024 x float16 | the chunk's dense vector, unit length (see Embeddings) |

**Identifiers that repeat.** 235,987 are distinct. Beyond the parts of a split provision,
18,505 chunks share one: 6,220 are one provision whose table, or a block after it, is a chunk
of its own, and 8,023 are text a schedule, Part or cross-heading holds itself. **4,262
(1.7%) are different provisions under one citation**: a schedule that numbers its paragraphs
again in each Part (`Channel Tunnel Act 1987 Sch. 7` Parts I and II, each with a `para. 5`),
a section printed once per extent where its wording differs by jurisdiction, or a treaty in a
schedule whose Articles are headings over numbered paragraphs (`Geneva Conventions Act 1957
Sch. FIFTH para. 1`). Use `heading_path` to tell them apart.

### Signals

Read from each chunk's own text by a rule declared in the profile. A list is distinct, in
order of first appearance; an empty list means none was found.

| column | type | example | share of chunks |
|---|---|---|---|
| `act_references` | list | `["Fatal Accidents Act 1976"]`: Acts cited by short title; a word that opens a sentence is not the title's (`In the Limitation Act 1980`) | 31.2% |
| `section_references` | list | `["s. 2"]`: sections cited by number | 52.8% |
| `si_references` | list | `["S.I. 2010/2128"]`: statutory instruments | 1.5% |
| `eu_references` | list | `["Regulation (EU) 2016/679"]`, `["Directive 2005/60/EC"]` | 0.3% |

`sources/manifest.jsonl` lists every file used (path, URL, bytes, SHA-256), and
`sources/current.txt` is the snapshot list.

## Not included

- Acts repealed whole, and Acts with no revised text (repealed before the revised database
  began in 1991, or only a PDF).
- Statutory instruments, Local and Private Acts, and the Acts of the devolved legislatures:
  only Public General Acts (`ukpga`).
- A revision's annotations (`Commentaries`), other extents' alternative wording
  (`Versions`), and images, formulae and scanned documents (1,938; no text).

## Embeddings

Every chunk carries its embedding. `embedding` is the vector of exactly this text:

```
Citation: {identifier}
Location: {heading_path}

{body}
```

| | |
|---|---|
| model | [`Qwen/Qwen3-Embedding-0.6B`](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B) at revision `97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3` |
| pooling | last token, left padding, L2-normalised; max length 8,192 tokens (no chunk is longer) |
| documents | embedded bare, no instruction |
| queries | prefix `Instruct: Given a legal or regulatory question, retrieve passages that answer it\nQuery: ` (the model card's format) |
| precision | float16 |
| served by | vLLM, checked against the `transformers` reference (float32, on the CPU) on this corpus's chunks before the run: min cosine 1.00000 |

The vectors are unit length, so cosine similarity is a dot product. They are in the same
space as the other datasets of this family (`Azzindani/CA_LAWS_2611`, `US_CFR_2611`,
`JP_LAWS_2611`, `DE_LAWS_2611`, `EU_LAWS_2611`, `FR_LAWS_2611`, `ES_LAWS_2611`,
`US_FR_2611`, `ID_REG_RAG_2611`, `NO_LAWS_2612`), so one index can hold them all.

## Technical details

| | |
|---|---|
| build | Ravel bundle `7fcb59b656c7`, manifest SHA-256 `1b5f242d69157288…`, source manifest `52d238cd5baec46e…`, vectors `86342a28b9f1`; chunker `markup 1.2`, profile `uk_legislation@1.0`, dialect `uk_clml@1.0` |
| size | 250,244 chunks, 3,470 Acts, 65,846,487 tokens (Qwen3) |
| chunk length (Qwen3 tokens) | median 142 · p90 591 · p99 1,896 · max 4,096 |
| over the budget | none: every chunk is within 4,096 tokens |
| files | `data/train-*.parquet`, 4 shards; `embedding` is a fixed-size list of 1,024 float16 |
| sparse index | the build also fits BM25 (20,000 terms, k1 1.5, b 0.75, over 249,577 chunks) for hybrid search. It is not in this dataset |

### Use

Search by meaning with the stored vectors (only the question is embedded):

```python
from datasets import load_dataset
from sentence_transformers import SentenceTransformer
import numpy as np

ds = load_dataset("Azzindani/UK_LAWS_2612", split="train")
model = SentenceTransformer("Qwen/Qwen3-Embedding-0.6B")
q = model.encode(["Instruct: Given a legal or regulatory question, retrieve passages that answer it\n"
                  "Query: direct discrimination because of a protected characteristic"], normalize_embeddings=True)
E = np.asarray(ds["embedding"], dtype=np.float32)          # 250,244 x 1,024
for i in np.argsort(-(E @ q[0]))[:5]:
    print(ds[int(i)]["identifier"], "·", ds[int(i)]["source_url"])
```

Look up a provision by its citation, and read it in its place:

```python
from datasets import load_dataset

ds = load_dataset("Azzindani/UK_LAWS_2612", split="train")
hit = ds.filter(lambda x: x == "Equality Act 2010 s. 13", input_columns="identifier")
for row in hit:
    print(row["heading_path"])
    print(row["body"])
```

## How it was built

Built with [Ravel](https://github.com/azzindani/Ravel):

```
ravel sources fetch uk_legislation   # 991 index pages, then the Acts in force: 3,470, 1,662 MB, 0 failed
                                     # (one request every 5 s, as robots.txt asks; 9.9 h, resumable)
ravel extract uk_legislation -w work/std     # 3,470 extracted, 0 failed, 0 unknown elements
ravel chunk   uk_legislation -w work/std --enforce   # markup, uk_legislation@1.0, 4,096 Qwen3 tokens
ravel signals uk_legislation -w work/std
ravel build uk_legislation --no-fetch -w work/std --out work/std/bundles/uk_legislation --base-url http://localhost:8000/v1 --queue
                                     # sparse · verify-backend, then queued
ravel queue run -w work/std --follow # embed (vLLM) · bundle, one corpus at a time
ravel publish uk_legislation -w work/std --repo Azzindani/UK_LAWS_2612   # this dataset
```

There is no code specific to the UK. Every element name, heading rule and number pattern is
declared in YAML (`registry/dialects/uk_clml@1.0.yaml`), and the citation forms and the
signal patterns are in the profile (`registry/profiles/uk_legislation@1.0.yaml`). The method
is in Ravel's `docs/sources/SOURCE_UK_LEGISLATION.md`.

Contains public sector information licensed under the Open Government Licence v3.0.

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
| [`UK_LAWS_2612`](https://huggingface.co/datasets/Azzindani/UK_LAWS_2612) | United Kingdom: Public General Acts in force (legislation.gov.uk) (this dataset) |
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
