# Wallpaper Forge - agent runbook

Command-line forge for Wallpaper Engine wallpapers: turn a still picture into a living scene (masked stock effects,
particles, light, depth), add interaction with SceneScript, scaffold procedural shader scenes, study existing scenes,
render real frames in a WE pop-out window, gate and review the result, bump and package.
Python standard library only. The checkout is the install (`wpforge.cmd`).

## Start
1. `wpforge doctor` - forge health, WE discovery and capture tooling, reported apart; `warnings` names an installed
   skill copy that differs from this checkout (by content hash) and a setting that points at a missing path.
2. `wpforge plan "<request>"` - route, steps, verified facts, what to avoid, and the path of the playbook.
3. `docs/PLAYBOOK.md` - the craft: what strong scenes are made of and how to build each part. Read it once.
4. `wpforge capabilities` - one line per command; `capabilities <command>` - its options and an example; `--full`
   every option. `wpforge facts` - an index of verified WE facts; `facts <id or word>` - those facts with provenance.

## The loops
- **Picture -> living scene**: `new <name> --image <file>` -> `grid` (look) -> per element: `recipes`, `mask` (look at
  the overlay), `add-effect ... --mask` -> `add-particles` -> `capture --preview` (look at `sheet.jpg`, `motion.jpg`) ->
  `review` -> repeat until `showpiece` and it looks right -> `sweep` -> `bump` -> `package`.
- **Interaction**: `recipes` (interactions) -> `add-light` / `cut` / `add-image` -> `add-script` -> `add-text` ->
  `add-property --bind` -> `capture` (runs every script; a thrown error fails it).
- **Procedural shader**: `new <name> --template <id>` -> edit `shaders/effects/<effect>.frag` -> `validate` ->
  `capture --preview` -> `sweep` -> `bump` -> `package`.
- **Study / edit**: `study <pkg | folder | workshop id>`; for an own project `layers`, `review`, then the commands above.
- **Optional AI providers**: `ai status` -> (once) `ai setup` -> `segment <project> <mask>` and `depth <project>`. They
  run in an isolated venv outside the repo; without it both exit 3 naming the fix.

## Contract
- stdout is one JSON object (indented at a terminal, compact in a pipe); stderr is empty. `--json` is accepted everywhere.
- Exit codes: 0 ok, 1 check failed, 2 usage, 3 environment (WE or a provider missing).
- A usage error is one JSON envelope on stdout with `error`, `fix` and `next` (the command to run next), exit 2.
- `--help` and `--version` print and leave: no action, no window, no prompt. No command prompts.
- New failure paths raise `CliError(message, code, fix=...)`. Listings stay under 8 KB by default (tested).
- MCP: opt-in `forge_mcp.py` (tools plan / capabilities / doctor / run, stdio), never auto-started;
  `tests/test_agent_contract.py` checks it.

## Sources of truth
- Version: `src/wpforge/__init__.py`. Mirrors (pyproject, top CHANGELOG entry, STATE.md) are test-enforced.
- WE facts: `data/we-facts.json` (verified against WE 2.8.52; `verify` re-checks every recipe against the installed
  engine). Gate thresholds: `data/oled-rules.json`. AI pins: `data/ai-providers.json`.
- Recipes and techniques: `data/recipes.json`. Scripts: `data/scripts/*.js` (first line is the forge's metadata).
  Routing: `data/routes.json`. Templates: `templates/<id>/`. Stock effect and particle catalogs come from the installed
  engine (`assets.py`), never from a table.

## Where the logic lives
`cli.py` core commands, `cli_scene.py` scene commands, `core.py` exit codes / `CliError` / lazy loading / the
PowerShell runner, `we.py` discovery, `project.py` writers, `templates.py`, `shader.py`, `assets.py`, `tex.py` /
`texdecode.py` textures, `pkg.py`, `mask.py`, `scene.py` layers / effects / scripts / user properties, `imaging.py`,
`validate.py`, `capture.py` pop-out render and C# pixel stats, `oled.py` metrics and gates, `review.py`, `study.py`,
`aiprov.py`, `verify.py` (`verify` and `doctor` checks), `docgen.py`. Keep new imports inside the function or behind
`core.lazy`.

## Boundaries
- WE install, `assets/`, Workshop content and other users' projects are read-only inputs.
- `capture` uses `-playInWindow` with a window title unique to the run: the desktop wallpaper is not touched. It sends
  its window behind the others, returns the keyboard, holds the machine `screen` lock when the lock tool is found, and
  grabs once more (never twice) when the frames come back blank, or frozen on a project that should move (`retried`).
  `apply` changes the desktop wallpaper and runs only when asked. Workshop publishing is the user's action.
- Writes go to the target project only; overwriting a project with layers needs `--force` and keeps a backup.
- Gates and `review` ask for evidence; they never forbid a method. Out-of-range values warn and are written.
- Only `<project>/.wpforge` is pruned, never `backup-textures`, never anything Git tracks.

## Evidence tiers (report each separately)
1. structural: `validate` / `template-check`; for the forge `wpforge verify --quick` (payload, versions, command
   reference, recipes against the engine, templates) AND `python -I tests/run_tests.py` (quick mode skips the tests)
2. compile + render: `capture` (WE compiles shaders and runs scripts; errors from `log.txt` fail the command)
3. gate: `oled` or `scene` profile inside `capture` / `sweep`
4. parts present: `review` (moving regions, each mask measured against the capture, air, light, depth or interaction)
5. not covered: whether it looks good (open `sheet.jpg`), cursor/click/audio reactions, hours on the desktop,
   multi-monitor. Say so.

## Gate before calling a change done
`wpforge verify` (everything above plus the test suite and a live render of every template; it ends with a `failures`
list - empty means pass). For a template, capture or recipe change also a live `capture` / `sweep` of a project that
uses it; look at the sheet. Release steps: `docs/RELEASE.md`.

## Learning loop
Read `lesson-inbox/` before working and take each lesson on its merits: reproduce a defect with a test and fix it,
apply anything else that holds, close it with `lesson.py done <file> --into <where>` (or
`--into "rejected: <reason>"`). Anything learned about another owner's tool, forge or skill that the next agent should
not have to rediscover goes to that owner through the bundle's `lesson.py drop <owner>`; a defect is one case, not the
scope.
