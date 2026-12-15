# Release

The one release path. Each step finishes before the next starts; a mistake after a tag is pushed gets a new patch
version, never a moved tag or a replaced asset.

1. **Version.** Set `__version__` in `src/wpforge/__init__.py` and mirror it in `pyproject.toml`, the top
   `CHANGELOG.md` entry (`## [X.Y.Z] - YYYY-MM-DD` followed by at least one `- ` bullet: the release notes step fails
   without one) and the `**Version**` line of `STATE.md`. Patch for fixes, minor when behaviour or the CLI contract
   changes. If a command or option changed: `python tools/gen_docs.py`.
2. **Gate** on the final tree, from the forge folder:
   ```
   python -I tests/run_tests.py
   wpforge verify --quick
   python -I tools/gen_docs.py --check
   ```
   The suite runs the installer's dry run under Windows PowerShell 5.1 (`Install.ps1 -DryRun`) and checks that every
   file the docs name is tracked, so it ships. For a template, shader, capture or recipe change also run the full
   `wpforge verify` (live renders; needs Wallpaper Engine) and look at the sheets. Re-assess `QUALITY.md`.
3. **Push `main`**, wait for `ci` and CodeQL to finish green on that exact commit, and query the Dependabot,
   code-scanning and secret-scanning alerts (all 0).
4. **Tag** `vX.Y.Z` on that commit and push the tag. `release.yml` runs the tests, checks the tag against the version,
   builds `wallpaper-forge-vX.Y.Z.zip` with `git archive` twice (byte-compared), writes `MANIFEST.json`,
   `RECEIPT.json` and `SHA256SUMS` and publishes them. Download the zip and run `sha256sum -c SHA256SUMS`.
5. **Install on this PC** (the release ends here): from a pwsh 7 shell clear `PSModulePath` for the child, then
   ```
   powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Install.ps1
   ```
   It runs the tests, copies the skill into every agent skill folder (one backup each), puts `wpforge` on PATH and
   prints the `doctor` verdict. Then `wpforge --version` in a new shell and `wpforge doctor`: `skill_installed.stale`
   must be empty. Record the evidence in `STATE.md` (last known good).
