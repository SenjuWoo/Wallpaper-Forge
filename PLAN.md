# PLAN - Wallpaper Forge 0.5.0 (owner audit: correct, quiet, fast)

Goal: every command is safe to run from any folder, tells the truth on any path, never talks on stderr when it succeeded,
never takes the keyboard, and costs an agent as little time and context as possible. The 0.4.0 plan is in Git history
(`git show v0.4.0:PLAN.md`).

| ID | Task | Status | Depends on | Verify | Evidence |
|---|---|---|---|---|---|
| U1 | Launcher runs isolated: a `json.py` (or any module name) in the current folder can no longer run inside `wpforge` | pending | - | cmd:python -I tests/run_tests.py | - |
| U2 | Non-ASCII paths: UTF-8 between PowerShell helpers and Python, UTF-8 stdout on any console code page | pending | - | cmd:wpforge capture <project in a non-ASCII folder> | - |
| U3 | Corrupt or truncated `.tex` / PNG / JPEG raise one named error (`ValueError`) from `tex.info`, `read_png`, `image_size`; callers name the file | pending | - | cmd:python -I tests/run_tests.py | - |
| U4 | Nothing on stderr when a command succeeds (`sweep` notes move into the report) | pending | - | cmd:wpforge sweep <project> | - |
| U5 | Usage errors are JSON with a working example and the nearest command; a missing project is exit 2 everywhere and lists the roots tried | pending | - | cmd:python -I tests/run_tests.py | - |
| U6 | `capture` gives the keyboard back: the pop-out is sent behind and the previous foreground window restored; takes the machine `screen` lock when the lock tool is present | pending | U2 | cmd:wpforge capture <project> (foreground sampled) | - |
| U7 | `package` validates what it ships: a file the scene needs that an exclude removed fails the package | pending | - | cmd:python -I tests/run_tests.py | - |
| U8 | `bump` / `package` / backups keep the current and the previous one and report what they removed; the single original kept by `cut --fill` is never touched | pending | - | cmd:python -I tests/run_tests.py | - |
| U9 | Steam found through the registry, not only two default folders | pending | - | cmd:wpforge doctor | - |
| U10 | `verify` checks recipes against the installed engine (effect exists, every value is a real key, preset exists); `doctor` checks the payload and stays fast | pending | - | cmd:wpforge verify --quick | - |
| U11 | `capture` survives a rotated `log.txt` and retries `openWallpaper` once before reporting "window not found" | pending | U6 | cmd:python -I tests/run_tests.py | - |
| U12 | `verify [--quick]`: one command, every check, ends with `failures` (check, file, cause); CI runs it | pending | U5 | cmd:wpforge verify | - |
| U13 | Install / Uninstall: user PATH read unexpanded and written only when changed; one skill backup kept | pending | - | cmd:powershell -File Install.ps1 -DryRun | - |
| U14 | Faster: process check without `tasklist`, lazy imports, `capabilities --brief` / `capabilities <command>` | pending | U5 | cmd:Measure-Command { wpforge doctor } | - |
| U15 | `plan` returns direction options to confirm once and a motion rubric for image and interactive routes | pending | - | cmd:wpforge plan "make the picture move" | - |
| U16 | CI on Python 3.10 / 3.14 / 3.15; release ships `MANIFEST.json` (per-file sha256) and a build receipt | pending | U12 | file:.github/workflows/release.yml | - |
| U17 | One reader for a layer's embedded picture (two copies with a bare `91` today); docs, skill, STATE, changelog, version 0.5.0 | pending | U1-U16 | cmd:wpforge verify | - |
| U18 | Release 0.5.0: gate, push, checks on the exact commit, alerts, tag, release, asset hash, install, doctor | pending | U17 | cmd:gh run list --commit <sha> | - |

## Decisions (audit findings, ranked by cost)

Baseline 2026-12-03 @ 989fc7c (Wallpaper Engine 2.8.52, Python 3.14.10, Windows 11): `python -I tests/run_tests.py`
63 OK in 5.0 s (7.2 s wall); `doctor` ok in 0.76 s; `template-check` ok 0.26 s; `gen_docs.py --check` exit 0; `--help`
147 ms through `python -m` (bare interpreter 46 ms); live `capture` 23.6 s cold (engine started) / 16.5 s warm; `sweep`
56.0 s; release zip 414573 bytes; tracked files 768789 bytes; skill + AGENTS 13796 bytes; `capabilities` output 30921
bytes; open Dependabot / code-scanning / secret-scanning alerts 0 / 0 / 0.

Broken or untrue
- A1 (U1) `wpforge.cmd:7` runs `python -m wpforge`, which puts the current folder first on `sys.path`. Reproduced: a
  folder holding `json.py` with one line, `wpforge doctor` run there prints that file's output and never reaches the forge.
  Any wallpaper folder an agent stands in can run code.
