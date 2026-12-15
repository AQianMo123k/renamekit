"""Core renaming logic for renamekit.

This module is deliberately dependency-free and UI-agnostic so that the CLI,
the tests, and any future GUI share exactly the same safety checks.
"""

from __future__ import annotations

import fnmatch
import json
import os
import re
import tempfile
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

JOURNAL_NAME = ".renamekit-undo.json"
SKIPPED_DIRS = {".git", ".hg", ".svn", ".venv", "venv", "node_modules", "__pycache__"}
WINDOWS_RESERVED = {"CON", "PRN", "AUX", "NUL"} | {
    f"{prefix}{number}" for prefix in ("COM", "LPT") for number in range(1, 10)
}
WINDOWS_INVALID_CHARS = set('<>:"|?*')


class RenameError(Exception):
    """Raised when a rename request is invalid or cannot be completed safely."""


class PlanConflictError(RenameError):
    """Raised when the plan contains conflicting or colliding renames."""

    def __init__(self, conflicts: Iterable[str]):
        self.conflicts = list(conflicts)
        super().__init__("\n".join(self.conflicts))


@dataclass(frozen=True)
class Sequence:
    """Numbered-name template, e.g. ``photo_{n:03d}``."""

    template: str
    start: int = 1
    step: int = 1


@dataclass
class RenameOptions:
    """All transformations supported by renamekit.

    Transformations are applied in a fixed, documented order:
    replace -> regex -> prefix -> suffix -> case -> sequence -> extension.
    """

    replace: List[Tuple[str, str]] = field(default_factory=list)
    regex: List[Tuple[str, str]] = field(default_factory=list)
    prefix: str = ""
    suffix: str = ""
    case: Optional[str] = None
    new_ext: Optional[str] = None
    sequence: Optional[Sequence] = None


@dataclass(frozen=True)
class RenameOp:
    """A single source -> target rename."""

    source: Path
    target: Path


def natural_key(name: str) -> List[object]:
    """Sort key that orders ``file2`` before ``file10``."""

    return [int(part) if part.isdigit() else part.lower() for part in re.split(r"(\d+)", name)]


def _norm_key(path: Path) -> str:
    return os.path.normcase(os.path.normpath(str(path.absolute())))


def _same_file(a: Path, b: Path) -> bool:
    try:
        return os.path.samefile(a, b)
    except OSError:
        return _norm_key(a) == _norm_key(b)


def _split_name(name: str) -> Tuple[str, str]:
    suffix = Path(name).suffix
    if suffix:
        return name[: -len(suffix)], suffix
    return name, ""


def validate_options(options: RenameOptions) -> None:
    """Validate option values without touching the filesystem."""

    if options.case not in (None, "lower", "upper", "title"):
        raise RenameError(f"unknown case mode: {options.case!r}")
    for pattern, _replacement in options.regex:
        try:
            re.compile(pattern)
        except re.error as exc:
            raise RenameError(f"invalid regular expression {pattern!r}: {exc}") from exc
    if options.sequence is not None:
        template = options.sequence.template
        if "{n" not in template:
            raise RenameError(
                "sequence template must contain a {n} placeholder, e.g. photo_{n:03d}"
            )
        try:
            template.format(n=options.sequence.start)
        except (KeyError, IndexError, ValueError) as exc:
            raise RenameError(f"invalid sequence template {template!r}: {exc}") from exc


def transform_name(name: str, options: RenameOptions, index: int = 0) -> str:
    """Apply the configured transformations to a single file name."""

    if options.case not in (None, "lower", "upper", "title"):
        raise RenameError(f"unknown case mode: {options.case!r}")

    stem, suffix = _split_name(name)

    for old, new in options.replace:
        stem = stem.replace(old, new)

    for pattern, replacement in options.regex:
        try:
            stem = re.sub(pattern, replacement, stem)
        except re.error as exc:
            raise RenameError(f"invalid regular expression {pattern!r}: {exc}") from exc

    if options.prefix:
        stem = options.prefix + stem
    if options.suffix:
        stem = stem + options.suffix

    if options.case == "lower":
        stem = stem.lower()
    elif options.case == "upper":
        stem = stem.upper()
    elif options.case == "title":
        stem = stem.title()

    if options.sequence is not None:
        if "{n" not in options.sequence.template:
            raise RenameError(
                "sequence template must contain a {n} placeholder, e.g. photo_{n:03d}"
            )
        number = options.sequence.start + index * options.sequence.step
        try:
            stem = options.sequence.template.format(n=number)
        except (KeyError, IndexError, ValueError) as exc:
            raise RenameError(
                f"invalid sequence template {options.sequence.template!r}: {exc}"
            ) from exc

    if options.new_ext is not None:
        new_ext = options.new_ext
        if new_ext and not new_ext.startswith("."):
            new_ext = "." + new_ext
        suffix = new_ext

    return stem + suffix


