# Wallpaper Forge - agent runbook

Command-line forge for Wallpaper Engine **scene** wallpapers: scaffold from templates, lint shaders against WE's dialect,
validate projects, render real frames in a WE pop-out window, gate the result for OLED, bump and package.
Python standard library only. The checkout is the install (`wpforge.cmd`).

## Start
1. `wpforge doctor` - forge health, WE discovery and capture tooling, reported separately (exit 0 / 1 / 3).
2. `wpforge plan "<request>"` - route, steps, verified facts, what to avoid.
3. `wpforge capabilities` - commands and options, generated from the parser.
4. `wpforge facts [query]` - verified WE file-format and engine facts with provenance.

## The loop for a new wallpaper
`wpforge new <name> --template <id>` (or `--into <folder>`) -> edit `shaders/effects/<effect>.frag` ->
`wpforge validate <project>` -> `wpforge capture <project> --preview` (real render + OLED gate) ->
`wpforge sweep <project>` (gate across the whole animation cycle; a capture only sees seconds of it) -> look at frames ->
`wpforge bump <project> x.y.z --note ...` -> `wpforge package <project>`.

## Sources of truth
- Version: `src/wpforge/__init__.py` (`__version__`). Mirrors (pyproject, CHANGELOG top entry, STATE.md) are test-enforced.
- WE facts: `data/we-facts.json` (verified against WE 2.8.52). OLED thresholds and rules: `data/oled-rules.json`.
- Routing: `data/routes.json`. Templates: `templates/<id>/template.json` + `effect.frag`.
- Shader dialect rules (forbidden GLSL-isms, HLSL keywords): `src/wpforge/shader.py`.

## Where the logic lives
`we.py` discovery and `-control` calls - `project.py` file writers - `templates.py` scaffold/check - `shader.py`
annotations and lint - `validate.py` structural checks - `capture.py` pop-out render + PrintWindow + C# pixel stats -
`oled.py` metrics and gate - `cli.py` commands (JSON out, exit codes 0 ok / 1 fail / 2 usage / 3 environment).

## Boundaries
- WE install, `assets/`, Workshop content and other users' projects are read-only inputs.
- `capture` uses `-playInWindow`: the desktop wallpaper is not touched. `apply` changes the desktop wallpaper and runs only
  when asked. Publishing to the Workshop is done by the user in the WE editor.
- Writes go to the target project only; overwriting a project with layers needs `--force` and keeps a backup in `.wpforge/`.

## Evidence tiers (report each separately)
1. structural: `validate` / `template-check` / tests (`python tests/run_tests.py`)
2. compile + render: `capture` (WE compiles the shader; errors from `log.txt` fail the command)
3. OLED: the gate inside `capture` (true black, APL, motion, static bright area)
4. not covered by the forge: long-run desktop behaviour, multi-monitor, performance over hours. Say so.

## Gate before calling a change done
`python tests/run_tests.py` and `wpforge template-check`; for a template or shader change also a live
`wpforge capture` and `wpforge sweep` of a scaffolded project, and look at a contact sheet of the sweep frames.

Read `FIELD-REPORTS.md` first if it exists: entries are defects other sessions hit.
