# Wallpaper Forge - agent runbook

Command-line forge for Wallpaper Engine wallpapers: turn a still picture into a living scene (masked stock effects,
particles, light, depth), add interaction with SceneScript, scaffold procedural shader scenes, study existing scenes,
render real frames in a WE pop-out window, gate and review the result, bump and package.
Python standard library only. The checkout is the install (`wpforge.cmd`).

## Start
1. `wpforge doctor` - forge health, WE discovery and capture tooling, reported separately (exit 0 / 1 / 3).
2. `wpforge plan "<request>"` - route, steps, verified facts, what to avoid, and the path of the playbook.
3. `docs/PLAYBOOK.md` - the craft: what strong scenes are made of and how to build each part. Read it once.
4. `wpforge capabilities --brief` - every command with an example; `capabilities <command>` - one command's options
   (the full listing is 34 KB: ask for it only when you need all of it). `wpforge facts [query]` - verified WE
   file-format and engine facts with provenance.

## The loops
- **Picture -> living scene**: `new <name> --image <file>` -> `grid` (look) -> per element: `recipes`, `mask` (look at
  the overlay), `add-effect ... --mask` -> `add-particles` -> `capture --preview` (look at `sheet.jpg`, `motion.jpg`) ->
  `review` -> repeat until `showpiece` and it looks right -> `sweep` -> `bump` -> `package`.
- **Interaction**: `recipes` (interactions) -> `add-light` / `cut` / `add-image` (things that move alone are their own
  layer) -> `add-script` -> `add-text` -> `add-property --bind` -> `capture` (runs every script; a thrown error fails it).
- **Procedural shader**: `new <name> --template <id>` -> edit `shaders/effects/<effect>.frag` -> `validate` ->
  `capture --preview` -> `sweep` -> `bump` -> `package`.
- **Study / edit**: `study <pkg | folder | workshop id>`; for an own project `layers`, `review`, then the commands above.
- **Optional AI providers**: `ai status` -> (once) `ai setup` -> `segment <project> <mask>` (salient-foreground matte as a
  mask; look at the PNG, near-empty coverage means shapes instead) and `depth <project>` (`materials/depth.tex` for
  `depthparallax`, near = bright). They run in an isolated venv outside the repo; without it both exit 3 naming the fix.

## Sources of truth
- Version: `src/wpforge/__init__.py` (`__version__`). Mirrors (pyproject, CHANGELOG top entry, STATE.md) are test-enforced.
- WE facts: `data/we-facts.json` (verified against WE 2.8.52). Gate thresholds: `data/oled-rules.json` (`thresholds` for
  the oled profile, `scene` for the scene profile).
- AI providers: `data/ai-providers.json` (top-level pip pins, `constraints` for every transitive package, SHA-256 pinned
  models, evaluated-but-not-integrated models with the reason).
- Recipes (element -> effect, values, mask advice): `data/recipes.json`. Script library: `data/scripts/*.js` (first line
  is the forge's metadata: property, options, cursor, property_defaults). Routing: `data/routes.json`. Templates: `templates/<id>/template.json` + `effect.frag`.
- Stock effect and particle catalogs are read from the installed engine (`assets.py`), never from a table.

## Where the logic lives
`we.py` discovery and `-control` calls - `project.py` file writers, profiles, runtime file list - `templates.py`
scaffold/check - `shader.py` annotations and lint - `assets.py` stock effect and preset catalogs - `tex.py` texture
writers - `texdecode.py` texture readers - `pkg.py` scene.pkg - `mask.py` shapes to masks and flow maps - `scene.py`
layers, effects, particles, scripts, text, sound, user properties, layout, lights, sprite cutting - `imaging.py` grid,
overlay and cut pictures -
`validate.py` structural checks - `capture.py` pop-out render, PrintWindow, C# pixel stats, contact sheet, motion map,
log attribution, GPU probe (`nvidia-smi`, machine-wide), helper timeout - `oled.py` metrics and both gates - `review.py` level and to-do list - `study.py` scene summaries -
`cli.py` core commands, `cli_scene.py` scene commands (JSON out, exit codes 0 ok / 1 fail / 2 usage / 3 environment) -
`core.py` exit codes, `CliError`, numeric argument types, lazy module loading, the one PowerShell runner - `aiprov.py`
optional AI venv (setup, status, hash-checked downloads, `tools/ai_runner.py` as a subprocess) - `verify.py` every check behind
`wpforge verify` and `doctor` - `docgen.py` the command reference. Modules load when a command needs them: keep new
imports inside the function or behind `core.lazy`.

## Boundaries
- WE install, `assets/`, Workshop content and other users' projects are read-only inputs.
- `capture` uses `-playInWindow` with a window title unique to the run: the desktop wallpaper is not touched and
  parallel captures do not mix. `apply` changes the desktop wallpaper and runs only when asked. Publishing to the
  Workshop is done by the user in the WE editor.
- Writes go to the target project only; overwriting a project with layers needs `--force` and keeps a backup in `.wpforge/`.
- Gates and `review` ask for evidence; they never forbid a method. Out-of-range values warn and are written.
- `capture` sends its window behind the others and returns the keyboard; it holds the machine `screen` lock while it
  renders when the lock tool is found (`WPFORGE_LOCK_TOOL`, else the AI bundle from `UABS_ROOT`, the machine map or
  `%LOCALAPPDATA%`) and runs without it otherwise (`doctor` shows `machine_lock`). A helper past its time budget is
  reported with its window closed by title.
- Only `<project>/.wpforge` is pruned (current + previous release, zip and backup; five captures), never
  `backup-textures`, never anything Git tracks.
- stdout is one JSON object, stderr is empty on success. A new failure path raises `CliError(message, code, fix=...)`.

## Evidence tiers (report each separately)
1. structural: `validate` / `template-check` / tests (`python -I tests/run_tests.py`) - all of it: `wpforge verify --quick`
2. compile + render: `capture` (WE compiles shaders and runs scripts; errors from `log.txt` fail the command)
3. gate: `oled` (true black, APL, motion, static bright area) or `scene` (rendered, alive) inside `capture` / `sweep`
4. parts present: `review` (masked motions, each mask's region measured against the capture, air, light, depth or
   interaction, picture edges, memory, cost)
5. not covered by the forge: whether it looks good (open `sheet.jpg`), cursor/click/audio reactions, long-run desktop
   behaviour, multi-monitor, performance over hours. Say so.

## Gate before calling a change done
`wpforge verify` (payload, version mirrors, command reference, recipes against the engine, templates, the test suite,
and a live render of every template; it ends with a `failures` list - empty means pass). For a template or shader change
also `wpforge sweep` of a scaffolded project; for a scene-authoring, recipe or script change a live capture of a project
that uses it. Look at the contact sheet.

Read `lesson-inbox/` first if it exists: defects and better ways other sessions found. Fold in what holds, then `lesson.py done <file>`.

## Agent contract (all forges)

- Every command accepts `--json` (JSON on stdout; errors are one JSON envelope on stdout, stderr stays empty, exit 2 = usage). `--version` exits 0.
- ``wpforge.cmd <cmd>`` — `capabilities` is brief by default (full dump behind its flag); `doctor` and `plan "<task>"` exist on every forge.
- MCP: opt-in MCP bridge `forge_mcp.py`: tools `plan` / `capabilities` / `doctor` / `run`, stdio, never auto-started.
- Conformance: this repo's `test_agent_contract.py` runs in its suite/CI.
