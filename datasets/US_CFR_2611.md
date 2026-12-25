---
license: other
license_name: us-government-work
license_link: https://www.usa.gov/government-copyright
language:
  - en
pretty_name: US Code of Federal Regulations (official edition, snapshot 2026-11-21)
size_categories:
  - 100K<n<1M
task_categories:
  - text-retrieval
  - question-answering
tags:
  - legal
  - regulations
  - cfr
  - united-states
  - rag
  - embeddings
configs:
  - config_name: default
    data_files:
      - split: train
        path: data/train-*.parquet
---

# US Code of Federal Regulations — snapshot 2026-11-21

## At a glance

The US Code of Federal Regulations: the rules federal agencies (EPA, FDA, IRS, OSHA …) have made, in all 49 titles, from the official annual edition.

| | |
|---|---|
| **kind of material** | Regulations (federal agency rules). **No court decisions or case law** |
| **jurisdiction** | United States, federal level |
| **language** | English |
| **as of** | 2026-11-21 (the newest complete edition of each title: 2024, 2025 or 2026) |
| **size** | 275,628 passages from 246 volumes |
| **one row is** | one section or appendix, or one part of a long one, with its citation (`40 CFR 52.21`), its place in the text, a link to the source file and its embedding |
| **official text?** | Yes: the official annual edition (prima facie evidence, 44 U.S.C. 1510) |
| **licence** | Public domain, a work of the US Government (17 U.S.C. 105) |
| **source** | US Government Publishing Office, govinfo |

**What is not in it**

- Court decisions, judgments or case law of any court.
- The Acts of Congress (the US Code), and state regulations.
- Title 3's presidential documents.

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

- Each title as of its annual edition; changes after it are in the Federal Register (`US_FR_2611`) and the daily eCFR.
- It is a snapshot: the law changes after the date above.
- It is the official annual edition, read into text by a machine, and not legal advice.
  Check govinfo or the eCFR for changes since the edition before relying on a provision.

## Details

The **official annual edition** of the US Code of Federal Regulations (CFR), as published by
the US Government Publishing Office on govinfo. Every section and appendix is split into
retrieval-ready chunks. Each chunk carries its citation, agency, location and a link to the
exact source file, plus structured signals: what it cites, the part's authority and source,
its amendment history, effective-date notes, the terms it defines, and the paragraphs it
spans.

- **275,628 chunks** from 246 volumes covering all 49 titles (title 35 is reserved).
- **One chunk per unit.** A section is split only when it is longer than 4,096 tokens,
  counted in the embedder's own tokenizer (Qwen3); 16,263 chunks are one part of several.
  Every corpus in this family is built to the same standard (Ravel
  `docs/pipeline/STANDARD.md`).
- **231,037 sections** and **4,152 appendices** read as structure; 6,655 sections and 186
  appendices are `[Reserved]` and carry no text. A further 368 `SECTION` and 26 `APPENDIX`
  elements are amendment text quoted inside an effective-date note, and are read as that
  note's text, not as sections.
- Every chunk has a citation (`identifier`, e.g. `40 CFR 52.21`).

The CFR is official: it is prima facie evidence of the original documents (44 U.S.C. 1510).
The daily eCFR is current, but it is an editorial compilation and not an official legal edition.

## Which edition of each title

Editions are published title by title and volume by volume over months. Each title uses its
**newest complete edition**: an edition is skipped if it lacks a volume number that the
edition before it had. Result: 2026 for 9 titles, 2025 for 35, 2024 for 5.

| title | skipped edition | missing volumes | used |
|---|---|---|---|
| 7 | 2026, then 2025 | 2026: 10, 11, 13 · 2025: 7 | 2024 |
| 12 | 2026 | 3, 4, 6, 7 | 2025 |
| 14 | 2026 | 1 (its `vol0` is a byte-for-byte copy of `vol3`) | 2025 |
| 16 | 2026 | 2 | 2025 |
| 29 | 2025 | 6 | 2024 |
| 33 | 2025 | 3 | 2024 |
| 40 | 2025 | 18, 37 | 2024 |
| 50 | 2025 | 3, 4, 5, 7, 8 | 2024 |

GPO does not reprint a volume nobody amended, so some volumes in a newer edition still carry an
older revision date (41 CFR vol. 2 is "Revised as of July 1, 2017"). Each chunk's `year` and
`effective_date` are those of its own volume.

## Columns

