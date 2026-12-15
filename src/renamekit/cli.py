"""Command-line interface for renamekit."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Iterable, List, Optional, Sequence

from . import __version__
from .core import (
    JOURNAL_NAME,
    PlanConflictError,
    RenameError,
    RenameOptions,
    Sequence as NumberSequence,
    build_plan,
    check_plan,
    execute_plan,
    filter_conflicts,
    load_undo_plan,
    select_files,
    undo_last,
)


def _display(path: Path, root: Path) -> str:
    try:
        return str(path.relative_to(root))
    except ValueError:
        return str(path)


def _print_plan(plan, root: Path) -> None:
    for op in plan:
        print(f"  {_display(op.source, root)} -> {_display(op.target, root)}")


def _split_extensions(values: Iterable[str]) -> List[str]:
    result: List[str] = []
    for value in values:
        result.extend(part.strip() for part in value.split(",") if part.strip())
    return result


def _build_rename_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="renamekit",
        description="Safely rename many files at once. Preview by default; use --apply to change files.",
        epilog=(
            "Transformations run in this fixed order: "
            "--replace, --regex, --prefix/--suffix, --case, --sequence, --new-ext. "
            "Undo the last apply with: renamekit undo [DIRECTORY] --apply"
        ),
    )
    parser.add_argument(
        "directory",
        nargs="?",
        default=".",
        help="directory whose files should be renamed (default: current directory)",
    )
    parser.add_argument("-r", "--recursive", action="store_true", help="recurse into subdirectories")
    parser.add_argument(
        "--include",
        action="append",
        default=[],
        metavar="GLOB",
        help="only rename files matching this glob (repeatable)",
    )
    parser.add_argument(
        "--exclude",
        action="append",
        default=[],
        metavar="GLOB",
        help="skip files matching this glob (repeatable)",
    )
    parser.add_argument(
        "--ext",
        action="append",
        default=[],
        metavar="EXT[,EXT...]",
        help="only rename files with these extensions, e.g. --ext .jpg,.png",
    )
    parser.add_argument(
        "--replace",
        action="append",
        nargs=2,
        metavar=("OLD", "NEW"),
        help="replace literal text in file stems (repeatable)",
    )
    parser.add_argument(
        "--regex",
        action="append",
        nargs=2,
        metavar=("PATTERN", "REPLACEMENT"),
        help="apply a regular expression substitution to file stems (repeatable)",
    )
    parser.add_argument("--prefix", default="", help="text to add before the stem")
    parser.add_argument("--suffix", default="", help="text to add after the stem, before the extension")
    parser.add_argument(
        "--case",
        choices=("lower", "upper", "title"),
        help="change the case of the stem",
    )
    parser.add_argument(
        "--new-ext",
        dest="new_ext",
        metavar="EXT",
        help="replace the extension, e.g. --new-ext .jpg",
    )
    parser.add_argument(
        "--sequence",
        metavar="TEMPLATE",
        help="rename stems using a numbered template, e.g. photo_{n:03d}",
    )
    parser.add_argument("--start", type=int, default=1, help="first number for --sequence (default: 1)")
    parser.add_argument("--step", type=int, default=1, help="increment for --sequence (default: 1)")
    parser.add_argument(
        "--sort",
        choices=("name", "mtime", "size"),
        default="name",
        help="order used for --sequence numbering (default: name, natural order)",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="actually rename files (default is a preview only)",
    )
    parser.add_argument(
        "--on-conflict",
        choices=("error", "skip"),
        default="error",
        help="abort on conflicts or skip conflicting files (default: error)",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def _build_undo_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="renamekit undo",
        description="Restore files from the last rename record in a directory.",
    )
    parser.add_argument(
        "directory",
        nargs="?",
        default=".",
        help="directory containing the undo record (default: current directory)",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="actually restore files (default is a preview only)",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def _run_rename(argv: Sequence[str]) -> int:
    parser = _build_rename_parser()
    args = parser.parse_args(list(argv))

    root = Path(args.directory).expanduser()
    if not root.is_dir():
        print(f"error: not a directory: {root}", file=sys.stderr)
        return 1
    root = root.resolve()

    options = RenameOptions(
        replace=[(old, new) for old, new in (args.replace or [])],
        regex=[(pattern, replacement) for pattern, replacement in (args.regex or [])],
        prefix=args.prefix or "",
        suffix=args.suffix or "",
        case=args.case,
        new_ext=args.new_ext,
        sequence=(
            NumberSequence(args.sequence, args.start, args.step)
            if args.sequence
            else None
        ),
    )
    if not (
        options.replace
        or options.regex
        or options.prefix
        or options.suffix
        or options.case
        or options.new_ext is not None
        or options.sequence is not None
    ):
        print(
            "error: no rename rule given (use --replace, --regex, --prefix, "
            "--suffix, --case, --new-ext, or --sequence)",
            file=sys.stderr,
        )
        return 2

    try:
        files = select_files(
            root,
            recursive=args.recursive,
            includes=args.include or (),
            excludes=args.exclude or (),
            extensions=_split_extensions(args.ext),
        )
        if not files:
            print("No matching files.")
            return 0

        plan = build_plan(files, options, sort=args.sort)
        skipped = []
        if args.on_conflict == "skip":
            plan, skipped = filter_conflicts(plan)
        else:
            conflicts = check_plan(plan)
            if conflicts:
                raise PlanConflictError(conflicts)
    except RenameError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    for op, reason in skipped:
        print(
            f"skip: {_display(op.source, root)} -> {_display(op.target, root)} ({reason})",
            file=sys.stderr,
        )

    if not plan:
        print("No renames to perform.")
        return 0

    if not args.apply:
        print(
            f"Dry run: {len(plan)} rename(s) planned. "
            "Re-run with --apply to perform them."
        )
        _print_plan(plan, root)
        return 0

    try:
        execute_plan(plan, root=root)
    except RenameError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    print(f"Renamed {len(plan)} file(s).")
    print(
        f"Undo record: {JOURNAL_NAME} "
        f"(run 'renamekit undo {args.directory}' to preview, add --apply to restore)"
    )
    return 0


def _run_undo(argv: Sequence[str]) -> int:
    parser = _build_undo_parser()
    args = parser.parse_args(list(argv))

    root = Path(args.directory).expanduser()
    if not root.is_dir():
        print(f"error: not a directory: {root}", file=sys.stderr)
        return 1
    root = root.resolve()

    try:
        ops, record = load_undo_plan(root)
    except (RenameError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if not args.apply:
        created = record.get("created_at", "unknown time")
        print(f"Undo preview ({len(ops)} rename(s), recorded {created}):")
        _print_plan(ops, root)
        print("Re-run with --apply to restore these files.")
        return 0

    try:
        count = undo_last(root)
    except (RenameError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    print(f"Restored {count} file(s).")
    return 0


def _run_gui(argv: Sequence[str]) -> int:
    parser = argparse.ArgumentParser(
        prog="renamekit gui",
        description="Open the optional desktop interface for renamekit.",
    )
    parser.add_argument(
        "directory",
        nargs="?",
        default=".",
        help="folder to show when the window opens (default: current directory)",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = parser.parse_args(list(argv))

    root = Path(args.directory).expanduser()
    if not root.is_dir():
        print(f"error: not a directory: {root}", file=sys.stderr)
        return 1

    try:
        from .gui import launch
    except ImportError as exc:
        print(
            "error: the desktop interface needs Tkinter, which is not available "
            f"in this Python installation ({exc})",
            file=sys.stderr,
        )
        return 1

    try:
        return launch(root.resolve())
    except RenameError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Entry point; returns the process exit code."""

    arguments = list(sys.argv[1:] if argv is None else argv)
    if arguments and arguments[0] == "undo":
        return _run_undo(arguments[1:])
    if arguments and arguments[0] == "gui":
        return _run_gui(arguments[1:])
    return _run_rename(arguments)


if __name__ == "__main__":
    raise SystemExit(main())
