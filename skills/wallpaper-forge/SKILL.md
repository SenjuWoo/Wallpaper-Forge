---
name: wallpaper-forge
description: Make, improve, check, preview and package Wallpaper Engine wallpapers with the wpforge CLI - turn a still picture into a living scene (masked hair, cloth, water and foliage motion, particles, light, parallax), interactive wallpapers (cursor, clicks, clock, music, small games via SceneScript), procedural shader and OLED true-black wallpapers, study or edit existing scenes and scene.pkg files, user properties, previews, Workshop-ready packages. Use for any Wallpaper Engine wallpaper request.
---

# Wallpaper Forge

`wpforge` builds Wallpaper Engine scenes and proves them with real engine frames. Every command prints JSON; exit 0 ok,
1 check failed, 2 usage, 3 environment. The JSON usually carries a `next` line: follow it. An error carries `fix` or a
working `example`: use it instead of guessing.

## Start every task
1. `wpforge doctor` - forge, WE install and capture tooling.
2. `wpforge plan "<the request in the user's words>"` - picks the route and prints its steps, facts and pitfalls. It also
   prints the path of the playbook: **read `docs/PLAYBOOK.md` once** before your first image or interactive scene.
   When it prints `confirm_once`, show those directions to the user ONE time (skip it when the request already
   answers them), then build to the end. `motion_rubric` is how every motion is judged: check each line.
3. Never write a WE file by hand before `wpforge facts <topic>` (e.g. `facts scenescript`, `facts mask`, `facts tex`).
4. Optional AI providers: `wpforge ai status` (doctor reports them too). If ready, prefer them for the two jobs they
   do: `wpforge segment <project> <name>` mattes the main subject into `masks/<name>` (look at the PNG; near-empty
   coverage means fall back to shapes) and `wpforge depth <project>` writes `materials/depth.tex` for
   `add-effect ... depthparallax --texture depth=depth` (near = bright). If not ready, `wpforge ai setup` installs
   them once (isolated venv, hash-checked models); nothing else needs them.

## Route A: a still picture -> a living scene
The quality bar: several small, separate motions, each limited to one region by a mask; air (particles); one light that
breathes; optional depth and interaction. One effect over the whole picture is a filter, not a wallpaper.

```
wpforge new <name> --image <picture>           # picture = first layer "picture"; canvas = its size
wpforge grid <project>                         # OPEN the jpg it reports: write down what would move, in 0..1 coordinates
wpforge recipes                                # one recipe per element: hair-sway, cloth-sway, breathing, water-ripple,
                                               # drift, foliage-sway, eye-life, glow-pulse, light-rays, sparkle ...
wpforge mask <project> hair --shapes '[{"type":"polygon","points":[[x,y],...],"feather":0.015},
                                       {"type":"gradient","x0":..,"y0":..,"x1":..,"y1":..,"op":"mul"}]'
                                               # OPEN the overlay jpg it reports: only the hair may stay in colour;
                                               # it carries the same grid, so read corrections straight off it
wpforge add-effect <project> picture hair-sway --mask masks/hair
# ...or matte the main subject automatically when the AI providers are installed (look at the PNG it reports):
wpforge segment <project> fg            # masks/fg; --model anime for illustration; near-empty matte -> back to shapes
wpforge add-effect <project> picture <recipe> --mask masks/fg
wpforge depth <project>                 # materials/depth.tex (near = bright): add-effect <project> picture depthparallax --texture depth=depth
wpforge add-particles <project> dust --x <px> --y <px>
wpforge capture <project> --preview            # OPEN sheet.jpg (frames) and motion.jpg (what moved)
wpforge review <project>                       # level: draft | alive | showpiece, plus a to-do list
```
`review` measures every mask against the capture (`regions_move`): a mask at 0% is on the wrong thing or too weak.
Repeat mask + add-effect per element until `review` says `showpiece` AND the sheet looks right. Rules:
- At least 3 different motions, 1 particle layer, 1 light. Start from recipe values; if a motion is the first thing you
  notice, halve its strength.
- A large soft mass that hangs and swings (breasts, a belly, a heavy bag) is not a `shake` job: write a project-local
  pendulum warp over a clean plate, `wpforge recipes hanging-mass-swing` says how. `review` counts each painted
  channel of a local effect's mask as its own region.
- `depthparallax` on a photo with a near subject against a far background can zoom the frame and smear the
  silhouette: check the sheet there; cut layers or a normal map for lighting are the alternatives.
- Masks stay off hard edges (faces, horizons), are feathered, and use a `gradient` with `"op":"mul"` so the attached end
  stays still (hair roots, cloth at the waist).
- Flowing things (clouds, rivers, smoke) use `drift` with a flow map: `wpforge mask <project> sky --flow 180 --shapes ...`
  then `--texture flowmask=masks/sky`.
- Shape types: `polygon` (points), `ellipse` (cx, cy, rx, ry, rot), `rect` (x0, y0, x1, y1), `gradient`; each takes
  `feather` and `op` (`add`, `sub`, `mul`). Mask names are stored in lower case with underscores (`body-left` ->
  `masks/body_left`); the `use` field of the mask report is the exact name.
