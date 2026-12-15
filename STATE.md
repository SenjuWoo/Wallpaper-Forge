# STATE - Wallpaper Forge

- **Version**: 0.8.0 (source of truth `src/wpforge/__init__.py`); not yet tagged.
- **Goal**: a forge that lets any agent build, check, render-prove and package Wallpaper Engine scene wallpapers quickly and well.
- **Repository**: https://github.com/SenjuWoo/Wallpaper-Forge (public, MIT, default branch `main`).
- **Last known good**: `v0.7.3` @ f21da34 (https://github.com/SenjuWoo/Wallpaper-Forge/releases/tag/v0.7.3): CI run
  48940539454 and release run 48941583265 green, alerts 0 / 0 / 0. Rollback `v0.7.2`.
- **Run**: `wpforge <command>` once installed, or `wpforge.cmd <command>` in this folder.
- **Gate**: `python -I tests/run_tests.py`, `wpforge verify --quick` (offline, about a second, no tests),
  `python -I tools/gen_docs.py --check`; full `wpforge verify` adds the tests and live renders of every template.
  Counts and timings: see the verify output.
- **Install/update**: `git pull`, then `.\Install.ps1` (tests, agent skill, PATH, doctor verdict); `-WithAi` adds the providers.
- **Release**: `docs/RELEASE.md`.
- **Logs**: JSON on stdout; capture/sweep reports in `<project>/.wpforge/captures/<ts>/capture.json`; engine log `<Wallpaper Engine>/log.txt`.

## NEXT ACTION
- Release 0.8.0 by `docs/RELEASE.md` once the independent verifier passes the diff (push, CI + CodeQL on the SHA, tag,
  install, doctor `skill_installed.stale` empty). Then the open rows in `PLAN.md`.

## Open limits
- Full `wpforge verify` (live renders) was not run for 0.8.0; the capture retry and the `--frames 1` fix are proven
  with the engine helper stubbed, not in a live render.
- Whether a script bound to `angles` receives degrees or radians in the engine (spin, sway) is unproven.
- Cursor, click and audio reactions, multi-monitor and hours on the desktop are not exercised by any check.
- `review` counts a local effect's regions from its mask channels; it does not yet measure each channel's motion
  against the capture (`regions_move` reads the first mask texture's red channel).

## Map
- Commands: `src/wpforge/cli.py` (core), `cli_scene.py` (scene authoring). Per-module roles: `AGENTS.md` "Where the logic lives".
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

Release history: `CHANGELOG.md`; older evidence blocks: `git show v0.7.3:STATE.md`.
