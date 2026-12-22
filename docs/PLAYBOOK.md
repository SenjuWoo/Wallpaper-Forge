# Playbook: what makes a Wallpaper Engine scene good, and how to build one

Read this once before making a scene from a picture or adding interaction. Commands are in `docs/COMMANDS.md`;
engine facts with their evidence are in `wpforge facts`. Everything here was measured on strong Workshop scenes or
proven by rendering in Wallpaper Engine 2.8.52; where the forge could not prove something, it says so.

## 1. What a strong scene is made of

A weak animated wallpaper is a picture with one filter over all of it. A strong one is a place where things happen
independently. Taken apart, strong scenes are built from the same few parts:

| Part | What it does | In the forge |
|---|---|---|
| The picture | One sharp layer that fills the canvas. Everything else serves it. | `new --image`, `add-image` |
| Regional motion | Three or more small motions, each limited to one region by a mask and each different: hair, cloth, water, leaves, a breathing chest. | `recipes`, `mask`, `add-effect` |
| Air | Particles between the viewer and the picture: dust in light, fog, embers, snow, rain, light shafts. | `add-particles` |
| Light | Something that glows and breathes: a lamp pulsing, rays, glitter, bloom. | `add-effect` (glow-pulse, light-rays, sparkle), `scene-set bloom=true` |
| Depth | Layers at different distances that shift with the mouse, or a slow camera drift. | `scene-set cameraparallax=true`, `--parallax`, depth-parallax |
| Response | It reacts: to the cursor, a click, the clock, the music. | `scripts`, `add-script`, `add-text` |
| Settings | Checkboxes and sliders so people can switch parts off or tune them. | `add-property --bind` |

Not every scene needs every part. A calm room wants little motion; an OLED desktop wants true black (use the `oled`
profile). But a scene with only one part reads as a filter. `wpforge review` counts the parts and tells you which are
missing; it does not judge beauty. Only looking at the captured frames does that.

Two rules that hold across every strong scene measured:

1. **Small.** Strong scenes run effects at about half their default strength. If a motion is the first thing you
   notice, halve it. The recipes already start low.
2. **Separate.** Each motion has its own mask, its own speed and its own direction. Two things moving in step look
   like one filter.

## 2. Pick the kind of wallpaper

| The request | Route (`wpforge plan "<request>"`) |
|---|---|
| "Make this picture come alive" | `image-scene`: sections 3 to 5 below |
| An abstract, generated or OLED true-black design | `procedural-shader`: one shader layer from a template |
| Reacts to clicks, cursor, music, shows a clock, a small game | `interactive-scene`: section 6, on top of either of the above |
| "How was that wallpaper made" / improve an existing one | `study-edit`: section 8 |
| A video loop | a `video` project, or better: a scene with the video as a texture plus particles and scripts on top |

## 3. From a still picture to a living scene

### Step 1: look, and write the element list

```
wpforge new my_scene --image picture.png
wpforge grid my_scene
```

Open the grid picture. For every element ask "would this move in real life?" and write down what it is and where it
is, in the grid's 0..1 coordinates (x left to right, y top to bottom). A typical illustrated scene gives a list like:

| Element | Region | Recipe |
|---|---|---|
| long hair, loose ends | polygon around the strands, away from the face | `hair-sway` |
| sleeve and skirt hem | polygon over the free-hanging cloth | `cloth-sway` |
| chest and shoulders | soft ellipse | `breathing` |
| lake surface | rect below the horizon | `water-ripple` |
| clouds | rect over the sky | `drift` (a flow map) |
| tree crown | polygon over the leaves | `foliage-sway` |
| lanterns | one soft ellipse each | `glow-pulse` |
| eyes | tight ellipse per iris | `eye-life` |

`wpforge recipes` lists every recipe with what it is for; `wpforge recipes <id>` gives values, mask advice and the
reason. Three different motions plus one light is where a scene starts to read as alive; strong ones go well past it.

### Step 2: one mask per element

A mask is what turns "the whole picture wobbles" into "her hair sways". Describe it as shapes:

```
wpforge mask my_scene hair --shapes '[
  {"type": "polygon", "points": [[0.41,0.22],[0.47,0.20],[0.52,0.55],[0.44,0.62],[0.38,0.50]], "feather": 0.015},
  {"type": "gradient", "x0": 0.45, "y0": 0.22, "x1": 0.45, "y1": 0.60, "op": "mul"}
]'
```

It writes the mask and an overlay picture: what stays in colour is covered, grey is untouched, and the same 0..1 grid is
drawn on it. **Open the overlay.** If the face is in colour, the mask is wrong; read the corrected numbers off the grid
and run it again (same name overwrites).

