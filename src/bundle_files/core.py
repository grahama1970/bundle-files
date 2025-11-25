"""Core bundling helpers used by the CLI and other integrations."""

from __future__ import annotations

import glob
import math
import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable, List, Optional, Sequence, Tuple

import pathspec

from .constants import (
    BINARY_EXTS,
    DEFAULT_EXCLUDE_DIRS,
    LANG_BY_EXT,
    MAX_BYTES_PER_FILE,
)


class OversizeFileError(ValueError):
    def __init__(self, path: Path, size: int, limit: int):
        super().__init__(f"{path} is {size} bytes; exceeds max_bytes_per_file={limit}")
        self.path = path
        self.size = size
        self.limit = limit


def _run_git(root: Path, args: List[str]) -> tuple[int, str]:
    cmd = ["git", "-C", str(root), *args]
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    return proc.returncode, proc.stdout


def _is_hidden(path: Path) -> bool:
    return any(part.startswith(".") for part in path.parts if part not in (".", ".."))


def _pattern_has_dotfile(pattern: str) -> bool:
    segments = pattern.replace("\\", "/").split("/")
    return any(seg.startswith(".") and len(seg) > 1 for seg in segments)


def _load_gitignore_specs(root: Path) -> List[Tuple[Path, pathspec.PathSpec]]:
    specs: List[Tuple[Path, pathspec.PathSpec]] = []
    for gitignore in root.rglob(".gitignore"):
        try:
            lines = gitignore.read_text(encoding="utf-8").splitlines()
        except OSError:
            continue
        try:
            spec = pathspec.PathSpec.from_lines("gitwildmatch", lines)
        except Exception:
            continue
        specs.append((gitignore.parent, spec))
    # parents first for deterministic behavior
    specs.sort(key=lambda pair: len(pair[0].parts))
    return specs


def _matches_gitignore(path: Path, specs: Sequence[Tuple[Path, pathspec.PathSpec]]) -> bool:
    for base, spec in specs:
        try:
            rel = path.relative_to(base)
        except ValueError:
            continue
        if spec.match_file(rel.as_posix()):
            return True
    return False


def _git_list_files(root: Path, include_ignored: bool, respect_rules: bool) -> Optional[List[Path]]:
    args = ["ls-files", "--cached", "--others"]
    if respect_rules and not include_ignored:
        args.append("--exclude-standard")
    rc, out = _run_git(root, args)
    if rc != 0:
        return None
    return [root / line.strip() for line in out.splitlines() if line.strip()]


def _walk_fs(
    root: Path,
    include_ignored: bool,
    dotfile_opt_in: bool,
    gitignore_specs: Sequence[Tuple[Path, pathspec.PathSpec]],
    allowed_ignored_dirs: set[str],
) -> List[Path]:
    items: List[Path] = []
    for cur, dirs, files in os.walk(root):
        cur_path = Path(cur)
        if not include_ignored:
            dirs[:] = [
                d
                for d in dirs
                if (
                    d not in DEFAULT_EXCLUDE_DIRS
                    or d in allowed_ignored_dirs
                    or (cur_path / d / ".gitignore").exists()
                )
                and (dotfile_opt_in or not d.startswith("."))
            ]
        elif not dotfile_opt_in:
            dirs[:] = [d for d in dirs if not d.startswith(".")]

        for name in files:
            path = cur_path / name
            if not dotfile_opt_in and name.startswith(".") and not include_ignored:
                continue
            if gitignore_specs and not include_ignored and _matches_gitignore(path, gitignore_specs):
                continue
            items.append(path)
    return items


def _is_textual(path: Path) -> bool:
    if path.suffix.lower() in BINARY_EXTS:
        return False
    try:
        with path.open("rb") as fh:
            chunk = fh.read(4096)
        if b"\0" in chunk:
            return False
        chunk.decode("utf-8", errors="ignore")
        return True
    except OSError:
        return False


def _read_text(path: Path, max_bytes: int, truncate_oversize: bool) -> str:
    try:
        size = path.stat().st_size
    except OSError as exc:
        raise ValueError(f"Unable to stat file: {path}") from exc
    if size > max_bytes:
        if not truncate_oversize:
            raise OversizeFileError(path, size, max_bytes)
        half = max_bytes // 2
        data = path.read_text(encoding="utf-8", errors="replace")
        head = data[:half]
        tail = data[-half:]
        return head + "\n...\n" + tail
    return path.read_text(encoding="utf-8", errors="replace")


