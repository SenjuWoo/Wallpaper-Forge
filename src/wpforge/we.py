"""Wallpaper Engine discovery: install folder, version, executables, projects folder, log.

Read-only. Order: WE_INSTALL_PATH env, then every Steam library listed in libraryfolders.vdf, then the default Steam path.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
from dataclasses import dataclass, asdict
from pathlib import Path

DEFAULT_STEAM = [
    Path(r"C:\Program Files (x86)\Steam"),
    Path(r"C:\Program Files\Steam"),
]


@dataclass
class WEInstall:
    root: str
    version: str | None
    exe: str | None
    projects: str
    assets: str
    log: str

    def to_dict(self) -> dict:
        return asdict(self)


def _steam_libraries() -> list[Path]:
    libs: list[Path] = []
    for steam in DEFAULT_STEAM:
        vdf = steam / "steamapps" / "libraryfolders.vdf"
        if vdf.is_file():
            libs.append(steam)
            try:
                text = vdf.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            for m in re.finditer(r'"path"\s+"([^"]+)"', text):
                libs.append(Path(m.group(1).replace("\\\\", "\\")))
    out: list[Path] = []
    for p in libs:
        if p not in out:
            out.append(p)
    return out


def candidates() -> list[Path]:
    c: list[Path] = []
    env = os.environ.get("WE_INSTALL_PATH")
    if env:
        c.append(Path(env))
    for lib in _steam_libraries():
        c.append(lib / "steamapps" / "common" / "wallpaper_engine")
    for steam in DEFAULT_STEAM:
        c.append(steam / "steamapps" / "common" / "wallpaper_engine")
    seen: list[Path] = []
    for p in c:
        if p not in seen:
            seen.append(p)
    return seen


def find_install() -> WEInstall | None:
    for root in candidates():
        if (root / "assets").is_dir() and ((root / "wallpaper64.exe").is_file() or (root / "wallpaper32.exe").is_file()):
            version = None
            vj = root / "version.json"
            if vj.is_file():
                try:
                    version = json.loads(vj.read_text(encoding="utf-8-sig")).get("version")
                except (OSError, ValueError):
                    version = None
            exe = None
            for name in ("wallpaper64.exe", "wallpaper32.exe"):
                if (root / name).is_file():
                    exe = str(root / name)
                    break
            return WEInstall(
                root=str(root),
                version=version,
                exe=exe,
                projects=str(root / "projects" / "myprojects"),
                assets=str(root / "assets"),
                log=str(root / "log.txt"),
            )
    return None


def is_running() -> bool:
    try:
        out = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True, timeout=15).stdout
    except (OSError, subprocess.SubprocessError):
        return False
    return bool(re.search(r'"wallpaper(32|64)\.exe"', out, re.I))


def run_control(inst: WEInstall, args: list[str], timeout: int = 15) -> tuple[bool, str]:
    """Send a -control command to the running instance (argv, never a shell string)."""
    if not inst.exe:
        return False, "no wallpaper executable"
    try:
        r = subprocess.run([inst.exe, *args], capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError) as e:
        return False, str(e)
    return r.returncode == 0, (r.stdout or r.stderr or "").strip()


def log_tail_since(inst: WEInstall, offset: int) -> list[str]:
    """Lines appended to log.txt after byte `offset` (use log_size() before an action)."""
    p = Path(inst.log)
    if not p.is_file():
        return []
    with p.open("rb") as f:
        f.seek(offset)
        data = f.read()
    return [ln for ln in data.decode("utf-8", errors="replace").splitlines() if ln.strip()]


def log_tail_before(inst: WEInstall, offset: int, span: int = 262144) -> list[str]:
    """The last `span` bytes of log.txt before byte `offset` (what was already there when an action started)."""
    p = Path(inst.log)
    if not p.is_file():
        return []
    with p.open("rb") as f:
        f.seek(max(0, offset - span))
        data = f.read(min(span, offset))
    return data.decode("utf-8", errors="replace").splitlines()[1:]


def log_size(inst: WEInstall) -> int:
    p = Path(inst.log)
    return p.stat().st_size if p.is_file() else 0
