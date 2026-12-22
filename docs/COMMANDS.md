# Command reference

Generated from the live parser by `python tools/gen_docs.py`; do not edit by hand.

Every command prints one JSON object on stdout; stderr stays empty. Exit codes: `0` ok, `1` check failed, `2` usage, `3` environment (WE missing).
A usage error is JSON too (exit 2, stderr empty): `error`, `fix`, `next` (the command to run next), the command's `usage` and a working `example`.

## `wpforge doctor`

Check forge health, WE discovery and capture tooling separately

Example: `wpforge doctor`

## `wpforge capabilities`

List commands and options (generated from this parser)

Example: `wpforge capabilities capture`

| Argument | Required | Description |
|---|---|---|
| `name` | no | one command: its options and an example |
| `--full` | no | every command with all its options (large; the default is one line per command) |
| `--brief` | no | one line per command: the default, accepted for older callers |
| `--examples` | no | add one working call per command (off by default: listings carry syntax, not worked examples) |

## `wpforge verify`

Run every check and end with a `failures` list: the forge itself, or one project

Example: `wpforge verify --quick`

| Argument | Required | Description |
|---|---|---|
| `project` | no | project folder or name (default: verify the forge itself) |
| `--quick` | no | offline checks only, about a second: no test suite, no rendering |
| `--sweep` | no | also gate the whole animation cycle (adds about a minute per scene) |

## `wpforge plan`

Route a wallpaper request: steps, verified facts, what to avoid

Example: `wpforge plan "make my picture of a lake at dusk come alive"`

| Argument | Required | Description |
|---|---|---|
| `task` | yes | the request in plain words |
| `--route` | no | print this route's steps instead of the best match (plan names them in other_routes) |

## `wpforge facts`

Query verified Wallpaper Engine facts (with provenance)

Example: `wpforge facts scenescript`

| Argument | Required | Description |
|---|---|---|
| `query` | no | substring to filter by id or text (without it: an index of ids and short lines) |
| `--all` | no | every fact in full (large) |

## `wpforge templates`

List project templates

Example: `wpforge templates`

## `wpforge template-check`

Check templates: shader lint and property/material-key consistency

Example: `wpforge template-check oled-aurora`

| Argument | Required | Description |
|---|---|---|
| `id` | no | template id (default: all) |

## `wpforge new`

Create a scene project from a template (in WE myprojects, or --into a folder)

Example: `wpforge new lake_dusk --image lake.png`

| Argument | Required | Description |
|---|---|---|
| `name` | yes | project folder name (ignored with --into) |
| `--template` | no | template id (default oled-aurora) |
| `--title` | no | wallpaper title |
| `--width` | no | canvas width (default from template) |
| `--height` | no | canvas height |
| `--into` | no | existing or new folder to build in |
| `--force` | no | replace an existing scene with layers (backup kept in .wpforge) |
| `--image` | no | start from a still picture (PNG/JPEG) instead of a template: it becomes the first layer |
| `--fit` | no | with --image: how the picture fills the canvas |
| `--layer-name` | no | with --image: name of the picture layer (default picture) |
| `--profile` | no | gate profile: oled (true black) or scene (a picture that lives); default oled, scene with --image |

## `wpforge validate`

Structural validation (files, effects, bindings, shader lint, OLED scene settings)

Example: `wpforge validate lake_dusk`

| Argument | Required | Description |
|---|---|---|
| `project` | yes | project folder or name under myprojects |
| `--no-oled` | no | skip OLED scene rules |
| `--profile` | no | override the project's gate profile |

## `wpforge lint`

Lint one fragment shader against WE's dialect

Example: `wpforge lint lake_dusk/shaders/effects/glow.frag`

| Argument | Required | Description |
|---|---|---|
| `frag` | yes | .frag file |

## `wpforge capture`

Render in a WE pop-out window, grab PNG frames, run the OLED gate (desktop untouched)

Example: `wpforge capture lake_dusk --preview`

