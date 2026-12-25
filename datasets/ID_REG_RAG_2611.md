---
license: other
language:
  - id
pretty_name: Indonesian laws and regulations, retrieval-ready (ID_REG_Markdown, 2026-11)
size_categories:
  - 1M<n<10M
task_categories:
  - text-retrieval
  - feature-extraction
  - question-answering
tags:
  - legal
  - regulations
  - legislation
  - indonesia
  - indonesian
  - rag
  - embeddings
configs:
  - config_name: default
    data_files:
      - split: train
        path: data/train-*.parquet
---

# Indonesian laws and regulations, retrieval-ready (2026-11)

## At a glance

Indonesian laws and regulations at every level: national Acts (Undang-Undang), government and presidential regulations, ministerial regulations, and the regional regulations of provinces, regencies and cities (Perda, Peraturan Gubernur, Bupati, Walikota), about 70% of the documents.

| | |
|---|---|
| **kind of material** | Legislation and regulations. **No court decisions or case law** |
| **jurisdiction** | Indonesia, national and regional (province, regency, city) |
| **language** | Indonesian |
| **as of** | the collection as rebuilt in November 2026 |
| **size** | 1,286,238 passages from 45,179 regulations |
| **one row is** | one article (Pasal) of a regulation, or one part of a long one, with its citation (`UU 1/1957 Pasal 2`), its place in the text, a link to the source file and its embedding |
| **official text?** | No. Text converted to Markdown from the published documents, some through OCR. Check JDIH or peraturan.go.id |
| **licence** | Public official documents; the collection's licence is not fixed (`other`) |
| **source** | Indonesian regulations as published by JDIH and peraturan.go.id, collected as Markdown |

**What is not in it**

- Court decisions, judgments or case law of any court (for example the Mahkamah Agung).
- Whether each regulation is in force, amended or revoked.
- Clean text for about 857 documents whose scan had no usable text layer (included as read).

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
- **Study legislation as data**: counts by type, year and structure.
- **Build or test legal NLP**: pair passages with questions to train or evaluate a
  retriever.

**Good to know**

- Whether a regulation is still in force or has been revoked is **not** recorded in this dataset: check before relying on one.
- It is a snapshot: the law changes after the date above.
- It is not the official text and not legal advice. Check the official publication before
  relying on a provision.

## Details

Indonesian national and regional regulations, in Indonesian, split into retrieval-ready
chunks. Each chunk carries its citation, the regulation it belongs to, its location in that
regulation, the file it was read from, and its embedding.

- **1,286,238 chunks** from **45,179 documents**. By the type each document states:
  9,107 Perda Kabupaten, 8,721 Peraturan Bupati, 3,677 Peraturan Walikota, 2,492 Perda
  Kota, 2,392 Peraturan Pemerintah, 2,248 Peraturan Gubernur, 2,137 Keputusan Presiden,
  1,722 Undang-Undang, 1,299 Peraturan Presiden, 925 Perda Provinsi and others; 9,242
  documents state no type the profile reads. About 70% are regional regulations.
- 82.7% of chunks carry a citation (`identifier`, e.g. `UU 1/1957 Pasal 2`); the rest come
  from documents whose type, number or year could not be read.
- **One chunk per pasal**, split only when it is longer than 4,096 tokens, counted in the
  embedder's own tokenizer (Qwen3); 40,951 chunks are one part of several. Every corpus in
  this family is built to the same standard (Ravel `docs/pipeline/STANDARD.md`).
- This is the corpus Vera serves: Ravel bundle `id_reg_markdown` (manifest `1dedf6fa…`,
  chunks `a7c573799ebb`), the rows and vectors a database prepared from it holds.

**Not the official text.** The texts were collected as Markdown converted from the
published documents, some through OCR. Verify a citation against its official publication
(JDIH, peraturan.go.id) where it must hold.

## Columns