Shapes: `polygon` (`points`), `ellipse` (`cx`, `cy`, `rx`, `ry`, `rot`), `rect` and `gradient` (`x0`, `y0`, `x1`, `y1`);
each takes `value`, `feather` and `op` (`add`, `sub`, `mul`). Windows shells eat the quotes of inline JSON: write the list
to a file and pass `--shapes @hair.json`. Names are stored in lower case with underscores; the report's `use` field is the
exact one.

Mask craft:

- **Stay off hard edges.** A warp that crosses a face outline, a horizon or a window frame tears it. Keep the mask
  inside the soft part and feather it (`"feather"`, as a share of the image width; 0.01 to 0.05).
- **Anchor with a gradient.** Things attached at one end move most at the free end. A `gradient` with `"op": "mul"`
  from the attached end (0) to the free end (1) does that: hair roots still, tips moving; cloth still at the waist.
- **Distance is a value.** Far things move less. Give a distant tree or the far shore `"value": 0.3`, a near one 1.
- **One mask per direction.** Hair falling left and hair falling right want two masks and two effects with
  different `direction`.
- **Flow needs a flow map.** `drift` (clouds, rivers, smoke) reads direction from the texture:
  `wpforge mask my_scene clouds --flow 180 --shapes '[...]'` (0 = right, 90 = up), then
  `--texture flowmask=masks/clouds`. Leave a margin: flow pulls pixels across the mask edge.
- **A painted or segmented mask works too.** `wpforge mask my_scene hair --image hair_mask.png` takes any PNG whose
  red channel is the mask, so output from a segmentation model or a paint tool drops straight in.

### Step 3: add the motions

When the providers are installed (`wpforge ai status`), the main subject's mask does not have to be hand-drawn:
`wpforge segment my_scene fg` mattes the salient foreground into `masks/fg` (look at the PNG it reports;
`--model anime` for illustration). It covers one main subject well and landscapes badly - a near-empty matte
(coverage under 0.2%) is the model telling you to go back to shapes for that region. Depth is the landscape
tool, in Step 5.

```
wpforge add-effect my_scene picture hair-sway --mask masks/hair
wpforge add-effect my_scene picture water-ripple --mask masks/lake --set ripplestrength=0.08
wpforge add-effect my_scene picture drift --texture flowmask=masks/clouds
```

A recipe id fills in tuned values; `--set key=value` overrides one. `wpforge effects <name>` shows every value of
the underlying effect with its default and range. Effects on a layer run in the order they were added: warps first,
light (pulse, rays) after, film grain last.

