# Changelog

All notable changes to this project are documented in this file.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Planned

- Saved rename presets
- Multiple undo history entries per directory

## [0.2.0] - 2026-12-15

### Added

- Optional Tkinter desktop interface: `renamekit gui [DIRECTORY]`
- GUI preview table, conflict highlighting, apply confirmation, and undo
- GUI tests that skip automatically when Tk or a display is unavailable
- Usage and architecture documentation, plus an interface screenshot
- Release checklist and package manifest for source distributions

### Changed

- CI runs Python 3.10, 3.12, and 3.14 on Ubuntu 24.04, Windows, and macOS
- CI also covers Python 3.9 on Windows and macOS, where prebuilt versions are
  still published
- CI actions updated to `actions/checkout@v7` and `actions/setup-python@v7`
- Packaging metadata uses the SPDX MIT license expression and includes
  changelog and documentation links

## [0.1.0] - 2026-12-15

### Added

- Preview-by-default command-line renamer with `--apply`
- Literal replace, regex, prefix/suffix, case, extension, and sequence rules
- Glob include/exclude, extension filter, recursion, and natural sorting
- Conflict detection and `--on-conflict skip`
- Two-phase execution with rollback for chains and swaps
- Undo journal and `renamekit undo`
- Cross-platform test suite and GitHub Actions CI
