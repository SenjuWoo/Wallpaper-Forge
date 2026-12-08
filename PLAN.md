# PLAN - Wallpaper Forge 0.7.0 (owner audit: fixes, GPU probe, two templates)

Goal: re-verify every claim of 0.6.0, fix what is broken or untrue, make the slow paths fast, and add the
features with the best value per risk: a GPU load probe in `capture` and two OLED templates. Earlier plans are in
Git history (`git show v0.6.0:PLAN.md` holds the 0.6.0 AI-provider plan and the 0.5.0 audit appendix).

| ID | Task | Status | Depends on | Verify | Evidence |
|---|---|---|---|---|---|
| B1 | Screen lock silently off: `capture.lock_tool()` and `Install.ps1` read the bundle path with `^- This bundle:`, the machine map now writes `- This bundle (<bundle> below): <path>`; also try `%LOCALAPPDATA%` bundle | complete | - | cmd:wpforge doctor (tools.machine_lock true) | cmd:wpforge doctor @ ff6b0df exit=0 (tools.machine_lock true; was false at 9922b47) |
| B2 | `set-layer --angle` writes degrees into scene.json `angles`, which holds radians (stock scenes: 3.142, 0.05236) | complete | - | cmd:wpforge capture <proof project> | cmd:python -I tests/run_tests.py @ ff6b0df exit=0 (test_set_layer_angle_is_stored_in_radians); seen: live frame of a marked 800x400 picture turned 90 deg CCW; study of Workshop scenes reads stored radians as whole degrees |
| B3 | `validate` passes a project whose sound file or text-layer font is missing (project or engine assets) | complete | - | cmd:python -I tests/run_tests.py | cmd:python -I tests/run_tests.py @ ff6b0df exit=0 (test_validate_names_missing_sound_and_font_files) |
| B4 | `validate` checks user-property bindings only on effect values; any other `{"user": ...}` (layer props, effect visible, script options, particle overrides; string or `{"name":...}` form) to an unknown property passes | complete | - | cmd:python -I tests/run_tests.py | cmd:python -I tests/run_tests.py @ ff6b0df exit=0 (test_dead_user_bindings_are_reported_in_both_forms; 10 real projects re-validated, no flips) |
| B5 | `review` "picture" check fails when the cover layer's scale is wrapped by a script or user binding | complete | - | cmd:python -I tests/run_tests.py | cmd:python -I tests/run_tests.py @ ff6b0df exit=0 (test_review_reads_a_script_bound_scale) |
| B6 | `ai setup` pins 4 top-level packages; 26 transitive ones (numba, llvmlite, scipy, scikit-image ...) float: pin the proven set as constraints | complete | - | cmd:wpforge ai setup (fresh WPFORGE_AI_ROOT) | cmd:wpforge ai setup (empty WPFORGE_AI_ROOT, no pip cache) @ 6cb163b exit=0 (113 s; freeze identical; aiprov/data/runner unchanged to ff6b0df) |
| B7 | Zero/negative `--frames --interval --wait --period --size --step` crash as "forge defect" (`sweep --frames 0`: ZeroDivisionError): usage errors | complete | - | cmd:python -I tests/run_tests.py | cmd:python -I tests/run_tests.py @ ff6b0df exit=0 (test_zero_or_negative_numbers_are_usage_errors, nan/inf included) |
| B8 | `grid <project>` with no image layer: StopIteration reported as a forge defect | complete | - | cmd:python -I tests/run_tests.py | cmd:python -I tests/run_tests.py @ ff6b0df exit=0 (test_grid_without_an_image_layer_is_a_usage_error) |
| B9 | AGENTS.md never got the 0.6.0 AI providers (`ai`, `depth`, `segment`, `aiprov.py`) | complete | - | file:AGENTS.md | file:AGENTS.md (AI providers loop, aiprov.py, data/ai-providers.json, GPU probe) |
| F1 | `capture`: a PowerShell helper past its budget raises TimeoutExpired unhandled (generic defect, pop-out may stay open) | complete | - | cmd:python -I tests/run_tests.py | cmd:python -I tests/run_tests.py @ ff6b0df exit=0 (test_capture_helper_timeout_is_reported_and_the_window_closed; live: a 181 s budget overrun reported with closed=true) |
| F2 | `we.log_tail_before` drops the first line even when it read from byte 0 (known-instance set can miss an id) | complete | - | cmd:python -I tests/run_tests.py | cmd:python -I tests/run_tests.py @ ff6b0df exit=0 (test_log_head_is_kept_when_read_from_the_start) |
| F3 | `Install.ps1` verdict table has no exit 2 (prints an empty verdict) | complete | B1 | cmd:powershell -File Install.ps1 | cmd:powershell Parser::ParseFile Install.ps1 @ ff6b0df exit=0 (0 parse errors; verdict 2 mapped; full Install.ps1 run in R2) |
| S1 | `segment` decodes the full matte with the pure-Python PNG decoder to count coverage (1.65 s per 1080p RGB measured): the runner reports coverage (same >128 threshold); faster `read_png` only if a real frame shows a gain and bytes stay identical | complete | B6 | cmd:wpforge segment <image> | cmd:wpforge segment <1920x1080 png> @ ff6b0df exit=0 (coverage 0.0222 from the runner = old count; 1.77 s decode removed; read_png byte-identical on 1054 real + 120 synthetic PNGs, 1403 s -> 135 s) |
| S2 | `review` reads every whole .tex to get its header (`_texture_mb`): read the header only | complete | - | cmd:python -I tests/run_tests.py | cmd:python -I tests/run_tests.py @ ff6b0df exit=0 (texture scan 14.7 ms -> 0.8 ms on 58 MB, same 55.03 MB) |
| U1 | `_ai_target` unused argument and dead tuple slot; `grid` resolves the project twice | complete | B8 | cmd:python -I tests/run_tests.py | cmd:python -I tests/run_tests.py @ ff6b0df exit=0 |
| N1 | GPU load probe in `capture`: nvidia-smi samples before and during the run (machine-wide, delta reported); absent tool = field says so | complete | F1 | cmd:wpforge capture <project> | cmd:wpforge sweep <neon-geometry project> @ ff6b0df exit=0 (gpu: RTX 4080 SUPER, idle 7% / 6388 MB, mean 13.8%, peak 97%, delta +6.8% / +1897 MB, 116 samples; no-driver path unit-tested) |
| N2 | Template `oled-starfield`: parallax starfield with slow drift and twinkle on true black | complete | - | cmd:wpforge verify | cmd:wpforge verify @ ff6b0df exit=0 (render:oled-starfield gate pass, twice; capture black 0.952 APL 0.0022 motion 0.924) |
| N3 | Template `neon-geometry`: slowly turning thin neon rings/polygons on true black | complete | - | cmd:wpforge verify | cmd:wpforge verify @ ff6b0df exit=0 (render:neon-geometry gate pass, twice; capture black 0.865 APL 0.008 motion 0.896) |
| F4 | Found live: capture helper printed `"sheet":,` (PowerShell 5.1 ConvertTo-Json of $null is empty) when the sheet failed, discarding good frames | complete | - | cmd:wpforge verify | cmd:wpforge verify @ ff6b0df exit=0 (four live captures parse; null path proven in a PS 5.1 script: sheet null, error text kept) |
| V1 | Verifier notes: `inf` accepted by numeric types, `validate` crash on `{"user": [..]}`, `assert` as validation in `tex --size` | complete | - | cmd:python -I tests/run_tests.py | cmd:python -I tests/run_tests.py @ ff6b0df exit=0 (inf/nan and malformed-binding cases in Regressions07) |
| R1 | Docs (README, AGENTS, SKILL, PLAYBOOK, TEMPLATES, COMMANDS), version 0.7.0, CHANGELOG, STATE, QUALITY | complete | all above | cmd:wpforge verify | cmd:wpforge verify @ ff6b0df exit=0 (failures [], version mirrors 0.7.0, gen_docs --check ok; QUALITY.md current) |
| A1 | Data/scripts audit: CI Windows launcher lines ran without `call` (verify --quick through the launcher never ran) | complete | - | cmd:cmd /c "call wpforge.cmd verify --quick" | cmd:cmd /c ci_step.cmd (the CI step's two lines with call) @ 1e939b9 exit=0 (REACHED_END printed; without call the agent's repro never returned) |
| A2 | Data/scripts audit: library scripts NaN on hostile options (bob/sway/pulse seconds=0, audio fractional band sticks), add-script silent on out-of-range or unknown options, audio on scale shrinks to 30%, click-target wander 17% fast | complete | - | cmd:python -I tests/run_tests.py | cmd:python -I tests/run_tests.py @ 1e939b9 exit=0 (99 OK; hostile-option harness yields NaN/116.6 px on the 14c46c3^ scripts, finite/100 px now); cmd:wpforge capture recipetest @ 1e939b9 exit=0 (clock, bob, audio-on-scale ran, picture full size) |
| A3 | Data/scripts audit: waterwaves scale backwards in hair/cloth recipes, hud-clock vs OLED rule, half-default claim, fog-low stats, depth advice, facts addCombo/addColor, SECURITY/CONTRIBUTING/README claims, interactive rubric copy -> rubric_from | complete | - | cmd:wpforge verify | cmd:wpforge verify @ 91a2737 exit=0 (failures [], 92 s; at 14c46c3 the first run lost 3 renders to a minimised pop-out -> A4) |
| A4 | Found live: a pop-out minimised mid-capture (show desktop) fails the capture with "no client area" | complete | - | cmd:wpforge capture <project> | cmd:wpforge capture mintest --title wpf_min_test2 @ 1e939b9 exit=0 (pop-out minimised at 5.5 s, restored_from_minimised 1, 6/6 frames, black 0.866) |
| R2 | Release 0.7.0: verifier pass, full verify on the tagged tree, push, CI on the exact SHA, alerts, tag, asset hash, install, doctor | complete | R1 | cmd:gh run list --commit <sha> | cmd:gh run watch 48160936460 (ci) @ 91a2737 exit=0; CodeQL 3/3 green; alerts 0/0/0; cmd:gh run watch 48161346713 (release) @ v0.7.0 exit=0; cmd:sha256sum -c SHA256SUMS exit=0; cmd:Install.ps1 exit=0; cmd:wpforge doctor (fresh shell) exit=0 |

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
