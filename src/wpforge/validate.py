"""Structural validation of a Wallpaper Engine project (no engine needed). Runtime proof is `capture`, a separate tier.

Covers scene projects in full (layers, textures, effects, masks, particles, bindings, shader lint) and the basics of web and
video projects (entry file, title, preview). The OLED scene rules apply to projects on the `oled` profile only.
"""
from __future__ import annotations

import re
from pathlib import Path

from . import assets as A
from . import project as P
from . import shader


def _vec3(s) -> list[float] | None:
    try:
        v = [float(x) for x in str(s).split()]
        return v if len(v) == 3 else None
    except ValueError:
        return None


def _exists(proj: Path, assets: Path | None, rel: str) -> bool:
    return (proj / rel).is_file() or bool(assets and (assets / rel).is_file())


def _pass_keys(proj: Path, assets: Path | None, effect_json: dict) -> list[dict | None]:
    """Material keys of each pass's shader (fragment + vertex annotations); None where the files cannot be read."""
    out = []
    for ps in effect_json.get("passes", []) or []:
        keys = None
        mat = ps.get("material")
        try:
            mfile = next((r / mat for r in (proj, assets) if r and mat and (r / mat).is_file()), None)
            if mfile:
                sh = (A.read_json(mfile).get("passes") or [{}])[0].get("shader", "")
                src = ""
                for ext in (".frag", ".vert"):
                    f = next((r / "shaders" / (sh + ext) for r in (proj, assets) if r and (r / "shaders" / (sh + ext)).is_file()), None)
                    if f:
                        src += f.read_text(encoding="utf-8", errors="replace") + "\n"
                if src:
                    keys = shader.material_keys(src)
        except (OSError, ValueError):
            keys = None
        out.append(keys)
    return out


def user_key(v) -> str | None:
    """The user property a value is bound to: {"user": "key"} or {"user": {"name": "key", "condition": ...}}."""
    u = v.get("user") if isinstance(v, dict) else None
    k = u.get("name") if isinstance(u, dict) else u
    return k if isinstance(k, str) else None              # a malformed binding (list, number) names no property


def _bindings(node, path: str):
    """(where, property key) for every user binding anywhere under a layer: layer properties, effect visibility and
    values, script options, particle overrides."""
    if isinstance(node, dict):
        key = user_key(node)
        if key is not None:
            yield path, key
        for k, v in node.items():
            if k != "user":
                yield from _bindings(v, f"{path}.{k}" if path else str(k))
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from _bindings(v, f"{path}[{i}]")


def _check_effects(proj: Path, assets: Path | None, o: dict, props: dict, errors: list, warnings: list) -> None:
    lname = o.get("name")
    for e in o.get("effects", []) or []:
        ef = e.get("file", "")
        local = proj / ef
        if not local.is_file():
            if not (assets and (assets / ef).is_file()):
                (errors if assets else warnings).append(f"layer {lname!r}: effect {ef} not found")
            elif "/workshop/" not in ef:
                # a stock effect's materials and shaders live inside the engine's effect folder; without a copy in the
                # project the engine logs "Failed opening: materials/effects/<name>.json" and skips the effect
                errors.append(f"layer {lname!r}: stock effect {ef} is not installed in the project; add it with `wpforge add-effect`")
            continue
        try:
            ej = A.read_json(local)
        except ValueError as x:
            errors.append(f"effect {ef} is not JSON: {x}")
            continue
        for dep in ej.get("dependencies", []):
            if not _exists(proj, assets, dep):
                errors.append(f"effect {ef}: dependency {dep} missing")
        if ej.get("group") == "localeffects":        # the project's own shader: hold it to the dialect rules
            for dep in ej.get("dependencies", []):
                if dep.endswith(".frag") and (proj / dep).is_file():
                    lint = shader.lint((proj / dep).read_text(encoding="utf-8"))
                    errors += [f"{dep}: {x}" for x in lint["errors"]]
                    warnings += [f"{dep}: {x}" for x in lint["warnings"]]
        pkeys = _pass_keys(proj, assets, ej)
        passes = e.get("passes", []) or []
        if len(passes) > len(pkeys):
            errors.append(f"layer {lname!r} effect {ef}: {len(passes)} passes in the scene, {len(pkeys)} in the effect")
        for i, ps in enumerate(passes):
            keys = pkeys[i] if i < len(pkeys) else None
            for k, v in (ps.get("constantshadervalues") or {}).items():
                if keys is not None and k not in keys:
                    errors.append(f"layer {lname!r} effect {ef}: value '{k}' is not a material key of the shader ({', '.join(keys)})")
                uname = user_key(v)
                if uname in props and keys and keys.get(k, {}).get("type") == "color" and props[uname].get("type") != "color":
                    errors.append(f"'{k}' is a colour uniform bound to a {props[uname].get('type')} property")
            for t in ps.get("textures") or []:
                # _rt_ and _alias_ are pictures the engine renders itself; no file has their name.
                if t and not str(t).startswith(("_rt_", "_alias_")) and not _exists(proj, assets, f"materials/{t}.tex"):
                    (errors if assets else warnings).append(f"layer {lname!r} effect {ef}: texture materials/{t}.tex missing")


