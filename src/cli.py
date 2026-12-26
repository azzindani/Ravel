"""The command line — the primary face (INTERFACES.md §1).

It must work with nothing else running: no MCP server, no HTTP endpoint, no
orchestrator. Stages are added here as they land.

Parameters use `Annotated[...]` rather than call-in-default: it is Typer's current
idiom, it keeps the annotation honest, and it does not trip B008.
"""

from __future__ import annotations

import contextlib
import json
import os
import shutil
import sys
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Annotated, Any

import typer
from rich.console import Console
from rich.table import Table as RichTable

from canon import CANON_VERSION, Severity, iter_shard, validate
from extract import Extraction
from runtime import Ledger
from sources import guess_mime, human_bytes, scan, write_manifest
from spec import CorpusSpec, default_registry, registry_root

app = typer.Typer(
    name="ravel",
    help="Compile documents into a verifiable corpus bundle.",
    no_args_is_help=True,
    add_completion=False,
)
canon_app = typer.Typer(help="Inspect and validate canonical documents.", no_args_is_help=True)
sources_app = typer.Typer(help="Discover and hash source documents.", no_args_is_help=True)
profiles_app = typer.Typer(help="Inspect the document profile registry.", no_args_is_help=True)
bundle_app = typer.Typer(help="Inspect and verify corpus bundles.", no_args_is_help=True)
db_app = typer.Typer(help="Make a database ready to serve from a bundle.", no_args_is_help=True)
eval_app = typer.Typer(help="Labeled sets and variant scoring.", no_args_is_help=True)
variants_app = typer.Typer(help="Variant configurations and cache keys.", no_args_is_help=True)
app.add_typer(canon_app, name="canon")
app.add_typer(sources_app, name="sources")
app.add_typer(profiles_app, name="profiles")
app.add_typer(bundle_app, name="bundle")
app.add_typer(db_app, name="db")
app.add_typer(eval_app, name="eval")
app.add_typer(variants_app, name="variants")

WORKSPACE = Annotated[Path, typer.Option("--workspace", "-w", help="Where artifacts go.")]
CorpusArg = Annotated[str, typer.Argument(help="Corpus id from corpora/.")]

# ! Force UTF-8 on the streams before anything writes to them.
#
# Windows' legacy console is cp1252, and rich's legacy-console renderer writes through it
# character by character. A single character outside that codepage — U+2192 in a step note,
# a typographic dash in a check's detail — raises UnicodeEncodeError *mid-render*, so the
# command dies with a traceback after printing half its output. The text was correct; the
# terminal could not spell it. `errors="replace"` degrades to a question mark on a console
# that cannot show the glyph, which is the right trade for a tool that has to run on a
# Windows workstation and a Linux GPU box with the same code (`STACK.md` §1).
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

err = Console(stderr=True)
out = Console()

ShardArg = Annotated[Path, typer.Argument(exists=True, dir_okay=False, readable=True)]
RootArg = Annotated[Path, typer.Argument(exists=True, file_okay=False, readable=True)]
ProfileArg = Annotated[str, typer.Argument(help="Profile id or id@version.")]


@app.command()
def version() -> None:
    """Print component versions."""
    from importlib.metadata import version as installed

    # ! From the package metadata, ✗ a second copy of `pyproject.toml`'s version to forget.
    out.print(
        f"ravel {installed('ravel')} · canon {CANON_VERSION} · python {sys.version.split()[0]}"
    )


@profiles_app.command("list")
def profiles_list() -> None:
    """List the document profiles in the registry."""
    table = RichTable(show_header=True, header_style="bold")
    for column in ("profile", "hash", "units", "types", "mime", "title"):
        table.add_column(column, overflow="fold")
    for profile in sorted(default_registry(), key=lambda p: p.ref):
        table.add_row(
            profile.ref,
            profile.config_hash,
            str(len(profile.units)),
            str(len(profile.spec.identity.types)),
            str(len(profile.spec.match.mime)),
            profile.spec.title,
        )
    out.print(table)
    out.print(f"[dim]{registry_root()}[/dim]")


@profiles_app.command("show")
def profiles_show(ref: ProfileArg) -> None:
    """Show one profile's structural units and identity patterns."""
    profile = default_registry().get(ref)
    out.print(
        f"[bold]{profile.ref}[/bold]  {profile.spec.title}  [dim]{profile.config_hash}[/dim]"
    )
    if profile.spec.description:
        out.print(f"[dim]{profile.spec.description.strip()}[/dim]")

    table = RichTable(show_header=True, header_style="bold")
    for column in ("unit", "level", "marker only", "pattern"):
        table.add_column(column, overflow="fold")
    for unit in profile.units:
        table.add_row(
            unit.name,
            str(unit.level),
            "yes" if unit.marker_only else "",
            unit.pattern.pattern,
        )
    out.print(table)


@profiles_app.command("try")
def profiles_try(
    ref: ProfileArg,
    lines: Annotated[list[str], typer.Argument(help="Lines to classify.")],
) -> None:
    """Classify lines against a profile — the fast loop when writing patterns."""
    profile = default_registry().get(ref)
    table = RichTable(show_header=True, header_style="bold")
    table.add_column("line", overflow="fold")
    table.add_column("unit")
    table.add_column("level")
    for line in lines:
        unit = profile.structural(line)
        table.add_row(
            line,
            f"[green]{unit.name}[/green]" if unit else "[dim]—[/dim]",
            str(unit.level) if unit else "",
        )
    out.print(table)


@profiles_app.command("route")
def profiles_route(
    path: Annotated[Path, typer.Argument(exists=True, dir_okay=False, readable=True)],
) -> None:
    """Show which profile a file would be assigned, and why."""
    mime = guess_mime(path)
    try:
        sample = path.read_text(encoding="utf-8", errors="replace")[:4000]
    except OSError:
        sample = ""
    registry = default_registry()
    chosen = registry.route(mime=mime, sample=sample)

    table = RichTable(show_header=True, header_style="bold")
    for column in ("profile", "score", "chosen"):
        table.add_column(column)
    for profile in sorted(registry, key=lambda p: p.ref):
        score = profile.score(mime=mime, sample=sample)
        table.add_row(
            profile.ref,
            "—" if score is None else str(score),
            "[green]<--[/green]" if chosen and profile.ref == chosen.ref else "",
        )
    out.print(f"{path.name}  [dim]{mime}[/dim]")
    out.print(table)


@sources_app.command("scan")
def sources_scan(
    root: RootArg,
    manifest: Annotated[
        Path | None, typer.Option("--manifest", "-m", help="Where to write the JSONL.")
    ] = None,
    pattern: Annotated[
        list[str] | None, typer.Option("--pattern", "-p", help="Glob; repeatable.")
    ] = None,
    include_hidden: Annotated[bool, typer.Option("--include-hidden")] = False,
) -> None:
    """Discover source files, hash them, and write the source manifest.

    Sources are read-only: this never modifies, renames or deletes anything.
    """
    files, report = scan(root, pattern or ["**/*"], skip_hidden=not include_hidden)

    summary = RichTable(show_header=False, box=None)
    summary.add_row("files", f"{report.files:,}")
    summary.add_row("bytes", human_bytes(report.bytes))
    summary.add_row("unique", f"{report.unique:,}")
    summary.add_row("duplicates", f"{report.duplicates:,} ({report.duplicate_ratio:.1%})")
    summary.add_row("unreadable", f"{len(report.unreadable):,}")
    summary.add_row(
        "extensions",
        "  ".join(f"{ext} {n:,}" for ext, n in list(report.by_extension.items())[:6]),
    )
    out.print(summary)

    for problem in report.unreadable[:10]:
        err.print(f"[yellow]unreadable[/yellow] {problem}")
    if len(report.unreadable) > 10:
        err.print(f"[yellow]... and {len(report.unreadable) - 10} more[/yellow]")

    if manifest:
        written = write_manifest(files, manifest)
        out.print(f"[bold]{written:,}[/bold] entries -> {manifest}")


@sources_app.command("fetch")
def sources_fetch(
    corpus_id: CorpusArg,
    dry_run: Annotated[
        bool, typer.Option("--dry-run", help="List what would be fetched; download nothing.")
    ] = False,
) -> None:
    """Fetch a corpus's declared bulk listing into its sources root (`SOURCE_US_CFR.md` §2).

    Recurrent: rerun it to take what was published since. Never overwrites a file; writes
    the snapshot list only when every wanted file is present.
    """
    from sources.fetch import Fetcher

    spec = CorpusSpec.find(corpus_id)
    fetcher = Fetcher(spec)

    def progress(report: Any, item: Any) -> None:
        err.print(
            f"[dim]{report.downloaded:,}/{report.wanted:,}[/dim] {item.path} "
            f"[dim]{report.bytes / 1e6:,.1f} MB[/dim]"
        )

    report = fetcher.run(dry_run=dry_run, on_progress=progress)
    summary = RichTable(show_header=False, box=None)
    summary.add_row("corpus", spec.id)
    summary.add_row("root", spec.sources.root)
    summary.add_row("wanted", f"{report.wanted:,}")
    summary.add_row("present", f"{report.present:,}")
    summary.add_row(
        "downloaded", f"[bold]{report.downloaded:,}[/bold]  ({report.bytes / 1e6:,.1f} MB)"
    )
    summary.add_row("conflicts", f"{len(report.conflicts):,}")
    summary.add_row("failed", f"{len(report.failed):,}")
    if report.unpacked:
        summary.add_row("unpacked", f"{report.unpacked:,} archive members")
    editions: dict[str, int] = {}
    for edition in report.editions.values():
        editions[edition] = editions.get(edition, 0) + 1
    summary.add_row("editions", "  ".join(f"{k} x{v}" for k, v in sorted(editions.items())))
    summary.add_row("snapshot", report.snapshot or "[yellow]not written[/yellow]")
    summary.add_row("elapsed", f"{report.seconds:.1f}s")
    out.print(summary)
    for group, why in sorted(report.held.items()):
        err.print(f"[yellow]held[/yellow] {group}: {why}")
    for problem in report.conflicts[:10]:
        err.print(f"[yellow]conflict[/yellow] {problem}")
    for path, reason in report.failed[:10]:
        err.print(f"[red]failed[/red] {path} {reason}")
    if report.failed:
        raise typer.Exit(1)


def _hf_backup_repo(uri: str, *, public: bool) -> None:
    """A `hf://datasets/<owner>/<name>` backup repository, created if it is missing, at the
    visibility asked for. Any other URI is left to its filesystem."""
    prefix = "hf://datasets/"
    if not uri.startswith(prefix):
        return
    from huggingface_hub import HfApi

    api = HfApi()
    repo = "/".join(uri[len(prefix) :].split("/")[:2])
    api.create_repo(repo, repo_type="dataset", private=not public, exist_ok=True)
    api.update_repo_settings(repo, repo_type="dataset", private=not public)


@sources_app.command("archive")
def sources_archive(
    corpus_id: CorpusArg,
    to: Annotated[
        str,
        typer.Option("--to", help="The backup, a URI: hf://datasets/<owner>/RAW_<CORPUS>."),
    ],
    public: Annotated[
        bool,
        typer.Option(
            "--public", help="A public repository, with the card its licence asks for."
        ),
    ] = False,
    card: Annotated[
        Path | None,
        typer.Option("--card", help="The corpus's dataset card: its licence and source."),
    ] = None,
    licence: Annotated[
        str, typer.Option("--licence", help="The licence's name, when there is no card.")
    ] = "",
    licence_link: Annotated[
        str, typer.Option("--licence-link", help="Where the licence is, when there is no card.")
    ] = "",
    shard_mb: Annotated[
        int, typer.Option("--shard-mb", min=1, help="Raw megabytes a shard packs.")
    ] = 2048,
    dry_run: Annotated[
        bool, typer.Option("--dry-run", help="Plan the shards; upload nothing.")
    ] = False,
    upload_timeout_s: Annotated[
        float,
        typer.Option(
            "--upload-timeout-s",
            min=1,
            help="A shard's upload deadline: these seconds plus 1 s a MB; then it is retried.",
        ),
    ] = 600.0,
    retries: Annotated[
        int, typer.Option("--retries", min=0, help="Uploads retried past their deadline.")
    ] = 2,
    stall_dump_s: Annotated[
        int,
        typer.Option(
            "--stall-dump-s",
            min=0,
            help="With no progress this long, every thread's stack goes to stderr (0: off).",
        ),
    ] = 900,
    card_only: Annotated[
        bool,
        typer.Option(
            "--card-only",
            help="Rewrite the backup's README from what the remote holds; read no source.",
        ),
    ] = False,
) -> None:
    """Back up a corpus's raw sources as zstd tar shards (`sources/archive.py`).

    Incremental: a file a stored shard already holds at this content is not packed again.
    Reads the sources and never deletes one: once every file is stored, dropping the local
    copy is the operator's step. `sources restore` puts them back.

    ! `--public` needs a licence (`--card`, or `--licence` and `--licence-link`): the backup's
    README names the source and the licence and says the files are unmodified, as the open
    licences the sources carry ask of a copy. Private by default.
    """
    from sources.archive import Archiver, Attribution, card_attribution, readme

    spec = CorpusSpec.find(corpus_id)
    fetch = spec.fetch
    source = str((fetch.listing or fetch.files) if fetch else "") or spec.sources.root
    who: Attribution | None = None
    if card is not None:
        who = card_attribution(card, source)
    elif licence:
        who = Attribution(licence, licence_link, source)
    if public and who is None:
        err.print(
            "[red]--public needs a licence: --card, or --licence and --licence-link[/red]"
        )
        raise typer.Exit(1)
    if not dry_run:
        _hf_backup_repo(to, public=public)
    import faulthandler

    def rearm() -> None:
        # ! Starved or hung: a run that reports nothing for `stall_dump_s` writes where every
        # thread waits, so the next look at the log says which (2026-12-12, fr_legi).
        if stall_dump_s:
            faulthandler.dump_traceback_later(stall_dump_s, repeat=True, file=sys.stderr)

    def moving(stage: str, files: int) -> None:
        err.print(f"[dim]{stage}[/dim] {files:,} files")
        rearm()

    archiver = Archiver(
        spec.sources.root,
        to,
        upload_timeout=upload_timeout_s,
        retries=retries,
        on_progress=moving,
    )

    def progress(name: str, files: int, size: int) -> None:
        err.print(f"[dim]{name}[/dim] {files:,} files {size / 1e6:,.1f} MB")
        rearm()

    if card_only:
        # ! The card is written last, so a refused one leaves every shard stored: this
        # rewrites it from the remote's manifests without hashing the sources again.
        if who is None:
            err.print("[red]--card-only needs a licence: --card, or --licence[/red]")
            raise typer.Exit(1)
        files, size, shards = archiver.totals()
        name = to.rstrip("/").rsplit("/", 1)[-1]
        archiver.write_readme(readme(name, spec.id, spec.title, who, files, size, shards, to))
        out.print(f"README: {who.licence} · {files:,} files in {shards:,} shards · {to}")
        return
    rearm()
    try:
        report = archiver.archive(
            shard_bytes=shard_mb << 20, dry_run=dry_run, on_shard=progress
        )
    finally:
        faulthandler.cancel_dump_traceback_later()
    verb = "would store" if dry_run else "stored"
    out.print(
        f"{spec.id}: {verb} {report.files:,} files ({report.bytes / 1e9:,.2f} GB) in "
        f"{report.shards:,} shards · {report.skipped:,} already stored · {to}"
    )
    if who is not None and not dry_run:
        files, size, shards = archiver.totals()
        name = to.rstrip("/").rsplit("/", 1)[-1]
        archiver.write_readme(readme(name, spec.id, spec.title, who, files, size, shards, to))
        out.print(f"README: {who.licence} · {who.source}")


@sources_app.command("prove")
def sources_prove(
    corpus_id: CorpusArg,
    source: Annotated[
        str, typer.Option("--from", help="The backup `sources archive` wrote, a URI.")
    ],
) -> None:
    """Read a whole backup back and say whether every local raw file is in it, identical.

    Run it before dropping raw files: it hashes what is inside the shards and what is on this
    disk, and believes no index. Exits 1 when a file is missing or differs.
    """
    from sources.archive import Archiver

    spec = CorpusSpec.find(corpus_id)

    def progress(stage: str, files: int) -> None:
        err.print(f"[dim]{stage} {files:,} files[/dim]")

    report = Archiver(spec.sources.root, source, on_progress=progress).prove()
    out.print(
        f"{spec.id}: {report.files:,} files ({report.bytes / 1e9:,.2f} GB) identical inside "
        f"{report.shards:,} shards · {len(report.conflicts):,} not"
    )
    for problem in report.conflicts[:10]:
        err.print(f"[red]not backed up[/red] {problem}")
    if report.conflicts or not report.files:
        raise typer.Exit(1)


@sources_app.command("restore")
def sources_restore(
    corpus_id: CorpusArg,
    source: Annotated[
        str, typer.Option("--from", help="The backup `sources archive` wrote, a URI.")
    ],
) -> None:
    """Put back every raw file a backup holds that is missing from the sources root.

    Checked file by file against its stored sha256. A file present at another content is
    reported and left alone. Then `sources fetch` downloads only what the backup lacks.
    """
    from sources.archive import Archiver

    spec = CorpusSpec.find(corpus_id)

    def progress(name: str, files: int, size: int) -> None:
        err.print(f"[dim]{name}[/dim] {files:,} files {size / 1e6:,.1f} MB")

    report = Archiver(spec.sources.root, source).restore(on_shard=progress)
    out.print(
        f"{spec.id}: restored {report.files:,} files ({report.bytes / 1e9:,.2f} GB) from "
        f"{report.shards:,} shards · {report.skipped:,} already present"
    )
    for problem in report.conflicts[:10]:
        err.print(f"[yellow]conflict[/yellow] {problem}")
    if report.conflicts:
        raise typer.Exit(1)


REMOTE = Annotated[
    str,
    typer.Option(
        "--remote",
        envvar="RAVEL_REMOTE",
        help="Mirror the workspace to this URI (s3://, hf://, gs://, file://): pulled before "
        "the run, pushed as it goes, so a reclaimed GPU box costs minutes.",
    ),
]


