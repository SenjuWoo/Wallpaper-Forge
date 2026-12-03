# Changelog

## [0.3.1] - 2026-12-03
- Lesson `docs/lessons/beach-nothing-to-see-here.md`: turning an illustration into an interactive OLED web wallpaper.
  Covers outpainting to 16:9 without a visible patchwork (low-frequency harmonize, narrow SD repair windows, LAB +
  grain unify), keeping one sea and one swell direction, a GIMP finishing pass over the gimp-mcp socket, soft-body
  physics, mouse/hover interaction, night lights, generated sound kept in sync from JS, and scripted-input captures.
  The agent skill points to it.

## [0.3.0] - 2026-12-03
- New `tex` command: write `.tex` textures from a PNG (`tex image`) or an mp4 video texture (`tex video`, checks for
  H.264 yuv420p with ffprobe when installed) and read a `.tex` header (`tex info`).
- Lesson `docs/lessons/hidden-form-nebula.md`: a reference clip secretly shaping a procedural scene, decoys, x-ray
  reveal, video textures synced by a timecode strip.
- Seven new verified facts (texture layouts, texture resolution, video clock, combo binding, pointer, saved
  properties) and a `hidden-form` plan route.

## [0.2.0] - 2026-12-03
- First public release on GitHub (MIT).
- `docs/COMMANDS.md` generated from the live parser (`tools/gen_docs.py`, checked by CI and the tests) and
  `docs/TEMPLATES.md`, a guide to writing templates.
- README with real Wallpaper Engine frames, install, tour, OLED rules and how it works.
- CI on Windows and Ubuntu with Python 3.10, 3.13 and 3.14: tests, docs check, template check, a scaffold -> validate ->
  package smoke run with a byte-identical rebuild. Release workflow: tests, reproducible `git archive` zip built twice,
  `SHA256SUMS`, notes from this changelog.
- Contributing guide, security policy, issue and pull request templates, Dependabot for GitHub Actions.

## [0.1.1] - 2026-12-03
- New `sweep` command: gates the whole animation cycle (temp copy with a shortened `#define PERIOD`, frames across one cycle).
- Burn-in check uses a fine per-cell maximum grid, so a thin static bright line is caught.
- Capture: window close is observed, not assumed; engine log errors are scoped to the project's own effects and path;
  missing project.json exits 2 before opening WE; `--preview` never replaces a preview with a blank or gate-failing frame;
  metrics report the real frame size.
- `bump` refuses a version that is not above the current one and stages snapshots so a crash never blocks a retry.
- `package` excludes nested zip files and forge folders at any depth.
- `capabilities` marks optional positionals correctly. Lint warns on reversed smoothstep edges.
- `new --into` backs up an existing project.json even without a scene.json.
- oled-aurora: speed minimum 0.1 (motion never stops), vignette written with ordered smoothstep edges.

## [0.1.0] - 2026-12-03
- First release: `doctor`, `capabilities`, `plan`, `facts`, `templates`, `template-check`, `new`, `validate`, `lint`,
  `capture`, `oled-check`, `apply`, `bump`, `package`.
- Templates `oled-aurora` (OLED Aurora Silk) and `shader-starter`.
- Shader lint for WE's GLSL-to-HLSL dialect, including HLSL keywords used as identifiers (found live: `float line` -> X3000).
- Capture via WE pop-out window + PrintWindow with C# pixel statistics; shader errors read from WE's `log.txt`.
- OLED gate: true-black share, average picture level, motion, static bright area.
- Verified facts (`data/we-facts.json`) against Wallpaper Engine 2.8.52.
