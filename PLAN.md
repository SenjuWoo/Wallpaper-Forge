# PLAN - Wallpaper Forge 0.6.0 (optional AI providers: depth + segmentation)

Goal: an agent stops hand-drawing every mask and guessing depth. Two opt-in AI
providers behind the existing JSON CLI: `depth` (monocular depth map for the
stock `depthparallax` effect) and `segment` (foreground matte for masks and
cuts). The core stays standard-library only: providers run in an isolated venv
that `wpforge ai setup` creates once, models are pinned by SHA-256 in
`data/ai-providers.json`, and every existing command works exactly as before
when no provider is installed (`doctor` reports them apart, like capture).
The 0.5.0 plan is in Git history (`git show v0.5.1:PLAN.md`).

| ID | Task | Status | Depends on | Verify | Evidence |
|---|---|---|---|---|---|
| A1 | `data/ai-providers.json` pins (model url/sha256/size/license, pip pins) + `src/wpforge/aiprov.py` (root resolution, status, setup, runner subprocess) | complete | - | cmd:python -I tests/run_tests.py | cmd:python -I tests/run_tests.py @ 8679dfd exit=0 (81 tests); test AiProviders pins |
| A2 | `tools/ai_runner.py`: `probe`, `depth` (Depth-Anything-V2-Small ONNX), `segment` (rembg ISNet general/anime) | complete | A1 | cmd:<venv python> tools/ai_runner.py probe | cmd:ai setup probe + depth/segment runs @ 8679dfd exit=0 (onnxruntime 1.32.0, rembg 2.0.89) |
| A3 | CLI: `ai status|setup`, `depth`, `segment`; doctor `ai_providers` field; capabilities examples | complete | A1,A2 | cmd:wpforge capabilities --brief | cmd:wpforge ai status/depth/segment @ 8679dfd exit=0; fresh PowerShell doctor+ai status ready |
| A4 | Offline tests: missing-provider exit 3 JSON with fix, pins parse, status shape; verify payload checks the pins file | complete | A3 | cmd:python -I tests/run_tests.py | cmd:python -I tests/run_tests.py @ 8679dfd exit=0 (81 tests, 2 new); wpforge verify --quick failures [] |
| A5 | Live proof: depth vs WE's own shipped depth map (correlation), segment coverage, then a real project: image -> depth -> depthparallax capture; segment -> mask -> masked effect capture + review | complete | A3 | cmd:wpforge capture <proof project> | cmd:depth correlation 0.9794 vs WE shipped map; proof captures capture_ok, shader_errors [], review alive |
| A6 | Docs: README, PLAYBOOK, skill, AGENTS, THIRD-PARTY, COMMANDS regen, STATE/CHANGELOG/version 0.6.0 | complete | A5 | cmd:python -I tools/gen_docs.py --check | cmd:gen_docs --check exit=0 @ 8679dfd; AGENTS.md line approval-blocked, left unchanged (see STATE) |
| A7 | Install.ps1 `-WithAi` switch + Hermes skill targets; real install on this machine; doctor from a fresh shell | complete | A6 | cmd:powershell -File Install.ps1 -WithAi | cmd:Install.ps1 -WithAi @ 8679dfd exit=0 (81 tests, skill into Hermes profiles, doctor ok, providers ready) |
| A8 | Release 0.6.0: verify, commit, push, CI on exact SHA, alerts, tag, release, asset hash, install | complete | A7 | cmd:gh run list --commit <sha> | cmd:gh run list --commit 8679dfd @ 8679dfd exit=0 (ci 47618853682 6/6, CodeQL 47618852618, release 47618956291; alerts 0/0/0; sha256sum -c OK) |

## Decisions (tool evaluation, 2026-12-06)

