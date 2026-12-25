---
license: other
license_name: ogdl-taiwan-1.0
license_link: https://data.gov.tw/license
language:
  - zh
pretty_name: Taiwan's laws and orders in force (全國法規資料庫, 2026-12-05)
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
  - taiwan
  - chinese
  - traditional-chinese
  - rag
  - embeddings
configs:
  - config_name: default
    data_files:
      - split: train
        path: data/train-*.parquet
---

# Taiwan's laws and orders in force (全國法規資料庫), snapshot 2026-12-05

## At a glance

Every law (法律, the Constitution among them) and every order (命令) of an authority in force in Taiwan, as amended.

| | |
|---|---|
| **kind of material** | Legislation and regulations. **No court decisions or case law** |
| **jurisdiction** | Taiwan, national |
| **language** | Chinese (Traditional) |
| **as of** | 2026-12-05 |
| **size** | 170,329 passages from 8,283 texts (7 constitutional texts, 1,022 laws, 7,254 orders) |
| **one row is** | one article (條), with its citation (`民法第184條`), its place in the text, a link to the source file and its embedding |
| **official text?** | No. The Presidential Office and Executive Yuan Gazettes are |
| **licence** | Open Government Data License, version 1.0 |
| **source** | Ministry of Justice, Laws & Regulations Database (law.moj.gov.tw) |

**What is not in it**

