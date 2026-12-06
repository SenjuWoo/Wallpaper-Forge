# Changelog

## [0.6.0] - 2026-12-06
Optional AI providers: generated depth and foreground mattes, behind the same JSON CLI. The core stays
standard-library only; providers are an isolated venv installed once by `wpforge ai setup`.

### Added
- **`wpforge depth`** generates a monocular depth map (Depth-Anything-V2-Small ONNX, Apache-2.0) for a project
  layer or an image file. In a project it writes `materials/depth.tex` ready for
  `add-effect <layer> depthparallax --texture depth=depth`. Convention verified against WE itself: output
  correlates 0.979 (direct, near = bright) with the depth map WE ships in its stock depthparallax preview
  (new fact `effect.depthparallax`).
- **`wpforge segment`** mattes the salient foreground (rembg ISNet; `--model general` for photos, `anime` for
  illustration) into `materials/masks/<name>.tex` in a project, or a grayscale PNG for `mask --image`. It
  reports matte coverage and warns when there is almost no salient foreground (landscapes: use `depth`).
- **`wpforge ai status|setup`** manages the providers. Setup creates an isolated venv outside the repo
  (`%LOCALAPPDATA%\WallpaperForge\ai`, `WPFORGE_AI_ROOT` overrides), installs pinned pip packages and downloads
  the pinned models with SHA-256 checks (`data/ai-providers.json`); it ends with a runner probe. Without setup,
  `depth`/`segment` exit 3 naming the missing pieces and the fix. `doctor` reports provider readiness apart
  from forge/engine health, and creates nothing.
- `Install.ps1 -WithAi` runs the provider setup; the skill now also installs into existing Hermes skills
  folders (default profile and every named profile), mirrored by `Uninstall.ps1`.

### Evaluated, not integrated (recorded in `data/ai-providers.json`)
- Depth Anything 3 (Apache-2.0): torch-only, multi-GB, no canonical pinned ONNX export - safe-reference.
- SAM 3: custom licence, gated checkpoints, ~3 GB of ONNX graphs - reject-install for now.
- SAM 2 (Apache-2.0) point/box prompting and BiRefNet (MIT) mattes: safe-reference, phase 2 candidates.

## [0.5.1] - 2026-12-05
Docs only: one lesson folded in.

### Fixed
- **Guard every JS-computed uniform with `isFinite`.** A NaN lens/mouse/parallax position does not fail visibly:
  `smoothstep(NaN)` comparisons are false, so a NaN lens distance can turn a reveal mask fully ON everywhere
  (reproduced live on a hidden-form web wallpaper, where a capture hook passed `[x, y]` and the JS read `.x`/`.y`).
  `docs/lessons/beach-nothing-to-see-here.md` now carries the guard (safe centre/off fallback, array/object shapes
  accepted in test hooks) in the Interaction section, the scripted-input check and the checklist.

## [0.5.0] - 2026-12-03
Owner audit: right on any path, silent when it works, leaves your keyboard alone, cheaper for an agent to drive.

### Fixed
- **A file in your folder could run inside the forge.** A `json.py` (or any module name) next to the wallpaper you
  were working on was imported instead of Python's own. The launcher now runs isolated: the current folder,
  `PYTHONPATH` and site-packages are not on the import path.
- **`capture` and `sweep` took the keyboard.** The pop-out window became the foreground window for the whole run
  (about nine seconds per capture), so typing went nowhere. It is now sent behind the other windows and the window you
  were in gets the keyboard back; the report says which happened (`focus`).
- **Folders with letters outside the system code page.** The frame paths came back garbled and the capture failed;
  helper scripts and the forge now speak UTF-8 on any console code page, and a project the engine itself cannot open by
  name is shown to it through a temporary junction.
- **`package` could ship an archive that does not load.** An `--exclude` pattern that removed a file the scene needs
  still printed `ok: true`. The archive is now unpacked and validated before it is kept; a failure names the file and
  the fix, and no zip is left behind.
- **Damaged files crashed readers.** A truncated or corrupt `.tex`, PNG or JPEG raised a bare `struct`, `zlib` or index
  error; every reader now reports one error that names the file.
- **Output on stderr when nothing was wrong.** `sweep` printed a note there; it is a `note` field of the report now.
  Stderr stays empty unless the forge itself failed.
- **Usage errors were plain text.** They are JSON like everything else, with the command's `usage`, a working
  `example` and, for a mistyped command, the nearest names. A project that does not exist is exit 2 in every command
  and lists the folders that were tried.
- Wallpaper Engine is found through the Steam path in the registry, so a Steam on any drive works without
  `WE_INSTALL_PATH`. A capture survives the engine starting a new `log.txt` mid-run, and asks for the window a second
  time before it reports that none appeared.

### Added
- **`verify [project] [--quick]`**: one command for "is it right?". For the forge: payload, version mirrors, command
  reference, recipes against the installed engine, templates scaffolded, validated and packaged twice, the test suite,
  and a live render of every template when Wallpaper Engine is there. For a project: validate, capture, gate, review.
  It ends with a `failures` list (check, cause, fix) and says which evidence tiers ran. `--quick` is the offline part
  in under half a second; CI runs it.
- **`capabilities --brief`** (every command with one line and an example, a quarter of the full listing) and
  **`capabilities <command>`** (one command's options). Every command has a working example in `--help`, in
  `capabilities` and in `docs/COMMANDS.md`.
- **`plan` asks about direction once and states how motion is judged.** Picture and interaction routes print
  `confirm_once` (two to four concrete directions to show the user before building) and `motion_rubric` (amplitude,
  attachment, secondary motion, settle, loop, separation, audio only when asked, proof).
- **The cache cleans up after itself.** `bump` keeps the current and the previous release snapshot, `package` the
  current and the previous zip, `new --force` two backups, `capture` the last five runs; `bump`, `package` and `capture`
  list what they removed (`pruned`) and `bump` names the `rollback` version. Only the forge's own `.wpforge` folder is ever pruned.
- `capture` and `sweep` hold the machine's `screen` lock while they render when the AI bundle's lock tool is present,
  so two agents never capture over each other; the report says so (`lock`) and how long the run took (`seconds`).
- Releases carry `MANIFEST.json` (every file with its sha256) and `RECEIPT.json` (commit, tag, archive hash, how to
  rebuild) next to `SHA256SUMS`.

### Changed
- `doctor` takes about half the time (the process table is asked directly instead of through `tasklist`, modules load
  when a command needs them); its failures say which area they belong to (toolchain, payload, engine).
- `Install.ps1` leaves other `PATH` entries exactly as stored, writes only when something changes, keeps one skill
  backup instead of one per install, and ends with the `doctor` verdict. `Uninstall.ps1` follows the same rules.
- CI runs on Python 3.10, 3.14 and 3.15.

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
