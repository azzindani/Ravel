"""Document profiles: the declarative half of parsing.

A **profile** is everything Ravel knows about a *kind of document* — how to tell it
apart, what its structure markers look like, how to read its identity, what counts as
boilerplate. It lives in `registry/profiles/<id>@<version>.yaml`, not in Python.

Why this is a file and not code
-------------------------------
`ABSORPTION.md` §4 records the failure this prevents. The knowledge needed to parse
Indonesian regulations existed in `06_ID_Legal/core/legal_vocab.py` — and the parser,
living in a notebook, hardcoded `PERATURAN MENTERI KEUANGAN` instead. The result was
10.66% `Unknown` regulation_type across 748,558 rows. Knowledge that lives in code is
knowledge that does not reach the person who needs it.

So: the engine is generic and the corpus knowledge is data. A new document family is a
new YAML file, reviewed like code, versioned like code, hashed into `config_hash` like
code — but requiring none.

Two layers, deliberately
------------------------
`*Spec` models are pure data validated from YAML. `Profile` is the compiled runtime
object built from a spec: regexes compiled once, alternations expanded, lookups
indexed. Keeping them apart means the spec stays hashable and serializable while the
runtime stays fast, and neither has to compromise for the other.
"""

from __future__ import annotations

import hashlib
import json
import re
import string
from dataclasses import dataclass, field
from pathlib import PurePosixPath
from typing import Any, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

#: Levels deeper than this cannot be expressed in the canonical format.
MAX_LEVEL = 16

_FLAGS = {
    "ignorecase": re.IGNORECASE,
    "multiline": re.MULTILINE,
    "dotall": re.DOTALL,
    "verbose": re.VERBOSE,
}


def _digest(payload: Any) -> str:
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(canonical.encode()).hexdigest()[:16]


class Base(BaseModel):
    model_config = ConfigDict(extra="forbid")


class UnitSpec(Base):
    """One structural marker: what it looks like and how deep it sits."""

    name: str
    level: int = Field(ge=1, le=MAX_LEVEL)
    pattern: str
    ignorecase: bool = True
    """Match the marker case-insensitively.

    ! Set this False for any marker that is also an ordinary word. `PENJELASAN` heads
    the explanatory annex of an Indonesian regulation, and `Penjelasan realisasi ini
    karena ...` is a sentence. Matched case-insensitively the sentence became a
    heading, and on the real corpus that produced 2,310 chunks locating themselves at
    `Penjelasan` and another 1,112 at the sentence itself — an ambiguous citation is
    one a reader cannot follow.
    """

    marker_only: bool = False
    """Nothing may follow the marker on the same line.

    ! Set this for any unit whose name commonly opens a sentence. In Indonesian
    regulations `Pasal 9 dihapus.` is prose, not a heading; without this flag the
    chunker splits the document at every amendment clause.
    """

    role: Literal["chapter", "article"] | None = None
    """What this unit is to a reader's citation.

    `chapter` units name the grouping a chunk sits in (`BAB III - KETENTUAN UMUM`);
    `article` units name the thing cited (`Pasal 5`). Declared rather than inferred from
    `level`, because depth says how a marker nests and not what a reader calls it.
    """

    region: str | None = None
    """Label for the part of the document this marker opens, until another one does.

    `PENJELASAN` opens the explanatory annex; every pasal after it belongs to the annex
    and not to the body, which is what lets one `Pasal 5` be told from the other.
    """

    article: str | None = None
    """Fixed label for a unit that is cited by name, not by number (`Pembukaan`)."""

    label: str | None = None
    """How a citation names this unit, built from the pattern's named groups: `Pasal
    {number}`. Whitespace inside a captured value is dropped, because OCR spaces digits
    (`Pasal 3 2` is pasal 32) and glues words (`BABIV`); the label is what a reader cites,
    so it is repaired there and the heading text, which is not stored in `body`, is not."""

    max_title_chars: int | None = None
    prose_tail: list[str] | None = None
    """Per-unit overrides of `structure.max_title_chars` and `structure.prose_tail`. A
    chapter title is routinely longer than 80 characters and ends in `.` or `,` in this
    corpus; a clause that opens `Pasal` is not, which is why the defaults are not looser."""


class MatchSpec(Base):
    """How the router decides a profile applies to a document."""

    mime: list[str] = Field(default_factory=list)
    content: list[str] = Field(default_factory=list)
    min_hits: int = Field(default=1, ge=0)
    priority: int = 0
    """Tie-breaker. The generic fallback sets this negative so anything specific wins."""


class ExplanationSpec(Base):
    """A chunk that reads as explanation is explanation, whatever heading it fell under.

    ! For the documents whose explanation heading the extractor lost. On the 1.7M corpus
    92,498 `Pasal` chunks sit in the `PENJELASAN` region its heading opened, and ~2,860 more
    fell under `PENUTUP`, `LAMPIRAN` or the last `BAB` because OCR garbled or dropped the
    heading. Their own text gives them away: an explanation opens `Ayat (1) Cukup jelas`,
    `Huruf a`, `Yang dimaksud dengan`, and the operative text never does (it writes `(1)`
    and `a.`).

    Applied per chunk, never as a region it opens, so `ravel bundle relabel` can apply the
    same rule to a built bundle and get what a rebuild would (`chunk.labels`).
    """

    region: str
    """The chapter such a chunk is labelled with: the region the lost heading would open."""
    article: str
    """Only chunks whose article label matches this (`^Pasal `): a `Pembukaan` that
    happens to open `Yang dimaksud dengan` is not an explanation of anything."""
    opens: str
    """How the chunk's body opens, after an optional repeat of the article label."""
    ignorecase: bool = True


class StructureSpec(Base):
    max_line_chars: int = Field(default=120, ge=1)
    max_title_chars: int = Field(default=80, ge=0)
    prose_tail: list[str] = Field(default_factory=lambda: [".", ":", ";", ","])
    units: list[UnitSpec] = Field(default_factory=list)
    sections: list[UnitSpec] = Field(default_factory=list)
    subunits: dict[str, str] = Field(default_factory=dict)
    opening: str | None = None
    """`article` label for what precedes the first marker: the title block of a regulation
    is its `Pembukaan`, and a chunk with no label at all cannot be cited."""
    explanation: ExplanationSpec | None = None
    from_markup: bool = False
    """The source's markup states its structure (XML: `SOURCE_US_CFR.md` §3). Headings are
    the extractor's, each naming its unit in `attrs.unit`; the structurer keeps them as they
    are and never promotes a line of text to a heading. A pattern is then a label rule
    only. The units must be declared at the levels the extractor gives them."""

    @model_validator(mode="after")
    def _names_unique(self) -> Self:
        names = [u.name for u in (*self.units, *self.sections)]
        duplicates = {n for n in names if names.count(n) > 1}
        if duplicates:
            raise ValueError(f"duplicate structural unit names: {sorted(duplicates)}")
        return self