| column | example | meaning |
|---|---|---|
| `identifier` | `UU 1/1957 Pasal 2` · `Perda Kab. 4/2009 Pasal 24` | the citation of the article the chunk is from (82.7%) |
| `body` | | the text, as the Markdown holds it |
| `part_n`, `part_of` | `1`, `3` | an article longer than 4,096 tokens is split; 40,951 chunks are one part of several |
| `heading_path` | `BAB XIX KETENTUAN PENUTUP › Pasal 24` | location in the document, joined by ` › ` (98.0%) |
| `regulation_type` | `UNDANG-UNDANG`, `PERATURAN DAERAH KABUPATEN`, `PERATURAN BUPATI` … | the document's type as its title states it (82.7%) |
| `enacting_body` | `SLEMAN`, `BOMBANA` | the region or body that enacted it (88.9%) |
| `regulation_number`, `year` | `4`, `2009` | its number and year (82.7%) |
| `about` | `RETRIBUSI PELAYANAN PERSAMPAHAN` | its subject, the title after `TENTANG` (89.3%) |
| `effective_date` | `2009-08-12` | the date it was enacted or promulgated, where the text states one (74.5%) |
| `chapter` | `BAB XIX - KETENTUAN PENUTUP`, `PENJELASAN` | the chapter the chunk is in; an explanation (*penjelasan*) is `PENJELASAN` |
| `article` | `Pasal 24` | the article (87.7%); a *penjelasan* chunk names the article it explains |
| `locator_section` | `Pasal 24` | the chunk's own heading |
| `source_title` | | the source file's name |
| `source_url` | `hf://datasets/Azzindani/ID_REG_Markdown/batch-11-chunk-4/UU_Nomor_1_Tahun_1957.md` | the Markdown file in the `ID_REG_Markdown` collection (not public: it names the file, ✗ opens for outside readers) |
| `source_sha256` | | SHA-256 of that file |
| `attrs` | `{"unit": "pasal"}` | JSON; the unit the chunk is |
| `id`, `doc_id`, `seq`, `block_ids`, `token_count` | | deterministic chunk id, source hash, order and blocks within the document, token count |
| `chunker`, `chunker_version`, `config_hash`, `profile` | `unit`, `1.3`, …, `id_regulation_md@1.0` | how it was built |
| `embedding` | 1,024 x float16 | the chunk's dense vector, unit length (see Embeddings) |
| `locator_page` | | empty: the Markdown has no pages |

`sources/manifest.jsonl` lists every file read (path, bytes, SHA-256).

## Not included

- 25 documents that produced no chunks.
- The document relations (what revokes, amends or is based on what), document status and
  text-quality verdicts. They are built from these chunks and loaded with them into Vera's
  database (Ravel `ravel bundle build`), and were tables of earlier revisions of this
  dataset; they are not part of the chunk layout every Ravel dataset now shares.
- About 857 documents have an unusable or empty text layer and would need OCR; their chunks
  are included as read.

## Embeddings

Every chunk carries its embedding. `embedding` is the vector of the chunk's body behind a
header the profile (`registry/profiles/id_regulation_md@1.0.yaml`, `embed_text`) builds:

```
Peraturan: {regulation_type} {enacting_body}
Nomor: {regulation_number} Tahun {year}
Rujukan: {identifier}
Tentang: {about}
Bab: {chapter}
Letak: {heading_path}
Isi:

{body}
```

A line whose fields are all empty is left out; `Berkas: {source_title}` stands in when the
type, number and year are all empty; placeholder values (`N/A`, a bare `KABUPATEN` …) count
as empty; and `about` is cut where a preamble (`DENGAN RAHMAT …`, `MENIMBANG`) runs on
after the title. Ravel's `chunk.derive.embed_text` is the exact rule.

