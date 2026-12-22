"""wpforge command line. Every command prints one JSON object; exit codes: 0 ok, 1 check failed, 2 usage, 3 environment."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from . import __version__, cli_scene, project as P
from .core import EXIT_OK, EXIT_FAIL, EXIT_USAGE, EXIT_ENV, CliError, above, at_least, describe, lazy, powershell_exe

# loaded on first use: `wpforge --help`, `plan` and `facts` never pay for the capture or texture code
C, oled, S, shader, T, X, V, we, AI = (lazy(n) for n in ("capture", "oled", "scene", "shader", "templates", "tex", "validate", "we", "aiprov"))

FORGE_ROOT = Path(__file__).resolve().parents[2]
DATA = FORGE_ROOT / "data"
SEMVER = re.compile(r"^\d+\.\d+\.\d+$")
EXAMPLES: dict[str, str] = {}      # command -> one working call, filled by build_parser; shown with every usage error


def emit(obj: dict, code: int = EXIT_OK) -> int:
    obj.setdefault("forge", "wallpaper-forge")
    obj.setdefault("version", __version__)
    obj.setdefault("ok", code == EXIT_OK)
    if code == EXIT_USAGE:                        # every usage error carries a fix and the one command to run next
        cmd = str(obj.get("command") or "").split(" ")[0]
        if cmd in EXAMPLES:
            obj.setdefault("fix", f"call it as its usage says, e.g. {EXAMPLES[cmd]}")
        obj.setdefault("fix", "see the command's options")
        obj.setdefault("next", f"wpforge capabilities {cmd}" if cmd in EXAMPLES else "wpforge capabilities")
    try:
        tty = sys.stdout.isatty()
    except (AttributeError, ValueError):
        tty = False
    # indented for a person at a terminal, compact for a pipe (agents, scripts): same JSON, a third fewer bytes
    print(json.dumps(obj, indent=2, ensure_ascii=False) if tty else json.dumps(obj, ensure_ascii=False, separators=(",", ":")))
    return code


def _data(name: str) -> dict:
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def _now(fmt: str = "%Y%m%d-%H%M%S") -> str:
    import datetime
    return datetime.datetime.now().strftime(fmt)


def _assets() -> Path | None:
    inst = we.find_install()
    return Path(inst.assets) if inst else None


def _project(arg: str) -> Path:
    """A project folder, or the name of one under Wallpaper Engine's projects/myprojects. A folder without project.json
    is a usage error that lists every place looked in."""
    p = Path(arg)
    tried = [p.resolve()]
    if not (p.is_dir() or p.is_absolute() or any(s in arg for s in "/\\")):
        inst = we.find_install()
        if inst:
            tried.append(Path(inst.projects) / arg)
    hit = next((t for t in tried if (t / "project.json").is_file()), None)
    if hit is None:
        raise CliError(f"no Wallpaper Engine project '{arg}' (no project.json there)", EXIT_USAGE, tried=[str(t) for t in tried],
                       accepts="a folder that holds project.json, or the name of a folder under Wallpaper Engine's projects/myprojects",
                       fix="wpforge new <name> --image <picture>   (or --template oled-aurora) creates one")
    return hit


def _file(arg: str, what: str) -> Path:
    p = Path(arg)
    if not p.is_file():
        raise CliError(f"{what} not found: {arg}", EXIT_USAGE, tried=[str(p.resolve())])
    return p


# ---------------------------------------------------------------- commands

def cmd_doctor(a) -> int:
    """Three causes, reported apart: the forge's own payload, the toolchain it runs on, and the engine it drives."""
    import platform
    from . import verify
    forge = {"python": platform.python_version(), "python_ok": sys.version_info >= (3, 10), "root": str(FORGE_ROOT)}
    payload = verify.payload_failures()
    forge["payload_errors"] = [f"{f['file']}: {f['cause']}" for f in payload]
    forge["templates"] = [{"id": t["id"], "errors": [f["cause"] for f in payload if f["file"] == f"templates/{t['id']}"]}
                          for t in T.list_templates()]
    ps = powershell_exe()
    try:
        ai_providers = AI.status()
    except Exception as e:  # doctor reports causes apart; a broken pins file is payload, listed below
        ai_providers = {"ready": {}, "error": describe(e)}
    tools = {"powershell": ps, "capture_available": bool(ps) and sys.platform == "win32", "machine_lock": C.lock_tool() is not None,
             "ai_providers": ai_providers}
    inst = we.find_install()
    engine = {"found": bool(inst), "searched": [str(c) for c in we.candidates()]}
    if inst:
        engine.update(inst.to_dict(), running=we.is_running(), projects_exists=Path(inst.projects).is_dir(),
                      log_readable=Path(inst.log).is_file())
    failures = []
    if not forge["python_ok"]:
        failures.append({"area": "toolchain", "what": "python < 3.10", "fix": "use Python 3.10 or newer"})
    if payload:
        failures.append({"area": "payload", "what": "forge payload broken: " + "; ".join(forge["payload_errors"][:3]),
                         "fix": "restore the forge's own files: git checkout -- data templates   (or reinstall the release zip)"})
    if not inst:
        failures.append({"area": "engine", "what": "Wallpaper Engine not found",
                         "fix": "install it from Steam, or set WE_INSTALL_PATH to its folder (the one holding wallpaper64.exe)"})
    if not tools["capture_available"]:
        failures.append({"area": "toolchain", "what": "capture unavailable (needs Windows PowerShell)", "fix": "run capture, sweep, grid and cut on Windows"})
    warnings = []
    copies = verify.skill_drift()
    stale = [s for s in copies if s["state"] != "match"]
    skills = {"copies": len(copies), "match": len(copies) - len(stale), "stale": stale}
    if stale:
        warnings.append({"area": "agent skill", "what": f"{len(stale)} of {len(copies)} installed skill copies differ from this "
                                                         "checkout by content (skill_installed.stale)",
                         "fix": f"run .\\Install.ps1 in {FORGE_ROOT} (copies the skill, keeps one backup)"})
    for s in verify.missing_settings():
        warnings.append({"area": "setting", "what": f"{s['setting']} names a path that does not exist: {s['path']}",
                         "fix": f"correct or clear {s['setting']}"})
    code = EXIT_OK if not failures else (EXIT_ENV if forge["python_ok"] and not payload else EXIT_FAIL)
    return emit({"command": "doctor", "forge_health": forge, "engine": engine, "tools": tools, "failures": failures,
                 "skill_installed": skills, "warnings": warnings,
                 "next": "wpforge verify --quick checks the recipes against this engine version"}, code)