_TEMPLATE_FIELD = re.compile(r"\{(\w+)\.(\w+)\}")
_FACT_FIELDS = frozenset(
    {"regulation_type", "enacting_body", "regulation_number", "year", "about", "effective_date"}
)


class MarkupIdentity(Base):
    """Identity read from the headings in force, for a document that holds many
    (`SOURCE_US_CFR.md` §4). A CFR volume carries dozens of parts from several agencies;
    one reading of its opening text would stamp them all with the first one's.

    Templates name `{unit.attr}`: an attribute the extractor stated on the heading of that
    unit currently in force (`{part.number}`, `{chapter.name}`). ! A template with any value
    missing yields None, never a partial string: `2 CFR Part ` is a citation that resolves
    to nothing, and a NULL can be counted.
    """

    scope: str
    """The unit at which the facts are re-read: every chunk under one `part` shares them."""
    facts: dict[str, str] = Field(default_factory=dict)
    """`Facts` field -> template. A template with no `{...}` is a constant."""
    identifier: dict[str, str | list[str]] = Field(default_factory=dict)
    """Unit -> the citation of a chunk whose deepest unit in force is that one. A list is
    tried in order and the first template that fills is the citation: `Art 97 § 1 AOEG 1977`
    where the provision states the article it is inside, `§ 7 BGB` where it does not."""

    values: dict[str, dict[str, str]] = Field(default_factory=dict, exclude_if=lambda v: not v)
    """`Facts` field -> {a value as the source states it: the value recorded}; an empty one
    records none. One court, several spellings: JADE states the Marseille court of appeal
    as `CAA de MARSEILLE`, `Cour Administrative d'Appel de Marseille` and `Cour
    administrative d'appel de Marseille`. A value not listed is kept as stated. ! Left out
    of the dump while empty: no other profile's hash moves."""
    valid: dict[str, str] = Field(default_factory=dict, exclude_if=lambda v: not v)
    """`Facts` field -> a regex its value must fully match, or the field records none: a
    value the source got wrong is left out, ✗ guessed at (CAPP dates a decision of 4 April
    2011 `0201-04-04`). Applied after `values`. ! Left out of the dump while empty."""

    @model_validator(mode="after")
    def _known_fields(self) -> Self:
        unknown = (set(self.facts) | set(self.values) | set(self.valid)) - _FACT_FIELDS
        if unknown:
            raise ValueError(f"identity.markup: unknown fact fields {sorted(unknown)}")
        for name, pattern in self.valid.items():
            try:
                re.compile(pattern)
            except re.error as e:
                raise ValueError(f"identity.markup.valid.{name}: {e}") from e
        return self

    def fact(self, name: str, value: str | None) -> str | None:
        """A rendered fact, as `values` records it and `valid` admits it."""
        if value is not None and name in self.values:
            value = self.values[name].get(value, value) or None
        if value is not None and name in self.valid:
            value = value if re.fullmatch(self.valid[name], value) else None
        return value

    @staticmethod
    def render(template: str, in_force: dict[str, dict[str, Any]]) -> str | None:
        missing = False

        def value(match: re.Match[str]) -> str:
            nonlocal missing
            found = str(in_force.get(match.group(1), {}).get(match.group(2)) or "").strip()
            missing = missing or not found
            return found

        out = _TEMPLATE_FIELD.sub(value, template)
        return None if missing else (re.sub(r"\s+", " ", out).strip() or None)

    def templates(self, unit: str) -> list[str]:
        """The identifier templates of `unit`, in the order they are tried."""
        found = self.identifier.get(unit)
        return [] if found is None else [found] if isinstance(found, str) else list(found)

    def units_named(self) -> set[str]:
        names = {self.scope, *self.identifier}
        cited = [t for unit in self.identifier for t in self.templates(unit)]
        for template in (*self.facts.values(), *cited):
            names.update(unit for unit, _ in _TEMPLATE_FIELD.findall(template))
        return names


class IdentitySpec(Base):
    """Patterns that read a document's own identity out of its text.

    `{types}` in any pattern expands to an alternation of `types`, so the list is
    maintained in one place and every pattern stays in sync with it.
    """

    types: list[str] = Field(default_factory=list)

    abbreviations: dict[str, str] = Field(default_factory=dict)
    """Full document type → the short form a citation uses (`UNDANG-UNDANG` → `UU`).

    ! Here rather than in the chunker for the same reason the types list is. A chunk's
    `identifier` is what Vera's exact-match bypass keys on, so the short forms decide
    whether a query naming `UU 28/2007` finds the document. That is corpus knowledge,
    and corpus knowledge that lives in Python is knowledge the next corpus cannot
    reuse (`ABSORPTION.md` §4).
    """

    authority: dict[str, int] = Field(default_factory=dict)
    """Document type → its rank in the legal hierarchy, highest first.

    ! Data, not a model. Indonesian regulation is a strict ladder set by UU 12/2011, so
    "how binding is this instrument" is a lookup — and a lookup that belongs in the
    registry rather than in a scorer, because the ladder is a property of the corpus and
    a different jurisdiction has a different one (`CLAUDE.md` §12).

    Vera's `SCORING.md` consumes this as one of six ranking factors, normalised as
    `authority = rank / 10`. Ravel's job is to compute it at ingest, where it is free,
    rather than leaving the engine to re-derive it per query from a string comparison.
    """

    title: str | None = None
    citation: str | None = None
    cross_ref: str | None = None
    enacting_body: str | None = None
    """Named group `body`: who issued the document, read from its title block.

    `{types}` expands as in the other patterns. The text is what sits between the type
    and the number (`PERATURAN BUPATI` `BANYUWANGI` `NOMOR 26`), so a regional
    regulation says which region without a list of every region.
    """

    about: str | None = None
    """Named group `about`: the subject line (`TENTANG ...`), searched in the title block."""

    dates: list[str] = Field(default_factory=list)
    """Patterns for the document's own date, most specific first.

    Named groups `day`, `month`, `year`. The first match that also validates wins, so a
    loose fallback can sit last without outranking a precise one. The notebook this was
    ported from kept 60 patterns in one list and took the first hit, which in practice
    meant the first date of any kind in the text.
    """

    months: list[str] = Field(default_factory=list)
    """Month names in calendar order. A numeric month is rendered as `months[n - 1]`."""

    month_aliases: dict[str, str] = Field(default_factory=dict)
    """Other spellings of a month -> the name in `months` (`Pebruari` -> `Februari`)."""

    flags: list[str] = Field(default_factory=list)

    markup: MarkupIdentity | None = None
    """Identity from heading attributes instead of patterns; read by the `markup` chunker."""

    @model_validator(mode="after")
    def _known_flags(self) -> Self:
        unknown = set(self.flags) - set(_FLAGS)
        if unknown:
            raise ValueError(
                f"unknown regex flags: {sorted(unknown)} · known: {sorted(_FLAGS)}"
            )
        return self


