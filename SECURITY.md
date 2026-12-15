# Security policy

## Supported versions

The latest released minor version (currently `0.2.x`) receives security fixes.

## Reporting a vulnerability

Please do not open a public issue for a security problem. Use GitHub's private
vulnerability reporting:

<https://github.com/AQianMo123k/renamekit/security/advisories/new>

Include a short description, the affected version, and a minimal reproduction
that does not contain personal files or paths. You can expect an initial
response within a few days.

## Scope

Areas of particular interest:

- renamekit must never overwrite an unrelated existing file;
- resulting names may not escape the selected directory;
- undo records may not reference paths outside the undo root;
- the CLI and GUI must keep preview-by-default and confirmation behavior.

The tool renames files on your own machine and does not make network requests.
