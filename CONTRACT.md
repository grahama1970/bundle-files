# bundle-files Contract

The purpose of this project is to provide a simple, reproducible interface for bundling local files into a Markdown or chunked payload suitable for Large Language Model review. To keep it trustworthy and boring, we follow these rules:

1. **CLI first** – the primary entrypoint is `bundle-files` on the command line. Additional Python APIs are fine, but the CLI contract must stay stable.
2. **No network access** – bundling should never hit the network (no uploading, no git clones, no gists). The output stays on disk so the caller decides how to share it.
3. **Respect existing ignore rules by default** – if the working tree is a Git repo, `.gitignore` (and additional excludes) must be honored unless the caller passes `--include-ignored` or `--no-respect-gitignore`. When git is absent, fall back to a `.gitignore` parser.
4. **Safe by default** – skip obvious binaries, redact secrets where possible, and fail fast on oversized files (default 1 MB) unless the caller opts into `--truncate-oversize`.
5. **LLM-friendly output** – use Markdown headers + fenced code blocks with per-file metadata (`### File: path`, dynamic backtick fences, language tags when known). Never emit proprietary formats.
6. **Portable dependencies** – keep runtime deps minimal. Typer and PathSpec are the only required packages; everything else remains optional/dev-only so agents can vendor this tool easily.
7. **Document everything** – every behavioral change must be reflected in `README.md`, `QUICKSTART.md`, and `bundle-files --help` (Typer syncs options, but update surrounding text too).

Stick to these principles and `bundle-files` will remain a predictable building block for SciLLM, Codex, and any human who needs a quick LLM review bundle.
