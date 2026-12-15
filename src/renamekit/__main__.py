"""Allow running renamekit with ``python -m renamekit``."""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