def _validate_filename(name: str) -> None:
    if not name or name in {".", ".."}:
        raise RenameError(f"resulting file name is invalid: {name!r}")
    if "/" in name or "\\" in name or "\x00" in name:
        raise RenameError(
            f"resulting file name may not contain path separators: {name!r}"
        )
    if name == JOURNAL_NAME:
        raise RenameError(
            f"resulting file name clashes with the undo journal: {name!r}"
        )
    if os.name == "nt":
        if any(char in WINDOWS_INVALID_CHARS for char in name):
            raise RenameError(
                f"resulting file name contains characters not allowed on Windows: {name!r}"
            )
        if name.endswith((" ", ".")):
            raise RenameError(
                f"resulting file name may not end with a space or dot on Windows: {name!r}"
            )
        if name.split(".")[0].upper() in WINDOWS_RESERVED:
            raise RenameError(
                f"resulting file name is reserved on Windows: {name!r}"
            )


def _iter_candidate_files(root: Path, recursive: bool) -> Iterable[Path]:
    if recursive:
        for dirpath, dirnames, filenames in os.walk(root):
            base = Path(dirpath)
            dirnames[:] = sorted(
                name
                for name in dirnames
                if name not in SKIPPED_DIRS and not (base / name).is_symlink()
            )
            for filename in sorted(filenames):
                path = base / filename
                if (
                    filename == JOURNAL_NAME
                    or path.is_symlink()
                    or not path.is_file()
                ):
                    continue
                yield path
    else:
        for path in sorted(root.iterdir(), key=lambda item: natural_key(item.name)):
            if (
                path.name == JOURNAL_NAME
                or path.is_symlink()
                or not path.is_file()
            ):
                continue
            yield path


def select_files(
    root: Path,
    recursive: bool = False,
    includes: Sequence[str] = (),
    excludes: Sequence[str] = (),
    extensions: Sequence[str] = (),
) -> List[Path]:
    """Collect files below *root* that match the supplied filters."""

    root = Path(root)
    if not root.is_dir():
        raise RenameError(f"not a directory: {root}")

    include_patterns = tuple(includes)
    exclude_patterns = tuple(excludes)
    normalized_exts = {
        ext.lower() if ext.startswith(".") else "." + ext.lower()
        for ext in extensions
        if ext
    }

    selected: List[Path] = []
    for path in _iter_candidate_files(root, recursive):
        name = path.name
        if include_patterns and not any(
            fnmatch.fnmatch(name, pattern) for pattern in include_patterns
        ):
            continue
        if exclude_patterns and any(
            fnmatch.fnmatch(name, pattern) for pattern in exclude_patterns
        ):
            continue
        if normalized_exts and path.suffix.lower() not in normalized_exts:
            continue
        selected.append(path)
    return selected


def build_plan(
    files: Iterable[Path],
    options: RenameOptions,
    sort: str = "name",
) -> List[RenameOp]:
    """Turn matched files into a concrete, ordered rename plan."""

    validate_options(options)
    ordered = list(files)
    if sort == "name":
        ordered.sort(key=lambda path: natural_key(path.name))
    elif sort == "mtime":
        ordered.sort(key=lambda path: (path.stat().st_mtime, natural_key(path.name)))
    elif sort == "size":
        ordered.sort(key=lambda path: (path.stat().st_size, natural_key(path.name)))
    else:
        raise RenameError(f"unknown sort key: {sort!r}")

    plan: List[RenameOp] = []
    for index, path in enumerate(ordered):
        new_name = transform_name(path.name, options, index)
        _validate_filename(new_name)
        if new_name == path.name:
            continue
        plan.append(RenameOp(source=path, target=path.parent / new_name))
    return plan


def check_plan(plan: Iterable[RenameOp]) -> List[str]:
    """Return human-readable conflict descriptions (empty when safe)."""

    ops = list(plan)
    conflicts: List[str] = []
    sources = {_norm_key(op.source) for op in ops}
    seen_targets: Dict[str, RenameOp] = {}

    for op in ops:
        key = _norm_key(op.target)
        if key in seen_targets:
            conflicts.append(
                f"multiple files map to the same target: {op.target}"
            )
        else:
            seen_targets[key] = op
        if op.target.exists() and not _same_file(op.source, op.target):
            if key not in sources:
                conflicts.append(f"target already exists: {op.target}")
    return conflicts


