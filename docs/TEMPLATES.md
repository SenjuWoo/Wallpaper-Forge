# Writing a template

A template is a folder under `templates/<id>/` with two files. `wpforge new <name> --template <id>` turns it into a
Wallpaper Engine scene project: one full-canvas black solid layer carrying your shader as a project-local effect, with
the controls you list wired into the Wallpaper Engine properties panel.

```
templates/my-template/
  template.json
  effect.frag
```

## template.json

```json
{
  "id": "my-template",
  "title": "My Template",
  "description": "One or two sentences shown in the Wallpaper Engine browser.",
  "tags": ["Abstract"],
  "canvas": {"width": 2560, "height": 1440},
  "clearcolor": "0 0 0",
  "effect": {"name": "my_effect", "frag": "effect.frag", "title": "My Effect"},
  "layer_name": "procedural",
  "computed": {"aspect": "aspect"},
  "fixed": {},
  "properties": [
    {"key": "speed", "material": "speed", "label": "Speed", "type": "slider", "min": 0.1, "max": 3, "step": 0.05, "value": 1},
    {"key": "tint", "material": "tint", "label": "Colour", "type": "color", "value": "0 0.8 1"}
  ]
}
```

| Field | Meaning |
|---|---|
| `effect.name` | Folder and file name of the effect: lower-case letters, digits and `_`. Must not clash with a built-in effect. |
| `computed` | Shader values the forge derives from the canvas. `aspect` = width / height. |
| `fixed` | Shader values that are set but not exposed to the user. |
| `properties` | Controls in the Wallpaper Engine properties panel. `material` names the shader value it drives; `type` is `slider`, `color`, `bool` or `combo`. |

## effect.frag

Wallpaper Engine shaders are written in a GLSL-like dialect and compiled to HLSL (ps_5_0). Start from
`templates/shader-starter/effect.frag`:

```glsl
#include "common.h"

varying vec4 v_TexCoord;

uniform sampler2D g_Texture0; // {"hidden":true}
uniform float g_Time;

uniform float g_Aspect; // {"material":"aspect","label":"Aspect","default":1.777778,"range":[0.25,4]}
uniform float g_Speed;  // {"material":"speed","label":"Speed","default":1,"range":[0,3]}
uniform vec3 g_Tint;    // {"material":"tint","label":"Colour","type":"color","default":"0 0.8 1"}

void main() {
	vec2 p = (v_TexCoord.xy - 0.5) * vec2(g_Aspect, 1.0);
	// ...
	gl_FragColor = vec4(col, 1.0);
}
```

The JSON comment after each `uniform` is read by Wallpaper Engine; its `material` key is what a property binds to.

### Dialect rules (`wpforge lint` and `template-check` enforce them)

- Use `frac`, `saturate`, `mix`, `lerp`, `smoothstep`, `atan2`, `CAST3()` and `texSample2D`.
  Not `fract`, `texture2D`, `texture`, `gl_FragCoord`, `mat2(...)` or Shadertoy names (`iTime`, `iResolution`).
- Never name a variable after an HLSL keyword (`line`, `point`, `triangle`, `linear`, `precise`, `vector`, `matrix`,
  `half`, `pass`, `sampler`, `static`, ...). Wallpaper Engine fails with `error X3000` and draws nothing.
- Loops need a constant bound. To make a count adjustable, loop to the maximum and multiply each step by
  `step(float(i) + 0.5, g_Count)`.
- `smoothstep(edge0, edge1, x)` needs `edge0 < edge1`; for a falling edge write `1.0 - smoothstep(lo, hi, x)`.

### Motion that survives long uptime

Write all motion as `sin(k * ph + c)` with integer `k`, where `ph = TAU * frac(g_Time * g_Speed / PERIOD)` and
`#define PERIOD <seconds>`. The animation then loops exactly, `sin()` never sees huge numbers after days of uptime, and
`wpforge sweep` can compress the cycle to gate every moment of it.

Things that count up instead of oscillating follow the same rule. A depth layer that flies toward the viewer uses
`t = cyc * PASSES + offset` with an integer `PASSES`: its depth is `frac(t)` and the random seed of its stars is
`floor(t)` wrapped into `[0, PASSES)` (`n - PASSES * floor(n / PASSES)`; `mod()` behaves differently in HLSL for
negative numbers). The seed then changes only while the layer is faded out, and the wrap of `cyc` from 1 to 0 changes
nothing (`templates/oled-starfield` does this for its layers and its meteor windows).

### OLED

Keep the background at exactly 0: cut glows with a threshold (`max(col - cutoff, 0.0)`) instead of letting them fade to
1/255, dither only pixels that are already lit, keep every bright element moving and the average picture level low.
`wpforge capture` and `wpforge sweep` measure all of this on real frames.

Small lights need a core at least about one pixel wide. A star with a 0.5 px core falls between pixel centres, and
what reaches the screen sits under the black cut-off, so a starfield that looks full in the maths renders nearly empty
(seen in the first `oled-starfield` draft: true black 99.8%, motion 0.02, below the gate's 0.05).

The bundled templates show the patterns: `oled-aurora` (ribbons of filaments over twinkling stars), `oled-starfield`
(depth layers, warp stretch along the line to the vanishing point, meteor slots), `neon-geometry` (signed distance to
regular polygons, a pulse travelling round each outline) and `shader-starter` (the minimum).

## Check it

```powershell
wpforge template-check my-template
wpforge new test_my_template --template my-template --into "$env:TEMP\tmt"
wpforge capture "$env:TEMP\tmt" --frames 3
wpforge sweep "$env:TEMP\tmt"
```

Look at the frames (PNG paths in the JSON) before calling it done, then add the template to the test suite run
(`tests/test_forge.py` already scaffolds and validates every template it finds).