class CleanupSpec(Base):
    boilerplate: list[str] = Field(default_factory=list)
    min_indexable_chars: int = Field(default=0, ge=0)
    drop_truncated_duplicates: bool = False
    """Drop a block that ends in an ellipsis when the next block begins with the same words.

    A page break leaves the last words of a clause printed twice, the first time cut off
    (`e. menyiapkan...`, then `e. menyiapkan, pengolahan dan penyajian data`). The cut copy
    is repeated in full by the block after it, so removing it loses no word; a truncated
    block that is NOT followed by its own completion is kept, which a pattern alone cannot
    tell and is why this is a rule over neighbours and not another regex."""


class DefinitionsSpec(Base):
    """How a corpus's definitions provision opens, and how a question asks for a meaning.

    ! Read by Vera, not by Ravel. A definitions article mentions every term its law uses,
    so it matches nearly any question about that law; Vera ranks it after the law's other
    operative text unless the question asks what something means. Each entry is a regular
    expression, matched case-insensitively: `marker` within the first `window` characters
    of a chunk's body, `cues` in the question on word boundaries.
    """

    marker: list[str] = Field(min_length=1)
    cues: list[str] = Field(min_length=1)
    window: int = Field(default=200, ge=1)


class ScoringSpec(Base):
    """The vocabulary the query-independent ranking factors are computed from.

    ! This block exists because `generic@1.0.yaml` claims, in its own description,
    that "everything the `id_regulation` profile does, this does with different data
    and no code changes" — and that was not true. `enrich/factors.py` carried the
    annex and operative patterns as module-level regexes and the legal vocabulary as
    a 26-word frozenset, all Indonesian. A generic corpus got `legal_term_density`
    of ~0 on every row and a `completeness` that had quietly degraded to length
    alone, with nothing in the output saying so.

    That is the same rule `identity.authority` already follows, and for the same
    reason `ABSORPTION.md` §4 gives: corpus knowledge that lives in Python is
    knowledge the next corpus cannot reuse.

    ! Every field defaults to empty, and empty means the factor reports `None`
    rather than a confident zero. A profile that declares no vocabulary is making no
    claim about its corpus, which is different from claiming its corpus scores zero.
    """

    authority_scale: int = Field(default=10, ge=1)
    """What `identity.authority`'s ranks are divided by.

    ! A scale, not a maximum. Indonesian regulation tops out at 9 against a scale of
    10, deliberately: normalising against the highest rank *present* would make the
    same instrument score differently in a corpus that merely lacks a constitution.
    A corpus whose ladder runs 1-5 declares 5 here and its top instrument reaches
    1.0, exactly as UU does against 10.
    """

    annex: list[str] = Field(default_factory=list)
    """Patterns marking a chunk as annex-like: schedules, forms, appendices.

    Matched against `article` then `chapter`, anchored at the start. An annex is
    rarely the answer to a question about obligations.
    """

    operative: list[str] = Field(default_factory=list)
    """Patterns marking a chunk as operative text — the clause itself."""

    annex_score: float = Field(default=0.2, ge=0.0, le=1.0)
    operative_score: float = Field(default=1.0, ge=0.0, le=1.0)
    labelled_score: float = Field(default=0.6, ge=0.0, le=1.0)
    """A chunk that carries a label matching neither list. It is located but not
    classified, which is a weaker claim than either and a stronger one than nothing."""

    terms: list[str] = Field(default_factory=list)
    """The domain vocabulary whose density is the readable half of `completeness`.

    ! A whole provision states an obligation and a fragment usually does not — but
    "states an obligation" is spelled `wajib` in one corpus, `MUST` in another and
    `shall` in a third. The claim generalises; the words never do.
    """

    stopwords: list[str] = Field(default_factory=list)
    """Function words the engine drops before measuring term overlap.

    ! Read by Vera, not by Ravel: it is the input to the relevance floor
    (`SCORING.md` §3), and it is declared here so the engine stops compiling in a
    stop list that describes one language.
    """

    min_term_chars: int = Field(default=3, ge=1)
    """A token must be LONGER than this to count · at 3 the engine keeps 4+ characters.

    ! Strictly greater, not "at least". The distinction is one character and it moves
    Vera's relevance floor, which is a threshold fitted against one tokenisation --
    applying it to another is a cut nothing measured (`SCORING.md` §3). Documented
    here in the units the engine actually uses rather than the ones the name suggests.
    """

    definitions: DefinitionsSpec | None = None
    """The corpus's definitions provision · `None` declares none, and Vera reorders nothing
    for one, and `scoring_vocabulary` carries `null`."""

    def resolved(self, authority: dict[str, int]) -> dict[str, Any]:
        """The whole vocabulary, as one JSON document for `corpus_meta`.

        ! Takes `identity.authority` as an argument rather than reaching for it. The
        ladder lives under `identity` because it is how a document says what it *is*;
        it is consumed as a ranking factor. Both are true, and duplicating the table
        under `scoring:` so this method could read one object would create the exact
        drift this block exists to remove.

        Keys are uppercased here, once, rather than per candidate on every request in
        the engine.
        """
        out: dict[str, Any] = {
            "authority": {k.upper(): v for k, v in authority.items()},
            "authority_scale": self.authority_scale,
            "annex": list(self.annex),
            "operative": list(self.operative),
            "annex_score": self.annex_score,
            "operative_score": self.operative_score,
            "labelled_score": self.labelled_score,
            "terms": [t.lower() for t in self.terms],
            "stopwords": [w.lower() for w in self.stopwords],
            "min_term_chars": self.min_term_chars,
        }
        # ! Always present, null when undeclared: the engine reads this blind, and a key
        # that is sometimes absent is one a reader learns to guard.
        out["definitions"] = (
            self.definitions.model_dump() if self.definitions is not None else None
        )
        return out

    @model_validator(mode="after")
    def _annex_outranks_nothing(self) -> Self:
        # ! An annex scoring above an operative clause inverts the one thing this
        # factor exists to do. It is a legible thing to want for some corpus, and it
        # is not something to acquire by mistyping two numbers.
        if self.annex and self.operative and self.annex_score >= self.operative_score:
            raise ValueError(
                f"annex_score {self.annex_score} >= operative_score "
                f"{self.operative_score}: a schedule would outrank the clause it "
                "belongs to"
            )
        return self


