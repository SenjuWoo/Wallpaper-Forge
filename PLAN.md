# PLAN - Wallpaper Forge 0.4.0 (image scenes, trustworthy capture, study)

Goal: any agent, including a small model, can turn a still image (or an idea) into a living Wallpaper Engine scene of
Workshop-front-page quality: layered image, stock effects with masks, particles, light, properties - proven by real frames.

| ID | Task | Status | Depends on | Verify | Evidence |
|---|---|---|---|---|---|
| T1 | Capture identity: unique window title per run, `--title`, skip dead 0x0 windows, wait for the window, fail instead of scoring a foreign frame | complete | - | cmd:python -I tests/run_tests.py | cmd:python -I tests/run_tests.py @ 24bc345 exit=0 (63 OK); two live captures in parallel sessions no longer mix |
| T2 | Live experiment: hand-built image layer (embedded-PNG `.tex`), stock effect with mask, particle preset; record facts | complete | T1 | file:data/we-facts.json | file:data/we-facts.json @ 24bc345 (49 facts; image.layer, texture.tex_embedded, effect.stock_install verified by live render) |
| T3 | `tex`: engine-native embedded PNG/JPG container, R8 mask writer, decoder (LZ4, DXT1/3/5, RG88, R8, embedded) and `scene.pkg` unpack | complete | T2 | cmd:python -I tests/run_tests.py | cmd:python -I tests/run_tests.py @ 24bc345 exit=0 (tests/test_study.py: pkg, LZ4, DXT1/3/5, R8, embedded) |
| T4 | Catalogs generated from the installed assets: `effects` (params, ranges, mask slot, passes) and `particles` (presets, dependencies) | complete | T2 | cmd:wpforge effects foliagesway | cmd:wpforge effects foliagesway @ 24bc345 exit=0 |
| T5 | Scene authoring: `new --image`, `layer`, `fx`, `mask`, `particle` | complete | T3,T4 | cmd:wpforge capture <demo> | cmd:wpforge capture <scratch image scene> @ 24bc345 exit=0 (gate scene pass) |
| T6 | Gate profiles (`oled` / `scene`), validate per profile, `sweep` without PERIOD, contact sheet + motion map from `capture` | complete | T1 | cmd:python -I tests/run_tests.py | cmd:python -I tests/run_tests.py @ 24bc345 exit=0; live sweep of a scene without PERIOD exit=0 |
| T7 | Web and video projects in `validate` / `bump` / `package`; package exclude list | complete | - | cmd:python -I tests/run_tests.py | cmd:python -I tests/run_tests.py @ 24bc345 exit=0 (web project validates, package excludes) |
| T8 | `study`: unpack and summarise any scene (layers, effects and values, particles, scripts, textures); parameter magnitudes mined into `data/` | complete | T3 | cmd:wpforge study <pkg> | cmd:wpforge study <scratch project> @ 24bc345 exit=0 |
| T9 | Knowledge: playbook, recipes, routes, facts, skill, AGENTS, README; fix untrue doc lines | complete | T5,T6,T8 | cmd:python -I tools/gen_docs.py --check | cmd:python -I tools/gen_docs.py --check @ 24bc345 exit=0 |
| T10 | Cold acceptance: a smaller model builds a scene from a still using only the skill; fix what it stumbles on | complete | T9 | file:docs/lessons/cold-acceptance-0.4.md | file:docs/lessons/cold-acceptance-0.4.md @ 24bc345 (Sonnet 29 calls; Haiku: first run draft, after fixes a fresh run reached showpiece in 27 calls) |
| T11 | Release 0.4.0: tests, docs, version, changelog, push, checks on the exact SHA, alerts, tag, release, install, doctor | complete | T10 | cmd:gh run list --commit <sha> | cmd:gh run watch 47164785129 --exit-status @ fde906c exit=0; release run 47165179572 exit=0; zip sha256 verified; alerts 0; Install.ps1 + doctor ok |

## Decisions (audit findings, ranked by cost)

Baseline 2026-12-03 @ 3a411be: `python -I tests/run_tests.py` 34 OK; `wpforge doctor` ok (WE 2.8.52); `template-check` ok;
`gen_docs.py --check` exit 0.

Broken or untrue
- F1 `capture` can report `capture_ok=true` on frames of another wallpaper: fixed title `wpforge_capture`
  (`capture.py:164`), `Find` takes any visible window with that title, including a dead 0x0 one that makes `Grab` throw
  (`capture.py:40-53`). Four field reports.
- F2 No image route. Every strong scene studied (8 subscribed Workshop scenes unpacked) is image layers + stock effects
  with painted masks + particle presets; the forge writes only a procedural solid layer and `routes.json` says "use the
  editor".
- F3 OLED-only gates: `validate.py:55` errors on a non-black clear colour, the gate fails any lit illustration and
  `cli.py:197` then withholds `--preview`.
- F4 `validate.py:30` rejects `type: web|video`, so `bump` and `package` refuse the forge's own web lesson project;
  `routes.json` calls web out of scope.
- F5 `package` ships every non-hidden file (`project.py:201`): source art goes into the zip.
- F6 Docs untrue: the beach lesson says `true_black_ratio` counts pixels black in every frame, `oled.py:42` takes the
  minimum per-frame share (the 0.0 reading came from contaminated frames, F1); README "Status" still says 0.2.0 and omits
  `tex`.

Fragile
- F7 `capture` sleeps a fixed time, then waits 10 s for the window; a slow first compile reads as "window not found".
- F8 `tex image` pads to a power of two and stores raw RGBA (64 MB for 4000x4000) after a slow pure-Python PNG decode.
  Workshop and stock textures show the engine reads a PNG or JPEG stored as-is inside `TEXB0004` at any size.
- F9 No way to study a scene: `scene.pkg` and compressed `.tex` are opaque to the forge.
- F10 `sweep` needs `#define PERIOD`; image scenes have none.

Slow or untidy
- F11 No contact sheet or motion map although AGENTS.md tells agents to look at one.
- F12 `plan` has no still-image route; the skill has no decision path for image scenes.

Deferred on purpose: puppet-warp `.mdl` authoring (binary, editor-only); Workshop publishing (the user's action).

## Assumptions
- Windows-only for capture; the offline suite runs on Ubuntu too.

## Risks
- `g_Time` float precision after many days of uptime can make motion step; mitigated (phase divided before frac), not eliminated.
- PrintWindow capture of a window taller than the screen is clipped to the visible client area (reported in metrics).
