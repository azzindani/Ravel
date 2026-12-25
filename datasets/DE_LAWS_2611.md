---
license: other
license_name: amtliche-werke-urhg-5
language:
  - de
pretty_name: German federal laws and ordinances in force (Gesetze im Internet, 2026-11-22)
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
  - germany
  - german
  - rag
  - embeddings
configs:
  - config_name: default
    data_files:
      - split: train
        path: data/train-*.parquet
---

# German federal laws and ordinances (Gesetze im Internet), snapshot 2026-11-22

## At a glance

Every German federal law (Gesetz) and ordinance (Verordnung) in force: the BGB, the Basic Law (GG), the StGB and 6,000 more.

| | |
|---|---|
| **kind of material** | Legislation and regulations. **No court decisions or case law** |
| **jurisdiction** | Germany, federal level |
| **language** | German |
| **as of** | 2026-11-22 |
| **size** | 126,041 passages from 6,146 laws and ordinances |
| **one row is** | one provision (§, Artikel, Anlage), or one part of a long one, with its citation (`§ 7 BGB`), its place in the text, a link to the source file and its embedding |
| **official text?** | No. The Bundesgesetzblatt is |
| **licence** | Official works, not protected by copyright (§ 5 UrhG) |
| **source** | Federal Ministry of Justice and juris, gesetze-im-internet.de |

**What is not in it**

- Court decisions, judgments or case law of any court.
- The law of the 16 Länder, and EU law (see `EU_LAWS_2611`).
- Earlier versions of a law.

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

- Only the current wording; earlier versions are not included.
- It is a snapshot: the law changes after the date above.
- It is not the official text and not legal advice. Check the official publication before
  relying on a provision.

## Details

