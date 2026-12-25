---
license: other
license_name: not-copyrighted-jp-copyright-act-article-13
language:
  - ja
pretty_name: Japanese laws, Cabinet orders, ministerial ordinances and rules in force (e-Gov, 2026-11-22)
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
  - japan
  - japanese
  - rag
  - embeddings
configs:
  - config_name: default
    data_files:
      - split: train
        path: data/train-*.parquet
---

# Japanese laws in force (e-Gov 法令検索), snapshot 2026-11-22

## At a glance

Every Japanese law in force: the Constitution, Acts of the Diet (法律), Cabinet orders (政令), ministerial ordinances (省令) and rules (規則).

| | |
|---|---|
| **kind of material** | Legislation and regulations. **No court decisions or case law** |
| **jurisdiction** | Japan, national |
| **language** | Japanese |
| **as of** | 2026-11-22 |
| **size** | 519,066 passages from 8,994 laws |
| **one row is** | one article (条) or supplementary provision (附則), or one part of a long one, with its citation (`博物館法第二条`), its place in the text, a link to the source file and its embedding |
| **official text?** | No. The Official Gazette (官報) is |
| **licence** | Not subject to copyright (Copyright Act, Art. 13) |
| **source** | Digital Agency, e-Gov 法令検索 (laws.e-gov.go.jp) |

**What is not in it**

- Court decisions, judgments or case law of any court.
- English translations (Japanese Law Translation).
- Local ordinances (条例) of prefectures and municipalities.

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

- Only the versions in force; versions not yet in force and earlier versions are not included.
- It is a snapshot: the law changes after the date above.
- It is not the official text and not legal advice. Check the official publication before
  relying on a provision.

## Details

