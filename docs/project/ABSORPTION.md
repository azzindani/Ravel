# ABSORPTION.md — what the incumbent corpus taught

Before Ravel, Indonesia's regulations were served from a corpus built by notebooks
(`06_ID_Legal`, 748,558 chunks, an 11 GB SQLite). A survey in 2026-09 measured it and the code
that built it. That corpus is retired: Indonesia is now rebuilt by Ravel from the
regulations' markdown (`id_reg_markdown`, 1,286,238 chunks, `SOURCE_ID_REG_MARKDOWN.md`),
served in Vera's `std`. What stays is each defect and
**the rule it left**, cited across this repository by section number. The numbers below
describe the incumbent; nothing here describes a corpus Ravel built.

---

## 1. The corpus existed, and was larger than assumed

748,558 chunks over 16,381 regulations, 31 types, 1024-dim vectors, 20K-dim tf-idf and 30 KG
columns per chunk. Mostly regional law: Perda Kabupaten 261,899, Perbup 109,002, `Unknown`
79,764, Undang-Undang 39,129. **Rule:** size a design from a count, ✗ an assumption.

## 2. Its sources survived

The source zips (`Azzindani/ID_REG`) and the enriched corpus (`Azzindani/ID_REG_KG_2511`) are
on the Hugging Face Hub. A rebuild from sources was possible, so it was chosen.

## 3. Its defects, measured

`source_url` absent from **100%** of rows; `chapter = 'N/A'` 18.8%; `regulation_type =
'Unknown'` 10.7%; bodies under 40 characters 6.8%; `UndangUndang` with its hyphen lost 4.3%;
`enacting_body` holding the subject clause or a page header 3.8%. One defect in many
costumes: an extractor emitted a flat string and regexes cut fields out of it. 21% of the
`Unknown` types were recoverable from other fields; 8.4% of the corpus was not, anywhere but
the PDF. **Rule:** provenance cannot be back-filled; it is captured at chunk creation or the
chunk does not exist (`CLAUDE.md` §5.3, §7.4).

## 4. The parser was written for one ministry

Its metadata regex matched only *Peraturan Menteri Keuangan*: 3.0% of what it was pointed at,
in a corpus that is 0.006% ministerial regulation. The general vocabulary already existed in
`06_ID_Legal/core/legal_vocab.py`; it never reached the parser, because one lived in a
notebook and the other in the app. **Rule:** corpus knowledge is data in `registry/`, never a
regex in Python (`CLAUDE.md` §5.12).

## 5. The better chunker was not the one used

A parser that produced pasal → ayat → huruf with a `full_reference` on every unit (and a
`source_file` on every row) existed; the shipped corpus was pasal-level with no provenance.
**Rule:** structure and identity are separate keys of one profile, and the granularity is a
variant to measure, ✗ a default.

## 6. The knowledge-graph layer was never closed

Per-chunk entities and cross-references existed; `kg_pagerank` and degree centrality were
NULL in every row, because a whole-corpus graph was bolted onto a per-chunk pass and never
had a moment when it was complete. **Rule:** a whole-corpus artifact runs after every input
exists (`CLAUDE.md` §3); `src/enrich/entities.py` produces edges and stops there.

## 7. Verdicts

| source | verdict |
|---|---|
| `legal_vocab.py` | ported as data (`registry/`) |
| `pre_embed/sparse.py` | ported: one BM25 vocabulary fitted over the whole corpus, saved and hashed. The incumbent's tf-idf was fitted per 1,000-row batch: ~1,000 vocabularies that looked healthy |
| `pre_embed/batching.py` | ported as-is: `src/runtime/batching.py` |
| `pre_embed/ingest.py` | invariants ported (manifest, progress, round-trip gate), code rewritten |
| the GPU extraction notebooks | runtime knowledge ported (`src/runtime/`) |
| the KG regexes | shape kept, patterns replaced: they required `No.` where Indonesian writes `Nomor` and caught 3 of 8 realistic citations |
| the NER notebooks | dropped: zero-shot classification over news, ✗ legal NER |
| serving code (~50K lines) | dropped: Vera's territory |

## 8. Stack corrections

docling became the extraction harness for PDFs (`docling_pdf`), Postgres text search for
Indonesian is `indonesian` ✗ `simple`, BM25 is computed by Ravel and carried with the corpus,
and Vera's hand-written schema was replaced by one generated from the manifest
(`src/bundle/schema.py`).

