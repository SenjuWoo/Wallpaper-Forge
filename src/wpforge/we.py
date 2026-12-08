"""Wallpaper Engine discovery: install folder, version, executables, projects folder, log.

Read-only. Order: WE_INSTALL_PATH env, then every library of every Steam the machine knows (the two default folders,
then the Steam path the registry names, on any drive), each read from its libraryfolders.vdf.
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

DEFAULT_STEAM = [
    Path(r"C:\Program Files (x86)\Steam"),
    Path(r"C:\Program Files\Steam"),
]
EXE_NAMES = ("wallpaper64.exe", "wallpaper32.exe")


class WEInstall:
    __slots__ = ("root", "version", "exe", "projects", "assets", "log")

    def __init__(self, root: str, version: str | None, exe: str | None, projects: str, assets: str, log: str):
        self.root, self.version, self.exe, self.projects, self.assets, self.log = root, version, exe, projects, assets, log

    def to_dict(self) -> dict:
        return {k: getattr(self, k) for k in self.__slots__}


def _registry_steam() -> list[Path]:
    """Where Steam says it is installed (it may be on any drive). Empty off Windows or when Steam never ran."""
    if sys.platform != "win32":
        return []
    import winreg
    out = []
    for hive, key, name in ((winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam", "SteamPath"),
                            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam", "InstallPath"),
                            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Valve\Steam", "InstallPath")):
        try:
            with winreg.OpenKey(hive, key) as k:
                value = winreg.QueryValueEx(k, name)[0]
            if value:
                out.append(Path(str(value).replace("/", "\\")))
        except OSError:
            continue
    return out


def _steam_libraries() -> list[Path]:
    libs: list[Path] = []
    for steam in DEFAULT_STEAM + _registry_steam():        # defaults first: the registry spells paths in lower case
        vdf = steam / "steamapps" / "libraryfolders.vdf"
        if vdf.is_file():
            libs.append(steam)
            try:
                text = vdf.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            for m in re.finditer(r'"path"\s+"([^"]+)"', text):
                libs.append(Path(m.group(1).replace("\\\\", "\\")))
    return libs


def candidates() -> list[Path]:
    c: list[Path] = []
    env = os.environ.get("WE_INSTALL_PATH")
    if env:
        c.append(Path(env))
    for lib in _steam_libraries() + DEFAULT_STEAM:
        c.append(lib / "steamapps" / "common" / "wallpaper_engine")
    seen: dict[str, Path] = {}
    for p in c:
        seen.setdefault(os.path.normcase(str(p)), p)      # the registry spells the same folder in lower case
    return list(seen.values())


_found: dict = {}          # one lookup per run (per WE_INSTALL_PATH value): several commands ask more than once


def find_install() -> WEInstall | None:
    key = os.environ.get("WE_INSTALL_PATH")
    if key not in _found:
        _found[key] = _find_install()
    return _found[key]


def _find_install() -> WEInstall | None:
    for root in candidates():
        exe = next((str(root / n) for n in EXE_NAMES if (root / n).is_file()), None)
        if exe and (root / "assets").is_dir():
            version = None
            try:
                version = json.loads((root / "version.json").read_text(encoding="utf-8-sig")).get("version")
            except (OSError, ValueError):
                pass
            return WEInstall(root=str(root), version=version, exe=exe, projects=str(root / "projects" / "myprojects"),
                             assets=str(root / "assets"), log=str(root / "log.txt"))
    return None


def is_running() -> bool:
    """Is a Wallpaper Engine process alive? Asked of the process table directly (a millisecond); `tasklist` takes half
    a second and every doctor and capture asks."""
    if sys.platform != "win32":
        return False
    import ctypes
    from ctypes import wintypes

    class PROCESSENTRY32W(ctypes.Structure):
        _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD),
                    ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
                    ("th32ParentProcessID", wintypes.DWORD), ("pcPriClassBase", wintypes.LONG), ("dwFlags", wintypes.DWORD),
                    ("szExeFile", wintypes.WCHAR * 260)]

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    k32.CreateToolhelp32Snapshot.argtypes = (wintypes.DWORD, wintypes.DWORD)
    k32.Process32FirstW.argtypes = k32.Process32NextW.argtypes = (wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W))
    k32.CloseHandle.argtypes = (wintypes.HANDLE,)
    snap = k32.CreateToolhelp32Snapshot(0x2, 0)                       # TH32CS_SNAPPROCESS
    if snap in (None, wintypes.HANDLE(-1).value):
        return False
    try:
        entry = PROCESSENTRY32W()
        entry.dwSize = ctypes.sizeof(PROCESSENTRY32W)
        ok = k32.Process32FirstW(snap, ctypes.byref(entry))
        while ok:
            if entry.szExeFile.lower() in EXE_NAMES:
                return True
            ok = k32.Process32NextW(snap, ctypes.byref(entry))
        return False
    finally:
        k32.CloseHandle(snap)


def run_control(inst: WEInstall, args: list[str], timeout: int = 15) -> tuple[bool, str]:
    """Send a -control command to the running instance (argv, never a shell string)."""
    import subprocess
    if not inst.exe:
        return False, "no wallpaper executable"
    try:
        r = subprocess.run([inst.exe, *args], capture_output=True, text=True, errors="replace", timeout=timeout)
    except (OSError, subprocess.SubprocessError) as e:
        return False, str(e)
    return r.returncode == 0, (r.stdout or r.stderr or "").strip()


def log_tail_since(inst: WEInstall, offset: int) -> list[str]:
    """Lines appended to log.txt after byte `offset` (use log_size() before an action). When the engine restarted in
    between it began a new log: the file is then shorter than the offset and all of it is new."""
    p = Path(inst.log)
    if not p.is_file():
        return []
    with p.open("rb") as f:
        f.seek(offset if p.stat().st_size >= offset else 0)
        data = f.read()
    return [ln for ln in data.decode("utf-8", errors="replace").splitlines() if ln.strip()]


def log_tail_before(inst: WEInstall, offset: int, span: int = 262144) -> list[str]:
    """The last `span` bytes of log.txt before byte `offset` (what was already there when an action started)."""
    p = Path(inst.log)
    if not p.is_file():
        return []
    start = max(0, offset - span)
    with p.open("rb") as f:
        f.seek(start)
        data = f.read(offset - start)
    lines = data.decode("utf-8", errors="replace").splitlines()
    return lines[1:] if start else lines            # a read from the middle starts inside a line: drop that part


def log_size(inst: WEInstall) -> int:
    p = Path(inst.log)
    return p.stat().st_size if p.is_file() else 0
