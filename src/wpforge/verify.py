"""`wpforge verify`: one command that runs every check and ends with a `failures` list (check, file, cause).

Two targets:
  the forge itself   payload (data, scripts, templates), version mirrors, command reference, recipes against the installed
                     engine, every template scaffolded + validated + packaged twice; then (full mode) the test suite and a
                     live render of each template
  one project        validate, package (the archive is validated), review; then (full mode) a live capture, re-reviewed

`--quick` is the offline part: about a second, what to run while iterating. Anything that could not run is listed under
`skipped` with the reason, never counted as passed. The checks drive the real commands in-process, so what passes here
is what an agent gets.
"""
from __future__ import annotations

import contextlib
import io
import json
import re
import sys
import time
from pathlib import Path

from . import __version__

ROOT = Path(__file__).resolve().parents[2]


def _cli(*argv: str) -> tuple[int, dict]:
    """Run one wpforge command in this process and return (exit code, its JSON report)."""
    from . import cli
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = cli.main([str(a) for a in argv])
    try:
        return code, json.loads(buf.getvalue())
    except ValueError:
        return code, {"error": buf.getvalue().strip()[:300] or "no output"}


def _fail(check: str, file: str, cause: str) -> dict:
    return {"check": check, "file": file, "cause": " ".join(str(cause).split())[:300]}


# ---------------------------------------------------------------- offline checks

