"""Where a person reads each document: the publisher's own page for it.

Why this exists
---------------
`source_url` is provenance: where the bytes came from. For most corpora that is a bulk archive
member (`...legi_global.tar.gz#legi/...`) or an API
(`.../legislacion-consolidada/id/BOE-A-...`), right for verification by a machine and useless
as a link in an answer. The publisher also
serves each law as a page, at an address it documents (`https://www.boe.es/buscar/act.php?
id=BOE-A-2015-11430`). A corpus declares that address in `pages:`, and this module writes it
per document (`docs/pipeline/PAGES.md`).

What is data and what is code
-----------------------------
The template and where each of its fields comes from are the corpus file's. This module fills
the template from each document's own columns, and **checks** it: a sample of the pages is
fetched, and a template any of whose sample does not answer is refused. A page is never
guessed at query time; Vera serves what this wrote, beside `source_url`, ✗ instead of it.
"""

from __future__ import annotations

import random
import re
import string
import urllib.error
import urllib.request
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from typing import Any

from spec.corpus import PagesSpec

__all__ = ["BLOCKED", "PagesReport", "fill", "pages", "verify"]


@dataclass
class PagesReport:
    documents: int = 0
    pages: int = 0
    missing_field: int = 0
    checked: list[tuple[str, int]] = field(default_factory=list)


def fill(spec: PagesSpec, doc: dict[str, Any]) -> str | None:
    """The page of one document, or `None` when a field the template needs is absent."""
    values: dict[str, str] = {}
    for name, src in spec.fields.items():
        raw = doc.get(src.column)
        if raw is None or str(raw) == "":
            return None
        text = str(raw)
        if src.pattern:
            m = re.search(src.pattern, text)
            if m is None:
                return None
            text = m.group(1) if m.groups() else m.group(0)
        if src.map:
            if text not in src.map:
                return None
            text = src.map[text]
        values[name] = text
    return string.Formatter().vformat(spec.template, (), values)


def pages(
    spec: PagesSpec, docs: Iterable[dict[str, Any]]
) -> tuple[dict[str, str], PagesReport]:
    """`doc_id → page` for every document the template can be filled for."""
    report = PagesReport()
    out: dict[str, str] = {}
    for doc in docs:
        report.documents += 1
        page = fill(spec, doc)
        if page is None:
            report.missing_field += 1
            continue
        out[doc["doc_id"]] = page
    report.pages = len(out)
    return out, report


# ! A bot check answers 403/503 with its own page: the publisher's address may be right, but a
# script cannot tell, so it is neither a page nor a missing one. Matched on what the checks
# say (Cloudflare's "Just a moment...", RIS's "Security Check"), measured 2026-12-19.
_CHALLENGE = re.compile(r"Just a moment|Security Check|cf-chl|captcha", re.I)
BLOCKED = -1


def _context() -> Any:
    """The operating system's certificates where available: Python's own bundle lacks the
    intermediate law.moj.gov.tw serves without (`URLError` on every page, 2026-12-19)."""
    import ssl

    try:
        import truststore

        return truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    except ImportError:  # pragma: no cover - truststore ships with uv's pip
        return ssl.create_default_context()


def _status(url: str, user_agent: str, *, tries: int = 3, pause: float = 2.0) -> int:
    """The HTTP status of `url`, `BLOCKED` for a bot check, 0 for no answer.

    ! 429 and a 5xx that is not a bot check are retried with a growing pause: a publisher
    rate-limiting twenty quick requests (legislation.gov.uk, 6 of 20) is not a dead link.
    """
    import time

    ctx = _context()
    status = 0
    for attempt in range(tries):
        req = urllib.request.Request(url, headers={"User-Agent": user_agent}, method="GET")
        try:
            with urllib.request.urlopen(req, timeout=30, context=ctx) as response:
                return int(response.status)
        except urllib.error.HTTPError as exc:
            body = exc.read(4096).decode("utf-8", "replace")
            if exc.code in (403, 503) and (
                _CHALLENGE.search(body) or exc.headers.get("cf-mitigated")
            ):
                return BLOCKED
            status = int(exc.code)
            if status != 429 and status < 500:
                return status
        except Exception:  # noqa: BLE001 - unreachable counts as no answer, retried
            status = 0
        time.sleep(pause * (attempt + 1))
    return status


def verify(
    spec: PagesSpec,
    found: dict[str, str],
    *,
    seed: int = 0,
    user_agent: str = "ravel-fetch/1.0",
    status: Callable[[str, str], int] = _status,
) -> list[tuple[str, int]]:
    """Fetch `spec.verify` pages at random; each `(url, status)`, `BLOCKED` for a bot check.

    ! The caller refuses the template unless every one answers below 400: a link that leads
    nowhere is worse in an answer than no link, and a page behind a bot check is unverified.
    """
    import time

    urls = sorted(set(found.values()))
    sample = random.Random(seed).sample(urls, min(spec.verify, len(urls)))
    out = []
    for u in sample:
        out.append((u, status(u, user_agent)))
        time.sleep(spec.pause_s)
    return out
