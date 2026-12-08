"""Shared by every command: exit codes, the one error type a command raises on purpose, lazy module loading and the
PowerShell runner.

Start-up cost matters (an agent calls the forge dozens of times per wallpaper), so modules a command may not need are
loaded on first use: `capture = lazy("capture")` costs nothing until `capture.something` is touched.
"""
from __future__ import annotations

import importlib
import os
import sys

EXIT_OK, EXIT_FAIL, EXIT_USAGE, EXIT_ENV = 0, 1, 2, 3


class CliError(Exception):
    """A failure the command understands. `extra` goes into the JSON report beside `error` (an `example` of the right
    call, the `tried` paths, ...)."""

    def __init__(self, message: str, code: int = EXIT_FAIL, **extra):
        super().__init__(message)
        self.code = code
        self.extra = extra


def describe(e: BaseException) -> str:
    """One readable line for an exception: an OS error names its file instead of printing `[Errno 2]`."""
    if isinstance(e, OSError) and e.filename:
        return f"{e.strerror or type(e).__name__}: {e.filename}"
    if isinstance(e, KeyError) and e.args:
        return str(e.args[0])
    return str(e) or type(e).__name__


def at_least(low: float, kind=int):
    """argparse type: a number >= `low`. A zero frame count or a negative wait is a usage error with the reason, not a
    crash deep inside a command."""
    def conv(text: str):
        import argparse
        try:
            v = kind(text)
        except ValueError:
            raise argparse.ArgumentTypeError(f"'{text}' is not {'a whole number' if kind is int else 'a number'}") from None
        if v != v or v in (float("inf"), float("-inf")):
            raise argparse.ArgumentTypeError(f"{text} is not a finite number")
        if not v >= low:
            raise argparse.ArgumentTypeError(f"{text} is too small (at least {low:g})")
        return v
    conv.__name__ = kind.__name__                 # argparse names the type in its messages
    return conv


def above(low: float):
    """argparse type: a float strictly above `low` (a cycle length, a size, a grid step)."""
    def conv(text: str):
        import argparse
        try:
            v = float(text)
        except ValueError:
            raise argparse.ArgumentTypeError(f"'{text}' is not a number") from None
        if v != v or v in (float("inf"), float("-inf")):
            raise argparse.ArgumentTypeError(f"{text} is not a finite number")
        if not v > low:
            raise argparse.ArgumentTypeError(f"{text} must be above {low:g}")
        return v
    conv.__name__ = "float"
    return conv


class _Lazy:
    __slots__ = ("_name", "_mod")

    def __init__(self, name: str):
        object.__setattr__(self, "_name", name)
        object.__setattr__(self, "_mod", None)

    def _load(self):
        mod = object.__getattribute__(self, "_mod")
        if mod is None:
            mod = importlib.import_module("." + object.__getattribute__(self, "_name"), __package__)
            object.__setattr__(self, "_mod", mod)
        return mod

    def __getattr__(self, item):
        return getattr(self._load(), item)

    def __setattr__(self, item, value):          # tests replace functions on the module (monkeypatching)
        setattr(self._load(), item, value)


def lazy(name: str):
    """The package module `name`, imported the first time one of its attributes is used."""
    return _Lazy(name)


# Windows PowerShell writes native output in the console's OEM code page unless told otherwise; a project folder named
# with letters outside that page then comes back as mojibake. Every helper script speaks UTF-8 in both directions.
PS_PRELUDE = "$ErrorActionPreference = 'Stop'\n[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false\n"


def powershell_exe() -> str | None:
    import shutil
    return shutil.which("powershell.exe") or shutil.which("powershell")


def run_powershell(script: str, env: dict | None = None, timeout: int = 120):
    """Run a script in Windows PowerShell. It travels as a temporary .ps1 file (UTF-8 with a signature, deleted after
    the run): no quoting can break it and its length has no limit - a script inside the command line stops at 32 KB.
    Returns the CompletedProcess with stdout/stderr decoded as UTF-8."""
    import subprocess
    import tempfile
    exe = powershell_exe()
    if not exe or sys.platform != "win32":
        raise CliError("this command needs Windows PowerShell (System.Drawing and the window APIs)", EXIT_ENV,
                       fix="run it on Windows; every other command works anywhere")
    fd, path = tempfile.mkstemp(prefix="wpforge-", suffix=".ps1")
    try:
        with os.fdopen(fd, "w", encoding="utf-8-sig", newline="") as f:
            f.write(PS_PRELUDE + script)
        return subprocess.run([exe, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", path],
                              capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout,
                              env={**os.environ, **{k: str(v) for k, v in (env or {}).items()}})
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass
