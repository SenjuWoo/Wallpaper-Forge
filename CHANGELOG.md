# Changelog

## [0.9.4] - 2026-12-30

Dependency update for the optional AI providers.

- `segment` returns an empty mask when the picture has no subject, so its "almost no salient foreground" warning appears.
  Before, a blank picture could get a mask made of noise. Pictures with a subject give byte-identical masks.
- `data/ai-providers.json`: rembg 2.0.98 -> 2.0.100; no other package moves. numpy stays on 2.5.5 because rembg needs
  numba, which does not accept numpy 2.6 yet. Run `wpforge ai setup` once after updating.

## [0.9.3] - 2026-12-29

### Fixed
- `add-script` accepts scripts that use `animationEvent`, `cameraEvent` or `editorDraw`, which the engine calls. An export the forge does not know is a warning now, so an event of a newer engine is not refused.
- Workshop scenes and the engine's own samples no longer fail `validate`, `review` and `package` over the black-background rule for OLED screens; it is a warning there. A picture the engine renders itself (`_rt_FullFrameBuffer`) is not reported as a missing texture.

## [0.9.2] - 2026-12-25

Dependency update for the optional AI providers.

- `data/ai-providers.json`: rembg 2.0.97 -> 2.0.98. Same requirements, no other package moves, and four `segment` runs
  (JPEG, transparent and grey pictures; anime and general models) give byte-identical masks before and after. Run
  `wpforge ai setup` once after updating.

## [0.9.1] - 2026-12-23

Dependency update for the optional AI providers.

- `data/ai-providers.json`: rembg 2.0.95 -> 2.0.97. Upstream fixes cutouts of pictures that already have transparency,
  SAM mask edges, reading a picture from a URL and interrupted model copies. The forge asks rembg for the matte only,
  and that path is unchanged; no other package moves. Proven by `wpforge ai setup` and one `segment` on the CPU with the
  pinned ISNet file. Run `wpforge ai setup` once after updating.

## [0.9.0] - 2026-12-22

- `wpforge plan` reads more of the request. It lists the `recipes` the request names (rain, hair, lanterns, a clock ...)
  with the command that uses each, says which words it `matched`, and says so when it had to guess. A request such as
  "snow falling on a cabin" or "a dragon" goes to the picture route; it used to land on the shader route.
- `plan` names the `other_routes` a request touches with the command that opens each: `plan "<request>" --route <id>`.
- New `troubleshoot` route: "my wallpaper is black", "the hair is stuck", "it stutters" get steps that find the layer at
  fault. The picture route also says what to do when there is no picture yet.
- `review` measures every painted channel of a project-local effect against the capture. A channel that barely moved is
  named in the to-do list; before, only the first mask texture's red channel was read.
- A mistyped recipe, effect or particle preset is answered with the nearest names.
- Three expensive effects is no longer written as a limit: the advice is to compare the GPU change `capture` reports.
- The agent skill is half as long. What it repeated from `plan` and the playbook is gone; mask shape types and name rules
  moved into the playbook.
- Optional AI providers: rembg 2.0.94 -> 2.0.95 (keeps colour profiles, reads premultiplied grayscale). The matte path
  the forge uses is unchanged and no other package moves.

## [0.8.3] - 2026-12-18

Dependency update for the optional AI providers.

- `data/ai-providers.json`: rembg 2.0.93 -> 2.0.94. rembg now downloads with the standard library and no longer
  needs pooch, requests, scikit-image or jsonschema (it uses fastjsonschema), so the provider venv drops 16
  transitive packages; the `constraints` list is the pip freeze of the new set (11 packages, fastjsonschema 2.22.3
  added). The model layout under `U2NET_HOME` (`models/<name>/<name>.onnx`) is unchanged, so the pinned ISNet files
  are found offline. Proven by `wpforge ai setup` into a fresh venv (the install equals `pip` + `constraints`, nothing
  extra) and `segment` (general and anime) and `depth` on the repository's own images: every output is
  byte-identical to rembg 2.0.93's.
- The pin test checks each package is pinned once instead of a minimum constraint count.