def _detect_lang(path: Path) -> str:
    return LANG_BY_EXT.get(path.suffix.lower(), "text")


def _approx_tokens(text: str) -> int:
    return max(1, math.ceil(len(text) / 4))


def _make_token_counter(token_model: Optional[str], token_encoding: Optional[str]) -> Callable[[str], int]:
    try:
        import tiktoken  # type: ignore
    except Exception:
        return _approx_tokens

    enc = None
    if token_model:
        try:
            enc = tiktoken.encoding_for_model(token_model)
        except Exception:
            enc = None
    if enc is None and token_encoding:
        try:
            enc = tiktoken.get_encoding(token_encoding)
        except Exception:
            enc = None
    if enc is None:
        return _approx_tokens

    def counter(text: str) -> int:
        try:
            return len(enc.encode(text)) or 1
        except Exception:
            return _approx_tokens(text)

    return counter


def _fence_for(text: str) -> str:
    ticks = [len(match) for match in re.findall(r"`+", text)]
    max_ticks = max(ticks) if ticks else 0
    return "`" * max(3, max_ticks + 1)


def _file_block(item: "BundleFile") -> List[str]:
    fence = _fence_for(item.text)
    fence_open = f"{fence}{item.language}" if item.language else fence
    return [f"### File: {item.rel}", fence_open, item.text.rstrip(), fence, ""]


def _expand_pattern(root: Path, pattern: str, dotfile_opt_in: bool) -> set[Path]:
    pattern = os.path.expanduser(pattern.strip())
    if not pattern:
        return set()
    pattern_path = Path(pattern)
    if glob.has_magic(pattern):
        normalized = pattern
        if not pattern_path.is_absolute() and not any(sep in pattern for sep in ("/", os.sep)):
            normalized = f"**/{pattern}"
        search = normalized if os.path.isabs(normalized) else str((root / normalized))
        matches = glob.glob(search, recursive=True)
        results: set[Path] = set()
        for match in matches:
            mp = Path(match)
            try:
                rel_for_hidden = mp.relative_to(root)
            except ValueError:
                rel_for_hidden = mp
            if mp.is_file() and (dotfile_opt_in or not _is_hidden(rel_for_hidden)):
                results.add(mp.resolve())
        return results
    target = pattern_path if pattern_path.is_absolute() else root / pattern_path
    target = target.resolve()
    if target.is_dir():
        results: set[Path] = set()
        for p in target.rglob("*"):
            if not p.is_file():
                continue
            try:
                rel_for_hidden = p.relative_to(root)
            except ValueError:
                rel_for_hidden = p
            if dotfile_opt_in or not _is_hidden(rel_for_hidden):
                results.add(p.resolve())
        return results
    return {target} if target.is_file() else set()


@dataclass
class BundleFile:
    path: Path
    rel: str
    language: str
    text: str
    tokens: int


def select_files(
    root: Path,
    include: Iterable[str],
    exclude: Iterable[str],
    explicit_files: Iterable[Path],
    include_ignored: bool,
    respect_gitignore: bool,
) -> List[Path]:
    root = root.resolve()
    explicit_set = {fp.resolve() for fp in explicit_files if fp.exists()}

    positive_patterns: List[str] = []
    negative_patterns: List[str] = []
    for pat in include:
        if pat.strip().startswith("!"):
            negative_patterns.append(pat.strip()[1:])
        elif pat:
            positive_patterns.append(pat)
    for pat in exclude:
        cleaned = pat.lstrip("!")
        if cleaned:
            negative_patterns.append(cleaned)

    dotfile_opt_in = any(_pattern_has_dotfile(pat) for pat in positive_patterns)
    allowed_ignored_dirs: set[str] = set()
    for pat in positive_patterns:
        first = Path(pat.replace("\\", "/")).parts[:1]
        if first and first[0] in DEFAULT_EXCLUDE_DIRS:
            allowed_ignored_dirs.add(first[0])
    for fp in explicit_set:
        for part in fp.parts:
            if part in DEFAULT_EXCLUDE_DIRS:
                allowed_ignored_dirs.add(part)

    gitignore_specs: List[Tuple[Path, pathspec.PathSpec]] = []
    if respect_gitignore and not include_ignored:
        gitignore_specs = _load_gitignore_specs(root)

    git_files: Optional[List[Path]] = None
    if respect_gitignore and (
        root.joinpath(".git").exists() or _run_git(root, ["rev-parse", "--is-inside-work-tree"])[0] == 0
    ):
        git_files = _git_list_files(root, include_ignored, respect_rules=True)
    if git_files is None:
        git_files = _walk_fs(root, include_ignored, dotfile_opt_in, gitignore_specs, allowed_ignored_dirs)

    files = {fp.resolve() for fp in git_files if fp.is_file()}

    def expand_many(patterns: Iterable[str]) -> set[Path]:
        expanded: set[Path] = set()
        for pattern in patterns:
            expanded.update(_expand_pattern(root, pattern, dotfile_opt_in))
        return expanded

    if positive_patterns:
        include_paths = expand_many(positive_patterns)
        files = files.intersection(include_paths)
    if negative_patterns:
        exclude_paths = expand_many(negative_patterns)
        files = {fp for fp in files if fp not in exclude_paths}

    files = files.union(explicit_set)
    return sorted(files)


