# Quality assessment

How good the current version really is, scored from evidence. "Done" means the
tasks are finished; this file says whether the result is good. Re-assess after
every release or any change that touches what is scored here.

Version: 0.8.3
Commit: 83decbd
Date: 2026-12-18
Assessor: the 0.8.3 dependency pass (rembg 2.0.93 -> 2.0.94 in the AI provider pins, constraints rewritten from the new pip freeze; no forge code changed), from runs on 83decbd: `python -I tests/run_tests.py` OK (115 tests), `wpforge verify --quick` failures [], `gen_docs --check` exit 0; `wpforge ai setup` into a fresh venv installed exactly the pinned set (pip freeze equals `pip` + `constraints`, nothing extra), no model was re-downloaded, and `segment` (general and anime) and `depth` on `docs/presentation/` images are byte-identical to rembg 2.0.93's. The scores below are unchanged and carry the earlier evidence that follows; the 0.8.3 release, install and doctor evidence is in STATE.md. 0.8.2: the 0.8.2 agent-guidance pass (AGENTS.md learning-loop rule and the skill's lesson routing; no forge code changed), from runs on 462dedd: `python -I tests/run_tests.py` OK (115 tests), `wpforge verify --quick` failures [], `gen_docs --check` exit 0. The scores below are unchanged and carry the earlier evidence that follows; the 0.8.2 release, install and doctor evidence is in STATE.md. 0.8.1: the 0.8.1 dependency pass (rembg 2.0.89 -> 2.0.93 in the AI provider pins; no forge code changed), from runs on 1940827: `python -I tests/run_tests.py` OK (115 tests), `wpforge verify --quick` ok with failures [], `gen_docs --check` exit 0; `wpforge ai setup` into a fresh venv installed exactly the pinned set (pip freeze equals `pip` + `constraints`, nothing extra), and `segment` (general and anime) and `depth` ran on `docs/presentation/` images, the general mattes byte-identical to rembg 2.0.89's on the same images. The scores below are unchanged and carry the 0.8.0 evidence that follows; the 0.8.1 release, install and doctor evidence is in STATE.md. 0.8.0 owner pass, from runs made in that pass on 5ed5d50 (4219b44, the released `v0.8.0`, adds only this file): at the release, on 4219b44, the gate re-ran green (115 tests, verify --quick failures [], gen_docs --check), CI (six legs) and CodeQL were green, alerts 0 / 0 / 0, the published zip passed `sha256sum -c` and matched a local rebuild by content, and `Install.ps1` plus `wpforge doctor` on this PC were ok with 13 of 13 skill copies matching. Earlier in the pass: `python -I tests/run_tests.py` OK (115 tests), `wpforge verify --quick` ok with failures [], `gen_docs --check` exit 0, `Install.ps1 -DryRun` and the real `Install.ps1` under Windows PowerShell 5.1 exit 0, `wpforge doctor` ok with 13 of 13 installed skill copies matching the checkout by content hash, `git archive` of the commit scanned for every documented file, `review` run on the six projects in myprojects before and after the region change. Not run in this pass: the full `wpforge verify` with live renders (Wallpaper Engine was not launched); render-tier scores carry the 0.7.0 owner-audit evidence (two full verifies with four live template renders, real-time captures and sweeps with sheets looked at)
Verdict: usable-with-gaps
Bar: a forge where any agent builds, render-proves and packages a Wallpaper Engine scene quickly and well, with every claim backed by a real engine frame

| Dimension | Score | Evidence |
|---|---|---|
| Works as asked (every requested feature, end to end) | 4 | cmd: python -I tests/run_tests.py 115 OK at 5ed5d50, including the new bind form on an effect value, the local-effect region count, the one-frame capture and the blank/frozen retry with the engine helper stubbed; cmd: wpforge verify --quick failures []; run: review on a real project with a four-channel local effect moved from alive (1 region) to showpiece (7 regions), matching the reporter's optical-flow count of separate motions; gap: capture changes not proven in a live render this pass (PLAN WPF-10) |
| Output quality (look, feel, sound, craft against the bar) | 3 | seen: (0.7.0) oled-starfield and neon-geometry sheets pass the full OLED gate live; the 0.8.0 craft additions (hanging-mass swing, depthparallax caveat, five-block timecode) come from rendered field projects, not re-rendered here; image-scene quality on a cold run still proven only to alive |
| Robustness (errors, edge cases, bad input, other mods/apps) | 4 | cmd: every usage error on the real process is one JSON object, stderr empty, exit 2, with error, fix and next (six argv shapes tested); `--help` of every command starts no action (tested); capture --frames 1 reports the gate instead of a TypeError; a blank or frozen grab is retried once, never looped, never with --keep-open; review reads unreadable masks as one region and says so |
| Code and data health (structure, no dead or copied leftovers) | 4 | seen: one usage-error path in `emit`, skill drift and setting checks in `verify.py` beside the other doctor checks, techniques kept out of the stock-effect recipe list so the engine check stays exact; cmd: gen_docs --check exit 0; cmd: verify payload checks technique fields |
| Install, docs and packaging (a stranger can use it) | 4 | cmd: Install.ps1 under Windows PowerShell 5.1 exit 0, doctor verdict ok, 13/13 skill copies match; cmd: test that every file AGENTS, README, CONTRIBUTING, STATE, RELEASE and the skill name is tracked (so in the `git archive` zip), plus the archive of 5ed5d50 scanned by hand; AGENTS.md is the one contract home with CLAUDE.md pointing at it; listings under 8 KB by default (tested); docs/RELEASE.md is the one release path; run: v0.8.0 published by release.yml, zip verified against SHA256SUMS and MANIFEST.json |
| Evidence (what was really run or seen, not assumed) | 4 | cmd: listing sizes measured (capabilities 4.9 KB, was 35 KB; facts index 6.1 KB, was 21.9 KB; effects 3.5 KB, was 10.7 KB); run: review before/after on six real projects; run: installer and doctor on this PC; gap: no live render in this pass |

Scores: 1 broken, 2 works in part, 3 works with clear gaps, 4 good with small
gaps, 5 matches the bar. A 4 or 5 needs evidence from running, seeing or
comparing the result, not from reading the code. The verdict can be no better
than the lowest score allows.

## Weakest points
- Image-scene output quality is proven only up to alive on a cold run; showpiece on a fresh brief is unmeasured.
- The capture retry and the one-frame fix are proven with the engine helper stubbed; the full verify with live
  renders was not re-run for 0.8.0.
- `regions_move` still measures a local effect's first mask texture's red channel only.

## Not checked
- Cursor, click and audio reactions, multi-monitor and long desktop runs; whether a script bound to `angles` receives
  degrees or radians in the engine (spin, sway).
- GPU probe on a machine without an NVIDIA driver (unit test only); AI constraints on any platform other than Windows / Python 3.14.
- Facts re-verified against the installed Wallpaper Engine 2.9.23 (they say 2.8.52; recipes are re-checked by verify).

## Next to raise the score
- Full `wpforge verify` with live renders and one `capture --frames 1` (PLAN WPF-10).
- Repeat the cold small-model image-scene run with the current skill and record whether it reaches showpiece (WPF-12).
