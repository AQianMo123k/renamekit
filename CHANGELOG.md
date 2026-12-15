# Changelog

All notable changes to this project are documented in this file.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Planned

- Optional desktop GUI built on the same core logic
- Saved rename presets
- Multiple undo history entries per directory

## [0.1.0] - 2026-12-15

### Added

- Preview-by-default command-line renamer with `--apply`
- Literal replace, regex, prefix/suffix, case, extension, and sequence rules
- Glob include/exclude, extension filter, recursion, and natural sorting
- Conflict detection and `--on-conflict skip`
- Two-phase execution with rollback for chains and swaps
- Undo journal and `renamekit undo`
- Cross-platform test suite and GitHub Actions CI
