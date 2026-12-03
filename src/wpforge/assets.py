"""Catalogs read from the installed Wallpaper Engine assets: stock effects and particle presets.

Nothing here is a hand-kept table. The editor builds its effect panel from the same files: `assets/effects/<name>/effect.json`
lists the passes, each pass names a material, the material names a shader, and the shader's annotated uniforms are the
controls. Particle presets live in `assets/presets/<group>/preset.json` with the files each variant needs.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from . import shader

SAMPLER_RE = re.compile(r"^\s*uniform\s+sampler2D\s+g_Texture(\d)\s*;\s*(?://\s*(\{.*\}))?\s*$")


def loads_lenient(text: str) -> dict:
    """Wallpaper Engine's own JSON has trailing commas in places; drop them outside strings, then parse."""
    try:
        return json.loads(text)
    except ValueError:
        pass
    out, in_str, esc, i = [], False, False, 0
    while i < len(text):
        c = text[i]
        if in_str:
            out.append(c)
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == '"':
                in_str = False
        elif c == '"':
            in_str = True
            out.append(c)
        elif c == ",":
            j = i + 1
            while j < len(text) and text[j] in " \t\r\n":
                j += 1
            if j < len(text) and text[j] in "}]":
                i += 1
                continue
            out.append(c)
        else:
            out.append(c)
        i += 1
    return json.loads("".join(out))


def read_json(p: Path) -> dict:
    return loads_lenient(p.read_text(encoding="utf-8-sig", errors="replace"))


def _pass_info(effect_dir: Path, material_rel: str) -> dict:
    roots = (effect_dir, effect_dir.parents[1])   # a few effects borrow a material or shader from the shared assets
    mfile = next((r / material_rel for r in roots if (r / material_rel).is_file()), effect_dir / material_rel)
    mat = read_json(mfile)
    mp = (mat.get("passes") or [{}])[0]
    sh = mp.get("shader", "")
    src = ""
    for ext in (".frag", ".vert"):
        f = next((r / "shaders" / (sh + ext) for r in roots if (r / "shaders" / (sh + ext)).is_file()), None)
        if f:
            src += f.read_text(encoding="utf-8", errors="replace") + "\n"
    params: dict[str, dict] = {}
    for u in shader.parse_uniforms(src):
        if u.get("glsl") == "sampler2D" or "material" not in u:
            continue
        d = {"type": "color" if u.get("type") == "color" else u["glsl"], "default": u.get("default")}
        for k in ("range", "label", "position", "direction"):
            if k in u:
                d[k] = u[k]
        params.setdefault(u["material"], d)
    textures: dict[int, dict] = {}
    for line in src.splitlines():
        m = SAMPLER_RE.match(line)
        if not m:
            continue
        try:
            ann = json.loads(m.group(2)) if m.group(2) else {}
        except ValueError:
            ann = {}
        slot = int(m.group(1))
        if slot in textures:
            continue
        kind = "source" if slot == 0 and ann.get("hidden") else ann.get("mode") or ("internal" if ann.get("hidden") else "texture")
        t = {"slot": slot, "kind": kind}
        for k in ("default", "combo", "label", "paintdefaultcolor"):
            if k in ann:
                t[k] = ann[k]
        textures[slot] = t
    combos = [{k: c[k] for k in ("combo", "default", "options", "type") if k in c} for c in shader.parse_combos(src) if c.get("combo")]
    return {"material": material_rel, "shader": sh, "params": params, "textures": [textures[k] for k in sorted(textures)],
            "combos": combos, "material_combos": mp.get("combos") or {}}


