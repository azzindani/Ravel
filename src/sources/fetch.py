"""Fetch a declared publisher bulk listing into `sources.root` (`SOURCE_US_CFR.md` §2).

    listing -> wanted files -> missing? -> download to .part -> check -> rename
            -> fetch.jsonl (append)  -> snapshot list (only when nothing is missing)

! Not a crawler, and that is the line `CLAUDE.md` §7.9 draws. Every file fetched is one a
machine-readable listing names, saved at its path below `fetch.files`, which the corpus
loader holds equal to `provenance.base_url`: a fetched file's citation is the URL it was
read from, by construction.

! Never overwrites. A file already present at the listed size is kept; one at another size
is a conflict, reported and left alone. Which issue of a re-published file a corpus cites
is the operator's decision, not a side effect of an update run.

Recurrent by design: rerun it and it fetches what was published since, then rewrites the
snapshot. Old editions stay on disk, because sources are never deleted.
"""

from __future__ import annotations

import csv
import fnmatch
import gzip
import hashlib
import html
import json
import os
import re
import ssl
import tarfile
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from datetime import UTC, datetime
from http.client import HTTPException
from pathlib import Path
from typing import IO, Any, BinaryIO

from sources.scan import sha256_file
from spec.corpus import CorpusSpec, FetchSpec

MANIFEST = "fetch.jsonl"
#: A SPARQL query's prologue: its PREFIX and BASE lines, kept outside the paging wrapper.
#: An id or edition that is safe as one path segment.
#: Letters may be any script's: RIS names an OGH decision `JJR_19290115_OGH0002_000RÄS00547_…`.
#: `\w` excludes every separator and reserved character a path or a Windows name forbids.
#: One space inside is a name too (the Riksdag files `sfs-1905-38 s.1`), ✗ at its end.
_SAFE_ID = re.compile(r"-?[^\W_](?:[\w.-]| (?=[\w.-])){0,127}")
_PROLOGUE = re.compile(r"\s*(PREFIX|BASE)\b", re.IGNORECASE)
READ_BLOCK = 1 << 20
#: The longest `Retry-After` a retry waits out.
RETRY_AFTER_MAX_S = 600.0
NL = "\n"

#: `(url, headers) -> binary stream`. The seam the tests replace; nothing else does I/O.
Opener = Callable[[str, dict[str, str], float], BinaryIO]


def _newest(paths: list[str], pattern: str) -> list[str]:
    """Of the paths whose file names share a `group`, the one of the newest `edition`."""
    kept: dict[str, tuple[str, str]] = {}
    for path in paths:
        found = re.search(pattern, path.rsplit("/", 1)[-1])
        if found is None:
            raise ValueError(f"{path}: no match for fetch.newest {pattern!r}")
        kept[found["group"]] = max(kept.get(found["group"], ("", "")), (found["edition"], path))
    return sorted(path for _, path in kept.values())


@dataclass(frozen=True, slots=True)
class Wanted:
    """One file the listing names: where it goes, where it comes from, what to expect."""

    path: str
    url: str
    size: int | None = None
    group: str = ""
    """What the file belongs to (`title-2`), for the report."""
    page: str = ""
    """The page it is cited at, when `url` answers data (`fetch.item_page`)."""


@dataclass
class FetchReport:
    corpus: str
    wanted: int = 0
    present: int = 0
    downloaded: int = 0
    bytes: int = 0
    conflicts: list[str] = field(default_factory=list)
    failed: list[tuple[str, str]] = field(default_factory=list)
    editions: dict[str, str] = field(default_factory=dict)
    """Group -> the edition taken (`title-2 -> 2026`)."""
    held: dict[str, str] = field(default_factory=dict)
    """Group -> why a newer edition was not taken (published only in part)."""
    snapshot: str | None = None
    unpacked: int = 0
    """`archive_index`: members unpacked from the archive."""
    seconds: float = 0.0

    @property
    def complete(self) -> bool:
        return not self.failed


# What no Windows file name may hold; `/` stays, it is the archive's own separator.
_UNSAFE_NAME = re.compile(r'[\x00-\x1f<>:"|?*\\]')


class _Gunzip(gzip.GzipFile):
    """A gzip stream that also closes the response under it."""

    def __init__(self, response: Any) -> None:
        super().__init__(fileobj=response)
        self._response = response

    def close(self) -> None:
        try:
            super().close()
        finally:
            self._response.close()


def _child_text(element: ET.Element, path: str) -> str | None:
    """A child's text, stripped; `None` when the element has no such child."""
    found = element.find(path)
    return None if found is None else "".join(found.itertext()).strip()


def _dotted(row: Any, path: str) -> Any:
    """`row["Data"]["Metadaten"]["Technisch"]["ID"]` for `Data.Metadaten.Technisch.ID`."""
    for key in path.split("."):
        row = row.get(key, "") if isinstance(row, dict) else ""
    return row


def _open(
    url: str, headers: dict[str, str], timeout: float, context: ssl.SSLContext | None = None
) -> BinaryIO:
    request = urllib.request.Request(url, headers=headers)
    response = urllib.request.urlopen(  # noqa: S310 — declared listing
        request, timeout=timeout, context=context
    )
    if response.headers.get("Content-Encoding", "").lower() == "gzip":
        return _Gunzip(response)  # type: ignore[return-value]
    return response  # type: ignore[no-any-return]


def _lenient_context() -> ssl.SSLContext:
    """The default context, verifying chain, expiry and hostname, without 3.13's strict
    X.509 profile (`fetch.x509_strict: false`)."""
    context = ssl.create_default_context()
    context.verify_flags &= ~ssl.VERIFY_X509_STRICT
    return context


def _lenient_opener() -> Opener:
    context = _lenient_context()

    def opener(url: str, headers: dict[str, str], timeout: float) -> BinaryIO:
        return _open(url, headers, timeout, context)

    return opener


def _retry_after(exc: urllib.error.HTTPError) -> float:
    """The seconds a refusal asks to be left alone (`Retry-After`), 0 when it names none.

    ! At most `RETRY_AFTER_MAX_S`: a longer one is a refusal for today, and the run reports
    the file failed instead of sleeping on it. Finlex refused 104 of 38,946 files that were
    asked again too soon (2026-12-25).
    """
    stated = (exc.headers.get("Retry-After") or "").strip() if exc.headers else ""
    return min(float(stated), RETRY_AFTER_MAX_S) if stated.isdigit() else 0.0


