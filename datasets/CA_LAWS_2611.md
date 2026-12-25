---
license: other
license_name: open-government-licence-canada
license_link: https://open.canada.ca/en/open-government-licence-canada
language:
  - en
pretty_name: Consolidated federal Acts and regulations of Canada (snapshot 2026-11-16)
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
  - canada
  - rag
  - embeddings
configs:
  - config_name: default
    data_files:
      - split: train
        path: data/train-*.parquet
---

# Consolidated federal Acts and regulations of Canada — snapshot 2026-11-16

## At a glance

Canada's consolidated federal Acts (the Criminal Code among them) and regulations, in English.

| | |
|---|---|
| **kind of material** | Legislation and regulations. **No court decisions or case law** |
| **jurisdiction** | Canada, federal level |
| **language** | English |
| **as of** | 2026-11-16 (most instruments current to 2025-07-24, each states its own date) |
| **size** | 154,094 passages from 5,874 instruments (973 Acts, 4,901 regulations) |
| **one row is** | one section or schedule, or one part of a long one, with its citation (`C-46, s. 718.2`), its place in the text, a link to the source file and its embedding |
| **official text?** | No. Use the Justice Laws Website or the Canada Gazette where a citation must hold |
| **licence** | Open Government Licence – Canada |
| **source** | Department of Justice Canada, laws-lois-xml |

**What is not in it**

- Court decisions, judgments or case law of any court.
- The French versions, and provincial and territorial law.
- The annual statutes and point-in-time versions.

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

- Only the current consolidation; point-in-time versions are not included.
- It is a snapshot: the law changes after the date above.
- It is not the official text and not legal advice. Check the official publication before
  relying on a provision.

## Details