## [0.8.2] - 2026-12-18

Agent guidance only; no forge code changed.

- `AGENTS.md` gains a learning-loop rule: read `lesson-inbox/` before working and take each lesson on its merits,
  and hand anything learned about another owner's tool, forge or skill that the next agent should not have to
  rediscover to that owner through the bundle's lesson tool.
- The `wallpaper-forge` skill routes every such finding to its owner, not only forge defects.

## [0.8.1] - 2026-12-17

Dependency update for the optional AI providers.

- `data/ai-providers.json`: rembg 2.0.89 -> 2.0.93 (grayscale, palette and 16-bit input handling, Python 3.14
  support, CLI fixes). Its requirements stay within the pinned set (pillow 13.0.0, Python 3.12+), so the
  `constraints` list is unchanged. Proven by `wpforge ai setup` into a fresh venv (the install matches the
  constraints exactly), and `segment` and `depth` on the repository's own images: the mattes are byte-identical to
  rembg 2.0.89's.
- `upstreams.json` declares the forge's external dependencies for the update watch.

## [0.8.0] - 2026-12-15

Owner pass: two defects, a review miscount and a capture retry fixed; bounded listings and a stricter agent contract;
three craft lessons folded into the docs and recipes.

### Changed (CLI contract)
- `capabilities` is one line per command by default (about 5 KB, was 35 KB); `--full` lists every option, `--brief`
  is still accepted. The MCP bridge's `full=true` asks for `--full`.
- `facts` without a query prints an index (id and a short line) and points at `facts <id or word>`; `--all` prints
  every fact in full. `effects` lists name, group, cost and mask by default; `--full` adds value names and textures.
- JSON goes out compact when stdout is a pipe and indented at a terminal.
- Every usage error carries `fix` and `next`, the one command to run next (`wpforge capabilities <command>`).

### Added
- `doctor` reports installed agent-skill copies that differ from the checkout, by content hash of every file
  (`skill_installed`, with a warning that names `Install.ps1`), and settings (`WE_INSTALL_PATH`, `WPFORGE_LOCK_TOOL`,
  `WPFORGE_AI_ROOT`, `UABS_ROOT`) that point at a missing path. Both are warnings, never a failed forge.
- `capture` and `sweep` grab once more when the frames come back blank, or frozen on a project that should move
  (effects, particles, scripts, a `PERIOD` shader, or a last capture that moved); the report says why (`retried`).
- `add-property --bind <layer>.effect<id>.<value>.<option>` ties a user setting to an option of a script on an effect
  value (as `add-script --effect` writes it); `<layer>.script.<value>.<option>` finds a single scripted effect value
  of that name too.
- `recipes hanging-mass-swing`: a technique for a large soft mass that swings from one attachment (project-local
  pendulum warp over a clean plate); recipes have a `techniques` section for project-local shaders.
- `CLAUDE.md` (points at `AGENTS.md`), `docs/RELEASE.md` (the one release path); tests for the listing byte ceiling,
  the usage-error envelope on the real process, `--help` never starting an action, the installer's dry run under
  Windows PowerShell 5.1, every documented file being in the release archive, and no local account name in tracked text.

### Fixed
- `capture --frames 1` crashed with `TypeError` (`None >= float`) instead of reporting the gate's "needs >= 2 frames".
- `review` counted a project-local effect on a picture as no moving region: each painted channel of its mask textures
  is now a region (normal maps and opaque alpha are not), and one region when the masks cannot be read.
- `depthparallax` recipe and playbook: on photos with a near subject it can zoom the frame and smear the silhouette;
  the alternatives are named.
- The hidden-form case study teaches the current five-block timecode strip (fifths, finer phase block, 18,000-frame
  limit) and names the old four-block layout.
- Docs: `verify --quick` does not run the tests (AGENTS said it did); the stamped agent-contract block with a false
  "brief by default" claim is gone from `AGENTS.md` and the skill; STATE, PLAN and QUALITY carry current truth only.

## [0.7.3] - 2026-12-11

