import subprocess
from pathlib import Path

import pytest
from typer.testing import CliRunner

from bundle_files.cli import cli
from bundle_files.constants import MAX_BYTES_PER_FILE

try:
    import tiktoken  # type: ignore

    HAS_TIKTOKEN = True
except Exception:  # pragma: no cover - optional dependency
    HAS_TIKTOKEN = False


runner = CliRunner()


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def init_git_repo(repo: Path) -> None:
    subprocess.run(["git", "init"], cwd=repo, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    # Configure minimal identity so git add doesn't complain when tests expand.
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.name", "Test User"], cwd=repo, check=True)


def test_gitignore_respected_and_include_ignored(tmp_path: Path) -> None:
    project = tmp_path / "repo"
    project.mkdir()
    init_git_repo(project)
    write(project / ".gitignore", "ignore.me\n")
    write(project / "src" / "keep.py", "print('ok')\n")
    write(project / "src" / "ignore.me", "SECRET\n")
    subprocess.run(["git", "add", "-A"], cwd=project, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    bundle_path = project / "bundle.md"
    result = runner.invoke(cli, ["--root", str(project), "--output", str(bundle_path)])
    assert result.exit_code == 0, result.output
    bundle_text = bundle_path.read_text(encoding="utf-8")
    assert "keep.py" in bundle_text
    assert "src/ignore.me" not in bundle_text

    bundle_all = project / "bundle_all.md"
    result_all = runner.invoke(
        cli,
        ["--root", str(project), "--output", str(bundle_all), "--include-ignored"],
    )
    assert result_all.exit_code == 0, result_all.output
    bundle_all_text = bundle_all.read_text(encoding="utf-8")
    assert "ignore.me" in bundle_all_text


def test_prefix_and_chunking(tmp_path: Path) -> None:
    project = tmp_path / "proj"
    project.mkdir()
    write(project / "prefix.md", "Intro text\n")
    write(project / "src" / "a.txt", "alpha\n")
    write(project / "src" / "b.txt", "beta\n")

    out_base = project / "bundle.md"
    result = runner.invoke(
        cli,
        [
            "--root",
            str(project),
            "--include",
            "src/**/*.txt",
            "--prefix-file",
            "prefix.md",
            "--chunk-max-lines",
            "6",
            "--output",
            str(out_base),
        ],
    )
    assert result.exit_code == 0, result.output

    chunk1 = project / "bundle_01.md"
    chunk2 = project / "bundle_02.md"
    assert chunk1.exists() and chunk2.exists()
    assert "Intro text" in chunk1.read_text(encoding="utf-8")
    assert "Intro text" not in chunk2.read_text(encoding="utf-8")
    assert "b.txt" in chunk2.read_text(encoding="utf-8")


def test_files_report_and_dry_run(tmp_path: Path) -> None:
    project = tmp_path / "proj"
    project.mkdir()
    write(project / "main.py", "print('hi')\n")

    result = runner.invoke(
        cli,
        ["--root", str(project), "--files-report", "--dry-run"],
    )
    assert result.exit_code == 0
    assert "Approx tokens" in result.output
    assert not (project / "bundle.md").exists()


def test_files_from_and_patterns(tmp_path: Path) -> None:
    project = tmp_path / "proj"
    project.mkdir()
    write(project / "src" / "keep.py", "x = 1\n")
    write(project / "src" / "skip.test.ts", "ignore\n")
    write(project / "notes.md", "Remember\n")
    list_file = project / "list.txt"
    list_file.write_text("notes.md\n", encoding="utf-8")

    out_path = project / "bundle.md"
    result = runner.invoke(
        cli,
        [
            "--root",
            str(project),
            "--include",
            "src/**/*.py",
            "--include",
            "src/**/*.ts",
            "--exclude",
            "**/*.test.ts",
            "--files-from",
            str(list_file),
            "--output",
            str(out_path),
        ],
    )
    assert result.exit_code == 0, result.output
    text = out_path.read_text(encoding="utf-8")
    assert "keep.py" in text
    assert "notes.md" in text
    assert "skip.test.ts" not in text


def test_dotfiles_opt_in(tmp_path: Path) -> None:
    project = tmp_path / "proj"
    project.mkdir()
    write(project / "visible.txt", "ok\n")
    write(project / ".env", "SECRET\n")

    out1 = project / "bundle.md"
    res1 = runner.invoke(cli, ["--root", str(project), "--include", "**/*", "--output", str(out1)])
    assert res1.exit_code == 0, res1.output
    text1 = out1.read_text(encoding="utf-8")
    assert "visible.txt" in text1
    assert ".env" not in text1

    out2 = project / "bundle_env.md"
    res2 = runner.invoke(cli, ["--root", str(project), "--include", ".env", "--output", str(out2)])
    assert res2.exit_code == 0, res2.output
    text2 = out2.read_text(encoding="utf-8")
    assert ".env" in text2


def test_gitignore_respected_without_git(tmp_path: Path) -> None:
    project = tmp_path / "proj"
    project.mkdir()
    write(project / ".gitignore", "ignore.log\n")
    write(project / "keep.log", "keep\n")
    write(project / "ignore.log", "skip\n")

    out = project / "bundle.md"
    res = runner.invoke(cli, ["--root", str(project), "--include", "**/*.log", "--output", str(out)])
    assert res.exit_code == 0, res.output
    text = out.read_text(encoding="utf-8")
    assert "keep.log" in text
    assert "ignore.log" not in text

    out_all = project / "bundle_all.md"
    res_all = runner.invoke(
        cli,
        ["--root", str(project), "--include", "**/*.log", "--include-ignored", "--output", str(out_all)],
    )
    assert res_all.exit_code == 0, res_all.output
    text_all = out_all.read_text(encoding="utf-8")
    assert "ignore.log" in text_all


def test_negated_include_pattern(tmp_path: Path) -> None:
    project = tmp_path / "proj"
    project.mkdir()
    write(project / "keep.py", "a = 1\n")
    write(project / "skip.py", "b = 2\n")

    out = project / "bundle.md"
    res = runner.invoke(
        cli,
        ["--root", str(project), "--include", "**/*.py", "--include", "!**/skip.py", "--output", str(out)],
    )
    assert res.exit_code == 0, res.output
    text = out.read_text(encoding="utf-8")
    assert "keep.py" in text
    assert "skip.py" not in text


def test_oversize_handling_and_truncation(tmp_path: Path) -> None:
    project = tmp_path / "proj"
    project.mkdir()
    big = project / "big.txt"
    big.write_text("x" * (MAX_BYTES_PER_FILE + 10), encoding="utf-8")

    res = runner.invoke(cli, ["--root", str(project), "--include", "big.txt"])
    assert res.exit_code != 0
    assert "exceeds" in res.output

    out = project / "bundle.md"
    res2 = runner.invoke(cli, [
        "--root",
        str(project),
        "--include",
        "big.txt",
        "--truncate-oversize",
        "--output",
        str(out),
    ])
    assert res2.exit_code == 0, res2.output
    text = out.read_text(encoding="utf-8")
    assert "..." in text


def test_token_warning_threshold(tmp_path: Path) -> None:
    project = tmp_path / "proj"
    project.mkdir()
    write(project / "main.txt", "hello world\n")

    res = runner.invoke(
        cli,
        ["--root", str(project), "--include", "main.txt", "--token-warning-threshold", "1"],
    )
    assert res.exit_code == 0, res.output
    assert "Warning: bundle is" in res.output


def test_token_warning_exit_code(tmp_path: Path) -> None:
    project = tmp_path / "proj"
    project.mkdir()
    write(project / "main.txt", "hello world\n")

    res = runner.invoke(
        cli,
        [
            "--root",
            str(project),
            "--include",
            "main.txt",
            "--token-warning-threshold",
            "1",
            "--token-warning-exit-code",
            "9",
        ],
    )
    assert res.exit_code == 9
    assert "Warning: bundle is" in res.output


@pytest.mark.skipif(not HAS_TIKTOKEN, reason="tiktoken not installed")
def test_token_model_counts(tmp_path: Path) -> None:
    project = tmp_path / "proj"
    project.mkdir()
    write(project / "main.txt", "hello world")

    res = runner.invoke(
        cli,
        [
            "--root",
            str(project),
            "--include",
            "main.txt",
            "--files-report",
            "--token-model",
            "gpt-4o",
        ],
    )
    assert res.exit_code == 0, res.output
    assert "~" in res.output  # report printed


def test_dynamic_fence_prevents_closure(tmp_path: Path) -> None:
    project = tmp_path / "proj"
    project.mkdir()
    write(project / "code.js", "function test() {\n  const snippet = `here is ``` inline`;\n  return snippet;\n}\n")

    out = project / "bundle.md"
    res = runner.invoke(cli, ["--root", str(project), "--include", "code.js", "--output", str(out)])
    assert res.exit_code == 0, res.output
    text = out.read_text(encoding="utf-8")
    assert "````javascript" in text  # four backticks used to avoid premature close
