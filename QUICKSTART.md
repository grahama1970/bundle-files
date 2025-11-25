# bundle-files Quickstart

## Agent/Human 60-second path

1) Install: `uv pip install -e .`
2) Bundle your target files (git-aware):
   ```bash
   bundle-files --root . --include "src/**/*" --output bundle.md
   ```
   - Need dotfiles or ignored dirs? add explicit patterns (e.g., `--include .env` or `--include "node_modules/**"`).
   - Want a gate for oversize bundles? append `--token-warning-threshold 150000 --token-warning-exit-code 9`.
3) Copy `bundle.md` (or `bundle_*.md` if chunked) into your LLM.

## Install

```bash
uv pip install -e .
```

## Common CLI flows

- Bundle a project (git-aware, respects .gitignore):
  ```bash
  bundle-files --root . --include "src/**/*.py" --output bundle.md
  ```

- Add explicit files + negated include:
  ```bash
  bundle-files --root . --include "**/*.py" --include "!**/migrations/**" --file README.md
  ```

- Include dotfiles explicitly:
  ```bash
  bundle-files --root . --include .env --output bundle.md
  ```

- Fallback when git is absent: `.gitignore` files are still parsed; use `--no-respect-gitignore` to skip them or `--include-ignored` to force everything.

- Oversize handling (default 1 MB per file):
  - Fail fast (default): nothing is written if a file exceeds the limit.
  - Opt in to truncation:
    ```bash
    bundle-files --root . --include "docs/**/*.md" --truncate-oversize
    ```

- Token + size awareness:
  ```bash
  bundle-files --root . --include "src/**/*.ts" --files-report --token-warning-threshold 150000
  ```

- Model-accurate token counts (requires optional tiktoken):
  ```bash
  bundle-files --root . --include "src/**/*" --token-model gpt-4o --files-report
  ```

- Chunk large bundles:
  ```bash
  bundle-files --root . --include "src/**/*" --chunk-max-lines 60000 --output bundles/bundle.md
  ```

- CI guard for oversized bundles:
  ```bash
  bundle-files --root . --include "src/**/*" --token-warning-threshold 150000 --token-warning-exit-code 9
  # Exit 9 if bundle likely exceeds model limits; treat as gate in CI
  ```

## Fast code-review bundling (for COPILOT_REVIEW_REQUEST_EXAMPLE)

Goal: turn “Paths of interest” from a review request into one paste-ready file.

**Small list (inline):**
```bash
bundle-files --root . \
  --include "sparta/pipeline/06_fetch_urls.py" \
  --include "fetcher/workflows/prefilters.py" \
  --include "fetcher/workflows/paywall_detector.py" \
  --output review_bundle.md
```

**Many paths (no temp file):**
```bash
cat <<'EOF' | bundle-files --root . --files-from /dev/stdin --output review_bundle.md
sparta/pipeline/06_fetch_urls.py
fetcher/workflows/prefilters.py
fetcher/workflows/paywall_detector.py
EOF
```

Result: `review_bundle.md` containing all requested files, git-aware, ready to paste into ChatGPT/SciLLM/Copilot. Add `--files-report` or `--token-model gpt-4o` for token/size info; use `--chunk-max-lines` if it gets very large.

## Use in another project (as a dependency)

Add to your `pyproject.toml` via a direct URL:
```toml
[project.dependencies]
bundle-files = { url = "git+https://github.com/grahama1970/bundle-files.git" }
```

Or as a local path while developing both repos:
```toml
[project.dependencies]
bundle-files = { url = "file:///home/graham/workspace/experiments/utils/bundle-files" }
```

With `uv`:
```bash
uv add "bundle-files @ git+https://github.com/grahama1970/bundle-files.git"
# or
uv add "bundle-files @ file:///home/graham/workspace/experiments/utils/bundle-files"
```

After adding, run `uv sync` in the consuming project. If you want model-accurate token counts, also add `tiktoken` as an optional dependency.

## CLI help (excerpt)

```
Usage: bundle-files [OPTIONS]

Options:
  --root PATH                    Project root (defaults to CWD)
  --output PATH                  Single bundle output path (default bundle.md in CWD)
  --include TEXT                 Glob pattern(s) to include
  --exclude TEXT                 Glob pattern(s) to exclude
  --file PATH                    Explicit file(s) to include regardless of globs
  --files-from PATH              Read additional file paths (one per line)
  --include-ignored              Include files even if ignored by .gitignore
  --no-respect-gitignore         Do not consult git/.gitignore even if available
  --prefix-text TEXT             Inline preamble/prefix text
  --prefix-file PATH             Path to a markdown file prepended to the bundle
  --chunk-max-lines INTEGER      Split bundle into numbered chunks of at most N lines
  --max-bytes-per-file INTEGER   Fail when a file exceeds this size (bytes)
  --truncate-oversize            Truncate oversized files instead of failing
  --token-warning-threshold INTEGER
                                 Warn when estimated tokens exceed this value (0 disables)
  --token-warning-exit-code INTEGER
                                 If set >0, exit with this code when token warning triggers (CI)
  --files-report                 Print token/size info before writing
  --dry-run                      Select files and print info without writing output
  --help                         Show this message and exit
```

## Python API

```python
from pathlib import Path
from bundle_files import BundleRequest, create_bundle

req = BundleRequest(
    root=Path("/repo"),
    include=["src/**/*.py", "!**/tests/**"],
    prefix_file=Path("docs/preamble.md"),
    chunk_max_lines=80_000,
    max_bytes_per_file=1_000_000,
    truncate_oversize=False,
)
result = create_bundle(req)
print(result.files_written, "~", result.approx_tokens, "tokens")
```

## Gotchas

- Dotfiles stay hidden unless explicitly included.
- Default ignored dirs (`node_modules`, `dist`, etc.) are skipped unless you reference them directly or they have their own `.gitignore`.
- Binary files and null-containing files are skipped automatically.
