# Architecture

renamekit is organized around one UI-agnostic core. The CLI and the optional
desktop interface call the same planning and execution functions, so safety
behavior cannot drift between them.

```text
src/renamekit/
  core.py    selection, name transforms, planning, conflicts, execution, undo
  cli.py     argument parsing and terminal output
  gui.py     optional Tkinter window over core.py
  __init__.py  version and public core exports

tests/
  test_core.py  unit tests for transforms, filtering, and safety
  test_cli.py   end-to-end CLI tests
  test_gui.py   window tests, skipped when Tk/display is unavailable
```

## Core pipeline

Every front end follows the same sequence:

1. **Select files** — `select_files(root, recursive, includes, excludes,
   extensions)` walks regular files, skipping symlinks and the undo record,
   applies name globs and extension filters, and returns paths.
2. **Build a plan** — `build_plan(files, options, sort)` orders candidates,
   runs `transform_name()` for each file, skips unchanged names, validates each
   resulting file name, and returns immutable `RenameOp(source, target)` pairs.
3. **Check conflicts** — `check_plan(plan)` rejects existing targets that are
   not themselves part of the plan, plus duplicate targets. Paths are compared
   with a normalized, case-folded key where the platform requires it.
4. **Confirm** — the CLI prints the plan unless `--apply` is given; the GUI
   shows the table and keeps Apply disabled until a conflict-free preview
   exists.
5. **Execute** — `execute_plan(plan, root)` rechecks missing sources and
   conflicts, then moves all sources to unique temporary names in the same
   directory and finally to their targets. Any `OSError` triggers best-effort
   rollback and raises `RenameError`.
6. **Record undo** — after a successful apply, the CLI and GUI write
   `.renamekit-undo.json` in the top-level directory given to the command.

`transform_name()` applies rules in a fixed order: literal replace, regex,
prefix/suffix, case, sequence, then extension replacement. The sequence
template must contain `{n}` and is formatted with the per-file index. Prefix,
suffix, replacements, regex, and case only affect the stem; `--new-ext` affects
the final suffix.

## Safety invariants

- **Preview is the default.** `--apply` or the GUI Apply button is the only way
  to reach `execute_plan()` from a user action.
- **No silent overwrite.** Conflict detection runs both before display and
  inside `execute_plan()`, so a plan is revalidated at execution time.
- **Two-phase moves.** Temporary names are generated in the source directory
  with a unique UUID suffix. Chains and swaps therefore do not clobber each
  other.
- **Bounded undo paths.** Undo records are loaded through `_safe_join()`, which
  rejects absolute paths and `..` components and verifies resolution stays
  under the root.
- **One undo slot.** A successful apply replaces the journal; undo consumes it.
- **Filename validation.** Resulting names may not contain path separators or
  the NUL character, may not equal the journal name, and are additionally
  checked against Windows reserved names and characters when running on
  Windows.

## Undo record format

```json
{
  "version": 1,
  "created_at": "2026-12-15T00:00:00+00:00",
  "operations": [
    {"from": "old-relative/name.txt", "to": "new-relative/name.txt"}
  ]
}
```

On load, `load_undo_plan()` verifies the dictionary shape, version `1`, and a
non-empty operations list, then converts each entry into a reverse
`RenameOp`. `undo_last()` executes that reverse plan without writing a new
journal, then deletes the record.

## Desktop interface

`gui.py` is a thin Tkinter/ttk layer. It keeps a `RenameKitApp` with Tk
`StringVar`/`BooleanVar` fields, builds the rule and selection panels, and
renders preview rows in a `Treeview`. It imports only from `core.py` and the
package version. Key methods:

- `preview()` — validates the form, calls `select_files`, `build_plan`, and
  `check_plan`, fills the table, and enables Apply only for a non-empty,
  conflict-free plan.
- `apply()` — confirms with `messagebox.askyesno`, checks the preview's root
  still matches the selected folder, then calls `execute_plan()`.
- `undo()` — confirms, loads the journal, calls `undo_last()`, and refreshes
  the Undo button state.
- `_on_setting_change()` — any form edit clears the stale preview and disables
  Apply.

All GUI work is synchronous on the Tk main thread. There is no background
worker, so a very large directory blocks the window while it is scanned. The
module is imported lazily by `cli.py` so the CLI continues to work when
Tkinter is not installed; `launch()` converts a `tk.TclError` into
`RenameError` for a clean command-line error.

## Testing and CI

Core and CLI tests are pure standard-library Python and run on every platform.
GUI tests are guarded by `pytest.importorskip("tkinter")` and a Tk startup
check, so headless Linux CI skips them rather than failing. The CI matrix uses
Python 3.10/3.12/3.14 on Ubuntu 24.04, Windows, and macOS, plus 3.9 on Windows
and macOS where prebuilt interpreters are still available.

## Extending renamekit

- Add new transformations to `RenameOptions` and `transform_name()`, then
  update the fixed-order documentation and tests.
- Keep conflict checks and execution safety in `core.py`; do not duplicate
  them in `cli.py` or `gui.py`.
- New front ends should follow the select → plan → check → confirm → execute
  pipeline and share the undo journal semantics.