@contextmanager
def _mirrored(
    workspace: Path,
    remote: str,
    corpus_id: str,
    *,
    pull_ledgers: tuple[str, ...] = ("ledger.db",),
    push_ledgers: tuple[str, ...] = ("ledger.db",),
) -> Iterator[Any]:
    """Pull what a resumed run needs, yield a pusher, and push the rest on the way out.

    The push is in a `finally`: a run that dies still uploads the windows it sealed.
    """
    if not remote:
        yield None
        return
    from runtime.sync import AsyncPusher, RemoteMirror

    mirror = RemoteMirror(workspace, remote)
    pulled = mirror.pull()
    for name in pull_ledgers:
        mirror.pull_ledger(corpus_id, name)
    err.print(
        f"[dim]remote {remote}: pulled {pulled.files:,} files "
        f"({pulled.bytes / 1e6:.1f} MB)[/dim]"
    )
    pusher = AsyncPusher(mirror, corpus_id, push_ledgers)
    try:
        yield pusher
    finally:
        pushed = pusher.close()
        err.print(
            f"[dim]remote {remote}: pushed {pushed.files:,} files "
            f"({pushed.bytes / 1e6:.1f} MB), {pushed.skipped:,} already there[/dim]"
        )


@app.command()
def extract(
    corpus_id: CorpusArg,
    workspace: WORKSPACE = Path("."),
    limit: Annotated[int, typer.Option("--limit", help="Stop after N documents.")] = 0,
    force: Annotated[bool, typer.Option("--force", help="Ignore the ledger.")] = False,
    largest_first: Annotated[
        bool,
        typer.Option("--largest-first", help="Take the largest files first (with --limit)."),
    ] = False,
    remote: REMOTE = "",
) -> None:
    """Phase A: source documents into canonical parquet shards.

    Resumable. Kill it at any point and run it again: it processes only what the
    ledger has not recorded, losing at most the unsealed shard.
    """
    spec = CorpusSpec.find(corpus_id)
    run = Extraction(spec, workspace=workspace)
    with _mirrored(workspace, remote, spec.id):
        report = run.run(limit=limit, force=force, largest_first=largest_first)

    summary = RichTable(show_header=False, box=None)
    summary.add_row("corpus", f"{spec.id}  [dim]{spec.config_hash}[/dim]")
    summary.add_row("generation", f"[dim]{run.generation}[/dim]")
    summary.add_row("considered", f"{report.considered:,}")
    summary.add_row("already done", f"{report.skipped_done:,}")
    if report.duplicates:
        summary.add_row("duplicate bytes", f"{report.duplicates:,}")
    summary.add_row("extracted", f"[bold]{report.extracted:,}[/bold]")
    summary.add_row("failed", f"{report.failed:,}  ({report.failure_rate:.1%})")
    summary.add_row("deferred", f"{report.deferred:,}  [dim]no text layer · awaiting OCR[/dim]")
    if report.empty:
        summary.add_row(
            "empty",
            f"{report.empty:,}  [dim]state they hold nothing (no article in force)[/dim]",
        )
    summary.add_row("coverage", f"{report.coverage:.1%}")
    summary.add_row("shards", f"{report.shards:,}  ({report.bytes_written / 1e6:.1f} MB)")
    summary.add_row("elapsed", f"{report.seconds:.1f}s")
    if report.by_extractor:
        summary.add_row(
            "extractors", "  ".join(f"{k} {v:,}" for k, v in report.by_extractor.items())
        )
    if report.by_profile:
        summary.add_row(
            "profiles", "  ".join(f"{k} {v:,}" for k, v in report.by_profile.items())
        )
    out.print(summary)

    for path, reason in report.errors[:10]:
        err.print(f"[yellow]{path}[/yellow] {reason}")
    if len(report.errors) > 10:
        err.print(f"[yellow]... and {len(report.errors) - 10} more[/yellow]")

    # ! Completeness is asserted, never assumed. A corpus silently missing documents
    # is the failure this check exists to prevent (LOOPHOLES.md §3).
    tolerance = spec.extract.failure_tolerance
    if not report.within(tolerance):
        err.print(
            f"[red]failure rate {report.failure_rate:.1%} exceeds the corpus "
            f"tolerance of {tolerance:.1%}[/red]"
        )
        raise typer.Exit(1)


@app.command(name="bench-workers")
def bench_workers_cmd(
    corpus_id: CorpusArg,
    stage: Annotated[str, typer.Option("--stage", help="`chunk` or `extract`.")] = "chunk",
    n: Annotated[int, typer.Option("--n", help="Documents (chunk) or files (extract).")] = 6000,
    workers: Annotated[
        str, typer.Option("--workers", help="Worker counts to time, comma-separated.")
    ] = "1,8",
    workspace: WORKSPACE = Path("."),
) -> None:
    """Time a CPU stage over real documents at each number of workers; write nothing.

    The source of `CLAUDE.md` §5.21's numbers. Chunking reads the newest canonical
    generation; extraction re-reads source files drawn from the snapshot.
    """
    from runtime.bench import bench_chunk, bench_extract

    counts = [int(w) for w in workers.split(",") if w.strip()]
    if stage not in ("chunk", "extract") or not counts or min(counts) < 1:
        err.print("[red]--stage is chunk or extract; --workers a list of counts ≥ 1[/red]")
        raise typer.Exit(2)
    spec = CorpusSpec.find(corpus_id)
    run = bench_chunk if stage == "chunk" else bench_extract
    timings = run(spec, Path(workspace), n, counts)
    table = RichTable(title=f"{spec.id} · {stage}")
    for name in ("workers", "items", "out", "seconds", "per second", "speed-up"):
        table.add_column(name, justify="right")
    base = timings[0].rate or 1.0
    for t in timings:
        table.add_row(
            str(t.workers),
            f"{t.items:,}",
            f"{t.outputs:,}",
            f"{t.seconds:.1f}",
            f"{t.rate:.1f}",
            f"{t.rate / base:.1f}x",
        )
    out.print(table)


@app.command(name="trial")
def trial_cmd(
    corpus_id: CorpusArg,
    n: Annotated[int, typer.Option("--n", help="Files to sample.")] = 40,
    seed: Annotated[int, typer.Option("--seed")] = 7,
    grep: Annotated[
        str | None,
        typer.Option("--grep", help="Only files whose text matches this regex."),
    ] = None,
    show: Annotated[
        int, typer.Option("--show", help="Chunks of the first document to print.")
    ] = 6,
) -> None:
    """Extract and chunk a sample of a corpus as the build would, writing nothing.

    The check before a full build (`ADDING_A_SOURCE.md` §6): failures, empties, unknown
    elements, identifier coverage, identifiers naming more than one place, chunks over
    budget. Exits 1 when no sampled file yields a document.
    """
    from extract.trial import sample_paths, trial

    spec = CorpusSpec.find(corpus_id)
    ref = spec.extract.profile
    if ref and ref != "auto" and ref not in default_registry().refs():
        err.print(f"[red]{spec.id}: profile {ref} is not in registry/profiles/[/red]")
        raise typer.Exit(1)
    paths = sample_paths(spec, n, seed=seed, grep=grep)
    if not paths:
        err.print(f"[red]no source file of {spec.id} matches its include globs[/red]")
        raise typer.Exit(1)
    report = trial(spec, paths, show=show)

    summary = RichTable(show_header=False, box=None)
    summary.add_row("corpus", spec.id)
    summary.add_row("sampled", f"{report.files:,}")
    summary.add_row("extracted", f"[bold]{report.extracted:,}[/bold]")
    summary.add_row("empty", f"{len(report.empty):,}")
    summary.add_row("failed", f"{len(report.failed):,}")
    summary.add_row("deferred", f"{len(report.deferred):,}")
    summary.add_row("chunks", f"{report.chunks:,}")
    if report.chunks:
        summary.add_row("identifier", f"{report.with_identifier / report.chunks:.1%} of chunks")
    summary.add_row("over budget", f"{report.over_budget:,}  (max {report.max_tokens:,})")
    summary.add_row("shared ids", f"{len(report.shared):,}  [dim]one id, several places[/dim]")
    out.print(summary)

    for title, rows in (
        ("empty", report.empty),
        ("failed", report.failed),
        ("deferred", report.deferred),
    ):
        for name, reason in rows[:5]:
            err.print(f"[yellow]{title}[/yellow] {reason or name}")
    for warning, count in report.warnings.most_common(10):
        err.print(f"[yellow]warning x{count}[/yellow] {warning}")
    for identifier, places in list(report.shared.items())[:5]:
        err.print(f"[yellow]shared[/yellow] {identifier}: {' | '.join(sorted(places)[:3])}")
    for chunk in report.first:
        out.print(
            f"[dim]{chunk.token_count:>5} tok[/dim]  [bold]{chunk.identifier or '-'}[/bold]"
            f"  {chunk.heading_path or ''}"
        )
        out.print(f"       {chunk.body[:160]!r}")
    if not report.extracted:
        raise typer.Exit(1)


def _standard_run(spec: CorpusSpec, workspace: Path, **kwargs: Any) -> Any:
    """The corpus's chunking run, refused unless it is to `registry/standard.yaml`."""
    from chunk.run import Chunking, check_standard
    from spec.standard import StandardError

    try:
        run = Chunking(spec, workspace=workspace, **kwargs)
        check_standard(run)
    except StandardError as exc:
        err.print(f"[red]{exc}[/red]")
        raise typer.Exit(2) from None
    return run


@app.command(name="chunk")
def chunk_cmd(
    corpus_id: CorpusArg,
    workspace: WORKSPACE = Path("."),
    chunker: Annotated[
        str, typer.Option("--chunker", help="Override the corpus chunker.")
    ] = "",
    variant: Annotated[
        str, typer.Option("--variant", help="Name this chunking. Variants live side by side.")
    ] = "default",
    limit: Annotated[int, typer.Option("--limit", help="Stop after N documents.")] = 0,
    force: Annotated[bool, typer.Option("--force", help="Ignore the ledger.")] = False,
    enforce: Annotated[
        bool,
        typer.Option(
            "--enforce/--no-enforce",
            help="Exit non-zero when the build falls below the profile's `expected` floors.",
        ),
    ] = True,
    remote: REMOTE = "",
) -> None:
    """Phase B: canonical documents into chunks with immutable provenance.

    Reads the canonical shards `extract` produced — never the original files. Cheap
    and re-runnable by design, which is what makes a chunking experiment a command
    rather than a project.
    """

    spec = CorpusSpec.find(corpus_id)
    run = _standard_run(spec, workspace, chunker=chunker or None, variant=variant)
    with _mirrored(workspace, remote, spec.id):
        report = run.run(limit=limit, force=force)

    summary = RichTable(show_header=False, box=None)
    summary.add_row("corpus", f"{spec.id}  [dim]{report.variant}[/dim]")
    summary.add_row("chunker", f"{run.entry.ref}  [dim]{run.config.config_hash}[/dim]")
    summary.add_row("documents", f"{report.documents:,}")
    summary.add_row("already done", f"{report.skipped_done:,}")
    if report.duplicates:
        summary.add_row("duplicates", f"{report.duplicates:,}")
    summary.add_row("chunks", f"[bold]{report.chunks:,}[/bold]")
    summary.add_row("per document", f"{report.chunks_per_doc:.1f}")
    summary.add_row("median tokens", f"{report.median_tokens:,}")
    summary.add_row("with locator", f"{report.section_rate:.1%}")
    summary.add_row("with identifier", f"{report.identifier_rate:.1%}")
    summary.add_row("empty documents", f"{report.empty:,}")
    summary.add_row("failed", f"{report.failed:,}")
    summary.add_row("shards", f"{report.shards:,}  ({report.bytes_written / 1e6:.1f} MB)")
    summary.add_row("elapsed", f"{report.seconds:.1f}s")
    out.print(summary)

    for path, reason in report.errors[:10]:
        err.print(f"[yellow]{path}[/yellow] {reason}")
    if report.empty:
        err.print(
            f"[yellow]{report.empty:,} documents produced no chunks · "
            f"they are recorded, not silently dropped[/yellow]"
        )
    for violation in report.violations:
        err.print(f"[red]below expected[/red] {violation}")
    if report.violations and enforce:
        raise typer.Exit(1)


@app.command(name="embed")
def embed_cmd(
    corpus_id: CorpusArg,
    workspace: WORKSPACE = Path("."),
    variant: Annotated[
        str, typer.Option("--variant", help="The chunking variant to embed.")
    ] = "default",
    limit: Annotated[int, typer.Option("--limit", help="Stop after N vectors.")] = 0,
    force: Annotated[bool, typer.Option("--force", help="Ignore the ledger.")] = False,
    status: Annotated[
        bool,
        typer.Option(
            "--status",
            help="Print the running (or last) run's progress and exit. Loads no model.",
        ),
    ] = False,
    every: Annotated[
        float, typer.Option("--every", help="Seconds between progress lines.")
    ] = 10.0,
    hardware: Annotated[
        str,
        typer.Option(
            "--hardware",
            help="Hardware profile id, `auto` (detect), or `none` (use the corpus's batch_*).",
        ),
    ] = "",
    concurrency: Annotated[
        int,
        typer.Option(
            "--concurrency", help="Batches in flight (serving endpoints only; 0 = corpus)."
        ),
    ] = 0,
    worker: Annotated[
        str,
        typer.Option(
            "--worker",
            help="`i/N`: embed only windows k with k % N == i, so N machines share a corpus.",
        ),
    ] = "",
    base_url: Annotated[
        str,
        typer.Option(
            "--base-url",
            help="Embed through this OpenAI-compatible endpoint (vLLM, TEI) instead of the "
            "corpus's backend. Run `ravel verify-backend` against it first.",
        ),
    ] = "",
    api_key_env: Annotated[str, typer.Option("--api-key-env")] = "EMBED_API_KEY",
    batch_items: Annotated[
        int, typer.Option("--batch-items", help="Chunks per request to a serving endpoint.")
    ] = 0,
    batch_bytes: Annotated[
        int,
        typer.Option("--batch-bytes", help="Payload bytes per request to a serving endpoint."),
    ] = 0,
    remote: REMOTE = "",
    reuse: Annotated[
        list[Path] | None,
        typer.Option(
            "--reuse",
            help="An earlier snapshot's workspace: a chunk whose embed text it already "
            "embedded, in the same vector space, takes that vector instead of a new one. "
            "Repeatable.",
        ),
    ] = None,
    wait: Annotated[
        bool,
        typer.Option(
            "--wait",
            help="If another embed holds the machine's embed lock, wait for it instead of "
            "refusing.",
        ),
    ] = False,
) -> None:
    """Phase B: chunks into vectors, by the embedder the corpus names.

    Reads the chunk shards `chunk` produced and writes fp16 vector shards beside them.
    Resumable to the shard: a run that dies costs at most `embed.shard_rows` vectors.
    Prints a progress line every `--every` seconds and keeps `embed-progress-<variant>.json`
    current; `--status` reads that file from another terminal.
    ! One embed at a time on a machine: it holds the embed lock (`runtime.embed_queue`), and
    a second is refused, or waits with `--wait`. To prepare several corpora at once, use
    `ravel build --queue` and `ravel queue run`.
    Needs the `embed` extra (`uv sync --extra embed`) for a real model.
    """
    from embed import (
        Embedding,
        EmbedReport,
        Progress,
        build_embedder,
        format_progress,
        read_progress,
    )

    spec = CorpusSpec.find(corpus_id)
    if status:
        path = Path(workspace) / "state" / spec.id / f"embed-progress-{variant}.json"
        data = read_progress(path)
        if data is None:
            err.print(f"[yellow]no embedding run has reported at {path}[/yellow]")
            raise typer.Exit(1)
        known = {k: v for k, v in data.items() if k in Progress.__dataclass_fields__}
        snap = Progress(**known)
        age = time.time() - float(data.get("updated", 0))
        alive = data.get("phase") == "embedding" and age < 60
        out.print(format_progress(snap))
        out.print(
            f"[dim]{data.get('phase')} · updated {age:.0f}s ago · "
            f"{'running' if alive else 'not running'} · sealed {snap.sealed:,} · "
            f"pid {data.get('pid')}[/dim]"
        )
        for label, b in sorted((data.get("buckets") or {}).items()):
            out.print(
                f"[dim]  chunks {label:>5}: {b['items']:,.0f} done, {b['per_second']:.1f}/s, "
                f"{b['seconds'] / 60:.1f} min[/dim]"
            )
        phases = data.get("phases") or {}
        if phases:
            out.print(
                "[dim]  outside the model: "
                + ", ".join(f"{k} {v / 60:.1f} min" for k, v in sorted(phases.items()))
                + "[/dim]"
            )
        if data.get("note"):
            out.print(f"[dim]{data['note']}[/dim]")
        return
    if spec.embed is None:
        err.print(f"[red]{spec.id} has no `embed:` section[/red]")
        raise typer.Exit(1)
    cfg = spec.embed
    if base_url:
        from embed.factory import as_serving

        cfg = as_serving(cfg, base_url, api_key_env)
    if concurrency:
        cfg = cfg.model_copy(update={"concurrency": concurrency})
    if batch_items:
        cfg = cfg.model_copy(update={"batch_items": batch_items})
    if batch_bytes:
        cfg = cfg.model_copy(update={"batch_bytes": batch_bytes})
    choice = hardware or cfg.hardware
    if choice != "none":
        from embed.factory import with_hardware
        from spec import HardwareRegistry

        profile, why = HardwareRegistry.load().resolve(choice or None)
        cfg = with_hardware(cfg, profile)
        if cfg.kind == "api":
            err.print(f"[dim]hardware: {why} · requests in flight {cfg.concurrency}[/dim]")
        if cfg.kind == "local":
            err.print(
                f"[dim]hardware: {why} · items {profile.batch_items}, "
                f"bytes {profile.batch_bytes:,}, square {profile.batch_square:,}, "
                f"tokens {profile.batch_tokens:,}[/dim]"
            )
    share: tuple[int, int] | None = None
    if worker:
        try:
            index, _, count = worker.partition("/")
            share = (int(index), int(count))
        except ValueError:
            err.print(f"[red]--worker takes i/N, e.g. 0/4; got {worker!r}[/red]")
            raise typer.Exit(2) from None
    with _embed_slot(f"embed {spec.id}", wait=wait):
        embedder = build_embedder(cfg)
        run = Embedding(
            spec,
            workspace=workspace,
            embedder=embedder,
            config=cfg,
            variant=variant,
            worker=share,
            reuse=reuse or (),
        )
        if run.reuse is not None:
            err.print(
                f"[dim]reuse: {len(run.reuse):,} earlier vectors indexed by embed text[/dim]"
            )

        with _mirrored(
            Path(workspace),
            remote,
            spec.id,
            pull_ledgers=("ledger.db", run.ledger_path.name),
            push_ledgers=(run.ledger_path.name,),
        ) as pusher:

            def progress(r: EmbedReport) -> None:
                err.print(f"[dim]sealed: {r.vectors:,} vectors in {r.shards:,} shards[/dim]")
                if pusher is not None:
                    pusher.submit()  # the upload overlaps the next window's compute

            def line(p: Progress) -> None:
                err.print(format_progress(p), highlight=False)

            from runtime.embed_queue import YIELD_WHEN, Yielded

            report = run.run(
                limit=limit,
                force=force,
                on_progress=progress,
                on_status=line,
                status_every=every,
                stop=YIELD_WHEN.get(),
            )
        if report.stopped:
            raise Yielded(
                f"{spec.id}: {report.vectors:,} vectors sealed this run, resumes later"
            )

        summary = RichTable(show_header=False, box=None)
        summary.add_row("corpus", f"{spec.id}  [dim]{report.variant}[/dim]")
        summary.add_row(
            "embedder", f"{embedder.spec.id}  [dim]{embedder.spec.fingerprint()}[/dim]"
        )
        summary.add_row("model", f"{embedder.spec.model} @ {embedder.spec.model_version[:12]}")
        summary.add_row(
            "windows", f"{report.windows:,}  [dim]({report.skipped_done:,} already done)[/dim]"
        )
        summary.add_row("vectors", f"[bold]{report.vectors:,}[/bold]")
        if run.reuse is not None:
            summary.add_row(
                "reused",
                f"{report.reused:,}  [dim](reproduced at cosine "
                f">= {report.reuse_cosine:.5f})[/dim]",
            )
        summary.add_row("shards", f"{report.shards:,}  ({report.bytes_written / 1e6:.1f} MB)")
        summary.add_row("speed", f"{report.per_second:,.0f} vectors/s")
        summary.add_row("output", str(run.vector_dir))
        out.print(summary)


