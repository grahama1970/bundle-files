from pathlib import Path

import pytest

from bundle_files import BundleRequest, create_bundle


def test_create_bundle(tmp_path: Path) -> None:
    root = tmp_path / "proj"
    root.mkdir()
    (root / "src").mkdir()
    (root / "src" / "a.py").write_text("print('a')\n")
    req = BundleRequest(root=root, include=["src/**/*.py"], prefix_text="Intro")
    result = create_bundle(req)
    assert result.files_written
    bundle_text = result.files_written[0].read_text(encoding="utf-8")
    assert "Intro" in bundle_text
    assert "a.py" in bundle_text
    assert result.approx_tokens > 0
    assert result.token_warning_triggered is False


def test_api_token_warning(tmp_path: Path) -> None:
    root = tmp_path / "proj"
    root.mkdir()
    (root / "a.txt").write_text("hello" * 50_000)

    req = BundleRequest(root=root, include=["*.txt"], token_warning_threshold=10, token_warning_exit_code=9)
    result = create_bundle(req)
    assert result.token_warning_triggered is True
    assert result.token_warning_exit_code == 9


def test_create_bundle_no_matches(tmp_path: Path) -> None:
    root = tmp_path / "proj"
    root.mkdir()
    with pytest.raises(ValueError):
        create_bundle(BundleRequest(root=root, include=["missing/**"]))
