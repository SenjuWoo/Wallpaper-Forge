# STATE - Wallpaper Forge

- **Version**: 0.8.3 (source of truth `src/wpforge/__init__.py`); released as `v0.8.3`.
- **Goal**: a forge that lets any agent build, check, render-prove and package Wallpaper Engine scene wallpapers quickly and well.
- **Repository**: https://github.com/SenjuWoo/Wallpaper-Forge (public, MIT, default branch `main`).
- **Last known good**: `v0.8.3` @ 0d01802 (https://github.com/SenjuWoo/Wallpaper-Forge/releases/tag/v0.8.3;
  rembg 2.0.93 -> 2.0.94 in the AI provider pins, constraints from the new freeze): CI run 50412168672 (six legs)
  and CodeQL 50412168177 green on that commit, alerts 0 / 0 / 0, release run 50412372465 green; the downloaded zip,
  `MANIFEST.json` and `RECEIPT.json` pass `sha256sum -c SHA256SUMS` and the zipped skills equal the source.
  Installed on this PC with `Install.ps1` under Windows PowerShell 5.1 (exit 0), `wpforge --version` 0.8.3,
  `wpforge doctor` ok, `skill_installed` 14 of 14 match; the live provider venv re-ran `ai setup` (probe rembg
  2.0.94; packages rembg no longer needs stay installed there, unused). Rollback `v0.8.2`.
- **Run**: `wpforge <command>` once installed, or `wpforge.cmd <command>` in this folder.
- **Gate**: `python -I tests/run_tests.py`, `wpforge verify --quick` (offline, about a second, no tests),
  `python -I tools/gen_docs.py --check`; full `wpforge verify` adds the tests and live renders of every template.
  Counts and timings: see the verify output.
- **Install/update**: `git pull`, then `.\Install.ps1` (tests, agent skill, PATH, doctor verdict); `-WithAi` adds the providers.
- **Release**: `docs/RELEASE.md`.
- **Logs**: JSON on stdout; capture/sweep reports in `<project>/.wpforge/captures/<ts>/capture.json`; engine log `<Wallpaper Engine>/log.txt`.

## NEXT ACTION
- WPF-10 in `PLAN.md`: full `wpforge verify` with live renders and one `capture --frames 1` on a quiet machine, to
  prove 0.8.0's capture changes in the engine. Then the other open rows.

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