Every Japanese law, Cabinet order, ministerial ordinance and rule **in force**, in Japanese,
as the Digital Agency publishes them on [e-Gov 法令検索](https://laws.e-gov.go.jp) in its
XML bulk download. The data is split into retrieval-ready chunks. Each chunk carries its
citation, the law it belongs to, its location in that law and a link to the exact version
it was read from, plus the laws it cites.

- **519,066 chunks** from **8,994 laws**: 2,103 Acts (法律), 2,314 Cabinet orders (政令),
  4,101 ministerial ordinances (省令), 409 rules (規則), 66 Imperial orders (勅令) and the
  Constitution.
- By unit: 244,643 article chunks (条), 144,425 articles of supplementary provisions (附則),
  100,247 supplementary provisions without articles, 21,776 appendices (別表 and the like),
  910 appendices of supplementary provisions, and 7,065 chunks of text outside all of
  these (a law with no articles, a preamble).
- **One chunk per unit.** A unit is split only when it is longer than 4,096 tokens, counted
  in the embedder's own tokenizer (Qwen3); 5,316 chunks are one part of several. Every
  corpus in this family is built to the same standard (Ravel `docs/pipeline/STANDARD.md`).
- Every chunk has a citation (`identifier`, e.g. `博物館法第二条`).
- The snapshot is the versions the publisher's own index (`all_law_list.csv`) lists as in
  force on 2026-11-22, the day the archive was fetched: the archive states no date.

**Not the official text.** The official text of a Japanese law is the one promulgated in the
官報 (Official Gazette). Use it, or e-Gov's page for the version, where a citation must hold.

## Columns

| column | example | meaning |
|---|---|---|
| `identifier` | `博物館法第二条` · `博物館法附則（令和四年四月一五日法律第二四号）第一条` · `博物館法附則（制定時）` · `消防法別表第一` · `博物館法施行規則別記第1号様式` | the citation of the article, supplementary provision or appendix the chunk is from |
| `body` | `この法律において「博物館」とは、歴史、芸術、...` | the text, verbatim from the XML; ruby readings are dropped |
| `part_n`, `part_of` | `1`, `3` | a unit longer than 4,096 tokens is split on paragraph boundaries; 5,316 chunks are one part of several |
| `heading_path` | `博物館法 › 第一章 総則 › 第二条 (定義)` | full location, joined by ` › ` |
| `regulation_type` | `Act`, `CabinetOrder`, `MinisterialOrdinance`, `Rule`, `ImperialOrder`, `Constitution` | the law type as the XML states it |
| `regulation_number` | `昭和二十六年法律第二百八十五号` | the law's number |
| `about` | `博物館法` | the law's title |
| `chapter` | `第一章 総則` | the chapter the chunk is in, where the law has chapters (33.2%) |
| `article` | `第二条` | the article number (79.3%) |
| `locator_section` | `第二条` | the chunk's own heading |
| `source_url` | `https://laws.e-gov.go.jp/law/326AC1000000285/20230401_504AC0000000024` | the e-Gov page of the exact version read, from the publisher's index |
| `source_sha256` | | SHA-256 of the XML file |
| `source_title` | | the file |
| `attrs` | `{"unit": "suppl_article"}` | JSON: `law`, `article`, `suppl`, `suppl_article`, `appendix`, `suppl_appendix` |
| `id`, `doc_id`, `seq`, `block_ids`, `token_count` | | deterministic chunk id, source hash, order and blocks within the law, token count (Qwen3's tokenizer, the embedder's own) |
| `chunker`, `chunker_version`, `config_hash`, `profile` | `markup`, `1.2`, ..., `jp_law@1.0` | how it was built |
| `embedding` | 1,024 x float16 | the chunk's dense vector, unit length (see Embeddings) |
| `year`, `effective_date`, `enacting_body`, `locator_page` | | empty: not read from this source |

### Supplementary provisions

A law's supplementary provisions (附則) follow its main provision, one block per amending
law, and number their articles from 第一条 again. Each is cited by the amending law it came
with (`附則（令和四年四月一五日法律第二四号）第一条`), so it never cites as the law's own first
article. The block made with the law itself names no amending law and cites `附則（制定時）`,
at enactment.

### Signals

Read from each chunk's own text by a rule declared in the profile. The list is distinct, in
order of first appearance; an empty list means none was found.

| column | type | example | share of chunks |
|---|---|---|---|
| `law_references` | list | `["昭和二十四年法律第二百七号"]`: laws, orders and ordinances cited by number | 13.5% |

`sources/manifest.jsonl` lists every file used (path, URL, bytes, SHA-256), and
`sources/current.txt` is the snapshot list.

## Not included

- Versions not yet in force (`未施行` in the publisher's index) and earlier versions.
- Tables of contents and article ranges (`ArticleRange`), which repeat the headings.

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
| pooling | last token, left padding, L2-normalised; max length 8,192 tokens |
| documents | embedded bare, no instruction |
| queries | prefix `Instruct: Given a legal or regulatory question, retrieve passages that answer it\nQuery: ` (the model card's format) |
| precision | float16 |
| served by | vLLM, checked against the `transformers` reference before the run (min cosine 0.99999) |

The vectors are unit length, so cosine similarity is a dot product. They are in the same
space as `Azzindani/CA_LAWS_2611`, `Azzindani/US_CFR_2611`, `Azzindani/DE_LAWS_2611` and
`Azzindani/EU_LAWS_2611`, so one index can hold all five.
Five random rows, re-embedded through vLLM from the template above, reproduce their stored
vector at cosine 1.00000 (rebuilt 2026-11-29).

## Technical details

| | |
|---|---|
| build | Ravel bundle `24473257cb22`, manifest SHA-256 `3adce34413a5b74d…`, source manifest `15cc6df2fadd5457…`; chunker `markup 1.2`, profile `jp_law@1.0` |
| size | 519,066 chunks, 8,994 laws, 116,420,888 tokens (Qwen3) |
| chunk length (Qwen3 tokens) | median 82 · p90 494 · p99 2,806 · max 33,928 |
| over the budget | 114 chunks are longer than 4,096 tokens: a single paragraph or table row with nowhere to split. 17 of them are longer than 8,192 |
| files | `data/train-*.parquet`, 4 shards; `embedding` is a fixed-size list of 1,024 float16 |
| sparse index | the build also fits BM25 (20,000 terms, k1 1.5, b 0.75, over 519,066 chunks) for hybrid search. It is not in this dataset |
| served | loaded into PostgreSQL with pgvector and served by [Vera](https://github.com/azzindani/Vera): 260 routing clusters. Its startup canary re-embeds a stored chunk and got cosine 1.00000 (2026-11-29) |
| spot check | through Vera, `労働時間の上限` puts 労働基準法 第三十二条の四 (Labour Standards Act, Art. 32-4) in the top 2 |

### Use

```python
from datasets import load_dataset
from sentence_transformers import SentenceTransformer
import numpy as np

ds = load_dataset("Azzindani/JP_LAWS_2611", split="train")
model = SentenceTransformer("Qwen/Qwen3-Embedding-0.6B")
q = model.encode(["Instruct: Given a legal or regulatory question, retrieve passages that answer it\n"
                  "Query: 労働時間の上限"], normalize_embeddings=True)
E = np.asarray(ds["embedding"], dtype=np.float32)          # 519,066 x 1,024
for i in np.argsort(-(E @ q[0]))[:5]:
    print(ds[int(i)]["identifier"], "·", ds[int(i)]["source_url"])
```

Look up a provision by its citation, and read it in its place:

```python
from datasets import load_dataset

ds = load_dataset("Azzindani/JP_LAWS_2611", split="train")
hit = ds.filter(lambda x: x == "博物館法第二条", input_columns="identifier")
for row in hit:
    print(row["heading_path"])
    print(row["body"])
```

## How it was built

Built with [Ravel](https://github.com/azzindani/Ravel):

```
ravel sources fetch jp_egov                        # the bulk archive and the publisher's index: 8,994 laws in force
ravel build jp_egov --no-fetch -w work/std --out work/std/bundles/jp_egov --base-url http://localhost:8000/v1
                                                   # extract (0 failed) · chunk (markup, jp_law@1.0, 4,096 Qwen3 tokens)
                                                   # · signals · sparse · verify-backend · embed (vLLM) · bundle
ravel publish jp_egov -w work/std --repo Azzindani/JP_LAWS_2611   # this dataset: chunks, signals, vectors
```

There is no code specific to Japan. Every element name, heading location and number rule is
declared in YAML (`registry/dialects/jp_law@1.0.yaml`), and the citation forms and the signal
pattern are in the profile (`registry/profiles/jp_law@1.0.yaml`). The method, including what a
language written without spaces changed, is in Ravel's `docs/sources/SOURCE_JP_EGOV.md`.

## License

Japanese laws, Cabinet orders, ministerial ordinances and notices are not subject to
copyright (著作権法第十三条, Copyright Act Article 13). Source: Digital Agency of Japan, e-Gov
法令検索 (laws.e-gov.go.jp), XML bulk download.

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
| [`JP_LAWS_2611`](https://huggingface.co/datasets/Azzindani/JP_LAWS_2611) | Japan: Acts, Cabinet orders and ministerial ordinances in force (e-Gov) (this dataset) |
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
