"""Tests for the optional Tkinter interface.

The GUI tests are skipped on machines without a working Tk display (for
example headless Linux CI), so the rest of the suite remains portable.
"""

from __future__ import annotations

from pathlib import Path

import pytest

tk = pytest.importorskip("tkinter")

from renamekit import gui  # noqa: E402


@pytest.fixture
def window(tmp_path: Path):
    try:
        root = tk.Tk()
    except tk.TclError as exc:
        pytest.skip(f"Tk is not available in this environment: {exc}")
    root.withdraw()
    app = gui.RenameKitApp(root, tmp_path)
    try:
        yield app
    finally:
        root.destroy()


def make_file(root: Path, name: str) -> None:
    (root / name).write_text(name, encoding="utf-8")


def test_preview_apply_and_undo(window, tmp_path, monkeypatch):
    make_file(tmp_path, "sample.txt")
    window.replace_old_var.set("sample")
    window.replace_new_var.set("renamed")

    window.preview()
    assert str(window.apply_button["state"]) == "normal"
    assert (tmp_path / "sample.txt").exists()
    assert len(window.tree.get_children()) == 1
    values = window.tree.item(window.tree.get_children()[0], "values")
    assert values[0] == "sample.txt"
    assert values[1] == "renamed.txt"
    assert values[2] == "ready"

    monkeypatch.setattr(gui.messagebox, "askyesno", lambda *args, **kwargs: True)
    window.apply()
    assert (tmp_path / "renamed.txt").exists()
    assert not (tmp_path / "sample.txt").exists()
    assert str(window.apply_button["state"]) == "disabled"

    window.undo()
    assert (tmp_path / "sample.txt").exists()
    assert not (tmp_path / "renamed.txt").exists()
    assert str(window.undo_button["state"]) == "disabled"


def test_editing_a_rule_invalidates_preview(window, tmp_path):
    make_file(tmp_path, "sample.txt")
    window.replace_old_var.set("sample")
    window.replace_new_var.set("renamed")
    window.preview()
    assert window.tree.get_children()

    window.prefix_var.set("x_")
    assert not window.tree.get_children()
    assert str(window.apply_button["state"]) == "disabled"


def test_conflict_disables_apply(window, tmp_path):
    make_file(tmp_path, "a.txt")
    make_file(tmp_path, "b.txt")
    window.include_var.set("a.txt")
    window.replace_old_var.set("a")
    window.replace_new_var.set("b")
    window.preview()

    assert str(window.apply_button["state"]) == "disabled"
    values = window.tree.item(window.tree.get_children()[0], "values")
    assert values[2] == "conflict"


def test_preview_error_is_reported(window, monkeypatch):
    errors = []
    monkeypatch.setattr(
        gui.messagebox, "showerror", lambda *args, **kwargs: errors.append(args)
    )
    window.preview()
    assert errors
    assert "no rename rule given" in errors[0][1]
    assert str(window.apply_button["state"]) == "disabled"
