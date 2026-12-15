# Case study: the hidden-form nebula (IYKYK)

A full-screen procedural nebula in which a short reference clip secretly drives the motion. Anyone who doesn't know
sees a living nebula. People who know the clip recognise the form that opens and breathes inside it. An optional
x-ray lens shows the original clip through the gas, synced to the form.

It took six versions to get right. This page records what worked, what didn't, the numbers, and the engine facts
found along the way, so the next one takes an afternoon.

- [What failed first](#what-failed-first)
- [The recipe](#the-recipe)
- [Making it hidden but recognisable](#making-it-hidden-but-recognisable)
- [The x-ray reveal](#the-x-ray-reveal)
- [Showing the real video in sync](#showing-the-real-video-in-sync)
- [Engine facts and traps](#engine-facts-and-traps)
- [Editing a scene like this](#editing-a-scene-like-this)
- [Checking it](#checking-it)
- [Checklist for the next one](#checklist-for-the-next-one)

## What failed first

| Try | Result |
|---|---|
| Draw the form procedurally (shapes in the shader) | Reads as a drawing. Too obvious, and it looks nothing like the clip. |
| Play the clip itself as the wallpaper | Too literal. No secret left. |
| Clip in a ring of blurred, tinted copies of itself | Still obvious, and blurred copies look low quality. |
| Small clip pasted into a real galaxy photo | Static and ugly: a photo doesn't move, so the one moving spot gives it away. |
| **Procedural nebula, clip only shapes density and flow** | **Works.** It looks like a nebula; the clip is felt, not seen. |
| Same with only 8 keyframes | Choppy, and only the form moved. Fixed with 64 frames, a whole-scene swell and decoys. |

The lesson: never show the subject. Let it bend something that is convincing on its own.

## The recipe

1. **A seamless loop of the reference.** Crossfade the end into the start (about 1 s), then crop to the subject.
   Keep this clean loop: everything below is cut from it.

   ```
   ffmpeg -i ref.mp4 -filter_complex "[0]trim=0:7.6,setpts=PTS-STARTPTS[a];[0]trim=7.6:8.6,setpts=PTS-STARTPTS[b];[b][a]xfade=fade:duration=1:offset=0" core.mp4
   ```
   (Adjust the times to your clip. Asset Forge's `video loop` does this for you.)

2. **A density atlas.** 64 frames of the loop, grayscale, levels stretched (9 to 72 %), blurred, feathered at the
   edges, packed into one 2048x2048 RGBA image: 8x4 tiles of 256x512, two frames per tile (even frame in R/G, odd
   in B/A; R and B blurred 4 px for broad density, G and A 1 px for detail). Convert it with
   `wpforge tex image atlas.png materials/effects/<name>_density.tex`.

   ```
   ffmpeg -i core.mp4 -vf "fps=64/7.6,crop=560:760:80:250,format=gray,scale=256:512" frame_%02d.png
   ```

3. **The nebula.** One solid layer, one local effect: domain-warped fbm gas, fine strands made by smearing noise
   along a flow direction (line-integral style), dust lanes, two or three parallax star layers, slow camera drift.
   Period-locked (`#define PERIOD 120`) so `wpforge sweep` can test the whole cycle.

4. **Let the atlas bend the nebula.** Sample the atlas (two neighbouring frames, linear blend) where the form sits
   (offset, tilted, scaled), then:
   - **carve**: `dens = mix(dens, density * (0.6 + 0.5 * gas), window * 0.62)`, so the form becomes gas, not paint;
   - **comb**: the strand direction follows the density contour (`perp(gradient)`, weight 0.6), so filaments wrap
     around the form the way they wrap around real structure;
   - **breathe**: measure openness at the centre of the form (density at four points, calibrated closed 0.38 to open
     0.05) and swell the whole scene around it: `w = c + d * (1 - 0.13 * warp * (open - 0.45) * exp(-|d|^2 / 0.6))`.

5. **Play it slowly.** 64 frames over 40 s with linear blends. Slow enough to read as drift, fast enough to see.

## Making it hidden but recognisable

The giveaway is never the shape. It's **the one spot that moves differently**. Fix that, and the form can stay
fairly clear.

- **Decoys.** Five more copies of the same atlas spread through the gas, each at another phase of the loop (frame
  offsets 21, 43, 9, 32, 54), turned and mirrored, smaller, given the same swell, carving (0.8) and combing. Now the
  whole nebula breathes, and the original is one of six.
- **Whole-scene motion.** Camera drift, the swell and the strand flow move everything, so nothing is static next to
  the form.
- **Tone it down at the form.** The original's carving 0.62 versus decoys 0.8. The original should be the calmest one.
- **Styles as a dial.** One `style` combo moves several weights at once: form strength, decoy amount, a pink heat
  that rises with openness, a roaming spotlight that dims everything else ("peep show"), ghosted reveals. From
  hidden to bare in one setting, without ten sliders.

Measured effect of decoys (frame difference over brightness, coarse grid): left side relative to the form went from
0.47 to 0.76, right side from 0.48 to 0.62. The motion spread out, as intended.

## The x-ray reveal

A lens that shows the original clip through the nebula. Off by default.

- **Mouse position** in an effect needs the vertex shader (fact `pointer.uv`):

  ```glsl
  // vert
  uniform mat4 g_EffectTextureProjectionMatrixInverse;
  uniform vec2 g_PointerPosition;
  varying vec3 v_PointerUV;
  ...
  vec2 pointer = g_PointerPosition;
  pointer.y = 1.0 - pointer.y;
  v_PointerUV = mul(vec4(pointer * 2.0 - 1.0, 0.0, 1.0), g_EffectTextureProjectionMatrixInverse).xyw;
  v_PointerUV.xy *= 0.5;
  // frag
  vec2 pun = v_PointerUV.xy / v_PointerUV.z + 0.5;   // pointer uv = (pun.x, 1.0 - pun.y)
  ```

- **Modes**: mouse hover, a roaming lens (`sin` paths), always on. Lens = `1 - smoothstep(inner, radius, dist)`.
- **A sharp atlas** for the reveal: 64 frames at 512x1024, four frames per texel (RGBA), 4x4 tiles in a 2048x4096
  texture. Same frames as the density atlas, so the reveal lines up with the form exactly.
- **True colour from luma.** The clip's colour was a function of its brightness (per-channel spread under 12/255),
  so a gray atlas plus a measured ramp rebuilds the original colours: `R = 0.625L - 4, G = 1.076L + 1.2,
  B = 1.007L + 7.8` (0..255). Fit the ramp from your own clip before relying on it.
- **Follow the form**: multiply the reveal by the form's own density (`smoothstep(0.03, 0.28, density)`) so it
  shows the shape as it breathes, not a rectangle.
- **Blends** as an in-shader choice (screen, add, replace, ghost, dodge, difference) and **looks** (original,
  nebula colours, thermal ramp, bone scan). Replace shows the clip plainly; screen keeps the strands on top.

## Showing the real video in sync

A video texture gives the real clip at full smoothness, but it **plays on its own clock** (fact `video.clock`).
Two launches started 0 s and about 4 s away from `g_Time`, so "both start at load" is not true.

What works:

1. Slow the clean loop to exactly the form's period with motion interpolation, as an exact frame count. Loop the
   input once so the last interpolated frames blend back into the first:

   ```
   ffmpeg -stream_loop 1 -i core.mp4 -an -vf "setpts=PTS*40/7.6,minterpolate=fps=30:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1,format=yuv420p" -frames:v 1200 -c:v libx264 -crf 18 synced40.mp4
   ```
   (`-t 40` gave 1190 frames, 39.67 s: minterpolate drops the last interval. Count frames, don't trust `-t`.)

2. **Stamp a timecode into the video**: five flat blocks of equal width (fifths) in the bottom 24 rows: black
   reference (20), white reference (235), coarse phase `p` (frame / frames), fine phase `frac(16p)` and finer phase
   `frac(256p)`, each stored as gray `20 + 215 * v`. Asset Forge's `video timecode` (0.18 and later) does this and
   refuses clips over 18,000 frames (10 minutes at 30 fps); the finer block keeps every frame exact up to there.
   Clips stamped by Asset Forge 0.10-0.17 carry the old layout (four blocks in quarters, no finer block): re-stamp
   them, or keep a shader that samples quarters for them.

3. **Read it in the shader** and use it as the form's frame index. Sample the middle of each fifth and normalise
   blocks 3-5 by the two references, so the result does not depend on how the decoder maps the colour range; then
   refine the fine phase with the finer one, `f' = (floor(16f - g + 0.5) + g) / 16`, and
   `p = frac((floor(16c - f' + 0.5) + f') / 16)`:

   ```glsl
   float tcB = dot(texSample2D(g_Texture4, vec2(0.1, tcY) * rs).rgb, lw);    // black ref
   float tcW = dot(texSample2D(g_Texture4, vec2(0.3, tcY) * rs).rgb, lw);    // white ref
   float tcR = max(tcW - tcB, 0.001);
   float c = saturate((dot(texSample2D(g_Texture4, vec2(0.5, tcY) * rs).rgb, lw) - tcB) / tcR);
   float f = saturate((dot(texSample2D(g_Texture4, vec2(0.7, tcY) * rs).rgb, lw) - tcB) / tcR);
   float g = saturate((dot(texSample2D(g_Texture4, vec2(0.9, tcY) * rs).rgb, lw) - tcB) / tcR);
   float f2 = (floor(f * 16.0 - g + 0.5) + g) / 16.0;
   float phase = frac((floor(c * 16.0 - f2 + 0.5) + f2) / 16.0);
   float ok = step(0.4, tcW - tcB);                 // no video yet -> fall back to g_Time
   float mph = mix(frac(g_Time / period), phase, ok) * 64.0;
   ```
   Keep the strip out of the reveal (window the video at `v.y < 0.975`). The wallpaper this write-up describes was
   built with the earlier four-block strip; the code above is the current layout.

4. Wrap the mp4: `wpforge tex video synced40.mp4 materials/effects/<name>_video.tex` (H.264 yuv420p; High 4:4:4
   shows black).

Result: the timecode was read on every captured frame, and the video matched the form within one atlas frame
(about 0.3 s, the matching resolution) across the whole loop and the wrap.

## Engine facts and traps

All recorded in `data/we-facts.json` (`wpforge facts <word>`):

- `texture.tex_image`, `texture.tex_video`: hand-written `.tex` layouts; `wpforge tex image|video|info`.
- `texture.resolution`: `g_TextureNResolution` xy = allocated size, zw = image size; scale uvs by zw/xy.
- `binding.combo`: combo property to a float uniform works; a `[COMBO]` define bound to a user property renders
  black. Select variants with `pick(v, k) = saturate(1 - abs(v - k))`.
- `properties.saved`: users' saved values override new defaults. When a tester says "the new option doesn't work",
  check whether their saved settings are the old ones.
- Shader names clash quietly in long shaders: HLSL reported `redefinition of 'o1'` when two blocks used the same
  short name. Prefix per block (`ko0..ko4`).
- GPU cost: about 60 atlas fetches per pixel plus the reveal. Fine on a modern card; untested on weak ones.

## Editing a scene like this

| To change | Where |
|---|---|
| How visible the form is | `form` (strength), `decoy`, `style`; carving weights in the shader |
| Where it sits | `formx`, `formy`, `formsize`, `tilt` |
| Speed of the opening | `morph` (seconds per loop); with a timecoded video the video sets the period |
| How much the scene breathes | `warp`; the `0.13` swell factor |
| Decoy positions | the `kc0..kc4` centres, frame offsets and angles in the shader |
| Colours | `colora/b/c`; the reveal's looks in the x-ray block |
| A new reveal look or blend | add a branch in the tint/blend sums and one more combo option in project.json |
| A different clip | rebuild the loop, both atlases (same frames!) and the video; recalibrate openness (closed/open density at the centre) |

After any change: `wpforge validate`, one `wpforge capture`, look at a frame.

## Checking it

- **OLED numbers** (default look): average picture level 4.2 %, true black 40 % (the lit area is the nebula itself,
  below the forge's 55 % heuristic by design).
- **Motion spread** with and without decoys (frame difference over brightness on a coarse grid), see above.
- **Sync**: a temporary debug output that draws the atlas frame in red and the video in green, full screen and
  unwarped, plus the decoded phase in a corner strip. Match each captured frame against both sources offline and
  compare times. Yellow means in sync; red/green fringes mean out.
- **Never move the user's mouse** for tests. Test the reveal with the always-on mode, prove hover once.
- Use a unique pop-out title when other sessions may capture at the same time
  (`wpforge.capture.capture(..., title=...)` from Python).

## Checklist for the next one

- [ ] Clean seamless loop, cropped; keep it as the single source.
- [ ] Density atlas (blurred) and, for a reveal, a sharp atlas from the **same** frames.
- [ ] Nebula convincing on its own with form strength 0.
- [ ] Carve, comb, breathe; then decoys until no single spot stands out.
- [ ] Style combo for subtle to bold.
- [ ] Reveal off by default; mode, source, area, blend and look as options.
- [ ] Real video only with a timecode strip, an exact frame count and H.264 yuv420p.
- [ ] validate, capture, look, sweep; bump; package (check all `.tex` files are in the zip).
