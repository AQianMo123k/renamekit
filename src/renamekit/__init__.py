"""renamekit: a safe, scriptable batch file renamer."""

from .core import (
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

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "JOURNAL_NAME",
    "PlanConflictError",
    "RenameError",
    "RenameOp",
    "RenameOptions",
    "Sequence",
    "build_plan",
    "check_plan",
    "execute_plan",
    "filter_conflicts",
    "load_undo_plan",
    "select_files",
    "transform_name",
    "undo_last",
]
