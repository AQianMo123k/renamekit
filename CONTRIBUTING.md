# Contributing to renamekit

Thanks for considering a contribution! Bug reports, documentation fixes, and
small focused features are all welcome.

## Getting started

```bash
git clone https://github.com/AQianMo123k/renamekit.git
cd renamekit
python -m pip install -e ".[dev]"
python -m pytest
```

renamekit targets Python 3.9+ and intentionally has no third-party runtime
dependencies. The optional GUI uses the standard-library Tkinter module.
Please keep it that way unless there is a strong reason.

## Guidelines

- Keep the default behavior safe: never rename files without `--apply`.
- Add or update tests for every behavior change. Tests live in `tests/`.
- Update `README.md`, `README.zh-CN.md`, and the matching guide in `docs/` when
  user-facing behavior changes.
- Keep functions small and focused; the core logic belongs in
  `src/renamekit/core.py` and should stay UI-agnostic.
- Keep safety checks in `core.py`; never duplicate them in the CLI or GUI.
- Follow the existing code style (PEP 8, type hints, no external linters are
  required).

## Reporting bugs

Please include:

- your operating system and Python version;
- the exact command you ran;
- a minimal example of the files involved;
- the output you expected and the output you got.

Never attach files containing personal data. A small synthetic example is best.

## Pull requests

1. Fork the repository and create a topic branch.
2. Make your change and run `python -m pytest`. GUI tests skip automatically
   when Tk or a display is unavailable.
3. Describe what changed, why, and how you tested it.

Maintainers cutting a release can follow [docs/RELEASING.md](docs/RELEASING.md).

By contributing, you agree that your contributions are licensed under the MIT
License.