def load_files(
    paths: Iterable[Path],
    root: Path,
    *,
    max_bytes_per_file: int = MAX_BYTES_PER_FILE,
    truncate_oversize: bool = False,
    token_counter: Callable[[str], int] = _approx_tokens,
) -> List[BundleFile]:
    results: List[BundleFile] = []
    root = root.resolve()
    for fp in paths:
        if not fp.is_file() or not _is_textual(fp):
            continue
        text = _read_text(fp, max_bytes_per_file, truncate_oversize)
        try:
            rel = fp.relative_to(root).as_posix()
        except ValueError:
            rel = fp.as_posix()
        results.append(
            BundleFile(path=fp, rel=rel, language=_detect_lang(fp), text=text, tokens=token_counter(text))
        )
    return results


def write_bundle(bundle: List[BundleFile], prefix: str, output: Path) -> None:
    lines: List[str] = []
    if prefix:
        lines.append(prefix.rstrip())
        lines.append("")
    for item in bundle:
        lines.extend(_file_block(item))
    output.parent.mkdir(parents=True, exist_ok=True)
    text = "\n".join(lines).rstrip() + "\n"
    text = re.sub(r"\n{3,}", "\n\n", text)
    output.write_text(text, encoding="utf-8")


def write_chunked_bundle(bundle: List[BundleFile], prefix: str, base: Path, max_lines: int) -> List[Path]:
    written: List[Path] = []
    chunk: List[str] = []
    current_lines = 0
    index = 1
    chunk_has_file = False
    prefix_lines: List[str] = []
    if prefix:
        prefix_lines = [prefix.rstrip(), ""]

    def block_line_count(parts: List[str]) -> int:
        return sum(part.count("\n") + 1 for part in parts)

    def start_chunk() -> None:
        nonlocal chunk, current_lines, chunk_has_file, prefix_lines
        chunk = []
        current_lines = 0
        chunk_has_file = False
        if prefix_lines:
            chunk.extend(prefix_lines)
            current_lines += block_line_count(prefix_lines)
            prefix_lines = []

    def flush() -> None:
        nonlocal chunk, current_lines, index, chunk_has_file
        if not chunk:
            return
        out = base.with_name(f"{base.stem}_{index:02d}{base.suffix or '.md'}")
        out.parent.mkdir(parents=True, exist_ok=True)
        text = "\n".join(chunk).rstrip() + "\n"
        text = re.sub(r"\n{3,}", "\n\n", text)
        out.write_text(text, encoding="utf-8")
        written.append(out)
        chunk = []
        current_lines = 0
        chunk_has_file = False
        index += 1

    start_chunk()
    for item in bundle:
        block = _file_block(item)
        block_lines = block_line_count(block)
        if chunk_has_file and current_lines + block_lines > max_lines:
            flush()
            if not chunk:
                start_chunk()
        elif not chunk:
            start_chunk()
        chunk.extend(block)
        current_lines += block_lines
        chunk_has_file = True
    flush()
    return written


def estimate_total_tokens(bundle: Iterable[BundleFile]) -> int:
    return sum(item.tokens for item in bundle)


__all__ = [
    "BundleFile",
    "OversizeFileError",
    "_make_token_counter",
    "select_files",
    "load_files",
    "write_bundle",
    "write_chunked_bundle",
    "estimate_total_tokens",
]
