# renamekit

[![CI](https://github.com/AQianMo123k/renamekit/actions/workflows/ci.yml/badge.svg)](https://github.com/AQianMo123k/renamekit/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/AQianMo123k/renamekit?display_name=tag)](https://github.com/AQianMo123k/renamekit/releases)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

**Safe, scriptable batch file renaming** — preview every change first, catch collisions before they happen, and undo the last run in one command.

renamekit is a small command-line tool written in pure Python (standard library only), with an optional Tkinter desktop window. It is designed for the everyday messy job of renaming many files at once without risking your data.

## Features

- **Dry run by default** — you only change files when you add `--apply`.
- **Transformations** — literal replace, regular expressions, prefix/suffix, case conversion, extension changes, and numbered sequences.
- **Filters and ordering** — glob include/exclude, extension filter, recursion, and sorting by name (natural order), modification time, or size.
- **Conflict detection** — refuses to overwrite existing files or let two files map to the same target. `--on-conflict skip` drops the conflicting files instead.
- **Two-phase execution** — chains and swaps such as `a -> b`, `b -> a` work correctly and are rolled back on error.
- **Undo** — every successful `--apply` writes `.renamekit-undo.json`; `renamekit undo` restores the previous names.
- **Optional desktop interface** — `renamekit gui` offers the same preview, conflict highlighting, apply, and undo flow in Tkinter.
- **Safe defaults** — symlinks, `.git`, `.svn`, `node_modules`, and virtual environments are skipped when recursing; the undo journal is never treated as a rename candidate.
- **Zero runtime dependencies** — the CLI runs on Python 3.9+ on Windows, macOS, and Linux using only the standard library; the GUI additionally uses stdlib Tkinter.

## Installation

renamekit is not published on PyPI yet, so install it from source:

```bash
git clone https://github.com/AQianMo123k/renamekit.git
cd renamekit
python -m pip install .
```

Release notes are in [CHANGELOG.md](CHANGELOG.md) and on the
[releases page](https://github.com/AQianMo123k/renamekit/releases).

Or use [pipx](https://pipx.pypa.io/) if you want it in its own isolated environment:

```bash
pipx install .
```

For development, install in editable mode with the test dependency:

```bash
python -m pip install -e ".[dev]"
```

The desktop interface needs Tkinter, which ships with the official Windows and
macOS Python installers. On some Linux distributions install it separately
(for example `sudo apt install python3-tk`). Check availability with
`python -m tkinter`.

## Quick start

```bash
# 1. Preview: replace "IMG_" with "holiday_" in JPEG file names
renamekit "C:\photos" --ext .jpg --replace IMG_ holiday_

# 2. Looks right? Apply the same plan
renamekit "C:\photos" --ext .jpg --replace IMG_ holiday_ --apply

# 3. Changed your mind? Preview the undo, then restore
renamekit undo "C:\photos"
renamekit undo "C:\photos" --apply
```

Or use the desktop window for the same workflow:

```bash
renamekit gui "C:\photos"
```

Example preview:

```text
Dry run: 2 rename(s) planned. Re-run with --apply to perform them.
  IMG_001.jpg -> holiday_001.jpg
  IMG_002.jpg -> holiday_002.jpg
```

## Usage

```text
renamekit [DIRECTORY] [options]
renamekit undo [DIRECTORY] [--apply]
renamekit gui [DIRECTORY]
```

`DIRECTORY` defaults to the current directory.

### Transformations

Transformations are always applied in this order:

1. `--replace OLD NEW`
2. `--regex PATTERN REPLACEMENT`
3. `--prefix TEXT` and `--suffix TEXT`
4. `--case lower|upper|title`
5. `--sequence TEMPLATE`
6. `--new-ext EXT`

All transformations work on the file **stem** (the name without its final extension), except `--new-ext`, which replaces the extension. Files whose name does not change are left alone.

### Options

| Option | Description |
| --- | --- |
| `-r`, `--recursive` | Recurse into subdirectories (skips `.git`, `.svn`, `.hg`, `node_modules`, virtual environments). |
| `--include GLOB` | Only rename files matching the glob. Repeatable. |
| `--exclude GLOB` | Skip files matching the glob. Repeatable. |
| `--ext EXT[,EXT...]` | Only rename files with these extensions, e.g. `--ext .jpg,.png`. |
| `--replace OLD NEW` | Replace literal text in the stem. Repeatable. |
| `--regex PATTERN REPLACEMENT` | Regular-expression substitution on the stem. Repeatable. |
| `--prefix TEXT` | Add `TEXT` before the stem. |
| `--suffix TEXT` | Add `TEXT` after the stem, before the extension. |
| `--case lower\|upper\|title` | Change the case of the stem. |
| `--new-ext EXT` | Replace the extension, e.g. `--new-ext .jpg`. |
| `--sequence TEMPLATE` | Rename stems using a numbered template, e.g. `photo_{n:03d}`. |
| `--start N` | First number for `--sequence` (default `1`). |
| `--step N` | Increment for `--sequence` (default `1`). |
| `--sort name\|mtime\|size` | Order used for numbering (default `name`, natural order: `2` before `10`). |
| `--apply` | Actually rename files. Without it, renamekit only prints a plan. |
| `--on-conflict error\|skip` | Abort on conflicts (default) or skip the conflicting files. |

`renamekit undo` options:

| Option | Description |
| --- | --- |
| `--apply` | Actually restore the files. Without it, the undo plan is only previewed. |

### Examples

```bash
# Replace a prefix using a regular expression
renamekit ./screenshots --regex "^Screenshot_(.+)" "shot_\1"

# Lowercase every Markdown file name
renamekit ./notes -r --ext .md --case lower

# Number vacation photos by modification time
renamekit ./photos --ext .jpg --sort mtime --sequence "vacation_{n:03d}" --apply

# Only touch PNG files whose names start with "draft"
renamekit ./exports --include "draft*" --ext .png --prefix "final_" --apply

# Preview then undo after a rename went wrong
renamekit ./data --regex "\s+" "_" --apply
renamekit undo ./data --apply
```

Note: this project uses [Python's `re` syntax](https://docs.python.org/3/library/re.html). Use quotes around patterns and replacements in your shell so they reach renamekit unchanged.

For a deeper walkthrough, including filtering details and troubleshooting,
see [docs/USAGE.md](docs/USAGE.md) ([中文](docs/USAGE.zh-CN.md)).

## Desktop interface

![renamekit desktop interface](docs/screenshot.png)

```bash
renamekit gui
renamekit gui "C:\photos"
```

Fill in the same rename rules as the CLI, optionally filter and sort, then
click **Preview**. Nothing changes until you confirm **Apply**. Conflicting
rows are highlighted and Apply stays disabled; editing a rule or filter clears
the preview until you preview again. **Undo last** restores the most recent
apply in that folder.

Preview, apply, and undo call the same core functions as the CLI, including
conflict checks and the two-phase move. See
[docs/USAGE.md](docs/USAGE.md#desktop-interface) for details.

## Safety model

- **Nothing happens without `--apply`.** The default command is a preview.
- **No silent overwrites.** If a target already exists and is not itself part of the rename plan, the run aborts. Duplicate targets also abort.
- **Two-phase renames.** All sources are first moved to unique temporary names in the same directory, then to their final targets. A failure triggers a best-effort rollback.
- **Undo record.** A successful apply writes `.renamekit-undo.json` into the target directory. The next apply in that directory replaces the record, so only the most recent run can be undone.
- **Version-control safety.** Recursive mode skips `.git`, `.hg`, `.svn`, `node_modules`, `.venv`, `venv`, and `__pycache__`. Symbolic links are never renamed.
- **Undo records are validated.** Relative paths that try to escape the directory are rejected.

## Limitations

- Only regular files are renamed; directories are not.
- One undo slot per directory, and undo has no redo.
- Rename rules are entered for each run; saving named presets is on the roadmap.
- The desktop interface is optional and requires Tkinter and a display; it has no saved presets or multi-step undo history yet.
- GUI previews are synchronous: very large folders block the window while they are scanned.

## Development

```bash
python -m pip install -e ".[dev]"
python -m pytest
```

The test suite runs on Linux, macOS, and Windows via GitHub Actions. GUI tests
skip automatically when Tk or a display is unavailable. Contributions are
welcome — see [CONTRIBUTING.md](CONTRIBUTING.md).

For implementation details, see [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## License

[MIT](LICENSE)
