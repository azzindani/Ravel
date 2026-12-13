# Changelog

## Unreleased

- **`ravel build --skip-verify`**: takes the endpoint check another corpus passed on the
  same endpoint, server definition and model instead of rerunning it on the CPU, and records
  it under the new corpus with its source (`from`), so the queue's own checks pass it. With
  no matching check it checks as before. A rerun per corpus loaded the reference model on
  the CPU each time; jp_kokkai's (2026-12-13) starved the search engine's embedder for
  ~15 minutes.

- **`at_judikatur`, Austrian court decisions** (`ris_judikatur@1.0` dialect,
  `at_judikatur@1.0` profile): the decisions and headnotes of the VfGH, VwGH, ordinary
  courts, BVwG and LVwG from RIS, cited as Austrian practice does (`BVwG 17.09.2015, W158
  2104177-1`), the court as `enacting_body`. A headnote that only repeats its parent is left
  out as empty. Trial on 300 fetched files: 267 extracted, 33 empty, 0 failed, 0 warnings,
  859 chunks, 100% identifiers, none over 4,096 tokens.

- **`jp_kokkai`, the minutes of the National Diet** (`kokkai@1.0` dialect, `jp_kokkai@1.0`
  profile): one sitting per file from the NDL's minutes API, 109,287 sittings since 1947.
  The sitting is the cited unit (`衆議院予算委員会第3号（1947-08-06）`, `issueID`, House,
  date) and its speeches its paragraphs, each opening with its speaker: 11.3M speeches with
  a median of 222 characters would otherwise be one chunk each. Trial on 40 sittings: 40
  extracted, 0 warnings, 263 chunks, 100% identifiers, none over 4,096 tokens.

- **`ravel db prepare --no-text-index`** skips the RUM index on `tsv`. Only Vera's text arm
  reads it, and that arm runs only at `TEXT_WEIGHT` > 0: 0 by default and on `std` since
  2026-11-14. RUM builds on one core and was most of us_fr's 403 s of indexes. On by default.

- **`place`, 16.9 s to 6.9 s on de_gii (fr_jorf's took 547 s).** The vector shards decode on
  threads (a nullable list of half floats decodes at ~20M values a second, outside the GIL),
  streamed so the decoded shards are never all held at once; k-means sums each cluster from
  its contiguous slice of the sorted rows, ✗ `np.add.at` (4.8 s of a 7.2 s fit). Same
  clusters as before.

- **`ravel db prepare`: indexes at once, and two checks that were scans.** The bulk btrees,
  RUM and BM25 are built on a pool of connections, longest first (`--index-workers`, default
  3: each may take `maintenance_work_mem`), ✗ one after another: 507 s of fr_legi's 1,525 s
  load. A btree that fails still fails the load. The join check is settled by the merge's own
  row count instead of a second scan of both staging tables (55 s on fr_legi), and the layout
  the load built in its own transaction is not checked again by two anti-joins over `chunks`
  (270 s on fr_legi).

- **The load's merge, 92 s to 8 s on de_gii.** `tsv` is no longer a GENERATED column: one
  backend computed it inside the merge, 75% of its time. The load computes it first in a
  `CREATE TABLE AS` on the server's parallel workers (step `text vectors`); an existing
  schema's generated column is converted in place (`DROP EXPRESSION`, values kept). The merge
  ANALYZEs the staging tables (unanalyzed, the planner guessed 8x their rows and joined by
  sorts that spilled to disk), with 1 GB `work_mem` and lz4 TOAST compression. The GIN index
  on `tsv` is built only where RUM cannot be: Vera reads it only without RUM. de_gii, fresh
  schema: 183 s to 83 s in all.

- **`ravel bundle build` links its shards instead of copying them.** A bundle's shards are
  the workspace's, byte for byte; copying them put `std`'s 17 corpora on the disk twice
  (about 35 GB). Hard links on one volume, a copy across volumes (`bundle.writer.link_or_copy`,
  now shared with `relabel` and the bench, which each had their own).

- **`ravel db prepare`: the routed layout from the staged vectors.** `chunk_vectors` was
  rebuilt after the load by reading `chunks.dense` in cluster order, and a 2 KB vector lives in
  TOAST: one random read per vector, 7,017 s of fr_jorf's 5.6-hour load (2.58M chunks). The
  load now stages vectors inline (`STORAGE PLAIN`) and builds the layout from them, sorted,
  in its own transaction; `prepare` only checks it, and rebuilds from `chunks` when it is not
  exact (a schema several corpora share). de_gii: 183 s to 168 s on an empty schema.
- **`ravel bundle build --base-url`**, passed on by `ravel build` and `ravel update`: the
  canary is embedded by the endpoint that embedded the corpus, ✗ a second in-process copy of
  the model beside it on the one GPU.
- **`ravel sources archive`** reports progress while it lists the sources, too.

- **`ravel sources archive`: progress, an upload deadline, a stall dump.** fr_legi's
  backup looked hung twice on 2026-12-12; once it was packing at 2 MB a minute on a disk a
  database rewrite held. It now reports every 10,000 files hashed or packed, so starved
  and hung look different. A shard's upload gets a deadline (`--upload-timeout-s`, 600 s
  plus 1 s a MB) and is sent again (`--retries`, 2), since an upload on a connection the
  server closed never returns. With no progress for `--stall-dump-s` (900 s), every
  thread's stack goes to stderr.