def effect_info(assets: Path, name: str) -> dict:
    d = assets / "effects" / name
    ej = d / "effect.json"
    if not ej.is_file():
        raise FileNotFoundError(f"no stock effect '{name}' (see `wpforge effects`)")
    e = read_json(ej)
    passes = []
    for ps in e.get("passes", []):
        if ps.get("material"):
            passes.append(_pass_info(d, ps["material"]))
        else:
            passes.append({"material": None, "command": ps.get("command"), "params": {}, "textures": [], "combos": [], "material_combos": {}})
    mask = None
    for i, ps in enumerate(passes):
        for t in ps["textures"]:
            if t["kind"] == "opacitymask" and mask is None:
                mask = {"pass": i, "slot": t["slot"]}
    params: dict[str, dict] = {}
    for i, ps in enumerate(passes):
        for k, v in ps["params"].items():
            params.setdefault(k, {**v, "passes": []})["passes"].append(i)
    return {"name": name, "group": e.get("group"), "cost": e.get("performance", "normal"), "passes": passes, "params": params,
            "mask": mask, "textures": [dict(t, **{"pass": i}) for i, ps in enumerate(passes) for t in ps["textures"]
                                       if t["kind"] not in ("source", "internal")],
            "dependencies": e.get("dependencies", []), "dir": str(d)}


def effect_names(assets: Path) -> list[str]:
    d = assets / "effects"
    return sorted(p.name for p in d.iterdir() if (p / "effect.json").is_file() and not p.name.startswith("_")) if d.is_dir() else []


def effect_catalog(assets: Path) -> list[dict]:
    """One short row per stock effect: what it is for is in data/recipes.json; this is what the engine ships."""
    out = []
    for n in effect_names(assets):
        try:
            i = effect_info(assets, n)
        except (OSError, ValueError, KeyError) as e:
            out.append({"name": n, "error": str(e)})
            continue
        out.append({"name": n, "group": i["group"], "cost": i["cost"], "passes": len(i["passes"]), "params": list(i["params"]),
                    "mask": bool(i["mask"]), "textures": [t["kind"] for t in i["textures"] if t["kind"] != "opacitymask"]})
    return out


def particle_presets(assets: Path) -> list[dict]:
    """Every preset variant that is a particle system: id (the particle file stem), group, files to copy into a project."""
    out = []
    root = assets / "presets"
    if not root.is_dir():
        return out
    for d in sorted(root.iterdir()):
        pj = d / "preset.json"
        if not pj.is_file():
            continue
        try:
            p = read_json(pj)
        except (OSError, ValueError):
            continue
        for v in p.get("variants", []):
            objs = [o for o in v.get("objects", []) if o.get("particle")]
            if not objs:
                continue
            for o in objs:
                pid = Path(o["particle"]).stem
                out.append({"id": pid, "group": d.name, "name": o.get("name", pid), "particle": o["particle"],
                            "tag": p.get("tag"), "dependencies": v.get("dependencies", []), "dir": str(d),
                            "layers_in_variant": len(objs), "default_scale": o.get("scale"), "default_origin": o.get("origin")})
    return out


def find_preset(assets: Path, pid: str) -> dict:
    matches = [p for p in particle_presets(assets) if p["id"] == pid]
    if not matches:
        raise FileNotFoundError(f"no particle preset '{pid}' (see `wpforge particles`)")
    return matches[0]


def particle_info(assets: Path, pid: str) -> dict:
    """The preset plus the numbers that decide how it looks: max count, emitter rate and size, lifetime, renderer."""
    p = find_preset(assets, pid)
    j = read_json(Path(p["dir"]) / p["particle"])
    ini = {i.get("name"): i for i in j.get("initializer", []) or []}
    em = (j.get("emitter") or [{}])[0]
    info = dict(p)
    info.update(maxcount=j.get("maxcount"), emitter=em.get("name"), rate=em.get("rate"), emitter_size=em.get("distancemax"),
                lifetime=[ini.get("lifetimerandom", {}).get("min"), ini.get("lifetimerandom", {}).get("max")],
                size=[ini.get("sizerandom", {}).get("min"), ini.get("sizerandom", {}).get("max")],
                renderer=[r.get("name") for r in j.get("renderer", []) or []],
                operators=[o.get("name") for o in j.get("operator", []) or []], children=len(j.get("children") or []),
                overrides=["count", "rate", "size", "speed", "lifetime", "alpha", "color"])
    return info
