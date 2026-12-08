# Security policy

## Supported versions

Only the latest release receives fixes.

## Reporting a vulnerability

Use GitHub's private vulnerability reporting: **Security** tab -> **Report a vulnerability** on
https://github.com/SenjuWoo/Wallpaper-Forge. Please do not open a public issue for a security problem, and do not
include personal paths, Steam account data or credentials in a report.

## Scope

Wallpaper Forge runs locally and needs no credentials. Every program it starts gets an argument list, never a shell
string.

Network: none, except `wpforge ai setup`, which you run on purpose. It installs exact-pinned packages (top-level pins
plus a constraints file for every transitive package) into its own venv with `pip`, and downloads models whose SHA-256
is pinned in `data/ai-providers.json`; a file with a different hash is deleted, not used.

Programs it starts:
- `wallpaper64.exe` (capture, apply)
- `powershell.exe` (capture helper)
- `nvidia-smi` (GPU probe during capture, when present)
- `ffprobe` (video metadata, when present)
- the machine lock tool through the running Python (when found)
- the AI venv's Python and `pip`, running `tools/ai_runner.py` (segment, depth, ai setup)

Writes:
- the project folder you give it, with backups and captures under `<project>/.wpforge`
- `wpforge new` without `--into` creates the project in Wallpaper Engine's `myprojects` folder
- the AI venv and models under `%LOCALAPPDATA%\WallpaperForge\ai` (only `ai setup` writes there)
- temporary folders for `sweep` and the capture helper, removed afterwards
