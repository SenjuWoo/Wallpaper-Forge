"""Optional AI providers: monocular depth and foreground segmentation.

The forge core is standard-library only (the launcher even runs with `-S`, no
site-packages), so these providers never run in-process. `ai setup` builds an
isolated venv outside the repo (`%LOCALAPPDATA%\\WallpaperForge\\ai` by
default, `WPFORGE_AI_ROOT` overrides), downloads the models pinned in
`data/ai-providers.json` (SHA-256 checked), and `depth` / `segment` run
`tools/ai_runner.py` with that venv's interpreter as a subprocess - the same
shape as the PowerShell capture helper. Nothing here is imported by other
commands except `doctor`'s cheap status probe, so a machine without the
providers pays nothing and loses nothing.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import urllib.request
from pathlib import Path

from .core import EXIT_ENV, CliError

ROOT = Path(__file__).resolve().parents[2]
RUNNER = ROOT / "tools" / "ai_runner.py"
PINS = ROOT / "data" / "ai-providers.json"


def ai_root() -> Path:
    env = os.environ.get("WPFORGE_AI_ROOT")
    if env:
        return Path(env)
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(base) / "WallpaperForge" / "ai"
    return Path.home() / ".local" / "share" / "wallpaperforge" / "ai"


def pins() -> dict:
    return json.loads(PINS.read_text(encoding="utf-8"))


def venv_python(root: Path | None = None) -> Path:
    root = root or ai_root()
    return root / "venv" / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")


def model_path(spec: dict, root: Path | None = None) -> Path:
    """Where a pinned model lives under the AI root. Segment models use the
    layout rembg itself expects under U2NET_HOME (`models/<name>/<name>.onnx`),
    so rembg finds them offline with no second download."""
    root = root or ai_root()
    if spec["task"] == "segment":
        return root / "models" / "rembg" / spec["file"]
    return root / "models" / spec["file"]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def status(root: Path | None = None) -> dict:
    """Cheap existence probe (doctor calls this): files only, no interpreter run,
    no hashing. A full check is `wpforge ai status` after the runner probe, or
    simply running `depth` / `segment`."""
    root = root or ai_root()
    data = pins()
    venv = venv_python(root)
    models = []
    ready_tasks: dict[str, bool] = {}
    for spec in data["models"]:
        p = model_path(spec, root)
        present = p.is_file()
        ok = present and p.stat().st_size == spec["bytes"]
        models.append({"id": spec["id"], "task": spec["task"], "path": str(p), "present": present,
                       "bytes": p.stat().st_size if present else 0, "expected_bytes": spec["bytes"],
                       "ok": ok, "license": spec["license"]})
        ready_tasks[spec["task"]] = ready_tasks.get(spec["task"], True) and ok
    venv_ok = venv.is_file()
    ready = {t: bool(venv_ok and ok) for t, ok in ready_tasks.items()}
    return {"root": str(root), "venv_python": str(venv), "venv_ready": venv_ok,
            "models": models, "ready": ready, "pip": data["pip"], "python_min": data.get("python_min"),
            "setup": "wpforge ai setup" if not all(ready.values()) else None}


def _missing(task: str, root: Path) -> list[str]:
    st = status(root)
    missing = []
    if not st["venv_ready"]:
        missing.append(f"provider venv ({st['venv_python']})")
    missing += [m["id"] for m in st["models"] if m["task"] == task and not m["ok"]]
    return missing


def require(task: str, root: Path | None = None) -> Path:
    """The venv interpreter for `task`, or an environment error naming what is
    missing and the one command that installs it."""
    root = root or ai_root()
    missing = _missing(task, root)
    if missing:
        raise CliError(f"the {task} AI provider is not installed (missing: {', '.join(missing)})", EXIT_ENV,
                       fix="wpforge ai setup   (one-time: isolated venv + pinned, hash-checked models; the forge core does not need it)",
                       tried=[str(root)])
    return venv_python(root)


def run_task(task: str, image: Path, out: Path, *extra: str, root: Path | None = None) -> dict:
    """Run one provider inference. The runner prints one JSON object; warnings
    from numpy/onnxruntime stay on its stderr and never reach this process's."""
    root = root or ai_root()
    exe = require(task, root)
    depth_model = next((model_path(s, root) for s in pins()["models"] if s["task"] == "depth"), None)
    env = {**os.environ, "U2NET_HOME": str(root / "models" / "rembg"), "PYTHONUTF8": "1"}
    if depth_model:
        env["WPFORGE_DEPTH_MODEL"] = str(depth_model)
    cmd = [str(exe), str(RUNNER), task, str(image), str(out), *extra]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=900, env=env)
    except subprocess.TimeoutExpired:
        raise CliError(f"the {task} provider did not finish in 900 s ({image})", EXIT_ENV,
                       fix="check the machine is not overloaded, then retry; CPU inference is normally seconds") from None
    except OSError as e:
        raise CliError(f"cannot start the {task} provider ({exe}): {e}", EXIT_ENV,
                       fix="wpforge ai setup   (rebuilds the provider venv)") from None
    report = None
    for line in (r.stdout or "").splitlines():
        line = line.strip()
        if line.startswith("{"):
            try:
                report = json.loads(line)
            except ValueError:
                pass
    if r.returncode != 0 or not report or not report.get("ok", True):
        tail = " ".join((r.stderr or r.stdout or "").split())[-400:]
        raise CliError(f"the {task} provider failed on {image} (exit {r.returncode}){': ' + tail if tail else ''}",
                       EXIT_ENV, fix="wpforge ai setup   (rebuilds the provider venv and re-checks the pinned models)")
    return report


