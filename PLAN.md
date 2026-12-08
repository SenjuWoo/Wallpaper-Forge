# PLAN - Wallpaper Forge 0.7.0 (owner audit: fixes, GPU probe, two templates)

Goal: re-verify every claim of 0.6.0, fix what is broken or untrue, make the slow paths fast, and add the
features with the best value per risk: a GPU load probe in `capture` and two OLED templates. Earlier plans are in
Git history (`git show v0.6.0:PLAN.md` holds the 0.6.0 AI-provider plan and the 0.5.0 audit appendix).

0.7.0 shipped (`v0.7.0` @ 91a2737). Every row (B1-B9, F1-F4, S1-S2, U1, N1-N3, V1, A1-A4, R1-R2) is complete; the
table with each row's `cmd:<command> @ <sha> exit=<n>` evidence is `git show eb6da97:PLAN.md`. Open work: STATE.md
NEXT ACTION.

| ID | Task | Status | Depends on | Verify | Evidence |
|---|---|---|---|---|---|

## Decisions (audit 2026-12-08)

Baseline @ 9922b47 (Wallpaper Engine 2.8.52, Python 3.14.10, Windows 11), measured this session:
`python -I tests/run_tests.py` 81 OK in 3.46 s; `wpforge verify --quick` exit 0, 0.2 s; full `wpforge verify` exit 0,
`failures: []`, 38.9 s wall (renders 20.6 s + 15.7 s, tests 2.2 s); `--help` 0.134 s, `doctor` 0.221 s,
`capabilities --brief` 0.134 s / 8787 bytes; tracked files 904372 bytes; `.git` 1.6 MB; GitHub: 0 issues, 0 PRs,
CI + CodeQL green on 9922b47, Dependabot / code-scanning / secret-scanning alerts 0 / 0 / 0.

Reproduced (scratch script, in-process CLI):
- B2: `set-layer p picture --angle 45` stores `0.00000 0.00000 45.00000`; stock scenes store radians
  (`3.142 0.425 3.142`, `0.00000 0.05236 0.10472` = 3 and 6 degrees). `add-particles` already converts.
- B3: sound layer whose `sounds/a.ogg` was deleted: `validate` exit 0, errors [].
- B4: picture layer `visible: {"user": "nope", "value": true}`: `validate` exit 0, errors [].
- B5: `add-script p picture scale pulse` then `review`: check `picture` pass false (scale is a dict; `covers()`
  parses `str(dict)`).
- B7: `sweep p --frames 0`: exit 1 `ZeroDivisionError ... this is a forge defect`.
- B8: `grid p2` (template project): exit 1 `StopIteration ... this is a forge defect`.
- B1: `doctor` reports `machine_lock: false`; MACHINE-MAP line is `- This bundle (<bundle> below): <path>`;
  `machine_lock.py` exists under that bundle's TOOLS. Every capture since the map format changed ran unlocked.
- B6: provider venv `pip freeze` lists 30 packages; `data/ai-providers.json` pins 4.
- S1: `tex.read_png` of a 1920x1080 RGB PNG: 1.65 s (filter-0 rows; real images to be measured).
Read, not defects: `pkg.unpack` path checks; `texdecode` bounds; `EnginePath` junction; capture log attribution;
`prune` scope. Duplicate header readers `tex.info` / `texdecode.header` serve different output contracts: left.
Python 3.10 is past end of life but nothing needs newer and CI proves it: floor kept.
Second opinion (local backroom model, 2026-12-08): no new defect class; agreed on the ranking; asked that the GPU probe
degrade cleanly without NVIDIA tools and that unit handling be checked across inputs (only `set-layer --angle` is wrong).

## Assumptions
- Constraints (exact versions of the whole proven provider set) are the right strength for the AI venv: PyPI files of a
  version do not change, and a hash lock would fail on platforms whose wheel set differs. Proven on Windows / Python 3.14.
- GPU numbers are machine-wide (other programs count); the report gives the idle sample before the window opens and
  the delta, never a per-wallpaper claim.

## Risks
- New `validate` errors (B3, B4) make `bump` and `package` refuse projects that passed before: every project in
  `myprojects` and the unpacked Workshop scenes are validated before and after, and any flip is inspected.
- Each new template adds a live render to `verify` (about 18 s each).