- A2 (U2) `capture` of a project in a folder named with non-ASCII letters returns `capture_ok: false` and frame paths in
  mojibake: PowerShell writes its JSON in the OEM code page and `capture.py:177` decodes it with the locale default.
  `cli.py:27` prints `ensure_ascii=False` JSON, which raises `UnicodeEncodeError` on a cp1252 console (Python < 3.15).
- A3 (U3) Fuzzing (6000 mutated textures, 800 PNGs, 1500 packages): `tex.info`, `tex.read_png` and `tex.image_size`
  raise `struct.error`, `KeyError`, `IndexError` and `zlib.error` on damaged input (30 distinct crashes);
  `review.py:59`, `scene.py:690` and `cli_scene.py:60` catch `ValueError` only, so one bad file in `materials/` ends
  `review`, `cut`, `mask` and `grid` with `unpack_from requires a buffer...` and no file name. `texdecode` and `pkg`: 0.
- A4 (U4) `cli.py:342,344`: `sweep` prints its note on stderr on success (62 bytes measured); Windows PowerShell 5.1
  turns that into a failed call. Open lesson.
- A5 (U5) `wpforge bogus` and a missing argument print argparse prose on stderr and no JSON. A missing project exits 1
  from `validate`, `layers`, `package`, `bump`, `review` and 2 from `capture`; `lint`, `oled-check` and `layers` print
  a bare `[Errno 2]`.
- A6 (U6) The pop-out took the foreground in 4 of 4 sampled runs (`capture` x3, `sweep`): typing lands in it while a
  capture runs. No machine lock, so two agents can capture over each other's GPU time.
- A7 (U7) `package --exclude "shaders/*"` on a scaffolded project returns `ok: true` and a zip without the shader the
  effect depends on (`cli.py:399` validates the source folder, then `cli.py:406` filters).
- A8 (U8) `bump` keeps every `.wpforge/releases/<version>`, `package` every zip in `.wpforge/dist`, `backup()` every
  `.wpforge/backup-<ts>`. Open lesson (0.12 GB in one project).
- A9 (U9) `we.py:14` knows two Steam folders; a Steam installed elsewhere is "not found" until `WE_INSTALL_PATH` is set.
- A10 (U10) Nothing compares `data/recipes.json` with the installed engine; an engine update that renames a value would
  surface as a failed `add-effect` in a user's session. `doctor` (`cli.py:51`) reads three data files, not recipes or scripts.

Fragile
- A11 (U11) `we.log_tail_since` seeks to an offset taken before the run; when the engine restarts and rewrites `log.txt`
  the offset is past the end and compile errors are missed. "Window not found" is reported after one attempt. Open lesson.
- A12 (U12) The gate is three commands and a convention; there is no `verify` and no `failures` list.
- A13 (U13) `Uninstall.ps1:10` rewrites the user PATH on every run from the expanded value (`%VAR%` entries are
  flattened); `Install.ps1:53` leaves a new skill backup in the temp folder on every install.
- A14 (U16) Python 3.10 reached end of life (2026-10); 3.15 is out and is not in the CI matrix. The release has
  checksums but no manifest or receipt.

Slow or wasteful
- A15 (U14) `we.is_running` shells out to `tasklist`: 495 ms of `doctor`'s 760 ms and of every `capture`. Every command
  imports `zipfile`, `subprocess`, `shutil`, `dataclasses` and the capture module (100 ms of import for `--help`).
  `capabilities` is 31 kB (about 8k tokens) with no way to ask for less.
- A16 (U15) `plan` goes straight to steps: no direction options, no rubric for judging motion. Open lesson.

Untidy
- A17 (U17) `cli_scene.layer_source` and `scene.layer_picture` are the same reader, each with a bare `data[91:]`.

Checked and not defects: `pkg.unpack` refuses names that leave the output folder; `texdecode` bounds every read; the
lessons "web-type wallpapers unsupported" and "HLSL keywords" were fixed in 0.4.0 (`validate.py:135`, `shader.py:34`).
Measured and left: compiling the C# helper costs 160 ms per capture (not worth a cache); the bundle's `wpforge` shim adds
about 90 ms per call on top of the checkout's launcher (the bundle's to fix).

Deferred on purpose: puppet-warp `.mdl` authoring; Workshop publishing (the user's action); Git inside wallpaper projects
(they live in the engine's own folder; `bump` snapshots stay the rollback).

## Assumptions
- Windows-only for capture; the offline suite runs on Ubuntu too.
- Python 3.10 stays the floor (nothing needs newer); CI proves it.

## Risks
- `g_Time` float precision after many days of uptime can make motion step; mitigated (phase divided before frac), not eliminated.
- PrintWindow capture of a window taller than the screen is clipped to the visible client area (reported in metrics).
- Windows may refuse to hand the foreground back in rare states (a full-screen exclusive app); the capture reports whether it did.
