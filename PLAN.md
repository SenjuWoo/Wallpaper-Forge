# PLAN - Wallpaper Forge 0.2.0 (first public release)

| ID | Task | Status | Depends on | Verify | Evidence |
|---|---|---|---|---|---|
| P1 | Public-safe docs (no machine paths), README with real frames, COMMANDS/TEMPLATES docs | complete | - | cmd:python -I tools/gen_docs.py --check | cmd:python -I tools/gen_docs.py --check @ 3a4704d exit=0 (CI step) |
| P2 | CI workflow (Windows + Ubuntu, 3 Pythons), release workflow, Dependabot, templates | complete | P1 | cmd:gh run list --commit <sha> | cmd:gh run watch 47047062677 @ 3a4704d exit=0 |
| P3 | Public repository, push, CI green on the exact SHA | complete | P2 | cmd:gh run list -R SenjuWoo/Wallpaper-Forge --commit <sha> | cmd:gh run watch 47047062677 @ 3a4704d exit=0 (6/6 jobs) |
| P4 | Security settings + open alerts query | complete | P3 | cmd:gh api repos/SenjuWoo/Wallpaper-Forge/... | cmd:gh api .../{dependabot,code-scanning,secret-scanning}/alerts?state=open @ 3a4704d exit=0 (0/0/0) |
| P5 | Tag v0.2.0 on the tested SHA, release assets, downloaded-hash check | complete | P4 | cmd:gh release download v0.2.0 + sha256 compare | cmd:sha256sum -c SHA256SUMS @ 3a4704d exit=0 (release run 47047238026) |

Earlier local work (0.1.x: CLI, templates, capture, OLED gate, sweep) is in CHANGELOG.md and DECISIONS.md.

## Assumptions
- Windows-only for capture; the offline suite runs on Ubuntu too.

## Risks
- `g_Time` float precision after many days of uptime can make motion step; mitigated (phase divided before frac), not eliminated.
- PrintWindow capture of a window taller than the screen is clipped to the visible client area (reported in metrics).
