---
name: wallpaper-forge
description: Make, check, preview and package Wallpaper Engine scene wallpapers with the wpforge CLI - animated or procedural shader wallpapers, OLED/true-black wallpapers, 1440p/4K wallpapers, custom WE effects (GLSL), user properties, preview images, Workshop-ready packages. Use for any Wallpaper Engine wallpaper request.
---

# Wallpaper Forge

`wpforge` builds Wallpaper Engine **scene** wallpapers and proves them with real engine frames. Every command prints JSON;
exit 0 ok, 1 check failed, 2 usage, 3 environment.

## Start every task
1. `wpforge doctor` - forge, WE install (version, projects folder, log) and capture tooling.
2. `wpforge plan "<request in the user's words>"` - route, steps, verified facts, pitfalls.
3. `wpforge templates` - pick the closest template; `wpforge facts <topic>` before writing any WE file by hand.

## Build loop
```
wpforge new <name> --template oled-aurora --width 2560 --height 1440   # or --into "<existing project folder>"
# edit <project>/shaders/effects/<effect>.frag  (and project.json properties if you add controls)
wpforge validate <project>
wpforge capture <project> --preview        # real WE render in a pop-out, OLED gate, preview.jpg
wpforge sweep <project>                    # gate the WHOLE animation cycle (a capture sees only seconds of it)
wpforge bump <project> 1.0.0 --note "..."  # snapshot last known good + CHANGELOG.txt
wpforge package <project>                  # runtime files only, reproducible zip
```
Look at one captured frame (PNG path in the JSON) before calling the look done.

## Textures and lessons
- `wpforge tex image <png> <out.tex>`, `tex video <mp4> <out.tex>`, `tex info <file.tex>`.
- Hidden-form / IYKYK / x-ray / clip-driven scenes: read `docs/lessons/hidden-form-nebula.md` first.
- Illustration -> interactive web wallpaper (outpaint to 16:9 without a patchwork, SD repair windows, GIMP finish over
  the MCP socket, soft-body physics, mouse/hover, night lights, generated sound): read `docs/lessons/beach-nothing-to-see-here.md`.

## Shader rules (WE compiles its GLSL dialect to HLSL ps_5_0)
- Use `frac`, `saturate`, `mix`, `smoothstep`, `atan2`, `CAST3()`, `texSample2D`; not `fract`, `texture2D`, `gl_FragCoord`, `mat2(...)`.
- Never name a variable after an HLSL keyword: `line`, `point`, `triangle`, `linear`, `precise`, `vector`, `matrix`, `half`, `pass`, `sampler`, `static`.
- Constant loop bounds only; gate counts with `step(float(i) + 0.5, g_Count)`.
- Each control: `uniform float g_X; // {"material":"key","label":"...","default":1,"range":[0,2]}`; colours add `"type":"color"`.
  The `material` key is what scene.json binds: `{"user":"<property>","value":...}`.
- Compile errors appear only in WE's `log.txt`; `capture` reads them and fails.

## OLED
Background exactly RGB 0 (clearcolor `0 0 0`, glows cut to 0 by a threshold), dither only lit pixels, every bright element
moves, average picture level low. Make motion periodic (`#define PERIOD <seconds>`, integer multiples of one phase) so
`sweep` can compress the cycle and gate its brightest moment. `capture` and `sweep` gate: true-black share >= 55%, APL <= 12%, motion > 0, static bright area <= 1%.

## Boundaries
- `capture` never touches the desktop wallpaper. `apply` does - run it only when the user asks.
- Publishing to the Workshop is the user's action in the WE editor.
- Report evidence tiers separately: validate (structural), capture (compile + render), OLED gate. Long-run desktop
  behaviour is not proven by any of them.
- A forge defect: record it in the forge's `FIELD-REPORTS.md` (`python TOOLS/field_report.py wallpaper-forge --title ...` in
  the AI bundle), work around it, carry on.
