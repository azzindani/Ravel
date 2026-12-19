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
3. Each number resolves to the **first chunk of that article in the same law** (`document`:
   `doc_id`, or `regulation_number` where the publisher makes each paragraph a document of
   its own, RIS). A number that does not resolve is dropped, never guessed; a chunk's own
   article is not a reference. At most `per_chunk` (8) per chunk.
4. `ravel db references` replaces the corpus's rows in one transaction, refusing a chunk the
   database does not hold, and indexes `chunk_id` (Vera reads by it).

All of it is the corpus file's `references:` block; outside `config_hash`.

## 3. Measured (2026-12-19, `ravel references <id>`)

| corpus | chunks | named | resolved in their law |
|---|---|---|---|
| de_gii | 126,041 | 149,388 | 134,034 |
| at_ris | 173,875 | 226,991 | 192,859 (by `doc_id`: 0; RIS makes each § a document) |
| no_lovdata | 116,807 | 88,962 | 56,725 |
| fi_finlex | 47,244 | 30,533 | 23,144 |
| uk_legislation | 250,244 | 301,899 | 221,506 |
| ca_laws | 154,094 | 178,552 | 129,159 |
| hk_elegislation | 93,523 | 87,277 | 74,312 |
| eu_lex | 290,367 | 211,614 | 131,590 |
| us_cfr | 275,628 | 239,434 | 210,099 |
| fr_legi | 787,485 | 485,840 | 335,987 |
| fr_kali | 216,697 | 97,780 | 32,918 |
| es_boe | 525,866 | 238,977 | 167,345 |
| id_reg_markdown | 1,286,238 | 377,300 | 314,155 |
| jp_egov | 519,066 | 640,437 | 462,286 |
| tw_law | 170,329 | 64,569 | 51,248 (as written: 48 named; `numerals: chinese`) |

Not built: fr_jorf, fr_cnil, fr_juri, us_fr (decisions and gazette issues: a reference there
is to another instrument). Kept is resolved capped at 8 a chunk.