#: The chunk fields a profile may name in `expected.coverage` and `derive.embed_text`.
#: Listed here, not read off `Chunk`, because `chunk` imports `spec`; a test asserts every
#: name is a real `Chunk` field, so the two cannot drift apart.
CHUNK_FIELDS = frozenset(
    {
        "body",
        "identifier",
        "regulation_type",
        "enacting_body",
        "regulation_number",
        "year",
        "about",
        "effective_date",
        "chapter",
        "article",
        "heading_path",
        "locator_section",
        "source_title",
    }
)


class ChunkDefaults(Base):
    """What this kind of document wants from the chunker. Every field is optional.

    ! None means "not stated", not "zero". Precedence is engine default < profile <
    corpus < variant, and a field the profile leaves out must fall through to the next
    layer rather than overwrite it with a default of its own.
    """

    chunker: str | None = None
    max_tokens: int | None = Field(default=None, ge=32)
    min_tokens: int | None = Field(default=None, ge=0)
    overlap_tokens: int | None = Field(default=None, ge=0)
    carry_parent: bool | None = None
    carry_parent_max_tokens: int | None = Field(default=None, ge=0)
    include_tables: bool | None = None
    params: dict[str, Any] = Field(default_factory=dict)


class Rewrite(Base):
    pattern: str
    replace: str = ""


class ContextPart(Base):
    """A part of the embedded context that stands in for others when they are missing.

    `{part: "Berkas: {source_title}", when_empty: [regulation_type, year]}` shows the
    filename only for a chunk whose identity was not extracted: there it is the only
    identity left, and on every other chunk it would repeat the header as noise.
    """

    part: str
    when_empty: list[str] = Field(default_factory=list)
    """Rendered only when every one of these fields is empty (after `rewrite` and
    `skip_values`). An empty list means always, the same as a plain string part."""


class EmbedText(Base):
    """How a chunk is presented to the embedder: context first, then the body.

    A pasal of thirty tokens means little alone; the law, subject and chapter it sits in
    are what place it. The context is built from fields the chunk already carries, so it
    costs no extra extraction -- and it is *derived*: `body` is never touched.
    """

    context: list[str | ContextPart] = Field(default_factory=list)
    """Parts joined by `separator`. A part is dropped when every field in it is empty."""
    separator: str = " › "
    skip_values: list[str] = Field(default_factory=lambda: ["N/A"])
    """Field values that count as empty (`N/A` is a label, not information)."""
    rewrite: dict[str, list[Rewrite]] = Field(default_factory=dict)
    """Per field, rewrites applied to its value in the EMBEDDED copy only, in order, before
    `skip_values`. For a value the extractor over-read, such as an `about` that runs on into
    `DENGAN RAHMAT TUHAN ...`: the chunk keeps what was extracted, the model sees the title."""

    @model_validator(mode="after")
    def _known_fields(self) -> Self:
        known = sorted(CHUNK_FIELDS)
        for item in self.context:
            part, when = (item, []) if isinstance(item, str) else (item.part, item.when_empty)
            names = [n for _, n, _, _ in string.Formatter().parse(part) if n]
            for name in (*names, *when):
                if name not in CHUNK_FIELDS:
                    raise ValueError(f"embed_text names {name!r} · known: {known}")
        for name, rules in self.rewrite.items():
            if name not in CHUNK_FIELDS:
                raise ValueError(f"embed_text.rewrite names {name!r} · known: {known}")
            for rule in rules:
                try:
                    re.compile(rule.pattern)
                except re.error as e:
                    raise ValueError(
                        f"embed_text.rewrite.{name}: {rule.pattern!r} · {e}"
                    ) from None
        return self


class DeriveSpec(Base):
    """Text derived from a chunk for the index layers. Never stored in `body`."""

    embed_text: EmbedText | None = None
    search_normalize: list[Rewrite] = Field(default_factory=list)
    """Rewrites applied to `body` to make `search_text` for the keyword index. Fixes the
    damage OCR does to tokens a query will contain (`Pasal5`, `1O0`) in the copy that is
    *matched*, while the copy that is *cited* stays as the source printed it."""


class ExpectedSpec(Base):
    """The contract the knowledge-base build is checked against.

    Floors, not targets: a build below one is reported, and the profile author decides
    whether the profile or the corpus is wrong. Measured on a real sample before they
    are written down, so they describe what is achievable and not what is hoped for.
    """

    coverage: dict[str, float] = Field(default_factory=dict)
    """Chunk field -> least share of chunks that must carry it (0..1)."""
    max_row_tokens: int | None = Field(default=None, ge=1)
    """Chunks above this are over budget. The embedder's `max_length` is the natural value."""
    oversize_share: float = Field(default=0.0, ge=0, le=1)
    """Share of chunks allowed above `max_row_tokens`. A single block is the smallest unit a
    chunk is built from, so one unbroken run-on paragraph can exceed any budget; 0 would
    fail a whole corpus for it, and this says how many such rows are tolerable."""

    @model_validator(mode="after")
    def _known(self) -> Self:
        for name, floor in self.coverage.items():
            if name not in CHUNK_FIELDS:
                raise ValueError(
                    f"expected.coverage names {name!r} · known: {sorted(CHUNK_FIELDS)}"
                )
            if not 0 <= floor <= 1:
                raise ValueError(f"expected.coverage[{name!r}] = {floor}: must be within 0..1")
        return self


class PipelineSpec(Base):
    """What the layers after extraction do for this kind of document (`PIPELINE.md`)."""

    chunk: ChunkDefaults = Field(default_factory=ChunkDefaults)
    derive: DeriveSpec = Field(default_factory=DeriveSpec)
    expected: ExpectedSpec = Field(default_factory=ExpectedSpec)


