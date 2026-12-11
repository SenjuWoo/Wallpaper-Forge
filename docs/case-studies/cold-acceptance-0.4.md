# Case study: what small models stumbled on (cold acceptance runs for 0.4.0)

Two smaller models were each given one still picture and only the agent skill file, and asked for a living scene.
What they hit, and what the forge does about it now.

| What happened | Cause | What changed |
|---|---|---|
| "Breathing" never moved, at any strength, in both runs | `shake` pushes pixels along a flow map; its mask slot is a time offset. A mask alone gives it no direction | `add-effect ... --mask` builds the flow map for flow-driven effects (`--flow <degrees>`), and says so; without one it says nothing will move |
| Nobody noticed the dead region; the numbers looked fine | whole-picture motion numbers hide a dead mask | `review` lays every mask over the capture and reports the share of its region that changed (`regions_move`) |
| Camera shake took motion coverage from 0.23 to 0.98 | a moving camera changes every pixel | `capture --still-camera`; the coverage hint says a camera does not add life; `review` asks for the still capture |
| Black bars at the edges with parallax or shake | the picture exactly covered the canvas | `set-layer --scale-by 1.04`; `scene-set` warns; `review` checks `edges` |
| A portrait picture failed the gate: masks at the top and bottom were never in the frames | the capture window was always 16:9 and showed a cropped middle | the window takes the canvas's shape; another shape is allowed and reported as cropped |
| `--mask masks/body-left` failed with "texture does not exist" | names are stored as `body_left` | names are accepted as typed; the error lists the masks that exist |
| Sparkle looked like white speckle | recipe had no values | tuned values in the recipe |
| No way to add interaction to a single picture | everything was one layer | `add-light` (a glow that follows the cursor), `cut --fill` (lift an object onto its own layer), interaction recipes |
| Three tries to place a mask | the overlay tint was hard to read and had no coordinates | the overlay keeps the masked part in colour, greys the rest and carries the 0..1 grid |

Numbers from the runs: 29 and 39 tool calls from picture to final review. Not covered by either run: cursor and click
reactions (a capture cannot drive the mouse), and whether mask placement is tasteful, which stays a matter of looking
at the sheet.