| Argument | Required | Description |
|---|---|---|
| `project` | yes | project folder or name |
| `--frames` | no | frames to grab (default 4) |
| `--interval` | no | ms between frames (default 2000) |
| `--wait` | no | ms to wait for load (default 6000) |
| `--width` | no | window width (default: the canvas's shape inside 1920x1080) |
| `--height` | no | window height |
| `--out` | no | output folder (default <project>/.wpforge/captures/<ts>) |
| `--preview` | no | write preview.jpg and set it in project.json |
| `--no-gate` | no | report OLED metrics without failing on them |
| `--keep-open` | no | leave the pop-out window open |
| `--title` | no | pop-out window title (default: unique per run, so parallel captures never mix) |
| `--profile` | no | override the project's gate profile |
| `--still-camera` | no | render a copy with camera shake and parallax off, so motion.jpg shows which regions move |

## `wpforge sweep`

Gate the whole animation cycle: temp copy with a shortened PERIOD, frames across one cycle

Example: `wpforge sweep lake_dusk --frames 16`

| Argument | Required | Description |
|---|---|---|
| `project` | yes | project folder or name |
| `--period` | no | compressed cycle length in seconds (default 40) |
| `--frames` | no | frames across the cycle (default 16) |
| `--wait` | no | ms to wait for load (default 6000) |
| `--width` | no | window width (default: the canvas's shape inside 1920x1080) |
| `--height` | no | window height |
| `--out` | no | output folder (default <project>/.wpforge/captures/sweep-<ts>) |
| `--no-gate` | no | report without failing |
| `--keep-open` | no | leave the pop-out window open |
| `--title` | no | pop-out window title (default: unique per run) |
| `--profile` | no | override the project's gate profile |

## `wpforge oled-check`

Re-run the gate on a saved capture.json

Example: `wpforge oled-check lake_dusk/.wpforge/captures/20260101-120000/capture.json`

| Argument | Required | Description |
|---|---|---|
| `capture_json` | yes | path to capture.json |
| `--profile` | no | gate profile (default: the one the capture used) |

## `wpforge apply`

Set the project as the desktop wallpaper (explicit; changes the user's wallpaper)

Example: `wpforge apply lake_dusk --monitor 0`

| Argument | Required | Description |
|---|---|---|
| `project` | yes | project folder or name |
| `--monitor` | no | monitor index (default 0) |

## `wpforge bump`

Validate, snapshot runtime files as last known good, set VERSION, prepend CHANGELOG.txt

Example: `wpforge bump lake_dusk 1.1.0 --note "slower water"`

| Argument | Required | Description |
|---|---|---|
| `project` | yes | project folder or name |
| `new_version` | yes | x.y.z |
| `--note` | no | changelog line |

## `wpforge tex`

Write a .tex texture from a PNG or an mp4 (video texture), or read a .tex header

Example: `wpforge tex image noise.png materials/noise.tex --repeat`

| Argument | Required | Description |
|---|---|---|
| `action` | yes | image: PNG -> .tex; video: mp4 -> .tex; info: read a .tex |
| `src` | yes | input PNG, mp4 or .tex |
| `out` | no | output .tex (image, video) |
| `--size` | no | video size WxH when ffprobe is not installed |
| `--raw` | no | image: store uncompressed RGBA (PNG only) instead of embedding the file |
| `--repeat` | no | image: tile the texture instead of clamping at its edges (noise, patterns) |

## `wpforge ai`

Manage the optional AI providers (depth + segmentation): status, or the one-time setup (isolated venv, hash-checked models)

Example: `wpforge ai status`

| Argument | Required | Description |
|---|---|---|
| `action` | yes | status: what is installed; setup: create the venv and download the pinned models |
| `--probe` | no | status: also import-check the provider venv (runs its interpreter) |

## `wpforge depth`

Generate a monocular depth map for a project layer or an image file (Depth-Anything-V2-Small ONNX; near = bright)

Example: `wpforge depth lake_dusk`

| Argument | Required | Description |
|---|---|---|
| `target` | yes | project folder or name, or an image file |
| `--layer` | no | image layer to take the picture from (default: the first) |
| `--name` | no | texture name written under materials/ in a project (default depth) |
| `--out` | no | output PNG (default: <project>/.wpforge/<name>.png, or <image-stem>_depth.png beside the file) |
| `--invert` | no | invert the map (far = bright) for effects that read it the other way |

## `wpforge segment`

Segment the salient foreground into a matte (rembg ISNet): a mask texture in a project, or a PNG for mask --image

Example: `wpforge segment lake_dusk fg`

| Argument | Required | Description |
|---|---|---|
| `target` | yes | project folder or name, or an image file |
| `name` | no | mask name in a project (required there; not used for a file) |
| `--layer` | no | image layer to take the picture from (default: the first) |
| `--model` | no | general: photos; anime: illustration (default general) |
| `--out` | no | output PNG (default: <project>/.wpforge/<name>-matte.png, or <image-stem>_matte.png beside the file) |
| `--invert` | no | invert the matte (background = white) |

## `wpforge package`

Zip runtime files only (no docs, state, cache, backups); reproducible bytes

Example: `wpforge package lake_dusk --exclude "art/*"`

| Argument | Required | Description |
|---|---|---|
| `project` | yes | project folder or name |
| `--out` | no | output folder (default <project>/.wpforge/dist) |
| `--exclude` | no | leave files out (e.g. art/*, *.psd); repeatable; wpforge.json "exclude" does the same for good |

## `wpforge effects`

List the stock effects of the installed Wallpaper Engine, or one effect's values, mask and textures

Example: `wpforge effects waterwaves`

| Argument | Required | Description |
|---|---|---|
| `name` | no | effect name, e.g. waterwaves |
| `--full` | no | every effect with its value names, passes and textures (large; default: name, group, cost, mask) |

## `wpforge particles`

List the stock particle presets, or one preset's numbers

Example: `wpforge particles fog1`

| Argument | Required | Description |
|---|---|---|
| `name` | no | preset id, e.g. fog1 |

## `wpforge recipes`

Tuned recipes: which effect or preset brings which part of a picture to life, with values

Example: `wpforge recipes hair-sway`

| Argument | Required | Description |
|---|---|---|
| `id` | no | recipe id, e.g. hair-sway |

## `wpforge layers`

List a scene's layers with their effects (back to front)

Example: `wpforge layers lake_dusk`

| Argument | Required | Description |
|---|---|---|
| `project` | yes | project folder or name |

## `wpforge add-image`

Import a PNG or JPEG as an image layer (on top of the existing layers)

Example: `wpforge add-image lake_dusk moon.png --name moon --x 1500 --y 240 --blend add`

| Argument | Required | Description |
|---|---|---|
| `project` | yes | project folder or name |
| `image` | yes | PNG or JPEG file |
| `--name` | no | layer name (default: the file name) |
| `--fit` | no | size when no --scale is given (default cover) |
| `--x` | no | centre x in canvas pixels from the left (default: centre) |
| `--y` | no | centre y in canvas pixels from the top (default: centre) |
| `--scale` | no | scale factor (overrides --fit) |
| `--alpha` | no | opacity 0..1 |
| `--blend` | no | add = light layers (glows, rays) on top |
| `--parallax` | no | parallax depth (0 = fixed; larger moves more with the mouse) |

## `wpforge add-effect`

Add a stock effect (or a recipe) to a layer, limited by a mask

Example: `wpforge add-effect lake_dusk picture water-ripple --mask masks/water`

| Argument | Required | Description |
|---|---|---|
| `project` | yes | project folder or name |
| `layer` | yes | layer name or id (see `wpforge layers`) |
| `effect` | yes | stock effect name (see `wpforge effects`) or recipe id (see `wpforge recipes`) |
| `--mask` | no | mask texture, e.g. masks/hair (from `wpforge mask`) |
| `--set` | no | effect value; repeatable (vectors: "0.1 0.1") |
| `--texture` | no | other texture by kind or slot, e.g. flowmask=masks/drift, depth=depth |
| `--flow` | no | for effects that push along a flow map (shake, waterflow): direction in degrees (0 right, 90 up); the flow map is made from --mask |
| `--combo` | no | shader switch; repeatable |

## `wpforge add-particles`

Add a stock particle preset (or a recipe) at a position

Example: `wpforge add-particles lake_dusk fireflies --x 960 --y 700`

| Argument | Required | Description |
|---|---|---|
| `project` | yes | project folder or name |
| `preset` | yes | preset id (see `wpforge particles`) or recipe id (see `wpforge recipes`) |
| `--x` | no | x in canvas pixels from the left (default: centre) |
| `--y` | no | y in canvas pixels from the top (default: centre) |
| `--scale` | no | size of the whole system (default 1, or the recipe's) |
| `--set` | no | override: count, rate, size, speed, lifetime, alpha (multipliers), color |
| `--name` | no | layer name |
| `--angle` | no | rotation in degrees |
| `--parallax` | no | parallax depth |

## `wpforge scripts`

SceneScript library: ready scripts for motion, cursor and click reactions, music, clock and small games

Example: `wpforge scripts cursor-follow`

| Argument | Required | Description |
|---|---|---|
| `id` | no | script id, e.g. cursor-follow (prints options and source) |

## `wpforge add-script`

Bind a script to a layer property or an effect value (library id or your own .js)

Example: `wpforge add-script lake_dusk moon origin bob`

| Argument | Required | Description |
|---|---|---|
| `project` | yes | project folder or name |
| `layer` | yes | layer name or id |
| `property` | yes | origin, scale, angles, alpha, visible, color, text; a particle override (rate, count, ...); or an effect value with --effect |
| `script` | yes | library id (see `wpforge scripts`) or a .js file |
| `--set` | no | script option; repeatable |
| `--effect` | no | effect id: bind to that effect's value instead of a layer property |

## `wpforge add-text`

Add a text layer (titles, clock, date, score)

Example: `wpforge add-text lake_dusk "12:34" --x 960 --y 120 --size 48`

| Argument | Required | Description |
|---|---|---|
| `project` | yes | project folder or name |
| `text` | yes | the text (\n for a new line); a text script replaces it at run time |
| `--x` | no | centre x in canvas pixels from the left (default: centre) |
| `--y` | no | centre y in canvas pixels from the top (default: centre) |
| `--size` | no | point size (default 32) |
| `--font` | no | systemfont_<name>, a bundled font name, or a .ttf/.otf file |
| `--color` | no | "r g b" 0..1 (default white) |
| `--alpha` | no | opacity 0..1 |
| `--align` | no | horizontal alignment |
| `--name` | no | layer name |
| `--parallax` | no | parallax depth |

## `wpforge add-sound`

Add a sound layer (ambience or music loop, or random one-shots)

Example: `wpforge add-sound lake_dusk crickets.ogg --volume 0.3`

| Argument | Required | Description |
|---|---|---|
| `project` | yes | project folder or name |
| `sound` | yes | mp3, ogg, wav, flac or m4a file (copied into the project) |
| `--volume` | no | 0..1 (default 0.5) |
| `--mode` | no | playback mode (default loop) |
| `--name` | no | layer name |

## `wpforge add-property`

Add a user setting (checkbox, slider, colour, list, text) and tie it to layers, effects or script options

Example: `wpforge add-property lake_dusk show_clock --label "Clock" --bind text.visible`

| Argument | Required | Description |
|---|---|---|
| `project` | yes | project folder or name |
| `key` | yes | property key: lower-case letters, digits, _ |
| `--type` | no | default bool (a checkbox) |
| `--label` | no | text shown in Wallpaper Engine |
| `--value` | no | start value |
| `--min` | no | slider minimum |
| `--max` | no | slider maximum |
| `--step` | no | slider step |
| `--option` | no | combo entry; repeatable |
| `--bind` | no | <layer>.<property> | <layer>.effect<id>[.<value>] | <layer>.script.<property>.<option> | <layer>.effect<id>.<value>.<option> (a script option on an effect value) | <layer>.particle.<override>; repeatable |

## `wpforge mask`

Make an effect mask from shapes (0..1 coordinates of the layer image) or from a PNG; writes an overlay to look at

Example: `wpforge mask lake_dusk water --shapes @water.json`

| Argument | Required | Description |
|---|---|---|
| `project` | yes | project folder or name |
| `name` | yes | mask name, e.g. hair |
| `--shapes` | no | JSON list of shapes (ellipse, rect, polygon, gradient) or @file.json |
| `--image` | no | a PNG whose red channel is the mask (from a segmentation or paint tool) |
| `--layer` | no | layer the mask is for (default: the first image layer) |
| `--size` | no | long side of the mask in pixels (default 512; masks are soft) |
| `--flow` | no | make a flow map instead: direction in degrees (0 right, 90 up) for waterflow, shake, fire |

## `wpforge grid`

Draw a labelled 0..1 coordinate grid over an image so regions can be written down as mask shapes

Example: `wpforge grid lake_dusk`

| Argument | Required | Description |
|---|---|---|
| `image` | yes | image file, or a project (then --layer picks the layer) |
| `--layer` | no | layer name when the first argument is a project |
| `--out` | no | output JPEG (default: temp folder) |
| `--step` | no | grid spacing (default 0.1) |

## `wpforge set-layer`

Move, scale, fade, rename or reorder a layer

Example: `wpforge set-layer lake_dusk picture --scale-by 1.04`

| Argument | Required | Description |
|---|---|---|
| `project` | yes | project folder or name |
| `layer` | yes | layer name or id |
| `--x` | no | centre x in canvas pixels from the left |
| `--y` | no | centre y in canvas pixels from the top |
| `--scale` | no | new scale factor |
| `--scale-by` | no | multiply the current scale (1.04 = 4%% overscan so parallax and camera shake never show the edge) |
| `--alpha` | no | opacity 0..1 |
| `--parallax` | no | parallax depth (0 fixed; background 0.3, subject 0.6, foreground 1) |
| `--visible` | no | true or false |
| `--angle` | no | rotation in degrees, counter-clockwise (stored as radians) |
| `--name` | no | new layer name |
| `--order` | no | draw order: top = in front of everything |

## `wpforge add-light`

Add a generated soft glow layer (lamp halo, sun patch, cursor light); needs no art

Example: `wpforge add-light lake_dusk --name glow --x 1500 --y 240 --size 700`

| Argument | Required | Description |
|---|---|---|
| `project` | yes | project folder or name |
| `--x` | no | centre x in canvas pixels from the left (default: centre) |
| `--y` | no | centre y in canvas pixels from the top (default: centre) |
| `--size` | no | diameter in canvas pixels (default 600) |
| `--color` | no | "r g b" 0..1 (default warm white) |
| `--alpha` | no | strength 0..1 (default 0.4) |
| `--name` | no | layer name (default light) |
| `--parallax` | no | parallax depth |

## `wpforge cut`

Lift an object out of a picture layer onto its own layer, in place, so it can move or be clicked

Example: `wpforge cut lake_dusk boat --shapes @boat.json --fill`

| Argument | Required | Description |
|---|---|---|
| `project` | yes | project folder or name |
| `name` | yes | name of the new layer, e.g. crab |
| `--shapes` | no | outline of the object: JSON list of shapes (0..1 coordinates) or @file.json |
| `--box` | no | or a plain rectangle: x0,y0,x1,y1 in 0..1 coordinates |
| `--layer` | no | layer to cut from (default: the first image layer) |
| `--fill` | no | patch the hole in the picture from its surroundings (plain backgrounds; original texture backed up) |

## `wpforge remove`

Remove a layer, or one effect of a layer

Example: `wpforge remove lake_dusk picture --effect 12`

| Argument | Required | Description |
|---|---|---|
| `project` | yes | project folder or name |
| `layer` | yes | layer name or id |
| `--effect` | no | effect id to remove (see `wpforge layers`) |

## `wpforge scene-set`

Set scene options: bloom, hdr, cameraparallax, camerashake and their amounts

Example: `wpforge scene-set lake_dusk bloom=true bloomstrength=1.2`

| Argument | Required | Description |
|---|---|---|
| `project` | yes | project folder or name |
| `values` | yes | e.g. bloom=true bloomstrength=1.2 cameraparallax=true |

## `wpforge unpack`

Extract a scene.pkg

Example: `wpforge unpack scene.pkg unpacked`

| Argument | Required | Description |
|---|---|---|
| `pkg` | yes | scene.pkg |
| `out` | yes | output folder |

## `wpforge study`

Take a scene apart to learn from it: layers, effects with values and masks, particles, scripts, textures

Example: `wpforge study 1234567890 --textures`

| Argument | Required | Description |
|---|---|---|
| `source` | yes | scene.pkg, project folder, or the Workshop id of a subscribed wallpaper |
| `--out` | no | where to unpack (default: temp folder) |
| `--textures` | no | also decode every texture to PNG/JPEG to look at |
| `--full` | no | print every layer, effect and script instead of the short recipe |

## `wpforge review`

Judge a scene against what strong Workshop scenes are made of; returns a level and a to-do list

Example: `wpforge review lake_dusk`

| Argument | Required | Description |
|---|---|---|
| `project` | yes | project folder or name |