class Fetcher:
    """One corpus's `fetch:` block, run against its `sources.root`."""

    def __init__(
        self,
        corpus: CorpusSpec,
        *,
        opener: Opener = _open,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if corpus.fetch is None:
            raise ValueError(f"corpus {corpus.id!r} declares no fetch: block")
        self.corpus = corpus
        self.spec: FetchSpec = corpus.fetch
        self.root = Path(corpus.sources.root)
        if opener is _open and not self.spec.x509_strict:
            opener = _lenient_opener()
        self._opener = opener
        self._sleep = sleep
        self.held: dict[str, str] = {}
        """Group -> why its newest edition was not taken."""

    # -- http ----------------------------------------------------------------
    def _headers(self, *, compressed: bool, accept: str = "*/*") -> dict[str, str]:
        # ! govinfo answers a bulk listing with HTML unless JSON is asked for by name.
        headers = {"User-Agent": self.spec.user_agent, "Accept": accept}
        if compressed:
            # ! The eCFR versioner refuses an uncompressed request outright (support code 11).
            headers["Accept-Encoding"] = "gzip"
        return headers

    def _retrying(
        self,
        url: str,
        action: Callable[[BinaryIO], Any],
        *,
        compressed: bool,
        accept: str = "*/*",
        extra: Callable[[], dict[str, str]] | None = None,
    ) -> Any:
        attempt = 0
        while True:
            asked = 0.0
            try:
                headers = self._headers(compressed=compressed, accept=accept)
                if extra is not None:
                    headers.update(extra())
                with self._opener(url, headers, self.spec.timeout_s) as stream:
                    return action(stream)
            except urllib.error.HTTPError as exc:
                # A 404 is an answer, not a transient: retrying it only delays the report.
                if (exc.code < 500 and exc.code != 429) or attempt >= self.spec.retries:
                    raise
                asked = _retry_after(exc)
            # ! `http.client.IncompleteRead` is an `HTTPException`, ✗ an `OSError`: a chunked
            # answer cut off mid-stream (rechtsprechung-im-internet.de's index, twice at
            # ~8.6 MB, 2026-12-05) is a transport failure like a reset, and a download keeps
            # its `.part` for the next attempt to resume.
            except urllib.error.URLError, TimeoutError, ConnectionError, OSError, HTTPException:
                if attempt >= self.spec.retries:
                    raise
            attempt += 1
            backoff = min(60.0, 2.0**attempt * max(self.spec.delay_s, 0.5))
            self._sleep(max(backoff, asked))

    def get_json(self, url: str) -> Any:
        def parse(stream: BinaryIO) -> Any:
            return json.loads(stream.read().decode("utf-8"))

        return self._retrying(
            url, parse, compressed=self.spec.kind == "ecfr", accept="application/json"
        )

    # -- planning ------------------------------------------------------------
    def plan(self) -> tuple[list[Wanted], dict[str, str]]:
        """Every file the snapshot needs, and the edition each group came from."""
        if self.spec.kind == "govinfo_cfr":
            return self._plan_govinfo()
        if self.spec.kind == "govinfo_tree":
            return self._plan_govinfo_tree()
        if self.spec.kind == "github":
            return self._plan_github()
        if self.spec.kind == "archive_index":
            return self._plan_archive_index()
        if self.spec.kind == "archive_url":
            return self._plan_archive_url()
        if self.spec.kind == "listing":
            return self._plan_listing()
        if self.spec.kind == "sparql":
            return self._plan_sparql()
        if self.spec.kind == "json_api":
            return self._plan_json_api()
        return self._plan_ecfr()

    def _relative(self, url: str) -> str:
        prefix = self.spec.files.rstrip("/") + "/"
        if not url.startswith(prefix):
            # ! A listed file outside the provenance root would be cited at a URL it was
            # not read from. Refused rather than rewritten.
            raise ValueError(f"listed file {url} is not under fetch.files {prefix}")
        relative = url[len(prefix) :]
        if ".." in Path(relative).parts or relative.startswith("/"):
            raise ValueError(f"listed file {url} escapes the sources root")
        return relative

    def _plan_govinfo(self) -> tuple[list[Wanted], dict[str, str]]:
        root = self.get_json(self.spec.listing)
        years = sorted(
            (f for f in root.get("files", []) if f.get("folder") and str(f["name"]).isdigit()),
            key=lambda f: int(f["name"]),
            reverse=True,
        )
        if self.spec.edition != "latest":
            years = [f for f in years if f["name"] == self.spec.edition]
            if not years:
                raise ValueError(f"no CFR edition {self.spec.edition!r} in {self.spec.listing}")
        # Every edition of every title within the lookback, newest first.
        editions: dict[int, list[tuple[str, list[dict[str, Any]]]]] = {}
        for edition in years[: self.spec.lookback]:
            listing = self.get_json(edition["link"])
            for folder in listing.get("files", []):
                match = re.fullmatch(r"title-(\d+)", str(folder.get("name", "")))
                if not (folder.get("folder") and match):
                    continue
                title = int(match.group(1))
                if self.spec.titles and title not in self.spec.titles:
                    continue
                volumes = [
                    f
                    for f in self.get_json(folder["link"]).get("files", [])
                    if not f.get("folder") and str(f.get("name", "")).lower().endswith(".xml")
                ]
                if volumes:
                    editions.setdefault(title, []).append((str(edition["name"]), volumes))

        wanted: list[Wanted] = []
        taken: dict[str, str] = {}
        for title, found in sorted(editions.items()):
            group = f"title-{title}"
            chosen = found[-1]
            for index, (year, volumes) in enumerate(found):
                older = found[index + 1] if index + 1 < len(found) else None
                # ! An edition is published volume by volume over months: in Nov 2026 the
                # 2026 title 7 had 12 of its 14 volumes. Taking it would drop two volumes of
                # law from a corpus that looks complete, so a newest edition missing a volume
                # the one before it had is held back, and the hold is reported.
                missing = _missing_volumes(volumes, older[1]) if older else []
                if not missing:
                    chosen = (year, volumes)
                    break
                assert older is not None  # `missing` is empty without one
                self.held[group] = (
                    f"{year} lacks vol {', '.join(missing)} "
                    f"({len(volumes)} files, {len(older[1])} before); using {older[0]}"
                )
            year, volumes = chosen
            taken[group] = year
            for volume in sorted(volumes, key=lambda f: str(f["name"])):
                url = str(volume["link"])
                size = volume.get("size")
                wanted.append(
                    Wanted(
                        path=self._relative(url),
                        url=url,
                        size=int(size) if size is not None else None,
                        group=group,
                    )
                )
        return wanted, taken

    def _plan_govinfo_tree(self) -> tuple[list[Wanted], dict[str, str]]:
        """Every file below a govinfo bulk JSON folder whose path matches `paths`.

        For a collection published as files that never change once listed (the Federal
        Register: one XML per daily issue, `FR/<yyyy>/<mm>/FR-<date>.xml`). `paths` are globs
        on the path below `files`, and pick the edition: `2025/*/FR-*.xml` is the year 2025.

        ! A folder is opened only when some glob can match below it, so a year of the Federal
        Register costs 13 listings, ✗ the 400 of the whole tree.
        """
        if not self.spec.paths:
            raise ValueError("fetch.kind govinfo_tree needs fetch.paths (globs below files)")
        globs = [g.strip("/") for g in self.spec.paths]

        def may_hold(folder: str) -> bool:
            depth = len(folder.split("/"))
            return any(
                fnmatch.fnmatchcase(folder, "/".join(g.split("/")[:depth]))
                for g in globs
                if len(g.split("/")) > depth
            )

        wanted: list[Wanted] = []
        groups: dict[str, int] = {}
        pending = [("", self.spec.listing)]
        while pending:
            folder, link = pending.pop()
            for entry in self.get_json(link).get("files", []):
                name = str(entry.get("name", ""))
                relative = f"{folder}/{name}" if folder else name
                if entry.get("folder"):
                    if may_hold(relative):
                        pending.append((relative, str(entry["link"])))
                    continue
                if not any(fnmatch.fnmatchcase(relative, g) for g in globs):
                    continue
                url = f"{self.spec.files.rstrip('/')}/{relative}"
                size = entry.get("size") or entry.get("fileSize")
                group = relative.split("/")[0]
                groups[group] = groups.get(group, 0) + 1
                wanted.append(
                    Wanted(
                        path=self._relative(url),
                        url=url,
                        size=int(size) if size else None,
                        group=group,
                    )
                )
        if not wanted:
            raise ValueError(f"{self.spec.listing}: no file matches {globs}")
        wanted.sort(key=lambda w: w.path)
        return wanted, {group: f"{n} files" for group, n in sorted(groups.items())}

    def _sparql_rows(self, query: str) -> Iterator[dict[str, str]]:
        """Every row of one query, `page_size` at a time, as {variable: value}.

        ! The ordered query is paged from outside, as a subquery. Virtuoso refuses an ORDER BY
        whose OFFSET + LIMIT passes 10,000 rows (`SR353: Sorted TOP clause`), which is the
        second page of every EUR-Lex listing; wrapped, the same query pages to the end.
        """
        prologue = [line for line in query.splitlines() if _PROLOGUE.match(line)]
        body = [line for line in query.splitlines() if not _PROLOGUE.match(line)]
        offset = 0
        while True:
            paged = NL.join(
                [
                    *prologue,
                    "SELECT * WHERE {",
                    *body,
                    "}",
                    f"LIMIT {self.spec.page_size} OFFSET {offset}",
                ]
            )
            url = f"{self.spec.listing}?{urllib.parse.urlencode({'query': paged})}"
            result = self._retrying(
                url,
                lambda stream: json.loads(stream.read().decode("utf-8")),
                compressed=False,
                accept="application/sparql-results+json",
            )
            bindings = result.get("results", {}).get("bindings", [])
            for binding in bindings:
                row = {name: str(value.get("value", "")) for name, value in binding.items()}
                missing = {"group", "edition"} - row.keys()
                if missing:
                    names = ", ?".join(sorted(missing))
                    raise ValueError(f"fetch.queries: a row binds no ?{names}")
                yield row
            if len(bindings) < self.spec.page_size:
                return
            offset += self.spec.page_size

    def _plan_sparql(self) -> tuple[list[Wanted], dict[str, str]]:
        """The newest edition of every group the first query names (`FetchSpec.queries`).

        ! A later query never adds a group. For EUR-Lex the first lists the acts in force;
        consolidations carry no in-force flag, so the second would otherwise bring back
        every act ever consolidated, repealed ones included. A row with no `?url` names a
        group and offers no file: an act in force whose only English text is a
        consolidation. A group no row gives a file is counted, never fetched.
        """
        groups: set[str] = set()
        newest: dict[str, tuple[str, int, set[str]]] = {}
        for index, query in enumerate(self.spec.queries):
            for row in self._sparql_rows(query):
                group, edition, url = row["group"], row["edition"], row.get("url")
                if index == 0:
                    groups.add(group)
                elif group not in groups:
                    continue
                if not url:
                    continue
                held = newest.get(group)
                if held is None or edition > held[0]:
                    newest[group] = (edition, index, {url})
                elif edition == held[0]:
                    held[2].add(url)
        if not newest:
            raise ValueError(f"{self.spec.listing}: the queries returned no row")
        wanted = [
            Wanted(path=self._relative(url), url=url, group=group)
            for group, (_, _, urls) in sorted(newest.items())
            for url in sorted(urls)
        ]
        by_query: dict[int, int] = {}
        for _, index, _ in newest.values():
            by_query[index] = by_query.get(index, 0) + 1
        self.held["no file"] = f"{len(groups - newest.keys()):,} of {len(groups):,} groups"
        return wanted, {
            f"query {index + 1}": f"newest for {n:,} of {len(newest):,} groups"
            for index, n in sorted(by_query.items())
        }

    def _plan_json_api(self) -> tuple[list[Wanted], dict[str, str]]:
        """Every document a paged JSON listing names, at its current edition.

        ! The listing is the publisher's own index of the whole collection (the BOE's
        `legislacion-consolidada` names 12,498 laws), read page by page until a page comes
        back short: nothing is discovered by following links. An id listed twice keeps its
        newest edition. Pages are read `delay_s` apart, and kept on disk for a dated
        edition (`_page`): RIS lists 158,977 provisions in 1,590 pages.
        """
        spec = self.spec
        assert spec.items and spec.id_field and spec.item_url and spec.item_path
        newest: dict[str, str] = {}
        fields: dict[str, dict[str, str]] = {}
        edition_dir = (
            datetime.now(UTC).strftime("%Y%m%d") if spec.edition == "latest" else spec.edition
        )
        # `fetch.listings`: further listings of the collection (RIS's courts), read the same
        # way, one after another.
        for listing in [spec.listing, *spec.listings]:
            for row in self._json_rows(listing, edition_dir):
                ident = str(_dotted(row, spec.id_field)).strip()
                if spec.item_skip is not None and re.search(spec.item_skip, ident):
                    continue
                edition = str(_dotted(row, spec.edition_field)) if spec.edition_field else ""
                if spec.id_pattern is not None:
                    found = re.search(spec.id_pattern, ident)
                    if found is None:
                        raise ValueError(f"{listing}: item {ident!r} ✗ matches id_pattern")
                    if "edition" in found.groupdict():
                        edition = found.group("edition") or ""
                    ident = found.group("id")
                if not all(_SAFE_ID.fullmatch(part) for part in ident.split("/")):
                    raise ValueError(f"{listing}: item id {ident!r} is not a file name")
                if not _SAFE_ID.fullmatch(edition or "x"):
                    raise ValueError(f"{ident}: edition {edition!r} is not a file name")
                if ident not in newest or edition > newest[ident]:
                    newest[ident] = edition
                    fields[ident] = {}
                    for name, path in spec.item_fields.items():
                        value = str(_dotted(row, path)).strip()
                        if not _SAFE_ID.fullmatch(value):
                            raise ValueError(f"{ident}: {name} {value!r} is not a file name")
                        fields[ident][name] = value
        if not newest:
            raise ValueError(f"{spec.listing}: the listing named no item at {spec.items!r}")
        wanted = []
        for ident, edition in sorted(newest.items()):
            # Percent-encoded in the URL (a no-op for an ASCII id); the path keeps the id.
            quoted = {k: urllib.parse.quote(v, safe="") for k, v in fields[ident].items()}
            url = spec.item_url.format(
                id=urllib.parse.quote(ident, safe="/"), edition=edition, **quoted
            )
            self._relative(url)  # under the provenance root, or refused
            path = spec.item_path.format(
                id=ident, edition=edition or "current", **fields[ident]
            )
            page = ""
            if spec.item_page is not None:
                page = spec.item_page.format(
                    id=urllib.parse.quote(ident, safe="/"), edition=edition, **quoted
                )
                self._relative(page)  # under the provenance root, or refused
            wanted.append(Wanted(path=path, url=url, group=ident, page=page))
        return wanted, {"listing": f"{len(wanted):,} documents"}

    def _json_rows(self, listing: str, edition_dir: str) -> Iterator[Any]:
        """Every item one paged JSON listing names, page by page until a short page."""
        spec = self.spec
        assert spec.items and spec.id_field
        offset = spec.offset_base
        number = 1
        joiner = "&" if "?" in listing else "?"
        cursor: str | None = None
        while True:
            position = number if spec.paging == "page" else offset
            size = spec.page_size_value or spec.page_size
            params: dict[str, Any] = {spec.limit_param: size}
            if spec.paging != "cursor":
                params[spec.offset_param] = position
            elif cursor is not None:
                params[str(spec.cursor_param)] = cursor
            # ! A cursor stays as the API prints it (`/akn/fi/…/fin@`): `/` and `@` unquoted.
            query = urllib.parse.urlencode(params, safe="/@")
            url = f"{listing}{joiner}{query}"
            if number > 1 and self._kept(url, edition_dir) is None:
                self._sleep(spec.delay_s)
            page: Any = json.loads(self._page(url, edition_dir))
            # `items: "."`: the page is the list itself (Finlex's).
            for key in [] if spec.items == "." else spec.items.split("."):
                page = page.get(key, []) if isinstance(page, dict) else []
            rows = [page] if isinstance(page, dict) else page if isinstance(page, list) else []
            yield from rows
            if len(rows) < spec.page_size:
                return
            if spec.paging == "cursor":
                last = str(_dotted(rows[-1], spec.id_field)).strip()
                found = re.search(spec.cursor_pattern, last) if spec.cursor_pattern else None
                if spec.cursor_pattern and found is None:
                    raise ValueError(f"{listing}: item {last!r} ✗ matches cursor_pattern")
                following = found.group("cursor") if found else last
                if following == cursor:
                    raise ValueError(f"{listing}: the cursor did not move past {cursor!r}")
                cursor = following
            offset += spec.page_size
            number += 1

    def _kept_path(self, url: str, edition: str) -> Path:
        name = hashlib.sha256(url.encode()).hexdigest()[:20] + ".txt"
        return self.root / "listing" / edition / name

    def _kept(self, url: str, edition: str) -> Path | None:
        """Where a listing page of a dated edition is kept, if it is (`_page`)."""
        if self.spec.edition == "latest":
            return None
        kept = self._kept_path(url, edition)
        return kept if kept.is_file() else None

    def _page(self, url: str, edition: str) -> str:
        """A listing page's text.

        ! With a dated edition it is kept under `listing/<edition>/` and read from there on
        a rerun: the index of a snapshot does not change once it is named, and a rerun of a
        long fetch does not ask the publisher for its index again.
        """
        if (kept := self._kept(url, edition)) is not None:
            return kept.read_text(encoding="utf-8")
        accept = "application/json" if self.spec.kind == "json_api" else "*/*"
        # ! A listing page is text, and asked for gzip whatever the kind: `_open` inflates it
        # when the server complies and reads it plain when it does not. rechtsprechung-im-
        # internet.de sends its 28 MB index at ~10 KB/s and cuts it off at ~7-9 MB every
        # time; gzipped it is 1.1 MB and arrives whole (2026-12-05).
        text: str = self._retrying(
            url,
            lambda s: s.read().decode("utf-8", "replace"),
            compressed=True,
            accept=accept,
        )
        if self.spec.edition != "latest":
            target = self._kept_path(url, edition)
            target.parent.mkdir(parents=True, exist_ok=True)
            partial = target.with_suffix(".part")
            partial.write_text(text, encoding="utf-8", newline="")
            os.replace(partial, target)
        return text

    def _plan_ecfr(self) -> tuple[list[Wanted], dict[str, str]]:
        listing = self.get_json(self.spec.listing)
        wanted: list[Wanted] = []
        taken: dict[str, str] = {}
        for title in listing.get("titles", []):
            number = int(title["number"])
            if title.get("reserved") or (self.spec.titles and number not in self.spec.titles):
                continue
            # The title's own currency: a date past it is refused by the versioner.
            date = (
                str(title["up_to_date_as_of"])
                if self.spec.edition == "latest"
                else self.spec.edition
            )
            group = f"title-{number}"
            # ! The versioner's documented path, `full/{date}/title-{n}.xml`. Constructed,
            # unlike govinfo's, because the versioner is an API and not a file listing; the
            # date and the title both come from `titles.json`.
            url = f"{self.spec.files.rstrip('/')}/{date}/title-{number}.xml"
            wanted.append(Wanted(path=self._relative(url), url=url, group=group))
            taken[group] = date
        return wanted, taken

    def _plan_github(self) -> tuple[list[Wanted], dict[str, str]]:
        """Every file of `paths` in the repository's tree at one commit.

        ! Pinned to a commit, never to a branch: a branch moves, and a file cited at
        `main/eng/acts/A-1.xml` would later resolve to text it was not read from. The commit
        is the edition, its sha is the first part of every path, and an older commit's
        files stay on disk beside the newer one's.
        """
        api = self.spec.listing.rstrip("/")
        sha = self.spec.edition
        if sha == "latest":
            branch = self.get_json(api)["default_branch"]
            sha = str(self.get_json(f"{api}/commits/{branch}")["sha"])
        tree = self.get_json(f"{api}/git/trees/{sha}?recursive=1")
        if tree.get("truncated"):
            # A truncated listing is a partial corpus that looks complete.
            raise ValueError(f"{api}: the tree at {sha} is truncated; list it by directory")
        prefix = self.spec.files.rstrip("/") + "/"
        wanted: list[Wanted] = []
        for entry in tree.get("tree", []):
            path = str(entry.get("path", ""))
            if entry.get("type") != "blob" or not any(
                fnmatch.fnmatchcase(path, glob) for glob in self.spec.paths
            ):
                continue
            if ".." in Path(path).parts or path.startswith("/"):
                raise ValueError(f"listed file {path} escapes the sources root")
            relative = f"{sha}/{path}"
            size = entry.get("size")
            wanted.append(
                Wanted(
                    path=relative,
                    url=prefix + urllib.parse.quote(relative, safe="/,()"),
                    size=int(size) if size is not None else None,
                    group="/".join(path.split("/")[:-1]),
                )
            )
        groups = {w.group for w in wanted}
        return sorted(wanted, key=lambda w: w.path), {g: sha for g in sorted(groups)}

    def _plan_archive_index(self) -> tuple[list[Wanted], dict[str, str]]:
        """The one archive of the edition in each index: the newest it lists, or the one named.

        ! One archive per index, never a mix: a full dump and the increments published after
        it are separate editions, and a corpus is built from one dump as it stands.
        `fetch.archives` names further indexes of the same publisher, each read with the same
        `archive` pattern (DILA's case law: JADE, CASS, CAPP, INCA and CONSTIT, one full dump
        each). An archive is downloaded from the index that lists it.
        """
        assert self.spec.archive is not None  # the corpus loader holds it present
        wanted: list[Wanted] = []
        editions: dict[str, str] = {}
        for group, listing in [("archive", self.spec.listing), *self.spec.archives.items()]:
            listing = listing.rstrip("/") + "/"
            html = self._retrying(
                listing, lambda s: s.read().decode("utf-8", "replace"), compressed=False
            )
            pattern = re.compile(self.spec.archive)
            found: dict[str, str] = {}
            for href in re.findall(r'href="([^"?#]+)"', html):
                name = urllib.parse.unquote(href.rsplit("/", 1)[-1])
                match = pattern.fullmatch(name)
                if match:
                    found[match.group("edition")] = name
            if not found:
                raise ValueError(f"{listing}: no archive matches {self.spec.archive!r}")
            edition = max(found) if self.spec.edition == "latest" else self.spec.edition
            if edition not in found:
                raise ValueError(f"{listing}: no archive of edition {edition!r}")
            # ! Every archive is fetched from the index that lists it: LEGI's index is its
            # files' folder; JADE's (`OPENDATA/JADE/`) is one below `files` (`OPENDATA/`).
            url = listing + urllib.parse.quote(found[edition])
            wanted.append(Wanted(path=self._relative(url), url=url, group=group))
            editions[group] = edition
        return wanted, editions

    def _plan_archive_url(self) -> tuple[list[Wanted], dict[str, str]]:
        """The archive one URL serves, dated by the day it was fetched.

        ! The URL always serves the publisher's current consolidation and the archive carries
        no date of its own, so the edition is the fetch day (UTC), and a pinned
        `edition: <yyyymmdd>` names one already on disk. A second fetch on the same day is
        the same edition and downloads nothing.
        """
        assert self.spec.archive is not None  # the corpus loader holds it present
        suffix = self.corpus.provenance.archive_suffix or ""
        edition = (
            datetime.now(UTC).strftime("%Y%m%d")
            if self.spec.edition == "latest"
            else self.spec.edition
        )
        # `fetch.archives`: further archives of the collection, the same day's (Taiwan's
        # laws and orders). The first keeps the group name it always had, `archive`.
        wanted = [
            Wanted(
                path=f"{self.spec.archive}_{edition}{suffix}",
                url=self.spec.listing,
                group="archive",
            ),
            *(
                Wanted(path=f"{name}_{edition}{suffix}", url=url, group=name)
                for name, url in self.spec.archives.items()
            ),
        ]
        return wanted, {w.group: edition for w in wanted}

    def _plan_listing(self) -> tuple[list[Wanted], dict[str, str]]:
        """Every file the publisher's index names, filed under the day it was fetched.

        ! The publisher replaces a file in place (gesetze-im-internet.de's `bgb/xml.zip` is
        always the current BGB), and the fetcher never overwrites. So a snapshot is a folder
        of its own, `<yyyymmdd>/<the publisher's path>`, and an update fetches a new folder
        beside it. `edition: <yyyymmdd>` names one already on disk.
        """
        assert self.spec.links is not None  # the corpus loader holds it present
        edition = (
            datetime.now(UTC).strftime("%Y%m%d")
            if self.spec.edition == "latest"
            else self.spec.edition
        )
        # A listing may name its files relative to `files`: Lovdata's
        # `publicData/list` gives `"filename":"gjeldende-lover.tar.bz2"`, served at
        # `.../publicData/get/gjeldende-lover.tar.bz2`. An absolute link is unchanged.
        found: set[str] = set()
        for text in self._listing_pages(edition):
            found.update(
                urllib.parse.urljoin(self.spec.files, m.group("url").strip())
                for m in re.finditer(self.spec.links, text)
            )
        urls = sorted(found)
        if not urls:
            raise ValueError(f"{self.spec.listing}: no file matches {self.spec.links!r}")
        # ! Saved under a name every file system holds, cited at its own address: the Hague
        # Conference serves `full-text/?cid=24`, and `?` is no Windows file name.
        wanted = [
            Wanted(
                path=f"{edition}/{self._safe(url)}{self.spec.suffix}",
                url=url,
                group="files",
            )
            for url in urls
        ]
        return wanted, {"listing": edition}

    def _safe(self, url: str) -> str:
        return _UNSAFE_NAME.sub("_", self._relative(url))

    def _listing_pages(self, edition: str) -> Iterator[str]:
        """The listing, then every page `follow` names from it, each read once.

        ! With a dated edition a page is kept under `listing/<edition>/` and read from
        there on a rerun: the index of a snapshot does not change once it is named, and a
        publisher asking `Crawl-delay: 5` is not asked again for a thousand pages.
        """
        queue, seen = [self.spec.listing], {self.spec.listing}
        while queue:
            url = queue.pop(0)
            if url != self.spec.listing and self._kept(url, edition) is None:
                self._sleep(self.spec.delay_s)
            text = self._page(url, edition)
            yield text
            for pattern in self.spec.follow:
                for m in re.finditer(pattern, text):
                    page = urllib.parse.urljoin(url, html.unescape(m.group("url").strip()))
                    if page not in seen:
                        seen.add(page)
                        queue.append(page)

    def _cite(self, entries: dict[str, str]) -> None:
        """Merge `{path: url}` into the url map, written whole and atomically."""
        assert self.corpus.provenance.url_map is not None  # the corpus loader holds it
        target = self.root / self.corpus.provenance.url_map
        known: dict[str, str] = {}
        if target.is_file():
            with open(target, encoding="utf-8") as handle:
                known = {r["path"]: r["url"] for r in map(json.loads, handle) if r}
        known.update(entries)
        temporary = target.with_suffix(target.suffix + ".part")
        with open(temporary, "w", encoding="utf-8", newline=NL) as handle:
            for path, url in sorted(known.items()):
                handle.write(json.dumps({"path": path, "url": url}, ensure_ascii=False) + NL)
        os.replace(temporary, target)

    def _members(self, path: Path) -> Iterator[tuple[str, int, IO[bytes]]]:
        """`(name, size, stream)` of every regular file in a tar or zip archive. A stream
        is valid until the next member is asked for. A `.json` file the publisher serves
        whole (one export of a collection) is its own only member."""
        if path.suffix.lower() == ".json":
            with open(path, "rb") as plain:
                yield path.name, path.stat().st_size, plain
            return
        if zipfile.is_zipfile(path):
            with zipfile.ZipFile(path) as zipped:
                for info in zipped.infolist():
                    if not info.is_dir():
                        with zipped.open(info) as stream:
                            yield info.filename, info.file_size, stream
            return
        with tarfile.open(path, "r:*") as tarred:
            for member in tarred:
                if member.isfile():
                    source = tarred.extractfile(member)
                    assert source is not None  # a regular file
                    yield member.name, member.size, source

    def _indexed(self, folder: str, members: list[str]) -> list[str]:
        """The documents the publisher's index keeps; their URLs go to the url map.

        ! Every kept row must name a member that was unpacked. A row pointing at nothing
        means the index and the archive disagree, and the snapshot would quietly lose a
        document, so the fetch stops.
        """
        spec = self.spec.index
        assert spec is not None
        index = self.root / folder / spec.file
        if not index.is_file():
            raise ValueError(f"{folder}: the archive holds no index {spec.file}")
        present = set(members)
        pattern = re.compile(spec.member)
        kept: dict[str, str] = {}
        with open(index, encoding=spec.encoding, newline="") as handle:
            for row in csv.DictReader(handle):
                if any((row.get(k) or "").strip() != v for k, v in spec.where.items()):
                    continue
                url = (row.get(spec.url) or "").strip()
                match = pattern.search(url)
                if match is None:
                    raise ValueError(f"{spec.file}: {url!r} does not match {spec.member}")
                relative = f"{folder}/{spec.document.format(**match.groupdict())}"
                if relative not in present:
                    raise ValueError(f"{spec.file}: {url} names {relative}, not in the archive")
                kept[relative] = url
        if not kept:
            raise ValueError(f"{spec.file}: no row passes {spec.where}")
        self._cite(kept)
        return sorted(kept)

    def _split(self, members: list[str]) -> list[str]:
        """Each kept record of the members `fetch.records` names, written as a file of its
        own; their URLs go to the url map, the files to `fetch.jsonl`.

        Written once per member: the folder's `.records` list, written last, says it is
        whole. ! A kept record with no URL, an id its URL does not state, or an id two
        records share stops the fetch: the snapshot would quietly lose a document.
        """
        spec = self.spec.records
        assert spec is not None
        pattern = re.compile(spec.id)
        listed: list[str] = []
        cited: dict[str, str] = {}
        for member in members:
            if not fnmatch.fnmatchcase(member.rsplit("/", 1)[-1], spec.member):
                continue
            folder = member.rsplit(".", 1)[0]
            done = self.root / folder / ".records"
            if done.is_file():
                listed += done.read_text(encoding="utf-8").split(NL)[:-1]
                continue
            written: dict[str, str] = {}
            entries: list[dict[str, Any]] = []
            suffix = Path(member).suffix.lower()
            for text, serialise in self._records(self.root / member):
                if all(text[k] == v for k, v in spec.where.items()):
                    url = text[spec.url] or ""
                    match = pattern.search(url)
                    if match is None:
                        raise ValueError(f"{member}: record URL {url!r} ✗ matches {spec.id}")
                    relative = f"{folder}/{match['id']}{suffix}"
                    if relative in written:
                        raise ValueError(f"{member}: two records are {match['id']}")
                    data = serialise()
                    target = self.root / relative
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(data)
                    written[relative] = url
                    entries.append(
                        {
                            "path": relative,
                            "url": url,
                            "bytes": len(data),
                            "sha256": hashlib.sha256(data).hexdigest(),
                            "group": member,
                            "fetched_at": datetime.now(UTC).isoformat(timespec="seconds"),
                        }
                    )
            if not written:
                raise ValueError(f"{member}: no {spec.element} record passes {spec.where}")
            with open(self.manifest_path, "a", encoding="utf-8", newline=NL) as manifest:
                for entry in entries:
                    manifest.write(json.dumps(entry, ensure_ascii=False) + NL)
            records = sorted(written)
            done.write_text("".join(r + NL for r in records), encoding="utf-8", newline=NL)
            cited.update(written)
            listed += records
        if not listed:
            raise ValueError(f"no member matches fetch.records.member {spec.member}")
        if cited:  # ✗ on a rerun: the url map was written when the members were split
            self._cite(cited)
        return sorted(listed)

    def _records(
        self, member: Path
    ) -> Iterator[tuple[dict[str, str | None], Callable[[], bytes]]]:
        """Each record of a member: the values `fetch.records` reads, and its bytes as a file
        of its own (asked for before the next record)."""
        spec = self.spec.records
        assert spec is not None
        names = (*spec.where, spec.url)
        if member.suffix.lower() == ".json":
            held: Any = json.loads(member.read_text(encoding="utf-8"))
            for record in held if spec.element == "." else _dotted(held, spec.element):
                text = json.dumps(record, ensure_ascii=False, indent=1) + NL
                yield (
                    {
                        k: None if k not in record else str(record[k] or "").strip()
                        for k in names
                    },
                    text.encode,
                )
            return
        for _, element in ET.iterparse(member, events=("end",)):
            if element.tag != spec.element:
                continue

            def serialise(e: ET.Element = element) -> bytes:
                body = ET.tostring(e, encoding="unicode")
                return f'<?xml version="1.0" encoding="utf-8"?>{NL}{body}{NL}'.encode()

            yield {k: _child_text(element, k) for k in names}, serialise
            element.clear()

    def _unpack(self, item: Wanted) -> list[str]:
        """The archive's wanted members, unpacked beside it into a folder of its name.

        Each member goes in `fetch.jsonl`, cited as `<archive url>#<member>`. Unpacked once:
        the folder's `.members` list, written last, is what says it is whole.
        """
        suffix = self.corpus.provenance.archive_suffix or ""
        if not item.path.endswith(suffix):
            raise ValueError(f"{item.path}: not a {suffix} archive")
        folder = item.path[: len(item.path) - len(suffix)]
        done = self.root / folder / ".members"
        if done.is_file():
            return done.read_text(encoding="utf-8").split("\n")[:-1]
        members: list[str] = []
        held = 0
        with open(self.manifest_path, "a", encoding="utf-8", newline=NL) as manifest:
            for raw, size, source in self._members(self.root / item.path):
                held += 1
                name = raw.lstrip("./")
                if not any(fnmatch.fnmatchcase(name, glob) for glob in self.spec.paths):
                    continue
                if ".." in Path(name).parts or Path(name).is_absolute():
                    raise ValueError(f"{item.path}: member {name} escapes the archive")
                # ! Stored under a name every file system holds, cited under its own:
                # Riksdagen's `utr_1961_on.zip` holds `gub1136\x15.xml` (2026-12-06), and a
                # control character or `<>:"|?*` is no Windows file name (WinError 123).
                relative = f"{folder}/{_UNSAFE_NAME.sub('_', name)}"
                target = self.root / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                digest = hashlib.sha256()
                with open(target, "wb") as handle:
                    while block := source.read(READ_BLOCK):
                        handle.write(block)
                        digest.update(block)
                entry = {
                    "path": relative,
                    "url": f"{item.url}#{name}",
                    "bytes": size,
                    "sha256": digest.hexdigest(),
                    "group": item.path,
                    "fetched_at": datetime.now(UTC).isoformat(timespec="seconds"),
                }
                manifest.write(json.dumps(entry, ensure_ascii=False) + "\n")
                members.append(relative)
        if not members and held:
            # ! An archive whose members the globs never match is a corpus of nothing, and
            # a wrong glob, not an empty edition.
            raise ValueError(f"{item.path}: no member matches fetch.paths {self.spec.paths}")
        # ! An archive holding no file at all is the publisher's empty edition, ✗ a wrong
        # glob: Riksdagen serves `rskr_1980_1989.zip` as a 22-byte zip (2026-12-06). It is
        # unpacked to nothing and the run goes on.
        members.sort()
        done.parent.mkdir(parents=True, exist_ok=True)
        done.write_text("".join(m + "\n" for m in members), encoding="utf-8", newline="\n")
        return members

    # -- the run --------------------------------------------------------------
    def run(
        self,
        *,
        dry_run: bool = False,
        on_progress: Callable[[FetchReport, Wanted], None] | None = None,
    ) -> FetchReport:
        started = time.time()
        report = FetchReport(corpus=self.corpus.id)
        wanted, report.editions = self.plan()
        report.held = dict(self.held)
        report.wanted = len(wanted)
        known = self._recorded()

        missing: list[Wanted] = []
        for item in wanted:
            target = self.root / item.path
            if target.is_file():
                if item.size is not None and target.stat().st_size != item.size:
                    report.conflicts.append(
                        f"{item.path}: {target.stat().st_size:,} bytes on disk, "
                        f"{item.size:,} listed"
                    )
                elif item.path not in known and not dry_run:
                    self._record(item, target, sha256_file(target), note="present")
                report.present += 1
                continue
            if not dry_run:
                missing.append(item)

        def fetch_one(item: Wanted) -> tuple[str, int]:
            try:
                return self._download(item, self.root / item.path)
            finally:
                self._sleep(self.spec.delay_s)

        # ! Downloads run `concurrency` at a time; the manifest and the report are written
        # here, in the order results arrive, by this thread alone.
        with ThreadPoolExecutor(max_workers=self.spec.concurrency) as pool:
            futures = {pool.submit(fetch_one, item): item for item in missing}
            for future in as_completed(futures):
                item = futures[future]
                try:
                    digest, size = future.result()
                except Exception as exc:  # noqa: BLE001 — one file must not end the run
                    report.failed.append((item.path, f"{type(exc).__name__}: {exc}"))
                    continue
                self._record(item, self.root / item.path, digest)
                report.downloaded += 1
                report.bytes += size
                if on_progress:
                    on_progress(report, item)

        listed = sorted(w.path for w in wanted)
        archived = self.spec.kind in ("archive_index", "archive_url") or (
            self.spec.kind in ("listing", "sparql")
            and bool(self.corpus.provenance.archive_suffix)
        )
        cited = self.spec.kind in ("listing", "json_api")
        if cited and not archived and report.complete and not dry_run:
            self._cite({w.path: w.page or w.url for w in wanted})
        if archived and report.complete and not dry_run and self.spec.index:
            folders = [(w, self._unpack(w)) for w in wanted]
            report.unpacked = sum(len(m) for _, m in folders)
            suffix = self.corpus.provenance.archive_suffix or ""
            listed = [
                d
                for w, members in folders
                for d in self._indexed(w.path[: len(w.path) - len(suffix)], members)
            ]
        elif archived and report.complete and not dry_run:
            unpacked = [(w, self._unpack(w)) for w in wanted]
            members = [m for _, found in unpacked for m in found]
            report.unpacked = len(members)
            if self.corpus.provenance.url_map and not self.spec.records:
                # ! Each member is cited as the archive it was read from: `<url>#<member>`.
                # An archive saved under a name of its own (`cap_1_300_<edition>.zip`) or in
                # a folder per collection (`CASS/…`) has no URL `base_url` could make.
                suffix = self.corpus.provenance.archive_suffix or ""
                self._cite(
                    {
                        m: f"{w.url}#{m[len(w.path) - len(suffix) + 1 :]}"
                        for w, found in unpacked
                        for m in found
                    }
                )
            listed = (
                self._split(members)
                if self.spec.records
                else sorted(
                    m
                    for m in members
                    if not self.spec.documents
                    or any(fnmatch.fnmatchcase(m, f"*/{glob}") for glob in self.spec.documents)
                )
            )

        if self.spec.newest is not None and report.complete and not dry_run:
            listed = _newest(listed, self.spec.newest)

        # ! Written only when the snapshot is whole. A list naming files that were never
        # fetched would make the next extraction a partial corpus that looks complete.
        if report.complete and not dry_run and self.corpus.sources.snapshot:
            snapshot = self.root / self.corpus.sources.snapshot
            lines = [
                f"# {self.corpus.id} · {datetime.now(UTC).isoformat(timespec='seconds')}",
                *(f"# {group} {edition}" for group, edition in sorted(report.editions.items())),
                *listed,
            ]
            temporary = snapshot.with_suffix(snapshot.suffix + ".part")
            temporary.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
            os.replace(temporary, snapshot)
            report.snapshot = str(snapshot)
        report.seconds = time.time() - started
        return report

    def _download(self, item: Wanted, target: Path) -> tuple[str, int]:
        """Download to `<target>.part`, then rename.

        ! A transport failure keeps the `.part`, and the next attempt (a retry, or the next
        run) asks for the rest with `Range`: a 1.75 GB dump that stalls 13 MB from its end
        costs 13 MB, ✗ the whole download again. A server that ignores `Range` (200, ✗ 206)
        is read from the start. An HTTP error or a wrong size drops the `.part`.
        """
        target.parent.mkdir(parents=True, exist_ok=True)
        partial = target.with_name(target.name + ".part")
        compressed = self.spec.kind == "ecfr"

        def have() -> int:
            return partial.stat().st_size if partial.is_file() else 0

        def resume() -> dict[str, str]:
            held = 0 if compressed else have()
            return {"Range": f"bytes={held}-"} if held else {}

        def write(stream: BinaryIO) -> tuple[str, int]:
            digest = hashlib.sha256()
            size = 0
            resumed = not compressed and have() > 0 and getattr(stream, "status", None) == 206
            if resumed:
                with open(partial, "rb") as held:
                    while block := held.read(READ_BLOCK):
                        digest.update(block)
                        size += len(block)
            with open(partial, "ab" if resumed else "wb") as handle:
                while block := stream.read(READ_BLOCK):
                    handle.write(block)
                    digest.update(block)
                    size += len(block)
            return digest.hexdigest(), size

        try:
            digest, size = self._retrying(
                item.url, write, compressed=compressed, accept=self.spec.accept, extra=resume
            )
        except urllib.error.HTTPError:
            partial.unlink(missing_ok=True)
            raise
        if item.size is not None and size != item.size:
            partial.unlink(missing_ok=True)
            raise OSError(f"got {size:,} bytes, listing says {item.size:,}")
        if size == 0:
            partial.unlink(missing_ok=True)
            raise OSError("empty response")
        os.replace(partial, target)
        return digest, size

    # -- manifest ---------------------------------------------------------------
    @property
    def manifest_path(self) -> Path:
        return self.root / MANIFEST

    def _recorded(self) -> set[str]:
        if not self.manifest_path.is_file():
            return set()
        with open(self.manifest_path, encoding="utf-8") as handle:
            return {json.loads(line)["path"] for line in handle if line.strip()}

    def _record(self, item: Wanted, target: Path, digest: str, *, note: str = "") -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        entry = {
            "path": item.path,
            "url": item.url,
            "bytes": target.stat().st_size,
            "sha256": digest,
            "group": item.group,
            "fetched_at": datetime.now(UTC).isoformat(timespec="seconds"),
        }
        if note:
            entry["note"] = note
        with open(self.manifest_path, "a", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(entry, ensure_ascii=False) + "\n")


_VOLUME = re.compile(r"vol(\d+)\.xml$", re.IGNORECASE)


def _missing_volumes(newer: list[dict[str, Any]], older: list[dict[str, Any]]) -> list[str]:
    """Volume numbers the older edition has and the newer one does not.

    ! By number, not by count. govinfo's 2026 title 14 lists `vol0`, a byte-for-byte copy of
    `vol3`, and no `vol1`: five files against five, so a count passed an edition missing a
    volume. A name without a number falls back to the count.
    """

    def numbers(files: list[dict[str, Any]]) -> set[int] | None:
        found = [_VOLUME.search(str(f.get("name", ""))) for f in files]
        return None if not all(found) else {int(m.group(1)) for m in found if m}

    new, old = numbers(newer), numbers(older)
    if new is None or old is None:
        return [] if len(newer) >= len(older) else [f"{len(older) - len(newer)} unnamed"]
    return [str(n) for n in sorted(old - new)]


__all__ = ["FetchReport", "Fetcher", "Wanted"]