| | |
|---|---|
| model | [`Qwen/Qwen3-Embedding-0.6B`](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B) at revision `97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3` |
| pooling | last token, left padding, L2-normalised; max length 8,192 tokens |
| documents | embedded bare, no instruction |
| queries | prefix `Instruct: Given a legal or regulatory question, retrieve passages that answer it\nQuery: ` (the model card's format) |
| precision | float16 |
| served by | vLLM, checked against the `transformers` reference (float32, on the CPU) on this corpus's chunks before the run: min cosine 1.00000 |

The vectors are unit length, so cosine similarity is a dot product. They are in the same
space as the other datasets of this family (`Azzindani/CA_LAWS_2611`, `US_CFR_2611`,
`JP_LAWS_2611`, `DE_LAWS_2611`, `EU_LAWS_2611`, `US_FR_2611`, …), so one index can hold
them all. Five random rows, re-embedded through vLLM from the header rule above (Ravel's
`embed_text`, profile `id_regulation_md@1.0`), reproduce their stored vector at cosine
1.00000 (2026-12-05).

## Technical details

| | |
|---|---|
| build | chunks `a7c573799ebb`; chunker `unit 1.3`, profile `id_regulation_md@1.0`; vectors `12f3d8a1923a` |
| size | 1,286,238 chunks, 45,179 documents, 469,653,505 tokens (Qwen3) |
| chunk length (Qwen3 tokens) | median 133 · p90 745 · p99 3,999 · max 9,972 |
| over the budget | 18 chunks are longer than 4,096 tokens, 1 longer than 8,192 (embedded up to 8,192): single paragraphs with nowhere to split |
| sparse index | the build also fits BM25 for hybrid search (20,000 terms). It is not in this dataset |

## Revisions

- **4 · 2026-12-05 · rebuilt to the Ravel 1.0 standard.** Profile `id_regulation_md@1.0`,
  one chunk per pasal with a budget of 4,096 Qwen3 tokens (was a word estimate):
  1,286,238 chunks, ✗ 1,716,628, and 40,951 split ✗ 560,942. Citations 82.7% (was 81.3%).
  Every row re-embedded.
- **3 · 2026-11-23 · the shared layout, and bundle v6.** One table, the embedding a column
  of each chunk, as every Ravel dataset is published. The rows are bundle v6: profile
  `id_regulation_md@1.4`, whose embedded header names the region and place and adds
  `Rujukan`, `Berkas` and a clean `Tentang`. The separate `vectors`, `sparse`, `relations`,
  `doc_status` and `doc_quality` tables of revisions 1-2 are removed.
- **2 · 2026-11-15 · explanations labelled as explanations.** 3,077 *penjelasan* chunks
  whose `PENJELASAN` heading OCR had lost are labelled `PENJELASAN` and re-embedded.
- **1 · 2026-11-13** · first publication, as a Ravel bundle.

### Use

Search by meaning with the stored vectors (only the question is embedded):

```python
from datasets import load_dataset
from sentence_transformers import SentenceTransformer
import numpy as np

ds = load_dataset("Azzindani/ID_REG_RAG_2611", split="train")
model = SentenceTransformer("Qwen/Qwen3-Embedding-0.6B")
q = model.encode(["Instruct: Given a legal or regulatory question, retrieve passages that answer it\n"
                  "Query: izin mendirikan bangunan"], normalize_embeddings=True)
E = np.asarray(ds["embedding"], dtype=np.float32)          # 1,286,238 x 1,024
for i in np.argsort(-(E @ q[0]))[:5]:
    print(ds[int(i)]["identifier"], "·", ds[int(i)]["source_url"])
```

Look up a provision by its citation, and read it in its place:

```python
from datasets import load_dataset

ds = load_dataset("Azzindani/ID_REG_RAG_2611", split="train")
hit = ds.filter(lambda x: x == "UU 1/1957 Pasal 2", input_columns="identifier")
for row in hit:
    print(row["heading_path"])
    print(row["body"])
```

## How it was built

Built with [Ravel](https://github.com/azzindani/Ravel):

```
ravel build id_reg_markdown --no-fetch -w work/std --out work/std/bundles/id_reg_markdown --base-url http://localhost:8000/v1 --queue
        # extract (Markdown, 45,179 documents) · chunk (unit, id_regulation_md@1.0, 4,096 Qwen3 tokens)
        # · sparse · verify-backend, then embedded from the queue (vLLM, 233 min) and bundled
ravel publish id_reg_markdown -w work/std --repo Azzindani/ID_REG_RAG_2611
```

The method is in Ravel's `docs/sources/SOURCE_ID_REG_MARKDOWN.md`.

## License

The texts are Indonesian laws and regulations, public official documents. `license: other`
because the collection's exact licence is not fixed; verify each text against its official
publication before redistributing it commercially.

## Other datasets in this family

Built the same way by [Ravel](https://github.com/azzindani/Ravel), with the same core columns
and the same embedding model, so they can be loaded side by side or into one index. All
are legislation, regulations or collective agreements; none holds court decisions.

| dataset | what it holds |
|---|---|
| [`ID_REG_RAG_2611`](https://huggingface.co/datasets/Azzindani/ID_REG_RAG_2611) | Indonesia: national and regional regulations (Undang-Undang, PP, Perpres, Perda, Perbup …) (this dataset) |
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
