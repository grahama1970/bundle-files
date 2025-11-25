from __future__ import annotations

import os
from pathlib import Path
from typing import List, Optional

import typer

from .constants import DEFAULT_TOKEN_WARNING_THRESHOLD, MAX_BYTES_PER_FILE
from .core import (
    _make_token_counter,
    estimate_total_tokens,
    load_files,
    select_files,
    write_bundle,
    write_chunked_bundle,
)

cli = typer.Typer(add_completion=False, help="Bundle local files into an LLM-ready Markdown package.")


@cli.command()
def bundle(  # type: ignore[misc]
    root: Path = typer.Option(Path.cwd(), help="Project root (defaults to CWD)"),
    output: Optional[Path] = typer.Option(None, help="Single bundle output path (default bundle.md in CWD)"),
    include: List[str] = typer.Option([], help="Glob pattern(s) to include (dotfiles excluded unless explicitly matched)"),
    exclude: List[str] = typer.Option([], help="Glob pattern(s) to exclude"),
    file: List[Path] = typer.Option([], help="Explicit file(s) to include regardless of globs"),
    files_from: Optional[Path] = typer.Option(None, help="Read additional file paths (one per line)"),
    include_ignored: bool = typer.Option(False, help="Include files even if ignored by .gitignore or in default ignored dirs"),
    no_respect_gitignore: bool = typer.Option(False, help="Do not consult git/.gitignore even if available"),
    prefix_text: Optional[str] = typer.Option(None, help="Inline preamble/prefix text"),
    prefix_file: Optional[Path] = typer.Option(None, help="Path to a markdown file prepended to the bundle"),
    chunk_max_lines: int = typer.Option(0, help="Split bundle into numbered chunks of at most N lines"),
    max_bytes_per_file: int = typer.Option(MAX_BYTES_PER_FILE, help="Fail when a file exceeds this size (bytes)"),
    truncate_oversize: bool = typer.Option(False, help="Truncate oversized files instead of failing"),
    token_warning_threshold: int = typer.Option(
        DEFAULT_TOKEN_WARNING_THRESHOLD,
        help="Warn when estimated tokens exceed this value (0 disables)",
    ),
    token_warning_exit_code: int = typer.Option(
        0,
        help="If set >0, exit with this code when token warning triggers (useful for CI pipelines)",
    ),
    token_model: Optional[str] = typer.Option(None, help="Use tiktoken model encoding for token estimates (e.g., gpt-4o)"),
    token_encoding: Optional[str] = typer.Option(None, help="Explicit tiktoken encoding name (e.g., o200k_base)"),
    files_report: bool = typer.Option(False, help="Print token/size info before writing"),
    dry_run: bool = typer.Option(False, help="Select files and print info without writing output"),
):
    """Create a Markdown bundle of source files."""
    root = root.resolve()
    explicit_files = [(fp if fp.is_absolute() else root / fp) for fp in file]
    if files_from:
        text = files_from.read_text(encoding="utf-8")
        for line in text.splitlines():
            line = line.strip()
            if line:
                explicit_files.append((root / line) if not os.path.isabs(line) else Path(line))
    selected_paths = select_files(
        root=root,
        include=include,
        exclude=exclude,
        explicit_files=explicit_files,
        include_ignored=include_ignored,
        respect_gitignore=not no_respect_gitignore,
    )
    token_counter = _make_token_counter(token_model, token_encoding)
    try:
        bundle = load_files(
            selected_paths,
            root,
            max_bytes_per_file=max_bytes_per_file,
            truncate_oversize=truncate_oversize,
            token_counter=token_counter,
        )
    except Exception as exc:  # narrow surface for CLI
        typer.echo(f"Error while reading files: {exc}")
        raise typer.Exit(1)

    total_tokens = estimate_total_tokens(bundle)
    if files_report:
        typer.echo("File selection report:\n")
        for item in bundle:
            size = len(item.text.encode("utf-8"))
            typer.echo(f"{item.rel:60} {size/1024:7.1f} KiB ~{item.tokens:6d} tokens")
        typer.echo("")
        typer.echo(f"Total files: {len(bundle)} | Approx tokens: {total_tokens}")

    warning_triggered = token_warning_threshold > 0 and total_tokens > token_warning_threshold
    if warning_triggered:
        typer.echo(
            f"Warning: bundle is ~{total_tokens} tokens (>{token_warning_threshold}); may exceed model limits.",
            err=True,
        )
        if token_warning_exit_code > 0:
            raise typer.Exit(token_warning_exit_code)

    if dry_run:
        return
    if not bundle:
        typer.echo("No files selected.")
        raise typer.Exit(1)
    prefix = ""
    prefix_path: Optional[Path] = None
    if prefix_file:
        prefix_path = prefix_file if prefix_file.is_absolute() else root / prefix_file
    if prefix_path and prefix_path.exists():
        prefix = prefix_path.read_text(encoding="utf-8")
    elif prefix_text:
        prefix = prefix_text
    if chunk_max_lines > 0:
        out = output or (root / "bundle.md")
        written = write_chunked_bundle(bundle, prefix, out, chunk_max_lines)
        typer.echo(f"Wrote {len(written)} bundle chunks starting at {written[0] if written else out}")
    else:
        out = output or (root / "bundle.md")
        write_bundle(bundle, prefix, out)
        typer.echo(f"Wrote bundle: {out} ({len(bundle)} files)")


if __name__ == "__main__":
    cli()
