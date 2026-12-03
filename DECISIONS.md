# Decisions

| Date | Decision | Why |
|---|---|---|
| 2026-12-03 | Python standard library CLI, checkout is the install, no venv | Starts cold in any session; nothing to drift; avoids new AppData folders (MSIX redirect from desktop agent apps). |
| 2026-12-03 | Scene wallpapers with one procedural effect on a full-canvas solid layer as the primary route | Tiny files, resolution-independent, lower power than web (CEF) wallpapers, full control of every pixel for OLED. |
| 2026-12-03 | Capture = WE pop-out (`-playInWindow`) + PrintWindow; pixel stats computed in C# inside PowerShell | Real engine output without touching the desktop wallpaper; no Python imaging dependency; PNG so black levels are exact. |
| 2026-12-03 | The third-party wallpaper-engine MCP is a reference only | Separate project; the forge must work with no MCP server. Facts taken from its docs are marked with that source. |
| 2026-12-03 | All template motion periodic in one PERIOD (integer multiples of a single phase) | Seamless time wrap; sin() never sees huge arguments after long uptime. |
| 2026-12-03 | OLED thresholds are forge design choices (data/oled-rules.json), not vendor figures | No panel vendor publishes wallpaper thresholds; the rules state their reason. |
| 2026-12-03 | Public on GitHub, MIT (0.2.0) | Published on request; releases are built from tracked files only (`git archive`), twice, and must match byte for byte. |
| 2026-12-03 | Actions pinned to commit SHAs, Dependabot maintains them; CodeQL default setup | Immutable CI inputs; one CodeQL setup (no inert advanced workflow). |
