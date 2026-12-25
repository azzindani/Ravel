---
license: other
license_name: nlod-2.0
license_link: https://data.norge.no/nlod/en/2.0
language:
  - "no"
  - nb
  - nn
pretty_name: Norwegian laws and central regulations in force (Lovdata, 2026-12-04)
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
  - norway
  - norwegian
  - rag
  - embeddings
configs:
  - config_name: default
    data_files:
      - split: train
        path: data/train-*.parquet
---

# Norwegian laws and central regulations in force (Lovdata), snapshot 2026-12-04

## At a glance

Every Norwegian law (lov) and central regulation (forskrift) in force, consolidated with its amendments.

| | |
|---|---|
| **kind of material** | Legislation and regulations. **No court decisions or case law** |
| **jurisdiction** | Norway, national |
| **language** | Norwegian |
| **as of** | 2026-12-04 |
| **size** | 116,807 passages from 5,924 texts (752 laws, 5,172 regulations) |
| **one row is** | one provision (§, artikkel), or one part of a long one, with its citation (`LOV-2005-05-20-28 § 22`), its place in the text, a link to the source file and its embedding |
| **official text?** | No. Norsk Lovtidend is |
| **licence** | Norwegian Licence for Open Government Data (NLOD) 2.0 |
| **source** | Stiftelsen Lovdata, public data API |

**What is not in it**

- Court decisions, judgments or case law of any court (Høyesterett and the other courts).
- Local regulations, and Norsk Lovtidend itself.
- Earlier wordings of a provision.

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

- Only the wording in force on the snapshot date; earlier wordings are not included.
- It is a snapshot: the law changes after the date above.
- It is not the official text and not legal advice. Check the official publication before
  relying on a provision.

## Details

Every Norwegian law in force and every central regulation in force, consolidated with its
amendments, in Norwegian, as Stiftelsen Lovdata publishes them through its keyless
[public data API](https://api.lovdata.no/) (`gjeldende-lover` and
`gjeldende-sentrale-forskrifter`). The data is split into retrieval-ready chunks. Each chunk
carries its citation, the text it belongs to, its location in that text and the URL it was
read from, plus the laws, regulations, EEA acts and provisions it cites.

- **116,807 chunks** from **5,924 texts**: 752 laws (`lov`) and 5,172 regulations
  (`forskrift`; the regulations archive also holds delegations, instructions and Storting
  resolutions).
- By unit: 96,972 provision chunks (`§ 22`, `Artikkel 6`), 18,352 chunks of text a part,
  chapter or annex holds itself, and 1,483 chunks of a text's own text outside these.
- **One chunk per provision.** A provision is split only when it is longer than 4,096
  tokens, counted in the embedder's own tokenizer (Qwen3); 1,552 chunks are one part of
  several. Every corpus in this family is built to the same standard (Ravel
  `docs/pipeline/STANDARD.md`).
- Every chunk has a citation (`identifier`, e.g. `LOV-2005-05-20-28 § 22`), by Lovdata's
  own id of the text: unique where short titles are not.
- The text is the wording in force on 2026-12-04. Wording Lovdata prints as not yet in
  force (`§ 6 skal lyde:`) is left out; a repealed provision is kept only where it prints
  its repeal note (`Opphevet ved lov 25 juni 1965 nr. 1.`).

**Not the official text.** The official publication is Norsk Lovtidend.

## Columns

| column | example | meaning |
|---|---|---|
| `identifier` | `LOV-2005-05-20-28 § 22` · `FOR-2010-02-17-187 RÅDSFORORDNING (EF) nr. 1924/2006 Artikkel 1` · `LOV-1999-05-21-30 emkn Protokoll nr. 4 Art 2` | the citation of the provision or section the chunk is from. An EEA act or a protocol printed in full is cited within it, since its articles number from 1 again |
| `body` | `Forsett foreligger når noen begår en handling som dekker gjerningsbeskrivelsen i et straffebud ...` | the text, verbatim from the XHTML; a list item opens with its letter (`a. med hensikt,`), the amendment note and footnotes follow |
| `part_n`, `part_of` | `1`, `3` | a provision longer than 4,096 tokens is split on paragraph boundaries; 1,552 chunks are one part of several |
| `heading_path` | `Lov om straff (straffeloven) › Første del. Alminnelige bestemmelser › Kapittel 3. Grunnvilkår for straffansvar › § 22. Forsett` | full location, joined by ` › ` |
| `regulation_type` | `lov`, `forskrift` | from Lovdata's `refid` |
| `regulation_number` | `LOV-2005-05-20-28`, `FOR-2016-04-15-370` | Lovdata's id of the text (100%) |
| `about` | `Lov om straff (straffeloven)` | the title (100%) |
| `year` | `2005` | of the id: the day it was given, ✗ the day it came into force |
| `effective_date` | `2015-10-01` | the first date the text states it came into force (97.6%); a text in force in stages states several |
| `enacting_body` | `Justis- og beredskapsdepartementet` | the ministry that administers it (100%) |
| `chapter` | `Første del. Alminnelige bestemmelser` | the outermost part or chapter the chunk is in, where the text has one (82.0%) |
| `article` | `§ 22` | the provision (83.0%) |
| `locator_section` | `§ 22. Forsett` | the chunk's own heading |
| `source_url` | `https://api.lovdata.no/v1/publicData/get/gjeldende-lover.tar.bz2#nl/nl-20050520-028.xml` | the archive the text was read from, and the file in it |
| `source_sha256` | | SHA-256 of the XHTML file |
| `source_title` | `nl-20050520-028` | the file |
| `attrs` | `{"unit": "article"}` | JSON: `law`, `article`, `division1`-`division7` (parts, chapters, annexes, nested up to seven deep) |
| `id`, `doc_id`, `seq`, `block_ids`, `token_count` | | deterministic chunk id, source hash, order and blocks within the text, token count (Qwen3's tokenizer) |
| `chunker`, `chunker_version`, `config_hash`, `profile` | `markup`, `1.2`, ..., `no_lovdata@1.0` | how it was built |
| `locator_page` | | empty: not read from this source |
| `embedding` | 1,024 x float16 | the chunk's dense vector, unit length (see Embeddings) |

### Signals

Read from each chunk's own text by a rule declared in the profile. A list is distinct, in
order of first appearance; an empty list means none was found.

| column | type | example | share of chunks |
|---|---|---|---|
| `law_references` | list | `["lov 16. juni 2023 nr. 40"]`: laws cited by date and number | 15.0% |
| `regulation_references` | list | `["forskrift 16. juni 2023 nr. 898"]`: regulations cited the same way | 35.3% |
| `eu_references` | list | `["dir 2005/36"]`, `["forordning 2016/679"]`: EU and EEA acts | 5.6% |
| `article_references` | list | `["§ 22"]`: provisions cited by number | 34.9% |
| `amendments` | text | `Endret ved lover 17 juni 2005 nr. 90 (ikr. 1 jan 2008 ...)`: the provision's amendment history as Lovdata prints it | 39.3% |

`sources/manifest.jsonl` lists every file used (path, URL, bytes, SHA-256), and
`sources/current.txt` is the snapshot list.

## Not included

- Norsk Lovtidend (the gazette as published, every amending act included): it would repeat
  the consolidated text.
- Local regulations, and earlier wordings of a provision.
- Images (111 texts hold one or more; they have no text).

## Embeddings

Every chunk carries its embedding (added 2026-12-05, same rows and ids). `embedding` is the
vector of exactly this text:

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
`US_FR_2611`, `ID_REG_RAG_2611`), so one index can hold them all.

