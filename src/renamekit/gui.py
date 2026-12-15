"""Optional Tkinter desktop interface for renamekit.

The GUI is a thin layer over :mod:`renamekit.core`. It never renames files
itself, so previews, conflict checks, two-phase execution, and undo behave
exactly as they do on the command line.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from . import __version__
from .core import (
    JOURNAL_NAME,
    RenameError,
    RenameOp,
    RenameOptions,
    Sequence as NumberSequence,
    build_plan,
    check_plan,
    execute_plan,
    load_undo_plan,
    select_files,
    undo_last,
)

CASE_CHOICES = ("(unchanged)", "lower", "upper", "title")
SORT_CHOICES = ("name", "mtime", "size")


def _display(path: Path, root: Path) -> str:
    try:
        return str(path.relative_to(root))
    except ValueError:
        return str(path)


def _split_csv(text: str) -> List[str]:
    return [part.strip() for part in text.split(",") if part.strip()]


class RenameKitApp:
    """Main desktop window."""

    def __init__(self, root: tk.Tk, initial_directory: Optional[Path] = None) -> None:
        self.root = root
        self.root.title(f"renamekit {__version__} - Safe batch file renamer")
        self.root.minsize(960, 640)

        self._plan: Optional[List[RenameOp]] = None
        self._plan_root: Optional[Path] = None
        self._suppress_changes = True

        start_dir = Path(initial_directory) if initial_directory is not None else Path.cwd()
        self.directory_var = tk.StringVar(value=str(start_dir))
        self.replace_old_var = tk.StringVar()
        self.replace_new_var = tk.StringVar()
        self.regex_pattern_var = tk.StringVar()
        self.regex_replace_var = tk.StringVar()
        self.prefix_var = tk.StringVar()
        self.suffix_var = tk.StringVar()
        self.case_var = tk.StringVar(value=CASE_CHOICES[0])
        self.new_ext_var = tk.StringVar()
        self.remove_ext_var = tk.BooleanVar(value=False)
        self.sequence_var = tk.StringVar()
        self.start_var = tk.StringVar(value="1")
        self.step_var = tk.StringVar(value="1")
        self.extensions_var = tk.StringVar()
        self.include_var = tk.StringVar()
        self.exclude_var = tk.StringVar()
        self.sort_var = tk.StringVar(value=SORT_CHOICES[0])
        self.recursive_var = tk.BooleanVar(value=False)
        self.status_var = tk.StringVar(
            value="Choose a folder, describe the rename, then click Preview."
        )

        self._build_widgets()
        self._install_traces()
        self._suppress_changes = False
        self._on_directory_changed()

    # ------------------------------------------------------------------ UI
    def _build_widgets(self) -> None:
        style = ttk.Style(self.root)
        style.configure("Hint.TLabel", foreground="#666666")

        container = ttk.Frame(self.root, padding=12)
        container.pack(fill="both", expand=True)

        directory_bar = ttk.Frame(container)
        directory_bar.pack(fill="x", pady=(0, 8))
        ttk.Label(directory_bar, text="Folder").pack(side="left")
        self.directory_entry = ttk.Entry(
            directory_bar, textvariable=self.directory_var
        )
        self.directory_entry.pack(side="left", fill="x", expand=True, padx=8)
        ttk.Button(directory_bar, text="Browse...", command=self._browse).pack(
            side="left"
        )

        options_frame = ttk.Frame(container)
        options_frame.pack(fill="x", pady=(0, 8))
        options_frame.columnconfigure(0, weight=1)
        options_frame.columnconfigure(1, weight=1)

        rules = ttk.LabelFrame(options_frame, text="Rename rules", padding=10)
        rules.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        rules.columnconfigure(1, weight=1)
        rules.columnconfigure(3, weight=1)

        ttk.Label(rules, text="Replace").grid(row=0, column=0, sticky="w")
        ttk.Entry(rules, textvariable=self.replace_old_var, width=14).grid(
            row=0, column=1, sticky="ew", padx=(4, 8)
        )
        ttk.Label(rules, text="with").grid(row=0, column=2, sticky="w")
        ttk.Entry(rules, textvariable=self.replace_new_var, width=14).grid(
            row=0, column=3, sticky="ew", padx=(4, 0)
        )

        ttk.Label(rules, text="Regex").grid(row=1, column=0, sticky="w", pady=(6, 0))
        ttk.Entry(rules, textvariable=self.regex_pattern_var, width=14).grid(
            row=1, column=1, sticky="ew", padx=(4, 8), pady=(6, 0)
        )
        ttk.Label(rules, text="with").grid(row=1, column=2, sticky="w", pady=(6, 0))
        ttk.Entry(rules, textvariable=self.regex_replace_var, width=14).grid(
            row=1, column=3, sticky="ew", padx=(4, 0), pady=(6, 0)
        )

        ttk.Label(rules, text="Prefix").grid(row=2, column=0, sticky="w", pady=(6, 0))
        ttk.Entry(rules, textvariable=self.prefix_var, width=14).grid(
            row=2, column=1, sticky="ew", padx=(4, 8), pady=(6, 0)
        )
        ttk.Label(rules, text="Suffix").grid(row=2, column=2, sticky="w", pady=(6, 0))
        ttk.Entry(rules, textvariable=self.suffix_var, width=14).grid(
            row=2, column=3, sticky="ew", padx=(4, 0), pady=(6, 0)
        )

        ttk.Label(rules, text="Case").grid(row=3, column=0, sticky="w", pady=(6, 0))
        ttk.Combobox(
            rules,
            textvariable=self.case_var,
            values=CASE_CHOICES,
            state="readonly",
            width=12,
        ).grid(row=3, column=1, sticky="w", padx=(4, 8), pady=(6, 0))
        ttk.Label(rules, text="New extension").grid(
            row=3, column=2, sticky="w", pady=(6, 0)
        )
        ttk.Entry(rules, textvariable=self.new_ext_var, width=14).grid(
            row=3, column=3, sticky="ew", padx=(4, 0), pady=(6, 0)
        )

        ttk.Label(rules, text="Sequence").grid(row=4, column=0, sticky="w", pady=(6, 0))
        ttk.Entry(rules, textvariable=self.sequence_var, width=14).grid(
            row=4, column=1, sticky="ew", padx=(4, 8), pady=(6, 0)
        )
        sequence_meta = ttk.Frame(rules)
        sequence_meta.grid(row=4, column=2, columnspan=2, sticky="w", pady=(6, 0))
        ttk.Label(sequence_meta, text="Start").pack(side="left")
        ttk.Entry(sequence_meta, textvariable=self.start_var, width=6).pack(
            side="left", padx=(4, 10)
        )
        ttk.Label(sequence_meta, text="Step").pack(side="left")
        ttk.Entry(sequence_meta, textvariable=self.step_var, width=6).pack(
            side="left", padx=(4, 0)
        )

        ttk.Checkbutton(
            rules,
            text="Remove extension (ignore 'New extension')",
            variable=self.remove_ext_var,
        ).grid(row=5, column=1, columnspan=3, sticky="w", pady=(8, 0))

        selection = ttk.LabelFrame(
            options_frame, text="Selection and ordering", padding=10
        )
        selection.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        selection.columnconfigure(1, weight=1)

        ttk.Label(selection, text="Extensions").grid(row=0, column=0, sticky="w")
        ttk.Entry(selection, textvariable=self.extensions_var, width=14).grid(
            row=0, column=1, sticky="ew", padx=(4, 0)
        )
        ttk.Label(
            selection,
            text="Comma-separated, e.g. .jpg,.png",
            style="Hint.TLabel",
        ).grid(row=1, column=1, sticky="w", padx=(4, 0))

        ttk.Label(selection, text="Include globs").grid(
            row=2, column=0, sticky="w", pady=(6, 0)
        )
        ttk.Entry(selection, textvariable=self.include_var, width=14).grid(
            row=2, column=1, sticky="ew", padx=(4, 0), pady=(6, 0)
        )
        ttk.Label(selection, text="Exclude globs").grid(
            row=3, column=0, sticky="w", pady=(6, 0)
        )
        ttk.Entry(selection, textvariable=self.exclude_var, width=14).grid(
            row=3, column=1, sticky="ew", padx=(4, 0), pady=(6, 0)
        )
        ttk.Label(
            selection,
            text="Comma-separated. Empty means no filter.",
            style="Hint.TLabel",
        ).grid(row=4, column=1, sticky="w", padx=(4, 0))

        ttk.Label(selection, text="Sort").grid(
            row=5, column=0, sticky="w", pady=(6, 0)
        )
        ttk.Combobox(
            selection,
            textvariable=self.sort_var,
            values=SORT_CHOICES,
            state="readonly",
            width=12,
        ).grid(row=5, column=1, sticky="w", padx=(4, 0), pady=(6, 0))
        ttk.Checkbutton(
            selection, text="Include subfolders", variable=self.recursive_var
        ).grid(row=6, column=1, sticky="w", padx=(4, 0), pady=(6, 0))

        actions = ttk.Frame(container)
        actions.pack(fill="x", pady=(0, 8))
        self.preview_button = ttk.Button(
            actions, text="Preview", command=self.preview
        )
        self.preview_button.pack(side="left")
        self.apply_button = ttk.Button(
            actions, text="Apply", command=self.apply, state="disabled"
        )
        self.apply_button.pack(side="left", padx=(8, 0))
        self.undo_button = ttk.Button(
            actions, text="Undo last", command=self.undo, state="disabled"
        )
        self.undo_button.pack(side="left", padx=(8, 0))
        ttk.Button(actions, text="Clear fields", command=self.clear_fields).pack(
            side="right"
        )

        table_frame = ttk.Frame(container)
        table_frame.pack(fill="both", expand=True)
        table_frame.rowconfigure(0, weight=1)
        table_frame.columnconfigure(0, weight=1)

        self.tree = ttk.Treeview(
            table_frame,
            columns=("current", "new", "status"),
            show="headings",
            selectmode="browse",
        )
        self.tree.heading("current", text="Current name")
        self.tree.heading("new", text="New name")
        self.tree.heading("status", text="Status")
        self.tree.column("current", width=360, anchor="w")
        self.tree.column("new", width=360, anchor="w")
        self.tree.column("status", width=100, anchor="center", stretch=False)
        self.tree.tag_configure("conflict", foreground="#b42318")
        self.tree.grid(row=0, column=0, sticky="nsew")

        scrollbar = ttk.Scrollbar(
            table_frame, orient="vertical", command=self.tree.yview
        )
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=scrollbar.set)

        status_bar = ttk.Frame(container)
        status_bar.pack(fill="x", pady=(8, 0))
        ttk.Label(status_bar, textvariable=self.status_var, anchor="w").pack(
            fill="x"
        )
        ttk.Label(
            status_bar, text=f"renamekit {__version__}", style="Hint.TLabel"
        ).pack(side="right")

    def _install_traces(self) -> None:
        self.directory_var.trace_add("write", self._on_directory_changed)
        for var in (
            self.replace_old_var,
            self.replace_new_var,
            self.regex_pattern_var,
            self.regex_replace_var,
            self.prefix_var,
            self.suffix_var,
            self.case_var,
            self.new_ext_var,
            self.remove_ext_var,
            self.sequence_var,
            self.start_var,
            self.step_var,
            self.extensions_var,
            self.include_var,
            self.exclude_var,
            self.sort_var,
            self.recursive_var,
        ):
            var.trace_add("write", self._on_setting_change)

    # ------------------------------------------------------------- helpers
    def _on_directory_changed(self, *_args: object) -> None:
        if self._suppress_changes:
            return
        self._clear_preview()
        self._update_undo_button()
        self._set_status("Folder changed - click Preview to see the plan.")

    def _on_setting_change(self, *_args: object) -> None:
        if self._suppress_changes:
            return
        self._clear_preview()
        self._set_status("Settings changed - click Preview to see the new plan.")

    def _set_status(self, message: str) -> None:
        self.status_var.set(message)

    def _clear_preview(self) -> None:
        self._plan = None
        self._plan_root = None
        if hasattr(self, "tree"):
            children = self.tree.get_children()
            if children:
                self.tree.delete(*children)
        if hasattr(self, "apply_button"):
            self.apply_button.config(state="disabled")

    def _show_error(self, title: str, message: str) -> None:
        self._set_status(f"{title}: {message}")
        messagebox.showerror("renamekit", f"{title}:\n{message}", parent=self.root)

    def _root_dir(self) -> Path:
        text = self.directory_var.get().strip()
        if not text:
            raise RenameError("choose a folder first")
        root = Path(text).expanduser()
        if not root.is_dir():
            raise RenameError(f"not a directory: {root}")
        return root.resolve()

    def _browse(self) -> None:
        current = self.directory_var.get().strip()
        initial = current if current and Path(current).expanduser().is_dir() else str(
            Path.cwd()
        )
        chosen = filedialog.askdirectory(
            title="Choose a folder", initialdir=initial, parent=self.root
        )
        if chosen:
            self.directory_var.set(chosen)

    def _update_undo_button(self) -> None:
        try:
            root = self._root_dir()
            has_record = (root / JOURNAL_NAME).is_file()
        except RenameError:
            has_record = False
        self.undo_button.config(state="normal" if has_record else "disabled")

    @staticmethod
    def _int_value(text: str, label: str, default: int) -> int:
        text = text.strip()
        if not text:
            return default
        try:
            return int(text)
        except ValueError as exc:
            raise RenameError(f"{label} must be an integer") from exc

    def _collect_options(self) -> RenameOptions:
        replace: List[Tuple[str, str]] = []
        old = self.replace_old_var.get()
        new = self.replace_new_var.get()
        if old:
            replace.append((old, new))
        elif new:
            raise RenameError(
                "replace: enter the text to find in the left field"
            )

        regex: List[Tuple[str, str]] = []
        pattern = self.regex_pattern_var.get()
        replacement = self.regex_replace_var.get()
        if pattern:
            regex.append((pattern, replacement))
        elif replacement:
            raise RenameError("regex: enter a pattern in the left field")

        case_value = self.case_var.get()
        case = None if case_value == CASE_CHOICES[0] else case_value

        new_ext: Optional[str] = None
        if self.remove_ext_var.get():
            new_ext = ""
        elif self.new_ext_var.get().strip():
            new_ext = self.new_ext_var.get().strip()

        sequence: Optional[NumberSequence] = None
        sequence_text = self.sequence_var.get().strip()
        if sequence_text:
            sequence = NumberSequence(
                sequence_text,
                self._int_value(self.start_var.get(), "Start", 1),
                self._int_value(self.step_var.get(), "Step", 1),
            )

        options = RenameOptions(
            replace=replace,
            regex=regex,
            prefix=self.prefix_var.get(),
            suffix=self.suffix_var.get(),
            case=case,
            new_ext=new_ext,
            sequence=sequence,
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
            raise RenameError("no rename rule given - fill in at least one rule field")
        return options

    def _populate(
        self,
        plan: Sequence[RenameOp],
        conflicts: Sequence[str],
        root: Path,
    ) -> None:
        children = self.tree.get_children()
        if children:
            self.tree.delete(*children)
        for index, op in enumerate(plan):
            conflict = any(str(op.target) in message for message in conflicts)
            self.tree.insert(
                "",
                "end",
                iid=str(index),
                values=(
                    _display(op.source, root),
                    _display(op.target, root),
                    "conflict" if conflict else "ready",
                ),
                tags=("conflict",) if conflict else (),
            )

    # ------------------------------------------------------------- actions
    def preview(self) -> None:
        self._clear_preview()
        try:
            root = self._root_dir()
            options = self._collect_options()
            files = select_files(
                root,
                recursive=self.recursive_var.get(),
                includes=_split_csv(self.include_var.get()),
                excludes=_split_csv(self.exclude_var.get()),
                extensions=_split_csv(self.extensions_var.get()),
            )
            plan = build_plan(files, options, sort=self.sort_var.get())
            conflicts = check_plan(plan)
        except (RenameError, OSError) as exc:
            self._show_error("Cannot preview", str(exc))
            return

        self._plan = plan
        self._plan_root = root
        self._populate(plan, conflicts, root)
        self._update_undo_button()
        if conflicts:
            self.apply_button.config(state="disabled")
            self._set_status(
                f"{len(conflicts)} conflict(s) found - fix the rules or selection before applying."
            )
        elif not plan:
            self.apply_button.config(state="disabled")
            self._set_status("No renames to perform.")
        else:
            self.apply_button.config(state="normal")
            self._set_status(
                f"{len(plan)} rename(s) planned. Review the table, then click Apply."
            )

    def apply(self) -> None:
        if self._plan is None or self._plan_root is None:
            self._set_status("Click Preview first.")
            return
        try:
            current_root = self._root_dir()
        except RenameError as exc:
            self._show_error("Cannot apply", str(exc))
            return
        if current_root != self._plan_root:
            self._clear_preview()
            self._show_error("Cannot apply", "the folder changed after the preview")
            return

        plan = self._plan
        root = self._plan_root
        if not messagebox.askyesno(
            "Apply renames",
            f"Rename {len(plan)} file(s) in:\n{root}\n\n"
            "An undo record will be written. Continue?",
            parent=self.root,
        ):
            return
        try:
            execute_plan(plan, root=root)
        except (RenameError, OSError) as exc:
            self._show_error("Apply failed", str(exc))
            return
        count = len(plan)
        self._clear_preview()
        self._update_undo_button()
        self._set_status(
            f"Renamed {count} file(s). Use 'Undo last' to restore them."
        )

    def undo(self) -> None:
        try:
            root = self._root_dir()
            ops, record = load_undo_plan(root)
        except (RenameError, OSError) as exc:
            self._show_error("Cannot undo", str(exc))
            return
        created = record.get("created_at", "unknown time")
        if not messagebox.askyesno(
            "Undo last rename",
            f"Restore {len(ops)} file(s) in:\n{root}\n\n"
            f"Recorded at {created}. Continue?",
            parent=self.root,
        ):
            return
        try:
            count = undo_last(root)
        except (RenameError, OSError) as exc:
            self._show_error("Undo failed", str(exc))
            return
        self._clear_preview()
        self._update_undo_button()
        self._set_status(f"Restored {count} file(s).")

    def clear_fields(self) -> None:
        self._suppress_changes = True
        try:
            for var in (
                self.replace_old_var,
                self.replace_new_var,
                self.regex_pattern_var,
                self.regex_replace_var,
                self.prefix_var,
                self.suffix_var,
                self.new_ext_var,
                self.sequence_var,
                self.extensions_var,
                self.include_var,
                self.exclude_var,
            ):
                var.set("")
            self.case_var.set(CASE_CHOICES[0])
            self.start_var.set("1")
            self.step_var.set("1")
            self.sort_var.set(SORT_CHOICES[0])
            self.recursive_var.set(False)
            self.remove_ext_var.set(False)
        finally:
            self._suppress_changes = False
        self._clear_preview()
        self._set_status(
            "Fields cleared - describe a new rename, then click Preview."
        )


def launch(initial_directory: Optional[Path] = None) -> int:
    """Open the desktop interface and block until the window is closed."""

    try:
        root = tk.Tk()
    except tk.TclError as exc:
        raise RenameError(f"cannot start the desktop interface: {exc}") from exc
    RenameKitApp(root, initial_directory)
    root.mainloop()
    return 0


if __name__ == "__main__":
    directory = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    raise SystemExit(launch(directory))
