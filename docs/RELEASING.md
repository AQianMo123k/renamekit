# Releasing renamekit

This checklist is for maintainers. The project is currently distributed from
source and through GitHub Releases; PyPI publishing is planned later.

## Before tagging

1. Update `version` in `pyproject.toml` and `__version__` in
   `src/renamekit/__init__.py` together.
2. Move the `[Unreleased]` notes in `CHANGELOG.md` into a dated version
   section.
3. Update the version-specific install or documentation references if any
   user-visible behavior changed.
4. Run the full test suite:

   ```bash
   python -m pip install -e ".[dev]"
   python -m pytest
   ```

5. Build and smoke-test the distribution:

   ```bash
   python -m build
   python -m pip install --force-reinstall dist/renamekit-*.whl
   renamekit --version
   renamekit --help
   ```

6. Commit the release changes and push `main`. Wait for CI to pass before
   tagging when possible.

## Tag and GitHub Release

```bash
git tag -a vX.Y.Z -m "renamekit X.Y.Z"
git push origin vX.Y.Z
```

Create a GitHub Release for the tag, using the matching `CHANGELOG.md` section
as release notes. Do not attach generated files unless they have been tested
and are meant for users.

## Checks after publishing

- The release appears on the repository Releases page.
- The CI badge for `main` is green.
- The README installation command still works from a clean environment.