@app.command()
def status(corpus_id: CorpusArg, workspace: WORKSPACE = Path(".")) -> None:
    """What has been done, and what a rerun would pick up."""
    spec = CorpusSpec.find(corpus_id)
    run = Extraction(spec, workspace=workspace)

    table = RichTable(show_header=False, box=None)
    table.add_row("corpus", spec.id)
    table.add_row("canon", str(run.canon_dir))
    shards = sorted(run.canon_dir.glob("part-*.parquet")) if run.canon_dir.is_dir() else []
    table.add_row("shards", f"{len(shards):,}")
    if not run.ledger_path.exists():
        table.add_row("ledger", "[dim]nothing recorded yet[/dim]")
        out.print(table)
        return
    with Ledger(run.ledger_path) as ledger:
        counts = ledger.counts("extract")
        for name, value in counts.items():
            table.add_row(name, f"{value:,}")
        out.print(table)
        for entry in ledger.failures("extract", limit=10):
            err.print(f"[yellow]{entry.status.value}[/yellow] {entry.detail}")


BundleArg = Annotated[Path, typer.Argument(exists=True, file_okay=False, readable=True)]
QueriesArg = Annotated[Path, typer.Argument(exists=True, dir_okay=False, readable=True)]


@eval_app.command("check")
def eval_check(
    queries_path: QueriesArg,
    holdout: Annotated[
        float, typer.Option("--holdout", help="Share to reserve from sweeps.")
    ] = 0.2,
) -> None:
    """Validate a labeled set before it is used to decide anything.

    The set is the only ground truth this project has, and it is the cheapest thing to get
    wrong. Exits non-zero if it is too small or its composition has drifted — both of
    which change what the headline number means without changing how it looks.
    """
    from evaluate import QuerySet, check_composition, check_size

    queries = QuerySet.load(queries_path)
    sweep, held = queries.split(holdout=holdout)

    table = RichTable(show_header=False, box=None)
    table.add_row("queries", f"{len(queries):,}")
    table.add_row("version", queries.version)
    for kind, count in queries.composition().items():
        share = count / len(queries) if len(queries) else 0.0
        table.add_row(f"  {kind}", f"{count:,}  [dim]{share:.0%}[/dim]")
    table.add_row("sweep / holdout", f"{len(sweep):,} / {len(held):,}")
    out.print(table)

    failed = False
    for ok, detail in (check_size(queries), check_composition(queries)):
        if ok:
            out.print(f"[green]ok  [/green] {detail}")
        else:
            err.print(f"[red]FAIL[/red] {detail}")
            failed = True
    if failed:
        raise typer.Exit(1)


@variants_app.command("plan")
def variants_plan(
    corpus_id: CorpusArg,
    workspace: WORKSPACE = Path("."),
) -> None:
    """Show the corpus's default variant, its cache keys, and what each stage costs.

    The keys are the reuse policy: two variants sharing a key share that stage's artifacts,
    and nothing else may (`VARIANTS.md` §4).
    """
    from variants import STAGES, VariantSpec

    spec = CorpusSpec.find(corpus_id)
    variant = VariantSpec(
        corpus_id=spec.id,
        name="default",
        config={
            "extract": {
                "profile": spec.extract.profile,
                "extractors": list(spec.extract.extractors),
                "native_text_ratio": spec.extract.native_text_ratio,
            },
            "chunk": {
                "chunker": spec.chunk.chunker,
                "max_tokens": spec.chunk.max_tokens,
                "min_tokens": spec.chunk.min_tokens,
            },
            "enrich": {},
            "embed": {},
            "cluster": {},
        },
    )

    table = RichTable(show_header=True, header_style="bold")
    table.add_column("stage")
    table.add_column("key")
    table.add_column("parameters", overflow="fold")
    for stage in STAGES:
        params = variant.config[stage]
        table.add_row(
            stage,
            f"[dim]{variant.stage_key(stage)}[/dim]",
            "  ".join(f"{k}={v}" for k, v in params.items()) or "[dim]—[/dim]",
        )
    out.print(f"[bold]{spec.id}[/bold] / {variant.name}  [dim]{variant.config_hash}[/dim]")
    out.print(table)
    out.print(f"[dim]{workspace.resolve()}[/dim]")


@bundle_app.command("show")
def bundle_show(path: BundleArg) -> None:
    """The recipe and the inventory of a sealed bundle.

    Two hashes, two questions: the recipe answers "are these two bundles the same build?",
    the inventory answers "did this one arrive intact?".
    """
    from bundle import read_bundle

    document = read_bundle(path)
    dense = document["dense"]
    inventory = document.get("inventory", {})

    table = RichTable(show_header=False, box=None)
    table.add_row("corpus", f"{document['corpus_id']}  [dim]run {document['run_id']}[/dim]")
    table.add_row("recipe", f"[dim]{document['manifest_sha256']}[/dim]")
    table.add_row("chunks", f"{document['chunk_count']:,}")
    table.add_row(
        "dense",
        f"{dense['model']} @ {dense['model_version']} · {dense['dim']}d · "
        f"{dense['pooling']} · {dense['padding_side']} pad",
    )
    sparse = document.get("sparse")
    if sparse:
        table.add_row(
            "sparse",
            f"{sparse['scheme']} · {sparse['dim']}d · fitted over {sparse['fit_docs']:,} docs",
        )
    clustering = document.get("clustering") or {}
    if clustering:
        table.add_row(
            "clustering",
            f"{clustering.get('algo', '?')} · k={clustering.get('k', '?')} · "
            f"generation {clustering.get('generation', '?')}",
        )
    table.add_row("files", f"{inventory.get('files', 0):,}")
    if not document.get("provenance_complete", True):
        table.add_row("provenance", "[yellow]incomplete — results are not citable[/yellow]")
    out.print(table)

    counts = RichTable(show_header=True, header_style="bold")
    counts.add_column("file", overflow="fold")
    counts.add_column("rows", justify="right")
    for name, rows in sorted(inventory.get("counts", {}).items()):
        counts.add_row(name, f"{rows:,}" if rows else "—")
    out.print(counts)


@bundle_app.command("verify")
def bundle_verify(
    path: BundleArg,
    target_dim: Annotated[
        int, typer.Option("--dim", help="Width of the target dense column.")
    ] = 0,
    tolerance: Annotated[
        float, typer.Option("--tolerance", help="Share of failed documents allowed.")
    ] = 0.0,
    allow_skipped: Annotated[
        bool,
        typer.Option("--allow-skipped", help="Pass when a check could not run at all."),
    ] = False,
    allow_incomplete_provenance: Annotated[
        bool, typer.Option("--allow-incomplete-provenance")
    ] = False,
    as_json: Annotated[
        bool, typer.Option("--json", help="Emit the report as JSON instead of a table.")
    ] = False,
) -> None:
    """Run the load preflight. Exits non-zero if the bundle must not load.

    The canary needs a live query-side embedder and so is reported as skipped here; a
    skipped check does not pass unless `--allow-skipped` says so.

    `--json` is for anything that has to *act* on the result. The human report goes
    through rich, which reflows prose to the terminal width — so a caller grepping it for
    a phrase is matching against a soft-wrap position, not against the message.
    """
    import shutil

    from load import preflight

    report = preflight(
        path,
        target_dim=target_dim or None,
        free_bytes=shutil.disk_usage(path).free,
        failure_tolerance=tolerance,
        allow_incomplete_provenance=allow_incomplete_provenance,
    )

    if as_json:
        # ! Written with `typer.echo`, deliberately not through the rich console. Machine
        # -readable output must not pass through a renderer that wraps at the terminal
        # width: CI grepped the human report for "unsealed build directory" and the gate
        # went red because rich broke the line between "build" and "directory" at 80
        # columns. The command was right; the assertion was reading prose.
        typer.echo(
            json.dumps(
                {
                    "bundle": str(report.bundle),
                    "passed": report.passed(allow_skipped=allow_skipped),
                    "failed": [c.name for c in report.failed],
                    "skipped": [c.name for c in report.skipped],
                    "checks": [
                        {"name": c.name, "status": c.status.value, "detail": c.detail}
                        for c in report.checks
                    ],
                },
                indent=2,
            )
        )
        raise typer.Exit(0 if report.passed(allow_skipped=allow_skipped) else 1)

    for check in report.checks:
        style = {"ok": "green", "fail": "red", "skipped": "yellow"}[check.status.value]
        out.print(f"[{style}]{check.status.value:<8}[/{style}] {check.name}: {check.detail}")

    if report.failed:
        err.print("[red]preflight failed — this bundle must not be loaded[/red]")
        raise typer.Exit(1)
    if report.skipped and not allow_skipped:
        err.print(
            f"[yellow]{len(report.skipped)} checks could not run "
            f"({', '.join(c.name for c in report.skipped)}). A skipped check is not a "
            f"passed one — supply its input, or accept the gap with "
            f"--allow-skipped.[/yellow]"
        )
        raise typer.Exit(1)
    out.print("[green]preflight passed[/green]")


@bundle_app.command("plan")
def bundle_plan(
    path: BundleArg,
    show_sql: Annotated[bool, typer.Option("--sql", help="Print each statement.")] = False,
) -> None:
    """Print the load procedure without running it.

    A procedure you can read is a procedure someone can review before it runs against a
    database holding a corpus that took GPU-days to build.
    """
    from bundle import read_bundle
    from load import load_plan

    steps = load_plan(read_bundle(path), path)
    for i, step in enumerate(steps, 1):
        marker = "" if step.transactional else "  [dim](outside the transaction)[/dim]"
        out.print(f"[bold]{i:>2}. {step.name}[/bold]{marker}")
        if step.note:
            out.print(f"    [dim]{step.note}[/dim]")
        if show_sql:
            out.print(f"[dim]{step.sql}[/dim]")


@canon_app.command("validate")
def canon_validate(
    shard: ShardArg,
    min_text_ratio: Annotated[
        float,
        typer.Option(
            "--min-text-ratio",
            min=0.0,
            max=1.0,
            help="Floor below which an extraction is presumed to have failed silently.",
        ),
    ] = 0.30,
    show_warnings: Annotated[
        bool, typer.Option("--warnings", help="Report warnings too.")
    ] = False,
    limit: Annotated[int, typer.Option("--limit", help="Stop after N documents.")] = 0,
) -> None:
    """Validate every canonical document in a parquet shard.

    Exits non-zero if any document has an error, so this is usable as a gate.
    """
    checked = failed = 0
    rows: list[tuple[str, str, str]] = []

    for doc in iter_shard(str(shard)):
        if limit and checked >= limit:
            break
        checked += 1
        issues = validate(doc, min_text_ratio=min_text_ratio)
        if not show_warnings:
            issues = [i for i in issues if i.severity is Severity.ERROR]
        if any(i.severity is Severity.ERROR for i in issues):
            failed += 1
        rows.extend((doc.doc_id[7:19], issue.severity.value, str(issue)) for issue in issues)

    if rows:
        table = RichTable(show_header=True, header_style="bold")
        table.add_column("doc", style="dim", no_wrap=True)
        table.add_column("issue")
        for doc_id, severity, text in rows:
            style = "red" if severity == "error" else "yellow"
            table.add_row(doc_id, f"[{style}]{text}[/{style}]")
        err.print(table)

    summary = f"{checked} documents checked · {failed} with errors"
    (err.print if failed else out.print)(f"[bold]{summary}[/bold]")
    raise typer.Exit(1 if failed else 0)


@canon_app.command("show")
def canon_show(
    shard: ShardArg,
    doc_id: Annotated[
        str | None, typer.Option("--doc", help="Show one document by id or prefix.")
    ] = None,
) -> None:
    """Outline the documents in a shard: structure, not content."""
    table = RichTable(show_header=True, header_style="bold")
    for column in ("doc", "title", "extractor", "pages", "blocks", "tables"):
        table.add_column(column, overflow="fold")

    for doc in iter_shard(str(shard)):
        if doc_id and doc_id not in doc.doc_id:
            continue
        table.add_row(
            doc.doc_id[7:19],
            doc.source.title,
            f"{doc.extraction.extractor}@{doc.extraction.extractor_version}",
            str(doc.extraction.pages or "-"),
            str(len(doc.blocks)),
            str(len(doc.tables)),
        )
    out.print(table)


if __name__ == "__main__":
    app()


@app.command(name="currency")
def currency_cmd(
    corpus_id: CorpusArg,
    bundle: Annotated[
        Path,
        typer.Option("--bundle", exists=True, file_okay=False, help="The corpus's bundle."),
    ],
    out_dir: Annotated[
        Path | None,
        typer.Option(
            "--out", help="Where the sidecars go (default: <bundle>/../../currency/<id>)."
        ),
    ] = None,
    fetch_records: Annotated[
        bool, typer.Option("--fetch/--no-fetch", help="Fetch records not yet cached.")
    ] = True,
    refetch: Annotated[
        bool, typer.Option("--refetch", help="Fetch every record again.")
    ] = False,
) -> None:
    """What ended or changed each document, from the publisher's record (`CURRENCY.md`).

    Reads the bundle's documents, fetches each one's record named by the corpus's
    `currency:` into a cache, and writes `relations.parquet` and `doc_status.parquet`, the
    sidecars `bundle build --relations --status` and the load plan take.
    """
    import pyarrow.parquet as pq

    from bundle import write_doc_status, write_relations
    from enrich.currency import DocMeta, derive, fetch, publisher_ids

    spec = CorpusSpec.find(corpus_id)
    if spec.currency is None:
        err.print(f"[red]{corpus_id}: no currency: in its corpus file[/red]")
        raise typer.Exit(1)
    target = out_dir or bundle.parent.parent / "currency" / spec.id
    cache = target / "records"
    docs: dict[str, str] = {}
    meta: dict[str, DocMeta] = {}
    first: dict[str, int] = {}
    columns = [
        "id",
        "doc_id",
        "seq",
        "source_url",
        "regulation_type",
        "regulation_number",
        "year",
    ]
    for part in sorted((bundle / "chunks").glob("*.parquet")):
        for row in pq.read_table(part, columns=columns).to_pylist():
            doc = row["doc_id"]
            docs.setdefault(doc, row["source_url"] or "")
            seq = row["seq"] if row["seq"] is not None else 1 << 30
            if doc not in first or seq < first[doc]:
                first[doc] = seq
                meta[doc] = DocMeta(
                    str(row["regulation_type"] or ""),
                    str(row["regulation_number"] or ""),
                    int(row["year"] or 0),
                    row["id"],
                )
    ids = publisher_ids(spec.currency, docs.items())
    out.print(f"{len(docs):,} documents · {len(ids):,} with a publisher id")
    if fetch_records:
        agent = spec.fetch.user_agent if spec.fetch else "ravel-fetch/1.0"
        got, failed = fetch(
            spec.currency,
            ids.values(),
            cache,
            refetch=refetch,
            user_agent=agent,
            on_progress=lambda n, total: err.print(f"[dim]records[/dim] {n:,}/{total:,}"),
        )
        out.print(f"fetched {got:,} records · {len(failed):,} failed")
        if failed:
            err.print(f"[yellow]failed, re-run to retry: {failed[:10]}[/yellow]")
    relations, status, report = derive(spec.currency, ids, cache, meta)
    target.mkdir(parents=True, exist_ok=True)
    write_relations(target / "relations.parquet", relations)
    write_doc_status(target / "doc_status.parquet", status)
    out.print(
        f"{report.records:,} records · revoked {report.revoked:,} · partially revoked "
        f"{report.partially_revoked:,} · amended {report.amended:,} · edges {report.edges:,}, "
        f"resolved {report.resolved:,} · {len(report.unresolved_actors):,} acts outside the "
        f"corpus · {target}"
    )


