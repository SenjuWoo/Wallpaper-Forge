"""wpforge command line. Every command prints one JSON object; exit codes: 0 ok, 1 check failed, 2 usage, 3 environment."""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import platform
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

from . import __version__, capture as C, cli_scene, oled, project as P, scene as S, shader, templates as T, tex as X, validate as V, we

FORGE_ROOT = Path(__file__).resolve().parents[2]
DATA = FORGE_ROOT / "data"
EXIT_OK, EXIT_FAIL, EXIT_USAGE, EXIT_ENV = 0, 1, 2, 3
SEMVER = re.compile(r"^\d+\.\d+\.\d+$")


def emit(obj: dict, code: int = EXIT_OK) -> int:
    obj.setdefault("forge", "wallpaper-forge")
    obj.setdefault("version", __version__)
    obj.setdefault("ok", code == EXIT_OK)
    print(json.dumps(obj, indent=2, ensure_ascii=False))
    return code


def _data(name: str) -> dict:
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def _project(arg: str) -> Path:
    """A path, or a project folder name under WE's projects/myprojects."""
    p = Path(arg)
    if p.is_dir() or p.is_absolute() or any(s in arg for s in "/\\"):
        return p.resolve()
    inst = we.find_install()
    if inst and (Path(inst.projects) / arg).is_dir():
        return Path(inst.projects) / arg
    return p.resolve()


# ---------------------------------------------------------------- commands

def cmd_doctor(a) -> int:
    forge = {"python": platform.python_version(), "python_ok": sys.version_info >= (3, 10), "root": str(FORGE_ROOT)}
    payload_err = []
    for f in ("we-facts.json", "routes.json", "oled-rules.json"):
        try:
            _data(f)
        except (OSError, ValueError) as e:
            payload_err.append(f"data/{f}: {e}")
    tchecks = []
    for t in T.list_templates():
        r = T.check(t["id"])
        tchecks.append({"id": t["id"], "errors": r["errors"]})
        payload_err += [f"template {t['id']}: {e}" for e in r["errors"]]
    forge["payload_errors"] = payload_err
    forge["templates"] = tchecks
    ps = shutil.which("powershell.exe") or shutil.which("powershell")
    tools = {"powershell": ps, "capture_available": bool(ps) and sys.platform == "win32"}
    inst = we.find_install()
    engine = {"found": bool(inst), "searched": [str(c) for c in we.candidates()]}
    if inst:
        engine.update(inst.to_dict(), running=we.is_running(), projects_exists=Path(inst.projects).is_dir(),
                      log_readable=Path(inst.log).is_file())
    failures = []
    if not forge["python_ok"]:
        failures.append({"what": "python < 3.10", "fix": "use the shared Python 3.10+ runtime"})
    if payload_err:
        failures.append({"what": "forge payload broken", "fix": "restore data/ and templates/ from git (git checkout -- data templates)"})
    if not inst:
        failures.append({"what": "Wallpaper Engine not found", "fix": "install it from Steam, or set WE_INSTALL_PATH to its folder"})
    if not tools["capture_available"]:
        failures.append({"what": "capture unavailable (needs Windows PowerShell)", "fix": "run capture on Windows"})
    code = EXIT_OK if not failures else (EXIT_ENV if forge["python_ok"] and not payload_err else EXIT_FAIL)
    return emit({"command": "doctor", "forge_health": forge, "engine": engine, "tools": tools, "failures": failures}, code)


def cmd_capabilities(a) -> int:
    parser = build_parser()
    cmds = []
    for act in parser._subparsers._group_actions:  # generated from the live parser, never a hand list
        for name, sp in act.choices.items():
            opts = []
            for o in sp._actions:
                if o.dest == "help":
                    continue
                positional_required = not o.option_strings and o.nargs not in ("?", "*")
                opts.append({"name": o.option_strings[0] if o.option_strings else o.dest, "help": o.help,
                             "required": bool(o.required) or positional_required})
            cmds.append({"command": name, "help": sp.description, "args": opts})
    return emit({"command": "capabilities", "commands": cmds, "templates": [t["id"] for t in T.list_templates()],
                 "exit_codes": {"0": "ok", "1": "check failed", "2": "usage", "3": "environment (WE missing)"}})


