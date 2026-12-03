# Command reference

Generated from the live parser by `python tools/gen_docs.py`; do not edit by hand.

Every command prints one JSON object. Exit codes: `0` ok, `1` check failed, `2` usage, `3` environment (WE missing).

## `wpforge doctor`

Check forge health, WE discovery and capture tooling separately

## `wpforge capabilities`

List commands and options (generated from this parser)

## `wpforge plan`

Route a wallpaper request: steps, verified facts, what to avoid

| Argument | Required | Description |
|---|---|---|
| `task` | yes | the request in plain words |

## `wpforge facts`

Query verified Wallpaper Engine facts (with provenance)

| Argument | Required | Description |
|---|---|---|
| `query` | no | substring to filter by id or text |

## `wpforge templates`

List project templates

## `wpforge template-check`

Check templates: shader lint and property/material-key consistency

| Argument | Required | Description |
|---|---|---|
| `id` | no | template id (default: all) |

## `wpforge new`

Create a scene project from a template (in WE myprojects, or --into a folder)

| Argument | Required | Description |
|---|---|---|
| `name` | yes | project folder name (ignored with --into) |
| `--template` | no | template id (default oled-aurora) |
| `--title` | no | wallpaper title |
| `--width` | no | canvas width (default from template) |
| `--height` | no | canvas height |
| `--into` | no | existing or new folder to build in |
| `--force` | no | replace an existing scene with layers (backup kept in .wpforge) |

## `wpforge validate`

Structural validation (files, effects, bindings, shader lint, OLED scene settings)

| Argument | Required | Description |
|---|---|---|
| `project` | yes | project folder or name under myprojects |
| `--no-oled` | no | skip OLED scene rules |

## `wpforge lint`

Lint one fragment shader against WE's dialect

| Argument | Required | Description |
|---|---|---|
| `frag` | yes | .frag file |

## `wpforge capture`

Render in a WE pop-out window, grab PNG frames, run the OLED gate (desktop untouched)

| Argument | Required | Description |
|---|---|---|
| `project` | yes | project folder or name |
| `--frames` | no | frames to grab (default 4) |
| `--interval` | no | ms between frames (default 2000) |
| `--wait` | no | ms to wait for load (default 6000) |
| `--width` | no | window width (default 1920) |
| `--height` | no | window height (default 1080) |
| `--out` | no | output folder (default <project>/.wpforge/captures/<ts>) |
| `--preview` | no | write preview.jpg and set it in project.json |
| `--no-gate` | no | report OLED metrics without failing on them |
| `--keep-open` | no | leave the pop-out window open |

## `wpforge sweep`

Gate the whole animation cycle: temp copy with a shortened PERIOD, frames across one cycle

| Argument | Required | Description |
|---|---|---|
| `project` | yes | project folder or name |
| `--period` | no | compressed cycle length in seconds (default 40) |
| `--frames` | no | frames across the cycle (default 16) |
| `--wait` | no | ms to wait for load (default 6000) |
| `--width` | no | window width (default 1920) |
| `--height` | no | window height (default 1080) |
| `--out` | no | output folder (default <project>/.wpforge/captures/sweep-<ts>) |
| `--no-gate` | no | report without failing |
| `--keep-open` | no | leave the pop-out window open |

## `wpforge oled-check`

Re-run the OLED gate on a saved capture.json

| Argument | Required | Description |
|---|---|---|
| `capture_json` | yes | path to capture.json |

## `wpforge apply`

Set the project as the desktop wallpaper (explicit; changes the user's wallpaper)

| Argument | Required | Description |
|---|---|---|
| `project` | yes | project folder or name |
| `--monitor` | no | monitor index (default 0) |

## `wpforge bump`

Validate, snapshot runtime files as last known good, set VERSION, prepend CHANGELOG.txt

| Argument | Required | Description |
|---|---|---|
| `project` | yes | project folder or name |
| `new_version` | yes | x.y.z |
| `--note` | no | changelog line |

## `wpforge tex`

Write a .tex texture from a PNG or an mp4 (video texture), or read a .tex header

| Argument | Required | Description |
|---|---|---|
| `action` | yes | image: PNG -> .tex; video: mp4 -> .tex; info: read a .tex |
| `src` | yes | input PNG, mp4 or .tex |
| `out` | no | output .tex (image, video) |
| `--size` | no | video size WxH when ffprobe is not installed |

## `wpforge package`

Zip runtime files only (no docs, state, cache, backups); reproducible bytes

| Argument | Required | Description |
|---|---|---|
| `project` | yes | project folder or name |
| `--out` | no | output folder (default <project>/.wpforge/dist) |