class RelationRule(Base):
    """One way a document can relate to another, and the words that say so."""

    relation: str = Field(pattern=r"^[a-z][a-z_]*$")
    """`revokes`, `amends`, `based_on` -- the name is the profile's, not the engine's."""

    cue: str | None = None
    """Words in the same sentence as a citation that make it this relation. The citation
    is bound to the NEAREST cue, so a sentence naming two instruments and two verbs gives
    each instrument its own."""

    side: Literal["before", "after", "either"] = "either"
    """Which side of the citation the cue may stand on. `mencabut <citation>` is `before`;
    `<citation> ... dicabut` is `after`. A bare `either` lets the title of a cited history
    instrument (`tentang Perubahan atas ...`) claim the citations around it."""

    window: int | None = Field(default=None, ge=1)
    """How far the cue may be from the citation; the section's `window` when absent."""

    region_start: str | None = None
    region_end: str | None = None
    """For a relation stated by position and not by a verb: every citation between a
    block matching `region_start` and the next matching `region_end` is this relation
    (the legal basis of a regulation is whatever follows `Mengingat`)."""

    @model_validator(mode="after")
    def _one_way_to_say_it(self) -> Self:
        by_cue = self.cue is not None
        by_region = self.region_start is not None
        if by_cue == by_region:
            raise ValueError(
                f"{self.relation}: give either `cue`, or `region_start`/`region_end`"
            )
        return self


class RelationsSpec(Base):
    """How documents cite each other (`RELATIONS.md`). Read after chunking, never before."""

    reference: str | None = None
    """An inline citation: `{types}` expands as in `identity`. Named groups `type`, `body`
    (the issuing region, when the text names one), `number`, `year`."""

    rules: list[RelationRule] = Field(default_factory=list)

    sentence_end: str = r";\s+"
    """Where one statement ends. Deliberately not a bare full stop: `Kab.` and `No.` are
    inside citations, and splitting one in half loses its issuer."""

    window: int = Field(default=400, ge=1)
    """How far, in characters, a cue may sit from the citation it governs."""

    adjacent: int = Field(default=40, ge=0)
    """A cue this close BEFORE a citation (`mencabut Peraturan ...`) governs it whatever
    else the sentence says."""

    demote: str | None = None
    """Text before a citation that means the citation is not the subject of the cue:
    `sebagaimana telah diubah dengan X` names X as history, and `... tentang <title>`
    names a regulation the target merely mentions. Such a citation is a plain reference."""

    demote_unless_adjacent: str | None = None
    """As `demote`, except when a cue stands right before the citation: `tentang <title>`
    makes a later citation part of a title, but `tentang Perubahan atas <citation>` is
    the amendment itself."""

    negate: str | None = None
    """Text just before a cue that cancels it: `sepanjang belum <diganti dengan>` says what
    would end a regulation, not that it has ended."""

    title_marker: str | None = None
    """The word that opens an instrument's subject (`tentang`). A cue found after it,
    following a citation of ANOTHER instrument, belongs to that instrument's title
    (`Peraturan Presiden Nomor 6 Tahun 2000 tentang Pencabutan ...`), not to this document."""

    partial: str | None = None
    """Text before a citation that limits the relation to part of it (`Pasal 5 Peraturan
    Daerah Nomor ...`): the target is only partly affected."""

    list_item: str = r"^\s*(?:[a-z]|\d+|[ivx]+)[.)]\s|^\s*[-*]\s"
    """A paragraph that starts a list. After a cue sentence ending `:` the items beneath it
    carry the cue."""

    skip_chapters: list[str] = Field(default_factory=list)
    """Chunks whose chapter label starts with one of these are not read: an explanation
    discusses other instruments without acting on them."""

    preamble_article: str = "Pembukaan"
    """The article label of the chunks that hold the preamble."""

    preamble_max_chars: int = Field(default=8000, ge=1)
    """A `preamble_article` chunk longer than this is not a preamble. When a document's
    structure was not found, the whole text lands under the opening label and its zones
    would swallow the operative articles, where the revocations are."""

    national_bodies: list[str] = Field(default_factory=list)
    """Issuers that name the state and not a region (`Republik Indonesia`). A citation or
    a document carrying one has no region, so `Undang-Undang Republik Indonesia Nomor 23
    Tahun 2014` and `Undang-Undang Nomor 23 Tahun 2014` are the same instrument."""

    @model_validator(mode="after")
    def _rules_need_a_reference_pattern(self) -> Self:
        if self.rules and not self.reference:
            raise ValueError("relations.rules need relations.reference")
        return self


QualityVerdict = Literal["degraded", "unusable", "absent"]


def _unindexable() -> list[QualityVerdict]:
    return ["unusable", "absent"]


class QualitySpec(Base):
    """Is this document worth indexing? (`QUALITY.md`). Read after chunking, never before.

    A scan whose OCR was bad is not a document with a few typos: its words match nothing a
    reader would type. The gate counts, per chunk, the share of words no clean document
    ever uses, and judges the document by how much of it is damaged.
    """

    lexicon: str | None = None
    """A word list in the registry (`lexicons/<name>.txt`, one word per line, `#` comments).
    Without one the gate can still see replacement characters and absent text, but not
    misspelled text."""

    min_word_chars: int = Field(default=3, ge=1)
    """Shorter words are not judged: OCR noise is full of them and so is real prose."""

    acronym_max_chars: int = Field(default=5, ge=0)
    """All-capital words up to this long are not judged: `DPN`, `KSPN`, `NIP` are not in any
    word list and are not damage. Longer capitals are still judged, so a title run together
    (`WALIKOTATENTANG`) and a garbled one count."""

    min_chunk_words: int = Field(default=12, ge=1)
    """A chunk with fewer judged words is not judged: a table row or a heading is not
    evidence of damage, and a share of three words is noise."""

    chunk_unknown: float = Field(default=0.30, ge=0, le=1)
    """A chunk is damaged when this share of its judged words is unknown."""

    chunk_replacement: float = Field(default=10.0, ge=0)
    """...or when it holds this many U+FFFD per 1000 characters."""

    degraded_unknown: float = Field(default=0.10, ge=0, le=1)
    """A document with this share of unknown words overall is `degraded`: usable, but
    keyword search will miss what the typos hide."""

    degraded_replacement: float = Field(default=2.0, ge=0)
    """...or with this many U+FFFD per 1000 characters."""

    unusable_share: float = Field(default=0.5, ge=0, le=1)
    """A document is `unusable` when this share of its judged words sit in damaged chunks."""

    absent_max_words: int = Field(default=12, ge=0)
    """A document whose chunks hold fewer words than this has no text layer worth reading
    (`<!-- image -->` and nothing else): it needs OCR, not indexing. Low on purpose: a real
    decree can be one sentence (Perpres 12/1965, "tidak diumumkan", is 20 words)."""

    not_indexable: list[QualityVerdict] = Field(default_factory=_unindexable)
    """The verdicts that set `indexable` to false. The chunks stay in the knowledge base
    either way; this only tells the index half which documents to skip."""

    @model_validator(mode="after")
    def _lexicon_is_a_name_not_a_path_out_of_the_registry(self) -> Self:
        path = PurePosixPath((self.lexicon or "").replace("\\", "/"))
        if self.lexicon and (".." in path.parts or path.is_absolute()):
            raise ValueError(f"quality.lexicon {self.lexicon!r} must be inside the registry")
        return self