- **Depth: Depth Anything V2 Small, ONNX (integrated).** Apache-2.0 (only the
  Small variant; Base/Large are CC-BY-NC-4.0), 99 MB fp32 ONNX from
  onnx-community @ 4472b736, sha256 pinned and matched to the pin already
  vetted on this machine. CPU inference measured 0.4 s at 518x518. Spike
  correlation against the depth map WE itself ships in its stock
  depthparallax preview: 0.979 direct (near = bright), -0.979 inverted.
- **Depth Anything 3 (ByteDance, Apache-2.0): safe-reference, not integrated.**
  Better geometry, but a torch install (multi-GB) against the forge's
  stdlib-only core, and no canonical ONNX export. Recheck when a pinned ONNX
  export exists. Recorded in SAFE-TOOLS.md.
- **Segmentation: rembg + ISNet (integrated).** rembg is MIT and active
  (2.0.89); ISNet weights are Apache-2.0 (DIS). `isnet-general-use` for photos,
  `isnet-anime` for illustration. Output feeds the existing paths:
  `segment` writes a mask texture (`materials/masks/<name>.tex`, red channel =
  matte) that `add-effect --mask` already consumes, and a standalone PNG that
  `mask --image` already accepts.
- **SAM 3 (Meta): reject-install for now.** Custom SAM licence (not Apache),
  gated checkpoints, ~3 GB across three ONNX graphs. Text-prompt segmentation
  is the right shape for masks; recheck if weights land under a permissive
  licence with a pinned ONNX export.
- **SAM 2 (Apache-2.0): safe-reference, phase 2.** Point/box prompts map
  directly onto the grid workflow, but there is no canonical pinned ONNX
  export to build on; the matting provider covers the foreground case today.
- **BiRefNet (MIT): safe-reference.** Better mattes than ISNet and supported
  by rembg (`birefnet-general`); heavier download. Add as a segment model
  option once its size/quality is worth it on a real picture.
- **Rival Wallpaper Engine MCP servers (Fvnnico, Rrttttttt): reject-overlap.**
  Drafts (2-3 stars, days old) duplicating what wpforge + its skill already
  do with render proof. The EeehGiji facts source already credited in
  THIRD-PARTY.md stays a citation, not a dependency.
- **Image generation/upscale/outpaint: already covered, not duplicated.**
  comfy-forge (SwarmUI/Anima, SDXL, FLUX Kontext/Fill) is the machine's image
  lane; wpforge consumes its PNGs. No second image stack inside this forge.

## Assumptions (0.6.0)
- Providers are optional and local: no keys, no network after setup, CPU
  inference is enough for authoring (seconds, not realtime).
- WE's depth texture convention is near = bright (proven against the stock
  preview depth map, correlation +0.979 direct).
- The provider venv lives outside the repo
  (`%LOCALAPPDATA%\WallpaperForge\ai` by default, `WPFORGE_AI_ROOT` overrides);
  the release zip stays stdlib-only and model-free.

## Risks (0.6.0)
- rembg/onnxruntime wheel availability for newer Pythons: setup pins exact
  versions and fails with the pip error named, never a half-install claim.
- Pointer-driven depthparallax direction cannot be proven by `capture`
  (same evidence tier as cursor reactions); the texture convention is proven
  against WE's own shipped map instead.
- Model downloads move: every file is SHA-256 checked against the pin before
  use; a mismatch aborts setup naming the file.

## Appendix - 0.5.0 audit findings (complete; superseded by the 0.6.0 plan above)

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

## Assumptions (0.5.0, appendix)
- Windows-only for capture; the offline suite runs on Ubuntu too.
- Python 3.10 stays the floor (nothing needs newer); CI proves it.

## Risks (0.5.0, appendix)
- `g_Time` float precision after many days of uptime can make motion step; mitigated (phase divided before frac), not eliminated.
- PrintWindow capture of a window taller than the screen is clipped to the visible client area (reported in metrics).
- Windows may refuse to hand the foreground back in rare states (a full-screen exclusive app); the capture reports whether it did.