@app.command(name="pages")
def pages_cmd(
    corpus_id: CorpusArg,
    bundle: Annotated[
        Path,
        typer.Option("--bundle", exists=True, file_okay=False, help="The corpus's bundle."),
    ],
    out_dir: Annotated[
        Path | None,
        typer.Option(
            "--out", help="Where doc_pages.parquet goes (default: <bundle>/../../pages/<id>)."
        ),
    ] = None,
    check: Annotated[
        bool, typer.Option("--verify/--no-verify", help="Fetch a sample of the pages first.")
    ] = True,
) -> None:
    """The publisher's own page for each document, from the corpus's `pages:` (`PAGES.md`).

    Fills the template from each document's columns, fetches a random sample, and refuses
    the template if any of the sample does not answer. Writes `doc_pages.parquet`.
    """
    import pyarrow as pa
    import pyarrow.parquet as pq

    from enrich.pages import BLOCKED, pages, verify

    spec = CorpusSpec.find(corpus_id)
    if spec.pages is None:
        err.print(f"[red]{corpus_id}: no pages: in its corpus file[/red]")
        raise typer.Exit(1)
    columns = [
        "doc_id",
        "source_url",
        "regulation_type",
        "regulation_number",
        "year",
        "source_title",
    ]
    docs: dict[str, dict[str, object]] = {}
    for part in sorted((bundle / "chunks").glob("*.parquet")):
        for row in pq.read_table(part, columns=columns).to_pylist():
            docs.setdefault(row["doc_id"], row)
    found, report = pages(spec.pages, docs.values())
    out.print(
        f"{report.documents:,} documents · {report.pages:,} pages · "
        f"{report.missing_field:,} without a field the template needs"
    )
    if check:
        agent = spec.fetch.user_agent if spec.fetch else "ravel-fetch/1.0"
        checked = verify(spec.pages, found, user_agent=agent)
        blocked = [u for u, s in checked if s == BLOCKED]
        bad = [(u, s) for u, s in checked if s != BLOCKED and not 0 < s < 400]
        for u, s in checked[:3]:
            out.print(f"[dim]{s}[/dim] {u}")
        if blocked:
            err.print(
                f"[red]{len(blocked)} of {len(checked)} pages are behind a bot check: "
                f"unverifiable, refused ({blocked[0]})[/red]"
            )
        if bad:
            err.print(f"[red]{len(bad)} of {len(checked)} pages do not answer: {bad[:3]}[/red]")
        if blocked or bad:
            raise typer.Exit(1)
        out.print(f"{len(checked)} of {len(checked)} sampled pages answer")
    target = out_dir or bundle.parent.parent / "pages" / spec.id
    target.mkdir(parents=True, exist_ok=True)
    table = pa.table({"doc_id": list(found), "page_url": list(found.values())})
    pq.write_table(table, str(target / "doc_pages.parquet"), compression="zstd")
    out.print(f"{target / 'doc_pages.parquet'}")


@app.command(name="references")
def references_cmd(
    corpus_id: CorpusArg,
    bundle: Annotated[
        Path,
        typer.Option("--bundle", exists=True, file_okay=False, help="The corpus's bundle."),
    ],
    out_dir: Annotated[
        Path | None,
        typer.Option(
            "--out",
            help="Where chunk_refs.parquet goes (default: <bundle>/../../references/<id>).",
        ),
    ] = None,
) -> None:
    """Which articles of its own law each chunk names, from `references:` (`REFERENCES.md`).

    Resolves each to the first chunk of that article in the same document; writes
    `chunk_refs.parquet` (chunk_id, target_id, ord).
    """
    import pyarrow as pa
    import pyarrow.parquet as pq

    from enrich.references import resolve

    spec = CorpusSpec.find(corpus_id)
    if spec.references is None:
        err.print(f"[red]{corpus_id}: no references: in its corpus file[/red]")
        raise typer.Exit(1)

    def rows(columns: list[str]) -> Iterator[dict[str, Any]]:
        for part in sorted((bundle / "chunks").glob("*.parquet")):
            yield from pq.read_table(part, columns=columns).to_pylist()

    found, report = resolve(spec.references, rows)
    out.print(
        f"{report.chunks:,} chunks · {report.named:,} references named · "
        f"{report.resolved:,} resolved in their document · {report.kept:,} kept"
    )
    target = out_dir or bundle.parent.parent / "references" / spec.id
    target.mkdir(parents=True, exist_ok=True)
    table = pa.table(
        {
            "chunk_id": [f[0] for f in found],
            "target_id": [f[1] for f in found],
            "ord": pa.array([f[2] for f in found], pa.int16()),
        }
    )
    pq.write_table(table, str(target / "chunk_refs.parquet"), compression="zstd")
    out.print(f"{target / 'chunk_refs.parquet'}")


@app.command(name="changes")
def changes_cmd(
    corpus_id: CorpusArg,
    bundle: Annotated[
        Path,
        typer.Option("--bundle", exists=True, file_okay=False, help="The corpus's bundle."),
    ],
    source_bundle: Annotated[
        Path | None,
        typer.Option(
            "--source-bundle",
            help="The bundle of `changes.source` (default: beside --bundle).",
        ),
    ] = None,
    out_dir: Annotated[
        Path | None,
        typer.Option(
            "--out",
            help="Where later_changes.parquet goes (default: <bundle>/../../changes/<id>).",
        ),
    ] = None,
) -> None:
    """Which later documents of another corpus changed each part (`changes:`, `CHANGES.md`).

    Keeps only changes dated after the part's own text; writes `later_changes.parquet`.
    """
    import pyarrow as pa
    import pyarrow.parquet as pq

    from enrich.changes import later_changes

    spec = CorpusSpec.find(corpus_id)
    if spec.changes is None:
        err.print(f"[red]{corpus_id}: no changes: in its corpus file[/red]")
        raise typer.Exit(1)
    src = source_bundle or bundle.parent / spec.changes.source
    if not (src / "chunks").is_dir():
        err.print(f"[red]{src}: no chunks/ (the bundle of {spec.changes.source})[/red]")
        raise typer.Exit(1)

    def rows(where: Path, columns: list[str]) -> Iterator[dict[str, Any]]:
        for part in sorted((where / "chunks").glob("*.parquet")):
            yield from pq.read_table(part, columns=columns).to_pylist()

    unit = spec.changes.unit
    found, report = later_changes(
        spec.changes,
        rows(src, ["id", "seq", "body", "identifier", "effective_date", "about", unit]),
        rows(bundle, ["regulation_number", "effective_date"]),
    )
    out.print(
        f"{report.documents:,} {spec.changes.source} documents · {report.counted:,} change "
        f"one · {report.named:,} parts named · {report.kept:,} later than the part's text, "
        f"on {report.parts:,} parts"
    )
    target = out_dir or bundle.parent.parent / "changes" / spec.id
    target.mkdir(parents=True, exist_ok=True)
    cols = ["key", "date", "citation", "title", "action", "source_id"]
    table = pa.table({c: [getattr(f, c) for f in found] for c in cols})
    pq.write_table(table, str(target / "later_changes.parquet"), compression="zstd")
    out.print(f"{target / 'later_changes.parquet'}")


@app.command(name="signals")
def signals_cmd(
    corpus_id: CorpusArg,
    workspace: WORKSPACE = Path("."),
    variant: Annotated[str, typer.Option("--variant")] = "default",
) -> None:
    """Read the profile's declared signals out of finished chunks into a sidecar.

    CPU only, disposable: references, defined terms, tagged-block text over its scope and
    paragraph designations, keyed by chunk id (`SOURCE_US_CFR.md` §5). Rerunning replaces
    the sidecar; chunks and vectors are never touched.
    """
    from chunk import iter_chunk_shards
    from enrich.signals import VERSION, compute, compute_parallel, done, write
    from extract.run import iter_canon
    from runtime.parallel import workers_for
    from runtime.shards import newest_generation

    spec = CorpusSpec.find(corpus_id)
    profile = default_registry().get(spec.extract.profile)
    if profile.spec.signals is None:
        err.print(f"[red]{profile.ref} declares no signals[/red]")
        raise typer.Exit(1)
    base = Path(workspace) / "chunks" / spec.id / variant
    chunk_dir = newest_generation(base)
    if chunk_dir is None:
        err.print(f"[red]no chunks at {base} · run `ravel chunk` first[/red]")
        raise typer.Exit(1)
    out_dir = Path(workspace) / "signals" / spec.id / variant / chunk_dir.name
    started = time.time()
    finished = done(profile.spec.signals, out_dir)
    if finished is not None:
        out.print(f"signals: {out_dir} already whole · {finished.chunks:,} chunks")
        return
    workers = workers_for(spec.chunk.workers)
    canon_dir = newest_generation(Path(workspace) / "canon" / spec.id)
    keep = out_dir / ".parts"
    if canon_dir is not None:
        # Each run of chunk shards read in its own worker; scopes resolved after. Every
        # task's part is kept as it lands, so a stop keeps what was read.
        rows = compute_parallel(
            sorted(chunk_dir.glob("part-*.parquet")),
            sorted(canon_dir.glob("part-*.parquet")),
            profile.spec.signals,
            workers=workers,
            keep=keep,
        )
    else:
        rows = compute(
            iter_chunk_shards(workspace, spec.id, variant, chunk_dir.name),
            iter_canon(workspace, spec.id),
            profile.spec.signals,
        )
    report = write(rows, profile.spec.signals, out_dir)
    shutil.rmtree(keep, ignore_errors=True)
    table = RichTable(show_header=False, box=None)
    table.add_row("signals", f"{out_dir}  [dim]signals@{VERSION} · {profile.ref}[/dim]")
    table.add_row("chunks", f"{report.chunks:,}")
    for name, n in report.present.items():
        share = n / report.chunks if report.chunks else 0.0
        table.add_row(name, f"{n:,}  ({share:.1%})")
    table.add_row("elapsed", f"{time.time() - started:.1f}s")
    out.print(table)


@app.command(name="export")
def export_cmd(
    corpus_id: CorpusArg,
    out_dir: Annotated[Path, typer.Option("--out", help="Directory to write the dataset to.")],
    workspace: WORKSPACE = Path("."),
    variant: Annotated[str, typer.Option("--variant")] = "default",
    split: Annotated[str, typer.Option("--split")] = "train",
    signals: Annotated[
        bool, typer.Option("--signals/--no-signals", help="Join the signal sidecar.")
    ] = True,
    vectors: Annotated[
        bool,
        typer.Option(
            "--vectors/--no-vectors",
            help="Join the dense vector `ravel embed` wrote for each chunk (`embedding`).",
        ),
    ] = False,
    bundle: Annotated[
        Path | None,
        typer.Option(
            "--bundle",
            help="Write this sealed bundle's chunks and vectors, ✗ the workspace's newest "
            "generation. The workspace still gives the sources.",
        ),
    ] = None,
) -> None:
    """Write the chunks, joined with their signals (and with `--vectors`, their embedding), as
    a dataset.

    `data/<split>-N-of-M.parquet` plus `sources/manifest.jsonl` and the snapshot list: what a
    dataset hub serves. The dataset card is written by hand; this writes only data.
    """
    from bundle.dataset import ExportError, export_dataset

    spec = CorpusSpec.find(corpus_id)
    root = Path(spec.sources.root)
    snapshot = root / spec.sources.snapshot if spec.sources.snapshot else None
    vector_dir: Path | None = None
    chunk_dir: Path | None = None
    # A profile that declares no signals has no sidecar to join (`ravel signals` refuses it).
    if default_registry().get(spec.extract.profile).spec.signals is None:
        signals = False
    if bundle is not None:
        # ! A bundle is sealed: its manifest names every file. One without a manifest is a
        # directory that happens to hold parquet, and is refused.
        if not (bundle / "manifest.json").is_file():
            err.print(f"[red]{bundle}: no manifest.json · not a bundle[/red]")
            raise typer.Exit(1)
        chunk_dir = bundle / "chunks"
        vector_dir = bundle / "vectors" if vectors else None
        # A bundle carries its own relations and status tables, ✗ a signal sidecar.
        signals = False
    elif vectors:
        from embed.run import locate_vectors

        try:
            _, vector_dir = locate_vectors(spec, workspace=workspace, variant=variant)
        except (ValueError, FileNotFoundError) as exc:
            err.print(f"[red]{exc}[/red]")
            raise typer.Exit(1) from exc
    try:
        report = export_dataset(
            workspace,
            spec.id,
            out_dir,
            variant=variant,
            split=split,
            source_root=root,
            snapshot=snapshot,
            with_signals=signals,
            vector_dir=vector_dir,
            chunk_dir=chunk_dir,
        )
    except ExportError as exc:
        err.print(f"[red]{exc}[/red]")
        raise typer.Exit(1) from exc
    table = RichTable(show_header=False, box=None)
    table.add_row("dataset", str(out_dir))
    table.add_row("rows", f"{report.rows:,} in {report.shards} shards")
    table.add_row("columns", ", ".join(report.columns))
    table.add_row("signals", report.signals or "[dim]none[/dim]")
    table.add_row("vectors", report.vectors or "[dim]none[/dim]")
    table.add_row("sources", f"{report.sources:,}")
    out.print(table)


@app.command(name="publish")
def publish_cmd(
    corpus_id: CorpusArg,
    repo: Annotated[str, typer.Option("--repo", help="The dataset repository, owner/name.")],
    workspace: WORKSPACE = Path("."),
    card: Annotated[
        Path | None,
        typer.Option("--card", help="The dataset card. Default: datasets/<name>.md."),
    ] = None,
    out_dir: Annotated[
        Path | None,
        typer.Option("--out", help="Staging directory. Default: <workspace>/publish."),
    ] = None,
    vectors: Annotated[
        bool, typer.Option("--vectors/--no-vectors", help="Include the embedding column.")
    ] = True,
    message: Annotated[str, typer.Option("--message", help="The commit message.")] = "",
    dry_run: Annotated[
        bool, typer.Option("--dry-run", help="Stage the dataset; upload nothing.")
    ] = False,
    bundle: Annotated[
        Path | None,
        typer.Option("--bundle", help="Publish this sealed bundle's chunks and vectors."),
    ] = None,
    reuse_staged: Annotated[
        bool,
        typer.Option(
            "--reuse-staged",
            help="Upload the staging directory a finished export left, without exporting "
            "again: after an upload that failed.",
        ),
    ] = False,
) -> None:
    """Export a corpus and publish it as a dataset: the data, the sources, and its card.

    The card is a file in git (`datasets/<name>.md`), never written at publish time: it
    states what was measured, and a dataset whose card lives only where it was uploaded
    from cannot be published again. The upload replaces the dataset whole: every file in
    the repository the new export does not write is deleted in the same commit (only
    `.gitattributes` is kept), so neither a stale shard nor an earlier layout is left
    behind. Needs a Hugging Face token
    (`HF_TOKEN` or `huggingface-cli login`). Add the registry files it was built with to
    `registry/published.yaml` (`PROFILES.md` §7).
    """
    import shutil

    name = repo.rsplit("/", 1)[-1]
    card_path = card or Path("datasets") / f"{name}.md"
    if not card_path.is_file():
        err.print(f"[red]{card_path}: no dataset card · write it in datasets/ first[/red]")
        raise typer.Exit(1)
    staged = out_dir or Path(workspace) / "publish" / name
    if reuse_staged:
        # ! fr_jorf's export (2.58M chunks) took over an hour and its upload then failed on
        # one network error (2026-12-12): the export is kept and only the upload is done
        # again. A staging is a finished export's only if it holds its data and sources.
        if not (staged / "data").is_dir() or not (staged / "sources").is_dir():
            err.print(f"[red]{staged}: no finished export to reuse · publish without it[/red]")
            raise typer.Exit(1)
    else:
        if staged.exists():
            shutil.rmtree(staged)
        export_cmd(corpus_id, staged, workspace=workspace, vectors=vectors, bundle=bundle)
    shutil.copyfile(card_path, staged / "README.md")
    if dry_run:
        out.print(f"staged {staged} · nothing uploaded")
        return
    from huggingface_hub import HfApi

    api = HfApi()
    api.create_repo(repo, repo_type="dataset", exist_ok=True)
    written = {p.relative_to(staged).as_posix() for p in staged.rglob("*") if p.is_file()}
    stale = [
        f
        for f in api.list_repo_files(repo, repo_type="dataset")
        if f not in written and f != ".gitattributes"
    ]
    info = api.upload_folder(
        repo_id=repo,
        repo_type="dataset",
        folder_path=str(staged),
        delete_patterns=stale,
        commit_message=message or f"{corpus_id}: {name}",
    )
    if stale:
        out.print(f"[dim]removed {len(stale):,} files the new export does not write[/dim]")
    out.print(f"published {repo} · {info}")


@app.command(name="pull-dataset")
def pull_dataset_cmd(
    corpus_id: CorpusArg,
    source: Annotated[
        str,
        typer.Option("--from", help="The dataset: owner/name on the hub, or a directory."),
    ],
    workspace: WORKSPACE = Path("."),
    generation: Annotated[
        str,
        typer.Option("--generation", help="Its chunk generation. Default: the card's."),
    ] = "",
) -> None:
    """Put a published dataset's chunks and signals back into the workspace, to embed them.

    For a corpus published without embeddings and dropped from this disk. Then `ravel sparse`
    and `ravel queue add`. Refuses a chunk generation the workspace already holds.
    """
    from bundle.pull import PullError, pull_dataset

    spec = CorpusSpec.find(corpus_id)
    local = Path(source)
    if not local.is_dir():
        from huggingface_hub import snapshot_download

        local = Path(workspace) / "pulled" / source.rsplit("/", 1)[-1]
        snapshot_download(
            source,
            repo_type="dataset",
            local_dir=str(local),
            allow_patterns=["data/*", "README.md"],
        )
    try:
        report = pull_dataset(local, workspace, spec.id, generation=generation or None)
    except PullError as exc:
        err.print(f"[red]{spec.id}: {exc}[/red]")
        raise typer.Exit(1) from None
    out.print(
        f"{spec.id} {report.generation}: {report.rows:,} chunks in {report.shards:,} files · "
        f"signals {', '.join(report.signals) or 'none'} · next: ravel sparse, ravel queue add"
    )