- **`ravel publish --reuse-staged`**: upload the staging a finished export left, without
  exporting again. fr_jorf's export took over an hour and its upload then failed on one
  network error; a retry no longer pays for the export. Refused when the staging holds no
  `data/` and `sources/`.

- **`ravel sources archive` / `ravel sources restore`**: a corpus's raw sources as zstd
  tar shards on a remote (`hf://datasets/<owner>/RAW_<ID>`, created private), each indexed
  by sha256 and counted stored only once read back whole; incremental. `restore` writes
  back only missing files, checked by sha256, so the next `sources fetch` takes only the
  gap. Neither deletes a source (`CLAUDE.md` §5.8). `--public` writes the README the
  sources' open licences ask of a copy (source, licence, unmodified), from the dataset
  card (`--card`); it is refused without a licence.

- **`fetch.offset_base`** (`json_api`): the offset of a listing's first item. The Diet
  record's API numbers items from 1 (`startRecord=1`) and refuses 0.

- **A table row too long for one chunk is cut at sentence ends**, where the profile asks
  (`params.long_rows: sentences`, se_riksdagen): its widest cell becomes continuation rows
  under the same header. The Riksdag's committee minutes hold a whole deliberation in one
  `§` cell; 21 of 1,536,957 chunks were 4,129 to 8,172 tokens. Opt-in, and a new param,
  so no other corpus's chunk key moves.

- **A table cell's span is read as a browser reads it**: its leading digits, else 1. JORF
  prints `colspan="NaN"`, and three texts of 2014 failed whole on `int()`.
- **A blank line in preformatted text ends a paragraph** (dialect `document.preformatted`,
  `riksdagen@1.1`). The Riksdag's older committee reports and snabbprotokoll hold their
  whole text in `<pre>`, hard-wrapped, and were read as one block: 5,060 se_riksdagen
  chunks were over the 4,096 budget, `bet 2001/02:FiU1` one of 236,193 tokens, and the
  embedder reads 8,192. ! A dialect's content is not in the extraction key, only its
  ref: a change that alters what it reads is a new version, as here.
- **The side lane yields after its next batch, ✗ at the end of its window.** A window of
  fr_juri's court decisions takes ~40 minutes, and se_riksdagen, queued meanwhile, waited
  for it. Every landed batch, and every request in flight, is kept in the checkpoint.
- **A resume skips a finished document without opening its file.** The probe read and
  scored every file before the done check, so a resumed se_riksdagen build re-read its
  381,255 finished files and fr_jorf its 1.28M, 15 minutes and more with nothing written.
  With a fixed profile the key is known from the scan alone (`Extraction._settled_unread`).