class SignalPattern(Base):
    """One way a value is written: a pattern, and how its named groups are cited."""

    pattern: str
    format: str
    """`{group}`: a named group of `pattern`; `{ctx_<group>}`: one of `signals.context`."""
    ignorecase: bool = False


class BlockSignal(Base):
    """The text of the blocks the extractor tagged, gathered over a scope."""

    kind: str | None = None
    """`attrs.kind` of the blocks (`authority`, `effective_date_note`)."""
    tag: str | None = None
    """`attrs.tag` of the blocks (`CITA`)."""
    scope: str = "chunk"
    """`chunk`, or a chunk field whose equal values share the result (`regulation_number`:
    a part's authority is every one of its chunks' authority)."""
    pattern: SignalPattern | None = None
    """Read values out of the text instead of keeping it whole."""
    nearest: bool = False
    """Of the blocks gathered over the scope, only those printed in the deepest unit that
    encloses the chunk: a subpart's own `Source:` instead of every source in the part."""

    @model_validator(mode="after")
    def _selects(self) -> Self:
        if self.nearest and self.scope == "chunk":
            raise ValueError("`nearest` chooses among a scope's blocks; it needs a scope")
        if not (self.kind or self.tag):
            raise ValueError("a block signal names the blocks by `kind` or `tag`")
        if self.scope != "chunk" and self.scope not in CHUNK_FIELDS:
            raise ValueError(f"signal scope {self.scope!r} is not a chunk field")
        return self


class DefinitionSignal(Base):
    """A paragraph that defines a term: the term is a named group `term`."""

    pattern: str
    emphasised: bool = True
    """Keep a term only if the extractor recorded it in italics (`attrs.emphasis`)."""


class OutlineSignal(Base):
    """An outline of paragraph markers, `(a)(1)(i)(A)`, resolved to full designations.

    `levels` names each depth's numbering, outermost first: `lower` (a, b), `digit`
    (1, 2), `roman` (i, ii), `upper` (A, B). A marker that fits two levels (`(i)` is a
    letter after `(h)` and a numeral after `(1)`) is read as the one that continues.
    """

    marker: str
    """Matches the run of markers opening a paragraph; group 1 is the run."""
    levels: list[Literal["lower", "digit", "roman", "upper"]]
    scope: str = "identifier"
    """Chunk field over whose chunks the outline continues (a split section)."""
    inline: str | None = None
    """Matches a run of markers printed after a paragraph's own heading, `(g) Invoice. (1)
    The Contractor ...`; group 1 is the run. Read as deeper than the leading markers."""


class SignalsSpec(Base):
    """What the `signals` enricher reads out of finished chunks (`SOURCE_US_CFR.md` §5).

    Read after chunking and excluded from the chunk cache key, like `relations`: a pattern
    corrected here re-runs a CPU pass and touches no chunk or vector.
    """

    context: dict[str, str] = Field(default_factory=dict)
    """Chunk field -> pattern whose named groups are `{ctx_<group>}` in a format."""
    lists: dict[str, list[SignalPattern]] = Field(default_factory=dict)
    """Column -> the ways its values are written in a chunk's body. Distinct, in order."""
    blocks: dict[str, BlockSignal] = Field(default_factory=dict)
    definitions: DefinitionSignal | None = None
    outline: OutlineSignal | None = None
    heading_strip: str | None = None
    """Removed from each heading before `nearest` compares heading paths: a unit that runs
    over volumes repeats its heading with a suffix (`(CONTINUED)`) that is not its name."""

    @model_validator(mode="after")
    def _compiles(self) -> Self:
        patterns = [*self.context.values()]
        if self.heading_strip:
            patterns.append(self.heading_strip)
        patterns += [p.pattern for ps in self.lists.values() for p in ps]
        patterns += [b.pattern.pattern for b in self.blocks.values() if b.pattern]
        if self.definitions:
            patterns.append(self.definitions.pattern)
        if self.outline:
            patterns.append(self.outline.marker)
            if self.outline.inline:
                patterns.append(self.outline.inline)
        for pattern in patterns:
            try:
                re.compile(pattern)
            except re.error as exc:
                raise ValueError(f"signals pattern {pattern!r}: {exc}") from exc
        unknown = set(self.context) - CHUNK_FIELDS
        if unknown:
            raise ValueError(f"signals.context names unknown chunk fields {sorted(unknown)}")
        return self


