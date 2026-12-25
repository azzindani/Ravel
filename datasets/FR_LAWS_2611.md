---
license: other
license_name: licence-ouverte-2.0
license_link: https://www.etalab.gouv.fr/licence-ouverte-open-licence/
language:
  - fr
pretty_name: French consolidated codes, laws and decrees in force (DILA LEGI, dump of 2026-11-08)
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

# French codes, laws and decrees in force (DILA LEGI), dump of 2026-11-08

## At a glance

France's codes (Code civil, Code du travail, Code pénal …) and every uncodified law, ordinance, decree and arrêté in force, consolidated with their amendments.

| | |
|---|---|
| **kind of material** | Legislation and regulations. **No court decisions or case law** |
| **jurisdiction** | France, national |
| **language** | French |
| **as of** | 2026-11-08 (DILA's LEGI dump of that day) |
| **size** | 787,485 passages from 121,463 texts (78 codes, 2,751 lois, 1,334 ordonnances, 45,859 décrets, 71,204 arrêtés …) |
| **one row is** | one article, or one part of a long one, with its citation (`Code civil, art. 1240`), its place in the text, a link to the source file and its embedding |
| **official text?** | No. Légifrance and the Journal officiel are |
| **licence** | Licence Ouverte / Open Licence 2.0 (Etalab) |
| **source** | DILA, LEGI open data (the consolidated law behind Légifrance) |

**What is not in it**

- Court decisions, judgments or case law of any court (Cour de cassation, Conseil d'État, Conseil constitutionnel).
- Collective agreements (conventions collectives): see [`FR_AGREEMENTS_2611`](https://huggingface.co/datasets/Azzindani/FR_AGREEMENTS_2611). Journal officiel issues.
- Texts no longer in force, and earlier versions of an article.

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

Every French code and every uncodified law, ordinance, decree and order **in force**, in
French, as DILA publishes them in LEGI, the consolidated legislation behind Légifrance. Only
the version of each article in force is read. The data is split into retrieval-ready
chunks. Each chunk carries its citation, the text it belongs to, its location in that text
and a link to the exact file it was read from, plus the articles, laws and EU acts it cites.

- **787,485 chunks** from **121,463 texts**: 71,204 arrêtés, 45,859 décrets, 2,751 lois,
  1,334 ordonnances, 80 lois organiques, 78 codes and 157 others (the Constitution,
  délibérations, décisions, avis …).
- By unit: 752,551 article chunks, 34,279 chunks of text a section holds outside any
  numbered article (annexes above all), and 655 chunks of a text's own text. 61,026 chunks
  are tables.
- **One chunk per unit.** An article is split only when it is longer than 4,096 tokens,
  counted in the embedder's own tokenizer (Qwen3); 13,699 chunks are one part of several.
  Every corpus in this family is built to the same standard (Ravel
  `docs/pipeline/STANDARD.md`).
- Every chunk has a citation (`identifier`, e.g. `Code civil, art. 1240`).
- The snapshot is DILA's full dump `Freemium_legi_global_20261108-140000`: the texts it
  files as in force, 122,944, of which 1,421 hold no article in force and 60 could not be
  read (below).

**Rebuilt 2026-11-29 to the standard; embeddings added 2026-12-05.** This version replaces
the earlier 1,024-token build (841,034 chunks). It has the text, citations, signals and each
chunk's embedding.

**Not the official text.** Légifrance is the official reading of consolidated French law,
and the Journal officiel its official publication. Use them where a citation must hold.

## Columns

| column | example | meaning |
|---|---|---|
| `identifier` | `Code civil, art. 1240` · `Code de commerce, art. L233-3` · `Constitution du 4 octobre 1958, art. 1` · `Arrêté du 25 avril 1990, art. 1` · `Décret n°95-1077 du 28 septembre 1995, Annexe` · `Arrêté du 23 février 2006` | the citation of the article the chunk is from; a section's chunk cites the sections over it; a text's own text cites the text |
| `body` | `Tout fait quelconque de l'homme, qui cause à autrui un dommage, oblige celui par la faute duquel il est arrivé à le réparer.` | the text, verbatim from the XML, with the article's `Nota` |
| `part_n`, `part_of` | `1`, `3` | an article longer than 4,096 tokens is split on paragraph boundaries, a long table by rows; 13,699 chunks are one part of several |
| `heading_path` | `Code civil › Livre III : Des différentes manières dont on acquiert la propriété › Titre III : Des sources d'obligations › Sous-titre II : La responsabilité extracontractuelle › Chapitre Ier : La responsabilité extracontractuelle en général › 1240` | full location, joined by ` › ` |
| `regulation_type` | `CODE`, `LOI`, `DECRET`, `ORDONNANCE`, `ARRETE`, `LOI_ORGANIQUE`, `CONSTITUTION` … | the text's nature as the XML states it |
| `regulation_number` | `LEGITEXT000006070721` | the text's LEGI id, what Légifrance names it by; a law's own number is in its title |
| `about` | `Code civil` | the text's title as cited |
| `chapter` | `Livre III : Des différentes manières dont on acquiert la propriété` | the outermost section the chunk is in (52.9%) |
| `article` | `1240` | the article's number (95.6%) |
| `locator_section` | `1240` | the chunk's own heading |
| `year`, `effective_date` | `2026`, `2026-07-29` | the text's last modification (`DERNIERE_MODIFICATION`), ✗ the day it was signed, which is in its title |
| `source_url` | `https://echanges.dila.gouv.fr/OPENDATA/LEGI/Freemium_legi_global_20261108-140000.tar.gz#legi/global/code_et_TNC_en_vigueur/code_en_vigueur/LEGI/TEXT/00/00/06/07/07/LEGITEXT000006070721/texte/struct/LEGITEXT000006070721.xml` | the dump the text was read from and its table of contents in it |
| `source_sha256` | | SHA-256 of the text as read: its table of contents and every file it links, each by path and digest |
| `source_title` | `LEGITEXT000006070721` | the text's file |
| `attrs` | `{"unit": "article"}` or `{"unit": "section1", "kind": "table", "table_id": "t0000"}` | JSON; `unit` is `article`, `section1` .. `section8` or `text`; tables are their own chunks, rendered as Markdown |
| `id`, `doc_id`, `seq`, `block_ids`, `token_count` | | deterministic chunk id, source hash, order and blocks within the text, token count (Qwen3's tokenizer) |
| `chunker`, `chunker_version`, `config_hash`, `profile` | `markup`, `1.2`, ..., `fr_legi@1.0` | how it was built |
| `enacting_body`, `locator_page` | | empty: not read from this source |
| `embedding` | 1,024 x float16 | the chunk's dense vector, unit length (see Embeddings) |

### How a text is read

A LEGI text is a folder of files: its table of contents links its sections and every
version of every article, each with its state. Only the sections and article versions
marked in force (`VIGUEUR`) are read. An annex, or an article without a number, is cited
by the sections over it (`…, Annexe, Section II`), so it never cites as the whole text.

### Signals

Read from each chunk's own text by rules declared in the profile. Lists are distinct, in
order of first appearance; an empty list means none was found.

| column | type | example | share of chunks |
|---|---|---|---|
| `article_references` | list | `["L138-1"]`, `["L3113-1"]`: articles cited by number (`article L. 233-3` becomes `L233-3`) | 20.7% |
| `law_references` | list | `["Loi n° 83-663"]`, `["Décret n° 2003-1014"]`: laws, ordinances and decrees cited by number | 11.2% |
| `eu_references` | list | `["règlement 458/2011"]`: EU regulations, directives and decisions cited by number | 1.4% |
| `nota` | text | the `Nota` under the chunk's citation: `Loi n° 2003-706 du 1er août 2003 article 46 V 1° et 2° : …` | 12.9% |

`sources/manifest.jsonl` lists every file used (path, URL, bytes, SHA-256), and
`sources/current.txt` is the snapshot list.

## Not included

- Texts the dump files as not in force (`code_et_TNC_non_vigueur`), and every version of an
  article that is not the one in force.
- The daily increments published after the dump.
- Visas and signatories, and images, which have no text.
- 60 texts in force whose every article in force the dump files under the repealed tree:
  0.05% of the texts.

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
| pooling | last token, left padding, L2-normalised; max length 8,192 tokens (7 chunks are longer and are embedded cut to it) |
| documents | embedded bare, no instruction |
| queries | prefix `Instruct: Given a legal or regulatory question, retrieve passages that answer it\nQuery: ` (the model card's format) |
| precision | float16 |
| served by | vLLM, checked against the `transformers` reference (float32, on the CPU) on 64 of this build's chunks and 3 queries before the run: min cosine 1.00000 |

The vectors are unit length, so cosine similarity is a dot product. They are in the same
space as `Azzindani/CA_LAWS_2611`, `Azzindani/US_CFR_2611`, `Azzindani/JP_LAWS_2611`,
`Azzindani/DE_LAWS_2611`, `Azzindani/EU_LAWS_2611`, `Azzindani/US_FR_2611` and
`Azzindani/ID_REG_RAG_2611`, so one index can hold them all.

## Technical details

| | |
|---|---|
| build | extraction `b2639aa222c0`; Ravel bundle `e4b7936ef1bd`, manifest SHA-256 `70db20008b27f0ac…`, source manifest `700e3e75f5ed693b…`, vectors `9e34ba9b089f`; chunker `markup 1.2`, profile `fr_legi@1.0`, dialect `legi@1.0` |
| size | 787,485 chunks, 121,463 texts, 209,419,170 tokens (Qwen3) |
| chunk length (Qwen3 tokens) | median 115 · p90 503 · p99 3,936 · max 27,392 |
| over the budget | 38 chunks are longer than 4,096 tokens: a single paragraph or table row with nowhere to split. 7 of them are longer than 8,192 |
| files | `data/train-*.parquet`, 9 shards; `embedding` is a fixed-size list of 1,024 float16 |
| sparse index | the build also fits BM25 (20,000 terms, k1 1.5, b 0.75, over 787,164 chunks) for hybrid search. It is not in this dataset |

### Use

Search by meaning with the stored vectors (only the question is embedded):

```python
from datasets import load_dataset
from sentence_transformers import SentenceTransformer
import numpy as np

ds = load_dataset("Azzindani/FR_LAWS_2611", split="train")
model = SentenceTransformer("Qwen/Qwen3-Embedding-0.6B")
q = model.encode(["Instruct: Given a legal or regulatory question, retrieve passages that answer it\n"
                  "Query: responsabilité civile pour faute"], normalize_embeddings=True)
E = np.asarray(ds["embedding"], dtype=np.float32)          # 787,485 x 1,024
for i in np.argsort(-(E @ q[0]))[:5]:
    print(ds[int(i)]["identifier"], "·", ds[int(i)]["source_url"])
```

Look up a provision by its citation, and read it in its place:

```python
from datasets import load_dataset

ds = load_dataset("Azzindani/FR_LAWS_2611", split="train")
hit = ds.filter(lambda x: x == "Code civil, art. 1240", input_columns="identifier")
for row in hit:
    print(row["heading_path"])
    print(row["body"])
```

## How it was built

Built with [Ravel](https://github.com/azzindani/Ravel):

```
ravel sources fetch fr_legi                        # the newest full dump: 122,944 texts in force
ravel build fr_legi --no-fetch -w work/std --out work/std/bundles/fr_legi \
      --base-url http://localhost:8000/v1 --queue   # extract (121,463, 1,421 empty, 60 unread) · chunk
                                                    # (markup, fr_legi@1.0, 4,096 Qwen3 tokens) · signals
                                                    # · sparse · verify-backend, then queued
ravel queue run -w work/std --follow               # embed (vLLM) · bundle, one corpus at a time
ravel publish fr_legi -w work/std --repo Azzindani/FR_LAWS_2611   # this dataset
```

There is no code specific to France. The links between a text's files, every element
name and the state that marks a version in force are declared in YAML
(`registry/dialects/legi@1.0.yaml`), and the citation forms and signal patterns are in the
profile (`registry/profiles/fr_legi@1.0.yaml`). The method is in Ravel's
`docs/sources/SOURCE_FR_LEGI.md`.

## License

Licence Ouverte / Open Licence 2.0 (Etalab). Source: DILA (Direction de l'information
légale et administrative), LEGI open data (echanges.dila.gouv.fr/OPENDATA/LEGI), dump
`Freemium_legi_global_20261108-140000`.

## Other datasets in this family

Built the same way by [Ravel](https://github.com/azzindani/Ravel), with the same core columns
and the same embedding model, so they can be loaded side by side or into one index. All
are legislation, regulations or collective agreements; none holds court decisions.

| dataset | what it holds |
|---|---|
| [`ID_REG_RAG_2611`](https://huggingface.co/datasets/Azzindani/ID_REG_RAG_2611) | Indonesia: national and regional regulations (Undang-Undang, PP, Perpres, Perda, Perbup …) |
| [`FR_LAWS_2611`](https://huggingface.co/datasets/Azzindani/FR_LAWS_2611) | France: codes, laws, decrees and arrêtés in force (Légifrance / LEGI) (this dataset) |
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
| [`FR_CASELAW_2611`](https://huggingface.co/datasets/Azzindani/FR_CASELAW_2611) | France: court decisions, Conseil d'État, Cour de cassation, courts of appeal, Conseil constitutionnel (DILA) |
| [`EU_CASELAW_2612`](https://huggingface.co/datasets/Azzindani/EU_CASELAW_2612) | European Union: judgments of the Court of Justice and the General Court, in English (Cellar) |
| [`FR_CNIL_2611`](https://huggingface.co/datasets/Azzindani/FR_CNIL_2611) | France: decisions of the data-protection authority, CNIL (DILA) |
| [`FI_LAWS_2612`](https://huggingface.co/datasets/Azzindani/FI_LAWS_2612) | Finland: statutes never amended, in Finnish (Finlex); a partial set, replaced by FI_STATUTES_2612 |
| [`FI_STATUTES_2612`](https://huggingface.co/datasets/Azzindani/FI_STATUTES_2612) | Finland: every statute in force with a consolidated text, in Finnish (Finlex) |