- AI-first contract: `--json` accepted on every command, `capabilities` and `plan` covered by `tests/test_agent_contract.py`, an opt-in stdio MCP bridge (`python forge_mcp.py`: plan, capabilities, doctor, run).

## [0.7.2] - 2026-12-11
- Finished-wallpaper write-ups moved from `docs/lessons/` to `docs/case-studies/` (routes and facts point there).
- Defects other sessions hit now land in `lesson-inbox/` (bundle `lesson.py` / `field_report.py`); `FIELD-REPORTS.md` is retired.

## [0.7.1] - 2026-12-11
- Context rot: worked examples are no longer printed by default. Subcommand `--help` epilogues dropped the
  `example: <call>` line (now a pointer to `wpforge capabilities <command>`), and `capabilities` listings omit
  the per-command `example` unless `--examples` is passed.
- A single-command description still carries its example, and usage errors still attach the right call — both
  are asked for, not default-seen.
- The generated command reference is unchanged: the doc generator now asks for `--examples` internally.
- Fixed the public-text test so it no longer scans ignored local lesson dropoffs (the offline suite failed on a
  developer machine while CI stayed green).

## [0.7.0] - 2026-12-08
Owner audit: every 0.6.0 claim re-checked, twenty-five defects fixed (seventeen with a regression test, the rest proven live or by source), the slow paths
made fast, a GPU load probe in `capture` and two new OLED templates.

### Added
- **Templates `oled-starfield`** (a slow flight through eight depth layers of stars around a wandering vanishing point,
  warp streaks along the line to it, meteor slots) **and `neon-geometry`** (nested regular polygons as thin neon tubes
  turning against each other, each with a pulse of light running round it). Both are periodic in their `PERIOD`, cut
  glows to exact black and pass the full OLED gate live (starfield: true black 95%, APL 0.2%, motion 0.92; neon: true
  black 86%, APL 0.8%, motion 0.90). `wpforge verify` renders them with the others.
- **GPU load in every `capture` / `sweep` report** (`gpu`): an `nvidia-smi` sample before the pop-out opens, then one
  every 500 ms while it renders; mean, peak and change, labelled machine-wide. Without NVIDIA tools the field says so.
- `data/ai-providers.json` `constraints`: every transitive package of the proven AI venv held to an exact version and
  passed to pip as a constraints file. `verify` fails a pin that is not `name==version` or a package pinned twice.
- `study` reports layer rotation in degrees (`angles_deg`); Workshop scenes turn many layers (46 of 49 in one) and
  the summary never showed it.

### Fixed
- The machine screen lock was silently off for every capture since the machine map changed its bundle line to
  `- This bundle (<bundle> below): <path>`. Both forms are read, plus `UABS_ROOT` and `%LOCALAPPDATA%`; `Install.ps1`
  too.
- `set-layer --angle` wrote degrees where scene.json holds radians (stock scenes store 3.142 for a half turn): a
  90 degree turn rendered as about 5157 degrees.
- `validate` passed a project whose sound file or text-layer font was missing.
- `validate` checked user-property bindings only on effect values. Bindings anywhere (layer values, effect visibility,
  script options, particle overrides, both the string and the `{"name": ...}` form) are now checked; a binding to an
  unknown property outside effect values is a warning, because the engine then keeps the start value.
- `review` failed the cover check when the picture's scale was driven by a script or a user property.
- Zero or negative `--frames`, `--interval`, `--wait`, `--period`, `--size`, `--step`, `--width`, `--height`,
  `--monitor` were reported as forge defects (`sweep --frames 0`: ZeroDivisionError); they are usage errors (exit 2).
- `grid` on a project with no image layer was reported as a forge defect (StopIteration); it is a usage error with
  the fix.
- `capture`: a PowerShell helper past its time budget crashed with an unhandled timeout and could leave the pop-out
  open. It is now a capture failure naming the budget, with the window closed by its title.
- The engine log read before a capture dropped its first line even when it read from the start of the file, so an
  instance id could be missing from the known set.
