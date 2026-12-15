from pathlib import Path
import sys
import types

from renamekit.cli import main


def make_files(root: Path, names):
    for name in names:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(name, encoding="utf-8")


def test_preview_does_not_rename(tmp_path, capsys):
    make_files(tmp_path, ["sample.txt"])
    code = main([str(tmp_path), "--replace", "sample", "renamed"])
    assert code == 0
    assert (tmp_path / "sample.txt").exists()
    assert not (tmp_path / "renamed.txt").exists()
    output = capsys.readouterr().out
    assert "Dry run" in output
    assert "renamed.txt" in output


def test_apply_then_undo(tmp_path, capsys):
    make_files(tmp_path, ["sample.txt"])
    code = main([str(tmp_path), "--replace", "sample", "renamed", "--apply"])
    assert code == 0
    assert (tmp_path / "renamed.txt").exists()
    assert not (tmp_path / "sample.txt").exists()

    capsys.readouterr()
    code = main(["undo", str(tmp_path), "--apply"])
    assert code == 0
    assert (tmp_path / "sample.txt").exists()
    assert not (tmp_path / "renamed.txt").exists()
    assert "Restored 1 file(s)." in capsys.readouterr().out


def test_sequence_and_extension_filter(tmp_path):
    make_files(tmp_path, ["a1.txt", "a2.txt", "a3.md"])
    code = main(
        [
            str(tmp_path),
            "--ext",
            "txt",
            "--sequence",
            "shot_{n:02d}",
            "--apply",
        ]
    )
    assert code == 0
    assert (tmp_path / "shot_01.txt").exists()
    assert (tmp_path / "shot_02.txt").exists()
    assert (tmp_path / "a3.md").exists()


def test_conflict_returns_error_and_changes_nothing(tmp_path, capsys):
    make_files(tmp_path, ["a.txt", "b.txt"])
    code = main([str(tmp_path), "--include", "a.txt", "--replace", "a", "b", "--apply"])
    assert code == 1
    assert (tmp_path / "a.txt").exists()
    assert (tmp_path / "b.txt").exists()
    assert "target already exists" in capsys.readouterr().err


def test_conflict_skip_mode(tmp_path, capsys):
    make_files(tmp_path, ["a.txt", "b.txt"])
    code = main(
        [
            str(tmp_path),
            "--include",
            "a.txt",
            "--replace",
            "a",
            "b",
            "--on-conflict",
            "skip",
            "--apply",
        ]
    )
    assert code == 0
    assert (tmp_path / "a.txt").exists()
    assert "skip:" in capsys.readouterr().err


def test_missing_rule_returns_usage_error(tmp_path):
    assert main([str(tmp_path)]) == 2


def test_recursive_and_prefix(tmp_path):
    make_files(tmp_path, ["a/one.txt", "b/two.txt"])
    code = main([str(tmp_path), "--recursive", "--prefix", "x_", "--apply"])
    assert code == 0
    assert (tmp_path / "a" / "x_one.txt").exists()
    assert (tmp_path / "b" / "x_two.txt").exists()


def test_gui_dispatch_passes_resolved_directory(monkeypatch, tmp_path):
    called = {}

    def fake_launch(directory):
        called["directory"] = directory
        return 0

    monkeypatch.setitem(
        sys.modules, "renamekit.gui", types.SimpleNamespace(launch=fake_launch)
    )
    assert main(["gui", str(tmp_path)]) == 0
    assert called["directory"] == tmp_path.resolve()


def test_gui_rejects_missing_directory(tmp_path, capsys):
    missing = tmp_path / "missing"
    assert main(["gui", str(missing)]) == 1
    assert "not a directory" in capsys.readouterr().err


def test_gui_reports_missing_tkinter(monkeypatch, tmp_path, capsys):
    monkeypatch.setitem(sys.modules, "renamekit.gui", None)
    assert main(["gui", str(tmp_path)]) == 1
    assert "needs Tkinter" in capsys.readouterr().err
