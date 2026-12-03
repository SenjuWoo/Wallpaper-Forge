"""Structural validation of a WE scene project (no engine needed). Runtime proof is `capture`, a separate tier."""
from __future__ import annotations

import json
from pathlib import Path

from . import project as P
from . import shader


def _vec3(s) -> list[float] | None:
    try:
        v = [float(x) for x in str(s).split()]
        return v if len(v) == 3 else None
    except ValueError:
        return None


def validate(proj: Path, assets: Path | None = None, oled: bool = True) -> dict:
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
    if pj.get("type") != "scene":
        errors.append(f"project.json type is {pj.get('type')!r}; this validator covers scene wallpapers")
    if not pj.get("title"):
        errors.append("project.json has no title")
    sfile = proj / pj.get("file", "scene.json")
    if not sfile.is_file():
        return {"ok": False, "errors": errors + [f"scene file {sfile.name} missing"], "warnings": warnings, "info": info}
    prev = pj.get("preview")
    if not prev:
        warnings.append("no preview image in project.json (Workshop and the WE browser show a blank tile); `wpforge capture --preview` makes one")
    elif not (proj / prev).is_file():
        errors.append(f"preview '{prev}' does not exist")
    props = pj.get("general", {}).get("properties", {})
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
    if oled:
        cc = _vec3(gen.get("clearcolor", "0.7 0.7 0.7"))
        if cc is None or any(c > 0 for c in cc):
            errors.append(f"OLED: clearcolor is {gen.get('clearcolor')!r}; set '0 0 0' so uncovered pixels are off")
        if gen.get("bloom"):
            warnings.append("OLED: bloom is on; it lifts blacks around bright pixels - prove with capture before shipping")
        if gen.get("hdr"):
            warnings.append("OLED: HDR is on; check blacks with capture")
    ids: set = set()
    for o in scene.get("objects", []):
        oid = o.get("id")
        if oid in ids:
            errors.append(f"duplicate object id {oid}")
        ids.add(oid)
        img = o.get("image")
        if img and not (proj / img).is_file() and not (assets and (assets / img).is_file()):
            (errors if assets else warnings).append(f"layer {o.get('name')!r}: model {img} not found in project{' or WE assets' if assets else ' (WE assets not checked)'}")
        for e in o.get("effects", []) or []:
            ef = e.get("file", "")
            local = proj / ef
            if local.is_file():
                ej = P.read_json(local)
                for dep in ej.get("dependencies", []):
                    if not (proj / dep).is_file():
                        errors.append(f"effect {ef}: dependency {dep} missing")
                frag_rel = next((d for d in ej.get("dependencies", []) if d.endswith(".frag")), None)
                keys = {}
                if frag_rel and (proj / frag_rel).is_file():
                    frag = (proj / frag_rel).read_text(encoding="utf-8")
                    keys = shader.material_keys(frag)
                    lint = shader.lint(frag)
                    errors += [f"{frag_rel}: {x}" for x in lint["errors"]]
                    warnings += [f"{frag_rel}: {x}" for x in lint["warnings"]]
                for ps in e.get("passes", []) or []:
                    for k, v in (ps.get("constantshadervalues") or {}).items():
                        if keys and k not in keys:
                            errors.append(f"layer {o.get('name')!r} effect {ef}: value '{k}' is not a material key of the shader ({', '.join(keys)})")
                        if isinstance(v, dict) and "user" in v:
                            uname = v["user"] if isinstance(v["user"], str) else v["user"].get("name")
                            if uname not in props:
                                errors.append(f"layer {o.get('name')!r}: '{k}' bound to unknown user property '{uname}'")
                            elif keys.get(k, {}).get("type") == "color" and props[uname].get("type") != "color":
                                errors.append(f"'{k}' is a colour uniform bound to a {props[uname].get('type')} property")
            elif assets and (assets / ef).is_file():
                pass
            else:
                (errors if assets else warnings).append(f"layer {o.get('name')!r}: effect {ef} not found")
    for k, d in props.items():
        if d.get("type") == "slider":
            try:
                lo, hi, val = float(d["min"]), float(d["max"]), float(d["value"])
                if not lo <= val <= hi:
                    errors.append(f"property {k}: value {val} outside [{lo}, {hi}]")
            except (KeyError, ValueError, TypeError):
                errors.append(f"property {k}: slider needs numeric min/max/value")
    info["properties"] = [k for k in props if k != "schemecolor"]
    return {"ok": not errors, "errors": errors, "warnings": warnings, "info": info}
