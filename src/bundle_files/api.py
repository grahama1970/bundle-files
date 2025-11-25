"""Public Python API for bundle-files."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Sequence

from .constants import DEFAULT_TOKEN_WARNING_THRESHOLD, MAX_BYTES_PER_FILE
from .core import (
    _make_token_counter,
    estimate_total_tokens,
    load_files,
    select_files,
    write_bundle,
    write_chunked_bundle,
)


@dataclass
class BundleRequest:
    root: Path
    include: Sequence[str] = field(default_factory=tuple)
    exclude: Sequence[str] = field(default_factory=tuple)
    files: Sequence[Path] = field(default_factory=tuple)
    include_ignored: bool = False
    respect_gitignore: bool = True
    prefix_text: str | None = None
    prefix_file: Path | None = None
    chunk_max_lines: int = 0
    output: Path | None = None
    max_bytes_per_file: int = MAX_BYTES_PER_FILE
    truncate_oversize: bool = False
    token_warning_threshold: int = DEFAULT_TOKEN_WARNING_THRESHOLD
    token_warning_exit_code: int | None = None
    token_model: str | None = None
    token_encoding: str | None = None


@dataclass
class BundleResult:
    files_written: List[Path]
    approx_tokens: int
    token_warning_triggered: bool
    token_warning_exit_code: int | None = None


def create_bundle(request: BundleRequest) -> BundleResult:
    """Materialize a bundle on disk and return metadata."""

    root = request.root.resolve()
    explicit_files: List[Path] = []
    for fp in request.files:
        explicit_files.append(fp if fp.is_absolute() else root / fp)

    selected = select_files(
        root=root,
        include=list(request.include),
        exclude=list(request.exclude),
        explicit_files=explicit_files,
        include_ignored=request.include_ignored,
        respect_gitignore=request.respect_gitignore,
    )
    token_counter = _make_token_counter(request.token_model, request.token_encoding)
    bundle = load_files(
        selected,
        root,
        max_bytes_per_file=request.max_bytes_per_file,
        truncate_oversize=request.truncate_oversize,
        token_counter=token_counter,
    )
    if not bundle:
        raise ValueError("No files matched the provided patterns.")

    prefix = request.prefix_text or ""
    if request.prefix_file:
        prefix_path = request.prefix_file if request.prefix_file.is_absolute() else root / request.prefix_file
        if prefix_path.exists():
            prefix = prefix_path.read_text(encoding="utf-8")

    output = request.output or (root / "bundle.md")
    total_tokens = estimate_total_tokens(bundle)

    if request.chunk_max_lines > 0:
        written = write_chunked_bundle(bundle, prefix, output, request.chunk_max_lines)
    else:
        write_bundle(bundle, prefix, output)
        written = [output]
    warning = request.token_warning_threshold > 0 and total_tokens > request.token_warning_threshold
    warning_exit = request.token_warning_exit_code if warning and request.token_warning_exit_code else None
    return BundleResult(
        files_written=written,
        approx_tokens=total_tokens,
        token_warning_triggered=warning,
        token_warning_exit_code=warning_exit,
    )


__all__ = ["BundleRequest", "BundleResult", "create_bundle"]
