# Quality assessment

How good the current version really is, scored from evidence. "Done" means the
tasks are finished; this file says whether the result is good. Re-assess after
every release or any change that touches what is scored here.

Version: 0.6.0
Commit: 8679dfd05f23
Date: 2026-12-06
Assessor: the session that shipped 0.6.0, from runs measured in that session (full verify with live renders, depth correlation against WE's own shipped depth map, segment proof project, from-zero `ai setup`, Install.ps1 -WithAi, release asset download + hash check), not from memory of writing it
Verdict: usable-with-gaps
Bar: a forge where any agent builds, render-proves and packages a Wallpaper Engine scene quickly and well, with every claim backed by a real engine frame

| Dimension | Score | Evidence |
|---|---|---|
| Works as asked (every requested feature, end to end) | 5 | cmd: python -I tests/run_tests.py 81 OK at 0.6.0; cmd: wpforge verify (full) failures [] with both templates rendered live; run: depth/segment proof project captured clean (STATE.md Evidence 0.6.0); run: `ai setup` from an empty root installed venv+pins+3 hash-checked models and probed ok |
| Output quality (look, feel, sound, craft against the bar) | 3 | run: 0.5.0 cold small-model session (skill file only) reached alive in 25 calls and stopped below showpiece on a narrow brief; its friction points were fixed but the run was not repeated (STATE.md); the 0.6.0 proof project reached alive by review with depth+masked motion, but that is a plumbing proof, not a cold quality run |
| Robustness (errors, edge cases, bad input, other mods/apps) | 4 | cmd: missing AI provider is exit 3 JSON naming the fix, stderr empty (test AiProviders); cmd: model hash mismatch aborts setup and deletes the bad file (aiprov._download); cmd: 0.5.0 audit fuzzed readers and launcher isolation (PLAN.md appendix U1/U3) |
| Code and data health (structure, no dead or copied leftovers) | 4 | seen: providers isolated behind aiprov.py + runner subprocess, core imports nothing third-party; cmd: verify payload now also checks the AI pins file and shipped runner; cmd: offline suite green at 0.6.0 |
| Install, docs and packaging (a stranger can use it) | 4 | run: Install.ps1 -WithAi exit 0 (tests, skill into claude/agents/Hermes profiles, doctor ok, providers ready); run: release zip downloaded and `sha256sum -c` OK, receipt names the release commit, no weights/venv inside (STATE.md Release evidence 0.6.0) |
| Evidence (what was really run or seen, not assumed) | 4 | cmd: depth output correlates 0.9794 with WE's own shipped depth map on the same picture; run: from-zero setup, fresh-shell doctor/ai status, full verify with live renders, CI+CodeQL green on the exact release commit, alerts 0/0/0 (STATE.md) |

Scores: 1 broken, 2 works in part, 3 works with clear gaps, 4 good with small
gaps, 5 matches the bar. A 4 or 5 needs evidence from running, seeing or
comparing the result, not from reading the code. The verdict can be no better
than the lowest score allows.

## Weakest points
- Output quality is proven only up to alive on a cold run; showpiece on a fresh brief with the fixed skill (now including segment/depth) is unmeasured.

## Not checked
- Pointer-driven depthparallax direction (capture cannot move the pointer; the depth convention is proven against WE's shipped map instead).
- Segment matte quality on a portrait/anime subject (only a subject-less landscape was measured live: 0.47% coverage, as designed for a salient-object model).
- Cursor, click and audio reactions, multi-monitor and long desktop runs (carried from STATE.md).

## Next to raise the score
- Repeat the cold small-model run with the fixed skill (segment + depth included) and record whether it reaches showpiece.