def cmd_capabilities(a) -> int:
    parser = build_parser()
    cmds = []
    brief = not (a.full or a.name)                 # brief by default; one command or --full carries the options
    for act in parser._subparsers._group_actions:  # generated from the live parser, never a hand list
        for name, sp in act.choices.items():
            if a.name and name != a.name:
                continue
            if brief:
                entry = {"command": name, "help": sp.description}
                if getattr(a, "examples", False):
                    entry["example"] = EXAMPLES.get(name)
                cmds.append(entry)
                continue
            opts = []
            for o in sp._actions:
                if o.dest == "help":
                    continue
                positional_required = not o.option_strings and o.nargs not in ("?", "*")
                opts.append({"name": o.option_strings[0] if o.option_strings else o.dest, "help": o.help,
                             "required": bool(o.required) or positional_required})
            entry = {"command": name, "help": sp.description, "args": opts}
            if getattr(a, "examples", False) or a.name:   # worked examples are on demand, never in a default listing
                entry["example"] = EXAMPLES.get(name)
            cmds.append(entry)
    if a.name and not cmds:
        raise CliError(f"no command '{a.name}'", EXIT_USAGE, **_nearest(a.name, list(EXAMPLES)))
    out = {"command": "capabilities", "commands": cmds}
    if not a.name:
        out.update(templates=[t["id"] for t in T.list_templates()],
                   exit_codes={"0": "ok", "1": "check failed", "2": "usage", "3": "environment (WE missing)"})
    if brief:
        out["next"] = ("wpforge capabilities <command> lists one command's options and an example; --full lists every "
                       "command's options; --examples adds one working call per command")
    return emit(out)


def cmd_verify(a) -> int:
    from . import verify
    proj = _project(a.project) if a.project else None
    r = verify.run(proj, quick=a.quick, sweep=a.sweep)
    return emit({"command": "verify", **r}, EXIT_OK if not r["failures"] else EXIT_FAIL)


def route_rubric(route: dict, routes: list) -> list | None:
    """A route's rubric; `rubric_from` prepends another route's lines whose label ("label: ...") it does not override."""
    own = route.get("rubric")
    src = next((r for r in routes if r["id"] == route.get("rubric_from")), None)
    if not src:
        return own
    labels = {line.split(":", 1)[0] for line in own or []}
    return [line for line in src.get("rubric") or [] if line.split(":", 1)[0] not in labels] + list(own or [])


def plan_recipes(words: set) -> list[dict]:
    """The recipes whose `match` words the request names, each with the command that uses it."""
    use = {"effects": "wpforge add-effect <project> picture {} --mask masks/<name>",
           "particles": "wpforge add-particles <project> {} --x <px> --y <px>"}
    rec = _data("recipes.json")
    return [{"id": r["id"], "for": r["for"], "use": use.get(kind, "wpforge recipes {}   (how to build it)").format(r["id"])}
            for kind in ("effects", "particles", "techniques", "looks", "interactions") for r in rec[kind]
            if words & set(r["match"])]


def cmd_plan(a) -> int:
    said = set(re.findall(r"[a-z0-9]+", a.task.lower()))
    words = said | {w[:-1] for w in said if len(w) > 3 and w.endswith("s")}          # lanterns -> lantern
    routes = _data("routes.json")["routes"]
    fits = plan_recipes(words)
    text = " ".join(re.findall(r"[a-z0-9]+", a.task.lower()))                         # "is black" is a fault, "black" a colour
    hits = {r["id"]: sorted(w for w in r["match"] if (f" {w} " in f" {text} " if " " in w else w in words)) for r in routes}
    # snow, hair, a lantern: things in a picture. They speak for the picture route even when nobody says "picture".
    pictured = [f["id"] for f in fits if "wpforge recipes" not in f["use"] or f["id"] == "hanging-mass-swing"]
    score = {k: len(v) + (len(pictured) if k == "image-scene" else 0) for k, v in hits.items()}
    order = sorted(routes, key=lambda r: -score[r["id"]])
    if a.route:
        best = next((r for r in routes if r["id"] == a.route), None)
        if not best:
            raise CliError(f"no route '{a.route}'", EXIT_USAGE, routes=[r["id"] for r in routes],
                           fix="pick one of `routes`, or leave --route out", next=f"wpforge plan \"{a.task}\"")
    else:
        best = order[0] if score[order[0]["id"]] else next(r for r in routes if r["id"] == "image-scene")
    guess = not a.route and not score[best["id"]]
    others = [r for r in order if r is not best and (score[r["id"]] or guess)]
    facts = {f["id"]: f for f in _data("we-facts.json")["facts"]}
    return emit({"command": "plan", "task": a.task, "route": best["id"], "matched": hits[best["id"]],
                 **({"guess": "nothing in the request names a route, so this is the general one; `other_routes` has the rest"} if guess else {}),
                 "summary": best["summary"], "steps": best["steps"],
                 "recipes": fits if best["id"] in ("image-scene", "interactive-scene") else [],
                 "facts": [facts[i] for i in best["facts"] if i in facts], "avoid": best["avoid"],
                 "confirm_once": best.get("directions"), "motion_rubric": route_rubric(best, routes),
                 "oled_rules": _data("oled-rules.json")["design_rules"] if "oled" in words else None,
                 "alternatives": [r["id"] for r in others if score[r["id"]]],
                 "other_routes": [{"route": r["id"], "matched": hits[r["id"]], "summary": r["summary"].split(". ")[0].rstrip(".") + ".",
                                   "steps": f"wpforge plan \"{a.task}\" --route {r['id']}"} for r in others],
                 "playbook": str(FORGE_ROOT / "docs" / "PLAYBOOK.md"),
                 "read_first": "the playbook, once: what a strong scene is made of and how to build each part"})


