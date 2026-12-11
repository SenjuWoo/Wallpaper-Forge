# Quality assessment

How good the current version really is, scored from evidence. "Done" means the
tasks are finished; this file says whether the result is good. Re-assess after
every release or any change that touches what is scored here.

Version: 0.7.2
Commit: 871cac7
Date: 2026-12-11
Assessor: 0.7.2 re-assessment by the session that made it. 0.7.2 only moves the write-ups to `docs/case-studies/`, rewords the inbox docs and updates two path lists in tests; no code path changed. Re-run on 871cac7: `python -I tests/run_tests.py` 100 OK, `wpforge verify --quick` ok, `gen_docs --check` exit 0, CI green. Not re-run: full verify with live renders. The scores below carry the 0.7.0 owner-audit evidence: the session that ran the 0.7.0 owner audit, from runs measured in that session (two full verifies with four live template renders, real-time captures and sweeps of the new templates with their sheets looked at, a marked-picture rotation capture, from-zero `ai setup` with a freeze diff, byte-identity of the PNG decoder on 1054 real files, an independent verifier pass, a data-and-scripts audit with a hostile-option script harness, a live minimise-during-capture run), not from memory of writing it
Verdict: usable-with-gaps
Bar: a forge where any agent builds, render-proves and packages a Wallpaper Engine scene quickly and well, with every claim backed by a real engine frame

| Dimension | Score | Evidence |
|---|---|---|
| Works as asked (every requested feature, end to end) | 5 | cmd: wpforge verify (full) exit 0, failures [] at ff6b0df (twice), 14c46c3, 7a66d1c and 91a2737 (the tag), four templates rendered live; cmd: python -I tests/run_tests.py 99 OK; run: set-layer --angle 90 capture shows a 90 degree counter-clockwise turn of a marked picture; run: segment coverage 0.0222 from the runner equals the old count |
| Output quality (look, feel, sound, craft against the bar) | 3 | seen: oled-starfield and neon-geometry sheets (dense starfield with warp streaks and a meteor; clean neon tubes), both pass the full OLED gate live; the first starfield draft was rejected by eye (nearly empty) and fixed; image-scene quality still rests on the 0.5.0 cold run that reached alive, not showpiece |
| Robustness (errors, edge cases, bad input, other mods/apps) | 4 | cmd: 18 regression tests (`Regressions07`), each reproducing a 0.7.0 defect; the first 8 measured failing on 0.6.0, the script harness yields NaN on the old scripts and finite values now; run: pop-out minimised mid-capture is restored and the capture completes; verifier probes (nan/inf, malformed bindings, 720 synthetic PNGs) all pass after its three notes were fixed; run: helper timeout reported with window closed; weak spot: two captures rendered blank or still frames while other heavy jobs ran (cause unproven: load suspected, the GPU probe was on in both and is not ruled out; not reproduced in 8 quiet runs, 3 of them with the probe off) |
| Code and data health (structure, no dead or copied leftovers) | 4 | seen: numeric argument types in one place (core), bindings walked by one function, GPU probe self-contained; cmd: verify payload checks exact pins, duplicates and rubric_from; recipes corrected against the stock waterwaves shader source; cmd: gen_docs --check exit 0 |
| Install, docs and packaging (a stranger can use it) | 4 | cmd: verify --quick checks version mirrors and command reference; CI's Windows launcher step now really runs (call fix reproduced locally); SECURITY lists every program started and place written; docs updated (README, AGENTS, SKILL, PLAYBOOK, TEMPLATES, THIRD-PARTY); v0.7.0 asset hash-checked, template folders present, `Install.ps1` exit 0, fresh-shell `--version` 0.7.0 and doctor ok (STATE.md Release evidence) |
| Evidence (what was really run or seen, not assumed) | 4 | cmd: ai setup from an empty root exit 0 in 113 s, pip freeze identical to the proven venv; cmd: PNG decoder byte-identical on 1054 real + 120 synthetic files, 1403 s -> 135 s; run: GPU probe live on an RTX 4080 SUPER (idle and delta) |

Scores: 1 broken, 2 works in part, 3 works with clear gaps, 4 good with small
gaps, 5 matches the bar. A 4 or 5 needs evidence from running, seeing or
comparing the result, not from reading the code. The verdict can be no better
than the lowest score allows.

## Weakest points
- Image-scene output quality is proven only up to alive on a cold run; showpiece on a fresh brief is unmeasured.
- Two blank or frozen captures happened during heavy parallel jobs; the cause is unproven (load suspected, GPU probe
  not ruled out; a minimised pop-out is now ruled out as a cause of blank frames, it is restored). Nothing retries
  automatically.

## Not checked
- Cursor, click and audio reactions, multi-monitor and long desktop runs; whether a script bound to `angles` receives
  degrees or radians in the engine (spin, sway).
- GPU probe on a machine without an NVIDIA driver (unit test only); AI constraints on any platform other than Windows / Python 3.14.
- Segment matte quality on a portrait or anime subject.

## Next to raise the score
- Repeat the cold small-model image-scene run with the current skill and record whether it reaches showpiece.
- Detect an all-black or frozen frame set in capture and re-ask once when the idle GPU sample is high.
