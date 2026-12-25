---
license: other
license_name: commission-decision-2011-833-eu
language:
  - en
pretty_name: EU legal acts in force, in English (EUR-Lex / Cellar, 2026-11-28)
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
  - european-union
  - eur-lex
  - english
  - rag
  - embeddings
configs:
  - config_name: default
    data_files:
      - split: train
        path: data/train-*.parquet
---

# EU legal acts in force (EUR-Lex), snapshot 2026-11-28

## At a glance

The European Union's legal acts in force: regulations (the GDPR among them), directives, decisions, recommendations and the rest, each at its newest consolidation.

| | |
|---|---|
| **kind of material** | Legislation (EU secondary law). **No court decisions or case law** |
| **jurisdiction** | European Union |
| **language** | English |
| **as of** | 2026-11-28 |
| **size** | 290,367 passages from 23,289 acts (11,404 regulations, 974 directives, 10,063 decisions …) |
| **one row is** | one article or annex of an act, or one part of a long one, with its citation (`Regulation (EU) 2016/679, Article 6`), its place in the text, a link to the source file and its embedding |
| **official text?** | No. Only the Official Journal of the EU is authentic |
| **licence** | Reuse authorised by Commission Decision 2011/833/EU, with the source acknowledged |
| **source** | Publications Office of the EU, Cellar / EUR-Lex |

**What is not in it**

- Court decisions, judgments or case law of any court (the Court of Justice and the General Court).
- The member states' own law, including the law transposing directives.
- 17,973 acts in force that have no English XML (only HTML or PDF), and corrigenda.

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

- Only the newest consolidation of each act; earlier versions are not included.
- It is a snapshot: the law changes after the date above.
- It is not the official text and not legal advice. Check the official publication before
  relying on a provision.

## Details

