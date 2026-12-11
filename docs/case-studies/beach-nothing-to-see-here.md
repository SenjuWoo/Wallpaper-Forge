# Case study: the "nothing to see here" beach (an illustration turned into a living, playable OLED wallpaper)

A supplied fan illustration, a top-down beach scene with a sand sculpture, props, gulls and onlookers, became a
2560x1440 web wallpaper. It has a moonlit OLED night grade, music-driven soft-body motion, mouse click/drag
interaction, hover brushing, automatic night lights and fully generated sound.

It took seven versions. The code was the easy part. Most of the time went into making a portrait-ish illustration
fill 16:9 without looking outpainted. This page records the recipe, the traps and the numbers.

- [Pick the wallpaper type](#pick-the-wallpaper-type)
- [Make the art 16:9 without a visible patchwork](#make-the-art-169-without-a-visible-patchwork)
- [Stable Diffusion repair windows: what works](#stable-diffusion-repair-windows-what-works)
- [Geometry: one beach, one sea, one swell](#geometry-one-beach-one-sea-one-swell)
- [Finishing pass in GIMP over the MCP socket](#finishing-pass-in-gimp-over-the-mcp-socket)
- [Animating a still illustration](#animating-a-still-illustration)
- [Interaction, hover and night lights](#interaction-hover-and-night-lights)
- [Sound](#sound)
- [Checking it without a mouse, a microphone or speakers](#checking-it-without-a-mouse-a-microphone-or-speakers)
- [Editing a wallpaper like this later](#editing-a-wallpaper-like-this-later)
- [Checklist for the next one](#checklist-for-the-next-one)

## Pick the wallpaper type

A scene wallpaper (one shader effect) was the first try. It was replaced by a **web wallpaper** (`index.html`, WebGL1,
one fragment shader) as soon as the brief needed physics, mouse hit tests and WebAudio. Web gives you:

- `window.wallpaperPropertyListener.applyUserProperties` for settings, `setPaused` to stop audio while WE pauses.
- `wallpaperRegisterAudioListener` (128 bins) for music; set `supportsaudioprocessing: true` in project.json.
- Real mouse events, when the user enables mouse input in WE.

Keep everything in a few files that load as plain `<script>` tags: the shader source as a JS string (`shader.frag`
-> `window.X_FRAG`), the art and masks as data URIs (`assets.js`), the sounds as base64 Ogg Opus (`sounds.js`). No
fetch() and no sibling file loads, so it runs in WE's CEF and in any browser over `http://` (a `file://` page cannot
load sibling scripts; test with `python -m http.server`).

## Make the art 16:9 without a visible patchwork

The original sits in the middle untouched; both sides are outpainted. "You can clearly tell it's outpainted" came
back three times. What finally fixed it, in order:

1. **Outpaint in the art's style** (local SD inpaint, anime model, the art's own palette in the prompt). Expect the
   sides to come back cleaner, smoother and brighter than the original. That mismatch is what gives it away, not the seam.
2. **Harmonize low frequencies across the old cut lines.** Blur both sides heavily (sigma ~320 px horizontally),
   take the ratio, and pull the outpainted side toward the original over a ~400 px ramp. Sand and sea are graded
   separately, and line art and props are protected. Build your own protect mask from value / saturation / hue:
   a generic "keep" mask treated pale sand as something to keep, and the first pass changed almost nothing (mean
   0.15 levels vs 1.49 after the fix).
3. **Repair windows** (640x640 SD inpaint, below) for anything the outpaint got wrong: scale (a giant footprint
   trail), stray props, a soft mound edge.
4. **Unify colour and grain.** Convert to LAB and pull the a/b channels of sand toward the original centre's sand,
   weighted by distance from the original. Then tile real grain (high-pass of a plain patch of the original's sand)
   into smooth regions, scaled by how much texture energy each region lacks.
5. **One finishing pass over the whole image** (GIMP, below) so drawn and repainted pixels share the same sharpness
   and contrast.

Keep every intermediate PNG (`panorama_touch_pre16.png`, `..._shore_ok.png`, `..._final16.png`) and a script that
rebuilds the final from them. SD steps depend on the exact state they were run on, so the script restores the
verified intermediate instead of re-running them.

## Stable Diffusion repair windows: what works

- **640x640 windows**, init = the current panorama crop, mask feathered 48 px at window borders (not at image
  borders), pasted back through the same mask. Generate 3 takes and pick by eye. Never pick by index blindly:
  `sorted()` puts `name-1.png` before `name.png`, and the wrong take once put a hand on the beach.
- **Creativity 0.38-0.5** for texture and colour work, never above ~0.65 on sand. Above that, SD grows people, feet,
  hands, whole figures. Put `1girl, people, feet, foot, toes, hand, hands, fingers, arm, legs, skin, body,
  bikini, human, person` in the negative every time, and add the preset's own negative by hand when you override it.
- **Pre-clean the guide with OpenCV** before SD: erase the thing you want gone (Telea inpaint, or copy sand from the
  same rows further along), blur repeating patterns. SD at low creativity keeps whatever is in the guide; at high
  creativity it invents. A net/ladder pattern in shallow water only went away after the guide was blurred.
- **Telea pulls neighbour colours in.** Next to water it fills with blue smear. Copy plain sand from the same rows
  instead.
- **Keep masks narrow.** A wide band across drawn sand let SD smear the art's hand-drawn swirls and invent limbs.
  Mask only what must change, and protect dark line art with a dilated mask.
- After a paste, tile grain back in if the repaint came out smoother than its surroundings.

## Geometry: one beach, one sea, one swell

The hardest criticism to fix: "the waves come from the north-west on the left and the north-east on the right."
Outpainting the two sides separately had produced two seas with different shorelines.

- **Measure the original's shoreline before deciding anything.** Use a sea-hue mask (hue 76-112, saturation > 40,
  opened 5x5) and take the lowest water pixel per column. A guess cost a full round: I assumed the shore left the
  top edge at one x, turned the right sea into sand, and left a hard vertical cut.
- **Continue that line** across the outpainted side (`y = y0 + (x0 - x) * slope`). Fill the wedge between today's
  water and the line with shallow-to-deep turquoise, draw foam laces parallel to it (0, -38, -95 px; alpha 1, 0.55,
  0.35) as a guide, then SD at ~0.45.
- **On the other side, the sea goes.** Fill it with per-column sand colour sampled below it (plus noise), SD it into
  dry sand and soft dunes, then match its low-frequency tone to the sand below.
- **Run the original's surf out of the frame** where it meets the new sand. Replace the wash past its shoreline with
  sand, draw a foam lace up to the image edge with a darker wet band on the land side, SD at 0.4. Then flatten the
  remaining vertical tone step: replace the low-frequency layer with a horizontally blurred one, line art and sea masked out.

## Finishing pass in GIMP over the MCP socket

The gimp-mcp plugin listens on `127.0.0.1:9877` once GIMP 3.2 is running (about 6 s after launch). Send it a Python-Fu
file to run inside GIMP:

```python
from gi.repository import Gimp, Gio
img = Gimp.file_load(Gimp.RunMode.NONINTERACTIVE, Gio.File.new_for_path(src))
lay = img.get_layers()[0]
flt = Gimp.DrawableFilter.new(lay, "gegl:unsharp-mask", "finish-sharpen")
cfg = flt.get_config(); cfg.set_property("std-dev", 1.1); cfg.set_property("scale", 0.32)
lay.append_filter(flt); lay.merge_filters()                       # bake the non-destructive filter
lay.curves_spline(Gimp.HistogramChannel.VALUE, [0, 0, .25, .235, .75, .765, 1, 1])   # gentle shared S-curve
Gimp.file_save(Gimp.RunMode.NONINTERACTIVE, img, Gio.File.new_for_path(dst), None)
img.delete()
```

Keep it gentle and global. A finishing pass is for "one hand drew this", not for fixing a region.

## Animating a still illustration

- **Masks are the rig.** One RGBA mask image: R sea, G and B the two animated regions, A gulls. The shader moves pixels by
  offsetting UVs inside a mask, so nothing is redrawn and every detail of the art survives.
- **Soft-body motion** that reads as physics, not wobble: the subject is an anchor kicked by bass onsets (spectral flux
  on the low bins, adaptive threshold). Each soft mass is a two-mass spring chain: the base at ~2.5 Hz with low damping
  and the tip at ~6 Hz, following the base. Add squash/stretch along the root-to-tip axis, with matching shading. Use
  different constants left and right so they drift in and out of sync. Run 240 Hz sub-steps, tanh soft limits so the
  image never tears, and at least 60 fps in music mode. Hold still what must not move: the gulls, and anything that
  touches a moving part.
- **Night grade for OLED:** cut everything under ~2.4% to true black. A ragged moonlight pool over the subject, a
  wandering cloud gap, bioluminescent surf bands, glints. Slow drift and zoom against burn-in.

## Interaction, hover and night lights

- Mirror the shader's camera in JS (parse `PERIOD` from the shader source) to map screen px to art px. Hit-test
  rotated ellipses for the soft parts and circles for props.
- Gestures: click = impulse; drag = grab (a stiff spring toward the cursor, tanh-capped so it never comes off);
  release = snap back and settle. Drag along a prop's axis = slide it. Clicks on the
  sand ripple; drags on the sand draw a fading finger trail (24 points in a `vec4[24]` uniform, segment distance in
  the shader).
- **Hover mode** (no clicks needed): cursor velocity brushes whatever it crosses. Faster swipes hit harder.
- **Automatic lights** need no input: a lighthouse beam sweep, a flickering bonfire, fireflies, lightning, candles.
  Give each a finite falloff (`pow(max(0, 1 - r/R), k)`), or the all-on frame never reaches true black.
- **Anything sound must sync with goes in JS, not the shader.** Lightning was timed by a GPU hash first, and thunder
  could not match it. Compute the strike envelope in JS (a seeded window: 40% chance per 9 s), pass it as a uniform,
  and schedule thunder from the same number (1.5-4.5 s later, quieter with distance).
- **Guard every JS-computed uniform with `isFinite` before you upload it** (lens, mouse and parallax positions
  especially), falling back to a safe centre/off value. A NaN does not fail visibly: `smoothstep(NaN)` comparisons
  are false, so a NaN lens distance can turn a reveal mask fully ON everywhere on some drivers instead of off.
  Reproduced live on a hidden-form web wallpaper: a scripted-capture hook passed the lens as `[x, y]` while the JS
  read `.x`/`.y`, the uniform went NaN, and the hidden layer showed full-frame outside the lens. After the guard
  (and accepting both array and object shapes in the hook), the same capture showed the reveal only inside the lens.

## Sound

Generated locally (AssetForge `audio-sfx` / `audio-voice`), trimmed and loop-crossfaded with ffmpeg, base64'd into `sounds.js`, decoded with WebAudio:

- Ambience: a 30 s seamless loop. A 2 s crossfade loop for a fire crackle, panned to the side the fire is on.
- Hits (taps, splashes, bites): crop to the transient (find the peak, keep ~40 ms before it). Generated SFX often have
  half a second of silence in front.
- **Voice designed from a description** (qwen3-tts) gave usable muffled mumbles. Another engine produced drone
  loops whose ASR text was "Thank you" repeated while the job still reported success: always read the ASR text.
- Muffle "under the sand": highpass 100, lowpass 750 twice, a short echo. Play voice lines at most every 7 s, pitch
  each hit slightly so repeats never sound identical, and suspend the AudioContext in `setPaused`.

## Checking it without a mouse, a microphone or speakers

- `wpforge capture "<project>" --frames 6 --wait 9000 --preview` renders the real thing in WE and gates OLED: true
  black >= 0.55, APL <= 0.12, burn-in. Final numbers here: 0.5745 true black, APL 0.075.
- **Scripted input:** back up index.html, inject a `<script>` before `</body>` that drives a test hook
  (`window.X_MOUSE`, `window.X_AUDIO`) or calls `wallpaperPropertyListener.applyUserProperties`, capture, and restore
  the file in `finally`. That proved clicks, drags, hover sweeps, the crab, the starfish, the trail and a synthetic
  120 BPM beat. Keep the hook's value shape and the JS reader's shape in agreement (array `[x, y]` vs object
  `.x`/`.y`): a mismatch feeds `undefined` into the uniform, and unguarded that is a NaN reveal (see the
  `isFinite` guard under Interaction).
- Gate trap: `true_black_ratio` is the share of exact-black pixels in the **worst** frame, so one bright frame (a
  flash, lightning) sets it. A reading of 0.0 while single frames look 40% black means the frames are not all yours:
  before 0.4.0 captures shared one window title and could grab another wallpaper's frames. Every capture now has its
  own window; still open `sheet.jpg` before "fixing" the wallpaper.
- Sounds: decode every clip in a browser over http and check the console. Real playback in WE stays a by-ear check.

## Editing a wallpaper like this later

- Art change: edit the intermediate PNG, rerun the rebuild script (harmonize -> pastes -> restore verified shoreline
  -> unify -> GIMP finish), rebuild `assets.js`, capture.
- New property: add it to project.json (`order` after the last one), the JS defaults, the listener and the package
  checker's key list, all together.
- Package with a deterministic zip (fixed timestamps, sorted names) and build twice. The sha256 must match.
  Snapshot runtime files as last known good before every version.

## Checklist for the next one

1. Web wallpaper if you need physics, mouse or audio; scene if not.
2. Measure the original's geometry (shoreline, horizon, light direction) before outpainting; one sea, one swell, one light.
3. Outpaint -> harmonize low frequencies -> narrow SD repair windows (creativity <= 0.5, anti-people negatives) ->
   unify LAB + grain -> one global GIMP finish.
4. Masks as the rig; springs with sub-steps and soft limits; anything audible timed in JS; every JS-computed
   uniform guarded with `isFinite` before upload, with a safe fallback.
5. Finite falloffs on every light; OLED gate per frame.
6. Scripted-input captures with the file restored in `finally`; decode every sound; deterministic package built twice.