def cmd_plan(a) -> int:
    words = set(re.findall(r"[a-z0-9]+", a.task.lower()))
    routes = _data("routes.json")["routes"]
    scored = sorted(((len(words & set(r["match"])), r) for r in routes), key=lambda x: -x[0])
    best = scored[0][1] if scored[0][0] > 0 else routes[0]
    facts = {f["id"]: f for f in _data("we-facts.json")["facts"]}
    return emit({"command": "plan", "task": a.task, "route": best["id"], "summary": best["summary"], "steps": best["steps"],
                 "facts": [facts[i] for i in best["facts"] if i in facts], "avoid": best["avoid"],
                 "oled_rules": _data("oled-rules.json")["design_rules"] if "oled" in words else None,
                 "alternatives": [r["id"] for s, r in scored[1:] if s > 0],
                 "playbook": str(Path(__file__).resolve().parents[2] / "docs" / "PLAYBOOK.md"),
                 "read_first": "the playbook, once: what a strong scene is made of and how to build each part"})


def cmd_facts(a) -> int:
    d = _data("we-facts.json")
    facts = d["facts"]
    if a.query:
        q = a.query.lower()
        facts = [f for f in facts if q in f["id"].lower() or q in f["fact"].lower()]
    return emit({"command": "facts", "verified_against": d["verified_against"], "facts": facts})


def cmd_templates(a) -> int:
    return emit({"command": "templates", "templates": T.list_templates()})


def cmd_template_check(a) -> int:
    ids = [a.id] if a.id else [t["id"] for t in T.list_templates()]
    res = [T.check(i) for i in ids]
    return emit({"command": "template-check", "results": res}, EXIT_OK if all(not r["errors"] for r in res) else EXIT_FAIL)


def cmd_new(a) -> int:
    if a.into:
        dest = Path(a.into).resolve()
    else:
        inst = we.find_install()
        if not inst:
            return emit({"command": "new", "error": "Wallpaper Engine not found; pass --into <folder>"}, EXIT_ENV)
        if not P.NAME_RE.match(a.name.replace("-", "_")):
            return emit({"command": "new", "error": "name: lower-case letters, digits, - and _"}, EXIT_USAGE)
        dest = Path(inst.projects) / a.name
    try:
        if a.image:
            r = _new_from_image(a, dest)
        else:
            r = T.scaffold(a.template, dest, title=a.title, width=a.width, height=a.height, force=a.force)
            if a.profile:
                P.set_forge_config(dest, profile=a.profile)
    except (FileNotFoundError, FileExistsError, ValueError) as e:
        return emit({"command": "new", "error": str(e)}, EXIT_FAIL)
    for f, text in (("VERSION", "0.1.0\n"),):
        if not (dest / f).exists():
            P.write_text(dest / f, text)
    v = V.validate(dest, Path(we.find_install().assets) if we.find_install() else None)
    nxt = (f"wpforge grid \"{dest}\"  (look at it, write regions down), then wpforge recipes / mask / add-effect / add-particles, "
           f"wpforge capture \"{dest}\" --preview, wpforge review \"{dest}\"") if a.image else f"wpforge capture \"{dest}\" --preview"
    return emit({"command": "new", **r, "validate": v, "next": nxt}, EXIT_OK if v["ok"] else EXIT_FAIL)