def _download(spec: dict, root: Path) -> Path:
    dest = model_path(spec, root)
    if dest.is_file() and dest.stat().st_size == spec["bytes"] and sha256_file(dest) == spec["sha256"]:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    with urllib.request.urlopen(spec["url"], timeout=300) as r, tmp.open("wb") as f:
        while True:
            chunk = r.read(1 << 20)
            if not chunk:
                break
            f.write(chunk)
    got = sha256_file(tmp)
    if got != spec["sha256"]:
        tmp.unlink(missing_ok=True)
        raise CliError(f"downloaded {spec['id']} does not match its pin (sha256 {got[:12]}... != {spec['sha256'][:12]}...); deleted",
                       EXIT_ENV, fix=f"check the source is reachable ({spec['source']}), then run wpforge ai setup again")
    tmp.replace(dest)
    return dest


def setup(root: Path | None = None) -> dict:
    """One-time install: venv + pinned pip packages + hash-checked models.
    Idempotent: a model already present with the right size and hash is kept,
    and pip re-installing satisfied pins is a no-op. Returns the step log."""
    root = root or ai_root()
    data = pins()
    need = tuple(int(x) for x in str(data.get("python_min", "3.10")).split("."))
    if sys.version_info[:2] < need:
        # the pinned onnxruntime / numpy publish no wheels for older interpreters: pip would fail after a long download
        raise CliError(f"the AI providers need Python {data['python_min']} or newer; this forge runs on "
                       f"{sys.version_info.major}.{sys.version_info.minor} (the forge itself is fine on it)", EXIT_ENV,
                       fix=f"install Python {data['python_min']}+ and put it first on PATH (wpforge.cmd runs the first "
                           "`python`), then run `wpforge ai setup` again; or skip the providers - nothing else needs them")
    steps: list[dict] = []
    root.mkdir(parents=True, exist_ok=True)
    venv = venv_python(root)
    if not venv.is_file():
        r = subprocess.run([sys.executable, "-m", "venv", str(root / "venv")],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
        if r.returncode != 0:
            raise CliError(f"creating the provider venv failed: {' '.join((r.stderr or '').split())[-300:]}", EXIT_ENV,
                           fix="python -m venv must work: re-run with the Python 3.10+ interpreter the forge itself uses")
        steps.append({"step": "venv", "ok": True, "path": str(venv)})
    # every transitive package is held to the proven version through a constraints file (deleted after the run)
    import tempfile
    fd, cons = tempfile.mkstemp(prefix="wpforge-constraints-", suffix=".txt")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write("\n".join(data.get("constraints", [])) + "\n")
    try:
        r = subprocess.run([str(venv), "-m", "pip", "install", "--disable-pip-version-check", "-c", cons, *data["pip"]],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1200)
    finally:
        os.unlink(cons)
    if r.returncode != 0:
        raise CliError(f"pip install of the pinned providers failed: {' '.join((r.stderr or r.stdout or '').split())[-400:]}",
                       EXIT_ENV, fix="the pins in data/ai-providers.json need wheels for this Python; check the network, then retry ai setup")
    steps.append({"step": "pip", "ok": True, "packages": data["pip"], "constraints": len(data.get("constraints", []))})
    for spec in data["models"]:
        p = _download(spec, root)
        steps.append({"step": "model", "id": spec["id"], "ok": True, "path": str(p)})
    st = status(root)
    return {"steps": steps, "status": st, "probe": _probe(root)}


def _probe(root: Path) -> dict:
    """Import-check the provider venv without any inference (the runner's
    `probe` task). Setup ends with this so a broken venv is reported here,
    not on the first `depth` call."""
    exe = venv_python(root)
    r = subprocess.run([str(exe), str(RUNNER), "probe"], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=300)
    for line in (r.stdout or "").splitlines():
        line = line.strip()
        if line.startswith("{"):
            try:
                return json.loads(line)
            except ValueError:
                pass
    raise CliError(f"the provider venv does not run the probe (exit {r.returncode}): "
                   f"{' '.join((r.stderr or '').split())[-300:]}", EXIT_ENV,
                   fix="wpforge ai setup   (rebuilds the provider venv)")
