<div align="center">

![Wallpaper Forge: flowing light filaments on true black, with the tagline 'Build, check and render-prove Wallpaper Engine scene wallpapers from the command line.'](docs/presentation/hero.jpg)

[![CI](https://github.com/SenjuWoo/Wallpaper-Forge/actions/workflows/ci.yml/badge.svg)](https://github.com/SenjuWoo/Wallpaper-Forge/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/SenjuWoo/Wallpaper-Forge?color=22d3ee)](https://github.com/SenjuWoo/Wallpaper-Forge/releases)
[![Python](https://img.shields.io/badge/python-3.10%2B-8b5cf6)](pyproject.toml)
[![Dependencies](https://img.shields.io/badge/runtime%20deps-none-ff5fa8)](pyproject.toml)
[![License: MIT](https://img.shields.io/badge/license-MIT-00e0b8)](LICENSE)

**[Install](#install)** · **[Tour](#a-two-minute-tour)** · **[Playbook](docs/PLAYBOOK.md)** · **[Commands](docs/COMMANDS.md)** · **[Templates](docs/TEMPLATES.md)** · **[OLED](#built-for-oled)** · **[How it works](#how-it-works)** · **[Changelog](CHANGELOG.md)**

</div>

Wallpaper Forge is a command-line workbench for [Wallpaper Engine](https://www.wallpaperengine.io) wallpapers. It turns
a still picture into a living scene (masked motion, particles, light, depth), adds interaction with SceneScript, builds
procedural shader scenes, and takes existing scenes apart to learn from them. It writes the same files the Wallpaper
Engine editor writes and then proves the result with **real frames rendered by Wallpaper Engine itself** - in a pop-out
window, without touching your desktop wallpaper.

It is built so an AI agent (or a person) can go from an idea to a checked, previewed, packaged wallpaper without
guessing file formats: every command prints JSON, and the hard facts about Wallpaper Engine live in versioned data with
their sources.

## What you get

- **Still picture to living scene.** `new --image` makes the picture a layer; `grid` prints coordinates over it;
  `mask` turns described shapes (or a painted PNG) into an effect mask and shows you what it covers; `add-effect`
  applies a stock Wallpaper Engine effect to just that region, from tuned recipes (`hair-sway`, `cloth-sway`,
  `breathing`, `water-ripple`, `drift`, `foliage-sway`, `glow-pulse`, ...); `add-particles` adds dust, fog, embers,
  snow or light shafts.
- **Optional AI providers.** `wpforge ai setup` (one-time) installs an isolated venv with pinned,
  hash-checked models and every dependency held to an exact version: `wpforge depth` generates a monocular depth map (Depth-Anything-V2-Small ONNX) as a
  `depthparallax` texture - near = bright, matching WE's own shipped depth maps (measured correlation 0.979) -
  and `wpforge segment` mattes the main subject (rembg ISNet, general/anime) into a mask texture. The forge
  core stays standard-library only; without setup both commands say so and name the fix.
- **Interaction.** A SceneScript library (`scripts`, `add-script`): layers that follow or lean toward the cursor, can be
  dragged, pop on a click, pulse with the music, appear at night; a clock, a date, and the pieces of a small
  click-to-score game. Text layers, sound layers, and user settings tied to any of it (`add-property --bind`).
- **A reviewer.** `review` reads the scene and the latest capture and says whether it is a draft, alive or a showpiece,
  with a to-do list: missing masks, too few separate motions, no air, no light, texture memory, expensive effects.
- **Study.** `study` unpacks a `scene.pkg` (or a Workshop wallpaper you are subscribed to), decodes its textures and
  reports how it was built: layers, effects with their values and masks, particles, scripts.
- **Templates that scale to any resolution.** Procedural shader scenes, crisp at 1080p, 1440p or 4K, a few kilobytes on
  disk. `oled-aurora` (flowing light filaments, aurora rays, sparks and stars on true black), `oled-starfield` (a slow
  flight through a deep starfield with warp streaks and meteors), `neon-geometry` (nested neon polygons turning against
  each other) and `shader-starter` (one glowing wave, the blank page for your own shader).
- **A shader lint for Wallpaper Engine's dialect.** Wallpaper Engine compiles its GLSL to HLSL. `fract`, `texture2D`,
  unbounded loops or a variable named `line` (an HLSL keyword) make an effect silently draw nothing; `wpforge lint`
  names them first.
- **Validation of the whole project.** Effect files and dependencies, every shader value key against the shader's own
  annotations, every user-property binding, slider ranges, and the OLED scene settings.
- **Render proof.** `capture` opens the wallpaper in a Wallpaper Engine pop-out window, grabs lossless frames, reads
  the engine log for compile errors and writes `preview.jpg`.
  It also writes a contact sheet of the frames and a motion map (what moved, tinted), fails on SceneScript errors, and
  samples GPU load before and during the render (`nvidia-smi`, machine-wide, idle and change reported).
- **Two gates.** `oled`: share of pixels at exact black, average picture level, motion, and static bright areas (burn-in
  risk), across the **whole animation cycle** with `sweep`. `scene`: for lit pictures, it rendered and enough of it moves.
- **Releases you can trust.** `bump` keeps a last-known-good snapshot; `package` zips runtime files only, byte-identical
  on every rebuild.

## Install

Requirements: Windows 10/11, Python 3.10+ and Wallpaper Engine (Steam) for `capture`, `sweep` and `apply`.
No Python packages.

1. Download `wallpaper-forge-v<version>.zip` from [Releases](https://github.com/SenjuWoo/Wallpaper-Forge/releases)
   and check it against `SHA256SUMS` (`MANIFEST.json` lists every file inside with its hash), or `git clone https://github.com/SenjuWoo/Wallpaper-Forge`.
2. In the folder, run:
   ```powershell
   .\Install.ps1
   ```
   It runs the test suite, installs the agent skill into existing `~/.claude/skills` and `~/.agents/skills` folders,
   puts `wpforge` on your PATH and prints the `doctor` verdict. `wpforge.cmd` in the folder also works without installing.
   Add `-WithAi` for the optional depth/segmentation providers (or run `wpforge ai setup` any time later; they need
   Python 3.12+, the forge itself runs on 3.10+).
3. Open a new terminal: `wpforge doctor`.

## A two-minute tour

```powershell
wpforge doctor                                   # forge, Wallpaper Engine install and capture tooling, checked separately
wpforge plan "animated OLED wallpaper, 1440p"    # route, steps, verified facts, pitfalls
wpforge new my_aurora --template oled-aurora --width 2560 --height 1440
wpforge capture my_aurora --preview              # real render + OLED gate + preview.jpg
wpforge sweep my_aurora                          # the same gate across the whole animation cycle
wpforge bump my_aurora 1.0.0 --note "first release"
wpforge package my_aurora                        # runtime files only, reproducible zip
```

From a picture instead of a template:

```powershell
wpforge new lakeside --image lakeside.png        # the picture is the first layer; canvas = its size
wpforge grid lakeside                            # a labelled 0..1 grid over the picture, to read regions off
wpforge mask lakeside water --shapes @water.json # shapes -> mask + an overlay showing what it covers
wpforge add-effect lakeside picture water-ripple --mask masks/water
wpforge add-particles lakeside dust --x 1400 --y 500
wpforge add-script lakeside picture origin cursor-lean --set amount=12
wpforge capture lakeside --preview               # frames, contact sheet, motion map, gate
wpforge review lakeside                          # draft | alive | showpiece, and what is missing
```

The craft behind those steps - what strong scenes are made of, how to place masks, how much is too much - is in the
[playbook](docs/PLAYBOOK.md).

`new` creates the project in Wallpaper Engine's `myprojects` folder, so it shows up under **My Wallpapers** right away.
Pick it there (or `wpforge apply my_aurora`) and tune it in the properties panel.

The whole animation cycle of `oled-aurora`, as `sweep` captured it from Wallpaper Engine:

![16 real Wallpaper Engine frames spread over one animation cycle of the oled-aurora template](docs/presentation/cycle.jpg)

## Built for OLED

| Rule | How the forge holds it |
|---|---|
| Black means off | Scene clear colour `0 0 0` (validated), glows cut to exact 0 by a threshold, dithering only on lit pixels. Gate: at least 55% of pixels at exact black. |
| Low average brightness | Gate: average picture level at most 12% (OLED panels dim the whole screen as it rises). |
| Nothing bright stands still | Gate: no fine-grid cell stays lit and unchanged across frames (catches thin static lines too). Template motion never stops (speed floor). |
| Every moment counts | `sweep` compresses the animation loop and checks frames across all of it, not the first few seconds. |

Thresholds and their reasons live in [`data/oled-rules.json`](data/oled-rules.json).

## Commands

| Command | What it does |
|---|---|
| `doctor` | Forge health, Wallpaper Engine discovery, capture tooling - separate verdicts |
| `verify [project] [--quick]` | Every check in one run, ending with a `failures` list; `--quick` is offline and takes about a second |
| `capabilities [command] [--full]` | One line per command by default; one command's options and example by name; `--full` every option (generated from the parser) |
| `plan "<request>" [--route <id>]` | Route a request: steps, the recipes it names, facts, what to avoid, and the other routes that fit |
| `facts [query] [--all]` | Verified Wallpaper Engine facts with their source: an index by default, the matching facts in full for a query |
| `templates`, `template-check` | List templates; check shader lint and control wiring |
| `new` | Create a project from a template or from a picture (`--image`); `--into` an existing folder, with backup |
| `grid`, `mask` | Coordinate grid over a picture; effect masks and flow maps from shapes or a PNG |
| `effects`, `particles`, `recipes` | What the installed engine ships (`effects --full` adds value names), tuned starting points for each part of a picture, and techniques for project-local shaders |
| `add-image`, `add-effect`, `add-particles` | Layers, masked stock effects, particle presets |
| `set-layer`, `add-light`, `cut` | Move, scale and order layers; a soft glow layer; lift an object out of a picture onto its own layer |
| `scripts`, `add-script`, `add-text`, `add-sound`, `add-property` | SceneScript library, text and sound layers, user settings |
| `layers`, `remove`, `scene-set` | Inspect and edit a scene; bloom, camera parallax, camera shake |
| `review` | Level and to-do list for a scene |
| `study`, `unpack` | Take a scene.pkg or Workshop wallpaper apart |
| `tex` | Write or read `.tex` textures (image, video) |
| `ai status|setup`, `depth`, `segment` | Optional AI providers: status/one-time setup, depth map for depthparallax, salient-foreground matte as a mask (isolated venv, hash-checked models; see `data/ai-providers.json`) |
| `validate`, `lint` | Structural checks of a project (scene, web, video); lint one shader |
| `capture` | Real render in a pop-out window: frames, contact sheet, motion map, gate, `--preview` |
| `sweep` | The gate across the whole animation cycle (or a long real-time stretch) |
| `oled-check` | Re-run the gate on a saved capture report |
| `bump`, `package` | Version with last-known-good snapshot; reproducible runtime zip, `--exclude` for source art |
| `apply` | Set as desktop wallpaper (explicit; changes your wallpaper) |

Full reference with every option: [docs/COMMANDS.md](docs/COMMANDS.md). Exit codes: `0` ok, `1` check failed,
`2` usage, `3` environment (Wallpaper Engine missing).

## How it works

- **Image scenes.** A picture is embedded in a `.tex` as it is (any size). A stock effect is copied into the project
  with its materials and shaders - referenced from the engine folder it silently does nothing - and its mask goes into
  the texture slot that effect's shader reads it from. Catalogs of effects and particle presets are read from your
  installed engine, not from a table that can go stale.
- **Files.** A procedural wallpaper is one full-canvas solid layer with a project-local effect
  (`effects/<name>/effect.json`, a material and a `.frag`/`.vert` pair). Shader values are bound to user properties with
  `{"user": "<property>", "value": ...}` - the form Wallpaper Engine's own editor writes.
- **Capture.** `wallpaper64.exe -control openWallpaper -playInWindow` opens a pop-out window; `PrintWindow` with full
  content rendering reads the GPU frame even when the window is covered. Pixel statistics are computed in C# inside
  PowerShell, so there is no imaging dependency. Compile errors come from Wallpaper Engine's `log.txt`, scoped to your
  project's own effects and to the wallpaper instance the capture opened; every capture uses its own window, so runs in
  parallel never mix.
- **Facts.** [`data/we-facts.json`](data/we-facts.json) records each file-format and engine fact with where it was
  verified (installed assets, Workshop scenes, live engine runs), checked against Wallpaper Engine 2.8.52; `wpforge verify`
  re-checks every recipe against the engine you have installed.
- **Boundaries.** The Wallpaper Engine install and Workshop content are read-only. Writes go to the project you name.
  `capture` and `sweep` never change your desktop wallpaper; `apply` does and runs only when asked. Publishing to the
  Workshop stays a manual step in the Wallpaper Engine editor.

## For AI agents

[AGENTS.md](AGENTS.md) is the runbook (`CLAUDE.md` points at it) and `skills/wallpaper-forge/SKILL.md` the skill
`Install.ps1` installs; `wpforge doctor` says when an installed skill copy no longer matches the checkout. An opt-in
MCP bridge (`python forge_mcp.py`: plan, capabilities, doctor, run over stdio) is never started on its own.
Start every task with `wpforge doctor` and `wpforge plan "<request>"`, read [docs/PLAYBOOK.md](docs/PLAYBOOK.md) once,
and report evidence in tiers: structural (`validate`), render (`capture`), gate, parts present (`review`);
`wpforge verify <project>` runs them in one go. Long-run
desktop behaviour and cursor or audio reactions are not proven by any of them.

## Status

Image scenes from a still picture, masks, stock effects and particles, SceneScript interaction, text and sound
layers, user settings, scene review and study, next to the procedural shader templates. Optional AI providers
(`wpforge ai setup`): generated depth maps for `depthparallax` and salient-foreground mattes for masks and cuts -
the core stays dependency-free and every authoring path works without them. Web and video wallpapers are
validated, captured, versioned and packaged but not authored. Not yet: writing puppet-warp rigs (bones, `.mdl`),
text/point-prompted segmentation (SAM-class models; evaluated, see `data/ai-providers.json`), 3D model layers,
real-time clip capture. What changed in each version: [CHANGELOG.md](CHANGELOG.md).

## Licence

MIT - see [LICENSE](LICENSE). Wallpaper Engine is developed by the Wallpaper Engine Team; this project is not affiliated
with it. See [THIRD-PARTY.md](THIRD-PARTY.md).