def _new_from_image(a, dest: Path) -> dict:
    """A scene whose first layer is the picture. The canvas takes the picture's own size unless --width/--height say
    otherwise; the profile is `scene` (judged as a picture that lives) unless --profile oled asks for the true-black gate."""
    img = Path(a.image)
    if not img.is_file():
        raise FileNotFoundError(f"image not found: {img}")
    _, iw, ih = X.image_size(img.read_bytes())
    w, h = int(a.width or iw), int(a.height or ih)
    sj = dest / "scene.json"
    if sj.is_file() and P.read_json(sj).get("objects") and not a.force:
        raise FileExistsError(f"{sj} already has layers; pass --force to replace (a backup is kept)")
    dest.mkdir(parents=True, exist_ok=True)
    backed = P.backup(dest) if (sj.is_file() or (dest / "project.json").is_file()) else None
    pj = P.base_project(a.title or dest.name.replace("_", " ").replace("-", " ").title())
    if (dest / "project.json").is_file():
        old = P.read_json(dest / "project.json")
        for k in ("workshopid", "workshopurl", "contentrating", "visibility", "preview", "monetization", "approved"):
            if k in old:
                pj[k] = old[k]
    P.write_json(dest / "project.json", pj)
    P.write_json(sj, P.base_scene(w, h, "0 0 0"))
    P.set_forge_config(dest, profile=a.profile or "scene")
    layer = S.add_image_layer(dest, img, name=a.layer_name or "picture", fit=a.fit)
    return {"project": str(dest), "canvas": [w, h], "profile": a.profile or "scene", "layer": layer, "backup": str(backed) if backed else None}


def cmd_validate(a) -> int:
    proj = _project(a.project)
    inst = we.find_install()
    v = V.validate(proj, Path(inst.assets) if inst else None, oled=not a.no_oled, profile=a.profile)
    v["engine_assets_checked"] = bool(inst)
    return emit({"command": "validate", "project": str(proj), **v}, EXIT_OK if v["ok"] else EXIT_FAIL)


def cmd_lint(a) -> int:
    frag = Path(a.frag).read_text(encoding="utf-8")
    r = shader.lint(frag)
    return emit({"command": "lint", "file": a.frag, **r, "material_keys": list(shader.material_keys(frag))}, EXIT_OK if not r["errors"] else EXIT_FAIL)


def cmd_capture(a) -> int:
    proj = _project(a.project)
    inst = we.find_install()
    if not inst:
        return emit({"command": "capture", "error": "Wallpaper Engine not found"}, EXIT_ENV)
    if sys.platform != "win32":
        return emit({"command": "capture", "error": "capture needs Windows"}, EXIT_ENV)
    if not (proj / "project.json").is_file():
        return emit({"command": "capture", "project": str(proj), "error": f"no project.json in {proj}"}, EXIT_USAGE)
    out = Path(a.out) if a.out else proj / ".wpforge" / "captures" / _dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    if getattr(a, "still_camera", False) and (proj / "scene.json").is_file():
        # camera shake and parallax move every pixel, which hides which REGIONS move: render a copy without them
        import tempfile
        tmp = Path(tempfile.mkdtemp(prefix="wpforge-still-"))
        try:
            for f in P.runtime_files(proj):
                dst = tmp / f.relative_to(proj)
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(f, dst)
            scene = P.read_json(tmp / "scene.json")
            scene.get("general", {}).update(camerashake=False, cameraparallax=False)
            P.write_json(tmp / "scene.json", scene)
            a.preview = False
            a.no_gate = True                      # a diagnostic view: the real scene is gated by a normal capture
            return _capture_report(a, inst, tmp, out, "capture-still-camera", profile_of=proj)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    return _capture_report(a, inst, proj, out, "capture")


def _window_size(proj: Path, width: int | None, height: int | None) -> tuple[int, int, str | None]:
    """The capture window. By default it takes the canvas's own shape (inside 1920x1080), so the whole picture is in the
    frames; a window of another shape shows a cropped middle, and the numbers then describe only that part."""
    cw = ch = None
    try:
        o = P.read_json(proj / "scene.json")["general"]["orthogonalprojection"]
        cw, ch = float(o["width"]), float(o["height"])
    except (OSError, ValueError, KeyError, TypeError):
        pass
    if width and height:
        note = None
        if cw and ch and abs(width / height - cw / ch) > 0.02:
            note = (f"the window ({width}x{height}) is not the canvas's shape ({int(cw)}x{int(ch)}): the frames show a cropped part of the "
                    "scene; leave --width/--height out to see all of it")
        return int(width), int(height), note
    if not (cw and ch):
        return int(width or 1920), int(height or 1080), None
    if width:
        return int(width), max(2, int(round(width * ch / cw / 2)) * 2), None
    if height:
        return max(2, int(round(height * cw / ch / 2)) * 2), int(height), None
    k = min(1920 / cw, 1080 / ch)
    return max(2, int(round(cw * k / 2)) * 2), max(2, int(round(ch * k / 2)) * 2), None


