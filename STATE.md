# STATE - Wallpaper Forge

- **Version**: 0.7.3 (source of truth `src/wpforge/__init__.py`)
- **Goal**: a forge that lets any agent build, check, render-prove and package Wallpaper Engine scene wallpapers quickly and well.
- **Repository**: https://github.com/SenjuWoo/Wallpaper-Forge (public, MIT, default branch `main`).
- **Last known good**: `v0.7.2` @ 5597451 (https://github.com/SenjuWoo/Wallpaper-Forge/releases/tag/v0.7.2); rollback `v0.7.1`.
- **Run**: `wpforge <command>` once installed, or `wpforge.cmd <command>` in this folder. Gate: `wpforge verify` (`--quick` offline, about a second); tests alone: `python -I tests/run_tests.py`.
- **Install/update**: `git pull`, then `.\Install.ps1` (tests, agent skill, PATH, doctor verdict); `-WithAi` adds the providers.
- **Docs**: `python tools/gen_docs.py` regenerates `docs/COMMANDS.md`; `--check` fails when it is stale.
- **Logs**: JSON on stdout; capture/sweep reports in `<project>/.wpforge/captures/<ts>/capture.json`; engine log `<Wallpaper Engine>/log.txt`.

## NEXT ACTION
- 0.7.2 (write-ups in `docs/case-studies/`, `lesson-inbox/` replaces FIELD-REPORTS.md) is the current release. Next, by value: repeat the cold small-model image-scene run against the current skill and
  record whether it reaches showpiece; detect an all-black or frozen frame set in `capture` and re-ask once; prove in
  the engine whether a script bound to `angles` gets degrees or radians (spin, sway).

## Map
- Commands: `src/wpforge/cli.py` (core), `cli_scene.py` (scene authoring). Per-module roles: `AGENTS.md` "Where the logic lives".
- Data: `data/` (facts, recipes, routes, OLED rules, AI provider pins and constraints, scripts). Templates: `templates/<id>/`.
- Tests: `tests/` (offline, about 3 s). Live proof: `wpforge verify` renders every template (about 18 s each).

## Done
- 0.7.1: examples on demand — no worked call in subcommand `--help` epilogues or default `capabilities`
  listings; `capabilities --examples` (or one command by name, or a usage error) still carries them.
- CLI: doctor, verify, capabilities, plan, facts, templates, template-check, new, validate, lint, capture, sweep,
  oled-check, apply, bump, package; image scenes (grid, mask, effects, particles, recipes, add-*, set-layer, add-light,
  cut, scene-set, layers, remove); interaction (scripts, add-script, add-text, add-sound, add-property); review, study,
  unpack, tex; optional AI providers (`ai status|setup`, `depth`, `segment`).
- 0.7.0 (owner audit, see CHANGELOG): screen lock path, angle radians, missing sound/font, bindings anywhere, wrapped
  scale in review, numeric argument types, grid without an image, capture helper timeout, log head, install verdict,
  tex video size; AI transitive constraints; GPU probe; templates `oled-starfield` and `neon-geometry`; fast PNG
  decoder; header-only texture reads; segment coverage measured in the runner.
- Templates: oled-aurora, oled-starfield, neon-geometry, shader-starter. Facts verified against Wallpaper Engine 2.8.52.
- CI (Windows + Ubuntu, Python 3.10/3.14/3.15), CodeQL, reproducible release workflow, Dependabot.

## Dead ends and traps
- Git-bash heredocs on this machine turn `\\n` / `\\0` inside Python source into real newlines / NUL bytes: write files
  with escapes through the editor tool or a script file, never a heredoc.
- A test chain `run_tests.py | tail -1 && git commit` commits on failure (the pipe's status is tail's).
- Captures while another program saturates the GPU or CPU can stall the helper past its budget (idle sample 99%), or
  render blank / frozen frames (seen during a parallel 27-minute decoder run and a verifier's test runs); the `gpu`
  field shows GPU load. Never run two heavy jobs beside `verify`; re-run when the machine is quiet.
- Star cores under about 1 px fall under the black cut-off: the starfield draft rendered nearly empty (motion 0.02).
- PowerShell passes `$null` to a `string` P/Invoke parameter as "": `FindWindow($null, title)` never matches; use
  `[NullString]::Value`.
- `python -I -m unittest tests.x` from the repo root errors before running (isolated path); use `python -I
  tests/run_tests.py` or `python -m unittest tests.x`.

## Evidence (0.7.0, 2026-12-08, Wallpaper Engine 2.8.52, Python 3.14.10, Windows 11)
- Baseline @ 9922b47: offline suite 81 OK; full verify exit 0 (38.9 s); `doctor` `machine_lock: false` (B1).
- Regression tests: 18 new (`Regressions07`); the first 8 measured failing on 0.6.0; `tests/script_harness.js` runs
  library scripts in node with hostile options (old scripts: NaN, click-target 116.6 px/s; now finite, 100 px/s); suite 99 OK.
- Validate change against 10 real projects (myprojects + unpacked Workshop scenes): no result flips; one Workshop scene
  gets the new dead-binding warning (`visible` bound to an undefined `snow` property).
- AI setup from zero (empty `WPFORGE_AI_ROOT`, pip cache off): exit 0 in 113 s, 26 constraints passed, probe ok;
  `pip freeze` identical to the proven venv (30 packages).
- `set-layer --angle 90 --scale 0.5` on an 800x400 marked picture, live capture: turned 90 degrees counter-clockwise,
  200x400 footprint (stored `0.00000 0.00000 1.57080`).
- `segment` on a real 1920x1080 picture: coverage 0.0222 from the runner, equal to the old Python count; the command
  no longer spends 1.77 s decoding the matte. `read_png` on that matte 1.77 s -> 0.53 s, bytes identical.
- `review` texture scan on a 58 MB project: 14.7 ms -> 0.8 ms, same 55.03 MB result.
- Templates live (`capture`, real time): oled-starfield true black 0.952, APL 0.0022, motion 0.924, gate pass;
  neon-geometry true black 0.865, APL 0.008, motion 0.896, gate pass; both sweeps gate pass. Sheets looked at.
- GPU probe live: RTX 4080 SUPER, idle and delta reported (neon sweep: idle 4%, mean +6.3%, +1220 MB peak).
- Gate on the candidate ff6b0df: full `wpforge verify` exit 0, `failures: []`, twice (four live renders, 70 s / 74 s);
  offline suite 91 OK; `doctor` ok with `machine_lock: true`. Independent verifier: PASS (three low notes, fixed).
- Data/scripts audit (16 scripts, recipes, routes, facts, CI, SECURITY, CONTRIBUTING): 14 findings, all fixed; CI
  Windows step `call` fix reproduced locally (REACHED_END). Recipe/script capture (hair/cloth sway, dim drifting clock,
  audio on scale) @ 1e939b9: scripts ran, picture full size in silence.
- Minimise during capture @ 1e939b9: pop-out minimised at 5.5 s, restored (`restored_from_minimised: 1`), 6/6 frames.
- Full `wpforge verify` @ 14c46c3: exit 0, failures [] (69.9 s); the run before lost 3 renders to a minimised pop-out.
- `read_png` byte-identical to 0.6.0 on 1054 real PNGs (projects, captures, Workshop) and 120 synthetic ones (every
  colour type and filter); total decode 1403 s -> 135 s.
- not exercised: cursor, click and audio reactions, hours on the desktop, multi-monitor; GPU probe without an NVIDIA
  driver (covered by a unit test only); the constraints on a platform other than Windows / Python 3.14.

## Release evidence (v0.7.2, commit 5597451)
- Docs-only release (write-ups to `docs/case-studies/`, `lesson-inbox/` replaces FIELD-REPORTS.md). Offline suite 100
  OK, `verify --quick` ok, `gen_docs --check` exit 0; CI green on 871cac7 and 5597451; release run 48880199955 green;
  downloaded `wallpaper-forge-v0.7.2.zip` (487846 bytes, sha256 `5b742e76…d6c4`) passes `sha256sum -c SHA256SUMS`;
  the archive holds `docs/case-studies/` and no `docs/lessons/`; alerts 0 / 0 / 0. Full verify with live renders not re-run.

## Release evidence (v0.7.1, commit 6bf308a)
- Gate on the tagged commit: offline suite 100 OK (including the fixed public-text test, which no longer scans
  ignored local lesson dropoffs); `verify --quick` ok, failures []; `gen_docs --check` exit 0.
- CI run 48723050921 green on 6bf308a (Windows + Ubuntu, Python 3.10/3.14/3.15); alerts 0 / 0 / 0 (Dependabot,
  code scanning, secret scanning) queried before tagging.
- The first tag push (release run 48722906787 on f773171) failed at the release-notes step: the 0.7.1 changelog
  section had no `- ` bullet lines. Fixed in 6bf308a; the unpublished tag was moved to 6bf308a and re-pushed.
- `release` run 48723203927 green; downloaded `wallpaper-forge-v0.7.1.zip` (487122 bytes, sha256 `e1caf0d2…`)
  passes `sha256sum -c SHA256SUMS` with MANIFEST and RECEIPT; the RECEIPT commit is 6bf308a.

## Release evidence (v0.7.0, commit 91a2737)
- Gate on the tagged commit: full `wpforge verify` exit 0, `failures: []` (four live template renders, 92 s); offline
  suite 99 OK; `gen_docs --check` exit 0.
- CI run 48160936460 green on 91a2737 (6/6 jobs; the Windows launcher step now runs `verify --quick` through
  `wpforge.cmd`); CodeQL (actions, javascript-typescript, python) green; alerts 0 / 0 / 0 (Dependabot, code scanning,
  secret scanning). The run before (48160252591 on 7a66d1c) failed on Ubuntu: `grid` checked PowerShell before the
  missing-image-layer usage error; fixed in 91a2737.
- `release` run 48161346713 green; downloaded `wallpaper-forge-v0.7.0.zip` (488823 bytes) passes `sha256sum -c
  SHA256SUMS` with MANIFEST and RECEIPT; the zip holds `templates/oled-starfield` and `templates/neon-geometry`.
- `Install.ps1` exit 0 ("wpforge doctor: ok"); fresh PowerShell with the stored PATH: `wpforge --version` 0.7.0,
  `doctor` ok, `machine_lock` true, 0 failures.

Older release evidence: CHANGELOG, `git show v0.6.0:STATE.md` and `git show v0.5.1:STATE.md`.