- `Install.ps1` printed an empty verdict when the launcher exited 2.
- `tex video --size` with a bad value was reported as a forge defect.
- `capture`: when the contact sheet or motion map could not be written, the helper printed invalid JSON
  (`"sheet":,` - PowerShell 5.1 writes nothing for a null) and good frames were thrown away. It now writes `null`,
  keeps the frames and names the failed picture in `picture_error` (the null path proven in a PowerShell 5.1 script
  built from the helper's lines; the shipped helper's success path is proven by every live capture).
- `ai setup` on Python 3.10 or 3.11 ended in a raw pip error after downloading: the pinned onnxruntime and numpy have
  no wheels there. Setup now stops first with the floor (`python_min` 3.12 in `data/ai-providers.json`) and the fix;
  the forge itself still runs on 3.10+.
- Numeric options accepted `inf` (`add-light --size inf` wrote `inf` into scene.json); `nan` and `inf` are usage errors.
- `validate` no longer crashes on a malformed binding such as `{"user": ["a"]}`.
- `capture` failed with "no client area" when the pop-out was minimised mid-run (show desktop, minimise all; it took
  out three of four template renders in one `verify` while the desktop was in use). The helper restores the window
  without activating it, sends it back to the bottom and reads on (`restored_from_minimised` in the report; at most
  three times). Proven live by minimising the pop-out during a capture: all frames rendered.
- CI: the Windows launcher step ran `wpforge.cmd` without `call`, so cmd never came back from the first line and
  `verify --quick` through the launcher never ran. Both lines use `call` and fail the step on a non-zero exit.
- Library scripts went NaN for good on hostile options: `bob`, `sway` and `pulse` with `seconds=0`, and `audio` with a
  fractional `band` (its smoothed level fed the NaN back into itself after the option was fixed). All four clamp their
  inputs; `audio` also survives a missing audio buffer. A test runs each script outside the engine with such options.
- `add-script --set` wrote options outside a script's slider range, or not numbers, without a word; it now warns (and
  still writes them). An option given to a script that declares no options (`drag`) was silently dropped; it is an
  error now, like any other unknown option.
- `add-script ... scale audio` shrank the layer to 30% in silence (the defaults are for alpha). Scripts can carry
  per-property defaults; `audio` on `scale` gets `low=1 high=1.2` unless given (`defaults_applied` in the result).
- `click-target` drifted 17% faster than its `wander` (pixels per second) until the first click.
- Recipes `hair-sway` and `cloth-sway` had the waterwaves `scale` backwards (the stock shader runs
  `sin(time*speed + position*scale)`: larger is finer). Hair now gets the finer waves (130), cloth the broader (80);
  the playbook's jelly fix says the same.
- Recipe `hud-clock` added a bright static clock while the OLED rules forbid one: it is dim now and drifts slowly.
- Data and docs that were wrong: recipe strength "about half the effect's default" (true only for waterwaves),
  `fog-low` quoting all-preset statistics as its own, `depth-parallax` not naming `wpforge depth`, the SceneScript
  options fact missing `addCombo` and `addColor`, `SECURITY.md` claiming no network and project-only writes (it now
  lists `ai setup`, every program started and every place written), `CONTRIBUTING.md` naming one test file of four.

### Changed
- `plan` for interactive scenes: the route's rubric takes the shared picture-motion lines from `image-scene`
  (`rubric_from`) instead of a copy that could drift; `verify` fails a `rubric_from` naming no route.
- `segment`: the runner measures matte coverage while it holds the matte in memory; the command no longer decodes the
  1080p PNG again in pure Python (1.77 s on a real 1920x1080 matte, now none).
- `tex.read_png` decodes row filters as whole-row operations (bytewise add without carries for "up", running sums for
  "sub", lookup tables for palettes): 3.4 times faster on that matte with byte-identical output, which also speeds up
  `review` on every mask PNG.
- `review` reads only the header of each `.tex` for texture memory (14.7 ms -> 0.8 ms on a 58 MB project).
- Atomic renames (`scene.json` and every other file the forge writes, `bump` snapshots, `package` zips) retry for up
  to about 2.5 s when Windows reports the file as in use (a virus scanner on a fresh copy, the engine reading the
  scene) instead of failing the command.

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
