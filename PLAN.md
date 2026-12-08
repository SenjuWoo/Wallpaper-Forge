# PLAN - Wallpaper Forge 0.7.0 (owner audit: fixes, GPU probe, two templates)

Goal: re-verify every claim of 0.6.0, fix what is broken or untrue, make the slow paths fast, and add the
features with the best value per risk: a GPU load probe in `capture` and two OLED templates. Earlier plans are in
Git history (`git show v0.6.0:PLAN.md` holds the 0.6.0 AI-provider plan and the 0.5.0 audit appendix).

| ID | Task | Status | Depends on | Verify | Evidence |
|---|---|---|---|---|---|
| B1 | Screen lock silently off: `capture.lock_tool()` and `Install.ps1` read the bundle path with `^- This bundle:`, the machine map now writes `- This bundle (<bundle> below): <path>`; also try `%LOCALAPPDATA%` bundle | pending | - | cmd:wpforge doctor (tools.machine_lock true) | - |
| B2 | `set-layer --angle` writes degrees into scene.json `angles`, which holds radians (stock scenes: 3.142, 0.05236) | pending | - | cmd:wpforge capture <proof project> | - |
| B3 | `validate` passes a project whose sound file or text-layer font is missing (project or engine assets) | pending | - | cmd:python -I tests/run_tests.py | - |
| B4 | `validate` checks user-property bindings only on effect values; any other `{"user": ...}` (layer props, effect visible, script options, particle overrides; string or `{"name":...}` form) to an unknown property passes | pending | - | cmd:python -I tests/run_tests.py | - |
| B5 | `review` "picture" check fails when the cover layer's scale is wrapped by a script or user binding | pending | - | cmd:python -I tests/run_tests.py | - |
| B6 | `ai setup` pins 4 top-level packages; 26 transitive ones (numba, llvmlite, scipy, scikit-image ...) float: pin the proven set as constraints | pending | - | cmd:wpforge ai setup (fresh WPFORGE_AI_ROOT) | - |
| B7 | Zero/negative `--frames --interval --wait --period --size --step` crash as "forge defect" (`sweep --frames 0`: ZeroDivisionError): usage errors | pending | - | cmd:python -I tests/run_tests.py | - |
| B8 | `grid <project>` with no image layer: StopIteration reported as a forge defect | pending | - | cmd:python -I tests/run_tests.py | - |
| B9 | AGENTS.md never got the 0.6.0 AI providers (`ai`, `depth`, `segment`, `aiprov.py`) | pending | - | file:AGENTS.md | - |
| F1 | `capture`: a PowerShell helper past its budget raises TimeoutExpired unhandled (generic defect, pop-out may stay open) | pending | - | cmd:python -I tests/run_tests.py | - |
| F2 | `we.log_tail_before` drops the first line even when it read from byte 0 (known-instance set can miss an id) | pending | - | cmd:python -I tests/run_tests.py | - |
| F3 | `Install.ps1` verdict table has no exit 2 (prints an empty verdict) | pending | B1 | cmd:powershell -File Install.ps1 | - |
| S1 | `segment` decodes the full matte with the pure-Python PNG decoder to count coverage (1.65 s per 1080p RGB measured): the runner reports coverage (same >128 threshold); faster `read_png` only if a real frame shows a gain and bytes stay identical | pending | B6 | cmd:wpforge segment <image> | - |
| S2 | `review` reads every whole .tex to get its header (`_texture_mb`): read the header only | pending | - | cmd:python -I tests/run_tests.py | - |
| U1 | `_ai_target` unused argument and dead tuple slot; `grid` resolves the project twice | pending | B8 | cmd:python -I tests/run_tests.py | - |
| N1 | GPU load probe in `capture`: nvidia-smi samples before and during the run (machine-wide, delta reported); absent tool = field says so | pending | F1 | cmd:wpforge capture <project> | - |
| N2 | Template `oled-starfield`: parallax starfield with slow drift and twinkle on true black | pending | - | cmd:wpforge verify | - |
| N3 | Template `neon-geometry`: slowly turning thin neon rings/polygons on true black | pending | - | cmd:wpforge verify | - |
| R1 | Docs (README, AGENTS, SKILL, PLAYBOOK, TEMPLATES, COMMANDS), version 0.7.0, CHANGELOG, STATE, QUALITY | pending | all above | cmd:wpforge verify | - |
| R2 | Release 0.7.0: verifier pass, full verify on the tagged tree, push, CI on the exact SHA, alerts, tag, asset hash, install, doctor | pending | R1 | cmd:gh run list --commit <sha> | - |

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
- B1: `doctor` reports `machine_lock: false`; MACHINE-MAP line is `- This bundle (<bundle> below): Z:\...`;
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