Every consolidated federal **Act** and **regulation** of Canada in English, as the Department
of Justice publishes them in its
[`laws-lois-xml`](https://github.com/justicecanada/laws-lois-xml) repository (the data
behind [laws-lois.justice.gc.ca](https://laws-lois.justice.gc.ca)). The data is split into
retrieval-ready chunks. Each chunk carries its citation, the instrument it belongs to, its
location and a link to the exact source file at a fixed commit, plus structured signals:
the Acts a regulation is made under, the section's amendment history, the instrument's
recent amendments with dates, cited enactments, defined terms and the provisions it spans.

- **154,094 chunks** from **5,874 instruments**: 973 Acts and 4,901 regulations. By type, the
  chunks come from Acts (64,937), SOR regulations (78,934), SI orders (10,217) and 6
  directions typed `DATED`.
- **123,199 section chunks** and **7,383 schedule chunks**; 16,085 chunks are the text of a
  Part, Division or Subdivision heading itself.
- **One chunk per unit.** A section is split only when it is longer than 4,096 tokens,
  counted in the embedder's own tokenizer (Qwen3); 2,186 chunks are one part of several.
  Every corpus in this family is built to the same standard (Ravel
  `docs/pipeline/STANDARD.md`).
- Every chunk has a citation (`identifier`, e.g. `C-46, s. 718.2` or `SOR/2018-108, s. 5`).
- Read at commit `855cdfc65207a6906c414e09a77d7f93267c5356` (2026-11-16). Each instrument
  is current to the date in its own `effective_date`: 5,297 of them 2025-07-24.

**Not the official version.** Under the Legislation Revision and Consolidation Act, a
consolidation is official only as that Act provides. Use the Justice Laws Website or the
Canada Gazette where a citation must hold.

## Columns

| column | example | meaning |
|---|---|---|
| `identifier` | `SOR/2018-108, s. 5` · `C-46, s. 718.2` · `A-1, Schedule I` | the citation of the section or schedule the chunk is from; the instrument's alone for text outside both |
| `body` | `(1) For the purposes of subsection 10(1) of the Act, ...` | the text, verbatim from the XML; each provision opens with its label |
| `part_n`, `part_of` | `1`, `14` | a section longer than 4,096 tokens is split on provision boundaries; a long table by rows, with the header repeated |
| `heading_path` | `Safe Food for Canadians Regulations › PART 2 Trade › 5 Subsection 10(1) of Act` | full location, joined by ` › ` |
| `regulation_type` | `Act`, `SOR`, `SI`, `C.R.C.`, `DATED` | the instrument type as the XML states it; an Act states none and is `Act` |
| `regulation_number` | `SOR/2018-108`, `C-46`, `C.R.C., c. 870` | the instrument's Justice Laws number |
| `about` | `Safe Food for Canadians Regulations` | the short title, else the long title |
| `chapter` | `PART 2 Trade` | the Part the chunk is in |
| `article` | `5` | the section number, or the schedule's label |
| `locator_section` | `5 Subsection 10(1) of Act` | the chunk's own heading: the section number and marginal note |
| `year`, `effective_date` | `2025`, `2025-09-29` | the date the consolidation of this instrument is current to |
| `source_url` | `https://raw.githubusercontent.com/justicecanada/laws-lois-xml/855cdfc.../eng/regulations/SOR-2018-108.xml` | the exact file the text was read from, at the commit |
| `source_sha256` | | SHA-256 of that file |
| `source_title` | `SOR-2018-108` | the file |
| `attrs` | `{"unit": "section"}` or `{"unit": "schedule", "kind": "table", "table_id": "t0001"}` | JSON; tables are their own chunks, rendered as Markdown |
| `id`, `doc_id`, `seq`, `block_ids`, `token_count` | | deterministic chunk id, source hash, order and blocks within the instrument, token count (Qwen3's tokenizer) |
| `chunker`, `chunker_version`, `config_hash`, `profile` | `markup`, `1.2`, ..., `ca_laws@1.0` | how it was built |
| `embedding` | 1,024 x float16 | the chunk's dense vector, unit length (see Embeddings) |
| `enacting_body`, `locator_page` | | empty: the XML states neither |

### Signals

These are read from each chunk's own blocks by rules declared in the profile. Lists are
distinct, in order of first appearance. An empty list means none was found.

| column | type | example | share of chunks |
|---|---|---|---|
| `authority` | list | `["FOOD AND DRUGS ACT", "SAFE FOOD FOR CANADIANS ACT"]`: the Acts the regulation is made under, for every chunk of it | 58.4% (regulations only) |
| `amendments` | list | `["R.S., 1985, c. A-1, s. 4", "2006, c. 9, s. 143", "2019, c. 18, s. 39"]`: the section's historical note | 37.0% |
| `recent_amendments` | list | `["SOR/2025-192, 2025-09-19", "SOR/2024-244, 2024-12-18"]`: the instrument's recent amendments, with the dates they came into force | 55.4% |
| `recent_amendments_latest` | string | `2025-09-19`: the latest of those dates | 55.4% |
| `regulation_references` | list | `["SOR/2016-12", "C.R.C., c. 870"]` cited in the text | 28.3% |
| `statute_references` | list | `["R.S., 1985, c. A-1"]` cited in the text | 5.9% |
| `defined_terms` | list | `["barrier", "Canadian carrier"]`: `X means ...` where `X` is marked as a defined term in the XML | 2.9% |
| `paragraph_first`, `paragraph_last` | string | `(1)`, `(2)(a)(i)`: the provisions the chunk runs from and to (subsection, paragraph, subparagraph, clause) | 39.9% |

`sources/manifest.jsonl` lists every file used (path, URL, bytes, SHA-256), and
`sources/current.txt` is the snapshot list. Both can be checked against the repository at the
commit.

### Related provisions

After its body, an Act often prints provisions of *other* enactments: transitional rules,
and amendments not yet in force. Their sections carry the amending enactment's numbers (`5`
of 1995, c. 29, printed after section 49 of this Act). They are kept as text with
`attrs.kind` `related_provisions`, cited by the schedule or instrument they are printed in,
and never as a second section 5 of this Act. Text that an amendment inserts, or that a
provision is to be read as, is kept the same way (`amended_text`, `read_as_text`).

One section number is repeated by the law itself: N-16.62 enacts two sections `15.1`.

## Not included

- The French versions (`fra/` in the repository). They are the same instruments and will be
  a separate dataset.
- The annual statutes and the point-in-time versions.
- Images have no text and are not included. Their alternate text is included.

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

The vectors are unit length, so cosine similarity is a dot product. Five random rows,
re-embedded through vLLM from the template above, reproduce their stored vector at cosine
1.00000 (rebuilt 2026-11-29). They are in the same space as `Azzindani/US_CFR_2611`,
`Azzindani/JP_LAWS_2611`, `Azzindani/DE_LAWS_2611` and `Azzindani/EU_LAWS_2611`, so one
index can hold all five.

## Technical details

| | |
|---|---|
| build | Ravel bundle `871977314a1e`, manifest SHA-256 `a1cf8a04775d47e0…`, source manifest `fe96cbd9891893dd…`; chunker `markup 1.2`, profile `ca_laws@1.0` |
| size | 154,094 chunks, 5,874 Acts and regulations, 33,272,400 tokens (Qwen3) |
| chunk length (Qwen3 tokens) | median 79 · p90 436 · p99 3,824 · max 14,291 |
| over the budget | 4 chunks are longer than 4,096 tokens: a single paragraph or table row with nowhere to split. 1 of them is longer than 8,192 |
| files | `data/train-*.parquet`, 2 shards; `embedding` is a fixed-size list of 1,024 float16 |
| sparse index | the build also fits BM25 (20,000 terms, k1 1.5, b 0.75, over 153,999 chunks) for hybrid search. It is not in this dataset |
| served | loaded into PostgreSQL with pgvector and served by [Vera](https://github.com/azzindani/Vera): 77 routing clusters. Its startup canary re-embeds a stored chunk and got cosine 1.00000 (2026-11-29) |
| spot check | through Vera, `eligibility for employment insurance benefits` returns the Employment Insurance Act (`E-5.6`) first |

### Use

```python
from datasets import load_dataset
from sentence_transformers import SentenceTransformer
import numpy as np

ds = load_dataset("Azzindani/CA_LAWS_2611", split="train")
model = SentenceTransformer("Qwen/Qwen3-Embedding-0.6B")
q = model.encode(["Instruct: Given a legal or regulatory question, retrieve passages that answer it\n"
                  "Query: eligibility for employment insurance benefits"], normalize_embeddings=True)
E = np.asarray(ds["embedding"], dtype=np.float32)          # 154,094 x 1,024
for i in np.argsort(-(E @ q[0]))[:5]:
    print(ds[int(i)]["identifier"], "·", ds[int(i)]["source_url"])
```

Look up a provision by its citation, and read it in its place:

```python
from datasets import load_dataset

ds = load_dataset("Azzindani/CA_LAWS_2611", split="train")
hit = ds.filter(lambda x: x == "C-46, s. 718.2", input_columns="identifier")
for row in hit:
    print(row["heading_path"])
    print(row["body"])
```

## How it was built

Built with [Ravel](https://github.com/azzindani/Ravel):

```
ravel sources fetch ca_laws                          # the repository tree at one commit, 5,874 files
ravel build ca_laws --no-fetch -w work/std --out work/std/bundles/ca_laws --base-url http://localhost:8000/v1
                                                     # extract (strict parse) · chunk (markup, ca_laws@1.0, 4,096 Qwen3 tokens)
                                                     # · signals · sparse · verify-backend · embed (vLLM) · bundle
ravel publish ca_laws -w work/std --repo Azzindani/CA_LAWS_2611   # this dataset: chunks, signals, vectors
```

There is no code specific to Canada. Every element name, heading location and number rule is
declared in YAML (`registry/dialects/justice_ca@1.0.yaml`), and the citation forms and signal
patterns are in the profile (`registry/profiles/ca_laws@1.0.yaml`). The method is in Ravel's
`docs/sources/SOURCE_CA_LAWS.md`, and the process every source follows is in
`docs/sources/ADDING_A_SOURCE.md`.

## License

Contains information licensed under the
[Open Government Licence – Canada](https://open.canada.ca/en/open-government-licence-canada).
Source: Department of Justice Canada, `laws-lois-xml`.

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
| [`CA_LAWS_2611`](https://huggingface.co/datasets/Azzindani/CA_LAWS_2611) | Canada: consolidated federal Acts and regulations, in English (Justice Laws) (this dataset) |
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