The European Union's secondary law in force: regulations, directives, decisions and the
rest of CELEX sector 3, in English. The text is the Formex 4 XML that the Publications
Office keeps in its Cellar, the store behind [EUR-Lex](https://eur-lex.europa.eu). Each act
is read as its newest consolidation where the Publications Office made one, and as adopted
otherwise. The data is split into retrieval-ready chunks. Each chunk carries its citation as
the Official Journal writes it, the act it belongs to, its location in that act and a link
to the exact file it was read from, plus the acts it cites.

- **290,367 chunks** from **23,289 acts**: 11,404 Regulations, 10,063 Decisions, 974
  Directives, 330 Recommendations, 94 Guidelines and the rest (Opinions, Treaties, Joint
  Actions, Agreements, Common Positions, Rules of Procedure …).
- By unit: 130,267 article chunks, 91,882 annex chunks, 51,355 chunks of an act's own text
  (title, preamble, recitals, final provisions), 6,590 appendix chunks, 4,388 articles of an
  annex, 3,457 articles of an agreement the act concludes, and 2,428 more of attached texts.
  78,746 chunks are tables.
- **One chunk per unit.** A unit is split only when it is longer than 4,096 tokens, counted
  in the embedder's own tokenizer (Qwen3). Every corpus in this family is built to the same
  standard (Ravel `docs/pipeline/STANDARD.md`).
- 99.4% of chunks have a citation (`identifier`, e.g. `Regulation (EU) 2016/679, Article 6`).
  The other 0.6% come from 87 acts whose descriptor states no number.
- Fetched on 2026-11-28 through the Cellar's public SPARQL endpoint. No account is needed.

**Not the official text.** Only the Official Journal of the European Union is authentic.
Use it where a citation must hold.

## Columns

| column | example | meaning |
|---|---|---|
| `identifier` | `Regulation (EU) 2016/679, Article 6` · `Decision 2004/527/EC, Annex` · `Regulation (EU) 2020/1783, Annex I` · `Recommendation 2014/897/EU` | the citation of the unit the chunk is from; the act alone for its own text |
| `body` | `1. Processing shall be lawful only if and to the extent that at least one of the following applies: (a) the data subject has given consent ...` | the text, verbatim from the Formex, footnotes read in place |
| `part_n`, `part_of` | `1`, `3` | a unit longer than 4,096 tokens is split on paragraph boundaries, a long table by rows; 31,926 chunks are one part of several |
| `heading_path` | `Regulation (EU) 2016/679 of the European Parliament and of the Council of 27 April 2016 ... › CHAPTER II Principles › Article 6 Lawfulness of processing` | full location, joined by ` › ` |
| `regulation_type` | `Regulation` | the first kind of act the title names (100%) |
| `regulation_number` | `(EU) 2016/679` | the act's number as its title prints it (99.4%) |
| `about` | `Regulation (EU) 2016/679 of the European Parliament and of the Council of 27 April 2016 on the protection of natural persons ...` | the act's full title |
| `chapter` | `CHAPTER II Principles` | the outermost division the chunk is in (18.5%: most acts have no chapters) |
| `article` | `Article 6` | the article's number (81.8%) |
| `locator_section` | `Article 6 Lawfulness of processing` | the chunk's own heading |
| `year` | `2016` | the year of the act (99.9%) |
| `effective_date` | | the date the descriptor states for the act (99.9%) |
| `source_url` | `http://publications.europa.eu/resource/cellar/5f2552c2-…/zip#CL2016R0679EN0000020.0001.doc.xml` | the Cellar package the text was read from and the file in it |
| `source_sha256` | | SHA-256 of that file |
| `source_title` | `CL2016R0679EN0000020.0001.doc` | the file: `CL…` is a consolidation, `L_…` the act as published |
| `attrs` | `{"unit": "article"}` or `{"unit": "annex", "kind": "table", "table_id": "t0000"}` | JSON; tables are their own chunks, rendered as Markdown |
| `id`, `doc_id`, `seq`, `block_ids`, `token_count` | | deterministic chunk id, source hash, order and blocks within the act, token count (Qwen3's tokenizer) |
| `chunker`, `chunker_version`, `config_hash`, `profile` | `markup`, `1.2`, ..., `eu_lex@1.0` | how it was built |
| `embedding` | 1,024 x float16 | the chunk's dense vector, unit length (see Embeddings) |
| `enacting_body`, `locator_page` | | empty: the XML states neither |

### Units

An act is read from its package descriptor (`.doc.xml`), which names the act's file and
each annex's in reading order. That way the act and its annexes are one document, and an
annex is cited as part of its act. Read alone, an annex file names no act.

- `article` is an article of the act; `annex` and `appendix` an annex and an annex inside it.
- `annex_article` is an article of an annex, numbered from 1 again, so it is never cited as
  the act's own article.
- `agreement` and `agreement_article` are an agreement the act concludes, and its articles.
- `attachment` and `attachment_article` are an attached resolution and its articles.
- `act` is the act's own text outside any article: title, preamble, recitals, final
  formula and signature.

### Signals

Read from each chunk's own text by rules declared in the profile. Lists are distinct, in
order of first appearance; an empty list means none was found.

| column | type | example | share of chunks |
|---|---|---|---|
| `regulation_references` | list | `["Decision (EU) 2019/848", "Regulation (EU) No 1308/2013"]`: acts cited in the forms the Official Journal prints | 30.2% |
| `defined_terms` | list | `["medium power transformer", "large power transformer"]`: terms the chunk defines (`'x' means ...`) | 2.9% |
| `paragraph_first`, `paragraph_last` | string | `(1)`, `(8)`: the first and last numbered paragraph in the chunk | 24.3% |

`sources/manifest.jsonl` lists every file used (path, URL, bytes, SHA-256), and
`sources/current.txt` is the snapshot list.

## Not included

- **17,973 acts in force that have no English Formex**, only XHTML or PDF. A later XHTML
  dialect would read them.
- Corrigenda, which correct an act's text rather than adding to it.
- 4 packages that would not read: 3 produced no text, and 1 holds an annex with no act
  around it.
- Images, which have no text.
- Earlier versions of an act: only the newest consolidation is read.

## Known issues

- `source_title` is the file name, not the act's name. The act's name is in `identifier`
  and `about`.
- Some chunks of an act's own text (preamble, recitals) have no article, so `article` is
  empty for them.
- Some chunks of very wide annex tables (pesticide residue limits above all) are mostly
  table borders, and their embeddings say little.
- One act, Regulation (EC) No 903/2009, carries the year 2099. The cause is not yet traced.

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
| pooling | last token, left padding, L2-normalised; max length 8,192 tokens (16 texts were longer and are embedded cut to it) |
| documents | embedded bare, no instruction |
| queries | prefix `Instruct: Given a legal or regulatory question, retrieve passages that answer it\nQuery: ` (the model card's format) |
| precision | float16 |
| served by | vLLM, checked against the `transformers` reference (float32, on the CPU) on 64 chunks and 3 queries before the run: min cosine 1.00000 |

The vectors are unit length, so cosine similarity is a dot product. They are in the same
space as `Azzindani/CA_LAWS_2611`, `Azzindani/US_CFR_2611`, `Azzindani/JP_LAWS_2611` and
`Azzindani/DE_LAWS_2611`, so one index can hold all five.

## Technical details

| | |
|---|---|
| build | Ravel bundle `1350d6d440c8`, manifest SHA-256 `37bb5e4373e5fc2b…`, source manifest `134c939cc75f444a…`; chunker `markup 1.2`, profile `eu_lex@1.0`, dialect `eu_formex@1.0` |
| size | 290,367 chunks, 23,289 acts, 197,109,089 tokens (Qwen3) |
| chunk length (Qwen3 tokens) | median 160 · p90 3,123 · p99 4,037 · max 13,018 |
| over the budget | 79 chunks are longer than 4,096 tokens: a single paragraph or table row with nowhere to split. 16 of them are longer than 8,192 |
| files | `data/train-*.parquet`, 7 shards; `embedding` is a fixed-size list of 1,024 float16 |
| sparse index | the build also fits BM25 (20,000 terms, k1 1.5, b 0.75, over 290,055 chunks) for hybrid search. It is not in this dataset |
| served | loaded into PostgreSQL with pgvector and served by [Vera](https://github.com/azzindani/Vera): 145 routing clusters. Its startup canary re-embeds a stored chunk and got cosine 1.00000 (2026-11-29) |
| spot check | through Vera, `conditions for lawful processing of personal data` ranks `Regulation (EU) 2016/679, Article 6` first; `CO2 emission standards for new passenger cars` puts `Regulation (EU) 2019/631, Article 1` in the top 2; `maximum residue levels of pesticides in food` returns Regulation (EC) No 396/2005, Annex II. Each takes under 100 ms. No labelled EU question set exists yet |

### Use

```python
from datasets import load_dataset
from sentence_transformers import SentenceTransformer
import numpy as np

ds = load_dataset("Azzindani/EU_LAWS_2611", split="train")
model = SentenceTransformer("Qwen/Qwen3-Embedding-0.6B")
q = model.encode(["Instruct: Given a legal or regulatory question, retrieve passages that answer it\n"
                  "Query: conditions for lawful processing of personal data"], normalize_embeddings=True)
E = np.asarray(ds["embedding"], dtype=np.float32)          # 290,367 x 1,024
top = np.argsort(-(E @ q[0]))[:5]
for i in top:
    print(ds[int(i)]["identifier"], "·", ds[int(i)]["source_url"])
```

Look up a provision by its citation, and read it in its place:

```python
from datasets import load_dataset

ds = load_dataset("Azzindani/EU_LAWS_2611", split="train")
hit = ds.filter(lambda x: x == "Regulation (EU) 2016/679, Article 6", input_columns="identifier")
for row in hit:
    print(row["heading_path"])
    print(row["body"])
```

## How it was built

Built with [Ravel](https://github.com/azzindani/Ravel):

```
ravel sources fetch eu_lex                       # Cellar SPARQL: 29,396 packages of acts in force
ravel build eu_lex --no-fetch -w work/std --out work/std/bundles/eu_lex \
      --base-url http://localhost:8000/v1 --queue # extract (23,289 acts, 4 set aside) · chunk (markup,
                                                  # eu_lex@1.0, 4,096 Qwen3 tokens) · signals · sparse
                                                  # · verify-backend, then queued
ravel queue run -w work/std --follow             # embed (vLLM) · bundle, one corpus at a time
ravel publish eu_lex -w work/std --repo Azzindani/EU_LAWS_2611   # this dataset
```

There is no code specific to the EU. Every Formex element, unit rule and table layout is
declared in YAML (`registry/dialects/eu_formex@1.0.yaml`). The citation forms, the act
kinds and the signal patterns are in the profile (`registry/profiles/eu_lex@1.0.yaml`). The
method is in Ravel's `docs/sources/SOURCE_EU_LEX.md`.

## License

Reuse of EU documents is authorised by Commission Decision 2011/833/EU, on condition that
the source is acknowledged. Source: Publications Office of the European Union, Cellar /
EUR-Lex (eur-lex.europa.eu). © European Union.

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
| [`EU_LAWS_2611`](https://huggingface.co/datasets/Azzindani/EU_LAWS_2611) | European Union: regulations, directives and decisions in force, in English (EUR-Lex) (this dataset) |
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
