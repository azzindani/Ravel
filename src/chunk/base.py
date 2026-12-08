"""The chunker registry, and the one place provenance is filled in.

A chunker is a pure function `canonical document → [chunk]`, registered by id with a
declared version (`CHUNKING.md` §2). A corpus definition names one; the variant harness
sweeps them by id. Neither imports a chunker directly.

! Chunkers decide **grouping only**. They choose which blocks belong together and what
to call the result; they never assemble a `Chunk` themselves. `Builder` does that, and
it is the single place that reads provenance off the canonical document and computes a
chunk id. This is deliberate: "never emit a chunk without full provenance"
(`CLAUDE.md` §7.4) is a rule six chunkers can each forget, and a structure only one
piece of code can get wrong. Vera enforces provenance immutability with a database
trigger; Ravel must never be the reason it fires.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable, Iterable, Iterator, Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol

from canon import Block, BlockType, CanonicalDoc
from canon.render import render_table
from chunk.models import PATH_SEP, Chunk, chunk_id
from spec import Facts, Profile

#: Block types that carry document content. Page furniture and captions are excluded
#: from bodies — a running header repeated on 400 pages is noise that would otherwise
#: dominate keyword statistics for the whole corpus.
BODY_TYPES = frozenset({BlockType.PARAGRAPH, BlockType.LIST_ITEM, BlockType.FORMULA})

#: ! A CJK character is a piece of its own. Japanese and Chinese are written without spaces,
#: and `\w+` matches a whole run of kanji and kana as one word: Japan's articles came out at a
#: median of 17 "tokens" (2026-11-22), so none would ever split. One per character runs high
#: against Qwen3's tokenizer, the safe direction. Text with no CJK is counted as before.
_CJK = "぀-ヿ㐀-䶿一-鿿豈-﫿ｦ-ﾟ"
_WORD = re.compile(rf"[{_CJK}]|[^\W{_CJK}]+|[^\w\s]")

#: Tokens per whitespace-delimited piece, for the default estimator. Measured against
#: Qwen3's tokenizer on Indonesian legal prose, which is sub-word heavy: `menyelenggarakan`
#: is one word and four tokens.
TOKENS_PER_WORD = 1.35


def estimate_tokens(text: str) -> int:
    """A tokenizer-free token estimate.

    ! An estimate on purpose. Loading a tokenizer here would put a model download on
    the path of a stage whose whole value is being cheap and re-runnable, and would
    tie chunk boundaries to one embedder — so re-chunking would be required to change
    models, collapsing the Phase B boundary this project is built around. The true
    count is recorded at embed time, where the tokenizer already exists.

    ! Wrong, and corrected 2026-11-28: it was believed to run ~10% high on Indonesian
    legal text. Measured against Qwen3's tokenizer it reads 1.44x low there (p99 2.36x),
    0.55x high on Japanese: every corpus with a real embedder now counts with its
    tokenizer instead (`chunk.tokens`). This remains for embedders that have none.
    """
    return int(len(_WORD.findall(text)) * TOKENS_PER_WORD)


TokenCounter = Callable[[str], int]

#: A sentence's end: `.`, `!` or `?`, a closing quote or bracket, then space, where the next
#: word opens with a capital (so `bl.a. genom` is not an end, nor `prop. 2022/23:143`: a
#: digit after an abbreviation is the rest of its citation); or a CJK full stop.
_STOP = re.compile(r"[.!?]+[\"'”’)\]]*\s+|[。！？]\s*")
_SPACE = re.compile(r"\s+")


def _cuts(text: str, level: int) -> list[str]:
    """`text` as consecutive stretches, cut after each sentence (level 0) or word (1)."""
    ends: list[int] = []
    if level == 0:
        for m in _STOP.finditer(text):
            nxt = text[m.end() : m.end() + 1]
            if not nxt or nxt.isupper() or m.group().strip()[-1] in "。！？":
                ends.append(m.end())
    else:
        ends = [m.end() for m in _SPACE.finditer(text)]
    starts = [0, *ends]
    return [text[a:b] for a, b in zip(starts, [*ends, len(text)], strict=True) if a < b]


def _fit_text(text: str, budget: int, count: TokenCounter, level: int = 0) -> list[str]:
    """`text` as consecutive stretches of at most `budget` tokens, joined back verbatim.

    Whole sentences are packed together; a sentence over the budget is packed by words,
    and a word over it (a run with no space) is cut by characters. Stretches are counted
    one by one and packed to 97% of the budget, since a joined text can count a token or
    two more than its parts; a stretch still over is packed again a level finer.
    """
    if count(text) <= budget:
        return [text]
    if level >= 2:
        step = max(1, len(text) * budget // max(count(text), 1))
        pieces: list[str] = []
        i = 0
        while i < len(text):
            n = step
            while n > 1 and count(text[i : i + n]) > budget:
                n = n * 9 // 10
            pieces.append(text[i : i + n])
            i += n
        return pieces
    stretches = _cuts(text, level)
    if len(stretches) < 2:
        return _fit_text(text, budget, count, level + 1)
    room = budget * 97 // 100
    out: list[str] = []
    current, spent = "", 0
    for stretch in stretches:
        cost = count(stretch)
        if cost > room:
            if current:
                out.append(current)
                current, spent = "", 0
            out.extend(_fit_text(stretch, budget, count, level + 1))
            continue
        if current and spent + cost > room:
            out.append(current)
            current, spent = "", 0
        current += stretch
        spent += cost
    if current:
        out.append(current)
    return [p for piece in out for p in _fit_text(piece, budget, count, level + 1)]


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class ChunkConfig:
    """Knobs shared by every chunker, plus per-chunker `params`.

    `config_hash` folds all of it into the chunk id, so two variants of one corpus
    produce disjoint id spaces and cannot silently reuse each other's rows
    (`LOOPHOLES.md` §1).
    """

    max_tokens: int = 512
    """Upper bound on a chunk body. A structural unit larger than this is split into
    `part n of m` pieces rather than truncated."""

    min_tokens: int = 16
    """Below this a chunk is merged forward rather than emitted.

    A retrieved fragment reading only `Pasal 12` helps nobody, and hundreds of them
    dilute every similarity score in the corpus.
    """

    overlap_tokens: int = 0
    """Overlap between size-split pieces. 0 by default: clean boundaries, no duplicated
    text, smaller corpus. `CHUNKING.md` §7 leaves this a per-corpus variant dimension."""

    carry_parent: bool = True
    """Prepend a unit's own lead-in text to each of its sub-units.

    An `ayat` is routinely meaningless alone — the pasal's opening line carries the
    subject the ayat only qualifies.
    """

    carry_parent_max_tokens: int = 64
    """Longest lead-in worth carrying. Above this the unit is split instead.

    ! Measured, not guessed. Without a cap, a `Mengingat` section whose lead-in is its
    whole enumerated list of statutes was prepended to all 40 of its sub-units, and 40
    chunks came out with near-identical 150-token preambles and their actual content
    pushed past the budget. Carrying is for a one-line subject, not for a section.
    """

    include_tables: bool = True
    """Emit each table as its own chunk, with its caption and heading path."""

    tokenizer: str = "estimate"
    """What `max_tokens` and `min_tokens` count: `model@revision`, the embedder's own
    tokenizer, or `estimate` for an embedder that has none (`chunk.tokens`). Set by the
    chunking run from the corpus's embedder (`STANDARD.md` §2), and part of the hash."""

    params: dict[str, Any] = field(default_factory=dict)
    """Chunker-specific settings. Validated by the chunker, hashed like everything else."""

    @property
    def config_hash(self) -> str:
        payload = {
            "max_tokens": self.max_tokens,
            "min_tokens": self.min_tokens,
            "overlap_tokens": self.overlap_tokens,
            "carry_parent": self.carry_parent,
            "carry_parent_max_tokens": self.carry_parent_max_tokens,
            "include_tables": self.include_tables,
            "params": self.params,
            # ! Only when it is a tokenizer: every config that counts by estimate keeps the
            # hash it had, so its chunk ids are unchanged.
            **({"tokenizer": self.tokenizer} if self.tokenizer != "estimate" else {}),
        }
        canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(canonical.encode()).hexdigest()[:16]