@app.command(name="publish-card")
def publish_card_cmd(
    repos: Annotated[list[str], typer.Argument(help="Dataset repositories, owner/name.")],
    message: Annotated[str, typer.Option("--message", help="The commit message.")] = "",
    dry_run: Annotated[
        bool, typer.Option("--dry-run", help="Say what would change; upload nothing.")
    ] = False,
) -> None:
    """Upload only the card (`datasets/<name>.md`) of published datasets, then read it back.

    The data is untouched: a card edited after publishing (a clearer summary, a fixed
    example) goes up without re-exporting the corpus. A card already identical on the Hub
    is skipped; one that does not read back identical fails the command.
    """
    from huggingface_hub import HfApi, hf_hub_download

    api = HfApi()
    failed = False
    for repo in repos:
        name = repo.rsplit("/", 1)[-1]
        path = Path("datasets") / f"{name}.md"
        if not path.is_file():
            err.print(f"[red]{path}: no dataset card[/red]")
            failed = True
            continue
        local = path.read_bytes().replace(b"\r\n", b"\n")
        hub = Path(
            hf_hub_download(repo, "README.md", repo_type="dataset", force_download=True)
        ).read_bytes()
        if hub.replace(b"\r\n", b"\n") == local:
            out.print(f"[dim]{repo}: card unchanged[/dim]")
            continue
        if dry_run:
            out.print(f"{repo}: card would change ({len(hub):,} -> {len(local):,} bytes)")
            continue
        api.upload_file(
            path_or_fileobj=local,
            path_in_repo="README.md",
            repo_id=repo,
            repo_type="dataset",
            commit_message=message or f"card: {name}",
        )
        back = Path(
            hf_hub_download(repo, "README.md", repo_type="dataset", force_download=True)
        ).read_bytes()
        if back != local:
            err.print(f"[red]{repo}: the card read back differs from datasets/{name}.md[/red]")
            failed = True
            continue
        out.print(f"[green]{repo}: card updated[/green] ({len(local):,} bytes)")
    if failed:
        raise typer.Exit(1)


@app.command(name="sparse")
def sparse_cmd(
    corpus_id: CorpusArg,
    workspace: WORKSPACE = Path("."),
    variant: Annotated[str, typer.Option("--variant")] = "default",
    max_features: Annotated[
        int, typer.Option("--max-features", help="Vocabulary size (the sparse width).")
    ] = 20_000,
    vocab: Annotated[
        Path | None,
        typer.Option(
            "--vocab",
            help="Use this vocabulary (an earlier snapshot's corpus.bm25.json) instead of "
            "fitting one. An update must: a delta refuses a changed vocabulary.",
        ),
    ] = None,
) -> None:
    """Fit the corpus BM25 vocabulary and write a sparse vector per chunk.

    CPU only. Reads the chunk shards and writes `corpus.bm25.json` (the vocabulary Vera
    loads) plus one sparse shard per chunk shard. Resumable: a saved vocabulary is reused and
    finished shards are skipped. `ravel bundle build` picks the result up.
    """
    from enrich.sparse_run import build_sparse, locate_sparse
    from runtime.parallel import workers_for
    from runtime.shards import newest_generation

    spec = CorpusSpec.find(corpus_id)
    base = Path(workspace) / "chunks" / spec.id / variant
    chunk_dir = newest_generation(base)
    if chunk_dir is None or not chunk_dir.is_dir():
        err.print(f"[red]no chunks at {base} · run `ravel chunk` first[/red]")
        raise typer.Exit(1)
    out_dir = locate_sparse(workspace, spec.id, variant, chunk_dir.name)

    def show(phase: str, done: int, total: int) -> None:
        out.print(f"[dim]{phase} {done}/{total}[/dim]")

    report = build_sparse(
        chunk_dir,
        out_dir,
        max_features=max_features,
        on_progress=show,
        vocab=vocab,
        workers=workers_for(spec.chunk.workers),
    )
    table = RichTable(show_header=False, box=None)
    table.add_row("sparse", str(report.directory))
    table.add_row(
        "vocabulary", f"{report.dim:,} terms · fitted over {report.documents:,} chunks"
    )
    table.add_row("fitted now", "yes" if report.fitted_now else "no (reused)")
    table.add_row("shards", f"{report.shards} written · {report.skipped} already done")
    table.add_row("rows", f"{report.rows:,}")
    table.add_row("vocab sha256", report.vocab_sha256[:16])
    out.print(table)


@app.command(name="update")
def update_cmd(
    corpus_id: CorpusArg,
    previous: Annotated[
        Path, typer.Option("--from", help="The previous snapshot's workspace.")
    ],
    previous_bundle: Annotated[
        Path, typer.Option("--from-bundle", help="The bundle the database is at.")
    ],
    bundle_dir: Annotated[Path, typer.Option("--out", help="The new bundle, to create.")],
    delta_dir: Annotated[Path, typer.Option("--delta", help="The delta, to create.")],
    workspace: WORKSPACE = Path("."),
    fetch: Annotated[
        bool, typer.Option("--fetch/--no-fetch", help="Fetch the newest edition first.")
    ] = True,
    base_url: Annotated[
        str, typer.Option("--base-url", help="Embed through this endpoint (vLLM, TEI).")
    ] = "",
    concurrency: Annotated[int, typer.Option("--concurrency")] = 0,
    batch_items: Annotated[int, typer.Option("--batch-items")] = 0,
    batch_bytes: Annotated[int, typer.Option("--batch-bytes")] = 0,
    dsn: Annotated[
        str,
        typer.Option(
            "--dsn", help="Apply the delta to this database. Without it, the delta is written."
        ),
    ] = "",
) -> None:
    """A new snapshot of a corpus, as a delta against the one the database holds.

    The same stages a first build runs, in a new workspace, with two differences that make
    an update cost what changed instead of what exists. The BM25 vocabulary is the previous
    snapshot's (`sparse --vocab`): a delta refuses a refit. Every vector whose embed text the
    previous snapshot already embedded is reused (`embed --reuse`), in the same space only.

        fetch -> extract -> chunk -> signals -> sparse --vocab -> embed --reuse
              -> bundle build -> bundle delta -> (db apply, with --dsn)

    Any corpus: what "newest edition" means is the corpus's `fetch:` block (CFR: the newest
    complete edition of each title; Canada: the repository's head; LEGI: the newest dump).
    """
    from enrich.sparse_run import VOCAB_NAME, locate_sparse
    from runtime.shards import newest_generation

    spec = CorpusSpec.find(corpus_id)
    chunks = newest_generation(Path(previous) / "chunks" / spec.id / "default")
    if chunks is None:
        err.print(f"[red]{previous}: no chunks of {spec.id} · not a previous snapshot[/red]")
        raise typer.Exit(1)
    vocab = locate_sparse(previous, spec.id, "default", chunks.name) / VOCAB_NAME
    if not vocab.is_file():
        err.print(
            f"[red]{vocab}: no vocabulary · the previous snapshot was never sparse-built[/red]"
        )
        raise typer.Exit(1)
    if Path(workspace).resolve() == Path(previous).resolve():
        err.print("[red]the new snapshot needs its own workspace (stages append)[/red]")
        raise typer.Exit(2)

    def step(name: str) -> None:
        err.print(f"[bold]update {spec.id}[/bold] · {name}")

    if fetch:
        step("fetch")
        sources_fetch(corpus_id)
    step("extract")
    extract(corpus_id, workspace=workspace)
    step("chunk")
    chunk_cmd(corpus_id, workspace=workspace)
    if _declares_signals(spec):
        step("signals")
        signals_cmd(corpus_id, workspace=workspace)
    step("sparse, with the previous vocabulary")
    sparse_cmd(corpus_id, workspace=workspace, vocab=vocab)
    step("embed, reusing the previous vectors")
    embed_cmd(
        corpus_id,
        workspace=workspace,
        base_url=base_url,
        concurrency=concurrency,
        batch_items=batch_items,
        batch_bytes=batch_bytes,
        reuse=[Path(previous)],
        wait=True,
    )
    step("bundle")
    bundle_build(corpus_id, bundle_dir, workspace=workspace, base_url=base_url)
    step("delta")
    bundle_delta(previous_bundle, bundle_dir, delta_dir)
    if dsn:
        step("apply")
        db_apply(delta_dir, dsn=dsn)


@app.command(name="build")
def build_cmd(
    corpus_id: CorpusArg,
    bundle_dir: Annotated[Path, typer.Option("--out", help="The bundle, to create.")],
    workspace: WORKSPACE = Path("."),
    fetch: Annotated[
        bool, typer.Option("--fetch/--no-fetch", help="Fetch the newest edition first.")
    ] = True,
    base_url: Annotated[
        str, typer.Option("--base-url", help="Embed through this endpoint (vLLM, TEI).")
    ] = "",
    concurrency: Annotated[int, typer.Option("--concurrency")] = 0,
    batch_items: Annotated[int, typer.Option("--batch-items")] = 0,
    batch_bytes: Annotated[int, typer.Option("--batch-bytes")] = 0,
    dsn: Annotated[
        str,
        typer.Option("--dsn", help="Load the bundle into this database, replacing the corpus."),
    ] = "",
    queue: Annotated[
        bool,
        typer.Option(
            "--queue",
            help="Run only the CPU stages, save them, and put the corpus in the workspace's "
            "embed queue for `ravel queue run`. Safe to run for many corpora at once.",
        ),
    ] = False,
    skip_verify: Annotated[
        bool,
        typer.Option(
            "--skip-verify",
            help="Take the endpoint check another corpus passed on the same endpoint, server "
            "definition and model, instead of running it again on the CPU. With none, the "
            "check runs as usual.",
        ),
    ] = False,
) -> None:
    """A corpus from nothing: every stage, from the publisher to a sealed bundle.

        fetch -> extract -> chunk -> signals -> sparse         CPU: parallel-safe
              -> (verify-backend) -> embed                     GPU: one at a time
              -> bundle build -> (load, with --dsn)

    Everything it needs is in git: the corpus's `fetch:` block says where the publisher
    is, its profile and dialect how to read it, its `embed:` block the vector space. A
    stage already done in the workspace is skipped by its own ledger, so a build that
    stopped is resumed by running it again. ! What it fetches is the newest edition, so a
    rebuild is today's law; only a pinned `edition:` reproduces an earlier snapshot. With
    `--base-url`, the endpoint is checked against the reference model before anything is
    embedded through it. A corpus that already has a bundle is updated with `ravel update`.

    ! Several corpora: `build --queue` for each, side by side, then one `ravel queue run
    --follow`. Without `--queue` the embed half waits for the machine's embed lock, so
    parallel builds never embed together (2026-11-29: five did, and stalled vLLM).
    """
    spec = CorpusSpec.find(corpus_id)
    if Path(bundle_dir).exists():
        err.print(f"[red]{bundle_dir} exists · a bundle is sealed once, give a new --out[/red]")
        raise typer.Exit(2)
    # ! Checked before the CPU stages, ✗ at the endpoint check after them: Austria's build
    # ran extract, chunk and signals for an hour and then stopped on a missing key
    # (2026-12-05). The key is read where the endpoint is first asked, which is the end.
    if spec.embed is not None and (base_url or spec.embed.kind == "api"):
        key_env = spec.embed.api_key_env if not base_url else "EMBED_API_KEY"
        if key_env and not os.environ.get(key_env):
            err.print(
                f"[red]${key_env} is not set · the embed endpoint needs it "
                f"(the local vLLM container takes {key_env}=local)[/red]"
            )
            raise typer.Exit(2)

    # Held to the standard before the CPU stages too, for the same reason.
    _standard_run(spec, workspace)

    def step(name: str) -> None:
        err.print(f"[bold]build {spec.id}[/bold] · {name}")

    def prepare() -> None:
        if fetch:
            step("fetch")
            sources_fetch(corpus_id)
        step("extract")
        extract(corpus_id, workspace=workspace)
        step("chunk")
        chunk_cmd(corpus_id, workspace=workspace)
        if _declares_signals(spec):
            step("signals")
            signals_cmd(corpus_id, workspace=workspace)
        step("sparse")
        sparse_cmd(corpus_id, workspace=workspace)

    seal: dict[str, Any] = {
        "bundle_dir": str(Path(bundle_dir).resolve()),
        "workspace": str(Path(workspace).resolve()),
        "base_url": base_url,
        "concurrency": concurrency,
        "batch_items": batch_items,
        "batch_bytes": batch_bytes,
        "dsn": dsn,
    }
    if not queue:
        prepare()
        if skip_verify and base_url:
            _inherit_verified(spec.id, Path(workspace), base_url, step)
        _embed_and_seal(spec.id, step=step, wait=True, **seal)
        return

    from runtime.embed_queue import Busy, Queue

    try:
        with Queue(workspace).prepare(spec.id, seal):
            prepare()
            if skip_verify and base_url:
                _inherit_verified(spec.id, Path(workspace), base_url, step)
            _verify_before_queue(spec.id, Path(workspace), base_url, step)
    except Busy as exc:
        err.print(f"[red]{spec.id} is already preparing or queued in {workspace} · {exc}[/red]")
        raise typer.Exit(1) from exc
    step("saved · queued for embedding (`ravel queue run`)")


def _embed_and_seal(
    corpus_id: str,
    *,
    bundle_dir: str,
    workspace: str,
    base_url: str,
    concurrency: int,
    batch_items: int,
    batch_bytes: int,
    dsn: str,
    step: Callable[[str], None],
    wait: bool,
) -> None:
    """The GPU half of a build: verify -> embed under the embed lock, then bundle -> load."""
    ws = Path(workspace)
    with _embed_slot(f"build {corpus_id}", wait=wait):
        if base_url:
            done = _already_verified(corpus_id, ws, base_url)
            if done is not None:
                when = time.strftime("%H:%M", time.localtime(done["at"]))
                step(f"endpoint verified at {when}, worst cosine {done['worst_cosine']:.5f}")
            else:
                step("verify the endpoint")
                verify_backend_apart(corpus_id, workspace=ws, base_url=base_url)
        step("embed")
        embed_cmd(
            corpus_id,
            workspace=ws,
            base_url=base_url,
            concurrency=concurrency,
            batch_items=batch_items,
            batch_bytes=batch_bytes,
            wait=wait,
        )
    step("bundle")
    bundle_build(corpus_id, Path(bundle_dir), workspace=ws, base_url=base_url)
    if dsn:
        step("load")
        load_cmd(Path(bundle_dir), dsn=dsn, replace=True)


queue_app = typer.Typer(help="The embed queue: corpora whose CPU stages are saved.")
app.add_typer(queue_app, name="queue")


@queue_app.command("add")
def queue_add(
    corpus_id: CorpusArg,
    bundle_dir: Annotated[Path, typer.Option("--out", help="The bundle, to create.")],
    workspace: WORKSPACE = Path("."),
    base_url: Annotated[
        str, typer.Option("--base-url", help="Embed through this endpoint (vLLM, TEI).")
    ] = "",
    concurrency: Annotated[int, typer.Option("--concurrency")] = 0,
    batch_items: Annotated[int, typer.Option("--batch-items")] = 0,
    batch_bytes: Annotated[int, typer.Option("--batch-bytes")] = 0,
    dsn: Annotated[str, typer.Option("--dsn")] = "",
    side: Annotated[
        bool,
        typer.Option(
            "--side",
            help="Into the side lane: embedded only while nothing else is ready "
            "(`queue side`).",
        ),
    ] = False,
) -> None:
    """Queue a corpus whose CPU stages are already saved, without re-running them.

    Checks the newest chunk generation has its sparse vocabulary (and its signals, where
    the profile declares them), then queues it for `ravel queue run`. For a workspace that
    already holds them; a corpus from nothing goes through `build --queue`.
    """
    from enrich.sparse_run import VOCAB_NAME, locate_sparse
    from runtime.embed_queue import Busy, Queue
    from runtime.shards import newest_generation

    spec = CorpusSpec.find(corpus_id)
    ws = Path(workspace)
    if Path(bundle_dir).exists():
        err.print(f"[red]{bundle_dir} exists · a bundle is sealed once, give a new --out[/red]")
        raise typer.Exit(2)
    chunks = newest_generation(ws / "chunks" / spec.id / "default")
    if chunks is None:
        err.print(f"[red]{spec.id}: no chunks in {ws} · run `build --queue`[/red]")
        raise typer.Exit(1)
    missing = []
    if not (locate_sparse(ws, spec.id, "default", chunks.name) / VOCAB_NAME).is_file():
        missing.append("sparse")
    if (
        _declares_signals(spec)
        and not (ws / "signals" / spec.id / "default" / chunks.name).is_dir()
    ):
        missing.append("signals")
    if missing:
        err.print(
            f"[red]{spec.id} {chunks.name}: no {', '.join(missing)} · run `build --queue`[/red]"
        )
        raise typer.Exit(1)
    seal: dict[str, Any] = {
        "bundle_dir": str(Path(bundle_dir).resolve()),
        "workspace": str(ws.resolve()),
        "base_url": base_url,
        "concurrency": concurrency,
        "batch_items": batch_items,
        "batch_bytes": batch_bytes,
        "dsn": dsn,
    }
    _verify_before_queue(
        spec.id, ws, base_url, lambda name: err.print(f"[bold]queue {spec.id}[/bold] · {name}")
    )
    try:
        q = Queue(ws)
        q.add(spec.id, seal)
        if side:
            q.to_side(spec.id)
    except Busy as exc:
        err.print(f"[red]{spec.id} is already preparing or queued · {exc}[/red]")
        raise typer.Exit(1) from exc
    out.print(f"{spec.id} {chunks.name} queued" + (" in the side lane" if side else ""))


