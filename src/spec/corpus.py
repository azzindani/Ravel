"""Corpus definitions: what to build, from where, with which profile.

A profile describes a *kind of document* (`PROFILES.md`). A **corpus** describes a
concrete body of them: where the files are, where they authoritatively live, which
profile to apply, and what tolerance for failure is acceptable.

Profiles are reusable across corpora; corpora are not reusable at all. Keeping them
in separate files means a second Indonesian corpus reuses `id_regulation@1.0` without
copying a line of it.
"""

from __future__ import annotations

import hashlib
import json
import re
import string
from pathlib import Path
from typing import Any, Literal, Self

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from runtime.shards import MAX_BLOCKS, MAX_DOCS
from spec.models import QualitySpec


def _digest(payload: Any) -> str:
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(canonical.encode()).hexdigest()[:16]


class Base(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SourcesSpec(Base):
    root: str
    include: list[str] = Field(default_factory=lambda: ["**/*"])
    skip_hidden: bool = True
    scan_workers: int = Field(default=8, ge=1, le=64, exclude_if=lambda v: v == 8)
    """Files hashed at once by the scan. Packaging, ✗ content: the hashes and their order
    are the same at any width. ! Hashing small files is bound by opening them, ✗ by
    reading them: 20,000 KALI files hashed at 80 files/s one at a time and 592 at 8, on
    this Windows laptop beside two other extractions. At 80, fr_juri's 1.19M decisions
    spent four hours being hashed before the first was extracted."""
    snapshot: str | None = None
    """A snapshot list under `root` (relative paths, one per line) that the scan reads
    instead of walking: `current.txt`, written by `ravel sources fetch`. A fetched mirror
    keeps every edition it ever downloaded, and a corpus is built from one of them."""
    snapshots: list[str] = Field(default_factory=list)
    """Several snapshot lists read as one, each under `root`, and each naming paths relative
    to its own folder: `CFR/current.txt` names `2026/title-1/...`, read as
    `CFR/2026/title-1/...`. For a corpus composed of other corpora's fetched folders
    (`us_federal`: the CFR and the Federal Register under one govinfo root), each of which
    keeps the edition its own fetch chose. ✗ beside `snapshot`."""

    @model_validator(mode="after")
    def _one_kind_of_snapshot(self) -> Self:
        if self.snapshot and self.snapshots:
            raise ValueError("sources: snapshot or snapshots, not both")
        return self

    def listed(self) -> list[str] | None:
        """The paths the snapshot lists name, relative to `root`; None when there are none."""
        from sources import read_list

        root = Path(self.root)
        if self.snapshot:
            return read_list(root, self.snapshot)
        if not self.snapshots:
            return None
        paths: list[str] = []
        for name in self.snapshots:
            folder = Path(name).parent.as_posix()
            prefix = "" if folder == "." else f"{folder}/"
            paths.extend(f"{prefix}{p}" for p in read_list(root, name))
        return paths


class IndexSpec(Base):
    """The publisher's own index of an archive's documents (`fetch.kind: archive_url`).

    A table inside the archive, one row per document version, that says which versions are in
    force and where each is published. Ravel decides neither: the rows `where` keeps are the
    snapshot, and each row's `url` column is its citation (`provenance.url_map`).

        index:
          file: all_law_list.csv  # a member of the archive
          where: {未施行: ""}   # in force: the not-yet-in-force flag is empty
          url: 本文URL           # the version's page, as the publisher gives it
          member: '/law/(?P<id>[^/]+)/(?P<version>[^/]+)$'
          document: '{id}_{version}/{id}_{version}.xml'

    `member` reads the row's URL and `document` names the archive member it is. A kept row
    whose member is not in the archive is an error, never a skip.
    """

    file: str
    encoding: str = "utf-8-sig"
    where: dict[str, str] = Field(default_factory=dict)
    url: str
    member: str
    document: str


class RecordsSpec(Base):
    """An archive member that is a collection of documents, ✗ one (`fetch.records`).

    Taiwan's 全國法規資料庫 serves every law in one XML file: `<Laws>` holds one `<Law>` per
    law. Each record is written as a file of its own, so a law is a document, with its own
    `doc_id`, metadata and citation. Which records are kept and where each is published is
    the publisher's, read from the record; Ravel decides neither.

        records:
          member: '*.xml'                    # the unpacked members that hold records
          element: Law                       # the repeated child of the root
          url: LawURL                        # a child whose text is the record's page
          id: 'pcode=(?P<id>[A-Za-z0-9]+)'   # read from the URL; the file is `{id}.xml`
          where: {LawAbandonNote: ""}        # kept: the child's text, stripped, is this

    ! A record is written as its element, re-serialised, in a folder named for the member:
    the text is the publisher's, ✗ its byte layout. The member stays on disk, recorded in
    `fetch.jsonl`. Two kept records with one id, or one with no URL or id, stop the fetch:
    the snapshot would quietly lose a document.

    A `.json` member holds its records in a list: `element` is the list's key, or `.` when
    the member is the list itself; `url` and `where` name a record's keys, and each record is
    written as `{id}.json` (France's BOFiP, one file of 9,196 documents).
    """

    member: str
    element: str
    url: str
    id: str
    where: dict[str, str] = Field(default_factory=dict)

    @field_validator("id")
    @classmethod
    def _has_id(cls, value: str) -> str:
        if "(?P<id>" not in value:
            raise ValueError("fetch.records.id needs a (?P<id>...) group")
        re.compile(value)
        return value


class FetchSpec(Base):
    """A publisher's bulk listing, and which of its files make the corpus
    (`SOURCE_US_CFR.md` §2).

    ! Not a crawler. `listing` is a machine-readable index the publisher maintains, and
    every file fetched is one it names, saved under the publisher's own path below
    `files`; `follow` reads only further pages of that index. That is what makes `files`
    the provenance root: the loader refuses a corpus whose `files` is not its
    `provenance.base_url`.
    """

    kind: Literal[
        "govinfo_cfr",
        "ecfr",
        "github",
        "archive_index",
        "archive_url",
        "listing",
        "govinfo_tree",
        "sparql",
        "json_api",
    ]
    listing: str
    """`govinfo_cfr`: the bulk JSON root (`.../bulkdata/json/CFR`). `ecfr`: `titles.json`.
    `github`: the repository's API URL (`https://api.github.com/repos/owner/name`).
    `archive_index`: a web server's directory index of dated archives
    (`https://echanges.dila.gouv.fr/OPENDATA/LEGI/`). `archive_url`: the one URL that serves
    the publisher's current archive (e-Gov's `bulkdownload?file_section=1`). `listing`: an
    index the publisher keeps of every file (Germany's `gii-toc.xml`), read by `links`.
    `json_api`: a paged JSON listing of every document (`limit`/`offset`), each item naming
    the document's id and the date of its current text (Spain's BOE consolidated laws)."""
    files: str
    """URL prefix of the files; their path below it is their path below `sources.root`.
    `github`: `https://raw.githubusercontent.com/owner/name/`, below which each file is
    `<commit>/<path>`: the citation names the exact commit the bytes were read at."""
    edition: str = "latest"
    """`latest` (newest edition of each title), a year (`govinfo_cfr`) or a date (`ecfr`).
    `github`: `latest` (the default branch's head) or a commit sha."""
    paths: list[str] = Field(default_factory=list)
    """`github`: the repository paths that make the corpus, as globs (`eng/acts/*.xml`).
    `archive_index`: the archive members unpacked, as globs
    (`legi/global/code_et_TNC_en_vigueur/*`). `govinfo_tree`: the files, as globs on their
    path below `files` (`2025/*/FR-*.xml`), which is also the edition."""
    archive: str | None = None
    """`archive_index`: the archive's file name, as a regex whose `edition` group dates it
    (`^Freemium_legi_global_(?P<edition>\\d{8}-\\d{6})\\.tar\\.gz$`). `edition: latest` takes
    the newest the index lists."""
    documents: list[str] = Field(default_factory=list)
    """`archive_index`: the unpacked members that are documents, as globs, written to the
    snapshot. The others are read only through a document's links (`legi@1.0`). Empty:
    every member unpacked."""
    newest: str | None = Field(default=None, exclude_if=lambda v: v is None)
    """A regex over an unpacked member's file name with a `group` and an `edition` group: of the
    documents of one group only the newest edition is written to the snapshot. The IRS lists a
    section twice when its restricted text has an edition of its own
    (`irm04-002-005--2017-06-15.xml` beside `…--2025-07-25.xml`). ! A name it does not match
    fails. Left out of the dump while unset."""
    links: str | None = None
    """`listing`: a regex whose `url` group is each file the index names
    (`<link>(?P<url>[^<]+)</link>`). A relative match is read against `files` (Lovdata's
    JSON names `gjeldende-lover.tar.bz2`). Every match must lie under `files`."""
    follow: list[str] = Field(default_factory=list)
    """`listing`: regexes whose `url` group names a further page of the same index, read
    and searched like the first: an index the publisher serves in pages
    (legislation.gov.uk's Atom feed links one feed per year, each paged by `rel="next"`).
    Each page is read once, `delay_s` apart. ! With a dated `edition`, each page read is
    kept under `listing/<edition>/`, and a rerun reads it from there: a crawl at
    `Crawl-delay: 5` resumes without reading a thousand pages again."""
    suffix: str = Field(default="", exclude_if=lambda v: not v)
    """`listing`: the file name suffix a listed URL is saved with, when the publisher serves
    pages at addresses that have none (`/founding-docs/amendments-11-27` -> `.html`). The
    page is cited at its own address (`provenance.url_map`). ! Left out of the dump while
    empty, so declaring it changes no corpus's `config_hash`."""
    archives: dict[str, str] = Field(default_factory=dict, exclude_if=lambda v: not v)
    """`archive_url`: further archives of the same collection, name -> URL, each fetched and
    read like `listing`'s (Taiwan serves its laws and its orders as two). `archive_index`:
    further indexes, name -> the index's URL, each read with the same `archive` pattern and
    its archive downloaded from that index (DILA's five case-law collections). ! Left out of
    the dump while empty, so declaring it changes no corpus's `config_hash`."""
    records: RecordsSpec | None = Field(default=None, exclude_if=lambda v: v is None)
    """`archive_url`: a member holding many documents, split into one file per record."""
    index: IndexSpec | None = None
    """`archive_url`: the publisher's index of the documents in the archive, which picks the
    snapshot and gives each document's citation."""
    queries: list[str] = Field(default_factory=list)
    """`sparql`: SELECT queries run against `listing`, each binding `?url` (a file below
    `files`), `?group` (the document it is a version of) and `?edition` (which version, as a
    string that sorts oldest first), and each ending in `ORDER BY`: the fetcher pages them
    with `LIMIT page_size OFFSET n`. ! The first query names the groups the corpus holds;
    a later one only offers newer editions of those groups, and the newest edition of each
    is what is fetched. For EUR-Lex: the acts in force, then their consolidations."""
    page_size: int = Field(default=10000, ge=1)
    """`sparql`: rows per page. Virtuoso, behind most public endpoints, caps a result at
    10,000."""
    lookback: int = Field(default=3, ge=1)
    """Editions searched back from the newest for a title the newest does not hold."""
    titles: list[int] = Field(default_factory=list)
    """Empty: every title the listing has."""
    delay_s: float = Field(default=1.0, ge=0)
    """Pause after each download, per worker."""
    concurrency: int = Field(default=1, ge=1, le=16)
    """Downloads at once. 1 for a publisher API that rate-limits (govinfo, the eCFR); a CDN
    serving static files (raw.githubusercontent.com) takes more."""
    timeout_s: float = Field(default=300, gt=0)
    retries: int = Field(default=3, ge=0)
    user_agent: str = "ravel-fetch/1.0"
    x509_strict: bool = Field(default=True, exclude_if=lambda v: v)
    """`false` drops only Python 3.13's `VERIFY_X509_STRICT` for this corpus: the chain, the
    expiry and the hostname are still verified. ! law.moj.gov.tw's certificate has no Subject
    Key Identifier (2026-12-05), which curl and browsers accept and 3.13 refuses. Left out
    of the dump while `true`, so it changes no corpus's `config_hash`."""
    accept: str = "*/*"
    """The `Accept` header a file is downloaded with. ! A publisher API that negotiates its
    format answers `*/*` with an error body, under HTTP 200 (the BOE's)."""
    items: str | None = None
    """`json_api`: where a listing page keeps its items, as a dotted path (`data`). A page
    holding one item as an object, ✗ a list (JSON converted from XML), holds that one."""
    id_field: str | None = None
    """`json_api`: the item field that is the document's id (`identificador`), a dotted path
    into the item (`Data.Metadaten.Technisch.ID`)."""
    edition_field: str | None = None
    """`json_api`: the item field that dates the document's current text
    (`fecha_actualizacion`, a dotted path like `id_field`), a string that sorts oldest
    first. A new value is a new file: the fetcher never overwrites, so each edition is kept
    under its own path."""
    item_url: str | None = None
    """`json_api`: the document's URL, a template on `{id}` and `{edition}`, under `files`."""
    item_path: str | None = None
    """`json_api`: where the document is saved below `sources.root`, a template on `{id}` and
    `{edition}` (`{id}/{edition}.xml`). Its URL is kept in `provenance.url_map`."""
    item_page: str | None = Field(default=None, exclude_if=lambda v: v is None)
    """`json_api`: the page the publisher shows a reader for the document, a template like
    `item_url` and under `files`, cited in its place when `item_url` answers data: GOV.UK
    serves `/api/content/<path>` as JSON and the same text at `/<path>`. `fetch.jsonl` keeps
    the address the bytes came from. ! Left out of the dump while unset."""
    limit_param: str = "limit"
    offset_param: str = "offset"
    """`json_api`: the listing's paging parameters; `page_size` items a page."""
    paging: Literal["offset", "page", "cursor"] = "offset"
    """`json_api`: what `offset_param` counts. `offset`: items skipped (the BOE's
    `offset=1000`). `page`: the page, from 1 (Austria's RIS `Seitennummer=2`). `cursor`: no
    offset; each page after the first is asked for with `cursor_param` set to the last
    item's cursor (Finlex's `lastSeen=/akn/fi/act/statute-consolidated/1920/100/fin@`)."""
    offset_base: int = Field(default=0, ge=0, exclude_if=lambda v: not v)
    """`json_api`, `paging: offset`: the offset of the first item. 0 counts items skipped
    (the BOE's); 1 numbers them from 1 (the Diet record's `startRecord=1`, which refuses 0)."""
    cursor_param: str | None = Field(default=None, exclude_if=lambda v: v is None)
    """`json_api`, `paging: cursor`: the parameter the next page is asked for with."""
    cursor_pattern: str | None = Field(default=None, exclude_if=lambda v: v is None)
    """`json_api`, `paging: cursor`: a regex with a `cursor` group over the last item's
    `id_field`; the whole value when unset."""
    id_pattern: str | None = Field(default=None, exclude_if=lambda v: v is None)
    """`json_api`: a regex with an `id` group over `id_field`, when the field is a URL
    (`.../statute-consolidated/1920/100/fin@` -> `1920/100`). An id may be several
    `/`-separated segments, each one safe as a file name. An optional `edition` group dates
    the item when `edition_field` is unset: Finlex lists every version of a statute,
    `.../2001/55/fin@20150418` to `.../2001/55/fin@20160448`, and the newest is fetched."""
    item_skip: str | None = Field(default=None, exclude_if=lambda v: v is None)
    """`json_api`: a regex over `id_field`; a listed item it matches is not fetched. Finlex
    lists each version in Finnish and in Swedish (`.../swe@20160448`), and a corpus is one
    language. ! Left out of the dump while unset."""
    page_size_value: str | None = None
    """`json_api`: what `limit_param` is sent as, when the API names its sizes: RIS takes
    `DokumenteProSeite=OneHundred` for a page of 100. Empty: `page_size` itself."""
    listings: list[str] = Field(default_factory=list, exclude_if=lambda v: not v)
    """`json_api`: further listings of the same collection, each paged and read like
    `listing`. RIS lists one court at a time (`Judikatur?Applikation=Vwgh`), and a corpus of
    a country's case law is several. An id listed twice keeps its newest edition. ! Left out
    of the dump while empty, so declaring it changes no corpus's `config_hash`."""
    item_fields: dict[str, str] = Field(default_factory=dict, exclude_if=lambda v: not v)
    """`json_api`: further fields of `item_url` and `item_path`, name -> a dotted item field
    (`court: Data.Metadaten.Technisch.Applikation`), each value safe as a file name. RIS
    files a decision under its court, `Dokumente/Vwgh/<id>/<id>.xml`, which only the item
    says. ! Left out of the dump while empty."""


class ProvenanceSpec(Base):
    """Where the sources authoritatively live.

    ! This is the field whose absence cost the incumbent corpus everything. All
    748,558 of its rows have no `source_url`, because the pipeline that built it
    never carried one — and a citation cannot be back-filled (`ABSORPTION.md` §3).

    `base_url` is a real, resolvable location for the exact bytes that were hashed,
    not a guess. `hf://datasets/owner/name/` is a better citation than a portal
    search URL constructed from parsed metadata: the portal link may 404, may point
    at a revised text, and was never verified — while the dataset holds the precise
    bytes whose sha256 is recorded beside them.

    Constructing a plausible URL from a document's own metadata is exactly what
    `CHUNKING.md` §4 forbids. If a corpus genuinely has per-document canonical URLs,
    supply them in a sidecar (`url_map`); do not invent a template that usually works.
    """

    base_url: str
    """Prefix joined with each source's path relative to `sources.root`."""

    url_map: str | None = None
    """A JSONL of {path, url}, below `sources.root`, for sources whose publisher gives each
    document its own URL (`fetch.index` writes it). ! A path the map does not name is an
    error at extraction, never a guess."""

    note: str = ""
    """What `base_url` points at and why it is authoritative. Goes into the bundle."""

    archive_suffix: str | None = None
    """A source unpacked from an archive (`fetch.kind: archive_index`): its path's first
    part is the archive's name without this suffix (`.tar.gz`), and it is cited as the
    archive's member, `<base_url>/<archive>#<member>`. ! The archive is the only URL the
    bytes were read from; no per-file URL is made up for them."""

    @model_validator(mode="after")
    def _plausible(self) -> Self:
        if "://" not in self.base_url:
            raise ValueError(f"base_url must be a URI, got {self.base_url!r}")
        return self

    def url_for(self, relative_path: str, *, root: Path | str | None = None) -> str:
        relative = relative_path.lstrip("/")
        if self.url_map:
            if root is None:
                raise ValueError("provenance.url_map is relative to sources.root; pass root")
            mapped = _url_map(Path(root) / self.url_map).get(relative)
            if mapped is None:
                raise ValueError(
                    f"{relative}: not in {self.url_map} · the publisher's index does not name "
                    "it, and a citation is never made up"
                )
            return mapped
        if self.archive_suffix and "/" in relative:
            archive, member = relative.split("/", 1)
            return f"{self.base_url.rstrip('/')}/{archive}{self.archive_suffix}#{member}"
        return f"{self.base_url.rstrip('/')}/{relative}"


_URL_MAPS: dict[tuple[str, float], dict[str, str]] = {}


def _url_map(path: Path) -> dict[str, str]:
    """`{path: url}` from a url map, read once per version of the file."""
    if not path.is_file():
        raise FileNotFoundError(f"{path}: no url map · run `ravel sources fetch` first")
    key = (str(path), path.stat().st_mtime)
    if key not in _URL_MAPS:
        with open(path, encoding="utf-8") as handle:
            rows = (json.loads(line) for line in handle if line.strip())
            _URL_MAPS[key] = {row["path"]: row["url"] for row in rows}
    return _URL_MAPS[key]


class DoclingSpec(Base):
    """How the `docling` extractor reads a PDF (`EXTRACTION.md` §2b).

    ! Every field here reaches the extractor, so every field is in
    `CorpusSpec.extraction_hash`: change one and the generation changes with it. The
    exception is `LANES`, which decides how many documents read at once.
    """

    clean: Literal["standard", "vlm"] = "standard"
    """Pipeline for a PDF whose text layer the probe scores CLEAN. `standard` keeps the
    born-digital text and adds docling's layout model and TableFormer: reading order,
    tables, headers and footers, at a fraction of a VLM's cost."""

    damaged: Literal["standard", "vlm"] = "vlm"
    """Pipeline for a DAMAGED or ABSENT text layer. `vlm` re-reads the rendered page with
    a vision-language model, so a baked-in OCR layer full of typos is never trusted."""

    vlm_preset: str = "granite_docling"
    """A docling VLM preset (`VlmConvertOptions.from_preset`). granite_docling is the
    successor of SmolDocling, the model ID_REG_Markdown was extracted with."""

    vlm_engine: Literal["auto", "transformers", "vllm", "api"] = "auto"
    """`api` sends pages to an OpenAI-compatible server (`vlm_url`): a vLLM container on
    a rented GPU, the same arrangement as the embedder."""

    vlm_url: str | None = None
    vlm_batch: int = Field(default=1, ge=1)
    """Pages per in-process VLM call. A latency knob, measured per device, never assumed."""

    vlm_concurrency: int = Field(default=8, ge=1)
    """Pages in flight to the `api` server at once: what lets vLLM batch them."""

    vlm_workers: int = Field(default=8, ge=1)
    """Page ranges of one document read at once on the VLM path. 1 reads it whole."""

    vlm_pages_per_call: int = Field(default=4, ge=1)
    """Pages in each range. Measured on the 8 GB laptop with vLLM: 8 workers x 4 pages read
    1.0 s a page, against 1.9 s for docling alone (EXTRACTION.md §2b)."""

    vlm_max_tokens: int = Field(default=4096, ge=256)
    """The longest page the `api` server may write. A page that loops writes to this cap
    and holds its range back; 4,096 is docling's own vLLM preset."""

    vlm_stop_repeats: dict[str, int] | None = None
    """vLLM's `repetition_detection` (`min_pattern_size`, `max_pattern_size`,
    `min_count`), sent with every `api` request: a page whose output ends in the same
    n-gram `min_count` times over is stopped there instead of at `vlm_max_tokens`.

    ! Not `repetition_penalty`, which reweights every token and cost a tenth of clean
    pages (`EXTRACTION.md` §2b): this changes nothing until a loop has already happened.
    The server's own counters on the top-50 run: 747 of 2,500 pages ran to the 4,096 cap
    and wrote 77% of all generated tokens. With `{3, 64, 8}` the 127-page scan read at
    2.06 pages/s against 1.02, pages at the cap 40 -> 1, and 48 clean pages scored the
    same word F1 against their text layer (0.965)."""

    vlm_timeout_s: float = Field(default=180.0, gt=0)
    """Seconds one page may take on the `api` server before docling gives up on it."""

    tables: bool = True
    """TableFormer on the standard pipeline: cells with spans, not flattened text."""

    table_mode: Literal["accurate", "fast"] = "accurate"
    """TableFormer's mode. ! Measured on `Perbup_Sleman_Nomor_42_Tahun_2023.pdf`, 48 pages
    with 42 tables: accurate 0.20 pages/s and 31 tables structured, fast 0.43 and 36; on
    pages without tables the two are equal (`EXTRACTION.md` §2b). Cell accuracy between
    the two is ✗ measured."""

    device: Literal["auto", "cuda", "cpu"] = "auto"
    slow_page_s: float = Field(default=30.0, gt=0)
    """Seconds per page past which a document is flagged `slow` in its warnings. Scaled
    by the page count, so a 400-page regulation is not held to a 10-page budget."""

    images_scale: float = Field(default=2.0, gt=0)

    fallback: bool = True
    """When one pipeline fails on a document, read it once with the other, and say so in
    its warnings."""

    reread_unusable: QualitySpec | None = None
    """When set, a text layer the probe calls CLEAN is judged page by page with this word
    list and these thresholds, and read with the `damaged` pipeline if they call it
    unusable (`QUALITY.md` §2: damaged pages hold half its words or more).

    ! The probe judges characters, never words: control characters, U+FFFD, lost
    spaces. Somebody's old OCR passes all three. `Perbup_Sleman_Nomor_42_Tahun_2023.pdf`
    went to the standard pipeline as CLEAN with `Nornor`, `Lingkw1gan` and annex pages of
    symbol soup, 296 of its 339 pages damaged to the word list, and took 1,766 s on
    TableFormer to keep that text (`EXTRACTION.md` §2b)."""

    standard_lanes: int = Field(default=1, ge=1, le=16)
    """Documents the standard pipeline reads at once, each with its own models.

    ! Hardware, ✗ content: left out of the hash (`LANES`). 1 on the 8 GB laptop, where
    a second copy of the layout and table models starves the VLM server beside it; raise
    it on a card with room, with `extract.workers` at least the lanes summed."""

    vlm_lanes: int = Field(default=1, ge=1, le=16)
    """Documents the VLM pipeline reads at once. Each keeps `vlm_workers` page ranges in
    flight, so the server sees up to `vlm_lanes * vlm_workers * vlm_concurrency`
    requests: raise it with the server's `--max-num-seqs`, never past it, or pages queue
    into their timeout. ✗ in the hash (`LANES`)."""


#: DoclingSpec fields that decide how many documents read at once, never what one says.
LANES = frozenset({"standard_lanes", "vlm_lanes"})


class ExtractSpec(Base):
    profile: str = "generic"
    """Profile ref, or `auto` to let the router choose per document."""

    extractors: list[str] = Field(default_factory=lambda: ["native", "text"])
    """Preference order. The first that `supports()` a document wins."""

    native_text_ratio: float = Field(default=0.9, ge=0.0, le=1.0)
    """Below this share of pages carrying text, a PDF goes to the OCR/VLM path."""

    docling: DoclingSpec = Field(default_factory=DoclingSpec)
    """Read only when `extractors` names `docling`."""

    shard_target_mb: int = Field(default=256, ge=1)
    """Estimated size of a sealed shard on disk. Shapes the artifact, not the run."""

    shard_max_blocks: int = Field(default=MAX_BLOCKS, ge=0)
    """Blocks buffered before sealing, whatever the estimated size. 0 disables.

    ! The bound that actually protects the run. Buffered documents cost far more
    resident memory than the parquet they compress into, so a size target alone will
    happily hold gigabytes before it seals. Lower this on a small box.
    """

    shard_max_docs: int = Field(default=MAX_DOCS, ge=0)
    """Documents buffered before sealing. 0 disables."""

    seal_seconds: float = Field(default=30.0, ge=0, exclude_if=lambda v: v == 30.0)
    """A shard is sealed once its oldest document is this old, between documents: a stop
    loses at most this much work (`ShardWriter.max_seconds`). 0 disables. Packaging."""

    workers: int = Field(default=0, ge=0, le=64)
    """Documents read at once; 0, the default, is `RAVEL_WORKERS`, else half the machine's
    cores (`runtime.parallel.workers_for`). Packaging, ✗ content: not in `extraction_hash`.

    ! For a corpus whose documents wait on different hardware. Docling reads a clean
    PDF on this machine's GPU and CPU and a scanned one on a VLM server; one at a time,
    each sits idle while the other works. Docling reads one document per pipeline at a
    time whatever this says (`DoclingExtractor` lanes), so a worker beyond two only
    waits in line to keep both lanes full. Results are written in file order either way.
    """

    pool: Literal["process", "thread"] = Field(
        default="process", exclude_if=lambda v: v == "process"
    )
    """How `workers` read at once: in processes, the default, since reading a document is
    Python and Python threads run one at a time; or in threads, for an extractor whose
    work waits on other hardware and shares it (docling: one GPU, one VLM server).
    Packaging, ✗ content. ! Left out of the dump while `process`."""

    batch_files: int = Field(default=2000, ge=1, exclude_if=lambda v: v == 2000)
    """`pool: process`: files a worker reads and seals into shards of its own
    (`part-{batch}-NNNNN`). Batches follow the file list, ✗ the workers, so the shards are
    the same whatever `workers` says. Smaller: more batches to share among workers, more
    and smaller shards. Packaging, ✗ content. ! Left out of the dump while 2000."""

    failure_tolerance: float = Field(default=0.02, ge=0.0, le=1.0)
    """Share of documents that may fail before the run is considered broken.

    ! Asserted, never assumed. A bundle silently missing 400 of 30,000 documents is
    the failure this exists to prevent (`LOOPHOLES.md` §3).
    """


_CONFIG_FIELDS = frozenset(
    {
        "max_tokens",
        "min_tokens",
        "overlap_tokens",
        "carry_parent",
        "carry_parent_max_tokens",
        "include_tables",
    }
)


class ChunkSpec(Base):
    """Phase B defaults for this corpus. A variant overrides any of them.

    These sit in the corpus rather than in code because the right chunk size is a
    property of the documents, not of the pipeline: a corpus of one-line clauses and
    a corpus of ten-page sections do not share a budget.
    """

    chunker: str = "heading"
    """Registered chunker id. `unit` for documents whose profile declares citable
    structural units; `heading` for everything else; `token` is the baseline."""

    max_tokens: int = Field(default=512, ge=32)
    min_tokens: int = Field(default=16, ge=0)
    overlap_tokens: int = Field(default=0, ge=0)
    carry_parent: bool = True
    carry_parent_max_tokens: int = Field(default=64, ge=0)
    include_tables: bool = True
    params: dict[str, Any] = Field(default_factory=dict)
    """Chunker-specific settings, passed through and hashed like everything else."""

    shard_target_mb: int = Field(default=128, ge=1)
    shard_max_chunks: int = Field(default=200_000, ge=0)
    """Chunks buffered before sealing. The Phase B counterpart of `shard_max_blocks`;
    a chunk is far lighter than a document, so this number is far larger."""

    seal_seconds: float = Field(default=30.0, ge=0, exclude_if=lambda v: v == 30.0)
    """A shard is sealed once its oldest chunk is this old, between documents: a stop
    loses at most this much work (`ShardWriter.max_seconds`). 0 disables. Packaging."""

    workers: int = Field(default=0, ge=0, le=64, exclude_if=lambda v: v == 0)
    """Documents chunked at once, in processes; 0, the default, is `RAVEL_WORKERS`, else
    half the machine's cores (`runtime.parallel.workers_for`). Chunks are written in
    document order whatever this says. Packaging, ✗ content: ! left out of the dump while
    0, and of every chunk key."""

    def to_config(self, profile: Any = None) -> Any:
        """Engine default < the profile's `pipeline.chunk` < what this corpus states.

        ! "States" means written in the corpus file, which `model_fields_set` knows and a
        default value cannot tell. Without it a corpus that never mentioned `max_tokens`
        would still override its profile with 512.
        """
        from chunk.base import ChunkConfig

        merged: dict[str, Any] = {}
        params: dict[str, Any] = {}
        if profile is not None:
            stated = profile.spec.pipeline.chunk
            merged.update(
                {
                    k: v
                    for k, v in stated.model_dump(exclude={"chunker", "params"}).items()
                    if v is not None
                }
            )
            params.update(stated.params)
        for name in self.model_fields_set & _CONFIG_FIELDS:
            merged[name] = getattr(self, name)
        params.update(self.params)
        return ChunkConfig(**merged, params=params)

    def resolved_chunker(self, profile: Any = None) -> str:
        """The chunker the corpus names, else the profile's, else the corpus default."""
        if "chunker" in self.model_fields_set or profile is None:
            return self.chunker
        return str(profile.spec.pipeline.chunk.chunker or self.chunker)


class EmbedSpec(Base):
    """Which embedder builds this corpus's vectors (`EMBEDDING.md`).

    Everything that changes a vector is required and spelled out, because a manifest that
    records the easy fields and omits pooling, padding side and instruction is the
    incumbent's defect (`ABSORPTION.md` §11). The dimension, batch sizes and shard size live
    here and nowhere in code (`CLAUDE.md` §7.8).
    """

    kind: Literal["local", "api", "hash"] = "local"
    """`hash` is the deterministic test embedder: never use it to score retrieval."""

    id: str = "embedder"
    model: str
    revision: str
    """The manifest's `model_version`: an exact commit, never `main` or `latest`."""
    dim: int = Field(ge=1)
    pooling: Literal["last_token", "mean", "cls"] = "last_token"
    padding_side: Literal["left", "right"] = "left"
    normalize: bool = True
    instruction_style: Literal["none", "prefix", "chat_system"] = "none"
    doc_instruction: str = ""
    query_instruction: str = ""
    max_length: int = Field(default=8192, ge=16)
    dtype: Literal["float16", "bfloat16", "float32"] = "float16"
    """Compute precision. Storage precision is `vector_dtype`."""
    vector_dtype: Literal["float16", "float32"] = "float16"
    device: str | None = None
    hardware: str = ""
    """A hardware profile id, `auto` or empty (= `auto`): batching and device for the machine
    the build runs on, from `registry/hardware/`. Nothing here is part of a vector's identity,
    so changing it never re-embeds anything. The `batch_*` and `device` fields below are the
    fallback for a backend with no accelerator to size for (`api`, `hash`)."""

    base_url: str | None = None
    api_key_env: str = "EMBED_API_KEY"
    provider: str | None = None
    provider_pin: str | None = None

    batch_items: int = Field(default=32, ge=1)
    batch_bytes: int = Field(default=1_200_000, ge=1)
    batch_square: int = Field(default=0, ge=0)
    """Cap on `items * longest_text**2` in bytes (0 = off). Attention memory on a local model
    grows with the square of the length, which a byte budget does not see."""
    batch_tokens: int = Field(default=0, ge=0)
    """Padded-token budget per batch for a local model (0 = by bytes); see `HardwareSpec`."""
    compile: bool = False
    """`torch.compile` the model (dynamic shapes): +14% over eager on the 8 GB card, vectors as
    close to an fp32 run as before (cosine 0.999997). Needs Triton and a C compiler, so it takes
    effect on Linux / in `ravel-job` and is skipped, with a warning, where they are missing."""
    fused_norm: bool = True
    """Run RMSNorm as one fused kernel with an fp32 accumulator (`torch.nn.functional.rms_norm`)
    instead of the reference six-op version. Same maths, ~16% faster on the 8 GB card; vectors
    agree with the reference to cosine 0.99998 and are as close to an fp32 run. Not part of a
    vector's identity."""
    memory_fraction: float = Field(default=0.0, ge=0.0, le=1.0)
    append_eos: bool = False
    """The first Qwen3 corpus recipe: append the tokenizer's `eos_token_id` (`<|im_end|>`)
    after the `<|endoftext|>` the tokenizer already ends a sequence with, so vectors are
    pooled one position past the standard one. Off is the standard recipe. A corpus embedded
    with it on must be QUERIED with it on (a query embedder that closes the sequence once
    gives cosine 0.64 against the same text), and the canary is what proves the two agree."""
    """Cap on the share of GPU memory the process may reserve (0 = no cap). On Windows a card
    that is over-subscribed does not fail: it quietly pages to system memory and runs several
    times slower, so the cap turns that into an out-of-memory the stage can recover from."""
    concurrency: int = Field(default=1, ge=1)
    """Batches in flight at once, for a backend that can take them (`api`: a vLLM, TEI or
    hosted endpoint batches across requests, and one request at a time leaves it idle). Ignored
    by a local model, which owns its GPU. Not part of a vector's identity."""
    shard_rows: int = Field(default=20_000, ge=1)
    """Vectors per shard, sealed whole; inside one, every batch is kept as it lands
    (`embed.run.Checkpoint`), so a stopped run loses only the batches in flight."""

    @model_validator(mode="after")
    def _api_needs_an_endpoint(self) -> Self:
        if self.kind == "api" and not self.base_url:
            raise ValueError("embed.kind 'api' needs base_url")
        return self


class CurrencySpec(Base):
    """Where the publisher records what ended or changed each document (`CURRENCY.md`).

    ! The publisher's own record, ✗ the verb parser of `enrich/relations.py`: the BOE keeps,
    per consolidated law, every later act that repealed or amended it, by id. Read after
    chunking and changing no chunk, so it is outside `config_hash` like a profile's
    `relations:`. One XML document per corpus document, fetched once into a cache.
    """

    url: str
    """The record of one document, `{id}` its publisher id
    (`https://www.boe.es/datosabiertos/api/legislacion-consolidada/id/{id}/analisis`)."""
    id_pattern: str
    """Finds a document's publisher id in its `source_url` (`BOE-A-\\d{4}-\\d+`)."""
    accept: str = "application/xml"
    edge: str
    """The element of one later act (`posterior`): every one in the record is read."""
    target: str
    """Child of `edge` holding the later act's publisher id (`id_norma`)."""
    relation: str
    """Child of `edge` naming what the act did (`relacion`: `SE DEROGA`, `SE MODIFICA`)."""
    text: str = ""
    """Child of `edge` saying to what part (`texto`), kept as the edge's quote."""
    revokes: str
    """Matches a `relation` that ends the document or part of it (`^SE DEROGA$`)."""
    amends: str = ""
    """Matches a `relation` that changes it (`^SE MODIFICA$`)."""
    whole: str
    """Matches a `text` that names no part, so the act ended the whole document
    (`^\\s*,?\\s*por\\b`: `, por Real Decreto Legislativo 2/2015`). Anything else is a
    partial repeal: `partially_revoked`, which the engine labels but never demotes."""
    delay_s: float = Field(default=0.5, ge=0)
    concurrency: int = Field(default=2, ge=1, le=8)

    @model_validator(mode="after")
    def _one_id(self) -> Self:
        if "{id}" not in self.url:
            raise ValueError("currency.url needs {id}, the document's publisher id")
        for name in ("id_pattern", "revokes", "amends", "whole"):
            re.compile(getattr(self, name))
        return self


class ColumnPattern(Base):
    """A value read from one chunk column: group 1 of `pattern`, or the match."""

    column: Literal["article", "identifier", "locator_section", "source_title", "heading_path"]
    pattern: str

    @model_validator(mode="after")
    def _compiles(self) -> Self:
        re.compile(self.pattern)
        return self


class ReferencesSpec(Base):
    """How a chunk names other articles of its own law (`REFERENCES.md`).

    ! Pointers, ✗ ranking: Vera lists them beside a result. Outside `config_hash`, like
    `pages:`: no chunk depends on them.
    """

    patterns: list[str] = Field(min_length=1)
    """A reference (`§§?\\s*(\\d+[a-z]?...)`): group 1, or the match, is the span of numbers."""
    number: str = r"(?:[LRD]\.?\s?)?\d+(?:[.\-]\d+)*[A-Za-z]{0,2}"
    """One number in a span; no capturing group (findall)."""
    elsewhere: str = ""
    """Matched at the text after a reference: if it does, the reference is another law's."""
    amending: str = ""
    """A chunk this matches amends another law (`is amended as follows`, `wird wie folgt
    geändert`) and keeps no references: they are the amended law's."""
    instrument: str = ""
    """Another instrument named in a sentence (`Housing Act 1988`): the sentence's references
    are its, unless it is the document's own (`own`)."""
    this_law: str = ""
    """Matched at the text after a reference (`de esta ley`, `of this Act`): the law's own,
    kept even in a sentence that names another instrument."""
    sentence: str = r"(?<=[.;:])\s+|\n+"
    """Where one sentence ends, for `instrument`."""
    before: str = ""
    """Searched in the text just before one (`(?:法|令)$`): a language that names the law
    first (`民法第七百九条`). A match is another law's."""
    own: ColumnPattern | None = None
    """The document's own abbreviation (`InsO` of `§ 15a InsO`), which `elsewhere` lets by."""
    article: ColumnPattern
    """Where a chunk's own article number is (`article`, `(\\d+[a-z]?)`)."""
    within: ColumnPattern | None = None
    """The part a chunk is in, when article numbers start again in each (Sweden's `5 kap. 3
    §`): a reference that names a part (`(?P<within>…)` beside `(?P<span>…)` in its pattern)
    is that part's, any other the chunk's own part's, or that of the one part in the law
    that holds the number."""
    per_chunk: int = Field(default=8, ge=1, le=50)
    numerals: Literal["as_written", "chinese"] = "as_written"
    """`chinese`: `四十九` is read as `49`. ! tw_law's bodies write `第四十九條` and its article
    column `第 49 條`: as written, 48 of 170,329 chunks named one."""
    document: Literal["doc_id", "regulation_number", "corpus"] = "doc_id"
    """What one law is. `corpus`: every number is the collection's own (HMRC's `BIM45032`
    names one section of all its manuals). ! RIS publishes each paragraph as a document of
    its own, so at_ris groups by its gazette number (`RGBl. Nr. 250/1853`): by `doc_id`, 0 of
    226,993 resolved."""

    @model_validator(mode="after")
    def _compiles(self) -> Self:
        for p in [
            *self.patterns,
            self.number,
            self.elsewhere,
            self.before,
            self.amending,
            self.instrument,
            self.sentence,
        ]:
            re.compile(p)
        if re.compile(self.number).groups:
            raise ValueError("references.number must have no capturing group")
        for p in self.patterns:
            groups = re.compile(p).groupindex
            if groups and ("span" not in groups or not set(groups) <= {"span", "within"}):
                raise ValueError("references.patterns name only (?P<span>) and (?P<within>)")
            if "within" in groups and self.within is None:
                raise ValueError("a (?P<within>) group needs references.within")
        return self


class ChangesSpec(Base):
    """Later documents of another corpus that changed this one's parts (`CHANGES.md`).

    ! A label, ✗ ranking, and ✗ the change itself: Vera tells the reader that a later rule
    changed the part a result is from, and names it. Outside `config_hash`: no chunk depends
    on it. A part is this corpus's `regulation_number` (`29 CFR Part 531`).
    """

    source: str
    """The corpus whose documents record the changes (`us_fr`)."""
    unit: Literal["regulation_number", "doc_id"] = "regulation_number"
    """What one change document is in the source: the Federal Register's `FR Doc.` number,
    ✗ its `doc_id`, which is a whole daily issue."""
    head_chars: int = Field(default=1500, ge=200, le=20000)
    """How much of a change document's first chunk is read for `names` and `action`."""
    names: str
    """A part the change document names: named groups fill `key` (`(?P<title>\\d+) CFR
    Parts? (?P<parts>[^\\n;]+)`); `parts` is a span of `number`s."""
    number: str = r"\d+[a-z]?"
    """One part in the `parts` span; no capturing group (findall)."""
    key: str
    """The target part, from `names`'s groups and `{part}` (`{title} CFR Part {part}`)."""
    action: str = r"ACTION:\s*([^\n]+)"
    """Where the document says what it does: group 1 is the action."""
    counts: str
    """Matched at the action's start: the actions that change a part (`(?:interim )?final
    rule`). A proposed rule or a notice changes nothing."""

    @model_validator(mode="after")
    def _compiles(self) -> Self:
        names = re.compile(self.names)
        for p in [self.number, self.action, self.counts]:
            re.compile(p)
        if re.compile(self.number).groups:
            raise ValueError("changes.number must have no capturing group")
        if "parts" not in names.groupindex:
            raise ValueError("changes.names needs a group named `parts`")
        fields = {*names.groupindex, "part"} - {"parts"}
        try:
            self.key.format(**{f: "x" for f in fields})
        except KeyError as exc:
            raise ValueError(
                f"changes.key names {exc}, which `names` does not capture"
            ) from exc
        return self


class PageField(Base):
    """One field of a page template, read from a document's own column."""

    column: Literal[
        "source_url", "regulation_type", "regulation_number", "year", "doc_id", "source_title"
    ]
    pattern: str = ""
    """Applied to the column: group 1 if it has one, else the whole match."""
    map: dict[str, str] = Field(default_factory=dict, exclude_if=lambda v: not v)
    """Translates the value (`Directive` → `dir`); a value it does not name gives no page."""

    @model_validator(mode="after")
    def _compiles(self) -> Self:
        if self.pattern:
            re.compile(self.pattern)
        return self


class PagesSpec(Base):
    """The publisher's own page for each document, where a person reads it (`PAGES.md`).

    ! ✗ provenance: `source_url` stays where the bytes came from. Outside `config_hash`:
    no chunk depends on it.
    """

    template: str
    """`https://www.boe.es/buscar/act.php?id={id}`: every `{name}` is a `fields` entry."""
    fields: dict[str, PageField]
    verify: int = Field(default=20, ge=1, le=200)
    """Pages fetched at build time, at random; one that does not answer refuses the template."""
    pause_s: float = Field(default=1.0, ge=0.0, le=30.0)
    """Between two checked pages: the publisher's rate limit, ✗ ours."""

    @model_validator(mode="after")
    def _names_match(self) -> Self:
        named = {f for _, f, _, _ in string.Formatter().parse(self.template) if f}
        if named != set(self.fields):
            raise ValueError(
                f"pages.template names {sorted(named)}, pages.fields {sorted(self.fields)}"
            )
        return self


class GateSpec(Base):
    """What the engine's domain gate needs to know about the corpus beyond its floors.

    `ravel db calibrate` writes this into `corpus_meta.gate` beside the floors it measures,
    so a re-calibration keeps it. Nothing here changes a built artifact.
    """

    foreign: list[str] = Field(default_factory=list)
    """Jurisdictions the corpus does NOT cover. Vera refuses a query naming one unless a
    retrieved text names it too, so the corpus's own treaties with them stay answerable
    (Vera `docs/project/ROADMAP.md` Stage 1). Matched as whole words, case-insensitive."""


#: Shared embedder declarations: one vector space, one file (`registry/embedders/`).
EMBEDDERS = Path(__file__).resolve().parents[2] / "registry" / "embedders"


def resolve_embedder(
    block: dict[str, Any], *, where: str, root: Path = EMBEDDERS
) -> dict[str, Any]:
    """`{use: <id>@<version>, ...overrides}` → the registry file's fields, overrides applied.

    ! The reference is replaced before validation, so a corpus's hashes and its embedder
    fingerprint are those of the resolved fields: moving a corpus from a copied block to a
    reference changes neither. An override may only set how the space is run
    (`OVERRIDABLE`): a field that changes the vector is the space itself, and a corpus
    wanting another value wants another registry version.
    """
    ref = str(block["use"])
    path = root / f"{ref}.yaml"
    if "@" not in ref or not path.is_file():
        known = sorted(p.stem for p in root.glob("*.yaml")) if root.is_dir() else []
        raise ValueError(f"{where}: embed.use {ref!r} is not in {root} · known: {known}")
    base: Any = yaml.safe_load(path.read_text(encoding="utf-8"))
    overrides = {k: v for k, v in block.items() if k != "use"}
    if stray := set(overrides) - OVERRIDABLE:
        raise ValueError(
            f"{where}: embed.use {ref} cannot override {sorted(stray)}: they change the "
            "vector, so they are a new registry version, ✗ a corpus setting"
        )
    return {**base, **overrides}


#: The `embed` fields a corpus may set beside `use`: how the space is run, not what it is.
OVERRIDABLE = frozenset({"hardware", "shard_rows", "batch_items", "batch_bytes", "concurrency"})


class CorpusSpec(Base):
    id: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    title: str
    description: str = ""
    sources: SourcesSpec
    provenance: ProvenanceSpec
    fetch: FetchSpec | None = None
    extract: ExtractSpec = Field(default_factory=ExtractSpec)
    chunk: ChunkSpec = Field(default_factory=ChunkSpec)
    embed: EmbedSpec | None = None
    gate: GateSpec = Field(default_factory=GateSpec)
    currency: CurrencySpec | None = Field(default=None, exclude_if=lambda v: v is None)
    pages: PagesSpec | None = Field(default=None, exclude_if=lambda v: v is None)
    references: ReferencesSpec | None = Field(default=None, exclude_if=lambda v: v is None)
    changes: ChangesSpec | None = Field(default=None, exclude_if=lambda v: v is None)

    @model_validator(mode="after")
    def _fetch_is_provenance(self) -> Self:
        # ! A fetched file's path below `files` is its path below `sources.root`, so
        # `files` IS where the bytes came from. Any other base_url would cite a location
        # the bytes were never read from.
        if self.fetch and not self.sources.snapshot:
            raise ValueError("a corpus with fetch: needs sources.snapshot, the list it writes")
        if self.fetch and self.fetch.kind == "github" and not self.fetch.paths:
            raise ValueError("fetch.kind github needs fetch.paths, the files that make it")
        if self.fetch and self.fetch.kind == "sparql":
            if not self.fetch.queries:
                raise ValueError("fetch.kind sparql needs fetch.queries")
            for query in self.fetch.queries:
                if "ORDER BY" not in query.upper() or " LIMIT " in query.upper():
                    raise ValueError(
                        "fetch.queries: each ends in ORDER BY and states no LIMIT, so its "
                        "pages are stable and the fetcher's LIMIT/OFFSET is the only one"
                    )
        if self.fetch and self.fetch.kind == "govinfo_tree" and not self.fetch.paths:
            raise ValueError(
                "fetch.kind govinfo_tree needs fetch.paths, the files that make it"
            )
        if self.fetch and self.fetch.kind == "archive_index":
            if not (self.fetch.archive and "(?P<edition>" in self.fetch.archive):
                raise ValueError(
                    "fetch.kind archive_index needs fetch.archive with (?P<edition>)"
                )
            if not self.fetch.paths:
                raise ValueError("fetch.kind archive_index needs fetch.paths, the members")
            if not self.provenance.archive_suffix:
                raise ValueError(
                    "fetch.kind archive_index needs provenance.archive_suffix: a member is "
                    "cited as the archive's"
                )
        if (
            self.fetch
            and self.fetch.kind in ("archive_index", "archive_url")
            and self.fetch.archives
            and not (self.fetch.index or self.fetch.records or self.provenance.url_map)
        ):
            # `base_url` + the path would cite `cap_1_300_<edition>.zip` or `CASS.tar.gz`:
            # neither is an address the publisher serves.
            raise ValueError(
                "fetch.archives saves each archive under a name or a folder of its own, not "
                "the publisher's: name provenance.url_map, where each member's URL is kept"
            )
        if self.fetch and self.fetch.kind == "listing":
            if not (self.fetch.links and "(?P<url>" in self.fetch.links):
                raise ValueError("fetch.kind listing needs fetch.links with (?P<url>)")
            if not self.provenance.url_map:
                raise ValueError(
                    "fetch.kind listing files a snapshot under its day, so its paths are not "
                    "the publisher's: name provenance.url_map, where each file's URL is kept"
                )
            if self.provenance.archive_suffix and not self.fetch.paths:
                raise ValueError("listed archives need fetch.paths, the members unpacked")
            if any("(?P<url>" not in f for f in self.fetch.follow):
                raise ValueError("fetch.follow needs (?P<url>) in each regex: the next page")
        if self.fetch and self.fetch.follow and self.fetch.kind != "listing":
            raise ValueError("fetch.follow pages a fetch.kind listing index only")
        if self.fetch and self.fetch.kind == "json_api":
            if self.fetch.paging == "cursor" and not self.fetch.cursor_param:
                raise ValueError("fetch.paging cursor needs fetch.cursor_param")
            for name, group in (("cursor_pattern", "cursor"), ("id_pattern", "id")):
                pattern = getattr(self.fetch, name)
                if pattern is not None and f"(?P<{group}>" not in pattern:
                    raise ValueError(f"fetch.{name} needs a (?P<{group}>...) group")
            needed = ("items", "id_field", "item_url", "item_path")
            missing = [n for n in needed if not getattr(self.fetch, n)]
            if missing:
                raise ValueError(f"fetch.kind json_api needs fetch.{', fetch.'.join(missing)}")
            if "{id}" not in (self.fetch.item_url or "") or "{id}" not in (
                self.fetch.item_path or ""
            ):
                raise ValueError("fetch.item_url and fetch.item_path are templates on {id}")
            if {"id", "edition"} & set(self.fetch.item_fields):
                raise ValueError("fetch.item_fields cannot redefine {id} or {edition}")
            if self.fetch.edition_field and "(?P<edition>" in (self.fetch.id_pattern or ""):
                raise ValueError(
                    "an item is dated by fetch.edition_field or an id_pattern "
                    "(?P<edition>) group, not both"
                )
            if not self.provenance.url_map:
                raise ValueError(
                    "fetch.kind json_api saves a document under its id and edition, not its "
                    "URL: name provenance.url_map, where each file's URL is kept"
                )
        if self.fetch and self.fetch.kind == "archive_url":
            if not (self.fetch.archive and self.fetch.paths and self.provenance.archive_suffix):
                raise ValueError(
                    "fetch.kind archive_url needs fetch.archive (the file's name), fetch.paths "
                    "(the members) and provenance.archive_suffix"
                )
            if self.fetch.index and not self.provenance.url_map:
                raise ValueError(
                    "fetch.index gives each document its URL: name the file in "
                    "provenance.url_map"
                )
            if self.fetch.records and not self.provenance.url_map:
                raise ValueError(
                    "fetch.records gives each record its URL: name the file in "
                    "provenance.url_map"
                )
            if self.fetch.records and self.fetch.index:
                raise ValueError("fetch.records and fetch.index both pick the documents: one")
        if self.fetch and (
            (self.fetch.archives and self.fetch.kind not in ("archive_url", "archive_index"))
            or (self.fetch.records and self.fetch.kind != "archive_url")
        ):
            raise ValueError(
                "fetch.archives is fetch.kind archive_url's or archive_index's, "
                "fetch.records archive_url's"
            )
        if self.fetch and self.fetch.files.rstrip("/") != self.provenance.base_url.rstrip("/"):
            raise ValueError(
                f"fetch.files {self.fetch.files!r} must equal provenance.base_url "
                f"{self.provenance.base_url!r}"
            )
        return self

    def url_for(self, relative_path: str) -> str:
        """A source's citation: the publisher's own URL for it when `url_map` names one."""
        return self.provenance.url_for(relative_path, root=self.sources.root)

    @property
    def config_hash(self) -> str:
        """Every field but `currency`, `pages`, `references`, which no chunk depends on.
        Identifies the definition; goes in the manifest."""
        return _digest(
            self.model_dump(mode="json", exclude={"currency", "pages", "references"})
        )

    @property
    def extraction_hash(self) -> str:
        """Only the fields that change what a canonical document *contains*.

        ! This, not `config_hash`, is what belongs in an extraction cache key.

        `LOOPHOLES.md` §1 is about keys that omit a parameter which changes the
        output — a stale artifact reused while the manifest claims otherwise. Hashing
        the whole spec avoids that, but overshoots in the other direction: raising
        `shard_max_blocks` cannot alter a single byte of a canonical document, yet a
        whole-spec key would discard 931 extracted documents and spend another
        eighteen minutes reproducing them identically. A cache that is invalidated by
        edits which provably cannot change the result trains people to stop trusting
        it.

        So the split is explicit and the burden is on the *content* side: a field
        listed here must be one the extractor or structurer reads. `base_url` is
        here because it becomes `doc.source.url`, which is stored in the document.
        Sharding, tolerance and the source glob are not — they decide how work is
        packaged and which files are considered, never what a document says.

        ! Adding a knob that reaches the extractor or the structurer without adding
        it here is a review-blocking bug, exactly as `LOOPHOLES.md` §1 describes.
        """
        return _digest(
            {
                "provenance": {
                    "base_url": self.provenance.base_url,
                    "url_map": self.provenance.url_map,
                },
                "extract": {
                    "profile": self.extract.profile,
                    "extractors": self.extract.extractors,
                    "native_text_ratio": self.extract.native_text_ratio,
                    # Only when it can reach a document: a corpus that never names
                    # docling keeps the hash, and so the generation, it already had.
                    **(
                        {
                            "docling": self.extract.docling.model_dump(
                                mode="json", exclude=set(LANES)
                            )
                        }
                        if "docling" in self.extract.extractors
                        else {}
                    ),
                },
            }
        )

    @classmethod
    def load(cls, path: Path | str) -> CorpusSpec:
        path = Path(path)
        raw: Any = yaml.safe_load(path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            raise ValueError(f"{path.name}: expected a mapping at the top level")
        if isinstance(raw.get("embed"), dict) and "use" in raw["embed"]:
            raw["embed"] = resolve_embedder(raw["embed"], where=path.name)
        spec = cls.model_validate(raw)
        if path.stem != spec.id:
            raise ValueError(
                f"{path.name}: declares id {spec.id!r}, so the file must be {spec.id}.yaml"
            )
        return spec

    @classmethod
    def find(cls, corpus_id: str, root: Path | str | None = None) -> CorpusSpec:
        base = Path(root) if root else Path(__file__).resolve().parents[2] / "corpora"
        path = base / f"{corpus_id}.yaml"
        if not path.is_file():
            known = sorted(p.stem for p in base.glob("*.yaml")) if base.is_dir() else []
            raise FileNotFoundError(f"no corpus {corpus_id!r} in {base} · known: {known}")
        return cls.load(path)