Small motions use the stock effects above (`breathing` is `shake` on a small region; a jiggle is the same at higher
speed, see the plan's `motion_rubric`). A large soft mass
that hangs and swings from one attachment (breasts, a belly, a heavy bag, a hanging lamp) needs more than a wave: the
stock warps either barely move it or drag the background along. Write a project-local effect instead
(`wpforge recipes hanging-mass-swing`): rotate the source back about the anchor by an angle that grows toward the tip
(smoothstep), lag the phase toward the tip, add a decaying rebound at each reversal, and composite the warped region
(alpha from a control map sampled at the source uv) over a clean plate whose hole is filled by mirroring the
background row by row. 50-110 px of tip travel at 1080p reads as weight; the silhouette stays crisp and nothing behind
it smears. Prove it with `capture` and `sweep` and look at the silhouette on the sheet.

### Step 4: air and light

```
wpforge add-particles my_scene dust --x 1300 --y 500
wpforge add-particles my_scene fog-low --x 960 --y 950 --set alpha=0.25
wpforge add-effect my_scene picture glow-pulse --mask masks/lantern
```

Positions are canvas pixels from the top-left. Put particles where the picture gives them a reason: dust in the
shaft of light, fog on the water, embers above the fire. Keep them faint (alpha under 0.5) and slow; a few layers of
faint particles beat one loud one.

### Step 5: depth (optional)

- Whole-scene: `wpforge scene-set my_scene camerashake=true camerashakeamplitude=0.2 camerashakespeed=1` gives a slow
  handheld drift. It moves every pixel slightly, which also helps OLED panels.
- Anything that moves the camera or the picture needs overscan first, or the canvas edge shows as a black bar:
  `wpforge set-layer my_scene picture --scale-by 1.04`. `scene-set` warns and `review` checks it (`edges`).
- A moving camera is not a substitute for motion in the picture. It changes every pixel, so the numbers look alive
  while the hair, water and light may be dead: check the regions with `capture --still-camera`.
- Mouse parallax needs layers at different depths: `scene-set cameraparallax=true cameraparallaxamount=0.5
  cameraparallaxmouseinfluence=0.5`, and layers added with `--parallax` (background 0.3, subject 0.6, particles 1).
  Scale the background a few percent past the canvas so its edge never shows.
- A single picture can fake depth with the `depth-parallax` recipe and a depth map (white = near). With the
  AI providers installed (`wpforge ai status`, one-time `wpforge ai setup`), `wpforge depth my_scene` generates
  that map from the picture itself (Depth-Anything-V2-Small; near = bright is WE's own convention - its output
  correlates 0.979 with the depth map WE ships for its depthparallax preview) and writes `materials/depth.tex`:
  `wpforge add-effect my_scene picture depthparallax --texture depth=depth`. Look at the PNG before trusting it;
  the pointer response itself is not capture-provable, like other cursor reactions.
- On a photo with a near subject against a far background (a figure in front of a wall), `depthparallax` can zoom
  the whole frame and smear a band along the subject's silhouette, where the depth jumps. Check the capture sheet
  at the silhouette. When it tears, use real layers (`cut --fill`, below) for the depth, or turn the depth map into
  a normal map and use it only for lighting (a key light that moves, a specular sweep): that reads as 3D without
  moving any pixel across a depth edge.
- Real layer separation looks best. `wpforge cut my_scene crab --shapes @crab.json --fill` lifts an object onto its
  own layer in place and patches the hole from its surroundings (good on plain ground: sand, sky, wall, water). For a
  large subject over a busy background, paint the hole in an image tool and `add-image` the fixed picture. Then give
  the layers different depths: `set-layer my_scene crab --parallax 0.7`.

### Step 6: prove it by looking

```
wpforge capture my_scene --preview
```

renders real frames in a Wallpaper Engine window (the desktop wallpaper is not touched) and writes:

- `sheet.jpg`: all frames side by side. Does anything tear, smear or look like jelly? Is any motion too loud?
- `motion.jpg`: the first frame with everything that moved tinted. Is the motion where you meant it? Are large
  areas dead?

With camera shake or parallax on, also run `wpforge capture my_scene --still-camera`: it renders a copy with the
camera held still, so the motion map shows what each mask really moves.

Then `wpforge review my_scene` for the level (draft, alive, showpiece) and the to-do list. `review` lays every mask
over the capture and reports the share of its region that changed (`regions_move`): a mask at 0% sits on the wrong
thing or its effect is too weak to see. Fix, capture, look again.
`wpforge sweep my_scene` watches a longer stretch before release.

## 4. Typical failures and their fixes

| What you see | Cause | Fix |
|---|---|---|
| The whole picture wobbles | effect without a mask | `mask`, then `remove --effect <id>` and add it again with `--mask` |
| A face or an edge tears | mask crosses a hard edge | pull the mask inside, raise `feather` |
| Motion looks like jelly | strength too high or scale too small | halve `strength`; raise `scale` (finer waves: waterwaves runs `sin(position*scale)`) |
| Hair moves at the scalp | no anchor | add a `gradient` with `"op": "mul"` from roots to tips |
| Nothing visibly moves | strength too low for the region size, or the mask is nearly empty | check the mask overlay and `covered`; raise strength a third at a time |
| `shake` or `waterflow` moves nothing at any strength | they push pixels along a flow map; an opacity mask alone gives them no direction | `add-effect ... --mask masks/<name> --flow <degrees>` builds the flow map from the mask (recipes `breathing`, `drift` do it) |
| Parts of a portrait picture never show up in the frames | a capture window of another shape than the canvas | leave `--width/--height` out: the window takes the canvas's shape |
| Effect silently missing | stock effect files not in the project (hand-edited scene) | `add-effect` copies them; `validate` reports it |
| Capture fails with `Uncaught ...Error` | a script threw | the message has line and column of the script |
| Borders show the clear colour | layer does not cover the canvas, or parallax moves it too far | `--fit cover`, scale a few percent up |
| Looks busy | everything moves at the same speed | vary speeds and directions; remove one motion |

## 5. Cost

Every effect on a full-canvas layer is at least one full-screen pass; `blur`, `godrays` and `depthparallax` are
several. Three of those is where `review` starts to ask; what they really cost on a card is the GPU change `capture`
reports with and without them. Texture memory stays under about 300 MB (the official guide's figure; a 3840x2160 picture
is 32 MB), particles in the low thousands unless a capture says more is fine. People run wallpapers all day
next to games: light is a feature. `capture` reports GPU load from `nvidia-smi` (an idle sample before the window
opens, then the mean, peak and change while it renders). The numbers are machine-wide: a high idle sample means
something else is using the GPU, and the change is the figure to compare between versions of a scene.

## 6. Interaction and small games

One SceneScript drives one property of one layer (or one effect value). The engine calls the functions the script
exports: `update(value)` every frame, `cursorClick(event)` on a click, and so on. Scripts share state through the
global `shared` object, which is how a click on one layer changes another.

```
wpforge scripts                      # the library
wpforge scripts cursor-follow        # options and full source of one
wpforge add-script my_scene firefly origin cursor-follow --set smooth=2
```

| Want | Script | Bind to |
|---|---|---|
| floats, rocks, turns | `bob`, `sway`, `spin` | origin, angles |
| follows or leans toward the mouse | `cursor-follow`, `cursor-lean` | origin |
| can be dragged, grows on hover, pops on click | `drag`, `hover-grow`, `click-pop` | origin, scale |
| a click switches another layer on and off | `click-toggle` | visible (of the button layer) |
| glows in a rhythm or flickers | `pulse` | alpha, or an effect value with `--effect <id>` |
| beats with the music | `audio` | alpha, scale, or an effect value |
| appears at night | `night-only` | alpha |
| clock, date | `clock`, `date` | text (of a text layer from `add-text`) |
| a catch-the-thing game with a score | `click-target` + `counter` | origin, text |

Interaction on a single picture, cheapest first (`wpforge recipes cursor-light` and friends print the commands):

- **A light that follows the mouse**: `add-light` makes a soft additive glow layer, `cursor-follow` moves it. No art
  needed, works on any picture. The same light with `pulse`, `audio` or `night-only` on `alpha` is a lamp, a beat
  or an evening mood.
- **The picture leans against the mouse**: overscan (`set-layer --scale-by 1.04`), then `cursor-lean` on `origin`.
- **Things you can poke**: `cut` an object onto its own layer, then `click-pop`, `hover-grow`, `drag` or `bob`.
- **HUD**: `add-text` + `clock` / `date` / `counter`, always with a checkbox (`add-property --bind <layer>.visible`).

A small game is three pieces: something to click (`click-target` on a sprite layer), a number in `shared` that the
click raises, and a text layer showing it (`counter`, which can remember the score between sessions). From there the
pattern scales: more targets sharing one counter, a `click-toggle` to start or pause, a timer in your own script.

When the library runs out, copy a source (`wpforge scripts <id>`), change it, and pass the file:
`wpforge add-script my_scene layer origin my_script.js`. The API is in `wpforge facts scenescript`. Rules that keep
scripts healthy:

- Movement times `engine.frametime`, never a fixed step per frame.
- Keep your own clock (`t += engine.frametime`); `engine.runtime` rolls over.
- Register audio buffers once at the top of the script, not inside `update`.
- The wallpaper must look alive untouched. Interaction is a reward, not a requirement.
- On OLED, a HUD that sits still for hours burns in: keep it dim, small, or let it drift (`bob`).

`capture` compiles and runs every script and fails on a thrown error, so `update`-driven behaviour is proven.
Cursor and click reactions and audio response are not exercised by a capture; say so when reporting, and let a person
try them.

Give people control with settings: `wpforge add-property my_scene show_snow --label "Snow" --bind snow.visible`
adds a checkbox; sliders can drive effect values and script options
(`--type slider --bind picture.effect12.strength`).

## 7. OLED and the two gate profiles

- `scene` (default with `--image`): the capture must render and show life (at least 10% of the picture changing).
  For lit pictures.
- `oled` (default for templates): true black share, average picture level, motion and static bright area. For
  panels where black pixels are off. An image scene can opt in with `--profile oled` when the picture is mostly
  black; then keep bloom off and let effects fade to exact zero.

## 8. Studying and editing existing scenes

```
wpforge study <scene.pkg | project folder | Workshop id you are subscribed to> --textures
```

reports the layers, each effect with its values and whether it is masked, particles with their overrides, scripts
and what they use, and decodes the textures so you can open the masks and see how they were painted. Read a few
scenes you admire this way before building: the recipe is always the parts in section 1, and the craft is in how
small and how well masked they are. Learn the technique; make your own pictures.

To improve a project you own: `wpforge layers`, `wpforge review`, then the same commands as above. Puppet-warp
layers (bones, `.mdl`) are read but not written by the forge; rig those in the Wallpaper Engine editor.

## 9. What the forge does not prove

Long-run behaviour on the desktop, multi-monitor layouts, performance over hours, cursor and audio reactions, and
whether it is beautiful. The first four need a person; the last one needs you to look at `sheet.jpg`.