# ---------------------------------------------------------------------------
# Building chunks
# ---------------------------------------------------------------------------
@dataclass
class Builder:
    """Turns a group of blocks into a `Chunk`, with provenance and a deterministic id.

    ! The only constructor of `Chunk` in the codebase. Everything a chunk asserts about
    where it came from is read here, from the canonical document, once.
    """

    doc: CanonicalDoc
    chunker: str
    version: str
    config: ChunkConfig
    profile: Profile | None = None
    count_tokens: TokenCounter = estimate_tokens
    _seq: int = field(default=0, init=False, repr=False)
    facts: Facts | None = None
    """The document's own facts, set once by a chunker that reads them. Stamped on every
    chunk of the document, so the exact-identifier path never has to join to find them."""

    def body_of(self, blocks: Sequence[Block]) -> str:
        """Verbatim text of a block group, in reading order."""
        return "\n\n".join(b.text.strip() for b in blocks if b.text.strip())

    def make(
        self,
        blocks: Sequence[Block],
        *,
        body: str | None = None,
        locator: str | None = None,
        identifier: str | None = None,
        part: tuple[int, int] = (1, 1),
        attrs: dict[str, Any] | None = None,
        extra_block_ids: Sequence[str] = (),
        chapter: str | None = None,
        article: str | None = None,
    ) -> Chunk | None:
        """One chunk, or None when there is nothing worth emitting.

        `body` may be supplied when the chunker composed text the blocks alone do not
        give — a carried parent lead-in, or a rendered table. It must still be text
        that appears in the document; composing is allowed, inventing is not.

        `extra_block_ids` names blocks whose text reached the body without being in
        `blocks` — a carried lead-in, most often. ! Without it the debugging path is
        broken exactly where it is most needed: a reader questioning the first sentence
        of a chunk would find no block to check it against.
        """
        text = (body if body is not None else self.body_of(blocks)).strip()
        if not text:
            return None
        attrs = attrs or {}
        facts = self.facts or Facts()

        block_ids = [*extra_block_ids, *(b.id for b in blocks)]
        heading_path = self._heading_path(blocks)
        # A locator the chunker did not supply falls back to structure, never to an
        # index — "block 412" is not something a human can check against a source.
        full_locator = locator or heading_path or ""
        page = next((b.page for b in blocks if b.page is not None), None)

        seq, self._seq = self._seq, self._seq + 1
        return Chunk(
            id=chunk_id(
                doc_id=self.doc.doc_id,
                chunker=self.chunker,
                version=self.version,
                config_hash=self.config.config_hash,
                locator=f"{full_locator}#{part[0]}/{part[1]}",
                # ! The document's own coordinates — every constituent block, not
                # just the first. Anchoring on the first alone still collided on the
                # real corpus: a carried lead-in makes sibling chunks share their
                # opening blocks, so what distinguishes them is the tail.
                anchor=",".join(block_ids) or str(attrs.get("table_id", "")),
                body=text,
            ),
            doc_id=self.doc.doc_id,
            body=text,
            token_count=self.count_tokens(text),
            part=part,
            seq=seq,
            block_ids=block_ids,
            source_title=self.doc.source.title,
            source_url=self._url(),
            source_sha256=self.doc.source.sha256,
            locator_page=page,
            locator_section=locator or None,
            heading_path=heading_path or None,
            identifier=identifier,
            regulation_type=facts.regulation_type,
            enacting_body=facts.enacting_body,
            regulation_number=facts.regulation_number,
            year=facts.year,
            about=facts.about,
            effective_date=facts.effective_date,
            chapter=chapter,
            article=article,
            chunker=self.chunker,
            chunker_version=self.version,
            config_hash=self.config.config_hash,
            profile=self.profile.ref if self.profile else None,
            attrs=attrs,
        )

    def split(
        self,
        blocks: Sequence[Block],
        *,
        locator: str | None = None,
        identifier: str | None = None,
        attrs: dict[str, Any] | None = None,
        lead: str = "",
        lead_block_ids: Sequence[str] = (),
        chapter: str | None = None,
        article: str | None = None,
    ) -> Iterator[Chunk]:
        """Emit a block group, splitting it into parts if it exceeds `max_tokens`.

        Splits fall on block boundaries. A block is the smallest verbatim unit the
        canonical format defines, and splitting inside one would cut mid-sentence for
        no gain that a smaller `max_tokens` would not give more honestly.
        """
        if self.config.params.get("long_blocks") == "sentences":
            blocks = [piece for block in blocks for piece in self._sentences(block)]
        groups = self._by_budget(blocks, lead=lead)
        total = len(groups)
        for n, group in enumerate(groups, start=1):
            body = self.body_of(group)
            if lead and n == 1:
                body = f"{lead}\n\n{body}" if body else lead
            chunk = self.make(
                group,
                body=body,
                locator=locator,
                identifier=identifier,
                part=(n, total),
                attrs=attrs,
                extra_block_ids=lead_block_ids if (lead and n == 1) else (),
                chapter=chapter,
                article=article,
            )
            if chunk:
                yield chunk

    def _sentences(self, block: Block) -> list[Block]:
        """A block longer than `max_tokens` as pieces that fit, cut after a sentence's end.

        ! Only where the profile asks (`params.long_blocks: sentences`). A block is the
        smallest verbatim unit, and is otherwise kept whole (`STANDARD.md` §2); but a
        publisher that marks no paragraph at all leaves a block no embedder reads past
        8,192 tokens of: the Riksdag's justified `<pre>` reports and its unmarked bills,
        up to 236,193 tokens each (se_riksdagen, 2026-12-08). Each piece is the same block
        (its id, its page), a stretch of its text verbatim. A sentence longer than the
        budget is cut between words, and a run with no space between characters.
        """
        budget = self.config.max_tokens
        text = block.text.strip()
        if not text or self.count_tokens(text) <= budget:
            return [block]
        pieces = [p for p in _fit_text(text, budget, self.count_tokens) if p.strip()]
        return [block.model_copy(update={"text": piece.strip()}) for piece in pieces]

    def _by_budget(self, blocks: Sequence[Block], *, lead: str = "") -> list[list[Block]]:
        """Block groups whose body, as `split` writes it, is at most `max_tokens`.

        ! A part is measured as the text it becomes, not as the sum of its blocks. The
        `\\n\\n` that `body_of` puts between blocks is a token of its own: Japanese
        appendix tables are 1,500 one-cell blocks, and parts whose blocks summed to
        exactly 4,096 were 5,600 tokens long (`jp_egov`, 2026-11-28). Each block is
        charged its separator, and a group the sum puts near the budget is counted whole
        and gives its last blocks to the next group until it fits. A single block larger
        than the budget still goes in alone rather than being dropped or cut.
        """
        budget = self.config.max_tokens
        sep = self.count_tokens("\n\n")
        spent = self.count_tokens(lead) if lead else 0
        groups: list[list[Block]] = [[]]
        sums: list[int] = [spent]
        for block in blocks:
            text = block.text.strip()
            cost = self.count_tokens(text) if text else 0
            if groups[-1] and spent + cost + sep > budget:
                groups.append([])
                spent = 0
                if self.config.overlap_tokens:
                    carried = self._overlap(groups[-2])
                    groups[-1].extend(carried)
                    spent += sum(self.count_tokens(b.text) + sep for b in carried)
                sums.append(spent)
            spent += cost + (sep if spent and text else 0)
            groups[-1].append(block)
            sums[-1] = spent
        near = budget - budget // 8
        pairs = [(g, s) for g, s in zip(groups, sums, strict=True) if g]
        return self._fit(pairs, lead=lead, near=near)

    def _fit(
        self, pairs: list[tuple[list[Block], int]], *, lead: str, near: int
    ) -> list[list[Block]]:
        """Count each group that may be over as the body it becomes, and move its last
        blocks to the next group until it fits. A group that received blocks is counted
        again; one of a single block may stay over."""
        budget = self.config.max_tokens
        out: list[list[Block]] = []
        queue = [(g, s < near) for g, s in pairs]
        while queue:
            group, small = queue.pop(0)
            prefix = lead if not out else ""
            spill: list[Block] = []
            while not small and len(group) > 1 and self._body_tokens(group, prefix) > budget:
                spill.insert(0, group.pop())
            if spill:
                if queue:
                    queue[0] = (spill + queue[0][0], False)
                else:
                    queue.append((spill, False))
            out.append(group)
        return out

    def _body_tokens(self, group: Sequence[Block], lead: str) -> int:
        body = self.body_of(group)
        if lead:
            body = f"{lead}\n\n{body}" if body else lead
        return self.count_tokens(body)

    def _overlap(self, previous: Sequence[Block]) -> list[Block]:
        carried: list[Block] = []
        spent = 0
        for block in reversed(previous):
            cost = self.count_tokens(block.text)
            if spent + cost > self.config.overlap_tokens:
                break
            carried.insert(0, block)
            spent += cost
        return carried

    def tables(self) -> Iterator[Chunk]:
        """One chunk per table, rendered as a markdown grid.

        A table's cells are the truth (`CANONICAL_FORMAT.md`); the grid is a lossy
        rendering of them, which is the right trade for retrieval — but it is why the
        chunk carries the table id in `attrs`, so the exact cells stay reachable.
        """
        if not self.config.include_tables:
            return
        for table in self.doc.tables:
            grid = render_table(table).strip()
            if not grid:
                continue
            anchor = next((b for b in self.doc.blocks if b.ref == table.id), None)
            blocks = [anchor] if anchor else []
            heading = PATH_SEP.join(anchor.heading_path) if anchor else ""
            locator = table.caption or heading or table.id
            chunk = self.make(
                blocks,
                body=grid,
                locator=locator,
                attrs={"table_id": table.id, "kind": "table"},
            )
            if chunk:
                yield chunk

    def _heading_path(self, blocks: Sequence[Block]) -> str:
        for block in blocks:
            if block.heading_path:
                return PATH_SEP.join(block.heading_path)
        return ""

    def _url(self) -> str:
        url = self.doc.source.url
        if not url:
            # ! Never synthesized (`CHUNKING.md` §4.1). A plausible URL that was never
            # verified is worse than a missing one: it looks like a citation.
            raise ValueError(
                f"{self.doc.source.path}: no source_url · a corpus definition must "
                f"supply provenance.base_url before its documents can be chunked"
            )
        return url


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------
class ChunkFn(Protocol):
    def __call__(self, doc: CanonicalDoc, builder: Builder) -> Iterable[Chunk]: ...