## Technical details

| | |
|---|---|
| build | Ravel bundle `08750b3bd201`, manifest SHA-256 `886d2e86cd8d4336…`, source manifest `7129c24d4a7377d1…`, vectors `9c22970f5a9a`; chunker `markup 1.2`, profile `no_lovdata@1.0`, dialect `lovdata@1.0` |
| size | 116,807 chunks, 5,924 texts, 36,297,329 tokens (Qwen3) |
| chunk length (Qwen3 tokens) | median 174 · p90 609 · p99 3,772 · max 8,583 |
| over the budget | 4 chunks are longer than 4,096 tokens, 2 longer than 8,192: single paragraphs or table rows with nowhere to split |
| files | `data/train-*.parquet`, 2 shards; `embedding` is a fixed-size list of 1,024 float16 |
| sparse index | the build also fits BM25 (20,000 terms, k1 1.5, b 0.75, over 116,721 chunks) for hybrid search. It is not in this dataset |

### Use

Search by meaning with the stored vectors (only the question is embedded):

```python
from datasets import load_dataset
from sentence_transformers import SentenceTransformer
import numpy as np

ds = load_dataset("Azzindani/NO_LAWS_2612", split="train")
model = SentenceTransformer("Qwen/Qwen3-Embedding-0.6B")
q = model.encode(["Instruct: Given a legal or regulatory question, retrieve passages that answer it\n"
                  "Query: oppsigelse av arbeidsforhold"], normalize_embeddings=True)
E = np.asarray(ds["embedding"], dtype=np.float32)          # 116,807 x 1,024
for i in np.argsort(-(E @ q[0]))[:5]:
    print(ds[int(i)]["identifier"], "·", ds[int(i)]["source_url"])
```

Look up a provision by its citation, and read it in its place:

```python
from datasets import load_dataset

ds = load_dataset("Azzindani/NO_LAWS_2612", split="train")
hit = ds.filter(lambda x: x == "LOV-2005-05-20-28 § 22", input_columns="identifier")
for row in hit:
    print(row["heading_path"])
    print(row["body"])
```

## How it was built

Built with [Ravel](https://github.com/azzindani/Ravel):

```
ravel sources fetch no_lovdata  # the API's list, then the two archives: 27.4 MB, 5,927 texts
ravel build no_lovdata --no-fetch -w work/std --out work/std/bundles/no_lovdata --base-url http://localhost:8000/v1 --queue
                                # extract (5,924, 3 empty, 0 failed) · chunk (markup, no_lovdata@1.0, 4,096 Qwen3 tokens)
                                # · signals · sparse · verify-backend, then queued
ravel queue run -w work/std --follow   # embed (vLLM) · bundle, one corpus at a time
ravel publish no_lovdata -w work/std --repo Azzindani/NO_LAWS_2612   # this dataset
```

There is no code specific to Norway. Every element name, heading rule and number pattern is
declared in YAML (`registry/dialects/lovdata@1.0.yaml`), and the citation forms and the
signal patterns are in the profile (`registry/profiles/no_lovdata@1.0.yaml`). The method is
in Ravel's `docs/sources/SOURCE_NO_LOVDATA.md`.

Contains data under the Norwegian licence for Open Government data (NLOD) 2.0, made
available by Stiftelsen Lovdata.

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
| [`NO_LAWS_2612`](https://huggingface.co/datasets/Azzindani/NO_LAWS_2612) | Norway: laws and central regulations in force (Lovdata) (this dataset) |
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