class ProfileSpec(Base):
    """The whole file. Validated from YAML; hashed into every downstream cache key."""

    id: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    version: str = Field(pattern=r"^\d+\.\d+$")
    title: str
    description: str = ""
    match: MatchSpec = Field(default_factory=MatchSpec)
    structure: StructureSpec = Field(default_factory=StructureSpec)
    identity: IdentitySpec = Field(default_factory=IdentitySpec)
    cleanup: CleanupSpec = Field(default_factory=CleanupSpec)
    scoring: ScoringSpec = Field(default_factory=ScoringSpec)
    pipeline: PipelineSpec = Field(default_factory=PipelineSpec)
    relations: RelationsSpec = Field(default_factory=RelationsSpec)
    quality: QualitySpec = Field(default_factory=QualitySpec)
    extract: dict[str, Any] = Field(default_factory=dict)
    signals: SignalsSpec | None = None

    @model_validator(mode="after")
    def _markup_units_declared(self) -> Self:
        markup = self.identity.markup
        if markup is None:
            return self
        declared = {u.name for u in (*self.structure.units, *self.structure.sections)}
        unknown = markup.units_named() - declared
        if unknown:
            raise ValueError(f"identity.markup names undeclared units: {sorted(unknown)}")
        return self

    @model_validator(mode="after")
    def _xml_dialects_valid(self) -> Self:
        """`extract.xml`: every dialect valid, and every unit it emits declared at a level."""
        if "xml" not in self.extract:
            return self
        from spec.xml_dialect import XmlOptions

        options = XmlOptions.model_validate(self.extract["xml"])
        declared = {u.name for u in self.structure.units}
        for dialect in options.dialects:
            missing = dialect.units.names() - declared
            if missing:
                raise ValueError(
                    f"dialect {dialect.ref} emits units the profile does not declare in "
                    f"structure.units: {sorted(missing)}"
                )
        return self

    @property
    def ref(self) -> str:
        return f"{self.id}@{self.version}"

    @property
    def scoring_vocabulary(self) -> dict[str, Any]:
        """What goes into `corpus_meta.scoring_vocabulary` · the engine's copy of this
        profile's ranking tables, so it stops carrying its own."""
        return self.scoring.resolved(self.identity.authority)

    @property
    def config_hash(self) -> str:
        """Hash of the fully resolved spec.

        ! Every stage that reads *any* part of a profile folds this into its cache
        key. A pattern edited without a version bump therefore invalidates the
        artifacts it produced, instead of silently reusing them (LOOPHOLES.md §1).
        """
        # ! `relations` is read from finished chunks and changes none of them, so a rule
        # corrected there must not invalidate a million chunks. It has its own hash. `quality`
        # is the same: it judges finished chunks and changes none of them.
        # `signals` is the same again: read from finished chunks by the signals enricher.
        return _digest(
            self.model_dump(mode="json", exclude={"relations", "quality", "signals"})
        )

    @property
    def relations_hash(self) -> str:
        """Hash of what the relation sidecar depends on: the rules, and the identity
        patterns that decide what a document is called."""
        return _digest(
            {
                "relations": self.relations.model_dump(mode="json"),
                "identity": self.identity.model_dump(mode="json"),
            }
        )

    @property
    def structure_hash(self) -> str:
        """Hash of only the parts that change a *canonical document*.

        ! Extraction keys on this, not on `config_hash`, and the distinction earns its
        keep the first time a profile is corrected. Fixing the `identity.citation`
        pattern — which recovered 37 uncited documents and corrected 21 that were
        citing the regulation they implement rather than themselves — changes nothing
        about how a document is split into blocks and headings. Under a whole-spec key
        it would still have discarded 931 extracted documents and spent nineteen
        minutes reproducing them byte for byte.

        `match` and `structure` are here because the router and the structurer read
        them. `identity` and `cleanup` are not: they are read at chunk time, and
        chunking keys on the full `config_hash`.
        """
        # ! `role`, `region`, `article` and `opening` are labels read at chunk time. Left
        # in, correcting a label would discard every extracted document to reproduce the
        # same blocks -- the cost this hash exists to avoid.
        label_fields = {"role", "region", "article", "label"}
        structure = self.structure.model_dump(
            mode="json",
            exclude={
                "opening": True,
                "units": {"__all__": label_fields},
                "sections": {"__all__": label_fields},
            },
        )
        return _digest(
            {
                "match": self.match.model_dump(mode="json"),
                "structure": structure,
                "extract": self.extract,
            }
        )


# ---------------------------------------------------------------------------
# Compiled runtime
# ---------------------------------------------------------------------------


def _squash(text: str | None) -> str | None:
    """Collapse whitespace and trim edge punctuation; None when nothing is left."""
    if not text:
        return None
    cleaned = re.sub(r"\s+", " ", text).strip(" \t\n.:;,-")
    return cleaned or None


@dataclass(frozen=True, slots=True)
class Unit:
    """A compiled structural marker."""

    name: str
    level: int
    pattern: re.Pattern[str]
    marker_only: bool
    role: str | None = None
    region: str | None = None
    article: str | None = None
    label: str | None = None
    max_title_chars: int | None = None
    prose_tail: tuple[str, ...] | None = None


@dataclass(frozen=True, slots=True)
class Facts:
    """What a document says about itself, as far as its profile can read.

    Every field is None when the profile did not find it. Never a guess: an empty
    `regulation_type` is a gap somebody can count, and `Unknown` is a claim.
    """

    regulation_type: str | None = None
    enacting_body: str | None = None
    regulation_number: str | None = None
    year: int | None = None
    about: str | None = None
    effective_date: str | None = None