@dataclass(frozen=True, slots=True)
class Entry:
    id: str
    version: str
    fn: ChunkFn
    doc: str = ""

    @property
    def ref(self) -> str:
        return f"{self.id}@{self.version}"


_REGISTRY: dict[str, Entry] = {}


def chunker(chunk_id_: str, *, version: str) -> Callable[[ChunkFn], ChunkFn]:
    """Register a chunking function under an id.

    ! Bump `version` whenever the output changes. It is in every chunk id, so a bump
    invalidates the old rows instead of mixing two chunkers' output in one table.
    """

    def register(fn: ChunkFn) -> ChunkFn:
        if chunk_id_ in _REGISTRY and _REGISTRY[chunk_id_].fn is not fn:
            raise ValueError(f"chunker {chunk_id_!r} is already registered")
        _REGISTRY[chunk_id_] = Entry(
            id=chunk_id_, version=version, fn=fn, doc=(fn.__doc__ or "").strip()
        )
        return fn

    return register


def get(chunk_id_: str) -> Entry:
    if chunk_id_ not in _REGISTRY:
        raise KeyError(f"no chunker {chunk_id_!r} · known: {sorted(_REGISTRY)}")
    return _REGISTRY[chunk_id_]


def available() -> list[Entry]:
    return [_REGISTRY[k] for k in sorted(_REGISTRY)]
