# STATE - Wallpaper Forge

Latest change, 0.9.4 (2026-12-30): see the top of `CHANGELOG.md`; evidence in `QUALITY.md`. The open rows of the audit of that day are in the bundle's `PLAN.md` (T01).

- **Version**: 0.9.4 (source of truth `src/wpforge/__init__.py`).
- **Goal**: a forge that lets any agent build, check, render-prove and package Wallpaper Engine scene wallpapers quickly and well.
- **Repository**: https://github.com/SenjuWoo/Wallpaper-Forge (public, MIT, default branch `main`).
- **Last known good**: `v0.9.3` @ 58a8431, released and installed 2026-12-29 (CI 52632331808, CodeQL 52632331070, release 52633114153, 0 alerts, zip sha256 `bad95a2b…`, doctor ok). Rollback `v0.9.2`.
- **Run**: `wpforge <command>` once installed, or `wpforge.cmd <command>` in this folder.
- **Gate**: `python -I tests/run_tests.py`, `wpforge verify --quick` (offline, about a second, no tests),
  `python -I tools/gen_docs.py --check`; full `wpforge verify` adds the tests and live renders of every template.
  Counts and timings: see the verify output.
- **Install/update**: `git pull`, then `.\Install.ps1` (tests, agent skill, PATH, doctor verdict); `-WithAi` adds the providers.
- **Release**: `docs/RELEASE.md`.
- **Logs**: JSON on stdout; capture/sweep reports in `<project>/.wpforge/captures/<ts>/capture.json`; engine log `<Wallpaper Engine>/log.txt`.

## NEXT ACTION
- WPF-10 in `PLAN.md`: the full `wpforge verify` on a quiet machine.

## Open limits
- The full `wpforge verify` (live renders) has not run since 0.7.0: the capture retry and the `--frames 1` fix are proven
  with the engine helper stubbed, and 0.9.0's per-channel review with a synthetic capture.
- Whether a script bound to `angles` receives degrees or radians in the engine (spin, sway) is unproven.
- Cursor, click and audio reactions, multi-monitor and hours on the desktop are not exercised by any check.

## Map
- Commands: `src/wpforge/cli.py` (core), `cli_scene.py` (scene authoring). Per-module roles: each module's docstring.
- Data: `data/` (facts, recipes and techniques, routes, OLED rules, AI provider pins and constraints, scripts). Templates: `templates/<id>/`.
- Tests: `tests/` (offline). Live proof: `wpforge verify` renders every template.
- Craft: `docs/PLAYBOOK.md`; finished builds: `docs/case-studies/`; command reference: `docs/COMMANDS.md` (generated).

## Dead ends and traps
- Git-bash heredocs on this machine turn `\\n` / `\\0` inside Python source into real newlines / NUL bytes: write files
  with escapes through the editor tool or a script file, never a heredoc.
- A test chain `run_tests.py | tail -1 && git commit` commits on failure (the pipe's status is tail's).
- Captures while another program saturates the GPU or CPU can stall the helper past its budget, or render blank /
  frozen frames; the `gpu` field shows GPU load and `capture` now grabs once more. Never run two heavy jobs beside
  `verify`; re-run when the machine is quiet.
- Star cores under about 1 px fall under the black cut-off: the starfield draft rendered nearly empty (motion 0.02).
- PowerShell passes `$null` to a `string` P/Invoke parameter as "": `FindWindow($null, title)` never matches; use
  `[NullString]::Value`.
- `python -I -m unittest tests.x` from the repo root errors before running (isolated path); use `python -I
  tests/run_tests.py` or `python -m unittest tests.x`.
- A child `powershell.exe` started from pwsh 7 inherits `PSModulePath`; clear it for the child (the installer test does).

Release history: `CHANGELOG.md`.