def _project_json(proj: Path) -> dict:
    try:
        data = P.read_json(proj / "project.json")
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _check_image(proj: Path, assets: Path | None, o: dict, errors: list, warnings: list) -> None:
    img = o.get("image")
    lname = o.get("name")
    bucket = errors if assets else warnings
    if not _exists(proj, assets, img):
        bucket.append(f"layer {lname!r}: model {img} not found in project{' or WE assets' if assets else ' (WE assets not checked)'}")
        return
    if not (proj / img).is_file():
        return                                            # an engine model (solid layer, compose layer): nothing to follow
    try:
        model = A.read_json(proj / img)
        mat = model.get("material")
        if not mat or not (proj / mat).is_file():
            if not (mat and assets and (assets / mat).is_file()):
                errors.append(f"layer {lname!r}: material {mat} missing")
            return
        for ps in A.read_json(proj / mat).get("passes", []):
            for t in ps.get("textures") or []:
                # _rt_ and _alias_ are pictures the engine renders itself; no file has their name.
                if t and not str(t).startswith(("_rt_", "_alias_")) and not _exists(proj, assets, f"materials/{t}.tex"):
                    bucket.append(f"layer {lname!r}: texture materials/{t}.tex missing")
    except ValueError as x:
        errors.append(f"layer {lname!r}: {x}")