- Shell quoting eats JSON on Windows: write the shapes to a file and pass `--shapes @hair.json`.
- `capture` sizes its window to the canvas (portrait pictures give a portrait window); leave `--width/--height` out.
- `wpforge capabilities` lists every command in one line each (no worked examples by default);
  `wpforge capabilities <command>` one command's options and its example; `--full` every option of every command
  (large: only when you need all of it). Add `--examples` only when a worked call is actually needed: toy calls in
  default context anchor the next task at toy quality.
- Wrong effect or value? `add-effect` prints the effect id; `wpforge layers <project>` lists them;
  `wpforge remove <project> picture --effect <id>`, then add it again.
- Camera drift or mouse parallax (`scene-set camerashake=true ...`): first `wpforge set-layer <project> picture
  --scale-by 1.04` or black bars show at the edges; then `wpforge capture <project> --still-camera` so the motion
  map shows the regions and not the camera. A moving camera does not replace motion in the picture.
- `new ... --into <folder>` uses that folder as the project; the name is only the title.
- `wpforge effects <name>` = every value with default and range; `--set key=value` overrides a recipe value.

## Route B: interaction, clock, music, small games
One script drives one property of one layer; scripts share state through `shared`.
```
wpforge recipes cursor-light                                # ready command lists: cursor-light, lean, poke, hud-clock, score-game
wpforge scripts                                             # library; `wpforge scripts <id>` prints options + source
wpforge add-light <project> --name glow --size 700 ; wpforge add-script <project> glow origin cursor-follow
                                                            # works on ANY single picture, no extra art
wpforge cut <project> crab --shapes @crab.json --fill       # lift an object out of the picture onto its own layer
                                                            # (or --box x0,y0,x1,y1); effects on the picture no longer move it
wpforge add-script <project> crab scale click-pop           # ... so it can be clicked, dragged, bobbed
wpforge add-image <project> sprite.png --name orb --x 800 --y 400      # things that move alone are their own layer
wpforge add-script <project> orb origin cursor-follow --set smooth=2
wpforge add-text <project> "12:34" --x 960 --y 120 --size 48 ; wpforge add-script <project> text text clock
wpforge add-property <project> show_clock --label "Clock" --bind text.visible        # a checkbox for the user
wpforge add-property <project> beat --type slider --min 1 --max 20 --value 6 --bind picture.effect<id>.<value>.seconds
                                     # a script option on an effect value (add-script ... --effect <id>)
```
Library: bob, sway, spin, cursor-follow, cursor-lean, drag, hover-grow, click-pop, click-target (+ counter = a score
game), click-toggle, pulse, audio, night-only, clock, date, counter. Own logic: copy a library source, edit, pass the
`.js` file to `add-script`. `capture` runs every script and fails on a thrown error (with line and column). Cursor,
click and audio reactions are NOT exercised by capture: say so in your report.

## Route C: procedural shader / OLED true black
```
wpforge new <name> --template oled-aurora --width 2560 --height 1440   # or oled-starfield, neon-geometry, shader-starter
# edit <project>/shaders/effects/<effect>.frag
wpforge validate <project> ; wpforge capture <project> --preview ; wpforge sweep <project>
```
Shader dialect (WE compiles GLSL to HLSL): `frac`, `saturate`, `mix`, `smoothstep`, `atan2`, `CAST3()`, `texSample2D`;
not `fract`, `texture2D`, `gl_FragCoord`, `mat2(...)`. Never name a variable after an HLSL keyword (`line`, `point`,
`linear`, `precise`, `vector`, `matrix`, `half`, `pass`, `sampler`, `static`). Constant loop bounds. Controls:
`uniform float g_X; // {"material":"key","label":"...","default":1,"range":[0,2]}`.
OLED: background exactly 0, glows cut to 0, every bright element moves, `#define PERIOD <seconds>` so `sweep` can
compress the cycle. Gate: true-black share >= 55%, APL <= 12%, motion > 0, static bright area <= 1%.

## Route D: learn from or improve an existing scene
`wpforge study <scene.pkg | project folder | subscribed Workshop id> --textures` reports layers, effects with values
and masks, particles and scripts, and decodes textures to look at. For your own project: `wpforge layers`,
`wpforge review`, then the Route A/B commands. Study technique; never ship someone else's assets.

## Finish
`wpforge sweep <project>` -> `wpforge bump <project> 1.0.0 --note "..."` -> `wpforge package <project>`.
`wpforge verify <project>` runs validate, capture, gate and review in one go and ends with a `failures` list.
Gate profiles: `scene` (lit pictures: rendered and alive) is the default with `--image`; `oled` for templates;
override with `--profile`. Textures: `wpforge tex image|video|info`. Case studies of special builds: `docs/case-studies/`.

## Boundaries
- `capture` never touches the desktop wallpaper and hands the keyboard back (`focus` in its report). `apply` changes
  the wallpaper: only when the user asks. Workshop publishing is the
  user's action in the WE editor.
- Look at `sheet.jpg` before calling any look done; numbers prove it renders and moves, not that it is good.
- Report evidence separately: validate (structure), capture (compile + render + gate), review (parts present), what
  was not proven (long runs, multi-monitor, cursor/audio reactions).
- Puppet-warp bones (`.mdl`) are read, not written: rig those in the WE editor.
- Anything learned about this forge, or another owner's tool, forge or skill, that the next agent should not have to
  rediscover goes to its owner through the bundle's `lesson.py drop <owner> --title ...` (it lands in that owner's
  `lesson-inbox/`); a forge defect is one case (`field_report.py wallpaper-forge --title ...`): report it, work
  around it, carry on.