def filter_conflicts(plan: Iterable[RenameOp]) -> Tuple[List[RenameOp], List[Tuple[RenameOp, str]]]:
    """Drop conflicting operations (first candidate wins) until stable."""

    pending = list(plan)
    skipped: List[Tuple[RenameOp, str]] = []

    while True:
        sources = {_norm_key(op.source) for op in pending}
        target_counts: Dict[str, int] = {}
        for op in pending:
            key = _norm_key(op.target)
            target_counts[key] = target_counts.get(key, 0) + 1

        kept: List[RenameOp] = []
        seen_targets: set = set()
        dropped = False

        for op in pending:
            key = _norm_key(op.target)
            reason: Optional[str] = None
            if key in seen_targets:
                reason = "multiple files map to the same target"
            elif (
                key != _norm_key(op.source)
                and op.target.exists()
                and not _same_file(op.source, op.target)
                and key not in sources
            ):
                reason = "target already exists"

            if reason is not None:
                skipped.append((op, reason))
                dropped = True
            else:
                seen_targets.add(key)
                kept.append(op)

        if not dropped:
            return kept, skipped
        pending = kept


def _temp_path(path: Path) -> Path:
    while True:
        candidate = path.parent / f".renamekit-tmp-{uuid.uuid4().hex}"
        if not candidate.exists():
            return candidate


def _write_journal(root: Path, plan: Sequence[RenameOp]) -> None:
    data = {
        "version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "operations": [
            {
                "from": os.path.relpath(op.source, root),
                "to": os.path.relpath(op.target, root),
            }
            for op in plan
        ],
    }
    fd, temp_name = tempfile.mkstemp(
        prefix=".renamekit-journal-", dir=str(root), text=True
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
        os.replace(temp_name, root / JOURNAL_NAME)
    except OSError:
        try:
            os.unlink(temp_name)
        except OSError:
            pass
        raise


def execute_plan(
    plan: Iterable[RenameOp],
    root: Optional[Path] = None,
    write_journal: bool = True,
) -> None:
    """Apply *plan* with a two-phase rename so chains and swaps are safe.

    Files are first moved to unique temporary names in the same directory and
    then moved to their targets. On failure the completed moves are rolled
    back as far as possible and :class:`RenameError` is raised.
    """

    ops = list(plan)
    if not ops:
        return

    missing = [op.source for op in ops if not op.source.exists()]
    if missing:
        raise RenameError(
            "source file no longer exists: " + ", ".join(str(path) for path in missing)
        )

    conflicts = check_plan(ops)
    if conflicts:
        raise PlanConflictError(conflicts)

    moved: List[Tuple[Path, Path]] = []
    finalized: List[Tuple[Path, Path]] = []
    try:
        for op in ops:
            temp = _temp_path(op.source)
            os.rename(op.source, temp)
            moved.append((op.source, temp))

        for op, (source, temp) in zip(ops, moved):
            os.rename(temp, op.target)
            finalized.append((temp, op.target))
    except OSError as exc:
        for temp, target in reversed(finalized):
            try:
                os.rename(target, temp)
            except OSError:
                pass
        for source, temp in reversed(moved):
            if temp.exists():
                try:
                    os.rename(temp, source)
                except OSError:
                    pass
        raise RenameError(f"rename failed and was rolled back where possible: {exc}") from exc

    if write_journal and root is not None:
        try:
            _write_journal(Path(root), ops)
        except OSError as exc:
            raise RenameError(
                "files were renamed, but the undo record could not be written: "
                f"{exc}"
            ) from exc


def _safe_join(root: Path, relative: str) -> Path:
    candidate_path = Path(relative)
    if candidate_path.is_absolute() or ".." in candidate_path.parts:
        raise RenameError(f"unsafe path in undo record: {relative!r}")
    root = root.resolve()
    candidate = (root / candidate_path).resolve()
    try:
        candidate.relative_to(root)
    except ValueError as exc:
        raise RenameError(f"unsafe path in undo record: {relative!r}") from exc
    return candidate


def load_undo_plan(root: Path) -> Tuple[List[RenameOp], dict]:
    """Load the last undo record and return reverse operations and raw data."""

    root = Path(root)
    journal = root / JOURNAL_NAME
    if not journal.is_file():
        raise RenameError(f"no undo record found in {root}")
    try:
        data = json.loads(journal.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RenameError(f"cannot read undo record {journal}: {exc}") from exc
    if not isinstance(data, dict) or data.get("version") != 1:
        raise RenameError("unsupported or malformed undo record")
    operations = data.get("operations")
    if not isinstance(operations, list) or not operations:
        raise RenameError("undo record contains no operations")

    ops: List[RenameOp] = []
    for item in operations:
        if not isinstance(item, dict) or "from" not in item or "to" not in item:
            raise RenameError("malformed operation in undo record")
        current = _safe_join(root, item["to"])
        original = _safe_join(root, item["from"])
        ops.append(RenameOp(source=current, target=original))
    return ops, data


def undo_last(root: Path) -> int:
    """Restore the files recorded by the most recent apply in *root*."""

    root = Path(root)
    ops, _data = load_undo_plan(root)
    execute_plan(ops, root=None, write_journal=False)
    (root / JOURNAL_NAME).unlink()
    return len(ops)
