# STATE - Wallpaper Forge

- **Version**: 0.6.0 (source of truth `src/wpforge/__init__.py`)
- **Goal**: a forge that lets any agent build, check, render-prove and package Wallpaper Engine scene wallpapers quickly and well.
- **Repository**: https://github.com/SenjuWoo/Wallpaper-Forge (public, MIT, default branch `main`).
- **Last known good**: `v0.6.0` (https://github.com/SenjuWoo/Wallpaper-Forge/releases/tag/v0.6.0); rollback `v0.5.1`.
- **Run**: `wpforge <command>` once installed, or `wpforge.cmd <command>` in this folder. Gate: `wpforge verify` (`--quick` offline, half a second); tests alone: `python -I tests/run_tests.py`.
- **Install/update**: `git pull`, then `.\Install.ps1` (tests, agent skill, PATH, doctor verdict).
- **Docs**: `python tools/gen_docs.py` regenerates `docs/COMMANDS.md`; `--check` fails when it is stale.
- **Logs**: JSON on stdout; capture/sweep reports in `<project>/.wpforge/captures/<ts>/capture.json`; engine log `<Wallpaper Engine>/log.txt`.

## NEXT ACTION
- Nothing is in flight. Start with `wpforge verify` (it must end with `failures: []`), then take the first item under
  "Next / open". `PLAN.md` holds the 0.6.0 AI-provider plan with its evidence. Read `docs/lessons/cold-acceptance-0.4.md` before
  changing recipes, routes or the skill, and rerun a cold small-model test after any change to them.

## Done
- CLI: doctor, capabilities, plan, facts, templates, template-check, new, validate, lint, capture, sweep, oled-check, apply, bump, package.
- 0.4.0: image scenes (`new --image`, grid, mask, effects, particles, recipes, add-image/effect/particles, set-layer, add-light, cut,
  scene-set, layers, remove), interaction (scripts library, add-script, add-text, add-sound, add-property), review, study, unpack,
  gate profiles (`oled` / `scene`), contact sheet + motion map, `--still-camera`, per-run capture window, web/video projects in
  validate/bump/package, package excludes, playbook (`docs/PLAYBOOK.md`).
- 0.5.0 (owner audit): isolated launcher, UTF-8 everywhere and a junction for folders the engine cannot spell, capture
  hands the keyboard back and holds the machine screen lock, `package` validates the archive, readers name damaged
  files, JSON usage errors with examples, `verify`, `capabilities --brief | <command>`, `plan` directions and motion
  rubric, cache pruning (current + previous), Steam through the registry, release manifest and receipt.
- 0.5.1 (docs only): the `isFinite` JS-uniform guard lesson folded into `docs/lessons/beach-nothing-to-see-here.md`
  (Interaction, scripted-input check, checklist); lessons inbox cleared; QUALITY.md added.
- 0.6.0: optional AI providers. `ai status|setup` (isolated venv outside the repo, pip + model pins in
  `data/ai-providers.json`, SHA-256 checked, runner probe at the end of setup); `depth` (Depth-Anything-V2-Small
  ONNX -> `materials/depth.tex` for depthparallax, near = bright; fact `effect.depthparallax`); `segment`
  (rembg ISNet general/anime -> mask texture or PNG, coverage reported). Doctor reports provider readiness
  apart; missing providers are exit 3 with the setup fix, never a traceback. Install.ps1 `-WithAi`; skill also
  installs into existing Hermes skills folders. Evaluated and not integrated: Depth Anything 3 (torch, no
  pinned ONNX), SAM 3 (custom licence, gated, ~3 GB), SAM 2 and BiRefNet as phase-2 candidates.
- Templates: oled-aurora, shader-starter. Facts verified against Wallpaper Engine 2.8.52 (`data/we-facts.json`).
- CI (Windows + Ubuntu, Python 3.10/3.14/3.15), reproducible release workflow, Dependabot, issue/PR templates.

## Evidence (0.5.0, 2026-12-03, Wallpaper Engine 2.8.52, Python 3.14)
- structural: `wpforge verify --quick` ok (payload, version, docs, recipes against the engine); offline suite 79 OK.
- compile + render + gate: `wpforge verify` renders both templates live, gate `oled` pass; `sweep` of a scaffolded
  project ok with empty stderr; a project in a folder named in Japanese and Spanish captures (it failed in 0.4.0).
- keyboard: the foreground window sampled every 20 ms during a capture - 0.4.0: the pop-out was in front for about
  9.2 s of the run; 0.5.0: 0 of about 600 samples in each of three runs.
- isolation: `verify --quick` run from a folder holding `json.py`, `argparse.py` and `wpforge.py` that exit on import
  passes (test `Launcher`); in 0.4.0 `doctor` died there.
- numbers (same machine, same hour, 0.4.0 -> 0.5.0): `doctor` 0.74 s -> 0.38 s; `--help` 0.28 s -> 0.28 s; command list an
  agent reads 30.9 KB (`capabilities`) -> 8.1 KB (`capabilities --brief`, examples included); one live capture 16.5 s -> 16.1 s; full gate
  = one command, 43 s with two live renders.
- not exercised: cursor, click and audio reactions, hours on the desktop, multi-monitor, GPU load; the screen lock
  against a second real agent (only against a lock held by hand); Python 3.15 locally (CI runs it); `Uninstall.ps1`
  beyond a parse check; the PATH branch of `Install.ps1` on a machine without the AI bundle.

## Evidence (0.4.0, 2026-12-03, Wallpaper Engine 2.8.52)
- structural: offline suite 63 OK; `template-check` ok; `gen_docs.py --check` ok.
- compile + render (live captures of scratch projects): image layer with embedded PNG, masked stock effects, flow map,
  particle presets, all 16 library scripts, text/clock, user-property bindings (layer, effect value, script option), a
  script on an effect value, additive light layer, a cut sprite with patched hole, web project. A deliberately broken
  script fails the capture with line and column; an uninstalled stock effect is reported by `validate`.
- review: per-mask region motion named the one mask that moved nothing in a real scene (0% against 98-100% for the others).
- cold acceptance (only the skill file, one still picture): a Sonnet run reached `showpiece` in 29 calls but with a dead
  breathing mask; the first Haiku run ended at `draft` (cropped portrait capture, flow-less shake); after the fixes a fresh
  Haiku run reached `showpiece` in 27 calls with every masked region moving (`docs/lessons/cold-acceptance-0.4.md`).
- not exercised: cursor, click and audio reactions (capture cannot drive the mouse), hours on the desktop, multi-monitor,
  GPU load; `cut --fill` on busy backgrounds (it averages the surroundings); puppet-warp authoring (read only).

## Evidence (0.1.1 code, 2026-12-03; 0.2.0 adds docs/CI/release tooling only)
- structural: offline suite green; template-check green.
- compile + render: live Wallpaper Engine 2.8.52 captures; a real `error X3000` was caught from `log.txt` during development
  (a variable named `line`), which is why the lint checks HLSL keywords.
- OLED (oled-aurora at 2560x1440): true black 64%, average picture level 2.6%, no static bright cells; whole-cycle sweep
  worst frame 65% true black, 2.5% APL.
- runtime property binding proven (all-red properties render red only); a scene built with the forge was applied on a
  desktop and confirmed by eye.
- package reproducible (identical sha256 on rebuild); runtime files only.
- not exercised: hours on the desktop, multi-monitor, GPU load measurement.

## Evidence (0.6.0, 2026-12-06, Wallpaper Engine 2.8.52, Python 3.14)
- structural: `wpforge verify --quick` and full `wpforge verify` exit 0 with `failures: []`; offline suite 81 OK
  (2 new AiProviders tests: pins complete; missing provider is exit 3 JSON with the setup fix, stderr empty).
- depth: the generated depth map correlates 0.9794 with the depth map WE itself ships in its stock
  depthparallax preview on the same picture (direct = near bright; inverted -0.9794); CPU inference 0.37-0.49 s.
- segment: live plumbing (hash-checked model downloads, matte PNG, `materials/masks/fg.tex`, masked effect
  captures clean); coverage on a subject-less mountain landscape measured 0.47% - a salient-object model
  behaving as designed; the command warns under 0.2% and points at shapes/`depth`.
- compile + render: proof project from the stock preview picture - `depth` -> `depthparallax` capture_ok with
  `shader_errors: []`; `segment` -> `glow-pulse --mask masks/fg` capture_ok; `review` says alive.
- setup from zero: `wpforge ai setup` against an empty `WPFORGE_AI_ROOT` created the venv, installed the four
  pins, downloaded all three models SHA-256-checked, ended with the runner probe ok (onnxruntime 1.32.0,
  rembg 2.0.89), stderr empty; a `depth` run from that fresh root succeeded.
- not exercised: pointer-driven depthparallax direction (capture cannot move the pointer; the convention is
  proven against WE's shipped map instead); segment quality on a portrait/anime subject (only landscape
  coverage measured live); DA3 / SAM 3 / SAM 2 / BiRefNet (evaluated, verdicts in `data/ai-providers.json`).

## Release evidence (v0.6.0, commit 8679dfd)
- Gate on the candidate: full `wpforge verify` exit 0, `failures: []` (two live template renders); offline suite 81 OK.
- CI run 47618853682 green on 8679dfd (6/6 jobs); CodeQL run 47618852618 green; open Dependabot /
  code-scanning / secret-scanning alerts: 0 / 0 / 0 after the push.
- `release` run 47618956291 green; downloaded `wallpaper-forge-v0.6.0.zip` (463933 bytes) passes
  `sha256sum -c SHA256SUMS`; `RECEIPT.json` names commit 8679dfd05f23; the zip carries `tools/ai_runner.py`,
  `src/wpforge/aiprov.py` and `data/ai-providers.json`, and no model weights or venv.
- `Install.ps1 -WithAi` exit 0 (81 tests OK; skill refreshed into claude/agents/Hermes default + named
  profiles; `wpforge doctor: ok`; AI providers ready). Fresh PowerShell: `wpforge --version` prints 0.6.0 and
  both `ai status` and `doctor` report depth+segment ready.

## Release evidence (v0.5.1, commit 59bbca5)
- Docs only: the `isFinite` JS-uniform guard lesson folded into `docs/lessons/beach-nothing-to-see-here.md`;
  lessons inbox cleared; QUALITY.md added (pre-push gate).
- Local gate: offline suite 79 OK; `wpforge verify --quick` failures [] at 0.5.1. Live render not re-run (docs only).
- CI run 47592584144 green on 59bbca5; release run 47592748066 green; downloaded `wallpaper-forge-v0.5.1.zip`
  (448732 bytes, sha256 44986428...e17c) passes `sha256sum -c SHA256SUMS`; receipt names commit 59bbca59ba7c.
  Open Dependabot / code-scanning / secret-scanning alerts: 0.
- `Install.ps1` (79 tests OK, agent skill refreshed) ends with `wpforge doctor: ok`; `wpforge --version` prints 0.5.1.

## Release evidence (v0.5.0, commit 2584d41)
- Gate on the candidate: `wpforge verify` exit 0, `failures: []`, two live renders; offline suite 79 OK; `sweep` exit 0
  with empty stderr.
- CI `ci` run 47225282652 green: 6/6 jobs (Windows + Ubuntu x Python 3.10/3.14/3.15); CodeQL green; open Dependabot /
  code-scanning / secret-scanning alerts: 0.
- `release` run 47225516298 green; downloaded `wallpaper-forge-v0.5.0.zip` (445763 bytes, sha256 05e558d0...5e60e812),
  `MANIFEST.json` and `RECEIPT.json` pass `sha256sum -c SHA256SUMS`; the zip matches GitHub's asset digest and the
  receipt names commit 2584d41.
- `Install.ps1` (79 tests OK, agent skill refreshed, one backup per agent folder) ends with `wpforge doctor: ok`;
  `wpforge --version` on PATH prints 0.5.0.
- Independent verifier pass on the candidate: PASS with five minor findings, all fixed before the tag (a picture cut
  off after its header, `tex info` on a non-texture, bare `wpforge`, two wording claims). Cold small-model run (only
  the skill, one beach picture, "subtle, no interaction"): `alive` in 25 calls, every capture ok; it stopped below
  `showpiece` because the brief excluded depth and interaction and pale clouds measured 20%. Its five friction points
  were fixed (examples in `capabilities --brief`, `add-effect` reports textures, focus wording, two `review` hints);
  the run was not repeated after those fixes.

## Release evidence (v0.4.0, commit fde906c)
- CI `ci` run 47164785129 green (Windows + Ubuntu x Python 3.10/3.13/3.14); CodeQL (python, actions) green; open
  Dependabot / code-scanning / secret-scanning alerts: 0.
- `release` run 47165179572 green; downloaded `wallpaper-forge-v0.4.0.zip` (414573 bytes, sha256 89cfc584...e5e08285)
  passes `sha256sum -c SHA256SUMS` and matches GitHub's asset digest.
- `Install.ps1` (63 tests OK, agent skill refreshed) and `wpforge doctor` ok on the maintainer machine.
- Independent verifier pass on the candidate: PASS; its four minor findings were fixed before the tag.

## Release evidence (v0.3.1, commit 581a35e)
- Docs only: `docs/lessons/beach-nothing-to-see-here.md` (illustration -> interactive OLED web wallpaper), linked from the
  lessons index and the agent skill. Public wording kept generic; the first push was squashed and replaced (force push,
  release recreated).
- CI `ci` run 47146225823 green (Windows + Ubuntu x Python 3.10/3.13/3.14); CodeQL green; `release` run 47146233927 green;
  downloaded `wallpaper-forge-v0.3.1.zip` (291095 bytes, sha256 961b40ac...cd15b433) passes `sha256sum -c SHA256SUMS`.
  Open Dependabot / code-scanning / secret-scanning alerts: 0.

## Release evidence (v0.3.0, commit c736bbd)
- Adds `tex image|video|info`, lesson `docs/lessons/hidden-form-nebula.md`, 7 facts, `hidden-form` route. `tex video` output
  byte-identical to a video texture verified live in WE 2.8.52; PNG decoder matches Pillow for RGBA/RGB/L/LA/P.
- Local suite 34 OK. CI `ci` run 47139621917: 6/6 jobs green; `release` green; downloaded `wallpaper-forge-v0.3.0.zip`
  (283707 bytes, sha256 d9adbb19...147e415) passes `sha256sum -c SHA256SUMS` and matches GitHub's digest. Open Dependabot /
  code-scanning / secret-scanning alerts: 0.

## Release evidence (v0.2.0, commit 3a4704d)
- CI `ci` run 47047062677: 6/6 jobs green (Windows + Ubuntu x Python 3.10/3.13/3.14); CodeQL default setup
  (actions, python) green; open Dependabot / code-scanning / secret-scanning alerts: 0; code quality: unavailable (404).
- `release` run 47047238026 green: archive built twice and identical; downloaded `wallpaper-forge-v0.2.0.zip`
  (270334 bytes, sha256 132c5801...8678f) passes `sha256sum -c SHA256SUMS` and matches GitHub's asset digest.

## Next / open
- Puppet-warp (`.mdl` bones) authoring; today it is read by `study` only.
- A cursor/click driver for captures (needs a way to feed input to the pop-out window without moving the real mouse).
- Content-aware hole fill for `cut` on busy backgrounds.
- Prompted segmentation (SAM 2 point/box) and a BiRefNet segment model option: both evaluated, neither blocked
  on licence; each needs its pinned ONNX plumbing proven on a real picture first (see `data/ai-providers.json`).
- Dynamic layers from scripts (`thisScene.createLayer`) for games with many objects: fact recorded, no helper yet.
- More templates (starfield, neon geometry, drifting clock).
- GPU-load probe while `capture` runs.
- GitHub social preview image: upload `docs/presentation/hero.jpg` in the repository settings (API cannot set it).
