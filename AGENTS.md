# Wallpaper Forge - agent runbook

Command-line forge for Wallpaper Engine wallpapers: turn a still picture into a living scene (masked stock effects,
particles, light, depth), add interaction with SceneScript, scaffold procedural shader scenes, study existing scenes,
render real frames in a WE pop-out window, gate and review the result, bump and package.
Python standard library only. The checkout is the install (`wpforge.cmd`).

## Start
1. `wpforge doctor` - forge health, WE discovery and capture tooling, reported apart; `warnings` names an installed
   skill copy that differs from this checkout and a setting that points at a missing path.
2. `wpforge plan "<request>"` - route, steps, recipes the request names, facts, pitfalls; `other_routes` gives the command
   that opens each of the others (`--route <id>`).
3. `docs/PLAYBOOK.md` - the craft: what strong scenes are made of and how to build each part. Read it once.
4. `wpforge capabilities` - one line per command; `capabilities <command>` - its options and an example; `--full` every
   option. `wpforge facts` - an index of verified WE facts; `facts <id or word>` - those facts with provenance.

The working loops (picture, interaction, shader, study) are in `skills/wallpaper-forge/SKILL.md`.

## Contract
- stdout is one JSON object (indented at a terminal, compact in a pipe); stderr is empty. `--json` is accepted everywhere.
- Exit codes: 0 ok, 1 check failed, 2 usage, 3 environment (WE or a provider missing).
- A usage error is one JSON envelope with `error`, `fix` and `next` (the command to run next), exit 2.
- `--help` and `--version` print and leave. No command prompts.
- New failure paths raise `CliError(message, code, fix=...)`. Listings stay under 8 KB by default (tested).
- MCP: opt-in `forge_mcp.py` (plan / capabilities / doctor / run, stdio), never auto-started.

## Sources of truth
- Version: `src/wpforge/__init__.py`; the mirrors (pyproject, top CHANGELOG entry, STATE.md) are test-enforced.
- `data/we-facts.json` WE facts with provenance; `data/recipes.json` recipes, techniques and the words that name them;
  `data/routes.json` routing; `data/oled-rules.json` gate thresholds; `data/ai-providers.json` AI pins;
  `data/scripts/*.js` scripts (first line is the forge's metadata); `templates/<id>/`. The stock effect and particle
  catalogs come from the installed engine (`assets.py`), never from a table.
- Code: `src/wpforge/`, one module per job, each with a docstring; commands in `cli.py` and `cli_scene.py`. Keep new
  imports inside the function or behind `core.lazy`.

## Boundaries
- WE install, `assets/`, Workshop content and other users' projects are read-only inputs.
- `capture` renders in its own pop-out window, hands the keyboard back and holds the machine `screen` lock when the lock
  tool is found. `apply` changes the desktop wallpaper and runs only when asked. Workshop publishing is the user's action.
- Writes go to the target project only; overwriting a project with layers needs `--force` and keeps a backup. Only
  `<project>/.wpforge` is pruned, never `backup-textures`, never anything Git tracks.
- Gates and `review` ask for evidence; they never forbid a method. Out-of-range values warn and are written.

## Evidence tiers (report each separately)
1. structural: `validate` / `template-check`
2. compile + render: `capture` (WE compiles shaders and runs scripts; errors from `log.txt` fail the command)
3. gate: `oled` or `scene` profile inside `capture` / `sweep`
4. parts present: `review`
5. not covered: whether it looks good (open `sheet.jpg`), cursor/click/audio reactions, hours on the desktop,
   multi-monitor. Say so.

## Before calling a forge change done
`python -I tests/run_tests.py`, `wpforge verify --quick` (payload, versions, command reference, recipes against the
engine; no tests) and `python -I tools/gen_docs.py --check`. For a template, capture or recipe change also the full
`wpforge verify` (adds a live render of every template) and a look at the sheet. Release: `docs/RELEASE.md`.

## Learning loop
Read `lesson-inbox/` before working and take each lesson on its merits: reproduce a defect with a test and fix it, apply
anything else that holds, close it with `lesson.py done <file> --into <where>` (or `--into "rejected: <reason>"`).
Anything learned about another owner's tool, forge or skill goes to that owner through the bundle's
`lesson.py drop <owner>`; a defect is one case, not the scope.
