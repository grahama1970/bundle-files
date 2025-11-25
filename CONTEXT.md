# Bundle-Files Context

- **Location**: `/home/graham/workspace/experiments/bundle-files`
- **Purpose**: Standalone CLI + Python API that bundle local files into Markdown for LLM review. CLI now delegates to pure helpers in `bundle_files/core.py`, and third-party tools can call `bundle_files.create_bundle`.
- **Latest changes (Nov 24, 2025)**: extracted immutable constants, added `core.py`, created a public API module, documented Python usage, and added pytest coverage for both CLI and API flows. Tests run with `uv run pytest`.
- **Next steps**:
  1. **Evaluate tree-sitter-powered selection** (see GitHub repo `Ryandonofrio3/osgrep`). Need a spike to compare benefits (AST-scoped bundling, semantic search) vs. maintenance cost of shipping grammars.
  2. **Integrate with SciLLM** using the new API so LLM agents can request bundles without shelling out.
  3. **Broaden tests** to cover prefix-file fallbacks plus large-file truncation, and consider token-report snapshot tests.

Resume work by re-reading `README.md` for CLI expectations, then run `uv run pytest` to ensure the workspace is still green before shipping new behavior.
