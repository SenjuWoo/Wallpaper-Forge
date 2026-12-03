# STATE - Wallpaper Forge

- **Version**: 0.3.1 (released) (source of truth `src/wpforge/__init__.py`)
- **Goal**: a forge that lets any agent build, check, render-prove and package Wallpaper Engine scene wallpapers quickly and well.
- **Repository**: https://github.com/SenjuWoo/Wallpaper-Forge (public, MIT, default branch `main`).
- **Last known good**: `v0.3.1` (https://github.com/SenjuWoo/Wallpaper-Forge/releases/tag/v0.3.1).
- **Run**: `wpforge <command>` once installed, or `wpforge.cmd <command>` in this folder. Tests: `python -I tests/run_tests.py`.
- **Install/update**: `git pull`, then `.\Install.ps1` (tests, agent skill, PATH).
- **Docs**: `python tools/gen_docs.py` regenerates `docs/COMMANDS.md`; `--check` fails when it is stale.
- **Logs**: JSON on stdout; capture/sweep reports in `<project>/.wpforge/captures/<ts>/capture.json`; engine log `<Wallpaper Engine>/log.txt`.

## Done
- CLI: doctor, capabilities, plan, facts, templates, template-check, new, validate, lint, capture, sweep, oled-check, apply, bump, package.
- Templates: oled-aurora, shader-starter. Facts verified against Wallpaper Engine 2.8.52 (`data/we-facts.json`).
- CI (Windows + Ubuntu, Python 3.10/3.13/3.14), reproducible release workflow, Dependabot, issue/PR templates.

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
- Image-layer import (textures) so image scenes do not need the Wallpaper Engine editor.
- Audio-reactive option (verify Wallpaper Engine audio spectrum uniform names from installed shaders first).
- More templates (starfield, neon geometry, drifting clock).
- GPU-load probe while `capture` runs.
- GitHub social preview image: upload `docs/presentation/hero.jpg` in the repository settings (API cannot set it).