def cmd_facts(a) -> int:
    d = _data("we-facts.json")
    facts = d["facts"]
    if a.query:
        q = a.query.lower()
        facts = [f for f in facts if q in f["id"].lower() or q in f["fact"].lower()]
    elif not a.all:                                # an index by default: the whole set is over 20 KB
        index = [{"id": f["id"], "fact": f["fact"] if len(f["fact"]) <= 80 else f["fact"][:77].rstrip() + "..."} for f in facts]
        return emit({"command": "facts", "verified_against": d["verified_against"], "index": index,
                     "next": "wpforge facts <id or word> prints the matching facts in full with their source; --all prints every fact"})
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
    v = V.validate(dest, _assets())
    nxt = (f"wpforge grid \"{dest}\"  (look at it, write regions down), then wpforge recipes / mask / add-effect / add-particles, "
           f"wpforge capture \"{dest}\" --preview, wpforge review \"{dest}\"") if a.image else f"wpforge capture \"{dest}\" --preview"
    return emit({"command": "new", **r, "validate": v, "next": nxt}, EXIT_OK if v["ok"] else EXIT_FAIL)


def _new_from_image(a, dest: Path) -> dict:
    """A scene whose first layer is the picture. The canvas takes the picture's own size unless --width/--height say
    otherwise; the profile is `scene` (judged as a picture that lives) unless --profile oled asks for the true-black gate."""
    img = _file(a.image, "image")
    _, _, iw, ih = X.picture(img)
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
    frag = _file(a.frag, "shader file").read_text(encoding="utf-8")
    r = shader.lint(frag)
    return emit({"command": "lint", "file": a.frag, **r, "material_keys": list(shader.material_keys(frag))}, EXIT_OK if not r["errors"] else EXIT_FAIL)


def cmd_capture(a) -> int:
    proj = _project(a.project)
    inst = we.find_install()
    if not inst:
        return emit({"command": "capture", "error": "Wallpaper Engine not found"}, EXIT_ENV)
    if sys.platform != "win32":
        return emit({"command": "capture", "error": "capture needs Windows"}, EXIT_ENV)
    out = Path(a.out) if a.out else proj / ".wpforge" / "captures" / _now()
    if getattr(a, "still_camera", False) and (proj / "scene.json").is_file():
        # camera shake and parallax move every pixel, which hides which REGIONS move: render a copy without them
        import shutil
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


def _look_hint(m: dict, command: str, still_camera: bool) -> str:
    """What to open before judging; a capture where every cell moved points at camera shake or parallax. A one-frame
    capture has no motion measure (`motion_coverage` None) and gets the plain hint."""
    look = "open sheet.jpg (all frames) and motion.jpg (where pixels moved) before judging"
    if (m.get("motion_coverage") or 0) >= 0.97 and not still_camera and command == "capture":
        look += "; everything moved (camera shake or parallax?): add --still-camera to see the regions"
    return look


def _expects_motion(proj: Path, home: Path) -> bool:
    """The project should move: its last capture moved, a shader has a PERIOD, or the scene carries effects, particles or
    scripts. A still picture with nothing on it is allowed to render identical frames."""
    try:
        last = json.loads((home / ".wpforge" / "last-capture.json").read_text(encoding="utf-8")).get("metrics") or {}
        if (last.get("motion_mean") or 0) > 0 or (last.get("motion_coverage") or 0) > 0:
            return True
    except (OSError, ValueError, AttributeError):
        pass
    for f in proj.glob("shaders/**/*.frag"):
        try:
            if re.search(r"#define\s+PERIOD\b", f.read_text(encoding="utf-8", errors="replace")):
                return True
        except OSError:
            pass
    try:
        objs = P.read_json(proj / "scene.json").get("objects") or []
    except (OSError, ValueError):
        return False
    return any(o.get("effects") or o.get("particle") or "script" in json.dumps(o) for o in objs if isinstance(o, dict))


def _suspect_frames(m: dict, proj: Path, home: Path) -> str | None:
    """Why a frame set looks like a failed render (blank, or frozen where motion is expected), else None."""
    if m.get("blank"):
        return "blank: every frame is black"
    frozen = (m.get("frames") or 0) >= 2 and not m.get("motion_mean") and not (m.get("changed_share") or 0) \
        and not (m.get("motion_coverage") or 0)
    if frozen and _expects_motion(proj, home):
        return "frozen: every frame identical on a project that should move"
    return None


