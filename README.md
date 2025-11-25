# bundle-files

`bundle-files` is a tiny Python CLI that assembles local source files into a single, LLM-ready Markdown bundle. It is the spiritual successor to the CLI we used inside `shared_dev_tools`, but packaged as a standalone project so any agent (or human) can call it from Bash:

```bash
bundle-files --root . --output bundle.md \
  --include "src/**/*.ts" --exclude "**/*.test.ts" \
  --prefix-file docs/review_prompt.md
```

## Why another bundler?

Large Language Models are happy to read public GitHub repos, but most of our reviews start from local/feature branches that are not public. We need a reproducible way to gather *exactly* the files we care about, respect `.gitignore`, skip binaries, and output Markdown fences that paste cleanly into ChatGPT, Gemini, Claude, SciLLM, etc. `bundle-files` gives us that with zero MCP or server setup.

## Features

- **Git-aware selection** – uses `git ls-files` when inside a repo so `.gitignore` rules are authoritative. Falls back to an `os.walk` + `.gitignore` parser when Git isn't available or when `--no-respect-gitignore` is set.
- **Glob includes/excludes** – `--include` and `--exclude` can be repeated to shape the bundle. Supports explicit `--file` entries and `--files-from path.txt` for complex lists.
- **Inline `!` excludes + dotfile opt-in** – negated include patterns (`--include "!**/skip.ts"`) remove matches; dotfiles stay hidden unless explicitly requested.
- **Binary + size guards** – obvious binaries/images are skipped automatically. Files over `--max-bytes-per-file` (default 1 MB) fail fast unless you pass `--truncate-oversize`.
- **Markdown fences per file** – every file is wrapped with `### File: …` and a fenced code block tagged by language; fences grow to avoid accidental closes when source contains backticks.
- **Token report** – `--files-report` prints an approximate token count per file (characters/4) before writing output so you can prune heavy inputs.
- **Token warnings** – configurable `--token-warning-threshold` emits a CLI warning when the bundle may exceed model limits.
- **Chunked output** – `--chunk-max-lines` splits the bundle when needed (e.g., >80k lines) and writes numbered files under `bundles/`.

## Quick start

```bash
# Install in editable mode
uv pip install -e .

# Bundle everything under src/ except tests
bundle-files --root . --include "src/**/*.py" --exclude "**/tests/**" --output bundle.md

# Dry run + token report without writing files
bundle-files --root . --files-report --dry-run
```

Fast agent path (git-aware defaults):
```bash
bundle-files --root . --include "src/**/*" --output bundle.md
```

Code-review bundle example (matches docs/COPILOT_REVIEW_REQUEST_EXAMPLE.md):
```bash
bundle-files \
  --root . \
  --include "sparta/pipeline/06_fetch_urls.py" \
  --include "fetcher/workflows/prefilters.py" \
  --include "fetcher/workflows/paywall_detector.py" \
  --output review_bundle.md
```

Model-accurate token estimates (requires optional tiktoken):
```bash
bundle-files --root . --include "src/**/*" --token-model gpt-4o --files-report
```

See `bundle-files --help` for the full list of options.

### Using from Python

You can also call the bundler directly without shelling out:

```python
from pathlib import Path
from bundle_files import BundleRequest, create_bundle

req = BundleRequest(
    root=Path("/repo"),
    include=["src/**/*.py"],
    exclude=["**/tests/**"],
    prefix_file=Path("docs/review_prompt.md"),
    chunk_max_lines=80_000,
    max_bytes_per_file=1_000_000,
    truncate_oversize=False,
    token_warning_threshold=196_000,
    token_warning_exit_code=9,
)
result = create_bundle(req)
print("Wrote", result.files_written, "(~", result.approx_tokens, "tokens)")
```

The CLI uses the same helpers under the hood, so SciLLM or other agents can reuse this module without dealing with Typer or subprocesses.

### CLI options (high level)

- `--include` / `--exclude` / `--file` / `--files-from` — shape the file list; negated includes (`!pattern`) are supported.
- `--include-ignored` / `--no-respect-gitignore` — override git/.gitignore behavior.
- `--prefix-text` / `--prefix-file` — prepend markdown to every bundle.
- `--output` — write a single bundle (default `bundle.md`).
- `--chunk-max-lines` — split into numbered chunks when over N lines.
- `--max-bytes-per-file` / `--truncate-oversize` — control oversized file behavior (default fails at 1 MB).
- `--files-report` — show per-file sizes/token estimates (characters/4).
- `--token-warning-threshold` — emit a warning when total estimated tokens exceed the threshold.
- `--token-warning-exit-code` — optionally exit non-zero when a token warning triggers (CI friendly).