## 9. The real PDFs (56 documents)

92% had a text layer; structure markers were 2.7% bold and 58% centred, so typography cannot
find headings. Native extraction runs at ~28 pages/s on one core. **Rule:** headings come from
profile patterns over canonical blocks (`EXTRACTION.md` §4b).

## 10. The encoder

The incumbent's 1024 dims are Qwen3-Embedding-0.6B. It is the model of every corpus Ravel has
built since (`registry/embedders/`).

## 11. The embedding run that never applied its instruction

The run that built the incumbent defined Qwen3's instruction helper and never called it, so
documents and queries could sit in different regions of one space with no error anywhere.
Two encoders in the same workspace also disagreed on `padding_side`, which decides which
position last-token pooling reads. **Rule:** instruction style, the instruction strings,
pooling and padding side are in the manifest, and a backend is verified against the
reference before a chunk is embedded (`EMBEDDING.md` §1, `EMBED_VERIFICATION.md`). Measured
on Vera's side (§19.1): the stored space ranked the right answer at median 857, against 1.

## 12. Profile coverage

The profile's 22 types already matched 99.8% of typed rows; a 90-type wish list was not
imported, and the measured tail was. `SURAT EDARAN` is excluded on purpose: guidance, ✗ a
binding instrument. **Rule:** add what the corpus contains, measured; a wider match is a
wrong identifier waiting to happen.

## 13. The eval set is Vera's

Vera's hand-labelled questions (`dev_tools/eval/`) are the eval: written by reading the clause
and phrasing the question without its words. A template generator that writes questions from
the answer is circular and is not used (§18.4).

## 14. Where nothing was found

Fine-tuning, serving, UI and scraping notebooks: out of scope. The document-AI model zoo is a
list of candidate OCR/VLM backends, ✗ absorbed.

## 15. The corpus was damaged by its own extractor

`force_full_page_ocr=True` re-OCRed pages that had a good text layer, eight documents out of
eight compared, with every docling and Tesseract logger disabled. **Rule:** read the text layer
when it is good, and never silence an extractor's errors.

## 16. "Has a text layer" is not "has a good text layer"

300 sampled PDFs: clean text 80.3%, present but damaged 13.3%, none 6.3%. **Rule:** route on
measured quality, three ways (`src/extract/quality.py`), ✗ on coverage.

## 17. Corrections the survey made to itself

Two verdicts reversed after the artifacts were read (the NER notebooks; "nothing legal
exists"). **Rule:** date the artifact before believing the code.

## 18. The production lineage

- **18.1** Lab notebooks outnumber production code and look exactly like it; the files that
  built the corpus were identified by their dates and parameters.
- **18.2** §11 holds in the file that actually built the corpus.
- **18.3** §15's damage predates the configuration first blamed for it by five months; the
  real fault was an earlier extractor with OCR on and logging off.
- **18.4** A QA generator that writes questions from their answers is circular. Real
  questions come from people (Vera's labelled sets).

## 19. Vera's side, and a gate that could only pass

- **19.1** The unapplied instruction cost the dense arm everything: 2.6% Recall@5, weight 0
  for months, until Vera re-embedded the corpus.
- **19.2** A round-trip gate comparing a backend against itself scored 0.999992 and certified
  a broken space. `check_independent_backends` now refuses a comparison whose two sides are
  the same implementation. **Rule:** a validator must be able to fail (`CLAUDE.md` §5.15).

## 20. Defects the design surfaced in this repo

- **20.1** k-means by Euclidean distance on unit vectors assigned 5% of rows to a cluster
  cosine routing would not probe. The metric is derived from the embedder's `normalize` and
  hashed with the centroids.
- **20.2** The generated schema built its indexes before the load; schema and indexes are
  now rendered separately, in order.
- **20.3** A legacy Windows console killed the CLI on one character; streams are UTF-8.
- **20.4** The citation graph makes coverage computable: the share of citations whose target
  is in the corpus. An identifier held by two documents makes no edge.

## 21. Rebuild, ✗ salvage

Three defects could not be repaired in place: no `source_url`, 10.7% unknown types, and no
canonical intermediate to re-chunk from. Indonesia was rebuilt by Ravel, with provenance on
every chunk, and the rebuild is what Vera serves.
