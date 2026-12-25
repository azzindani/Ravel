# References — which articles of its own law each chunk names

> Layer: **enrichment**, read after chunking and changing no chunk. Writes
> `work/std/references/<id>/chunk_refs.parquet`, loaded into its own table `chunk_refs`; Vera
> lists them beside a result as `refers_to` (Vera `OUTPUT_CONTRACT.md`).

## 1. Why, and why as pointers

A provision rarely stands alone: `§ 15a InsO` sets the duty to file, `§ 17` defines the
insolvency it turns on, and says so by number. Of the advisory set's 113 provisions Vera
alone misses @25, 46 are the wrong article of a law it found, and in 22 a result names the
missing one (Vera `HUMAN.md` §7, 2026-12-19).

Ranked into the results they do not pay: a chunk names about three articles of its law and
one in a hundred is a missing answer, so every gain pushes one out (`references_sim.py`:
@25 44.6 at every setting). So they are **pointers**, ids the agent can `read_chunk`, costing
no slot.

## 2. How it runs

```
uv run ravel references de_gii --bundle work/std/bundles/de_gii
PGPASSWORD=... uv run ravel db references de_gii \
    --from work/std/references/de_gii/chunk_refs.parquet \
    --dsn "host=... dbname=std user=vera options=-csearch_path=de_gii,public"
```

1. A first pass reads a small index: each law's articles (`article`: column and pattern) and
   its own abbreviation (`own`). A second streams the bodies, so memory holds the index,
   never the corpus.
2. In each body, every `patterns` match is a span; `number` pulls the article numbers from it.
   One followed by another instrument (`elsewhere`: `§ 17 InsO` in the AO, `section 5 of
   the Companies Act`, `artículo 2 de la Ley 36/2011`) or preceded by one (`before`:
   `民法第七百九条`) is that instrument's and dropped, unless it is the law's own (`own`).
   Two wider scopes (2026-12-19, after an agent saw Localism Act 2011 s. 184, which amends
   the Housing Act 2004, point at the Localism Act's own s. 213):
   - `amending`: a chunk that amends another law (`is amended as follows`, `wird wie folgt
     geändert`, `queda redactado`) keeps no references at all.
   - `instrument`: in a sentence that names another instrument (`… under section 21(1)(b)
     of the Housing Act 1988`), every reference is that instrument's, unless it is the
     document's own (`own`, by name or by its numbers) or marked as the law's own right
     after it (`this_law`: `de esta ley`, `of this Act`).
3. Each number resolves to the **first chunk of that article in the same law** (`document`:
   `doc_id`, or `regulation_number` where the publisher makes each paragraph a document of
   its own, RIS). A number that does not resolve is dropped, never guessed; a chunk's own
   article is not a reference. At most `per_chunk` (8) per chunk.
   Where numbers start again in each part (`within`, 2026-12-25: Sweden's `5 kap. 3 §`, the
   sections of the US Constitution), a reference that names its part is that part's, and any
   other the chunk's own part's, or that of the one part holding the number. `document:
   corpus` resolves across the collection (HMRC's `BIM45032` is one section of any manual).
4. `ravel db references` replaces the corpus's rows in one transaction, refusing a chunk the
   database does not hold, and indexes `chunk_id` (Vera reads by it).

All of it is the corpus file's `references:` block; outside `config_hash`.

## 3. Measured (2026-12-19, `ravel references <id>`, with `amending` and `instrument`)

| corpus | chunks | named | resolved in their law |
|---|---|---|---|
| de_gii | 126,041 | 148,735 | 133,813 |
| at_ris | 173,875 | 226,200 | 192,582 (by `doc_id`: 0; RIS makes each § a document) |
| no_lovdata | 116,807 | 88,292 | 56,613 |
| fi_finlex | 47,244 | 30,533 | 23,144 |
| uk_legislation | 250,244 | 234,125 | 187,051 |
| ca_laws | 154,094 | 172,616 | 125,367 |
| hk_elegislation | 93,523 | 86,303 | 73,569 |
| eu_lex | 290,367 | 166,784 | 117,687 |
| us_cfr | 275,628 | 239,331 | 210,017 |
| fr_legi | 787,485 | 439,095 | 310,980 |
| fr_kali | 216,697 | 80,038 | 29,324 |
| es_boe | 525,866 | 152,809 | 123,945 |
| id_reg_markdown | 1,286,238 | 351,055 | 298,832 |
| jp_egov | 519,066 | 639,814 | 461,868 |
| tw_law | 170,329 | 64,569 | 51,248 (as written: 48 named; `numerals: chinese`) |
| us_code | 53,274 | 69,709 | 64,731 (2026-12-25) |
| us_constitution | 102 | 12 | 12 (`within`: sections restart in each article) |
| eu_treaties | 809 | 508 | 444 |
| fr_bofip | 95,092 | 8,181 | 7,664 (a publication's own paragraphs) |
| se_sfs | 125,171 | 96,559 | 85,248 (`within`: `5 kap. 3 §`) |

Not built: fr_jorf, fr_cnil, fr_juri, us_fr (decisions and gazette issues: a reference there
is to another instrument). Kept is resolved capped at 8 a chunk.
