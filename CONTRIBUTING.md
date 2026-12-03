# Contributing

Thanks for helping. The bar is simple: every change comes with evidence.

1. `python -I tests/run_tests.py` passes (offline, no Wallpaper Engine needed).
2. A new or changed behaviour has a test in `tests/test_forge.py`.
3. If you changed a command or option: `python tools/gen_docs.py` and commit `docs/COMMANDS.md`.
4. If you changed a template or shader: `wpforge template-check`, then a live `wpforge capture` and `wpforge sweep` of a
   scaffolded project on Windows with Wallpaper Engine. Look at the frames and paste the metrics in the pull request.
5. Wallpaper Engine facts go in `data/we-facts.json` with where you verified them (installed files, a live run,
   official docs). Facts read from the installed engine beat documentation.
6. No machine paths, keys, Steam data or Wallpaper Engine files in the diff.
7. Version bump for a release: `src/wpforge/__init__.py` is the source of truth; `pyproject.toml`, the top
   `CHANGELOG.md` entry and `STATE.md` must match (the tests check).

Style: Python standard library only, type hints, JSON on stdout for every command, stable exit codes
(0 ok, 1 check failed, 2 usage, 3 environment). PowerShell and batch files use CRLF; everything else LF.
