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
- **Optional AI providers** (`wpforge ai setup`, never shipped in the release zip): Depth-Anything-V2-Small ONNX
  weights (Apache-2.0; only the Small variant - Base/Large are CC-BY-NC-4.0) from onnx-community on Hugging Face,
  and ISNet weights (Apache-2.0, DIS / Qin et al.) served from the rembg project's release (rembg itself is MIT).
  All files are SHA-256 pinned in `data/ai-providers.json` and checked before use; the pip packages (onnxruntime,
  numpy, pillow, rembg, and their dependencies, each held to an exact version by the `constraints` list there) install
  only into the provider venv outside this repository.
- **Images** in `docs/presentation/` are frames rendered by Wallpaper Engine from this repository's own `oled-aurora`
  template.
