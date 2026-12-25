---
license: other
license_name: japan-copyright-act-art-40-1
license_link: https://laws.e-gov.go.jp/law/345AC0000000048
language:
  - ja
pretty_name: Minutes of the National Diet of Japan (国会会議録, 2026-12-10)
size_categories:
  - 100K<n<1M
task_categories:
  - text-retrieval
  - question-answering
tags:
  - legal
  - parliament
  - legislative-history
  - japan
  - japanese
  - embeddings
  - rag
configs:
  - config_name: default
    data_files:
      - split: train
        path: data/train-*.parquet
---

# Minutes of the National Diet of Japan (国会会議録), snapshot 2026-12-10

## At a glance

What was said in Japan's parliament: the minutes of every sitting of both Houses since 1947,
plenaries and committees, as the National Diet Library publishes them through its open API.

| | |
|---|---|
| **kind of material** | Parliamentary debate. **Not legislation, and no court decisions** |
| **jurisdiction** | Japan, national |
| **language** | Japanese |
| **as of** | 2026-12-10; the last sitting is of 2026-12-08 |
| **size** | 787,121 passages from 109,287 sittings, 1947-05-20 to 2026-12-08 |
| **one row is** | one part of a sitting, whole speeches in the order they were given, with its citation (`衆議院予算委員会第3号（date）`), a link to the record, its date and its embedding |
| **embeddings** | Qwen3-Embedding-0.6B, 1,024 dimensions, float16 (see Embeddings) |
| **official text?** | No. The minutes themselves are the Houses' official record; this is a copy for search |
| **licence** | Speeches made in the Diet may be used freely under art. 40(1) of the Copyright Act (著作権法), **except to compile the speeches of one speaker** |
| **source** | 国会会議録検索システム, National Diet Library (`kokkai.ndl.go.jp`) |

**What is not in it**

- Statutes: they are in `JP_LAWS_2611` (below).
- Bills, written questions and the papers handed to a committee, unless they were read out or printed in the minutes.

**What you can use it for**

- **Read why a law says what it says.** Ministers and officials explain a bill and answer questions on it in committee.
- **Answer with a citation a reader can check.** Each passage names its sitting (`identifier`) and links to its record (`source_url`).
- **Follow a subject over 79 years** of debate, by House, committee and date.

**Good to know**

- It holds the names and words of members, ministers and witnesses. Do not use it to compile one person's speeches (the licence), nor to profile people.
- A speaker's view is not the law, and an answer given in 1960 may rest on law since changed.
- It is a snapshot and not legal advice.

## Details

Every sitting the API listed on 2026-12-10, one XML record each, read by Ravel's generic XML extractor with the
`kokkai@1.0` dialect: 109,287 read, 0 failed.

| | sittings | passages |
|---|---|---|
| House of Representatives (衆議院) | 60,456 | 447,842 |
| House of Councillors (参議院) | 48,604 | 338,632 |
| both Houses (両院) | 227 | 647 |

Of the sittings, 8,442 are plenaries (本会議). By decade: 5,874 in 1947-49, 22,231 in the 1950s, 16,197 in the 1960s, 13,208 in
the 1970s, 9,629 in the 1980s, 10,906 in the 1990s, 12,491 in the 2000s, 11,127 in the 2010s, 7,624 since 2020.

- **Passages of at most 4,096 tokens**, counted in Qwen3's tokenizer, cut between speeches; a speech longer than that is
  cut after a sentence's end. Every corpus in this family is built to the same standard (Ravel `docs/pipeline/STANDARD.md`).
- **Passages are long**: median 3,873 tokens, since a sitting runs on. 758,617 are one part of several. One passage
  often holds several speakers, each speech opening with its speaker's name as printed (`○秦野章君`).

## Columns