def _capture_report(a, inst, proj: Path, out: Path, command: str, gate_skip: tuple = (), profile_of: Path | None = None,
                    note: str | None = None) -> int:
    a.width, a.height, size_note = _window_size(proj, a.width, a.height)

    def grab() -> dict:
        return C.capture(inst, proj, out, frames=a.frames, interval_ms=a.interval, wait_ms=a.wait, width=a.width, height=a.height,
                         close=not a.keep_open, title=getattr(a, "title", None))
    r = grab()
    retried = None
    if r.get("ok") and r.get("frames") and not a.keep_open:
        # a render under load can come back blank or frozen: grab once more, never loop (--keep-open: the first window
        # stays, so no second one is opened beside it)
        why = _suspect_frames(oled.metrics(r["frames"]), proj, profile_of or proj)
        if why:
            first = r
            r = grab()
            again = _suspect_frames(oled.metrics(r["frames"]), proj, profile_of or proj) if r.get("ok") and r.get("frames") else "second grab failed"
            retried = {"reason": why, "first_seconds": first.get("seconds"),
                       "second": again or "ok: the second grab rendered and moved"}
            if not (r.get("ok") and r.get("frames")):
                r = first                                  # keep the evidence that exists
    report = {"command": command, "project": str(proj), "out": str(out), "capture_ok": r.get("ok"), "error": r.get("error"),
              "window": r.get("window"), "sheet": r.get("sheet"), "motion_map": r.get("motion_map"),
              "shader_errors": r.get("shader_errors", []), "log": r.get("log", []), "we_started": r.get("we_started"),
              "window_closed": r.get("closed"), "window_size": [a.width, a.height], "focus": r.get("focus"),
              "lock": r.get("lock"), "seconds": r.get("seconds")}
    if retried:
        report["retried"] = retried
    if r.get("gpu"):
        report["gpu"] = r["gpu"]
    if r.get("picture_error"):
        report["picture_error"] = r["picture_error"]          # sheet or motion map failed; the frames are intact
    if r.get("restored_from_minimised"):
        report["restored_from_minimised"] = r["restored_from_minimised"]   # the pop-out was minimised and brought back
    if r.get("engine_path"):
        report["engine_path"] = r["engine_path"]
    if r.get("fix"):
        report["fix"] = r["fix"]
    if note:
        report["note"] = note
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
        report["look"] = _look_hint(m, command, getattr(a, "still_camera", False))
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
        home = profile_of or proj
        if not getattr(a, "out", None):               # the forge's own capture folder: keep the newest few, not every run
            report["pruned"] = P.prune(home / ".wpforge" / "captures", keep=P.KEEP_CAPTURES)
        (out / "capture.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        if command in ("capture", "capture-still-camera") and report.get("metrics"):      # `review` reads the latest one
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
    import shutil
    import tempfile
    proj = _project(a.project)
    inst = we.find_install()
    if not inst:
        return emit({"command": "sweep", "error": "Wallpaper Engine not found"}, EXIT_ENV)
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
        out = Path(a.out) if a.out else proj / ".wpforge" / "captures" / ("sweep-" + _now())
        if not changed:
            # stock effects and particles have no PERIOD to compress: watch the scene in real time over the same span
            return _capture_report(a, inst, proj, out, "sweep",
                                   note=f"no shader defines PERIOD: {a.frames} frames over {a.period:.0f}s of real time")
        return _capture_report(a, inst, tmp, out, "sweep", gate_skip=("motion",), profile_of=proj,
                               note=f"cycle compressed to {a.period:g}s in {', '.join(changed)}; motion is not gated")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def cmd_oled_check(a) -> int:
    try:
        rep = json.loads(_file(a.capture_json, "capture.json").read_text(encoding="utf-8"))
    except ValueError as e:
        raise CliError(f"{a.capture_json} is not JSON: {e}", EXIT_USAGE) from None
    if not isinstance(rep.get("metrics"), dict):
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
    import shutil
    v = V.validate(proj, _assets())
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
    P.replace(staging, snap)                    # a scanner holding a fresh copy must not fail the release
    P.write_text(proj / "VERSION", a.new_version + "\n")
    cl = proj / "CHANGELOG.txt"
    prev = cl.read_text(encoding="utf-8") if cl.is_file() else ""
    entry = f"{a.new_version} - {_now('%Y-%m-%d')}\n  {a.note or 'release'}\n\n"
    P.write_text(cl, entry + prev)
    P.write_text(proj / ".wpforge" / "last-known-good.txt", a.new_version + "\n")
    # this release and the one before it (the rollback) stay; older snapshots, zips and overwrite backups go
    pruned = (P.prune(snap.parent, keep=2, key=P.version_key) + P.prune(proj / ".wpforge" / "dist", keep=2, pattern="*.zip", key=P.zip_version_key)
              + P.prune(proj / ".wpforge", keep=2, pattern="backup-[0-9]*"))
    return emit({"command": "bump", "project": str(proj), "from": old, "to": a.new_version, "snapshot": str(snap),
                 "rollback": old if old and (snap.parent / old).is_dir() else None, "pruned": pruned})


def cmd_package(a) -> int:
    proj = _project(a.project)
    import hashlib
    import shutil
    import tempfile
    import zipfile
    assets = _assets()
    v = V.validate(proj, assets)
    if not v["ok"]:
        return emit({"command": "package", "error": "project fails validate", "validate": v}, EXIT_FAIL)
    ver = (proj / "VERSION").read_text(encoding="utf-8").strip() if (proj / "VERSION").is_file() else "0.0.0"
    out = Path(a.out) if a.out else proj / ".wpforge" / "dist"
    out.mkdir(parents=True, exist_ok=True)
    z = out / f"{proj.name}-{ver}.zip"
    part = z.with_name(z.name + ".partial")
    files = P.runtime_files(proj, exclude=a.exclude)
    excluded = sorted(set(P.forge_config(proj).get("exclude", [])) | set(a.exclude or []))
    with zipfile.ZipFile(part, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in files:  # fixed timestamps + sorted order = identical bytes on rebuild
            zi = zipfile.ZipInfo(f.relative_to(proj).as_posix(), date_time=(2020, 1, 1, 0, 0, 0))
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.external_attr = 0o644 << 16
            zf.writestr(zi, f.read_bytes())
    # the archive is what people get: unpack it and validate THAT, so an exclude that removed a file the scene needs
    # fails here and not on someone's desktop
    tmp = Path(tempfile.mkdtemp(prefix="wpforge-pkg-"))
    try:
        with zipfile.ZipFile(part) as zf:
            zf.extractall(tmp)
        shipped = V.validate(tmp, assets, profile=P.profile(proj))   # wpforge.json does not ship
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if not shipped["ok"]:
        part.unlink(missing_ok=True)
        return emit({"command": "package", "error": "the archive would not load: a file the wallpaper needs is left out",
                     "excluded": excluded, "validate": {**shipped, "errors": [e.replace(str(tmp), "<archive>") for e in shipped["errors"]]},
                     "fix": "drop the --exclude pattern (or the wpforge.json \"exclude\" entry) that matches the missing file"}, EXIT_FAIL)
    P.replace(part, z)
    sha = hashlib.sha256(z.read_bytes()).hexdigest()
    pruned = P.prune(out, keep=2, pattern=f"{proj.name}-*.zip", key=P.zip_version_key, always=z) if not a.out else []
    return emit({"command": "package", "zip": str(z), "sha256": sha, "bytes": z.stat().st_size, "excluded": excluded,
                 "archive_validated": True, "pruned": pruned, "files": [f.relative_to(proj).as_posix() for f in files]})


def _probe_video(path: Path) -> dict:
    """ffprobe the first video stream; {} when ffprobe is not installed (optional tool)."""
    import shutil
    import subprocess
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
    src = _file(a.src, "input file")
    if a.action == "info":
        info = X.info(src.read_bytes())
        if info.get("kind") == "unknown":
            raise CliError(f"{src}: not a texture this forge reads ({info.get('error', 'unknown layout')})", EXIT_FAIL,
                           **{k: v for k, v in info.items() if k != "error"})
        return emit({"command": "tex", "file": str(src), **info})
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
            try:
                w, h = (int(v) for v in a.size.lower().split("x"))
                if w <= 0 or h <= 0:
                    raise ValueError
            except ValueError:
                raise CliError(f"--size {a.size}: write WxH, e.g. 1920x1080", EXIT_USAGE) from None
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


def _ai_target(a):
    """(project | None, layer | None, image Path) for depth/segment: a file is standalone mode, anything else is a
    project whose first image layer (or --layer) supplies the picture."""
    p = Path(a.target)
    if p.is_file():
        return None, None, p
    proj = _project(a.target)
    scene = P.read_json(proj / "scene.json")
    layer = S.find_layer(scene, a.layer) if getattr(a, "layer", None) else \
        next((o for o in scene["objects"] if S.layer_kind(o) == "image"), None)
    if layer is None:
        raise CliError(f"{proj.name}: no image layer to take the picture from", EXIT_USAGE,
                       fix="give --layer <name>, or pass an image file directly")
    src = cli_scene.layer_source(proj, layer, proj / ".wpforge" / "ai")
    if not src:
        raise CliError(f"that layer's picture cannot be read back in {proj.name}; pass the image file", EXIT_FAIL)
    return proj, layer, src


def cmd_ai(a) -> int:
    if a.action == "setup":
        return emit({"command": "ai setup", **AI.setup()})
    st = AI.status()
    if getattr(a, "probe", False) and st["venv_ready"]:
        st["probe"] = AI._probe(Path(st["root"]))
    return emit({"command": "ai status", **st,
                 "next": "wpforge depth <project|image> and wpforge segment <project|image> use these providers"
                         if st["ready"] else "wpforge ai setup installs them (one-time, isolated venv, hash-checked models)"})


def cmd_depth(a) -> int:
    proj, layer, src = _ai_target(a)
    out_png = Path(a.out) if a.out else (proj / ".wpforge" / f"{a.name}.png" if proj else src.with_name(src.stem + "_depth.png"))
    rep = AI.run_task("depth", src, out_png, *(["--invert"] if a.invert else []))
    out = {"command": "depth", **rep, "source": str(src), "out": str(out_png),
           "convention": "near = bright, the stock depthparallax texture convention (verified against WE's own shipped depth map)"}
    if proj:
        data, _meta = X.embedded_tex(out_png.read_bytes())
        texpath = proj / "materials" / f"{a.name}.tex"
        texpath.parent.mkdir(parents=True, exist_ok=True)
        texpath.write_bytes(data)
        lname = layer.get("name") if layer else "picture"
        out.update(project=str(proj), texture=a.name, tex=str(texpath))
        out["next"] = (f'wpforge add-effect "{proj}" {lname} depthparallax --texture depth={a.name}   '
                       f'(tune with --set sens=<value>; then capture --still-camera and look at the sheet)')
    else:
        out["next"] = "use this PNG as the depth texture (in a project: re-run with the project folder to write materials/<name>.tex)"
    return emit(out)


def cmd_segment(a) -> int:
    proj, layer, src = _ai_target(a)
    if proj and not a.name:
        return emit({"command": "segment", "error": "in a project, give the mask name: wpforge segment <project> <mask-name>"}, EXIT_USAGE)
    if not proj and a.name:
        return emit({"command": "segment", "error": "a mask name only applies to a project; for a file give --out"}, EXIT_USAGE)
    out_png = Path(a.out) if a.out else (proj / ".wpforge" / f"{S.slug(a.name)}-matte.png" if proj else src.with_name(src.stem + "_matte.png"))
    rep = AI.run_task("segment", src, out_png, "--model", a.model, *(["--invert"] if a.invert else []))
    if "coverage" in rep and "size" in rep:          # the runner measured the matte while it still held it in memory
        (w, h), covered = rep["size"], rep["coverage"]
    else:                                            # a runner from before 0.7.0: decode the PNG here
        w, h, rgba = X.read_png(out_png)
        covered = round(rgba[0::4].translate(bytes(129) + b"\x01" * 127).count(1) / max(1, w * h), 4)
    out = {"command": "segment", **rep, "source": str(src), "out": str(out_png), "size": [w, h], "coverage": covered}
    if covered < 0.002:
        out["warning"] = ("segment found almost no salient foreground (under 0.2%): this model mattes one main subject. "
                          "For a landscape use `depth` + parallax instead; for a chosen region use mask --shapes")
    if proj:
        ref = S.write_mask(proj, a.name, w, h, png=out_png.read_bytes())
        lname = layer.get("name") if layer else "picture"
        out.update(project=str(proj), mask=ref)
        out["next"] = (f'wpforge add-effect "{proj}" {lname} <effect> --mask {ref}   '
                       f'(look at the matte first: {out_png})')
    else:
        out["next"] = f'wpforge mask <project> <name> --image "{out_png}"   (its RED channel is the mask), or use the PNG in any tool'
    return emit(out)


# ---------------------------------------------------------------- parser

class _Parser(argparse.ArgumentParser):
    """argparse prints prose on stderr and exits; an agent needs the same thing as JSON on stdout."""

    def error(self, message):
        raise CliError(message, EXIT_USAGE, usage=" ".join(self.format_usage().split()).removeprefix("usage: "))


def _nearest(word: str, names: list[str]) -> dict:
    import difflib
    close = difflib.get_close_matches(word, names, n=3, cutoff=0.5) or [n for n in names if word in n][:3]
    return {"did_you_mean": close} if close else {}


def build_parser() -> argparse.ArgumentParser:
    p = _Parser(prog="wpforge", description="Wallpaper Forge: build, check, capture and package Wallpaper Engine scene wallpapers.")
    p.add_argument("--version", action="version", version=f"wpforge {__version__}")
    sub = p.add_subparsers(dest="cmd", metavar="<command>")

    def add(name, fn, desc, example):
        sp = sub.add_parser(name, description=desc, help=desc, epilog=f"example on demand: wpforge capabilities {name}")
        sp.set_defaults(fn=fn)
        EXAMPLES[name] = example
        return sp

    add("doctor", cmd_doctor, "Check forge health, WE discovery and capture tooling separately",
             'wpforge doctor')
    sp = add("capabilities", cmd_capabilities, "List commands and options (generated from this parser)",
             'wpforge capabilities capture')
    sp.add_argument("name", nargs="?", help="one command: its options and an example")
    sp.add_argument("--full", action="store_true", help="every command with all its options (large; the default is one line per command)")
    sp.add_argument("--brief", action="store_true", help="one line per command: the default, accepted for older callers")
    sp.add_argument("--examples", action="store_true", help="add one working call per command (off by default: listings carry syntax, not worked examples)")
    sp = add("verify", cmd_verify, "Run every check and end with a `failures` list: the forge itself, or one project",
             "wpforge verify --quick")
    sp.add_argument("project", nargs="?", help="project folder or name (default: verify the forge itself)")
    sp.add_argument("--quick", action="store_true", help="offline checks only, about a second: no test suite, no rendering")
    sp.add_argument("--sweep", action="store_true", help="also gate the whole animation cycle (adds about a minute per scene)")
    sp = add("plan", cmd_plan, "Route a wallpaper request: steps, verified facts, what to avoid",
             'wpforge plan "make my picture of a lake at dusk come alive"')
    sp.add_argument("task", help="the request in plain words")
    sp.add_argument("--route", help="print this route's steps instead of the best match (plan names them in other_routes)")
    sp = add("facts", cmd_facts, "Query verified Wallpaper Engine facts (with provenance)",
             'wpforge facts scenescript')
    sp.add_argument("query", nargs="?", help="substring to filter by id or text (without it: an index of ids and short lines)")
    sp.add_argument("--all", action="store_true", help="every fact in full (large)")
    add("templates", cmd_templates, "List project templates",
             'wpforge templates')
    sp = add("template-check", cmd_template_check, "Check templates: shader lint and property/material-key consistency",
             'wpforge template-check oled-aurora')
    sp.add_argument("id", nargs="?", help="template id (default: all)")
    sp = add("new", cmd_new, "Create a scene project from a template (in WE myprojects, or --into a folder)",
             'wpforge new lake_dusk --image lake.png')
    sp.add_argument("name", help="project folder name (ignored with --into)")
    sp.add_argument("--template", default="oled-aurora", help="template id (default oled-aurora)")
    sp.add_argument("--title", help="wallpaper title")
    sp.add_argument("--width", type=at_least(2), help="canvas width (default from template)")
    sp.add_argument("--height", type=at_least(2), help="canvas height")
    sp.add_argument("--into", help="existing or new folder to build in")
    sp.add_argument("--force", action="store_true", help="replace an existing scene with layers (backup kept in .wpforge)")
    sp.add_argument("--image", help="start from a still picture (PNG/JPEG) instead of a template: it becomes the first layer")
    sp.add_argument("--fit", choices=["cover", "contain", "none"], default="cover", help="with --image: how the picture fills the canvas")
    sp.add_argument("--layer-name", help="with --image: name of the picture layer (default picture)")
    sp.add_argument("--profile", choices=list(P.PROFILES), help="gate profile: oled (true black) or scene (a picture that lives); default oled, scene with --image")
    sp = add("validate", cmd_validate, "Structural validation (files, effects, bindings, shader lint, OLED scene settings)",
             'wpforge validate lake_dusk')
    sp.add_argument("project", help="project folder or name under myprojects")
    sp.add_argument("--no-oled", action="store_true", help="skip OLED scene rules")
    sp.add_argument("--profile", choices=list(P.PROFILES), help="override the project's gate profile")
    sp = add("lint", cmd_lint, "Lint one fragment shader against WE's dialect",
             'wpforge lint lake_dusk/shaders/effects/glow.frag')
    sp.add_argument("frag", help=".frag file")
    sp = add("capture", cmd_capture, "Render in a WE pop-out window, grab PNG frames, run the OLED gate (desktop untouched)",
             'wpforge capture lake_dusk --preview')
    sp.add_argument("project", help="project folder or name")
    sp.add_argument("--frames", type=at_least(1), default=4, help="frames to grab (default 4)")
    sp.add_argument("--interval", type=at_least(0), default=2000, help="ms between frames (default 2000)")
    sp.add_argument("--wait", type=at_least(0), default=6000, help="ms to wait for load (default 6000)")
    sp.add_argument("--width", type=at_least(2), help="window width (default: the canvas's shape inside 1920x1080)")
    sp.add_argument("--height", type=at_least(2), help="window height")
    sp.add_argument("--out", help="output folder (default <project>/.wpforge/captures/<ts>)")
    sp.add_argument("--preview", action="store_true", help="write preview.jpg and set it in project.json")
    sp.add_argument("--no-gate", action="store_true", help="report OLED metrics without failing on them")
    sp.add_argument("--keep-open", action="store_true", help="leave the pop-out window open")
    sp.add_argument("--title", help="pop-out window title (default: unique per run, so parallel captures never mix)")
    sp.add_argument("--profile", choices=list(P.PROFILES), help="override the project's gate profile")
    sp.add_argument("--still-camera", action="store_true", help="render a copy with camera shake and parallax off, so motion.jpg shows which regions move")
    sp = add("sweep", cmd_sweep, "Gate the whole animation cycle: temp copy with a shortened PERIOD, frames across one cycle",
             'wpforge sweep lake_dusk --frames 16')
    sp.add_argument("project", help="project folder or name")
    sp.add_argument("--period", type=above(0), default=40.0, help="compressed cycle length in seconds (default 40)")
    sp.add_argument("--frames", type=at_least(1), default=16, help="frames across the cycle (default 16)")
    sp.add_argument("--wait", type=at_least(0), default=6000, help="ms to wait for load (default 6000)")
    sp.add_argument("--width", type=at_least(2), help="window width (default: the canvas's shape inside 1920x1080)")
    sp.add_argument("--height", type=at_least(2), help="window height")
    sp.add_argument("--out", help="output folder (default <project>/.wpforge/captures/sweep-<ts>)")
    sp.add_argument("--no-gate", action="store_true", help="report without failing")
    sp.add_argument("--keep-open", action="store_true", help="leave the pop-out window open")
    sp.add_argument("--title", help="pop-out window title (default: unique per run)")
    sp.add_argument("--profile", choices=list(P.PROFILES), help="override the project's gate profile")
    sp = add("oled-check", cmd_oled_check, "Re-run the gate on a saved capture.json",
             'wpforge oled-check lake_dusk/.wpforge/captures/20260101-120000/capture.json')
    sp.add_argument("capture_json", help="path to capture.json")
    sp.add_argument("--profile", choices=list(P.PROFILES), help="gate profile (default: the one the capture used)")
    sp = add("apply", cmd_apply, "Set the project as the desktop wallpaper (explicit; changes the user's wallpaper)",
             'wpforge apply lake_dusk --monitor 0')
    sp.add_argument("project", help="project folder or name")
    sp.add_argument("--monitor", type=at_least(0), default=0, help="monitor index (default 0)")
    sp = add("bump", cmd_bump, "Validate, snapshot runtime files as last known good, set VERSION, prepend CHANGELOG.txt",
             'wpforge bump lake_dusk 1.1.0 --note "slower water"')
    sp.add_argument("project", help="project folder or name")
    sp.add_argument("new_version", help="x.y.z")
    sp.add_argument("--note", help="changelog line")
    sp = add("tex", cmd_tex, "Write a .tex texture from a PNG or an mp4 (video texture), or read a .tex header",
             'wpforge tex image noise.png materials/noise.tex --repeat')
    sp.add_argument("action", choices=["image", "video", "info"], help="image: PNG -> .tex; video: mp4 -> .tex; info: read a .tex")
    sp.add_argument("src", help="input PNG, mp4 or .tex")
    sp.add_argument("out", nargs="?", help="output .tex (image, video)")
    sp.add_argument("--size", help="video size WxH when ffprobe is not installed")
    sp.add_argument("--raw", action="store_true", help="image: store uncompressed RGBA (PNG only) instead of embedding the file")
    sp.add_argument("--repeat", action="store_true", help="image: tile the texture instead of clamping at its edges (noise, patterns)")
    sp = add("ai", cmd_ai, "Manage the optional AI providers (depth + segmentation): status, or the one-time setup (isolated venv, hash-checked models)",
             'wpforge ai status')
    sp.add_argument("action", choices=["status", "setup"], help="status: what is installed; setup: create the venv and download the pinned models")
    sp.add_argument("--probe", action="store_true", help="status: also import-check the provider venv (runs its interpreter)")
    sp = add("depth", cmd_depth, "Generate a monocular depth map for a project layer or an image file (Depth-Anything-V2-Small ONNX; near = bright)",
             'wpforge depth lake_dusk')
    sp.add_argument("target", help="project folder or name, or an image file")
    sp.add_argument("--layer", help="image layer to take the picture from (default: the first)")
    sp.add_argument("--name", default="depth", help="texture name written under materials/ in a project (default depth)")
    sp.add_argument("--out", help="output PNG (default: <project>/.wpforge/<name>.png, or <image-stem>_depth.png beside the file)")
    sp.add_argument("--invert", action="store_true", help="invert the map (far = bright) for effects that read it the other way")
    sp = add("segment", cmd_segment, "Segment the salient foreground into a matte (rembg ISNet): a mask texture in a project, or a PNG for mask --image",
             'wpforge segment lake_dusk fg')
    sp.add_argument("target", help="project folder or name, or an image file")
    sp.add_argument("name", nargs="?", help="mask name in a project (required there; not used for a file)")
    sp.add_argument("--layer", help="image layer to take the picture from (default: the first)")
    sp.add_argument("--model", choices=["general", "anime"], default="general", help="general: photos; anime: illustration (default general)")
    sp.add_argument("--out", help="output PNG (default: <project>/.wpforge/<name>-matte.png, or <image-stem>_matte.png beside the file)")
    sp.add_argument("--invert", action="store_true", help="invert the matte (background = white)")
    sp = add("package", cmd_package, "Zip runtime files only (no docs, state, cache, backups); reproducible bytes",
             'wpforge package lake_dusk --exclude "art/*"')
    sp.add_argument("project", help="project folder or name")
    sp.add_argument("--out", help="output folder (default <project>/.wpforge/dist)")
    sp.add_argument("--exclude", action="append", metavar="GLOB", help="leave files out (e.g. art/*, *.psd); repeatable; wpforge.json \"exclude\" does the same for good")
    cli_scene.register(add, emit, _project)
    return p


def _utf8_streams() -> None:
    """JSON carries paths and titles in any script; a cp1252 console (Python before 3.15) would raise on them."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
        except (AttributeError, ValueError):
            pass                                  # a replaced stream (tests, the doc generator)


def _usage_report(argv: list[str], e: CliError) -> dict:
    """The usage-error envelope: `error`, `fix` and `next` (the one command to run next, naming a subcommand)."""
    words = [w for w in argv if not w.startswith("-")]
    cmd = words[0] if words else None
    if cmd not in EXAMPLES:
        near = _nearest(cmd or "", list(EXAMPLES))
        guess = (near.get("did_you_mean") or [None])[0]
        return {"command": cmd, "error": f"unknown command '{cmd}'" if cmd else str(e), **near,
                "fix": f"did you mean `wpforge {guess}`?" if guess else "pick a command from `wpforge capabilities` (one line each)",
                "next": f"wpforge capabilities {guess}" if guess else "wpforge capabilities"}
    rep = {"command": cmd, "error": str(e), **e.extra, "example": EXAMPLES[cmd], "help": f"wpforge capabilities {cmd}"}
    rep.setdefault("fix", f"call it as its usage says, e.g. {EXAMPLES[cmd]}")
    rep.setdefault("next", f"wpforge capabilities {cmd}")
    return rep


def main(argv: list[str] | None = None) -> int:
    _utf8_streams()
    argv = [x for x in (sys.argv[1:] if argv is None else argv) if x != "--json"]  # output is always JSON: accept the --json agents pass to every forge
    parser = build_parser()
    try:
        a = parser.parse_args(argv)
    except SystemExit as e:                       # --help and --version print and leave
        return int(e.code or 0)
    except CliError as e:
        return emit(_usage_report(argv, e), EXIT_USAGE)
    if not getattr(a, "fn", None):
        return emit({"command": "", "error": "no command given", "usage": "wpforge <command> [options]",
                     "fix": "name a command; wpforge plan \"<request>\" picks the route for a task",
                     "next": "wpforge capabilities"}, EXIT_USAGE)
    try:
        return a.fn(a)
    except CliError as e:
        rep = {"command": a.cmd, "error": str(e), **e.extra}
        if e.code == EXIT_USAGE:
            rep.setdefault("example", EXAMPLES.get(a.cmd))
            rep.setdefault("fix", f"call it as its usage says, e.g. {EXAMPLES.get(a.cmd)}")
            rep.setdefault("next", f"wpforge capabilities {a.cmd}")
        return emit(rep, e.code)
    except FileNotFoundError as e:                # a path the caller gave does not exist
        return emit({"command": a.cmd, "error": describe(e), "example": EXAMPLES.get(a.cmd),
                     "fix": "give a path that exists", "next": f"wpforge capabilities {a.cmd}"}, EXIT_USAGE)
    except Exception as e:  # last resort: still JSON, and enough to find the line without a rerun
        import traceback
        tb = traceback.extract_tb(e.__traceback__)[-1]
        return emit({"command": a.cmd, "error": f"{type(e).__name__}: {describe(e)}",
                     "where": f"{Path(tb.filename).name}:{tb.lineno} in {tb.name}",
                     "report": "unexpected: this is a forge defect, not a usage error"}, EXIT_FAIL)