- **Signals are computed once and kept as they go:** a whole sidecar carries `_done.json` and
  a rebuild skips it (fr_juri's took 34 minutes on every `build`), and each task's part is
  kept in `.parts/` as it lands. **The sparse fit keeps each shard's counts** in `.fit/`.
- **A resume reads no file it already hashed** (`runtime.hashcache`, `state/<corpus>/hashes.db`):
  the source scan and the linked-text check keep each file's digest with its size and time,
  written as they go. fr_jorf re-read 1.28M files and its texts' members, ~85 minutes, on
  every resume, and a stop kept none of it.
- **The GPU is found through the driver** when torch is a CPU build, so the embed worker
  beside docker vLLM gets the card's profile (4 requests in flight), ✗ the CPU estimate.
- **Chunking and extraction seal at least every 30 s** (`seal_seconds`), between documents, and
  a document's chunks are never split across two shards (`ShardWriter.make_room`): a stop
  loses at most 30 s of work, ✗ everything since the last 200,000-chunk seal, and never
  leaves a document half written.
- **No embedded vector is lost to a stop.** Inside a window not yet sealed, every batch is
  written to disk as it lands (`embed.run.Checkpoint`) and a resumed window embeds only what
  is missing. fr_juri had lost 7,776 vectors, ~35 minutes of GPU, stopped inside its first
  window (2026-12-06).
- **Four requests in flight to vLLM on the laptop card** (`serving_concurrency` in the
  hardware profile): one at a time left the engine idle in 16% of fr_juri's intervals.
- **The embed queue has a side lane** (`queue side`, `queue add --side`): a slow corpus
  embeds only while nothing else is ready, and yields at a window boundary, keeping what
  it sealed, when another corpus becomes ready.
- **The chunking standard is enforced by the build** (`registry/standard.yaml`): `build`,
  `chunk` and `trial` refuse a corpus that is not 4,096 / 8 / 0 or embeds at other than
  8,192, and a profile missing from the registry is an error, ✗ the old 512 / 16 defaults.
- **XML dialects state two table rules** (`tables.running_header`, `tables.inline_cells`):
  a page's running header set as a table is dropped and counted, and a table of a few
  cells is read as a paragraph. Riksdagen states both: a sample of 66 documents chunks
  into 661 chunks, was 1,817 (`docs/sources/SOURCE_SE_RIKSDAGEN.md` §6).

## 0.1.0 · 2026-12-06

The first release: the whole local pipeline, from a publisher's bulk source to a database
Vera serves, on one machine, resumable at every stage and using every core it has.

**What it has built.** 15 corpora from 14 publishers, 5,518,277 chunks, each published as
`Azzindani/<NAME>` on the Hugging Face Hub with its embeddings and a dataset card, and
served by Vera from one database (`README.md`, `docs/project/PROGRESS.md`).

**The pipeline** (`CLAUDE.md` §6, `docs/pipeline/PIPELINE.md`):

- **Fetch** from a publisher's declared bulk source only, never a crawl: `archive_index`,
  `archive_url`, `listing`, `json_api` (cursor and page paging, newest edition per item),
  `sparql`, `github`, `govinfo_cfr`, `govinfo_tree`, `ecfr`, `local`, each document citing
  its own address. Resumable; a snapshot list pins what a corpus is.
- **Extract** to one canonical document format: XML through per-publisher dialects written
  in YAML (linked documents assembled from their files and identified by all of them),
  PDF through docling (with a VLM lane for damaged pages) or natively, text, HTML and
  markdown. A document that states it holds nothing is recorded `empty`, ✗ failed.
- **Chunk** by profile (`unit`, `markup`), one standard for every corpus
  (`docs/pipeline/STANDARD.md`), CJK counted by character.
- **Signals** (citations, defined terms, amendment history, paragraph designations) and a
  **BM25 vocabulary** with a sparse vector per chunk.
- **Embed** through the docker vLLM server, checked against the model's reference by
  `ravel verify-backend` first; corpora queued and embedded one at a time
  (`ravel build --queue`, `ravel queue run`).
- **Bundle**: parquet shards and a manifest pinning the model, instructions, pooling,
  chunker and source hashes; `failed.jsonl` and `empty.jsonl` alongside.
- **Database**: `ravel db prepare` into a schema of a shared Postgres (clusters, vectors in
  cluster order, provenance guard, BM25 and RUM indexes, canary); `ravel db calibrate`
  writes the domain gate.
- **Publish** to the Hub with a card (`ravel publish`, `ravel publish-card`); a new
  snapshot as a delta that reuses vectors by text (`ravel update`).

**How it runs:**

- **Resume is the execution model.** A content-addressed ledger records what is done; a
  killed run resumes with no work lost. A resume skips what is done, empty or
  quarantined, and checks a linked text by hashing the files it read, ✗ reading it again.
- **Every CPU stage in worker processes** (`CLAUDE.md` §5.21): scan, extract, chunk,
  signals and sparse; each worker reads and writes its own shards, and the output is the
  same at any number of workers. `RAVEL_WORKERS` or a corpus's `workers` sets the count;
  `ravel bench-workers` measures it.
- **Corpus knowledge is data**: a new publisher is a corpus YAML, a profile and a dialect
  (`docs/sources/ADDING_A_SOURCE.md`); published registry files are frozen by test.
- CI: ruff, `mypy --strict`, the suite on three platforms, generated SQL against real
  pgvector.

**Not yet** (`docs/project/PROGRESS.md`): OCR for scanned pages (deferred documents are
counted, ✗ read), scoring tables for Vera's metadata prior, the MCP authoring server and
HTTP parse service, remote working state for rented GPUs.