| column | example | meaning |
|---|---|---|
| `identifier` | `衆議院交通安全対策特別委員会第11号（1991-05-29）` | the sitting: House, committee, issue and date (100%) |
| `body` | | the speeches, verbatim |
| `embedding` | 1,024 x float16 | the passage's dense vector, unit length (see Embeddings) |
| `part_n`, `part_of` | `3`, `9` | the passage's place among its sitting's parts |
| `regulation_type` | `会議録` | the kind of document: minutes |
| `regulation_number` | `112004199X01119910529` | the NDL's id of the record (`issueID`) |
| `about` | `衆議院交通安全対策特別委員会第11号` | House, committee and issue |
| `enacting_body` | `衆議院` | the House |
| `year`, `effective_date` | `1991`, `1991-05-29` | the date of the sitting, ✗ a date anything came into force |
| `heading_path`, `article`, `locator_section` | `衆議院 交通安全対策特別委員会 第11号` | the sitting, as a heading |
| `source_url` | `https://kokkai.ndl.go.jp/api/meeting?issueID=...` | the record at the NDL's API; the reading page is `https://kokkai.ndl.go.jp/txt/<issueID>` |
| `source_title` | `112004199X01119910529` | the NDL's id |
| `source_sha256` | | SHA-256 of the record's XML |
| `attrs` | `{"unit": "sitting"}` | JSON |
| `id`, `doc_id`, `seq`, `block_ids`, `token_count` | | deterministic passage id, source hash, order and blocks within the sitting, token count (Qwen3's tokenizer) |
| `chunker`, `chunker_version`, `config_hash`, `profile` | `markup`, `1.2`, ..., `jp_kokkai@1.0` | how it was built |
| `chapter`, `locator_page` | | empty: not read from this source |

### Signals

| column | type | example | share of passages |
|---|---|---|---|
| `law_references` | list | `["昭和二十二年法律第二百二十五号"]`: laws named by their number | 0.4% |

! Speakers name a law by its title far more often than by its number, so this finds few of the laws discussed.

## Embeddings

Every passage carries its embedding. `embedding` is the vector of exactly this text:

```
Citation: {identifier}

{body}
```

| | |
|---|---|
| model | [`Qwen/Qwen3-Embedding-0.6B`](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B) at revision `97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3` |
| pooling | last token, left padding, L2-normalised; max length 8,192 tokens |
| documents | embedded bare, no instruction |
| queries | prefix `Instruct: Given a legal or regulatory question, retrieve passages that answer it\nQuery: ` (the model card's format) |
| precision | float16 |
| served by | vLLM, checked against the `transformers` reference on this corpus's passages before the run: min cosine 1.00000 |

The vectors are unit length, so cosine similarity is a dot product. They are in the same
space as every other dataset of this family (below) that carries embeddings, so one index
can hold them all.

## Technical details

| | |
|---|---|
| build | chunks `4719ec350340`; chunker `markup 1.2`, profile `jp_kokkai@1.0`, dialect `kokkai@1.0` |
| size | 787,121 passages, 109,287 sittings, 2,754,920,747 tokens (Qwen3) |
| passage length (Qwen3 tokens) | median 3,873 · p90 4,049 · p99 4,080 · max 4,096 |
| files | `data/train-*.parquet` |

`sources/` lists every record used (URL, bytes, SHA-256). The records themselves are in
[`RAW_JP_KOKKAI`](https://huggingface.co/datasets/Azzindani/RAW_JP_KOKKAI).

## How it was built

Built with [Ravel](https://github.com/azzindani/Ravel):

```
ravel sources fetch jp_kokkai      # the NDL's meeting API, one XML record per sitting
ravel build jp_kokkai --no-fetch -w work/std --queue   # extract · chunk (markup, jp_kokkai@1.0) · signals · sparse
ravel queue run -w work/std        # embed (vLLM) · bundle
ravel publish jp_kokkai -w work/std --repo Azzindani/JP_PARLIAMENT_2612   # this dataset
```

There is no code specific to Japan's Diet: element names are in `registry/dialects/kokkai@1.0.yaml`, citation forms and signal
patterns in `registry/profiles/jp_kokkai@1.0.yaml`.

Source: 国会会議録検索システム, National Diet Library (国立国会図書館).

## Other datasets in this family

Built the same way by [Ravel](https://github.com/azzindani/Ravel), with the same core columns
and the same embedding model, so they can be loaded side by side or into one index
(SE_PARLIAMENT_2612 alone carries no embeddings).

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
| [`NO_LAWS_2612`](https://huggingface.co/datasets/Azzindani/NO_LAWS_2612) | Norway: laws and central regulations in force (Lovdata) |
| [`HK_LAWS_2612`](https://huggingface.co/datasets/Azzindani/HK_LAWS_2612) | Hong Kong: Ordinances, subsidiary legislation and the Basic Law in force, in English |
| [`SE_PARLIAMENT_2612`](https://huggingface.co/datasets/Azzindani/SE_PARLIAMENT_2612) | Sweden: parliamentary record, bills, committee reports, motions (Riksdagen), no embeddings |
| [`JP_PARLIAMENT_2612`](https://huggingface.co/datasets/Azzindani/JP_PARLIAMENT_2612) | Japan: minutes of the National Diet, every sitting of both Houses since 1947 (NDL) (this dataset) |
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