@queue_app.command("side")
def queue_side(corpus_id: CorpusArg, workspace: WORKSPACE = Path(".")) -> None:
    """Move a ready corpus to the side lane: embedded only while nothing else is ready.

    For a corpus slow for what it adds. `queue run` embeds it when the queue is empty and,
    before each window, yields to a corpus that became ready; its sealed windows are kept
    and it resumes after (`runtime.embed_queue`).
    """
    from runtime.embed_queue import Queue

    try:
        entry = Queue(workspace).to_side(corpus_id)
    except KeyError as exc:
        err.print(f"[red]{exc.args[0]}[/red]")
        raise typer.Exit(1) from None
    out.print(f"{entry.corpus} moved to the side lane")


@queue_app.command("run")
def queue_run(
    workspace: WORKSPACE = Path("."),
    follow: Annotated[
        bool,
        typer.Option(
            "--follow", help="Keep going while a corpus is still preparing (`build --queue`)."
        ),
    ] = False,
    poll: Annotated[float, typer.Option("--poll", help="Seconds between looks.")] = 30.0,
) -> None:
    """Embed the queue one corpus at a time, oldest first: verify -> embed -> bundle -> load.

    A corpus in the side lane (`queue side`) runs only while nothing is ready, and yields at
    the next batch when something becomes ready, every landed batch kept.

    Holds the machine's embed lock for the whole run. A corpus that fails goes to
    `queue/failed/` with its error and the next one starts; re-queue it with `build
    --queue` (every finished stage is skipped by its ledger).
    """
    from runtime.embed_queue import Entry, Queue

    q = Queue(workspace)
    ahead: dict[str, Any] = {}

    def check_next(current: str) -> None:
        """The next corpus's endpoint check, on the CPU, while this one embeds."""
        for e in q.ready():
            if e.corpus == current or e.corpus in ahead or not e.args.get("base_url"):
                continue
            ws, url = Path(e.args["workspace"]), e.args["base_url"]
            if _already_verified(e.corpus, ws, url) is None:
                err.print(
                    f"[dim]queue · checking {e.corpus}'s endpoint ahead, on the CPU[/dim]"
                )
                ahead[e.corpus] = verify_backend_ahead(e.corpus, workspace=ws, base_url=url)
            return

    def run(entry: Entry) -> None:
        def step(name: str) -> None:
            err.print(f"[bold]queue {entry.corpus}[/bold] · {name}")

        if entry.corpus in ahead:
            ahead.pop(entry.corpus).wait()
        check_next(entry.corpus)

        if Path(entry.args["bundle_dir"]).exists():
            raise RuntimeError(f"{entry.args['bundle_dir']} exists · a bundle is sealed once")
        _embed_and_seal(entry.corpus, step=step, wait=True, **entry.args)

    def event(msg: str) -> None:
        err.print(f"[dim]{time.strftime('%H:%M:%S')} queue · {msg}[/dim]")

    with _embed_slot("queue run", wait=True):
        done, failed = q.drain(run, follow=follow, poll=poll, on_event=event)
    out.print(f"queue: {done} done, {failed} failed")
    if failed:
        raise typer.Exit(1)


@queue_app.command("status")
def queue_status(workspace: WORKSPACE = Path(".")) -> None:
    """What is preparing, waiting, done and failed, and who holds the embed lock."""
    from runtime.embed_queue import (
        Queue,
        default_lock_path,
        describe_holder,
        is_held,
        read_holder,
    )

    q = Queue(workspace)
    lock = default_lock_path()
    table = RichTable(show_header=True, box=None)
    for col in ("state", "corpus", "note"):
        table.add_column(col)
    holder = read_holder(lock) if is_held(lock) else None
    table.add_row("embed lock", "-", describe_holder(holder) if holder else "free")
    for corpus, alive in q.preparing().items():
        table.add_row("preparing", corpus, "running" if alive else "[yellow]stopped[/yellow]")
    for i, e in enumerate(q.ready(), 1):
        when = time.strftime("%m-%d %H:%M", time.localtime(e.ready_at))
        table.add_row(f"ready #{i}", e.corpus, when)
    for e in q.side():
        when = time.strftime("%m-%d %H:%M", time.localtime(e.ready_at))
        table.add_row("side", e.corpus, f"{when} · embeds while nothing is ready")
    for row in q.finished("done"):
        table.add_row("done", row["corpus"], f"{row['seconds'] / 60:.1f} min")
    for row in q.finished("failed"):
        table.add_row("[red]failed[/red]", row["corpus"], row["note"][:120])
    out.print(table)

    marks = RichTable(show_header=True, box=None, title="endpoint checks")
    for col in ("corpus", "verified", "min cosine", "chunks", "at"):
        marks.add_column(col)
    for path in sorted(Path(workspace).glob("state/*/verify-backend.json")):
        corpus = path.parent.name
        note = json.loads(path.read_text(encoding="utf-8"))
        ok = _already_verified(corpus, Path(workspace), note.get("base_url", "")) is not None
        marks.add_row(
            corpus,
            "[green]yes[/green]" if ok else "[yellow]stale, re-check[/yellow]",
            f"{note.get('worst_cosine', 0):.5f}",
            note.get("chunks", ""),
            time.strftime("%m-%d %H:%M", time.localtime(note.get("at", 0))),
        )
    out.print(marks)


@app.command(name="load")
def load_cmd(
    bundle: BundleArg,
    dsn: Annotated[
        str,
        typer.Option(
            "--dsn",
            envvar="DATABASE_URL",
            help="Target Postgres. Falls back to $DATABASE_URL.",
        ),
    ] = "",
    replace: Annotated[
        bool,
        typer.Option("--replace", help="Replace this corpus if it is already loaded."),
    ] = False,
    indexes: Annotated[
        bool, typer.Option("--indexes/--no-indexes", help="Build the indexes after the load.")
    ] = True,
    allow_skipped: Annotated[
        bool,
        typer.Option("--allow-skipped", help="Load although a preflight check could not run."),
    ] = False,
    tolerance: Annotated[
        float,
        typer.Option(
            "--tolerance",
            help="Share of failed documents allowed (the corpus's failure_tolerance).",
        ),
    ] = 0.0,
) -> None:
    """Preflight a sealed bundle, then load it into Postgres, all or nothing.

    One transaction from schema to the count check; the indexes follow it and can be re-run.
    A corpus already in the database is refused unless `--replace`, which removes only that
    corpus. Needs the `load` extra (`uv sync --extra load`).
    """
    import shutil

    from load import LoadError, execute, preflight

    if not dsn:
        err.print("[red]no database: pass --dsn or set DATABASE_URL[/red]")
        raise typer.Exit(2)

    report = preflight(
        bundle, free_bytes=shutil.disk_usage(bundle).free, failure_tolerance=tolerance
    )
    for check in report.checks:
        style = {"ok": "green", "fail": "red", "skipped": "yellow"}[check.status.value]
        out.print(f"[{style}]{check.status.value:<8}[/{style}] {check.name}: {check.detail}")
    if report.failed:
        err.print("[red]preflight failed — this bundle must not be loaded[/red]")
        raise typer.Exit(1)
    if report.skipped and not allow_skipped:
        err.print(
            f"[yellow]{len(report.skipped)} checks could not run "
            f"({', '.join(c.name for c in report.skipped)}); accept the gap with "
            f"--allow-skipped[/yellow]"
        )
        raise typer.Exit(1)

    started: dict[str, float] = {}

    def step(name: str, phase: str) -> None:
        if phase == "start":
            started[name] = time.time()
            err.print(f"[dim]{name} ...[/dim]")
        else:
            err.print(f"[dim]{name} done in {time.time() - started[name]:.1f}s[/dim]")

    def rows(name: str, n: int) -> None:
        if n % 200_000 < 4096:
            err.print(f"[dim]  {name}: {n:,} rows[/dim]", highlight=False)

    try:
        result = execute(
            bundle, dsn, replace=replace, include_indexes=indexes, on_step=step, on_rows=rows
        )
    except LoadError as exc:
        err.print(f"[red]{exc}[/red]")
        err.print(
            "[red]nothing was committed[/red]"
            if exc.step != "indexes"
            else "[yellow]data is committed; only the index build failed — re-run it[/yellow]"
        )
        raise typer.Exit(1) from exc

    summary = RichTable(show_header=False, box=None)
    summary.add_row("corpus", result.corpus_id)
    summary.add_row("replaced", "yes" if result.replaced else "no")
    for name, n in result.rows.items():
        summary.add_row(name, f"{n:,}")
    slow = result.slowest()
    if slow:
        summary.add_row("slowest step", f"{slow[0]}  {slow[1]:.1f}s")
    summary.add_row("elapsed", f"{result.seconds:.1f}s")
    out.print(summary)


@bundle_app.command("build")
def bundle_build(
    corpus_id: CorpusArg,
    bundle_dir: Annotated[Path, typer.Option("--out", help="Bundle directory to create.")],
    workspace: WORKSPACE = Path("."),
    variant: Annotated[str, typer.Option("--variant")] = "default",
    relations: Annotated[
        Path | None, typer.Option("--relations", exists=True, dir_okay=False)
    ] = None,
    status: Annotated[
        Path | None, typer.Option("--status", exists=True, dir_okay=False)
    ] = None,
    quality: Annotated[
        Path | None, typer.Option("--quality", exists=True, dir_okay=False)
    ] = None,
    reference: Annotated[
        bool,
        typer.Option(
            "--reference/--no-reference",
            help="Embed the canary text with the corpus embedder (loads the model).",
        ),
    ] = True,
    reference_device: Annotated[
        str, typer.Option("--reference-device", help="Override the embedder device, e.g. cpu.")
    ] = "",
    base_url: Annotated[
        str,
        typer.Option(
            "--base-url",
            help="Embed the canary text through this endpoint (vLLM, TEI), not in-process.",
        ),
    ] = "",
    sparse: Annotated[
        bool,
        typer.Option(
            "--sparse/--no-sparse",
            help="Include the BM25 vocabulary and sparse vectors `ravel sparse` wrote.",
        ),
    ] = True,
) -> None:
    """Assemble chunks, vectors and sidecars into one sealed bundle.

    Refuses unless every chunk has exactly one vector. Writes nothing the earlier stages did
    not already produce, apart from the manifest and the canary.
    """
    from bundle.build import BundleBuildError, build_bundle
    from embed.run import locate_vectors
    from enrich.sparse_run import VOCAB_NAME, locate_sparse

    spec = CorpusSpec.find(corpus_id)
    sparse_dir: Path | None = None
    if sparse:
        chunk_dir, _ = locate_vectors(spec, workspace=workspace, variant=variant)
        found = locate_sparse(workspace, spec.id, variant, chunk_dir.name)
        if (found / VOCAB_NAME).exists():
            sparse_dir = found
        else:
            err.print(
                f"[yellow]no BM25 vocabulary at {found}: this bundle will have no sparse arm "
                f"and Vera will refuse to start on it · run `ravel sparse {spec.id}`[/yellow]"
            )
    ref: tuple[Any, str] | None = None
    if reference:
        from embed import build_embedder

        assert spec.embed is not None
        cfg = spec.embed.model_copy(
            update={"device": reference_device} if reference_device else {}
        )
        if base_url:
            # The engine that embedded the corpus, ✗ a second copy of the model in this
            # process beside it: one GPU, and the vectors come from the same backend.
            from embed.factory import as_serving

            cfg = as_serving(cfg, base_url)
        text = "Setiap orang wajib menaati ketentuan peraturan perundang-undangan."
        ref = (build_embedder(cfg).embed_queries([text])[0], text)
    try:
        report = build_bundle(
            spec,
            workspace=workspace,
            root=bundle_dir,
            variant=variant,
            relations=relations,
            status=status,
            quality=quality,
            sparse_dir=sparse_dir,
            reference=ref,
        )
    except BundleBuildError as exc:
        err.print(f"[red]{exc}[/red]")
        raise typer.Exit(1) from exc

    summary = RichTable(show_header=False, box=None)
    summary.add_row("bundle", str(report.root))
    summary.add_row("chunks", f"{report.chunks:,}")
    summary.add_row("vectors", f"{report.vectors:,}")
    summary.add_row("sparse vectors", f"{report.sparse:,}")
    summary.add_row("documents", f"{report.documents:,}")
    summary.add_row("failed documents", f"{report.failed:,}")
    for name, n in report.sidecars.items():
        dropped = report.dropped.get(name, 0)
        summary.add_row(
            name, f"{n:,}  [dim]({dropped:,} for documents not in the corpus dropped)[/dim]"
        )
    summary.add_row(
        "canary",
        "written"
        if report.reference
        else "[yellow]not written: preflight will refuse to load this bundle[/yellow]",
    )
    summary.add_row("manifest", report.manifest_sha256[:16])
    out.print(summary)


hardware_app = typer.Typer(help="Batching and device settings for the machine a build runs on.")
app.add_typer(hardware_app, name="hardware")


@hardware_app.command("list")
def hardware_list() -> None:
    """The detected device, every profile, and which one a build here would use."""
    from spec import HardwareRegistry, probe_device

    probe = probe_device()
    registry = HardwareRegistry.load()
    chosen, why = registry.resolve(None, probe)
    out.print(f"device  {probe.name}  ({probe.device}, {probe.vram_gb:g} GB)")
    out.print(f"a build here uses: {why}")
    table = RichTable(show_header=True, header_style="bold")
    for column in ("profile", "items", "bytes", "items x len^2", "measured"):
        table.add_column(column)
    for spec in registry.specs.values():
        rate = spec.measured.get("tokens_per_second") or spec.measured.get("vectors_per_second")
        table.add_row(
            f"{'> ' if spec.id == chosen.id else '  '}{spec.id}",
            str(spec.batch_items),
            f"{spec.batch_bytes:,}",
            f"{spec.batch_square:,}",
            f"{rate:,}" if rate else "[dim]estimate[/dim]",
        )
    out.print(table)


@hardware_app.command("tune")
def hardware_tune(
    corpus_id: CorpusArg,
    workspace: WORKSPACE = Path("."),
    sample: Annotated[int, typer.Option("--sample", help="Chunks to time each rung on.")] = 800,
    write: Annotated[
        bool, typer.Option("--write", help="Save the result to registry/hardware/.")
    ] = False,
) -> None:
    """Measure the batching this machine can take on real chunks, then say what to use.

    Climbs from the estimate, stops at a regression or a memory failure, and backs off one
    rung from a cliff. Needs the model loaded, so it needs the GPU free: do not run it beside
    a build.
    """
    import re

    import yaml

    from chunk import iter_chunk_shards
    from chunk.derive import embed_text
    from embed import build_embedder
    from embed.factory import with_hardware
    from embed.tune import timed_measure, tune
    from spec import default_registry, estimate, probe_device

    spec = CorpusSpec.find(corpus_id)
    if spec.embed is None:
        err.print(f"[red]{spec.id} has no `embed:` section[/red]")
        raise typer.Exit(1)
    probe = probe_device()
    base = estimate(probe)
    from embed.run import profile_named

    registry = default_registry()
    routed = spec.extract.profile == "auto"
    profile = (
        registry.get(spec.extract.profile) if spec.extract.profile and not routed else None
    )
    texts: list[str] = []
    stride = 1
    for index, chunk in enumerate(iter_chunk_shards(workspace, spec.id)):
        if index % stride == 0:
            shown = profile_named(registry, chunk.profile) if routed else profile
            texts.append(embed_text(chunk, shown))
        if len(texts) >= sample:
            break
        if index == 5000 and len(texts) < sample // 4:
            stride = 7  # spread the sample past the first documents
    if len(texts) < 50:
        err.print("[red]fewer than 50 chunks to time on: run `ravel chunk` first[/red]")
        raise typer.Exit(1)

    embedder = build_embedder(with_hardware(spec.embed, base))
    embedder.embed_documents(texts[:16])  # warm up: kernels, allocator
    result = tune(timed_measure(embedder.embed_documents, texts), base)

    table = RichTable(show_header=True, header_style="bold")
    for column in ("scale", "items", "bytes", "items x len^2", "vectors/s"):
        table.add_column(column)
    for t in result.trials:
        table.add_row(
            f"{t.scale:g}x",
            str(t.items),
            f"{t.bytes:,}",
            f"{t.square:,}",
            f"{t.per_second:.1f}" if t.per_second is not None else f"[red]{t.error}[/red]",
        )
    out.print(table)
    best = result.best
    out.print(
        f"use: items {best.batch_items}, bytes {best.batch_bytes:,}, "
        f"square {best.batch_square:,}  {result.note}"
    )
    if write:
        slug = re.sub(r"[^a-z0-9]+", "-", probe.name.lower()).strip("-") or "device"
        document = {
            "id": slug,
            "match": {
                "gpu_contains": [probe.name],
                "vram_gb_max": round(probe.vram_gb + 0.5, 1),
            },
            "batch_items": best.batch_items,
            "batch_bytes": best.batch_bytes,
            "batch_square": best.batch_square,
            "measured": {
                "device": probe.name,
                "vram_gb": probe.vram_gb,
                "model": spec.embed.model,
                "vectors_per_second": round(best.measured.get("vectors_per_second", 0.0), 1),
                "sample_chunks": len(texts),
            },
            "notes": f"measured by `ravel hardware tune`; {result.note}".strip("; "),
        }
        path = Path(__file__).resolve().parents[1] / "registry" / "hardware" / f"{slug}.yaml"
        path.write_text(yaml.safe_dump(document, sort_keys=False), encoding="utf-8")
        out.print(f"[green]wrote {path}[/green]")