| column | example | meaning |
|---|---|---|
| `identifier` | `40 CFR 52.21` | citation of the section, appendix or part the chunk is from |
| `body` | `(a)(1) Plan disapproval. ...` | the text, verbatim from the XML |
| `part_n`, `part_of` | `1`, `3` | a section longer than 4,096 tokens is split on paragraph boundaries, a long table by rows |
| `heading_path` | `Title 40—Protection of Environment › CHAPTER I—... › § 52.21 ...` | full location, joined by ` › ` |
| `regulation_number` | `40 CFR Part 52` | the part |
| `enacting_body` | `ENVIRONMENTAL PROTECTION AGENCY` | the agency (the chapter's name); empty where a part has no chapter |
| `about` | `APPROVAL AND PROMULGATION OF IMPLEMENTATION PLANS` | the part's title |
| `chapter` | `PART 52—APPROVAL AND ...` | the part heading |
| `article` | `§ 52.21` / `Appendix A to Part 51` | the section or appendix |
| `locator_section` | `§ 52.21 Prevention of significant deterioration of air quality` | the chunk's own heading |
| `locator_page` | `15` | page of the printed volume |
| `year`, `effective_date` | `2024`, `2024-07-01` | the volume's revision date |
| `regulation_type` | `CFR` | constant |
| `source_url` | `https://www.govinfo.gov/bulkdata/CFR/2024/title-40/CFR-2024-title40-vol3.xml` | the exact file the text was read from |
| `source_sha256` | | SHA-256 of that file |
| `source_title` | `CFR-2024-title40-vol3` | the volume |
| `embedding` | 1,024 x float16 | the chunk's dense vector, unit length (see Embeddings) |
| `attrs` | `{"unit": "section"}` or `{"unit": "section", "kind": "table", "table_id": "t0012"}` | JSON; tables are their own chunks, rendered as Markdown |
| `id`, `doc_id`, `seq`, `block_ids`, `token_count` | | deterministic chunk id, source hash, order and blocks within the volume, token count (Qwen3's tokenizer) |
| `chunker`, `chunker_version`, `config_hash`, `profile` | `markup`, `1.2`, ..., `us_cfr@1.0` | how it was built |

### Signals

Read from each chunk's own blocks by rules declared in the profile. Lists are distinct, in
order of first appearance; an empty list means none was found.

| column | type | example | share of chunks |
|---|---|---|---|
| `cfr_references` | list | `["40 CFR 52.21", "40 CFR Part 51"]`; a bare `§ 52.21` is read in the chunk's own title; the chunk's own citation is left out | 42.1% |
| `usc_references` | list | `["42 U.S.C. 7401"]` | 16.3% |
| `public_laws` | list | `["Pub. L. 104-191"]` | 2.7% |
| `fr_references` | list | `["89 FR 37052"]` (Federal Register volume and page) | 43.0% |
| `authority` | string | the part's `Authority:` note, as printed | 99.8% |
| `authority_usc` | list | the U.S.C. sections that note cites | 97.7% |
| `source` | string | the `Source:` note of the deepest unit enclosing the chunk: a subpart's own, else the part's | 97.6% |
| `amendments` | list | `["54 FR 36119, Aug. 31, 1989", "60 FR 13893, Mar. 15, 1995"]`, from the section's bracketed citation | 48.5% |
| `amendments_latest` | string | `1995-03-15`: the latest of those dates, when the section last changed | 48.5% |
| `effective_date_note` | string | the section's effective-date note (`Effective Date Note: At 89 FR ..., § 3280.2 was amended, effective ...`) | 1.2% |
| `defined_terms` | list | `["Act", "Dealer"]`: `X means ...` where `X` is set in italics in the XML | 3.8% |
| `paragraph_first`, `paragraph_last` | string | `(b)(1)`, `(b)(23)`: the designations the chunk runs from and to | 57.7% |

`paragraph_*` resolve each paragraph marker by what is in force: `(i)` after `(h)` is a letter,
after `(1)` a numeral; where both are possible, the next marker decides. About 0.5% of ranges
are mis-nested where a section's drafting departs from the usual `(a)(1)(i)(A)` order (older
OSHA text sets `( a )` in italics below `(i)`).

`sources/manifest.jsonl` lists every volume used (path, URL, bytes, SHA-256), and
`sources/current.txt` is the snapshot list. Both can be checked against govinfo.

## Not included

- Title 3's presidential documents (proclamations, executive orders) are not yet extracted;
  title 3's chapter I is included.
- Graphics and math images have no text and are not included.

## Embeddings

Every chunk carries its embedding. `embedding` is the vector of exactly this text, the
`Agency` line left out where a part has no chapter:

```
Citation: {identifier}
Agency: {enacting_body}
Location: {heading_path}

{body}
```

| | |
|---|---|
| model | [`Qwen/Qwen3-Embedding-0.6B`](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B) at revision `97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3` |
| pooling | last token, left padding, L2-normalised; max length 8,192 tokens; a longer text is embedded from its first 8,192 |
| documents | embedded bare, no instruction |
| queries | prefix `Instruct: Given a legal or regulatory question, retrieve passages that answer it\nQuery: ` (the model card's format) |
| precision | float16 |
| space | the same as [`Azzindani/CA_LAWS_2611`](https://huggingface.co/datasets/Azzindani/CA_LAWS_2611) (embedder fingerprint `2231c38c768a08c7`), and as `JP_LAWS_2611`, `DE_LAWS_2611` and `EU_LAWS_2611`: one index can hold all five |

The vectors are unit length, so cosine similarity is a dot product. Five random rows,
re-embedded from the template above through vLLM, reproduce their stored vector at cosine
1.00000 (rebuilt 2026-11-29); before the run, vLLM agreed with the `transformers` reference
at min cosine 0.99999.

## Technical details

| | |
|---|---|
| build | Ravel bundle `f9a7209bdb4c`, manifest SHA-256 `272186bba4896139…`, source manifest `c187ffbd77c237cc…`; chunker `markup 1.2`, profile `us_cfr@1.0` |
| size | 275,628 chunks, 246 volumes, 157,796,454 tokens (Qwen3) |
| chunk length (Qwen3 tokens) | median 216 · p90 1,473 · p99 4,017 · max 47,673 |
| over the budget | 110 chunks are longer than 4,096 tokens: a single paragraph or table row with nowhere to split. 66 of them are longer than 8,192 |
| files | `data/train-*.parquet`, 6 shards; `embedding` is a fixed-size list of 1,024 float16 |
| sparse index | the build also fits BM25 (20,000 terms, k1 1.5, b 0.75, over 275,614 chunks) for hybrid search. It is not in this dataset |
| served | loaded into PostgreSQL with pgvector and served by [Vera](https://github.com/azzindani/Vera): 138 routing clusters. Its startup canary re-embeds a stored chunk and got cosine 1.00000 (2026-11-29) |
| spot check | through Vera, `shipping papers requirements for hazardous materials` returns 49 CFR Part 172 first and § 177.8 second |

### Use

```python
from datasets import load_dataset
from sentence_transformers import SentenceTransformer
import numpy as np

ds = load_dataset("Azzindani/US_CFR_2611", split="train")
model = SentenceTransformer("Qwen/Qwen3-Embedding-0.6B")
q = model.encode(["Instruct: Given a legal or regulatory question, retrieve passages that answer it\n"
                  "Query: shipping papers requirements for hazardous materials"], normalize_embeddings=True)
E = np.asarray(ds["embedding"], dtype=np.float32)          # 275,628 x 1,024
for i in np.argsort(-(E @ q[0]))[:5]:
    print(ds[int(i)]["identifier"], "·", ds[int(i)]["source_url"])
```

Look up a provision by its citation, and read it in its place:

```python
from datasets import load_dataset

ds = load_dataset("Azzindani/US_CFR_2611", split="train")
hit = ds.filter(lambda x: x == "40 CFR 52.21", input_columns="identifier")
for row in hit:
    print(row["heading_path"])
    print(row["body"])
```

## How it was built

Built with [Ravel](https://github.com/azzindani/Ravel):

```
ravel sources fetch us_cfr      # govinfo bulk listing -> newest complete edition per title
ravel build us_cfr --no-fetch -w work/std --out work/std/bundles/us_cfr --base-url http://localhost:8000/v1
                                # extract (xml, gpo_cfr dialect) · chunk (markup, us_cfr@1.0, 4,096 Qwen3 tokens)
                                # · signals · sparse · verify-backend · embed (vLLM) · bundle
ravel publish us_cfr -w work/std --repo Azzindani/US_CFR_2611   # this dataset
```

Every element name, heading location and marker rule is declared in YAML
(`registry/dialects/gpo_cfr@1.0.yaml`), not in code; the signal patterns are in the profile
(`registry/profiles/us_cfr@1.0.yaml`). Rerun the fetch to take editions published since; it
never overwrites a file. The method is in Ravel's `docs/sources/SOURCE_US_CFR.md`.

## Changes

**2026-11-29, rebuilt to the standard** (this version)
- One chunk per unit, split only over 4,096 Qwen3 tokens (was 1,024, estimated): 366,005 ->
  275,628 chunks. Same sources, same text. The profile versions collapse to `us_cfr@1.0`,
  chunker `markup` 1.2. Signal shares are re-measured on the new chunks.

**2026-11-22, us_cfr@1.1, embeddings**
- `embedding` column added: the same 366,005 chunks, text and signals unchanged.

**2026-11-21, us_cfr@1.1**
- Signal columns added (above).
- Sections whose number is printed without `§` (11,623, including all of title 48) are now
  cited by their number (`48 CFR 52.212-4`). They were cited with their subject appended
  (`48 CFR 52.212-4 Contract Terms and Conditions—Commercial Products ...`).
- Amendment text quoted in a note (`REVTXT`) is read as the note's text. It had opened a
  second section of the quoted number inside the note: a chunk cited a section it was not.
- Where GPO's XML leaves such a quote open to the end of the volume (40 CFR vol. 33, 34 CFR
  vol. 3, 16 CFR vol. 1, 12 CFR vol. 9), the quote ends at the first unit that cannot be
  part of it, so the sections after it keep their identity.
- `EFFDNOTP` effective-date notes (1,339 in the snapshot, the most common form) are tagged
  as notes. Chunk count 366,277 -> 366,005.

**2026-11-21, us_cfr@1.0**: first release.

## License

The text is a work of the US Government and is not subject to copyright in the United States
(17 U.S.C. 105).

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
| [`US_CFR_2611`](https://huggingface.co/datasets/Azzindani/US_CFR_2611) | United States: Code of Federal Regulations, official annual edition, all titles (this dataset) |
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
