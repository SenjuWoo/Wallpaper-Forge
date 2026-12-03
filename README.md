<div align="center">

![Wallpaper Forge: flowing light filaments on true black, with the tagline 'Build, check and render-prove Wallpaper Engine scene wallpapers from the command line.'](docs/presentation/hero.jpg)

[![CI](https://github.com/SenjuWoo/Wallpaper-Forge/actions/workflows/ci.yml/badge.svg)](https://github.com/SenjuWoo/Wallpaper-Forge/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/SenjuWoo/Wallpaper-Forge?color=22d3ee)](https://github.com/SenjuWoo/Wallpaper-Forge/releases)
[![Python](https://img.shields.io/badge/python-3.10%2B-8b5cf6)](pyproject.toml)
[![Dependencies](https://img.shields.io/badge/runtime%20deps-none-ff5fa8)](pyproject.toml)
[![License: MIT](https://img.shields.io/badge/license-MIT-00e0b8)](LICENSE)

**[Install](#install)** · **[Tour](#a-two-minute-tour)** · **[Commands](docs/COMMANDS.md)** · **[Templates](docs/TEMPLATES.md)** · **[OLED](#built-for-oled)** · **[How it works](#how-it-works)** · **[Changelog](CHANGELOG.md)**

</div>

Wallpaper Forge is a command-line workbench for [Wallpaper Engine](https://www.wallpaperengine.io) **scene** wallpapers.
It writes the same files the Wallpaper Engine editor writes, catches shader mistakes before the engine does, and then
proves the result with **real frames rendered by Wallpaper Engine itself** - in a pop-out window, without touching your
desktop wallpaper.

It is built so an AI agent (or a person) can go from an idea to a checked, previewed, packaged wallpaper without
guessing file formats: every command prints JSON, and the hard facts about Wallpaper Engine live in versioned data with
their sources.

## What you get

- **Templates that scale to any resolution.** Procedural shader scenes, crisp at 1080p, 1440p or 4K, a few kilobytes on
  disk. `oled-aurora` (flowing light filaments, aurora rays, sparks and stars on true black) and `shader-starter`
  (one glowing wave, the blank page for your own shader).
- **A shader lint for Wallpaper Engine's dialect.** Wallpaper Engine compiles its GLSL to HLSL. `fract`, `texture2D`,
  unbounded loops or a variable named `line` (an HLSL keyword) make an effect silently draw nothing; `wpforge lint`
  names them first.
- **Validation of the whole project.** Effect files and dependencies, every shader value key against the shader's own
  annotations, every user-property binding, slider ranges, and the OLED scene settings.
- **Render proof.** `capture` opens the wallpaper in a Wallpaper Engine pop-out window, grabs lossless frames, reads
  the engine log for compile errors and writes `preview.jpg`.
- **A gate for OLED.** Share of pixels at exact black, average picture level, motion, and static bright areas (burn-in
  risk) - measured on real frames, across the **whole animation cycle** with `sweep`.
- **Releases you can trust.** `bump` keeps a last-known-good snapshot; `package` zips runtime files only, byte-identical
  on every rebuild.

## Install

Requirements: Windows 10/11, Python 3.10+ and Wallpaper Engine (Steam) for `capture`, `sweep` and `apply`.
No Python packages.

1. Download `wallpaper-forge-v<version>.zip` from [Releases](https://github.com/SenjuWoo/Wallpaper-Forge/releases)
   and check it against `SHA256SUMS`, or `git clone https://github.com/SenjuWoo/Wallpaper-Forge`.
2. In the folder, run:
   ```powershell
   .\Install.ps1
   ```
   It runs the test suite, installs the agent skill into existing `~/.claude/skills` and `~/.agents/skills` folders and
   puts `wpforge` on your PATH. `wpforge.cmd` in the folder also works without installing.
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
| `capabilities` | Every command and option, generated from the parser |
| `plan "<request>"` | Route a request: steps, facts, what to avoid |
| `facts [query]` | Verified Wallpaper Engine facts with their source |
| `templates`, `template-check` | List templates; check shader lint and control wiring |
| `new` | Create a project from a template (or `--into` an existing folder, with backup) |
| `validate`, `lint` | Structural checks of a project; lint one shader |
| `capture` | Real render in a pop-out window, PNG frames, OLED gate, `--preview` |
| `sweep` | OLED gate across the whole animation cycle |
| `oled-check` | Re-run the gate on a saved capture report |
| `bump`, `package` | Version with last-known-good snapshot; reproducible runtime zip |
| `apply` | Set as desktop wallpaper (explicit; changes your wallpaper) |

Full reference with every option: [docs/COMMANDS.md](docs/COMMANDS.md). Exit codes: `0` ok, `1` check failed,
`2` usage, `3` environment (Wallpaper Engine missing).

## How it works

- **Files.** A procedural wallpaper is one full-canvas solid layer with a project-local effect
  (`effects/<name>/effect.json`, a material and a `.frag`/`.vert` pair). Shader values are bound to user properties with
  `{"user": "<property>", "value": ...}` - the form Wallpaper Engine's own editor writes.
- **Capture.** `wallpaper64.exe -control openWallpaper -playInWindow` opens a pop-out window; `PrintWindow` with full
  content rendering reads the GPU frame even when the window is covered. Pixel statistics are computed in C# inside
  PowerShell, so there is no imaging dependency. Compile errors come from Wallpaper Engine's `log.txt`, scoped to your
  project's own effects.
- **Facts.** [`data/we-facts.json`](data/we-facts.json) records each file-format and engine fact with where it was
  verified (installed assets, Workshop scenes, live engine runs), checked against Wallpaper Engine 2.8.52.
- **Boundaries.** The Wallpaper Engine install and Workshop content are read-only. Writes go to the project you name.
  `capture` and `sweep` never change your desktop wallpaper; `apply` does and runs only when asked. Publishing to the
  Workshop stays a manual step in the Wallpaper Engine editor.

## For AI agents

[AGENTS.md](AGENTS.md) is the runbook and `skills/wallpaper-forge/SKILL.md` the skill `Install.ps1` installs.
Start every task with `wpforge doctor` and `wpforge plan "<request>"`, and report evidence in tiers: structural
(`validate`), render (`capture`), OLED (`capture`/`sweep` gate). Long-run desktop behaviour is not proven by any of them.

## Status

0.2.0: scene wallpapers with procedural shader effects. Not yet: importing images as layers (use the Wallpaper Engine
editor for those, then `validate`/`capture`/`package`), web and video wallpapers, audio-reactive templates.

## Licence

MIT - see [LICENSE](LICENSE). Wallpaper Engine is developed by the Wallpaper Engine Team; this project is not affiliated
with it. See [THIRD-PARTY.md](THIRD-PARTY.md).