@app.command(name="verify-backend")
def verify_backend_cmd(
    corpus_id: CorpusArg,
    workspace: WORKSPACE = Path("."),
    base_url: Annotated[
        str,
        typer.Option(
            "--base-url", help="Serving endpoint to check, e.g. a vLLM or TEI server."
        ),
    ] = "",
    api_key_env: Annotated[str, typer.Option("--api-key-env")] = "EMBED_API_KEY",
    sample: Annotated[int, typer.Option("--sample", help="Chunks to compare on.")] = 64,
    min_cosine: Annotated[float, typer.Option("--min-cosine")] = 0.999,
    device: Annotated[
        str,
        typer.Option("--device", help="Where the reference runs: cpu, cuda, or the corpus's."),
    ] = "",
) -> None:
    """Check that a serving engine produces the vectors the corpus's model declares.

    Embeds real chunk text and some questions through the endpoint and through the
    reference `transformers` implementation, and exits non-zero if they disagree. Run it
    before building a corpus on vLLM, TEI or a hosted endpoint: the ways those differ from
    the reference (pooling, end-of-text token, padding, truncation) all return well-formed
    vectors of the right width.
    """
    from embed import build_embedder
    from embed.verify import compare_backends, sample_chunk_texts

    spec = CorpusSpec.find(corpus_id)
    if spec.embed is None:
        err.print(f"[red]{spec.id} has no `embed:` section[/red]")
        raise typer.Exit(1)
    serving_cfg = spec.embed
    if base_url:
        from embed.factory import as_serving

        serving_cfg = as_serving(serving_cfg, base_url, api_key_env)
    if serving_cfg.kind == "local":
        err.print(
            "[red]this corpus embeds locally; pass --base-url to check a serving endpoint[/red]"
        )
        raise typer.Exit(1)
    reference_cfg = spec.embed.model_copy(
        update={"kind": "local", "base_url": None, **({"device": device} if device else {})}
    )
    # Shortest first: batches of like length pad little, which is most of the CPU's time.
    texts = sorted(sample_chunk_texts(spec, workspace, sample), key=len)
    queries = [
        "Siapa yang berwenang menetapkan tarif retribusi?",
        "Apa sanksi bagi yang tidak membayar pajak daerah?",
        "Berapa lama jangka waktu pengajuan keberatan?",
    ]
    # ! A check whose reference sat on the card beside a running embed hung vLLM
    # (2026-11-29), so one on the GPU holds the embed lock. On the CPU it only sends 67
    # texts to the endpoint, and runs beside an embed: the next corpus is checked while the
    # current one embeds, and the GPU never waits for it.
    on_gpu = (reference_cfg.device or "").startswith("cuda")
    started = time.time()
    slot = (
        _embed_slot(f"verify-backend {spec.id}", wait=False)
        if on_gpu
        else contextlib.nullcontext()
    )
    with slot:
        result = compare_backends(
            build_embedder(serving_cfg),
            build_embedder(reference_cfg),
            texts,
            queries,
            floor=min_cosine,
        )
    out.print(result.describe())
    err.print(f"[dim]checked in {time.time() - started:.0f}s[/dim]")
    if result.passed and base_url:
        _record_verified(
            spec.id, Path(workspace), base_url, result.min_cosine, serving_cfg.model
        )
    if not result.passed:
        err.print(f"[red]worst: {result.worst_text!r}[/red]")
        err.print(
            "[red]this endpoint is not the model the manifest declares · check its pooling, "
            "end-of-text handling, padding side and truncation[/red]"
        )
        raise typer.Exit(1)


def _declares_signals(spec: CorpusSpec) -> bool:
    """! `signals` refuses a profile that declares none, so `build` and `update` skip the
    stage for one: called anyway, it stopped the id_reg_markdown build after its chunks,
    with nothing embedded (2026-11-29)."""
    return default_registry().get(spec.extract.profile).spec.signals is not None


SERVER_FILE = Path(__file__).resolve().parents[1] / "docker" / "compose.vllm.yml"
"""What the local embedding server is: image digest, flags. A passed check stands until it,
the served model or the corpus's chunks change; a rest in between does not undo it."""


def _verified_path(corpus_id: str, workspace: Path) -> Path:
    return Path(workspace) / "state" / corpus_id / "verify-backend.json"


def _chunk_generation(corpus_id: str, workspace: Path) -> str:
    from runtime.shards import newest_generation

    gen = newest_generation(Path(workspace) / "chunks" / corpus_id / "default")
    return gen.name if gen is not None else ""


def _server_identity() -> str:
    import hashlib

    try:
        return hashlib.sha256(SERVER_FILE.read_bytes()).hexdigest()[:16]
    except OSError:
        return ""


def _record_verified(
    corpus_id: str, workspace: Path, base_url: str, worst: float, model: str
) -> None:
    path = _verified_path(corpus_id, workspace)
    path.parent.mkdir(parents=True, exist_ok=True)
    note = {
        "base_url": base_url,
        "server": _server_identity(),
        "model": model,
        "chunks": _chunk_generation(corpus_id, workspace),
        "worst_cosine": worst,
        "at": time.time(),
    }
    path.write_text(json.dumps(note, indent=2), encoding="utf-8")


def _already_verified(corpus_id: str, workspace: Path, base_url: str) -> dict[str, Any] | None:
    """The passed check for this endpoint, this server definition and these chunks."""
    try:
        note: dict[str, Any] = json.loads(
            _verified_path(corpus_id, workspace).read_text(encoding="utf-8")
        )
    except OSError, ValueError:
        return None
    same = (
        note.get("base_url") == base_url
        and note.get("server") == _server_identity()
        and note.get("chunks") == _chunk_generation(corpus_id, workspace)
    )
    return note if same else None


def _inherit_verified(
    corpus_id: str, workspace: Path, base_url: str, step: Callable[[str], None]
) -> None:
    """`build --skip-verify`: this corpus's endpoint check, taken from another corpus's.

    ! The check proves the *endpoint* serves the declared model, and every corpus on one
    endpoint, one server definition and one model asks it the same question: rerunning it
    per corpus cost a CPU-bound reference model each time, and on 2026-12-13 one starved the
    search engine's embedder for ~15 minutes. Taken only on all three matching, recorded
    under this corpus with where it came from (`from`), so the queue's own checks pass it.
    Chunks are this corpus's: the record is stale, as any other, when they are rebuilt.
    With no such check, nothing is recorded and the check runs as before.
    """
    if _already_verified(corpus_id, workspace, base_url) is not None:
        return
    spec = CorpusSpec.find(corpus_id)
    model = spec.embed.model if spec.embed is not None else None
    server = _server_identity()
    for path in sorted(Path(workspace).glob("state/*/verify-backend.json")):
        try:
            note: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
        except OSError, ValueError:
            continue
        if (
            path.parent.name != corpus_id
            and note.get("base_url") == base_url
            and note.get("server") == server
            and model is not None
            and note.get("model") == model
        ):
            mine = _verified_path(corpus_id, workspace)
            mine.parent.mkdir(parents=True, exist_ok=True)
            inherited = {
                **note,
                "chunks": _chunk_generation(corpus_id, workspace),
                "from": path.parent.name,
            }
            mine.write_text(json.dumps(inherited, indent=2), encoding="utf-8")
            when = time.strftime("%m-%d %H:%M", time.localtime(note["at"]))
            step(f"endpoint check taken from {path.parent.name} ({when}), not rerun")
            return
    step("no passed check on this endpoint, server and model · checking as usual")


def _verify_before_queue(
    corpus_id: str, workspace: Path, base_url: str, step: Callable[[str], None]
) -> None:
    """! A corpus joins the queue verified and marked: its CPU stages saved, then the
    endpoint check (CPU, ~1 min), so the embed starts the moment the GPU is free. Before,
    corpora sat checked but unqueued while the GPU idled (2026-11-29)."""
    if not base_url:
        return
    done = _already_verified(corpus_id, workspace, base_url)
    if done is not None:
        step(f"endpoint already verified, min cosine {done['worst_cosine']:.5f}")
        return
    step("verify the endpoint (CPU), then queue")
    verify_backend_apart(corpus_id, workspace=workspace, base_url=base_url)


def verify_backend_ahead(corpus_id: str, *, workspace: Path, base_url: str) -> Any:
    """Start the endpoint check for a corpus in the background, on the CPU (a Popen)."""
    import subprocess

    from runtime.embed_queue import HELD_ENV

    argv = [
        sys.executable,
        "-c",
        "from cli import app; app()",
        "verify-backend",
        corpus_id,
        "--workspace",
        str(workspace),
        "--base-url",
        base_url,
        "--device",
        "cpu",
    ]
    return subprocess.Popen(argv, env={**os.environ, HELD_ENV: "1"})


def verify_backend_apart(corpus_id: str, *, workspace: Path, base_url: str) -> None:
    """`verify-backend` in a process of its own, for `build`.

    ! The reference model it loads stays on the GPU for as long as its process lives: torch
    keeps the CUDA context and its cached blocks after the model is collected. In `build`
    that was the embed's process, so 2.7 GB of an 8 GB card sat beside the serving engine
    for the whole run (measured on eu_lex, 2026-11-29) and pushed it into system memory. A
    child process returns all of it when it exits.

    ! And on the CPU. On the card beside the serving engine, two checks at once hung vLLM
    mid-request: 5.1 + 2.0 + the desktop's 1.4 GB is more than the card, and its engine
    stopped with requests waiting (2026-11-29). The reference is 64 texts; the CPU is fast
    enough, and its float32 is a stricter reference than the card's float16.
    """
    import subprocess

    argv = [
        sys.executable,
        "-c",
        "from cli import app; app()",
        "verify-backend",
        corpus_id,
        "--workspace",
        str(workspace),
        "--base-url",
        base_url,
        "--device",
        "cpu",
    ]
    from runtime.embed_queue import HELD_ENV

    # The caller holds the embed lock; the child must not wait on its own parent.
    env = {**os.environ, HELD_ENV: "1"}
    if subprocess.run(argv, check=False, env=env).returncode != 0:
        raise typer.Exit(1)


@contextlib.contextmanager
def _embed_slot(what: str, *, wait: bool) -> Iterator[None]:
    """The machine's embed lock, as a CLI step: refused loudly, or waited for."""
    from runtime.embed_queue import Busy, describe_holder, embed_lock

    def told(holder: dict[str, Any] | None) -> None:
        err.print(
            f"[yellow]waiting for the embed lock · {describe_holder(holder or {})}[/yellow]"
        )

    with contextlib.ExitStack() as stack:
        try:
            stack.enter_context(embed_lock(what, wait=wait, on_wait=told))
        except Busy as exc:
            err.print(
                f"[red]another embed is running · {describe_holder(exc.holder)} · one at a "
                f"time on a machine: pass --wait, or queue it (`ravel build --queue`)[/red]"
            )
            raise typer.Exit(1) from exc
        yield


sync_app = typer.Typer(help="Mirror a workspace to and from a remote URI.")
app.add_typer(sync_app, name="sync")


@sync_app.command("pull")
def sync_pull(
    corpus_id: CorpusArg,
    remote: Annotated[str, typer.Option("--remote", envvar="RAVEL_REMOTE")],
    workspace: WORKSPACE = Path("."),
) -> None:
    """Download what a resumed run needs. Never overwrites local files or a local ledger."""
    from runtime.sync import RemoteMirror

    mirror = RemoteMirror(workspace, remote)
    report = mirror.pull()
    ledger = mirror.pull_ledger(corpus_id)
    out.print(
        f"pulled {report.files:,} files ({report.bytes / 1e6:.1f} MB), "
        f"{report.skipped:,} already here" + (", ledger restored" if ledger else "")
    )


@sync_app.command("push")
def sync_push(
    corpus_id: CorpusArg,
    remote: Annotated[str, typer.Option("--remote", envvar="RAVEL_REMOTE")],
    workspace: WORKSPACE = Path("."),
) -> None:
    """Upload every sealed artifact the remote lacks, then the ledger snapshot."""
    from runtime.sync import RemoteMirror

    mirror = RemoteMirror(workspace, remote)
    report = mirror.push()
    mirror.push_ledger(corpus_id)
    out.print(
        f"pushed {report.files:,} files ({report.bytes / 1e6:.1f} MB), "
        f"{report.skipped:,} already there"
    )


@db_app.command("prepare")
def db_prepare(
    bundle: BundleArg,
    dsn: Annotated[
        str,
        typer.Option(
            "--dsn", envvar="DATABASE_URL", help="Target Postgres. Falls back to $DATABASE_URL."
        ),
    ] = "",
    replace: Annotated[
        bool, typer.Option("--replace", help="Replace this corpus if it is already loaded.")
    ] = False,
    rows_per_cluster: Annotated[
        int,
        typer.Option(
            "--rows-per-cluster", help="Routing granularity: servable rows per cluster."
        ),
    ] = 2000,
    tolerance: Annotated[
        float,
        typer.Option(
            "--tolerance", help="Share of failed source documents the bundle may carry."
        ),
    ] = 0.0,
    vocabulary_to: Annotated[
        Path | None,
        typer.Option(
            "--vocabulary-to", help="Copy the BM25 vocabulary here, where the engine reads it."
        ),
    ] = None,
    index_workers: Annotated[
        int,
        typer.Option(
            "--index-workers",
            help="Index builds at once. Each may take maintenance_work_mem; raise it "
            "only where memory allows.",
        ),
    ] = 3,
    text_index: Annotated[
        bool,
        typer.Option(
            "--text-index/--no-text-index",
            help="Build the RUM index on tsv. Only Vera's text arm reads it, at "
            "TEXT_WEIGHT > 0.",
        ),
    ] = True,
) -> None:
    """Preflight, place, load, index and verify: a bundle in, a database ready to serve out.

    The one process both Ravel and Vera use to make a database ready. It reports ready only
    when the database itself says so (`verify`), and exits non-zero otherwise.
    """
    from db import PrepareError, prepare

    if not dsn:
        err.print("[red]no database: pass --dsn or set DATABASE_URL[/red]")
        raise typer.Exit(2)

    started: dict[str, float] = {}

    def step(name: str, phase: str) -> None:
        if phase == "start":
            started[name] = time.time()
        else:
            err.print(f"[dim]{name} {time.time() - started[name]:.1f}s[/dim]")

    def rows(name: str, n: int) -> None:
        if n % 400_000 < 4096:
            err.print(f"[dim]  {name}: {n:,} rows[/dim]", highlight=False)

    try:
        result = prepare(
            bundle,
            dsn,
            replace=replace,
            rows_per_cluster=rows_per_cluster,
            tolerance=tolerance,
            vocabulary_to=vocabulary_to,
            on_step=step,
            on_rows=rows,
            on_note=lambda m: err.print(f"[dim]{m}[/dim]"),
            index_workers=index_workers,
            text_index=text_index,
        )
    except PrepareError as exc:
        err.print(f"[red]{exc}[/red]")
        raise typer.Exit(1) from exc

    summary = RichTable(show_header=False, box=None)
    summary.add_row("corpus", result.corpus_id)
    for name, seconds in result.seconds.items():
        summary.add_row(name, f"{seconds:.1f}s")
    for name, n in result.ready.items():
        summary.add_row(name, f"{n:,}")
    summary.add_row("applied", ", ".join(result.accelerators.applied))
    for name, why in result.accelerators.skipped.items():
        summary.add_row("[yellow]skipped[/yellow]", f"{name}: {why}")
    if result.vocabulary:
        summary.add_row("vocabulary", str(result.vocabulary))
    out.print(summary)
    out.print("[green]ready[/green]")


@db_app.command("image")
def db_image(
    bundle: BundleArg,
    target: Annotated[Path, typer.Option("--out", help="Where to write the packed database.")],
    password: Annotated[
        str,
        typer.Option(
            "--password", envvar="RAVEL_DB_PASSWORD", help="The database role's password."
        ),
    ],
    postgres_image: Annotated[
        str,
        typer.Option("--postgres-image", help="The Postgres image the data directory is for."),
    ] = "vera-db:pg16-rum-bm25",
    user: Annotated[str, typer.Option("--user")] = "vera",
    database: Annotated[str, typer.Option("--database")] = "vera",
    rows_per_cluster: Annotated[int, typer.Option("--rows-per-cluster")] = 2000,
    tolerance: Annotated[float, typer.Option("--tolerance")] = 0.0,
) -> None:
    """Build the database once and pack it: prepare in a throw-away Postgres, then tar its data.

    The snapshot is only valid for the Postgres image it was built with, and records it.
    """
    from db.image import ImageError, build_image

    try:
        result = build_image(
            bundle,
            target,
            postgres_image=postgres_image,
            user=user,
            password=password,
            database=database,
            rows_per_cluster=rows_per_cluster,
            tolerance=tolerance,
            on_note=lambda m: err.print(f"[dim]{m}[/dim]"),
        )
    except ImageError as exc:
        err.print(f"[red]{exc}[/red]")
        raise typer.Exit(1) from exc
    summary = RichTable(show_header=False, box=None)
    summary.add_row("snapshot", str(result.path))
    summary.add_row("size", f"{result.bytes / 1e9:.1f} GB")
    summary.add_row("sha256", result.sha256[:16])
    for name, seconds in result.seconds.items():
        summary.add_row(name, f"{seconds:.1f}s")
    out.print(summary)


@db_app.command("attach")
def db_attach(
    snapshot: Annotated[Path, typer.Argument(help="A snapshot written by `ravel db image`.")],
    volume: Annotated[
        str, typer.Option("--volume", help="A new Docker volume to unpack into.")
    ],
    password: Annotated[
        str, typer.Option("--password", envvar="RAVEL_DB_PASSWORD", help="The role's password.")
    ],
    postgres_image: Annotated[
        str | None, typer.Option("--postgres-image", help="Default: the one it was built with.")
    ] = None,
    verify: Annotated[bool, typer.Option("--verify/--no-verify")] = True,
) -> None:
    """Unpack a packed database into a new volume and check it is ready."""
    from db.image import ImageError, attach_image

    try:
        result = attach_image(
            snapshot,
            volume=volume,
            postgres_image=postgres_image,
            password=password,
            verify=verify,
            on_note=lambda m: err.print(f"[dim]{m}[/dim]"),
        )
    except ImageError as exc:
        err.print(f"[red]{exc}[/red]")
        raise typer.Exit(1) from exc
    summary = RichTable(show_header=False, box=None)
    summary.add_row("volume", volume)
    for name, seconds in result.seconds.items():
        summary.add_row(name, f"{seconds:.1f}s")
    out.print(summary)
    out.print("[green]attached[/green]" + (" and verified ready" if verify else ""))