@dataclass(frozen=True, slots=True)
class Profile:
    """A profile with everything compiled. Built once, consulted per line."""

    spec: ProfileSpec
    units: tuple[Unit, ...]
    subunits: dict[str, re.Pattern[str]]
    boilerplate: tuple[re.Pattern[str], ...]
    content_match: tuple[re.Pattern[str], ...]
    abbreviations: dict[str, str] = field(default_factory=dict)
    title: re.Pattern[str] | None = None
    citation: re.Pattern[str] | None = None
    cross_ref: re.Pattern[str] | None = None
    enacting_body: re.Pattern[str] | None = None
    about: re.Pattern[str] | None = None
    dates: tuple[re.Pattern[str], ...] = ()
    rewrites: tuple[tuple[re.Pattern[str], str], ...] = ()
    _types_sorted: tuple[str, ...] = field(default=())

    # -- construction -------------------------------------------------------
    @classmethod
    def compile(cls, spec: ProfileSpec) -> Profile:
        flags = 0
        for name in spec.identity.flags:
            flags |= _FLAGS[name]

        # Longest first, so "PERATURAN DAERAH KABUPATEN" wins over "PERATURAN DAERAH".
        types = tuple(sorted(spec.identity.types, key=len, reverse=True))
        alternation = "|".join(re.escape(t) for t in types)

        def build(pattern: str | None) -> re.Pattern[str] | None:
            if not pattern:
                return None
            return re.compile(pattern.format(types=alternation), flags)

        return cls(
            spec=spec,
            units=tuple(
                Unit(
                    u.name,
                    u.level,
                    re.compile(u.pattern, re.IGNORECASE if u.ignorecase else 0),
                    u.marker_only,
                    u.role,
                    u.region,
                    u.article,
                    u.label,
                    u.max_title_chars,
                    None if u.prose_tail is None else tuple(u.prose_tail),
                )
                for u in (*spec.structure.units, *spec.structure.sections)
            ),
            subunits={k: re.compile(v) for k, v in spec.structure.subunits.items()},
            boilerplate=tuple(re.compile(p, re.IGNORECASE) for p in spec.cleanup.boilerplate),
            content_match=tuple(re.compile(p) for p in spec.match.content),
            abbreviations={k.upper(): v for k, v in spec.identity.abbreviations.items()},
            title=build(spec.identity.title),
            citation=build(spec.identity.citation),
            cross_ref=build(spec.identity.cross_ref),
            enacting_body=build(spec.identity.enacting_body),
            about=build(spec.identity.about),
            dates=tuple(re.compile(d, flags) for d in spec.identity.dates),
            rewrites=tuple(
                (re.compile(r.pattern), r.replace)
                for r in spec.pipeline.derive.search_normalize
            ),
            _types_sorted=types,
        )

    # -- identity -----------------------------------------------------------
    @property
    def id(self) -> str:
        return self.spec.id

    @property
    def version(self) -> str:
        return self.spec.version

    @property
    def ref(self) -> str:
        return self.spec.ref

    @property
    def config_hash(self) -> str:
        return self.spec.config_hash

    @property
    def structure_hash(self) -> str:
        return self.spec.structure_hash

    # -- structure ----------------------------------------------------------
    def structural(self, line: str) -> Unit | None:
        """The structural unit a line announces, or None.

        Errs toward None. A missed heading understates an extractor's recall; a
        false one corrupts both the chunker and any measurement built on it.
        """
        text = line.strip()
        if not text or len(text) > self.spec.structure.max_line_chars:
            return None
        for unit in self.units:
            match = unit.pattern.match(text)
            if not match:
                continue
            rest = text[match.end() :].strip()
            if not rest:
                return unit
            if unit.marker_only or not self._is_title(rest, unit):
                return None
            return unit
        return None

    def _is_title(self, rest: str, unit: Unit) -> bool:
        limits = self.spec.structure
        longest = (
            unit.max_title_chars if unit.max_title_chars is not None else limits.max_title_chars
        )
        tail = unit.prose_tail if unit.prose_tail is not None else tuple(limits.prose_tail)
        return len(rest) <= longest and not rest.endswith(tail)

    def subunit(self, line: str) -> tuple[str, str, str] | None:
        """`(kind, value, marker)` for a sub-unit such as an ayat or huruf.

        `value` is the bare capture (`2`); `marker` is the marker as the document
        writes it, trailing punctuation stripped (`(2)`, `a`).

        ! Both, because they are needed for different things and using one for the
        other is silently wrong. A citation reads `Pasal 9 ayat (2)` — with the
        parentheses, which are part of how the unit is written — while sorting and
        cross-reference matching need the bare `2`.
        """
        for kind, pattern in self.subunits.items():
            if match := pattern.match(line):
                value = match.group(1) if match.groups() else match.group(0)
                marker = match.group(0).strip().rstrip(".:)").lstrip()
                if match.group(0).strip().startswith("("):
                    marker = f"({value})"
                return kind, value, marker
        return None

    # -- identity extraction ------------------------------------------------
    def document_type(self, text: str) -> str | None:
        """Longest matching type, or None. Never guesses."""
        upper = text.upper()
        return next((t for t in self._types_sorted if t in upper), None)

    def abbreviate(self, document_type: str) -> str:
        """Short form of a document type, or the type unchanged when none is declared."""
        return self.abbreviations.get(document_type.upper(), document_type)

    @property
    def scoring(self) -> ScoringSpec:
        """The vocabulary the ranking factors are computed from."""
        return self.spec.scoring

    def authority_of(self, document_type: str | None) -> int | None:
        """Where this instrument sits in the legal hierarchy, or None if unranked.

        ! None, never 0. An unranked type means "the profile does not know", and a
        scorer must be able to tell that apart from "ranked lowest" — otherwise every
        unrecognised document silently becomes the least authoritative thing in the
        corpus, which is a claim the profile never made.
        """
        if not document_type:
            return None
        return self.spec.identity.authority.get(document_type.upper())

    def cite(self, text: str) -> str | None:
        """The document's own citation in short form, or None.

        Returns None rather than a guess. An `identifier` that is wrong is worse than
        one that is absent: the exact-match path trusts it completely.
        """
        if self.citation is None:
            return None
        match = self.citation.search(text)
        if not match:
            return None
        groups = match.groupdict()
        kind, number, year = groups.get("type"), groups.get("number"), groups.get("year")
        if not (kind and number and year):
            return None
        # Some numbering schemes already carry the year (`123/PMK.03/2019`);
        # appending it again would produce a citation nobody writes.
        if number.endswith(f"/{year}"):
            return f"{self.abbreviate(kind)} {number}"
        return f"{self.abbreviate(kind)} {number}/{year}"

    def describe(self, head: str, whole: str | None = None) -> Facts:
        """The document's own facts. `head` is its title block; `whole` is all of it.

        Type, number and year come from the citation, the body and subject from the
        title block, and the date from anywhere in the document -- a regulation states
        when it was issued at its foot, not its head.
        """
        kind = number = None
        year: int | None = None
        if self.citation and (match := self.citation.search(head)):
            groups = match.groupdict()
            kind, number = groups.get("type"), groups.get("number")
            if (groups.get("year") or "").isdigit():
                year = int(groups["year"])
        if number and year and number.endswith(f"/{year}"):
            number = number[: -len(f"/{year}")]
        body = about = None
        if self.enacting_body and (match := self.enacting_body.search(head)):
            body = _squash(match.groupdict().get("body"))
        if self.about and (match := self.about.search(head)):
            about = _squash(match.groupdict().get("about"))
        kind = _squash(kind)
        return Facts(
            regulation_type=kind.upper() if kind else None,
            enacting_body=body,
            regulation_number=number,
            year=year,
            about=about,
            effective_date=self._date(whole if whole is not None else head),
        )

    def _date(self, text: str) -> str | None:
        months = self.spec.identity.months
        names = {m.lower(): m for m in months}
        names.update({k.lower(): v for k, v in self.spec.identity.month_aliases.items()})
        for pattern in self.dates:
            for match in pattern.finditer(text):
                groups = match.groupdict()
                day, month, year = groups.get("day"), groups.get("month"), groups.get("year")
                if not (day and month and year):
                    continue
                if month.isdigit() and 1 <= int(month) <= len(months):
                    month = months[int(month) - 1]
                elif month.lower() in names:
                    month = names[month.lower()]
                else:
                    continue
                if 1 <= int(day) <= 31 and 1900 <= int(year) <= 2100:
                    return f"{int(day)} {month} {year}"
        return None

    def is_boilerplate(self, text: str) -> bool:
        return any(p.match(text) for p in self.boilerplate)

    # -- routing ------------------------------------------------------------
    def score(self, *, mime: str, sample: str) -> int | None:
        """How well this profile fits a document, or None if it does not apply.

        ! None, not a negative number. `priority` is deliberately negative on the
        generic fallback, so "negative means no match" would make the fallback
        filter itself out and leave HTML and plain text with no profile at all.
        """
        if self.spec.match.mime and mime not in self.spec.match.mime:
            return None
        hits = sum(1 for p in self.content_match if p.search(sample))
        if hits < self.spec.match.min_hits:
            return None
        return hits * 10 + self.spec.match.priority

    def extract_options(self, extractor_id: str) -> dict[str, Any]:
        value = self.spec.extract.get(extractor_id, {})
        return dict(value) if isinstance(value, dict) else {}

    def option(self, key: str, default: Any = None) -> Any:
        return self.spec.extract.get(key, default)