- Court decisions, judgments or case law of any court (and the Constitutional Court's interpretations).
- Local (municipal and county) regulations.
- Amendment history, and attachments (forms, tables).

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

- Only the wording in force; repealed laws and earlier wordings are not included.
- It is a snapshot: the law changes after the date above.
- It is not the official text and not legal advice. Check the official publication before
  relying on a provision.

## Details

Every law (法律, the Constitution among them) and every order (命令) in force in Taiwan, as
amended, in Chinese, as the Ministry of Justice's Laws & Regulations Database of the
Republic of China (全國法規資料庫, [law.moj.gov.tw](https://law.moj.gov.tw/)) serves them
through its keyless OpenAPI (`api/Ch/Law/XML`, `api/Ch/Order/XML`). The data is split into
retrieval-ready chunks. Each chunk carries its citation, the text it belongs to, its
location in that text and the page it is published at, plus the provisions it cites.

- **170,329 chunks** from **8,283 texts**: 7 `憲法`, 1,022 `法律` (acts of the Legislative
  Yuan) and 7,254 `命令` (orders of an authority). 322 repealed laws and 3,204 repealed
  orders (`廢`) are left out.
- By unit: 159,249 provision chunks (`第 184 條`), 11,075 chunks of a part, chapter,
  section, subsection or item heading with nothing but provisions under it, and 5 of texts
  with no provisions.
- **One chunk per provision.** A provision is split only when it is longer than 4,096
  tokens, counted in the embedder's own tokenizer (Qwen3); none is. Every corpus in this
  family is built to the same standard (Ravel `docs/pipeline/STANDARD.md`).
- Every chunk has a citation (`identifier`), as Taiwanese practice writes it: `民法第184條`,
  `民法第15-1條` (第十五條之一). All 170,329 are distinct.
- A provision repealed in place, printed `（刪除）`, is left out (3,155).

**Not the official text.** The official publication is the Presidential Office Gazette
(總統府公報) and the Executive Yuan Gazette (行政院公報).

## Columns

| column | example | meaning |
|---|---|---|
| `identifier` | `民法第184條` · `民法第15-1條` · `民法 第 二 編 第 一 章 第 一 節` · `民法` | the citation of the provision, or of the heading the chunk is. A heading is cited within the headings above it, since sections restart in each chapter |
| `body` | `因故意或過失,不法侵害他人之權利者,負損害賠償責任。...` | the text, verbatim from the XML, NFKC-normalised (full-width punctuation reads as ASCII: `，` → `,`) |
| `part_n`, `part_of` | `1`, `1` | a provision longer than 4,096 tokens would be split on paragraph boundaries; none is |
| `heading_path` | `民法 › 第 二 編 債 › 第 一 章 通則 › 第 一 節 債之發生 › 第 五 款 侵權行為 › 第 184 條` | full location, joined by ` › ` |
| `regulation_type` | `憲法`, `法律`, `命令` | `LawLevel` |
| `regulation_number` | `B0000001` | the database's code of the text (`pcode`); a law keeps it when renamed (100%) |
| `about` | `民法` | the title (100%) |
| `year` | `2026` | of its latest amendment (`LawModifiedDate`), ✗ the year it was made (99.9%) |
| `effective_date` | `2025-09-09` | where the record states the day it takes effect (8.4%); empty where it states none or a day not yet set (`99991231`) |
| `enacting_body` | `法務部` | the authority it is filed under, from `LawCategory` (`行政＞法務部＞法律事務目`); 45 in all (99.2%) |
| `chapter` | `第 一 章 通則` | the chapter (`章`) the chunk is in, else the part (`編`) (49.3%: most orders have no chapters) |
| `article` | `第 184 條` | the provision (93.5%) |
| `locator_section` | `第 184 條` | the chunk's own heading |
| `source_url` | `https://law.moj.gov.tw/LawClass/LawAll.aspx?pcode=B0000001` | the text's page, as the record states it |
| `source_sha256` | | SHA-256 of the record's XML |
| `source_title` | `B0000001` | the record's file |
| `attrs` | `{"unit": "article"}` | JSON: `law`, `article`, `division1`-`division5` (編, 章, 節, 款, 目) |
| `id`, `doc_id`, `seq`, `block_ids`, `token_count` | | deterministic chunk id, source hash, order and blocks within the text, token count (Qwen3's tokenizer) |
| `chunker`, `chunker_version`, `config_hash`, `profile` | `markup`, `1.2`, ..., `tw_law@1.0` | how it was built |
| `locator_page` | | empty: not read from this source |
| `embedding` | 1,024 x float16 | the chunk's dense vector, unit length (see Embeddings) |

### Signals

Read from each chunk's own text by a rule declared in the profile. A list is distinct, in
order of first appearance; an empty list means none was found.

| column | type | example | share of chunks |
|---|---|---|---|
| `law_references` | list | `["民法第七百五十八條"]`: a provision of another text, cited by its title. `本法第三條` (this text) is not taken | 5.2% |
| `article_references` | list | `["第三條", "第十五條之一"]`: provisions cited by number | 15.9% |

`sources/manifest.jsonl` lists every file used (path, URL, bytes, SHA-256), and
`sources/current.txt` is the snapshot list.

## Not included

- Repealed laws and orders, and earlier wordings of a provision.
- The amendment history (`LawHistories`) and the attachments (`LawAttachements`: forms and
  tables served as separate files).
- Local (municipal and county) regulations.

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
| pooling | last token, left padding, L2-normalised; max length 8,192 tokens (2 chunks are longer and are embedded cut to it) |
| documents | embedded bare, no instruction |
| queries | prefix `Instruct: Given a legal or regulatory question, retrieve passages that answer it\nQuery: ` (the model card's format) |
| precision | float16 |
| served by | vLLM, checked against the `transformers` reference (float32, on the CPU) on this corpus's chunks before the run: min cosine 1.00000 |

The vectors are unit length, so cosine similarity is a dot product. They are in the same
space as the other datasets of this family (`Azzindani/CA_LAWS_2611`, `US_CFR_2611`,
`JP_LAWS_2611`, `DE_LAWS_2611`, `EU_LAWS_2611`, `FR_LAWS_2611`, `ES_LAWS_2611`,
`US_FR_2611`, `NO_LAWS_2612`, `UK_LAWS_2612`, `ID_REG_RAG_2611`), so one index can hold
them all.

## Technical details

| | |
|---|---|
| build | Ravel bundle `1d283b56a61c`, manifest SHA-256 `a508727e0387d7a5…`, source manifest `1d8d2bb5a2689ca3…`, vectors `058f499fdcfc`; chunker `markup 1.2`, profile `tw_law@1.0`, dialect `moj_tw@1.0` |
| size | 170,329 chunks, 8,283 texts, 18,496,794 tokens (Qwen3) |
| chunk length (Qwen3 tokens) | median 67 · p90 241 · p99 626 · max 8,767 |
| over the budget | 19 chunks are longer than 4,096 tokens, 2 longer than 8,192: single paragraphs or tables with nowhere to split |
| files | `data/train-*.parquet`, 1 shard; `embedding` is a fixed-size list of 1,024 float16 |
| sparse index | the build also fits BM25 (20,000 terms, k1 1.5, b 0.75, over 170,329 chunks) for hybrid search. It is not in this dataset |

### Use

Search by meaning with the stored vectors (only the question is embedded):

```python
from datasets import load_dataset
from sentence_transformers import SentenceTransformer
import numpy as np

ds = load_dataset("Azzindani/TW_LAWS_2612", split="train")
model = SentenceTransformer("Qwen/Qwen3-Embedding-0.6B")
q = model.encode(["Instruct: Given a legal or regulatory question, retrieve passages that answer it\n"
                  "Query: 侵權行為損害賠償"], normalize_embeddings=True)
E = np.asarray(ds["embedding"], dtype=np.float32)          # 170,329 x 1,024
for i in np.argsort(-(E @ q[0]))[:5]:
    print(ds[int(i)]["identifier"], "·", ds[int(i)]["source_url"])
```

Look up a provision by its citation, and read it in its place:

```python
from datasets import load_dataset

ds = load_dataset("Azzindani/TW_LAWS_2612", split="train")
hit = ds.filter(lambda x: x == "民法第184條", input_columns="identifier")
for row in hit:
    print(row["heading_path"])
    print(row["body"])
```

## How it was built

Built with [Ravel](https://github.com/azzindani/Ravel):

```
ravel sources fetch tw_law      # the two archives: 32.4 MB, 8,283 texts in force written one per file
ravel build tw_law --no-fetch -w work/std --out work/std/bundles/tw_law --base-url http://localhost:8000/v1 --queue
                                # extract (8,283, 0 failed) · chunk (markup, tw_law@1.0, 4,096 Qwen3 tokens)
                                # · signals · sparse · verify-backend, then queued
ravel queue run -w work/std     # embed (vLLM) · bundle, one corpus at a time
ravel publish tw_law -w work/std --repo Azzindani/TW_LAWS_2612   # this dataset
```

There is no code specific to Taiwan. Every element name, heading rule and number pattern is
declared in YAML (`registry/dialects/moj_tw@1.0.yaml`), and the citation forms and the
signal patterns are in the profile (`registry/profiles/tw_law@1.0.yaml`). The method is in
Ravel's `docs/sources/SOURCE_TW_LAW.md`.

Contains data from the Ministry of Justice of the Republic of China (Taiwan), Laws &
Regulations Database, used under the Open Government Data License, version 1.0.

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
| [`TW_LAWS_2612`](https://huggingface.co/datasets/Azzindani/TW_LAWS_2612) | Taiwan: laws and orders in force (全國法規資料庫) (this dataset) |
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
