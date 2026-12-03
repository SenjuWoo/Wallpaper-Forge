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
| 2026-12-03 | Launcher runs `python -I -S` and adds only `src` to the import path (0.5.0) | A file named like a standard module in the working folder ran inside the forge; isolation removes the whole class, and skipping site-packages costs nothing for a standard-library tool. |
| 2026-12-03 | The capture window is sent behind and focus handed back, not hidden (0.5.0) | The engine documents no hidden or no-activate option for `-playInWindow`; PrintWindow needs a real window. Sampled every 20 ms: the pop-out held the foreground about 9 s per capture before, never after. |
| 2026-12-03 | A project in a folder the system code page cannot spell is opened through a temporary junction (0.5.0) | The engine reads `-file` as ANSI; a junction leaves the project where it is and needs no admin right. |
| 2026-12-03 | PowerShell helpers run from a temporary `.ps1`, not `-EncodedCommand` (0.5.0) | A script inside the command line stops at 32 KB; the capture helper passed it. |
| 2026-12-03 | Cache policy: current + previous release, zip and backup; five captures; only inside `.wpforge` (0.5.0) | One rollback is enough and Git holds the rest; unbounded snapshots grew with every bump. |
| 2026-12-03 | The engine-side recipe check lives in `verify`, `doctor` checks the payload only (0.5.0) | Reading every stock effect costs about 0.4 s; `doctor` runs at the start of every task and stays fast. |
| 2026-12-03 | Actions pinned to commit SHAs, Dependabot maintains them; CodeQL default setup | Immutable CI inputs; one CodeQL setup (no inert advanced workflow). |
