---
name: wallpaper-forge
description: Make, improve, check, preview and package Wallpaper Engine wallpapers with the wpforge CLI - turn a still picture into a living scene (masked hair, cloth, water and foliage motion, particles, light, parallax), interactive wallpapers (cursor, clicks, clock, music, small games via SceneScript), procedural shader and OLED true-black wallpapers, study or edit existing scenes and scene.pkg files, user properties, previews, Workshop-ready packages. Use for any Wallpaper Engine wallpaper request.
---

# Wallpaper Forge

`wpforge` builds Wallpaper Engine scenes and proves them with real engine frames. Every command prints JSON; exit 0 ok,
1 check failed, 2 usage, 3 environment. Follow the `next` line; an error carries `fix` or a working `example`.

## Start every task
1. `wpforge doctor` - forge, WE install and capture tooling.
2. `wpforge plan "<the request in the user's words>"` - the route with its steps, facts and pitfalls, the `recipes` the
   request names with their commands, and `other_routes` (each with the command that opens it: a request for a clock on a
   moving picture needs two). Show `confirm_once` to the user one time, unless the request already answers it, then build
   to the end. `motion_rubric` is how every motion is judged.
3. Read `docs/PLAYBOOK.md` once (plan prints its path) before a first image or interactive scene: it is the craft, the
   mask and depth technique, the script table and a symptom -> fix table.
4. Look a WE file format up before writing it by hand: `wpforge facts <topic>` (`scenescript`, `mask`, `tex` ...).
   `wpforge capabilities <command>` lists one command's options with a worked call.

## What good means
Several small, separate motions, each limited to one region by a mask; air (particles); a light that breathes; depth or
interaction when the brief wants it. One effect over the whole picture is a filter, not a wallpaper. `review` counts
those parts (`draft`, `alive`, `showpiece`): `showpiece` means the parts are there, not that the work is finished. The
sheet decides, and nothing here caps how many motions, layers or own shaders a scene has.

## The loop for a picture
```
wpforge new <name> --image <picture>           # canvas = the picture's size; --into <folder> uses that folder instead
wpforge grid <project>                         # OPEN the jpg: write down what would move, in 0..1 coordinates
wpforge mask <project> hair --shapes @hair.json     # OPEN the overlay: only the hair may stay in colour
wpforge add-effect <project> picture hair-sway --mask masks/hair
wpforge add-particles <project> dust --x <px> --y <px>
wpforge capture <project> --preview            # OPEN sheet.jpg (frames) and motion.jpg (what moved)
wpforge review <project>                       # to-do list; `regions_move` measures every mask and painted channel
```
- Shapes go through a file (`@hair.json`): shells eat inline JSON on Windows.
- `wpforge segment <project> fg` (`--model anime` for illustration) mattes the main subject and `wpforge depth <project>`
  writes a depth map when `wpforge ai status` says ready; `wpforge ai setup` installs them once. Look at the PNG.
- Own shader effects are first-class: for a motion no stock warp gives (a large soft mass that swings: breasts, a belly, a
  heavy bag), `wpforge recipes hanging-mass-swing` says how.
- Camera drift or parallax: `set-layer <project> picture --scale-by 1.04` first, then `capture --still-camera` to see the
  regions and not the camera.
- Undo: `wpforge layers <project>` lists effect ids, `wpforge remove <project> picture --effect <id>`.

## Interaction
One script drives one property of one layer; scripts share state through `shared`. `wpforge scripts` is the library,
`wpforge recipes cursor-light | lean | poke | hud-clock | score-game` print ready command lists, your own `.js` goes
through `add-script` too. `add-property ... --bind <layer>.visible` (or `<layer>.effect<id>.<value>`, and
`...<value>.<option>` for a script option) makes a setting for the user.

## Procedural shader, OLED
`wpforge new <name> --template oled-aurora | oled-starfield | neon-geometry | shader-starter --width 2560 --height 1440`,
edit `shaders/effects/<effect>.frag`, `validate`, `capture --preview`, `sweep`. WE compiles GLSL to HLSL: `frac`, `mix`,
`atan2`, `texSample2D`, `CAST3()`; not `fract`, `texture2D`, `gl_FragCoord`, `mat2(...)`; no HLSL keyword as a name
(`line`, `point`, `linear`, `half`, `pass`, `sampler` ...); constant loop bounds. `#define PERIOD <seconds>` lets `sweep`
compress the cycle.

## Existing scenes
`wpforge study <scene.pkg | project folder | subscribed Workshop id> --textures` reports layers, effects with values and
masks, particles and scripts, and decodes textures to look at. An own project: `layers`, `review`, then the commands above.

## Finish
`wpforge sweep <project>` -> `wpforge bump <project> 1.0.0 --note "..."` -> `wpforge package <project>`.
`wpforge verify <project>` runs validate, capture, gate and review in one go and ends with a `failures` list. Gate
profiles: `scene` (default with `--image`) and `oled` (default for templates), `--profile` overrides.

## Boundaries
- `capture` never touches the desktop wallpaper. `apply` changes it: only when the user asks. Workshop publishing is the
  user's action in the WE editor.
- Report evidence separately: validate (structure), capture (compile + render + gate), review (parts present), and what was
  not proven: cursor, click and audio reactions, hours on the desktop, multi-monitor, whether it is beautiful.
- Puppet-warp bones (`.mdl`) are read, not written: rig those in the WE editor.
- Anything learned about this forge, or another owner's tool, forge or skill, that the next agent should not have to
  rediscover goes to its owner through the bundle's `lesson.py drop <owner> --title ...`; report a forge defect the same
  way, work around it, carry on.