@bundle_app.command("delta")
def bundle_delta(
    old: Annotated[Path, typer.Argument(help="The bundle the database is at.")],
    new: Annotated[Path, typer.Argument(help="The bundle it should be at.")],
    target: Annotated[Path, typer.Option("--out", help="A new directory for the delta.")],
) -> None:
    """Derive the change between two sealed bundles: what to remove, what to add.

    Refuses bundles built by different recipes (their vectors are not comparable).
    """
    from db import DeltaError, build_delta

    try:
        report = build_delta(old, new, target)
    except DeltaError as exc:
        err.print(f"[red]{exc}[/red]")
        raise typer.Exit(1) from exc
    summary = RichTable(show_header=False, box=None)
    summary.add_row("delta", str(report.out))
    summary.add_row("from", report.parent[:16])
    summary.add_row("to", report.child[:16])
    summary.add_row(
        "documents",
        f"+{report.added_docs:,}  -{report.removed_docs:,}  "
        f"({report.replaced_docs:,} replace a source) of {report.unchanged_docs:,} kept",
    )
    summary.add_row("chunks", f"+{report.added_chunks:,}  -{report.removed_chunks:,}")
    summary.add_row(
        "derived rows replaced",
        f"status {report.reset_status:,}, relations {report.reset_relations:,}",
    )
    out.print(summary)


def _bundle_embed(corpus_id: str, base_url: str, api_key_env: str):  # type: ignore[no-untyped-def]
    """The corpus's document embedder as `texts -> float32[n, dim]`, longest first in
    batches of 16; through `base_url` (vLLM, TEI) when one is given."""
    from embed import build_embedder

    cfg = CorpusSpec.find(corpus_id).embed
    if cfg is None:
        err.print(f"[red]{corpus_id} has no embed section[/red]")
        raise typer.Exit(1)
    if base_url:
        from embed.factory import as_serving

        cfg = as_serving(cfg, base_url, api_key_env)
    elif cfg.hardware != "none":
        from embed.factory import with_hardware
        from spec import HardwareRegistry

        hw, _why = HardwareRegistry.load().resolve(cfg.hardware or None)
        cfg = with_hardware(cfg, hw)
    embedder = build_embedder(cfg)

    def embed(texts: list[str]):  # type: ignore[no-untyped-def]
        import numpy as np

        order = sorted(range(len(texts)), key=lambda i: len(texts[i]), reverse=True)
        res = np.empty((len(texts), embedder.spec.dim), dtype=np.float32)
        for b in range(0, len(order), 16):
            idx = order[b : b + 16]
            res[idx] = embedder.embed_documents([texts[i] for i in idx])
        return res

    return embed


@bundle_app.command("stats")
def bundle_stats_cmd(path: BundleArg) -> None:
    """The numbers a dataset card states: chunks, tokens, fill rates, units, years."""
    from bundle.stats import bundle_stats

    s = bundle_stats(path)
    table = RichTable(show_header=False, box=None)
    table.add_row("chunks", f"{s.chunks:,}  [dim]{s.shards} shards[/dim]")
    table.add_row("documents", f"{s.docs:,}")
    table.add_row("identifiers", f"{s.identifiers:,} distinct")
    table.add_row("tokens", f"{s.tokens:,}")
    table.add_row(
        "per chunk", f"median {s.median:,} · p90 {s.p90:,} · p99 {s.p99:,} · max {s.max:,}"
    )
    table.add_row("over 4,096", f"{s.over_4096:,}  [dim]over 8,192: {s.over_8192:,}[/dim]")
    table.add_row("split parts", f"{s.split_parts:,}")
    if s.years:
        table.add_row("years", f"{s.years[0]}-{s.years[1]}")
    for column, rate in s.filled.items():
        table.add_row(f"filled {column}", f"{rate:.1%}")
    for title, top in (
        ("regulation_type", s.regulation_type),
        ("unit", s.units),
        ("kind", s.kinds),
    ):
        if top:
            table.add_row(title, " · ".join(f"{k} {v:,}" for k, v in top))
    out.print(table)


@bundle_app.command("recheck")
def bundle_recheck(
    path: BundleArg,
    corpus_id: Annotated[str, typer.Option("--corpus", help="Corpus whose embedder to use.")],
    rows: Annotated[int, typer.Option("--rows", help="Random chunks to re-embed.")] = 8,
    seed: Annotated[int, typer.Option("--seed")] = 11,
    base_url: Annotated[
        str, typer.Option("--base-url", help="Embed through this OpenAI-compatible endpoint.")
    ] = "",
    api_key_env: Annotated[str, typer.Option("--api-key-env")] = "EMBED_API_KEY",
) -> None:
    """Re-embed random chunks from the profile's text recipe; compare with stored vectors.

    The check before a card is published (`ADDING_A_SOURCE.md` §12). Exits 1 below the
    cosine the relabel check demands, or when no sampled chunk has a stored vector.
    """
    from bundle.stats import REPRODUCE, recheck_bundle
    from bundle.writer import read_bundle
    from spec import default_registry

    document = read_bundle(path)
    profile = default_registry().get(str(document["profile_ref"]))
    found = recheck_bundle(
        path, profile, _bundle_embed(corpus_id, base_url, api_key_env), rows=rows, seed=seed
    )
    for _id, identifier, cos in found.rows:
        colour = "green" if cos >= REPRODUCE else "red"
        out.print(f"[{colour}]{cos:.5f}[/{colour}]  {identifier}")
    if not found.ok:
        err.print(
            f"[red]lowest cosine {found.lowest:.5f} < {REPRODUCE}, or nothing checked[/red]"
        )
        raise typer.Exit(1)
    out.print(f"{len(found.rows)} rows reproduce, lowest cosine {found.lowest:.5f}")


@bundle_app.command("relabel")
def bundle_relabel(
    source: Annotated[Path, typer.Argument(help="The sealed bundle to relabel.")],
    target: Annotated[Path, typer.Option("--out", help="A new directory for the result.")],
    corpus_id: Annotated[str, typer.Option("--corpus", help="Corpus whose embedder to use.")],
    profile_ref: Annotated[
        str | None, typer.Option("--profile", help="Profile ref; default: newest of its id.")
    ] = None,
    dry_run: Annotated[bool, typer.Option("--dry-run", help="Count, write nothing.")] = False,
    base_url: Annotated[
        str,
        typer.Option(
            "--base-url",
            help="Re-embed through this OpenAI-compatible endpoint (vLLM, TEI) instead of the "
            "corpus's backend. The stored-vector check still decides whether it may.",
        ),
    ] = "",
    api_key_env: Annotated[str, typer.Option("--api-key-env")] = "EMBED_API_KEY",
) -> None:
    """Apply a newer profile's text label rules to a built bundle; re-embed only what changed.

    Refuses an embedder that does not reproduce the bundle's stored vectors.
    """
    from bundle.relabel import RelabelError, plan_relabel, relabel_bundle
    from bundle.writer import read_bundle
    from spec import default_registry

    document = read_bundle(source)
    registry = default_registry()
    profile = registry.get(profile_ref or str(document["profile_ref"]).split("@")[0])
    if dry_run:
        changes = plan_relabel(source, profile)
        out.print(f"{len(changes):,} chunks would be relabelled by {profile.ref}")
        return
    embed = _bundle_embed(corpus_id, base_url, api_key_env)

    try:
        report = relabel_bundle(source, target, profile, embed, on_note=err.print)
    except RelabelError as exc:
        err.print(f"[red]{exc}[/red]")
        raise typer.Exit(1) from exc
    out.print(
        f"{report.changed:,} chunks relabelled · {len(report.shards)} shards rewritten · "
        f"{report.parent[:16]} -> {report.child[:16]} · {target}"
    )


@db_app.command("relabel")
def db_relabel(
    bundle: Annotated[Path, typer.Argument(help="A bundle written by `bundle relabel`.")],
    dsn: Annotated[str, typer.Option("--dsn", envvar="DATABASE_URL")],
) -> None:
    """Apply a relabelled bundle to the database serving its parent, in one transaction."""
    from db.relabel import RelabelApplyError, apply_relabel

    try:
        r = apply_relabel(bundle, dsn, on_note=err.print)
    except RelabelApplyError as exc:
        err.print(f"[red]{exc}[/red]")
        raise typer.Exit(1) from exc
    out.print(
        f"{r.corpus_id}: {'already at' if r.already else f'{r.rows:,} chunks relabelled,'} "
        f"{r.child[:16]} (from {r.parent[:16]})"
    )


@db_app.command("parents")
def db_parents(
    corpus_id: Annotated[str, typer.Argument(help="The corpus id in corpus_meta.")],
    dsn: Annotated[
        str,
        typer.Option(
            "--dsn",
            envvar="DATABASE_URL",
            help="The prepared database. Falls back to $DATABASE_URL.",
        ),
    ] = "",
    parents: Annotated[
        int,
        typer.Option("--parents", help="Parent centroids to fit; 0 = the square root of k."),
    ] = 0,
) -> None:
    """Fit the parent level of two-level routing over this database's clusters.

    `db prepare` does this itself; this is for a database prepared before it did, or to
    refit after a re-cluster. Re-run `db calibrate` afterwards if the clusters changed.
    """
    import psycopg

    from db.routing import build_parents

    if not dsn:
        err.print("[red]no database: pass --dsn or set DATABASE_URL[/red]")
        raise typer.Exit(2)
    with psycopg.connect(dsn) as conn:
        result = build_parents(conn, corpus_id, parents=parents)
    if result is None:
        out.print(
            "[yellow]too few clusters for a parent level: the engine scans them all[/yellow]"
        )
    else:
        out.print(
            f"[green]{result.parents} parents over {result.leaves:,} leaves[/green] "
            f"(largest parent holds {result.largest})"
        )


@db_app.command("calibrate")
def db_calibrate(
    corpus_id: CorpusArg,
    queries: Annotated[
        Path,
        typer.Option(
            "--queries",
            help="Labelled questions (the eval set's format): in-domain and out_of_domain.",
        ),
    ],
    dsn: Annotated[
        str,
        typer.Option(
            "--dsn",
            envvar="DATABASE_URL",
            help="The prepared database. Falls back to $DATABASE_URL.",
        ),
    ] = "",
    margin: Annotated[
        float, typer.Option("--margin", help="Below the lowest in-domain similarity seen.")
    ] = 0.02,
    dry_run: Annotated[
        bool, typer.Option("--dry-run", help="Measure and report; write nothing.")
    ] = False,
) -> None:
    """Measure the domain gate's floor on this database's clusters; record it in corpus_meta.

    Queries are embedded with the corpus's own embedder, exactly as the engine embeds them.
    Re-run after a re-cluster: the floor belongs to the clusters it was measured on.
    """
    import psycopg

    from db import CalibrationError, calibrate_gate, load_cases
    from embed import build_embedder

    if not dsn:
        err.print("[red]no database: pass --dsn or set DATABASE_URL[/red]")
        raise typer.Exit(2)
    spec = CorpusSpec.find(corpus_id)
    if spec.embed is None:
        err.print(f"[red]{spec.id} has no `embed:` section[/red]")
        raise typer.Exit(1)
    embedder = build_embedder(spec.embed)
    try:
        with psycopg.connect(dsn) as conn:
            result = calibrate_gate(
                conn,
                spec.id,
                load_cases(str(queries)),
                embedder.embed_queries,
                margin=margin,
                foreign=spec.gate.foreign,
                write=not dry_run,
            )
    except CalibrationError as exc:
        err.print(f"[red]{exc}[/red]")
        raise typer.Exit(1) from exc
    out.print(
        f"centroid floor [bold]{result.centroid_floor:.2f}[/bold] "
        f"(lowest real question {result.lowest_in_domain:.3f}, margin {result.margin}) · "
        f"real refused 0/{result.in_domain} · off-topic refused "
        f"{result.off_topic_refused}/{result.out_of_domain} · AUC {result.auc:.3f} · "
        f"{result.clusters:,} clusters · {len(result.foreign)} foreign jurisdictions"
    )
    out.print(
        "[yellow]dry run: nothing written[/yellow]"
        if dry_run
        else "[green]recorded in corpus_meta.gate[/green]"
    )


@db_app.command("currency")
def db_currency(
    corpus_id: CorpusArg,
    sidecars: Annotated[
        Path,
        typer.Option(
            "--from", exists=True, file_okay=False, help="Where `ravel currency` wrote them."
        ),
    ],
    dsn: Annotated[
        str,
        typer.Option(
            "--dsn", envvar="DATABASE_URL", help="The database. Falls back to $DATABASE_URL."
        ),
    ] = "",
) -> None:
    """Replace a loaded corpus's `doc_status` and `doc_relations`, nothing else
    (`load/currency.py`). One transaction; refused if a row names a document not loaded."""
    from load.currency import load_currency

    if not dsn:
        err.print("[red]no database: pass --dsn or set DATABASE_URL[/red]")
        raise typer.Exit(2)
    try:
        r = load_currency(sidecars, dsn, CorpusSpec.find(corpus_id).id)
    except ValueError as exc:
        err.print(f"[red]{exc}[/red]")
        raise typer.Exit(1) from exc
    out.print(
        f"{r.corpus_id}: doc_status {r.removed_status:,} → {r.status:,} · doc_relations "
        f"{r.removed_relations:,} → {r.relations:,}"
    )


@db_app.command("pages")
def db_pages(
    corpus_id: CorpusArg,
    parquet: Annotated[
        Path, typer.Option("--from", exists=True, dir_okay=False, help="doc_pages.parquet")
    ],
    dsn: Annotated[
        str,
        typer.Option(
            "--dsn", envvar="DATABASE_URL", help="The database. Falls back to $DATABASE_URL."
        ),
    ] = "",
) -> None:
    """Replace a loaded corpus's `doc_pages`, nothing else (`load/pages.py`)."""
    from load.pages import load_pages

    if not dsn:
        err.print("[red]no database: pass --dsn or set DATABASE_URL[/red]")
        raise typer.Exit(2)
    try:
        removed, loaded = load_pages(parquet, dsn, CorpusSpec.find(corpus_id).id)
    except ValueError as exc:
        err.print(f"[red]{exc}[/red]")
        raise typer.Exit(1) from exc
    out.print(f"{corpus_id}: doc_pages {removed:,} → {loaded:,}")


@db_app.command("references")
def db_references(
    corpus_id: CorpusArg,
    parquet: Annotated[
        Path, typer.Option("--from", exists=True, dir_okay=False, help="chunk_refs.parquet")
    ],
    dsn: Annotated[
        str,
        typer.Option(
            "--dsn", envvar="DATABASE_URL", help="The database. Falls back to $DATABASE_URL."
        ),
    ] = "",
) -> None:
    """Replace a loaded corpus's `chunk_refs`, nothing else (`load/references.py`)."""
    from load.references import load_references

    if not dsn:
        err.print("[red]no database: pass --dsn or set DATABASE_URL[/red]")
        raise typer.Exit(2)
    try:
        removed, loaded = load_references(parquet, dsn, CorpusSpec.find(corpus_id).id)
    except ValueError as exc:
        err.print(f"[red]{exc}[/red]")
        raise typer.Exit(1) from exc
    out.print(f"{corpus_id}: chunk_refs {removed:,} → {loaded:,}")


@db_app.command("changes")
def db_changes(
    corpus_id: CorpusArg,
    parquet: Annotated[
        Path, typer.Option("--from", exists=True, dir_okay=False, help="later_changes.parquet")
    ],
    dsn: Annotated[
        str,
        typer.Option(
            "--dsn", envvar="DATABASE_URL", help="The database. Falls back to $DATABASE_URL."
        ),
    ] = "",
) -> None:
    """Replace a loaded corpus's `later_changes`, nothing else (`load/changes.py`)."""
    from load.changes import load_changes

    if not dsn:
        err.print("[red]no database: pass --dsn or set DATABASE_URL[/red]")
        raise typer.Exit(2)
    try:
        removed, loaded = load_changes(parquet, dsn, CorpusSpec.find(corpus_id).id)
    except ValueError as exc:
        err.print(f"[red]{exc}[/red]")
        raise typer.Exit(1) from exc
    out.print(f"{corpus_id}: later_changes {removed:,} → {loaded:,}")


@db_app.command("apply")
def db_apply(
    delta: Annotated[Path, typer.Argument(help="A delta written by `ravel bundle delta`.")],
    dsn: Annotated[
        str,
        typer.Option(
            "--dsn", envvar="DATABASE_URL", help="The database. Falls back to $DATABASE_URL."
        ),
    ] = "",
) -> None:
    """Apply a delta to a loaded corpus, in one transaction, and verify the result.

    The database must be at the delta's parent version; anything else is refused.
    """
    from db import ApplyError, apply_delta

    if not dsn:
        err.print("[red]no database: pass --dsn or set DATABASE_URL[/red]")
        raise typer.Exit(2)
    try:
        result = apply_delta(delta, dsn, on_note=lambda m: err.print(f"[dim]{m}[/dim]"))
    except ApplyError as exc:
        err.print(f"[red]{exc}[/red]")
        raise typer.Exit(1) from exc
    summary = RichTable(show_header=False, box=None)
    summary.add_row("corpus", result.corpus_id)
    summary.add_row("version", f"{result.parent[:16]} -> {result.child[:16]}")
    summary.add_row("documents", f"+{result.added_docs:,}  -{result.removed_docs:,}")
    summary.add_row("chunks", f"+{result.added_chunks:,}  -{result.removed_chunks:,}")
    for name, seconds in result.seconds.items():
        summary.add_row(name, f"{seconds:.1f}s")
    for name, n in result.ready.items():
        summary.add_row(name, f"{n:,}")
    if result.drift:
        summary.add_row(
            "drift", f"new {result.drift['new']:.4f} vs corpus {result.drift['existing']:.4f}"
        )
    out.print(summary)
    if result.recluster_advised:
        out.print(
            "[yellow]the new chunks sit farther from their centroids than the corpus does: "
            "a re-cluster is advised[/yellow]"
        )
    out.print("[green]applied[/green]")