def validate(proj: Path, assets: Path | None = None, oled: bool = True, profile: str | None = None) -> dict:
    errors: list[str] = []
    warnings: list[str] = []
    info: dict = {}
    pjp = proj / "project.json"
    if not pjp.is_file():
        return {"ok": False, "errors": [f"no project.json in {proj}"], "warnings": [], "info": {}}
    try:
        pj = P.read_json(pjp)
    except ValueError as e:
        return {"ok": False, "errors": [f"project.json is not JSON: {e}"], "warnings": [], "info": {}}
    ptype = str(pj.get("type", "")).lower()
    prof = P.profile(proj, profile)
    info["type"], info["profile"] = ptype, prof
    if ptype not in ("scene", "web", "video"):
        errors.append(f"project.json type is {pj.get('type')!r}; expected scene, web or video")
    if not pj.get("title"):
        errors.append("project.json has no title")
    entry = pj.get("file") or {"scene": "scene.json", "web": "index.html"}.get(ptype, "")
    sfile = proj / entry
    if not entry or not sfile.is_file():
        return {"ok": False, "errors": errors + [f"entry file {entry or '(none)'} missing"], "warnings": warnings, "info": info}
    prev = pj.get("preview")
    if not prev:
        warnings.append("no preview image in project.json (Workshop and the WE browser show a blank tile); `wpforge capture --preview` makes one")
    elif not (proj / prev).is_file():
        errors.append(f"preview '{prev}' does not exist")
    props = pj.get("general", {}).get("properties", {})
    for k, d in props.items():
        if d.get("type") == "slider":
            try:
                lo, hi, val = float(d["min"]), float(d["max"]), float(d["value"])
                if not lo <= val <= hi:
                    errors.append(f"property {k}: value {val} outside [{lo}, {hi}]")
            except (KeyError, ValueError, TypeError):
                errors.append(f"property {k}: slider needs numeric min/max/value")
    info["properties"] = [k for k in props if k != "schemecolor"]
    if ptype != "scene":
        info["entry"] = entry                             # web and video: the engine runs the file as it is
        return {"ok": not errors, "errors": errors, "warnings": warnings, "info": info}
    try:
        scene = P.read_json(sfile)
    except ValueError as e:
        return {"ok": False, "errors": errors + [f"{sfile.name} is not JSON: {e}"], "warnings": warnings, "info": info}
    gen = scene.get("general", {})
    ortho = gen.get("orthogonalprojection") or {}
    info["canvas"] = [ortho.get("width"), ortho.get("height")]
    info["layers"] = len(scene.get("objects", []))
    if not scene.get("objects"):
        warnings.append("scene has no layers")
    if oled and prof == "oled":
        cc = _vec3(gen.get("clearcolor", "0.7 0.7 0.7"))
        if cc is None or any(c > 0 for c in cc):
            # The engine runs it either way. A rule of taste does not stop somebody else's scene: one from the
            # Workshop, or a sample of the engine.
            other = not (proj / P.FORGE_FILE).is_file() and ("defaultprojects" in proj.resolve().parts or bool(_project_json(proj).get("workshopid")))
            (warnings if other else errors).append(f"OLED: clearcolor is {gen.get('clearcolor')!r}; set '0 0 0' so uncovered pixels are off")
        if gen.get("bloom"):
            warnings.append("OLED: bloom is on; it lifts blacks around bright pixels - prove with capture before shipping")
        if gen.get("hdr"):
            warnings.append("OLED: HDR is on; check blacks with capture")
    ids: set = set()
    for o in scene.get("objects", []):
        for oid in [o.get("id")] + [e.get("id") for e in o.get("effects", []) or []]:
            if oid is not None and oid in ids:
                errors.append(f"duplicate id {oid} (layer {o.get('name')!r})")
            ids.add(oid)
        if o.get("image"):
            _check_image(proj, assets, o, errors, warnings)
        if o.get("particle") and not _exists(proj, assets, o["particle"]):
            (errors if assets else warnings).append(f"layer {o.get('name')!r}: particle system {o['particle']} missing")
        # files a sound or text layer loads at run time (a missing one is skipped silently by the engine)
        sounds = o.get("sound")
        for snd in (sounds if isinstance(sounds, list) else [sounds] if isinstance(sounds, str) else []):
            if snd and not _exists(proj, assets, snd):
                (errors if assets else warnings).append(f"layer {o.get('name')!r}: sound {snd} missing")
        font = o.get("font") if "text" in o else None
        if isinstance(font, str) and font and not font.startswith("systemfont_") and not _exists(proj, assets, font):
            (errors if assets else warnings).append(f"layer {o.get('name')!r}: font {font} missing")
        for where, key in _bindings(o, ""):
            if key not in props:
                # an effect value bound to nothing has always been an error here; elsewhere the engine falls back to the
                # start value and the scene loads (seen on a published Workshop scene), so it is a dead setting: warn
                hard = bool(re.search(r"(^|\.)constantshadervalues\.[^.\[]+$", where))
                (errors if hard else warnings).append(f"layer {o.get('name')!r}: {where} bound to unknown user property '{key}'"
                                                      + ("" if hard else " (dead binding: the layer always uses its start value)"))
        _check_effects(proj, assets, o, props, errors, warnings)
    return {"ok": not errors, "errors": errors, "warnings": warnings, "info": info}
