import json
from pathlib import Path

import pytest

from renamekit.core import (
    JOURNAL_NAME,
    PlanConflictError,
    RenameError,
    RenameOp,
    RenameOptions,
    Sequence,
    build_plan,
    check_plan,
    execute_plan,
    filter_conflicts,
    load_undo_plan,
    select_files,
    transform_name,
    undo_last,
)


def make_files(root: Path, names):
    for name in names:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(name, encoding="utf-8")


def test_transforms_apply_in_documented_order():
    options = RenameOptions(
        replace=[("IMG", "holiday")],
        regex=[(r"(\d+)", r"<\1>")],
        prefix="2026_",
        suffix="_final",
        case="lower",
        new_ext=".jpg",
    )
    assert transform_name("IMG_001.PNG", options, 0) == "2026_holiday_<001>_final.jpg"


def test_sequence_numbering_keeps_extension():
    options = RenameOptions(sequence=Sequence("trip_{n:03d}", start=5, step=2))
    assert transform_name("photo.JPG", options, 0) == "trip_005.JPG"
    assert transform_name("photo.JPG", options, 1) == "trip_007.JPG"


def test_sequence_requires_placeholder():
    options = RenameOptions(sequence=Sequence("fixed_name"))
    with pytest.raises(RenameError, match="placeholder"):
        transform_name("photo.jpg", options, 0)


def test_invalid_regex_is_reported():
    options = RenameOptions(regex=[(r"([", "x")])
    with pytest.raises(RenameError, match="invalid regular expression"):
        transform_name("photo.jpg", options, 0)


def test_new_ext_without_dot_is_normalized():
    assert transform_name("photo.png", RenameOptions(new_ext="md")) == "photo.md"


def test_select_files_filters_and_skips_journal(tmp_path):
    make_files(tmp_path, ["a.txt", "b.md", "photo1.jpg", "photo2.jpg"])
    make_files(tmp_path, ["sub/c.txt"])
    make_files(tmp_path, [".git/config", "node_modules/pkg/index.js"])
    (tmp_path / JOURNAL_NAME).write_text("{}", encoding="utf-8")

    files = select_files(
        tmp_path,
        recursive=False,
        includes=("*.txt",),
        excludes=("b.*",),
        extensions=(".txt",),
    )
    assert [path.name for path in files] == ["a.txt"]

    files = select_files(tmp_path, recursive=True, extensions=("txt",))
    assert sorted(path.name for path in files) == ["a.txt", "c.txt"]

    files = select_files(tmp_path, recursive=True, excludes=("photo*",))
    assert "photo1.jpg" not in [path.name for path in files]
    assert all(JOURNAL_NAME != path.name for path in files)


def test_build_plan_numbers_in_natural_order(tmp_path):
    make_files(tmp_path, ["file10.txt", "file2.txt", "file1.txt"])
    files = select_files(tmp_path)
    plan = build_plan(files, RenameOptions(sequence=Sequence("item_{n:02d}")))
    assert [op.source.name for op in plan] == ["file1.txt", "file2.txt", "file10.txt"]
    assert [op.target.name for op in plan] == ["item_01.txt", "item_02.txt", "item_03.txt"]


def test_unchanged_names_are_omitted(tmp_path):
    make_files(tmp_path, ["sample.txt"])
    files = select_files(tmp_path)
    assert build_plan(files, RenameOptions(replace=[("zzz", "y")])) == []


def test_path_separators_in_result_are_rejected(tmp_path):
    make_files(tmp_path, ["sample.txt"])
    files = select_files(tmp_path)
    with pytest.raises(RenameError, match="path separators"):
        build_plan(files, RenameOptions(replace=[("sample", "x/y")]))


def test_existing_target_conflict_is_detected(tmp_path):
    make_files(tmp_path, ["a.txt", "b.txt"])
    files = select_files(tmp_path, includes=("a.txt",))
    plan = build_plan(files, RenameOptions(replace=[("a", "b")]))

    conflicts = check_plan(plan)
    assert conflicts and "target already exists" in conflicts[0]

    with pytest.raises(PlanConflictError):
        execute_plan(plan, root=tmp_path)
    assert (tmp_path / "a.txt").exists()
    assert (tmp_path / "b.txt").read_text(encoding="utf-8") == "b.txt"


def test_duplicate_targets_are_detected_and_skippable(tmp_path):
    make_files(tmp_path, ["a1.txt", "b1.txt"])
    files = select_files(tmp_path)
    plan = build_plan(files, RenameOptions(regex=[(r"^(a|b)1", "same")]))
    assert len(plan) == 2
    assert any("same target" in conflict for conflict in check_plan(plan))

    kept, skipped = filter_conflicts(plan)
    assert len(kept) == 1
    assert len(skipped) == 1


def test_execute_handles_swap_and_undo_restores(tmp_path):
    make_files(tmp_path, ["a.txt", "b.txt"])
    a = tmp_path / "a.txt"
    b = tmp_path / "b.txt"
    plan = [RenameOp(source=a, target=b), RenameOp(source=b, target=a)]

    execute_plan(plan, root=tmp_path)
    assert a.read_text(encoding="utf-8") == "b.txt"
    assert b.read_text(encoding="utf-8") == "a.txt"

    ops, _record = load_undo_plan(tmp_path)
    assert len(ops) == 2
    undo_last(tmp_path)
    assert a.read_text(encoding="utf-8") == "a.txt"
    assert b.read_text(encoding="utf-8") == "b.txt"
    assert not (tmp_path / JOURNAL_NAME).exists()


def test_execute_handles_chain(tmp_path):
    make_files(tmp_path, ["a.txt", "b.txt"])
    a = tmp_path / "a.txt"
    b = tmp_path / "b.txt"
    c = tmp_path / "c.txt"
    plan = [RenameOp(source=b, target=c), RenameOp(source=a, target=b)]
    execute_plan(plan, root=tmp_path)
    assert not a.exists()
    assert b.read_text(encoding="utf-8") == "a.txt"
    assert c.read_text(encoding="utf-8") == "b.txt"


def test_undo_refuses_when_destination_taken(tmp_path):
    make_files(tmp_path, ["a.txt"])
    plan = build_plan(select_files(tmp_path), RenameOptions(prefix="new_"))
    execute_plan(plan, root=tmp_path)
    assert (tmp_path / "new_a.txt").exists()

    (tmp_path / "a.txt").write_text("intruder", encoding="utf-8")
    with pytest.raises(PlanConflictError):
        undo_last(tmp_path)
    assert (tmp_path / "new_a.txt").exists()
    assert (tmp_path / JOURNAL_NAME).exists()


def test_undo_record_rejects_path_traversal(tmp_path):
    data = {
        "version": 1,
        "operations": [{"from": "../evil.txt", "to": "a.txt"}],
    }
    (tmp_path / JOURNAL_NAME).write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(RenameError, match="unsafe path"):
        load_undo_plan(tmp_path)
