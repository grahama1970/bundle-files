"""Shared constants for bundle-files."""

DEFAULT_EXCLUDE_DIRS = {
    ".git",
    ".hg",
    ".svn",
    "node_modules",
    "build",
    "dist",
    ".next",
    ".nuxt",
    ".output",
    ".svelte-kit",
    "coverage",
    ".cache",
    ".turbo",
    ".vite",
    ".vercel",
    ".pytest_cache",
    "__pycache__",
    ".mypy_cache",
    ".ruff_cache",
    ".venv",
    "venv",
}

BINARY_EXTS = {
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".webp",
    ".svg",
    ".pdf",
    ".ico",
    ".zip",
    ".tar",
    ".gz",
    ".bz2",
    ".xz",
    ".7z",
    ".mp3",
    ".wav",
    ".mp4",
    ".mkv",
    ".mov",
    ".dll",
    ".so",
    ".dylib",
    ".exe",
}

LANG_BY_EXT = {
    ".py": "python",
    ".rs": "rust",
    ".go": "go",
    ".js": "javascript",
    ".ts": "ts",
    ".tsx": "tsx",
    ".jsx": "jsx",
    ".json": "json",
    ".yml": "yaml",
    ".yaml": "yaml",
    ".toml": "toml",
    ".md": "markdown",
    ".html": "html",
    ".css": "css",
}

MAX_BYTES_PER_FILE = 1_000_000

# Warn users when bundles may exceed typical model limits (roughly 200k tokens for GPT‑4 Turbo).
DEFAULT_TOKEN_WARNING_THRESHOLD = 196_000

__all__ = [
    "DEFAULT_EXCLUDE_DIRS",
    "BINARY_EXTS",
    "LANG_BY_EXT",
    "MAX_BYTES_PER_FILE",
    "DEFAULT_TOKEN_WARNING_THRESHOLD",
]
