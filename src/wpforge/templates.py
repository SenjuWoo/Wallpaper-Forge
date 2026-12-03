"""Templates: a folder with template.json + a fragment shader. `scaffold` turns one into a WE scene project.

template.json:
  id, title, description, tags, canvas {width, height}
  effect {name, frag, title}
  computed {material_key: "aspect"}          # values the forge derives from the canvas
  properties [{key, material, label, type, value, min, max, step}]   # exposed to the WE properties panel
  fixed {material_key: value}                 # shader values not exposed
"""
from __future__ import annotations

from pathlib import Path

from . import project as P
from . import shader

FORGE_ROOT = Path(__file__).resolve().parents[2]
TEMPLATE_DIR = FORGE_ROOT / "templates"


def list_templates() -> list[dict]:
    out = []
    if not TEMPLATE_DIR.is_dir():
        return out
    for d in sorted(TEMPLATE_DIR.iterdir()):
        tj = d / "template.json"
        if tj.is_file():
            t = P.read_json(tj)
            out.append({"id": t["id"], "title": t.get("title"), "description": t.get("description"), "tags": t.get("tags", []), "dir": str(d)})
    return out


def load(tid: str) -> tuple[dict, str]:
    d = TEMPLATE_DIR / tid
    tj = d / "template.json"
    if not tj.is_file():
        raise FileNotFoundError(f"template '{tid}' not found; known: {', '.join(t['id'] for t in list_templates())}")
    t = P.read_json(tj)
    frag = (d / t["effect"]["frag"]).read_text(encoding="utf-8")
    return t, frag


def check(tid: str) -> dict:
    """Template self-consistency: every property/fixed/computed key exists as a shader material key, shader lints clean."""
    t, frag = load(tid)
    keys = shader.material_keys(frag)
    errors = []
    used = [p["material"] for p in t.get("properties", [])] + list(t.get("fixed", {})) + list(t.get("computed", {}))
    for k in used:
        if k not in keys:
            errors.append(f"'{k}' is not a material key in {t['effect']['frag']} (have: {', '.join(keys)})")
    for p in t.get("properties", []):
        u = keys.get(p["material"])
        if u and p.get("type") == "color" and u.get("type") != "color":
            errors.append(f"property {p['key']}: color property bound to non-colour uniform {u['name']}")
        if u and p.get("type") == "slider" and u["glsl"] != "float":
            errors.append(f"property {p['key']}: slider bound to {u['glsl']} uniform")
    lint = shader.lint(frag)
    return {"template": tid, "errors": errors + lint["errors"], "warnings": lint["warnings"], "material_keys": list(keys)}


def scaffold(tid: str, dest: Path, title: str | None = None, width: int | None = None, height: int | None = None,
             force: bool = False) -> dict:
    t, frag = load(tid)
    res = check(tid)
    if res["errors"]:
        raise ValueError("template fails its own check: " + "; ".join(res["errors"]))
    w = int(width or t.get("canvas", {}).get("width", 2560))
    h = int(height or t.get("canvas", {}).get("height", 1440))
    dest.mkdir(parents=True, exist_ok=True)
    backed = None
    sj = dest / "scene.json"
    if sj.is_file():
        existing = P.read_json(sj)
        if existing.get("objects") and not force:
            raise FileExistsError(f"{sj} already has {len(existing['objects'])} layer(s); pass --force to replace (a backup is kept)")
    if sj.is_file() or (dest / "project.json").is_file():
        backed = P.backup(dest)
    pj = P.base_project(title or t.get("title", tid), t.get("description", ""), t.get("tags"))
    old_pj = dest / "project.json"
    if old_pj.is_file():
        # keep publication identity the user already has (workshop id, rating, visibility, preview)
        old = P.read_json(old_pj)
        for k in ("workshopid", "workshopurl", "contentrating", "visibility", "preview", "monetization", "approved"):
            if k in old:
                pj[k] = old[k]
    P.write_json(sj, P.base_scene(w, h, t.get("clearcolor", "0 0 0")))
    name = t["effect"]["name"]
    P.write_effect(dest, name, frag, t["effect"].get("title"))
    values: dict = {}
    bindings: dict = {}
    for k, kind in t.get("computed", {}).items():
        if kind == "aspect":
            values[k] = round(w / h, 6)
        else:
            raise ValueError(f"unknown computed value '{kind}'")
    values.update(t.get("fixed", {}))
    for p in t.get("properties", []):
        P.add_property(pj, p["key"], p)
        values[p["material"]] = pj["general"]["properties"][p["key"]]["value"]
        bindings[p["material"]] = p["key"]
    P.write_json(dest / "project.json", pj)
    P.add_procedural_layer(dest, name, values, name=t.get("layer_name", name), bindings=bindings)
    return {"template": tid, "project": str(dest), "canvas": [w, h], "effect": name, "properties": list(bindings.values()),
            "backup": str(backed) if backed else None}