def _capture_report(a, inst, proj: Path, out: Path, command: str, gate_skip: tuple = (), profile_of: Path | None = None) -> int:
    a.width, a.height, size_note = _window_size(proj, a.width, a.height)
    r = C.capture(inst, proj, out, frames=a.frames, interval_ms=a.interval, wait_ms=a.wait, width=a.width, height=a.height,
                  close=not a.keep_open, title=getattr(a, "title", None))
    report = {"command": command, "project": str(proj), "out": str(out), "capture_ok": r.get("ok"), "error": r.get("error"),
              "window": r.get("window"), "sheet": r.get("sheet"), "motion_map": r.get("motion_map"),
              "shader_errors": r.get("shader_errors", []), "log": r.get("log", []), "we_started": r.get("we_started"),
              "window_closed": r.get("closed"), "window_size": [a.width, a.height]}
    if size_note:
        report["window_note"] = size_note
    code = EXIT_OK if r.get("ok") else EXIT_FAIL
    if r.get("frames"):
        m = oled.metrics(r["frames"])
        prof = P.profile(profile_of or proj, getattr(a, "profile", None))
        g = oled.gate(m, profile=prof)
        report["profile"] = prof
        if gate_skip:
            g["checks"] = [c for c in g["checks"] if c["id"] not in gate_skip]
            g["pass"] = all(c["pass"] for c in g["checks"])
            g["skipped"] = list(gate_skip)
        if command == "capture-still-camera":      # the reference range was measured with moving cameras: not comparable here
            g["notes"] = [n for n in g.get("notes", []) if "Workshop scenes" not in n]
        report.update(frames=[f["png"] for f in r["frames"]], metrics=m, gate=g, oled_gate=g)
        report["look"] = "open sheet.jpg (all frames) and motion.jpg (where pixels moved) before judging"
        if m.get("motion_coverage", 0) >= 0.97 and not getattr(a, "still_camera", False) and command == "capture":
            report["look"] += "; everything moved (camera shake or parallax?): add --still-camera to see the regions"
        if not getattr(a, "no_gate", False) and not g["pass"]:
            code = EXIT_FAIL
        # never replace a good preview with a blank or failing render
        if getattr(a, "preview", False) and r.get("ok") and not m["blank"] and (g["pass"] or getattr(a, "no_gate", False)):
            pick = max(r["frames"], key=lambda f: f["stats"]["mean_luma"])  # the most lit frame shows the design best
            C.save_jpeg(Path(pick["png"]), proj / "preview.jpg", width=1280)
            pjp = proj / "project.json"
            pj = P.read_json(pjp)
            pj["preview"] = "preview.jpg"
            P.write_json(pjp, pj)
            report["preview"] = str(proj / "preview.jpg")
        elif getattr(a, "preview", False):
            report["preview"] = None
            report["preview_skipped"] = "render failed, blank or gate failed: existing preview kept"
    report["evidence_tier"] = "render (real Wallpaper Engine frames in a pop-out window); long-run desktop behaviour not exercised"
    if out.is_dir():
        (out / "capture.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        if command in ("capture", "capture-still-camera") and report.get("metrics"):      # `review` reads the latest one
            home = profile_of or proj
            last = home / ".wpforge" / ("last-capture.json" if command == "capture" else "last-capture-still.json")
            last.parent.mkdir(parents=True, exist_ok=True)
            last.write_text(json.dumps({k: report.get(k) for k in ("out", "capture_ok", "profile", "metrics", "gate", "shader_errors", "sheet", "motion_map")}, indent=1), encoding="utf-8")
    # stdout stays short: the per-cell grid lives in capture.json, and the old `oled_gate` key only repeats `gate` for scenes
    if isinstance(report.get("metrics"), dict) and "changed_grid" in report["metrics"]:
        report["metrics"] = {k: v for k, v in report["metrics"].items() if k != "changed_grid"}
        report["metrics"]["changed_grid"] = "in capture.json"
    if report.get("profile") != "oled":
        report.pop("oled_gate", None)
    return emit(report, code)


def cmd_sweep(a) -> int:
    """Gate the whole animation cycle: copy the project to a temp folder, shorten every `#define PERIOD` to --period
    seconds and grab --frames frames spread over one cycle. Motion is not gated (time is compressed)."""
    import tempfile
    proj = _project(a.project)
    inst = we.find_install()
    if not inst:
        return emit({"command": "sweep", "error": "Wallpaper Engine not found"}, EXIT_ENV)
    if not (proj / "project.json").is_file():
        return emit({"command": "sweep", "project": str(proj), "error": f"no project.json in {proj}"}, EXIT_USAGE)
    tmp = Path(tempfile.mkdtemp(prefix="wpforge-sweep-"))
    try:
        changed = []
        for f in P.runtime_files(proj):
            dst = tmp / f.relative_to(proj)
            dst.parent.mkdir(parents=True, exist_ok=True)
            if f.suffix == ".frag":
                src = f.read_text(encoding="utf-8")
                new, n = re.subn(r"(#define\s+PERIOD\s+)[\d.]+", lambda m: m.group(1) + f"{float(a.period):.1f}", src)
                if n:
                    changed.append(f.relative_to(proj).as_posix())
                dst.write_text(new, encoding="utf-8", newline="\n")
            else:
                shutil.copy2(f, dst)
        a.interval = max(200, int(a.period * 1000 / a.frames))
        a.preview = False
        out = Path(a.out) if a.out else proj / ".wpforge" / "captures" / ("sweep-" + _dt.datetime.now().strftime("%Y%m%d-%H%M%S"))
        if not changed:
            # stock effects and particles have no PERIOD to compress: watch the scene in real time over the same span
            print(json.dumps({"note": f"no shader defines PERIOD: {a.frames} frames over {a.period:.0f}s of real time"}), file=sys.stderr)
            return _capture_report(a, inst, proj, out, "sweep")
        print(json.dumps({"note": f"period {a.period}s in {', '.join(changed)}"}), file=sys.stderr)
        return _capture_report(a, inst, tmp, out, "sweep", gate_skip=("motion",), profile_of=proj)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def cmd_oled_check(a) -> int:
    rep = json.loads(Path(a.capture_json).read_text(encoding="utf-8"))
    if "metrics" not in rep:
        return emit({"command": "oled-check", "error": "capture.json has no metrics"}, EXIT_FAIL)
    g = oled.gate(rep["metrics"], profile=a.profile or rep.get("profile") or "oled")
    return emit({"command": "oled-check", "metrics": rep["metrics"], "gate": g, "oled_gate": g}, EXIT_OK if g["pass"] else EXIT_FAIL)


def cmd_apply(a) -> int:
    proj = _project(a.project)
    inst = we.find_install()
    if not inst:
        return emit({"command": "apply", "error": "Wallpaper Engine not found"}, EXIT_ENV)
    ok, msg = we.run_control(inst, ["-control", "openWallpaper", "-file", str(proj / "project.json"), "-monitor", str(a.monitor)])
    return emit({"command": "apply", "project": str(proj), "monitor": a.monitor, "message": msg}, EXIT_OK if ok else EXIT_FAIL)


def cmd_bump(a) -> int:
    proj = _project(a.project)
    if not SEMVER.match(a.new_version):
        return emit({"command": "bump", "error": "version must be x.y.z"}, EXIT_USAGE)
    v = V.validate(proj, Path(we.find_install().assets) if we.find_install() else None)
    if not v["ok"]:
        return emit({"command": "bump", "error": "project fails validate; fix before bumping", "validate": v}, EXIT_FAIL)
    old = (proj / "VERSION").read_text(encoding="utf-8").strip() if (proj / "VERSION").is_file() else None
    vt = lambda s: tuple(int(x) for x in s.split("."))  # noqa: E731
    if old and SEMVER.match(old) and vt(a.new_version) <= vt(old):
        return emit({"command": "bump", "error": f"{a.new_version} is not above the current {old}"}, EXIT_USAGE)
    snap = proj / ".wpforge" / "releases" / a.new_version
    if snap.exists():
        return emit({"command": "bump", "error": f"release {a.new_version} already exists at {snap}"}, EXIT_FAIL)
    staging = snap.with_name(snap.name + ".partial")
    shutil.rmtree(staging, ignore_errors=True)  # a crashed earlier attempt never blocks a retry
    for f in P.runtime_files(proj):
        dst = staging / f.relative_to(proj)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(f, dst)
    staging.replace(snap)
    P.write_text(proj / "VERSION", a.new_version + "\n")
    cl = proj / "CHANGELOG.txt"
    prev = cl.read_text(encoding="utf-8") if cl.is_file() else ""
    entry = f"{a.new_version} - {_dt.date.today().isoformat()}\n  {a.note or 'release'}\n\n"
    P.write_text(cl, entry + prev)
    P.write_text(proj / ".wpforge" / "last-known-good.txt", a.new_version + "\n")
    return emit({"command": "bump", "project": str(proj), "from": old, "to": a.new_version, "snapshot": str(snap)})


def cmd_package(a) -> int:
    proj = _project(a.project)
    v = V.validate(proj, Path(we.find_install().assets) if we.find_install() else None)
    if not v["ok"]:
        return emit({"command": "package", "error": "project fails validate", "validate": v}, EXIT_FAIL)
    ver = (proj / "VERSION").read_text(encoding="utf-8").strip() if (proj / "VERSION").is_file() else "0.0.0"
    out = Path(a.out) if a.out else proj / ".wpforge" / "dist"
    out.mkdir(parents=True, exist_ok=True)
    z = out / f"{proj.name}-{ver}.zip"
    files = P.runtime_files(proj, exclude=a.exclude)
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in files:  # fixed timestamps + sorted order = identical bytes on rebuild
            zi = zipfile.ZipInfo(f.relative_to(proj).as_posix(), date_time=(2020, 1, 1, 0, 0, 0))
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.external_attr = 0o644 << 16
            zf.writestr(zi, f.read_bytes())
    import hashlib
    sha = hashlib.sha256(z.read_bytes()).hexdigest()
    return emit({"command": "package", "zip": str(z), "sha256": sha, "bytes": z.stat().st_size,
                 "excluded": sorted(set(P.forge_config(proj).get("exclude", [])) | set(a.exclude or [])),
                 "files": [f.relative_to(proj).as_posix() for f in files]})


def _probe_video(path: Path) -> dict:
    """ffprobe the first video stream; {} when ffprobe is not installed (optional tool)."""
    exe = shutil.which("ffprobe")
    if not exe:
        return {}
    r = subprocess.run([exe, "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=codec_name,pix_fmt,width,height", "-of", "json", str(path)], capture_output=True, text=True)
    try:
        return (json.loads(r.stdout).get("streams") or [{}])[0]
    except ValueError:
        return {}


def cmd_tex(a) -> int:
    src = Path(a.src)
    if not src.is_file():
        return emit({"command": "tex", "error": f"not found: {src}"}, EXIT_USAGE)
    if a.action == "info":
        return emit({"command": "tex", "file": str(src), **X.info(src.read_bytes())})
    if not a.out:
        return emit({"command": "tex", "error": "give the output .tex path"}, EXIT_USAGE)
    out = Path(a.out)
    warnings = []
    if a.action == "image" and not a.raw:
        data, meta = X.embedded_tex(src.read_bytes(), clamp=not a.repeat)   # PNG/JPEG stored as it is: any size, small file
    elif a.action == "image":
        w, h, rgba = X.read_png(src)
        data, meta = X.image_tex(w, h, rgba)
        if meta["padded"]:
            warnings.append("not a power of two: padded; padded textures are not yet verified in the engine")
    else:
        probe = _probe_video(src)
        if a.size:
            w, h = (int(v) for v in a.size.lower().split("x"))
        elif probe.get("width"):
            w, h = probe["width"], probe["height"]
        else:
            return emit({"command": "tex", "error": "ffprobe not found: pass --size WxH"}, EXIT_USAGE)
        if not probe:
            warnings.append("ffprobe not found: codec and pixel format not checked")
        elif probe.get("codec_name") != "h264" or probe.get("pix_fmt") != "yuv420p":
            warnings.append(f"{probe.get('codec_name')}/{probe.get('pix_fmt')}: WE decodes with Media Foundation; "
                            "re-encode to h264 yuv420p (High 4:4:4 shows black)")
        data, meta = X.video_tex(src.read_bytes(), w, h)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)
    return emit({"command": "tex", "out": str(out), "bytes": len(data), **meta, "warnings": warnings,
                 "next": "reference it as materials/<path without .tex> in the material's textures and list it in "
                         "the effect's dependencies"})


