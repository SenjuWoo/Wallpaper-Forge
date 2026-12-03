# Third-party notices

Wallpaper Forge ships no third-party code and has no runtime dependencies beyond the Python standard library and the
Windows PowerShell / .NET `System.Drawing` that come with Windows.

- **Wallpaper Engine** (Wallpaper Engine Team) is required for `capture`, `sweep` and `apply`. The forge starts the
  installed engine and reads its documented project files and its log; it does not copy or redistribute any engine
  file, asset or shader.
- **File-format facts** in `data/we-facts.json` were verified against an installed Wallpaper Engine 2.8.52, its
  built-in effect sources and editor-written projects, and cross-checked with the documentation of the open-source
  wallpaper-engine-mcp project (MIT, (c) 2026 EeehGiji) where a fact names it as the source. No code from it is used.
- **Hash function** in `templates/oled-aurora/effect.frag`: the sine-free `hash12` follows Dave Hoskins' public
  "Hash without Sine" construction (MIT).
- **Images** in `docs/presentation/` are frames rendered by Wallpaper Engine from this repository's own `oled-aurora`
  template.