def payload_failures() -> list[dict]:
    """The forge's own files: data parses and is self-consistent, library scripts are well formed, templates check clean.
    `doctor` reports this list too."""
    from . import scene as S, templates as T
    out: list[dict] = []
    data: dict = {}
    for name in ("we-facts.json", "routes.json", "oled-rules.json", "recipes.json"):
        try:
            data[name] = json.loads((ROOT / "data" / name).read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            out.append(_fail("payload", f"data/{name}", e))
    if len(data) == 4:
        facts = {f.get("id") for f in data["we-facts.json"].get("facts", [])}
        for f in data["we-facts.json"].get("facts", []):
            if not (f.get("id") and f.get("fact") and f.get("source")):
                out.append(_fail("payload", "data/we-facts.json", f"fact {f.get('id')!r} needs id, fact and source"))
        route_ids = {r.get("id") for r in data["routes.json"].get("routes", [])}
        for r in data["routes.json"].get("routes", []):
            if "rubric_from" in r and r["rubric_from"] not in route_ids - {r.get("id")}:
                out.append(_fail("payload", "data/routes.json", f"route {r.get('id')} rubric_from names unknown route {r['rubric_from']}"))
            for fid in r.get("facts", []):
                if fid not in facts:
                    out.append(_fail("payload", "data/routes.json", f"route {r.get('id')} names unknown fact {fid}"))
        rec = data["recipes.json"]
        ids = [r.get("id") for k in ("effects", "particles", "looks", "interactions", "techniques") for r in rec.get(k, [])]
        for r in rec.get("techniques", []):
            if not all(r.get(k) for k in ("id", "for", "how", "why")):
                out.append(_fail("payload", "data/recipes.json", f"technique {r.get('id')!r} needs id, for, how and why"))
        for dup in sorted({i for i in ids if ids.count(i) > 1}):
            out.append(_fail("payload", "data/recipes.json", f"recipe id {dup} is used twice"))
    try:
        lib = S.script_library()
    except (OSError, ValueError) as e:
        lib = []
        out.append(_fail("payload", "data/scripts", e))
    if not lib:
        out.append(_fail("payload", "data/scripts", "the script library is empty"))
    for s in lib:
        chk = S.script_check(Path(s["file"]).read_text(encoding="utf-8").split("\n", 1)[-1])
        rel = f"data/scripts/{s['id']}.js"
        if not s.get("property"):
            out.append(_fail("payload", rel, "first line must be the forge's metadata (// wpforge: {...})"))
        if not chk["events"] or chk["unknown_exports"] or not chk["braces_balanced"]:
            out.append(_fail("payload", rel, f"events {chk['events']}, unknown {chk['unknown_exports']}, balanced {chk['braces_balanced']}"))
    if "recipes.json" in data:
        known = {s["id"] for s in lib}
        for r in data["recipes.json"].get("interactions", []):
            for c in r.get("commands", []):
                m = re.match(r"wpforge add-script \S+ \S+ \S+ ([a-z-]+)", c)
                if m and m.group(1) not in known:
                    out.append(_fail("payload", "data/recipes.json", f"interaction {r.get('id')} uses unknown script {m.group(1)}"))
    try:
        tids = [t["id"] for t in T.list_templates()]
    except (OSError, ValueError, KeyError) as e:
        tids = []
        out.append(_fail("payload", "templates", e))
    if not tids:
        out.append(_fail("payload", "templates", "no templates found"))
    for tid in tids:
        try:
            for e in T.check(tid)["errors"]:
                out.append(_fail("payload", f"templates/{tid}", e))
        except (OSError, ValueError, KeyError) as e:
            out.append(_fail("payload", f"templates/{tid}", e))
    # AI provider pins: the optional depth/segment venv installs exactly these;
    # a pin without a full sha256 or a runner that is not shipped would surface
    # only at `wpforge ai setup` time on a user's machine.
    try:
        from . import aiprov
        spec = aiprov.pins()
        if not (ROOT / "tools" / "ai_runner.py").is_file():
            out.append(_fail("payload", "tools/ai_runner.py", "the AI provider runner is not shipped"))
        if not spec.get("pip"):
            out.append(_fail("payload", "data/ai-providers.json", "no pip pins"))
        pinned = [str(x) for x in spec.get("pip", [])] + [str(x) for x in spec.get("constraints", [])]
        if not re.fullmatch(r"3\.\d+", str(spec.get("python_min", ""))):
            out.append(_fail("payload", "data/ai-providers.json", "python_min (oldest interpreter the pins install on) missing or not 3.N"))
        if not spec.get("constraints"):
            out.append(_fail("payload", "data/ai-providers.json", "no constraints: transitive packages would float"))
        for req in pinned:
            if req.count("==") != 1 or not req.split("==")[1]:
                out.append(_fail("payload", "data/ai-providers.json", f"{req!r} is not an exact pin (name==version)"))
        names = [r.split("==")[0].lower().replace("_", "-") for r in pinned]
        for dup in sorted({n for n in names if names.count(n) > 1}):
            out.append(_fail("payload", "data/ai-providers.json", f"package {dup!r} is pinned twice"))
        ids = [m.get("id") for m in spec.get("models", [])]
        for m in spec.get("models", []):
            sha = m.get("sha256", "")
            if len(sha) != 64 or any(c not in "0123456789abcdef" for c in sha):
                out.append(_fail("payload", "data/ai-providers.json", f"model {m.get('id')!r} has no full sha256 pin"))
            if not str(m.get("url", "")).startswith("https://"):
                out.append(_fail("payload", "data/ai-providers.json", f"model {m.get('id')!r} url is not https"))
            if not m.get("license"):
                out.append(_fail("payload", "data/ai-providers.json", f"model {m.get('id')!r} names no license"))
        for dup in sorted({i for i in ids if ids.count(i) > 1}):
            out.append(_fail("payload", "data/ai-providers.json", f"model id {dup!r} is used twice"))
    except (OSError, ValueError, KeyError) as e:
        out.append(_fail("payload", "data/ai-providers.json", e))
    return out


SKILL = "wallpaper-forge"


def skill_targets() -> list[Path]:
    """The agent skill folders Install.ps1 copies the skill into: the ones that exist on this PC."""
    import os
    home = Path.home()
    roots = [home / ".claude" / "skills", home / ".agents" / "skills"]
    la = os.environ.get("LOCALAPPDATA")
    if la:
        roots.append(Path(la) / "hermes" / "skills")
        prof = Path(la) / "hermes" / "profiles"
        if prof.is_dir():
            roots += sorted(p / "skills" for p in prof.iterdir() if p.is_dir())
    return [r for r in roots if r.is_dir()]


def _tree_hashes(root: Path) -> dict[str, str]:
    import hashlib
    return {f.relative_to(root).as_posix(): hashlib.sha256(f.read_bytes()).hexdigest()
            for f in sorted(root.rglob("*")) if f.is_file()}


def skill_drift(targets: list[Path] | None = None) -> list[dict]:
    """Each installed copy of the agent skill against the source, by content hash of every file (never a version stamp):
    `match`, `differs` (names the files) or `missing` (the agent folder exists, the skill copy does not)."""
    src = ROOT / "skills" / SKILL
    if not src.is_dir():
        return []
    want = _tree_hashes(src)
    out = []
    for t in skill_targets() if targets is None else targets:
        dst = t / SKILL
        if not dst.is_dir():
            out.append({"path": str(dst), "state": "missing"})
            continue
        have = _tree_hashes(dst)
        diff = sorted(k for k in set(want) | set(have) if want.get(k) != have.get(k))
        out.append({"path": str(dst), "state": "differs" if diff else "match", **({"files": diff[:5]} if diff else {})})
    return out


# configured locations: an environment variable that names a path which is gone is a warning, never a red forge
PATH_SETTINGS = ("WE_INSTALL_PATH", "WPFORGE_LOCK_TOOL", "WPFORGE_AI_ROOT", "UABS_ROOT")


def missing_settings() -> list[dict]:
    import os
    return [{"setting": k, "path": os.environ[k]} for k in PATH_SETTINGS
            if os.environ.get(k, "").strip() and not Path(os.environ[k].strip()).exists()]


def version_failures() -> list[dict]:
    """Every mirror of the version agrees with src/wpforge/__init__.py. A mirror that is not shipped is not checked."""
    out = []
    mirrors = {"pyproject.toml": rf'^version = "{re.escape(__version__)}"$', "CHANGELOG.md": rf"^## \[{re.escape(__version__)}\]",
               "STATE.md": rf"\*\*Version\*\*: {re.escape(__version__)}\b"}
    for name, pat in mirrors.items():
        f = ROOT / name
        if not f.is_file():
            continue
        text = f.read_text(encoding="utf-8")
        if name == "CHANGELOG.md":           # the TOP entry must be this version
            top = next((ln for ln in text.splitlines() if ln.startswith("## [")), "")
            if not re.match(pat, top):
                out.append(_fail("version", name, f"top entry is {top!r}, the forge is {__version__}"))
        elif not re.search(pat, text, re.M):
            out.append(_fail("version", name, f"does not say {__version__}"))
    return out


def docs_failures() -> list[dict]:
    from . import docgen
    f = ROOT / "docs" / "COMMANDS.md"
    if not f.is_file():
        return []
    if f.read_text(encoding="utf-8") != docgen.render():
        return [_fail("docs", "docs/COMMANDS.md", "out of date: run python tools/gen_docs.py")]
    return []


def engine_failures(assets: Path) -> list[dict]:
    """Recipes against the INSTALLED engine: the effect exists, every value and combo is a real key, the preset exists.
    An engine update that renames one shows up here, not in the middle of someone's wallpaper."""
    from . import assets as A
    out = []
    rec = json.loads((ROOT / "data" / "recipes.json").read_text(encoding="utf-8"))
    for r in rec.get("effects", []):
        try:
            info = A.effect_info(assets, r["effect"])
        except (OSError, ValueError, KeyError) as e:
            out.append(_fail("engine", "data/recipes.json", f"recipe {r['id']}: effect {r.get('effect')}: {e}"))
            continue
        combos = {c["combo"] for ps in info["passes"] for c in ps["combos"]}
        for k in r.get("values", {}):
            if k not in info["params"]:
                out.append(_fail("engine", "data/recipes.json", f"recipe {r['id']}: {r['effect']} has no value '{k}' in this engine"))
        for k in r.get("combos", {}):
            if k not in combos:
                out.append(_fail("engine", "data/recipes.json", f"recipe {r['id']}: {r['effect']} has no combo '{k}' in this engine"))
        if r.get("mask") == "required" and not info["mask"] and not any(t["kind"] == "flowmask" for t in info["textures"]):
            out.append(_fail("engine", "data/recipes.json", f"recipe {r['id']}: {r['effect']} has no mask slot in this engine"))
    presets = {p["id"]: p for p in A.particle_presets(assets)}
    for r in rec.get("particles", []):
        if r.get("preset") not in presets:
            out.append(_fail("engine", "data/recipes.json", f"recipe {r['id']}: no particle preset '{r.get('preset')}' in this engine"))
    return out


def test_failures() -> tuple[list[dict], str]:
    """The offline unit suite in its own interpreter (isolated: nothing from the current folder is imported)."""
    import subprocess
    r = subprocess.run([sys.executable, "-I", str(ROOT / "tests" / "run_tests.py")], capture_output=True, text=True,
                       errors="replace", timeout=900, cwd=str(ROOT))
    text = r.stderr + r.stdout
    out = [_fail("tests", f"tests/{m.group(3).split('.')[0]}.py", f"{m.group(1)}: {m.group(2)}")
           for m in re.finditer(r"^(FAIL|ERROR): (\w+) \(([\w.]+)\)", text, re.M)]
    if r.returncode != 0 and not out:
        out.append(_fail("tests", "tests/run_tests.py", text.strip().splitlines()[-1] if text.strip() else f"exit {r.returncode}"))
    ran = re.search(r"^Ran (\d+) tests? in ([\d.]+)s", text, re.M)
    return out, (f"{ran.group(1)} tests" if ran else "no summary")


# ---------------------------------------------------------------- runner

class _Run:
    def __init__(self):
        self.checks, self.skipped, self.failures = [], [], []

    def check(self, cid: str, fn, detail=None) -> list[dict]:
        t = time.perf_counter()
        try:
            got = fn()
        except Exception as e:                                  # a check that crashes is a failure with a cause
            got = [_fail(cid, "-", f"{type(e).__name__}: {e}")]
        fails, note = got if isinstance(got, tuple) else (got, detail)
        self.failures += fails
        self.checks.append({"id": cid, "ok": not fails, "seconds": round(time.perf_counter() - t, 2), **({"detail": note} if note else {})})
        return fails

    def skip(self, cid: str, why: str) -> None:
        self.skipped.append({"check": cid, "why": why})


def _live(run: _Run, cid: str, project: Path, sweep: bool, can_render: str | None) -> None:
    if can_render:
        run.skip(cid, can_render)
        return

    def shot(command: str):
        def go():
            code, rep = _cli(command, project, "--out", project / ".wpforge" / "captures" / f"verify-{command}")
            if code == 0:
                return [], f"gate {rep.get('profile')} pass in {rep.get('seconds')} s; {rep.get('focus')}"
            cause = rep.get("error") or "; ".join(c["rule"] for c in (rep.get("gate") or {}).get("checks", []) if not c["pass"]) \
                or "; ".join(rep.get("shader_errors") or []) or f"exit {code}"
            return [_fail(cid if command == "capture" else f"{cid}:sweep", str(rep.get("sheet") or project), cause)], None
        return go
    run.check(cid, shot("capture"))
    if sweep:
        run.check(f"{cid}:sweep", shot("sweep"))


def _render_blocker() -> str | None:
    from . import we
    from .core import powershell_exe
    if sys.platform != "win32" or not powershell_exe():
        return "rendering needs Windows PowerShell"
    if not we.find_install():
        return "Wallpaper Engine not found (set WE_INSTALL_PATH)"
    return None


def _forge(run: _Run, quick: bool, sweep: bool) -> None:
    import shutil
    import tempfile
    from . import templates as T, we
    run.check("payload", payload_failures)
    run.check("version", version_failures)
    run.check("docs", docs_failures)
    inst = we.find_install()
    if inst:
        run.check("engine", lambda: engine_failures(Path(inst.assets)), f"recipes against Wallpaper Engine {inst.version}")
    else:
        run.skip("engine", "Wallpaper Engine not found: recipes not compared with an installed engine")
    tmp = Path(tempfile.mkdtemp(prefix="wpforge-verify-"))
    try:
        for t in T.list_templates():
            tid, proj = t["id"], tmp / t["id"].replace("-", "_")

            def scaffold(tid=tid, proj=proj):
                code, rep = _cli("new", "verify", "--template", tid, "--into", proj)
                if code:
                    return [_fail(f"template:{tid}", f"templates/{tid}", rep.get("error") or rep.get("validate", {}).get("errors"))]
                shas = []
                for n in ("a", "b"):
                    code, rep = _cli("package", proj, "--out", tmp / f"{tid}-{n}")
                    if code:
                        return [_fail(f"template:{tid}", f"templates/{tid}", rep.get("error"))]
                    shas.append(rep["sha256"])
                return [] if shas[0] == shas[1] else [_fail(f"template:{tid}", f"templates/{tid}", "two packages of the same project differ")]
            if not run.check(f"template:{tid}", scaffold, "scaffold, validate, package twice (identical)") and not quick:
                _live(run, f"render:{tid}", proj, sweep, _render_blocker())
        if quick:
            run.skip("tests", "quick mode")
            run.skip("render", "quick mode")
        elif (ROOT / "tests" / "run_tests.py").is_file():
            run.check("tests", test_failures)
        else:
            run.skip("tests", "the test suite is not part of this install")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _project(run: _Run, project: Path, quick: bool, sweep: bool) -> None:
    import shutil
    import tempfile

    def validate():
        code, rep = _cli("validate", project)
        return [_fail("validate", "project.json", e) for e in rep.get("errors", [])] or ([_fail("validate", "-", rep.get("error"))] if code else [])

    def package():
        tmp = Path(tempfile.mkdtemp(prefix="wpforge-verify-"))
        try:
            code, rep = _cli("package", project, "--out", tmp)
            errs = (rep.get("validate") or {}).get("errors") or [rep.get("error")]
            return ([_fail("package", "<archive>", e) for e in errs], None) if code else ([], f"{len(rep['files'])} files, {rep['bytes']} bytes")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def review():
        code, rep = _cli("review", project)
        if code:
            return [_fail("review", "scene.json", t) for t in rep.get("todo", [])[:5]] or [_fail("review", "-", rep.get("error"))]
        return [], f"level {rep.get('level')}" + (f"; to do: {len(rep.get('todo', []))}" if rep.get("todo") else "")

    if run.check("validate", validate):
        run.skip("package", "validate failed")
        run.skip("review", "validate failed")
        return
    run.check("package", package)
    if quick:
        run.skip("render", "quick mode")
    else:
        _live(run, "render", project, sweep, _render_blocker())
    run.check("review", review)


def run(project: Path | None, quick: bool = False, sweep: bool = False) -> dict:
    t = time.perf_counter()
    r = _Run()
    if project is None:
        _forge(r, quick, sweep)
    else:
        _project(r, project, quick, sweep)
    rendered = [c["id"] for c in r.checks if c["id"].startswith("render") and c["ok"]]
    return {"target": str(project) if project else "the forge", "mode": "quick" if quick else "full", "checks": r.checks,
            "skipped": r.skipped, "failures": r.failures, "seconds": round(time.perf_counter() - t, 1),
            "evidence": {"structural": [c["id"] for c in r.checks if not c["id"].startswith("render")],
                         "rendered": rendered,
                         "not_covered": "whether it looks good (open the capture sheet), cursor / click / audio reactions, hours on the desktop"}}
