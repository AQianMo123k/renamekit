# renamekit usage guide

renamekit has two front ends over the same core logic:

- `renamekit` — the command-line interface (preview by default)
- `renamekit gui [DIRECTORY]` — an optional Tkinter desktop window

Both preview changes before applying them, detect conflicts, and keep the same
single-slot undo record in the folder being renamed.

## Quick reference

```text
renamekit [DIRECTORY] [options]
renamekit undo [DIRECTORY] [--apply]
renamekit gui [DIRECTORY]
```

`DIRECTORY` defaults to the current directory. The CLI exits with `0` on
success, `1` for a rename/runtime error, and `2` for invalid command-line
arguments.

## Preview, apply, undo

```bash
# Preview only: nothing on disk changes
renamekit "$HOME/photos" --ext .jpg --replace IMG_ holiday_

# Apply the same plan
renamekit "$HOME/photos" --ext .jpg --replace IMG_ holiday_ --apply

# Preview the last undo, then restore
renamekit undo "$HOME/photos"
renamekit undo "$HOME/photos" --apply
```

A successful `--apply` writes `.renamekit-undo.json` to the top folder of the
rename. The next apply in that folder replaces the record. Undo restores the
most recent record and then removes it.

## How a name is built

Transformations run in a fixed order. Replacements, regex, prefix/suffix, and
case work on the **stem** (the name without its final extension); `--new-ext`
then replaces the extension.

1. `--replace OLD NEW` — literal text replacement, repeatable
2. `--regex PATTERN REPLACEMENT` — Python `re.sub` on the stem, repeatable
3. `--prefix TEXT` then `--suffix TEXT` — added to the stem
4. `--case lower|upper|title` — case conversion
5. `--sequence TEMPLATE` — replace the stem using `{n}`, e.g. `photo_{n:03d}`
6. `--new-ext EXT` — replace the extension (a leading dot is optional)

Files whose final name would be unchanged are skipped.

Examples:

```bash
# Regex backreferences use Python's re syntax
renamekit ./screenshots --regex "^Screenshot_(.+)" "shot_\1"

# Number by modification time; numbers start at 100 and step by 10
renamekit ./photos --ext .jpg --sort mtime \
  --sequence "vacation_{n:03d}" --start 100 --step 10

# Change all Markdown names to lowercase
renamekit ./notes -r --ext .md --case lower

# Replace the extension on matching files
renamekit ./raw --include "*.png" --new-ext .jpg --apply
```

## Selecting files

| Option | Meaning |
| --- | --- |
| `-r`, `--recursive` | Include files in subdirectories |
| `--include GLOB` | Keep only names matching the glob; repeatable |
| `--exclude GLOB` | Skip names matching the glob; repeatable |
| `--ext EXT[,EXT...]` | Keep only these extensions; case-insensitive, dot optional |
| `--sort name\|mtime\|size` | Order used for `--sequence`; `name` is natural order |

Globs are matched against the file name (`Path.name`), not the whole path.
`--include` and `--exclude` can be combined; both apply before `--ext`.

Recursive mode skips `.git`, `.hg`, `.svn`, `.venv`, `venv`, `node_modules`,
and `__pycache__`. Symbolic links (to files or directories) are never selected
or renamed. Hidden files are otherwise treated like any other file, except the
undo record `.renamekit-undo.json`, which is always ignored.

## Conflicts and execution safety

Before any file moves, renamekit checks the whole plan:

- a target that already exists and is not itself moved by the plan is a conflict;
- two different sources mapping to the same target is a conflict;
- a swap or chain (`a -> b`, `b -> a`) is allowed because the sources are part
  of the plan.

By default conflicts abort the run and nothing changes. `--on-conflict skip`
keeps non-conflicting operations, reports conflicting ones on stderr, and
skips them. Applying is two-phase: every source is moved to a unique temporary
name in the same folder, then every temporary name is moved to its target. If
a move fails, renamekit rolls back the moves it completed where possible.

The undo record is written after all moves succeed. If writing the record
fails, renamekit reports that files were renamed but that undo is unavailable.

## Desktop interface

```bash
renamekit gui                 # current directory
renamekit gui "C:\photos"     # a specific directory
```

You can also open it directly with `python -m renamekit.gui`.

The window exposes the same rules as the CLI:

1. Choose a folder and fill in any rename rules (replace, regex, prefix/suffix,
   case, new extension, or sequence with start/step).
2. Optionally filter by extension, include/exclude globs, sorting, recursion,
   or the remove-extension checkbox.
3. Click **Preview**. Nothing is changed yet. The table shows current and new
   names; conflicting rows are highlighted and **Apply** stays disabled.
4. Review the plan and click **Apply**. A confirmation dialog appears before
   any file is moved.
5. Use **Undo last** to restore the most recent apply in that folder.

Editing any rule or filter after a preview clears the table and disables
**Apply** until you preview again. Preview, apply, and undo use the same core
functions as the CLI, including conflict checks and the two-phase move.

Tkinter ships with official Windows and macOS Python installers. Some Linux
distributions package it separately, for example `sudo apt install python3-tk`.
If Tkinter or a display is unavailable, the GUI tests are skipped; the CLI has
no runtime dependencies and does not import Tkinter unless `renamekit gui` is
used.

### GUI limits

- The GUI has no saved presets and no multi-step undo history yet.
- It renames regular files only, just like the CLI.
- Very large folders are fetched and previewed in one synchronous pass; the
  preview table is scrollable, but there is no virtualized paging.

## Troubleshooting

- **`error: no rename rule given`** — pass at least one of `--replace`,
  `--regex`, `--prefix`, `--suffix`, `--case`, `--new-ext`, or `--sequence`.
- **`sequence template must contain a {n} placeholder`** — the template passed
  to `--sequence` must format `{n}`, for example `file_{n:02d}`.
- **`target already exists`** — exclude the conflicting source, change the
  pattern, or use `--on-conflict skip`.
- **`no undo record found`** — undo only covers the last successful apply in
  that top-level folder. Changing folders or applying again replaces the
  previous record.
- **`the desktop interface needs Tkinter`** — install the Tk package for your
  Python (Windows/macOS installers usually include it; on Linux try
  `python3-tk`).