Every German federal law and ordinance in force, in German, as the Federal Ministry of
Justice and juris publish them on [Gesetze im Internet](https://www.gesetze-im-internet.de),
one XML per law. The data is split into retrieval-ready chunks. Each chunk carries its
citation as German practice writes it, the law it belongs to, its location in that law and
a link to the exact file it was read from, plus the Federal Law Gazette and other laws it
cites.

- **126,041 chunks** from **6,146 laws and ordinances** with text (6,150 in the publisher's
  index; 4 state no text: two notices and two amending laws now merged into the law they
  amended).
- By unit: 119,128 provision chunks (`§`, `Art`, `Anlage`, `Eingangsformel` …), 6,128 chunks
  of a law's own text (its footnotes and notes), and 785 chunks of text an outline heading
  holds itself. 13,240 chunks are tables.
- **One chunk per unit.** A provision is split only when it is longer than 4,096 tokens,
  counted in the embedder's own tokenizer (Qwen3). Every corpus in this family is built to
  the same standard (Ravel `docs/pipeline/STANDARD.md`).
- Every chunk has a citation (`identifier`, e.g. `§ 7 BGB`, `Art 229 § 6 BGBEG`).
- Fetched on 2026-11-22: the publisher replaces a law's file in place, so the snapshot is
  the day it was read.

**Not the official text.** The official text of a German federal law is the one promulgated
in the Bundesgesetzblatt. Use it where a citation must hold.

## Columns

| column | example | meaning |
|---|---|---|
| `identifier` | `§ 7 BGB` · `Art 3 GG` · `Art 229 § 6 BGBEG` · `Art 2 BGBEG` · `Anlage 2 ÄApprO 2002` · `Eingangsformel ÄApprO 2002` · `BGB` | the citation of the provision the chunk is from; the law's abbreviation alone for its own text and for a provision the law prints without a number (`(XXXX)`) |
| `body` | `(1) Wer sich an einem Orte ständig niederlässt, begründet an diesem Orte seinen Wohnsitz. ...` | the text, verbatim from the XML, with the provision's footnotes |
| `part_n`, `part_of` | `1`, `3` | a provision longer than 4,096 tokens is split on paragraph boundaries, a long table by rows; 3,131 chunks are one part of several |
| `heading_path` | `Bürgerliches Gesetzbuch › Buch 1 Allgemeiner Teil › Abschnitt 1 Personen › Titel 1 Natürliche Personen, Verbraucher, Unternehmer › § 7 Wohnsitz; Begründung und Aufhebung` | full location, joined by ` › ` |
| `regulation_number` | `BGB` | the law's abbreviation, the official one where it has one |
| `about` | `Bürgerliches Gesetzbuch` | the law's full title |
| `chapter` | `Buch 1 Allgemeiner Teil` | the outermost outline heading the chunk is in (62.2%) |
| `article` | `§ 7` | the provision's number (94.5%) |
| `locator_section` | `§ 7 Wohnsitz; Begründung und Aufhebung` | the chunk's own heading |
| `year` | `1896` | the year the law was signed (`Ausfertigungsdatum`), ✗ the year it came into force |
| `source_url` | `http://www.gesetze-im-internet.de/bgb/xml.zip#BJNR001950896.xml` | the archive the text was read from and the file in it, as the publisher's index prints it |
| `source_sha256` | | SHA-256 of the XML file |
| `source_title` | `BJNR001950896` | the file |
| `attrs` | `{"unit": "article"}` or `{"unit": "article", "kind": "table", "table_id": "t0000"}` | JSON; tables are their own chunks, rendered as Markdown |
| `id`, `doc_id`, `seq`, `block_ids`, `token_count` | | deterministic chunk id, source hash, order and blocks within the law, token count (Qwen3's tokenizer) |
| `chunker`, `chunker_version`, `config_hash`, `profile` | `markup`, `1.2`, ..., `de_gii@1.0` | how it was built |
| `embedding` | 1,024 x float16 | the chunk's dense vector, unit length (see Embeddings) |
| `regulation_type`, `effective_date`, `enacting_body`, `locator_page` | | empty: the XML states none of them |

### Provisions inside an article

Some laws, the introductory acts above all (EGBGB, EGInsO, EGAO), number their `§§` from 1
again inside every article. Such a provision is cited within its article, `Art 229 § 6
BGBEG`, so the `§` alone never names two provisions. An article whose text the law prints
under its heading, with no `§`, is cited as the article, `Art 2 BGBEG`.

A provision the law marks `(weggefallen)` with no text is repealed and is not included.

### Signals

Read from each chunk's own text by rules declared in the profile. Lists are distinct, in
order of first appearance; an empty list means none was found.

| column | type | example | share of chunks |
|---|---|---|---|
| `gazette_references` | list | `["BGBl. I S. 2402"]`, `["BGBl. 1991 II S. 1007"]`: Federal Law Gazette citations | 8.7% |
| `law_references` | list | `["§ 77 Absatz 3 SGB IX", "§ 145 Absatz 1 Satz 3 SGB IX"]`: provisions of a law cited by its abbreviation | 2.3% |

`sources/manifest.jsonl` lists every file used (path, URL, bytes, SHA-256), and
`sources/current.txt` is the snapshot list.

## Not included

- The tables of contents (`Inhaltsübersicht`), which repeat the headings.
- Images, which have no text.
- Earlier versions: the publisher keeps only the current one.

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
| pooling | last token, left padding, L2-normalised; max length 8,192 tokens (3 texts were longer and are embedded cut to it) |
| documents | embedded bare, no instruction |
| queries | prefix `Instruct: Given a legal or regulatory question, retrieve passages that answer it\nQuery: ` (the model card's format) |
| precision | float16 |
| served by | vLLM, checked against the `transformers` reference before the run (min cosine 0.99999) |

The vectors are unit length, so cosine similarity is a dot product. They are in the same
space as `Azzindani/CA_LAWS_2611`, `Azzindani/US_CFR_2611`, `Azzindani/JP_LAWS_2611` and
`Azzindani/EU_LAWS_2611`, so one index can hold all five.
Five random rows, re-embedded through vLLM from the template above, reproduce their stored
vector at cosine 1.00000 (rebuilt 2026-11-29).

## Technical details

| | |
|---|---|
| build | Ravel bundle `7fda896af0de`, manifest SHA-256 `576bc48bf2530049…`, source manifest `4f62327ea1d916e0…`; chunker `markup 1.2`, profile `de_gii@1.0` |
| size | 126,041 chunks, 6,146 laws and ordinances, 53,038,291 tokens (Qwen3) |
| chunk length (Qwen3 tokens) | median 197 · p90 970 · p99 3,979 · max 21,907 |
| over the budget | 14 chunks are longer than 4,096 tokens: a single paragraph or table row with nowhere to split. 3 of them are longer than 8,192 |
| files | `data/train-*.parquet`, 2 shards; `embedding` is a fixed-size list of 1,024 float16 |
| sparse index | the build also fits BM25 (20,000 terms, k1 1.5, b 0.75, over 124,526 chunks) for hybrid search. It is not in this dataset |
| served | loaded into PostgreSQL with pgvector and served by [Vera](https://github.com/azzindani/Vera): 63 routing clusters. Its startup canary re-embeds a stored chunk and got cosine 1.00000 (2026-11-29) |
| spot check | through Vera, `Kündigungsfrist bei Arbeitsverhältnissen` returns `§ 621 BGB` first |

### Use

```python
from datasets import load_dataset
from sentence_transformers import SentenceTransformer
import numpy as np

ds = load_dataset("Azzindani/DE_LAWS_2611", split="train")
model = SentenceTransformer("Qwen/Qwen3-Embedding-0.6B")
q = model.encode(["Instruct: Given a legal or regulatory question, retrieve passages that answer it\n"
                  "Query: Kündigungsfrist bei Arbeitsverhältnissen"], normalize_embeddings=True)
E = np.asarray(ds["embedding"], dtype=np.float32)          # 126,041 x 1,024
for i in np.argsort(-(E @ q[0]))[:5]:
    print(ds[int(i)]["identifier"], "·", ds[int(i)]["source_url"])
```

Look up a provision by its citation, and read it in its place:

```python
from datasets import load_dataset

ds = load_dataset("Azzindani/DE_LAWS_2611", split="train")
hit = ds.filter(lambda x: x == "§ 7 BGB", input_columns="identifier")
for row in hit:
    print(row["heading_path"])
    print(row["body"])
```

## How it was built

Built with [Ravel](https://github.com/azzindani/Ravel):

```
ravel sources fetch de_gii                        # the publisher's index, one archive per law: 6,150
ravel build de_gii --no-fetch -w work/std --out work/std/bundles/de_gii --base-url http://localhost:8000/v1
                                                  # extract (6,146, 4 empty, 0 failed) · chunk (markup, de_gii@1.0,
                                                  # 4,096 Qwen3 tokens) · signals · sparse · verify-backend · embed · bundle
ravel publish de_gii -w work/std --repo Azzindani/DE_LAWS_2611   # this dataset: chunks, signals, vectors
```

There is no code specific to Germany. Every element name, the outline depth rule and the
provision rule are declared in YAML (`registry/dialects/de_gii@1.0.yaml`), and the citation
forms and signal patterns are in the profile (`registry/profiles/de_gii@1.0.yaml`). The method
is in Ravel's `docs/sources/SOURCE_DE_GII.md`.

## License

German laws and ordinances are official works and are not protected by copyright (§ 5
UrhG). Source: Bundesministerium der Justiz and juris GmbH, Gesetze im Internet
(gesetze-im-internet.de).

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
| [`DE_LAWS_2611`](https://huggingface.co/datasets/Azzindani/DE_LAWS_2611) | Germany: federal laws and ordinances in force (Gesetze im Internet) (this dataset) |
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