# ---------------------------------------------------------------- parser

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="wpforge", description="Wallpaper Forge: build, check, capture and package Wallpaper Engine scene wallpapers.")
    p.add_argument("--version", action="version", version=f"wpforge {__version__}")
    sub = p.add_subparsers(dest="cmd", metavar="<command>")

    def add(name, fn, desc):
        sp = sub.add_parser(name, description=desc, help=desc)
        sp.set_defaults(fn=fn)
        return sp

    add("doctor", cmd_doctor, "Check forge health, WE discovery and capture tooling separately")
    add("capabilities", cmd_capabilities, "List commands and options (generated from this parser)")
    sp = add("plan", cmd_plan, "Route a wallpaper request: steps, verified facts, what to avoid")
    sp.add_argument("task", help="the request in plain words")
    sp = add("facts", cmd_facts, "Query verified Wallpaper Engine facts (with provenance)")
    sp.add_argument("query", nargs="?", help="substring to filter by id or text")
    add("templates", cmd_templates, "List project templates")
    sp = add("template-check", cmd_template_check, "Check templates: shader lint and property/material-key consistency")
    sp.add_argument("id", nargs="?", help="template id (default: all)")
    sp = add("new", cmd_new, "Create a scene project from a template (in WE myprojects, or --into a folder)")
    sp.add_argument("name", help="project folder name (ignored with --into)")
    sp.add_argument("--template", default="oled-aurora", help="template id (default oled-aurora)")
    sp.add_argument("--title", help="wallpaper title")
    sp.add_argument("--width", type=int, help="canvas width (default from template)")
    sp.add_argument("--height", type=int, help="canvas height")
    sp.add_argument("--into", help="existing or new folder to build in")
    sp.add_argument("--force", action="store_true", help="replace an existing scene with layers (backup kept in .wpforge)")
    sp.add_argument("--image", help="start from a still picture (PNG/JPEG) instead of a template: it becomes the first layer")
    sp.add_argument("--fit", choices=["cover", "contain", "none"], default="cover", help="with --image: how the picture fills the canvas")
    sp.add_argument("--layer-name", help="with --image: name of the picture layer (default picture)")
    sp.add_argument("--profile", choices=list(P.PROFILES), help="gate profile: oled (true black) or scene (a picture that lives); default oled, scene with --image")
    sp = add("validate", cmd_validate, "Structural validation (files, effects, bindings, shader lint, OLED scene settings)")
    sp.add_argument("project", help="project folder or name under myprojects")
    sp.add_argument("--no-oled", action="store_true", help="skip OLED scene rules")
    sp.add_argument("--profile", choices=list(P.PROFILES), help="override the project's gate profile")
    sp = add("lint", cmd_lint, "Lint one fragment shader against WE's dialect")
    sp.add_argument("frag", help=".frag file")
    sp = add("capture", cmd_capture, "Render in a WE pop-out window, grab PNG frames, run the OLED gate (desktop untouched)")
    sp.add_argument("project", help="project folder or name")
    sp.add_argument("--frames", type=int, default=4, help="frames to grab (default 4)")
    sp.add_argument("--interval", type=int, default=2000, help="ms between frames (default 2000)")
    sp.add_argument("--wait", type=int, default=6000, help="ms to wait for load (default 6000)")
    sp.add_argument("--width", type=int, help="window width (default: the canvas's shape inside 1920x1080)")
    sp.add_argument("--height", type=int, help="window height")
    sp.add_argument("--out", help="output folder (default <project>/.wpforge/captures/<ts>)")
    sp.add_argument("--preview", action="store_true", help="write preview.jpg and set it in project.json")
    sp.add_argument("--no-gate", action="store_true", help="report OLED metrics without failing on them")
    sp.add_argument("--keep-open", action="store_true", help="leave the pop-out window open")
    sp.add_argument("--title", help="pop-out window title (default: unique per run, so parallel captures never mix)")
    sp.add_argument("--profile", choices=list(P.PROFILES), help="override the project's gate profile")
    sp.add_argument("--still-camera", action="store_true", help="render a copy with camera shake and parallax off, so motion.jpg shows which regions move")
    sp = add("sweep", cmd_sweep, "Gate the whole animation cycle: temp copy with a shortened PERIOD, frames across one cycle")
    sp.add_argument("project", help="project folder or name")
    sp.add_argument("--period", type=float, default=40.0, help="compressed cycle length in seconds (default 40)")
    sp.add_argument("--frames", type=int, default=16, help="frames across the cycle (default 16)")
    sp.add_argument("--wait", type=int, default=6000, help="ms to wait for load (default 6000)")
    sp.add_argument("--width", type=int, help="window width (default: the canvas's shape inside 1920x1080)")
    sp.add_argument("--height", type=int, help="window height")
    sp.add_argument("--out", help="output folder (default <project>/.wpforge/captures/sweep-<ts>)")
    sp.add_argument("--no-gate", action="store_true", help="report without failing")
    sp.add_argument("--keep-open", action="store_true", help="leave the pop-out window open")
    sp.add_argument("--title", help="pop-out window title (default: unique per run)")
    sp.add_argument("--profile", choices=list(P.PROFILES), help="override the project's gate profile")
    sp = add("oled-check", cmd_oled_check, "Re-run the gate on a saved capture.json")
    sp.add_argument("capture_json", help="path to capture.json")
    sp.add_argument("--profile", choices=list(P.PROFILES), help="gate profile (default: the one the capture used)")
    sp = add("apply", cmd_apply, "Set the project as the desktop wallpaper (explicit; changes the user's wallpaper)")
    sp.add_argument("project", help="project folder or name")
    sp.add_argument("--monitor", type=int, default=0, help="monitor index (default 0)")
    sp = add("bump", cmd_bump, "Validate, snapshot runtime files as last known good, set VERSION, prepend CHANGELOG.txt")
    sp.add_argument("project", help="project folder or name")
    sp.add_argument("new_version", help="x.y.z")
    sp.add_argument("--note", help="changelog line")
    sp = add("tex", cmd_tex, "Write a .tex texture from a PNG or an mp4 (video texture), or read a .tex header")
    sp.add_argument("action", choices=["image", "video", "info"], help="image: PNG -> .tex; video: mp4 -> .tex; info: read a .tex")
    sp.add_argument("src", help="input PNG, mp4 or .tex")
    sp.add_argument("out", nargs="?", help="output .tex (image, video)")
    sp.add_argument("--size", help="video size WxH when ffprobe is not installed")
    sp.add_argument("--raw", action="store_true", help="image: store uncompressed RGBA (PNG only) instead of embedding the file")
    sp.add_argument("--repeat", action="store_true", help="image: tile the texture instead of clamping at its edges (noise, patterns)")
    sp = add("package", cmd_package, "Zip runtime files only (no docs, state, cache, backups); reproducible bytes")
    sp.add_argument("project", help="project folder or name")
    sp.add_argument("--out", help="output folder (default <project>/.wpforge/dist)")
    sp.add_argument("--exclude", action="append", metavar="GLOB", help="leave files out (e.g. art/*, *.psd); repeatable; wpforge.json \"exclude\" does the same for good")
    cli_scene.register(add, emit, _project)
    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    try:
        a = parser.parse_args(argv)
    except SystemExit as e:
        return int(e.code or 0) if e.code in (0, None) else EXIT_USAGE
    if not getattr(a, "fn", None):
        parser.print_help()
        return EXIT_USAGE
    try:
        return a.fn(a)
    except Exception as e:  # last-resort: still emit JSON so an agent can parse the failure
        return emit({"command": a.cmd, "error": f"{type(e).__name__}: {e}"}, EXIT_FAIL)
