# Changelog

## [0.4.0] - 2026-12-03
Image scenes, interaction, review and study. The forge now covers what strong Workshop scenes are made of.

### Added
- **Still picture to living scene.** `new --image` (picture as first layer, canvas from the picture), `add-image`,
  `grid` (labelled 0..1 coordinates over a picture), `mask` (effect masks and flow maps from shapes or a PNG, with an
  overlay to check), `add-effect` (stock effects copied into the project, mask in the slot the effect reads),
  `add-particles` (stock presets with overrides), `layers`, `remove`, `scene-set` (bloom, camera parallax and shake).
- **Recipes** (`recipes`, `data/recipes.json`): tuned starting points per element - hair, cloth, breathing, water,
  flowing clouds and rivers, foliage, eyes, glow, rays, sparkle, focus blur, grain, depth; dust, fog, embers,
  fireflies, light shafts, snow, rain, leaves, stars, smoke - with mask advice and the reason for each value.
- **Catalogs read from the installed engine**: `effects [name]` and `particles [name]` show every value with its
  default and range, mask and texture slots, cost.
- **Interaction**: a SceneScript library (`scripts`, `add-script`, `data/scripts/`): bob, sway, spin, cursor-follow,
  cursor-lean, drag, hover-grow, click-pop, click-target, click-toggle, pulse, audio, night-only, clock, date, counter.
  `add-text`, `add-sound`, and `add-property --bind` for user settings tied to layers, effects, particles and script
  options. Your own `.js` file works wherever a library id does.
- **`review`**: level (draft, alive, showpiece) and a to-do list from the scene and its latest capture: unmasked warps,
  number of separate motions, particles, light, depth or interaction, texture memory, expensive effects, preview.
  It lays every mask over the capture and reports the share of its region that changed, and checks that the picture
  reaches past the canvas when the camera moves.
- Effects that push pixels along a flow map (`shake`, `waterflow`: recipes `breathing`, `drift`) build that map from
  an ordinary `--mask` (`--flow <degrees>`); without one `add-effect` says that nothing will move. The capture window
  takes the canvas's shape, so portrait and ultrawide scenes are measured whole. Mask names are accepted as typed.
- **Layout and sprites**: `set-layer` (position, scale, overscan, alpha, parallax depth, order), `add-light` (a
  generated soft additive glow), `cut` (lift an object out of a picture onto its own layer, with `--fill` to patch
  the hole). Interaction recipes (`recipes cursor-light | lean | poke | hud-clock | score-game`).
- **`study` and `unpack`**: read `scene.pkg` (PKGV0001-0024), decode textures (RGBA, DXT1/3/5, R8, RG88, embedded
  PNG/JPEG, video), summarise how a scene is built. Accepts a package, a folder or a subscribed Workshop id.
- **Capture**: contact sheet (`sheet.jpg`) and motion map (`motion.jpg`) with every run; `--still-camera` (renders a copy with camera shake and parallax off, so the
  motion map shows the regions); `--title`;
  SceneScript errors (`Uncaught ...Error` with line and column) fail the capture.
- **Gate profiles**: `scene` (rendered and alive, thresholds calibrated on Workshop scenes) next to `oled`;
  `--profile` on `new`, `validate`, `capture`, `sweep`, `oled-check`; stored per project in `wpforge.json`.
- `package --exclude` and a per-project exclude list; `tex image` embeds the PNG or JPEG as it is (any size), `--raw`
  keeps the old uncompressed form, `--repeat` for tiling textures.
- `docs/PLAYBOOK.md`: what strong scenes are made of and how to build each part. 27 new verified facts (image layers,
  embedded textures, masks, stock effect installation, particle presets, scene.pkg, log attribution, SceneScript).
  Routes for still pictures, interactive scenes and study; `plan` prints the playbook path.

### Fixed
- Captures could grab another wallpaper's window: every run shared one window title. Each run now opens its own
  window, waits for it to have a client area, and closes it on error. Parallel captures give correct frames.
- A stock effect whose files were missing from the project rendered without the effect and the capture still passed.
  Errors are now attributed by the wallpaper instance that logged them, and `validate` reports the missing files.
- `validate`, `bump` and `package` rejected web and video projects. They are accepted; the OLED scene rules apply
  to the `oled` profile only.
- `sweep` failed on scenes without a `#define PERIOD`; it now watches them in real time over the same span.
- A zero-size leftover capture window made every grab fail with an unreadable error.
- Docs: the README status, the web route and one lesson line no longer describe older behaviour.

### Not yet
- Writing puppet-warp rigs (`.mdl` bones); automatic segmentation and depth estimation (bring a mask or depth PNG);
  cursor, click and audio reactions cannot be exercised by `capture`.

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
