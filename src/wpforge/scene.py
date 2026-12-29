"""Build image scenes the way the editor does: image layers, stock effects with masks, particle presets.

File shapes were read from Workshop scenes and proven by rendering in Wallpaper Engine 2.8.52:
- image layer   models/<n>.json {"autosize": true, "material": "materials/<n>.json"}; the material uses shader
                genericimage4 with textures ["<n>"] -> materials/<n>.tex. Scene object: image, origin (canvas px, y up,
                centre of the layer), size (image px), scale.
- stock effect  the scene entry names effects/<e>/effect.json, but the effect's materials and shaders live inside the
                engine's effect folder: they must be copied into the project or the engine logs "Failed opening:
                materials/effects/<e>.json" and renders the layer without the effect.
- mask          passes[i].textures[slot] = "masks/<name>" -> materials/masks/<name>.tex; the pass and slot come from the
                shader's sampler annotations ("mode": "opacitymask") and differ per effect.
- particles     object {"particle": "particles/presets/<p>.json", origin, scale, instanceoverride}; the preset's particle
                and material files are copied from assets/presets/<group>/.
"""
from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

from . import assets as A
from . import project as P
from . import tex

BLEND = {"normal": "translucent", "add": "additive", "translucent": "translucent", "additive": "additive"}


def slug(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
    return s or "layer"


def canvas(scene: dict) -> tuple[int, int]:
    o = scene["general"]["orthogonalprojection"]
    return int(o["width"]), int(o["height"])


def find_layer(scene: dict, ref: str) -> dict:
    for o in scene.get("objects", []):
        if str(o.get("id")) == str(ref) or str(o.get("name", "")).lower() == str(ref).lower():
            return o
    names = ", ".join(f"{o.get('name')} (id {o.get('id')})" for o in scene.get("objects", []))
    raise KeyError(f"no layer '{ref}' in the scene; layers: {names or 'none'}")


def layer_kind(o: dict) -> str:
    img = str(o.get("image", ""))
    if "particle" in o:
        return "particle"
    if img.endswith("solidlayer.json"):
        return "solid"
    if img.endswith(("composelayer.json", "fullscreenlayer.json")):
        return "compose"
    for k in ("image", "text", "sound", "light", "model"):
        if k in o:
            return k
    return "group"


def list_layers(project: Path) -> list[dict]:
    scene = P.read_json(project / "scene.json")
    out = []
    for o in scene.get("objects", []):
        fx = []
        for e in o.get("effects", []) or []:
            m = re.match(r"effects/(.+)/effect\.json$", e.get("file", ""))
            masks = [t for ps in e.get("passes", []) or [] for t in (ps.get("textures") or []) if t]
            fx.append({"effect": m.group(1) if m else e.get("file"), "id": e.get("id"), "visible": e.get("visible", True), "textures": masks})
        out.append({"id": o.get("id"), "name": o.get("name"), "kind": layer_kind(o), "source": o.get("image") or o.get("particle"),
                    "origin": o.get("origin"), "size": o.get("size"), "scale": o.get("scale"), "effects": fx})
    return out


def _unique(scene: dict, name: str) -> str:
    names = {str(o.get("name", "")).lower() for o in scene.get("objects", [])}
    if name.lower() not in names:
        return name
    i = 2
    while f"{name}{i}".lower() in names:
        i += 1
    return f"{name}{i}"


def add_image_layer(project: Path, image: Path, name: str | None = None, fit: str = "cover", x: float | None = None,
                    y: float | None = None, scale: float | None = None, alpha: float = 1.0, blend: str = "normal",
                    parallax: float | None = None) -> dict:
    """Import a PNG or JPEG as an image layer on top of the scene. `fit` cover|contain|none places it when no scale is
    given; x, y are canvas pixels from the top-left corner (the forge converts to the engine's y-up origin)."""
    sp = project / "scene.json"
    scene = P.read_json(sp)
    cw, ch = canvas(scene)
    data = image.read_bytes()
    tdata, meta = tex.embedded_tex(data)
    iw, ih = meta["image"]
    name = _unique(scene, name or image.stem)
    stem = slug(name)
    while (project / "materials" / f"{stem}.tex").exists():
        stem += "_"
    if blend not in BLEND:
        raise ValueError(f"blend: {', '.join(sorted(set(BLEND)))}")
    (project / "materials").mkdir(parents=True, exist_ok=True)
    (project / "materials" / f"{stem}.tex").write_bytes(tdata)
    P.write_json(project / "materials" / f"{stem}.json", {"passes": [{
        "blending": BLEND[blend], "cullmode": "nocull", "depthtest": "disabled", "depthwrite": "disabled",
        "shader": "genericimage4", "textures": [stem]}]})
    P.write_json(project / "models" / f"{stem}.json", {"autosize": True, "material": f"materials/{stem}.json"})
    if scale is None:
        scale = {"cover": max(cw / iw, ch / ih), "contain": min(cw / iw, ch / ih)}.get(fit, 1.0)
    px = cw / 2 if x is None else float(x)
    py = ch / 2 if y is None else float(y)
    oid = P.next_id(scene)
    obj = {"angles": "0.00000 0.00000 0.00000", "castshadow": False, "effects": [], "id": oid, "image": f"models/{stem}.json",
           "name": name, "origin": P.vec([px, ch - py, 0]), "scale": P.vec([scale, scale, 1]), "size": P.vec([iw, ih]),
           "visible": True}
    if alpha != 1.0:
        obj["alpha"] = float(alpha)
    if parallax is not None:
        obj["parallaxDepth"] = P.vec([parallax, parallax])
    scene["objects"].append(obj)
    P.write_json(sp, scene)
    return {"layer": name, "id": oid, "image": [iw, ih], "file": meta["file"], "scale": round(scale, 5), "position": [px, py],
            "covers_canvas": iw * scale >= cw - 1 and ih * scale >= ch - 1, "texture": f"materials/{stem}.tex",
            "texture_bytes": len(tdata)}


def install_effect(project: Path, assets: Path, effect: str) -> list[str]:
    """Copy a stock effect's own files into the project (effect.json, materials, shaders, its textures as .tex)."""
    src = assets / "effects" / effect
    info = A.effect_info(assets, effect)
    copied = []
    todo = [f"effects/{effect}/effect.json"] + list(info["dependencies"])
    for rel in todo:
        s = src / rel.removeprefix(f"effects/{effect}/") if rel.startswith("effects/") else src / rel
        dst = project / rel
        if s.is_file() and not dst.is_file():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(s, dst)
            copied.append(rel)
    mats = src / "materials"
    if mats.is_dir():   # textures the effect ships as source images (waterflow's phase map, waterripple's normal map)
        for f in mats.rglob("*"):
            if f.suffix.lower() in (".png", ".jpg", ".jpeg") and "preview" not in f.parts:
                dst = project / "materials" / f.relative_to(mats).with_suffix(".tex")
                if not dst.is_file():
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    dst.write_bytes(tex.embedded_tex(f.read_bytes(), clamp=False)[0])
                    copied.append(dst.relative_to(project).as_posix())
    return copied


def _value(v):
    if isinstance(v, (list, tuple)):
        return " ".join(str(float(x)) for x in v)
    if isinstance(v, str):
        parts = v.replace(",", " ").split()
        try:
            nums = [float(p) for p in parts]
        except ValueError:
            return v
        return nums[0] if len(nums) == 1 else " ".join(str(n) for n in nums)
    return v


def check_values(info: dict, values: dict) -> tuple[list[str], list[str]]:
    errors, warnings = [], []
    for k, v in values.items():
        p = info["params"].get(k)
        if not p:
            errors.append(f"'{k}' is not a value of {info['name']}; values: " + ", ".join(
                f"{n} (default {d.get('default')}" + (f", range {d['range']}" if d.get("range") else "") + ")" for n, d in info["params"].items()))
            continue
        rng = p.get("range")
        if rng and isinstance(v, (int, float)) and not (float(rng[0]) <= float(v) <= float(rng[1])):
            warnings.append(f"{k}={v} is outside the editor's range {rng}")
    return errors, warnings


def add_effect(project: Path, assets: Path, layer: str, effect: str, values: dict | None = None, mask: str | None = None,
               textures: dict | None = None, combos: dict | None = None) -> dict:
    """Add a stock effect to a layer. `mask` is a texture name under materials/ (e.g. "masks/hair"); `textures` maps a
    texture kind or slot number (flowmask, depth, 1, 2 ...) to a texture name; `combos` sets shader switches."""
    sp = project / "scene.json"
    scene = P.read_json(sp)
    obj = find_layer(scene, layer)
    if layer_kind(obj) == "particle":
        raise ValueError("effects go on image layers, not on particle systems")
    info = A.effect_info(assets, effect)
    values = {k: _value(v) for k, v in (values or {}).items()}
    errors, warnings = check_values(info, values)
    if mask and not info["mask"]:
        errors.append(f"{effect} has no opacity mask slot")
    slots: dict[int, dict[int, str]] = {}
    if mask and info["mask"]:
        slots.setdefault(info["mask"]["pass"], {})[info["mask"]["slot"]] = mask
    for key, ref in (textures or {}).items():
        hit = [t for t in info["textures"] if str(t["slot"]) == str(key) or t["kind"] == key]
        if not hit:
            errors.append(f"{effect} has no texture '{key}'; textures: " + ", ".join(f"{t['kind']} (slot {t['slot']})" for t in info["textures"]))
            continue
        slots.setdefault(hit[0]["pass"], {})[hit[0]["slot"]] = ref
    known_combos = {c["combo"] for ps in info["passes"] for c in ps["combos"]}
    for c in (combos or {}):
        if c not in known_combos:
            errors.append(f"{effect} has no combo '{c}'; combos: {', '.join(sorted(known_combos)) or 'none'}")
    for ps in slots.values():
        for slot, ref in list(ps.items()):
            if not (project / "materials" / f"{ref}.tex").is_file() and not (assets / "materials" / f"{ref}.tex").is_file():
                # `mask` stores names in lower case with underscores: accept the name as it was typed
                alt = "/".join(ref.replace("\\", "/").split("/")[:-1] + [slug(ref.replace("\\", "/").split("/")[-1])])
                if not ref.startswith("masks/") and (project / "materials" / "masks" / f"{slug(ref)}.tex").is_file():
                    alt = f"masks/{slug(ref)}"
                if (project / "materials" / f"{alt}.tex").is_file():
                    ps[slot] = alt
                    continue
                have = sorted(f"masks/{f.stem}" for f in (project / "materials" / "masks").glob("*.tex")) if (project / "materials" / "masks").is_dir() else []
                errors.append(f"texture materials/{ref}.tex does not exist (make it with `wpforge mask` or `wpforge tex`); "
                              f"masks in this project: {', '.join(have) or 'none'}")
    if errors:
        raise ValueError("; ".join(errors))
    copied = install_effect(project, assets, effect)
    oid = P.next_id(scene)
    passes = []
    for i, ps in enumerate(info["passes"]):
        d: dict = {"id": oid + 1 + i}
        cb = dict(ps["material_combos"])
        cb.update({k: int(v) for k, v in (combos or {}).items() if k in {c["combo"] for c in ps["combos"]}})
        if cb:
            d["combos"] = cb
        csv = {k: v for k, v in values.items() if k in ps["params"]}
        if csv:
            d["constantshadervalues"] = csv
        if i in slots:
            d["textures"] = [slots[i].get(n) for n in range(max(slots[i]) + 1)]
        passes.append(d)
    entry = {"file": f"effects/{effect}/effect.json", "id": oid, "name": "", "passes": passes, "visible": True}
    obj.setdefault("effects", []).append(entry)
    P.write_json(sp, scene)
    return {"layer": obj.get("name"), "effect": effect, "id": oid, "values": values, "mask": mask,
            "textures": {str(k): v for k, v in (textures or {}).items()}, "cost": info["cost"],
            "defaults_used": {k: v.get("default") for k, v in info["params"].items() if k not in values},
            "copied": copied, "warnings": warnings}


def write_mask(project: Path, name: str, w: int, h: int, gray: bytes | None = None, rgba: bytes | None = None,
               png: bytes | None = None) -> str:
    """materials/masks/<name>.tex from gray bytes (R8), RGBA bytes or a ready PNG (both stored as an embedded PNG).
    Returns the texture name to give `fx add --mask`."""
    from . import mask as M
    stem = slug(name)
    d = project / "materials" / "masks"
    d.mkdir(parents=True, exist_ok=True)
    if gray is not None:
        data = tex.mask_tex(w, h, gray)
    else:
        data = tex.embedded_tex(png if png is not None else M.png_rgba(w, h, rgba))[0]
    (d / f"{stem}.tex").write_bytes(data)
    return f"masks/{stem}"


def add_particle(project: Path, assets: Path, preset: str, x: float | None = None, y: float | None = None,
                 scale: float | tuple = 1.0, overrides: dict | None = None, name: str | None = None,
                 parallax: float | None = None, angle: float = 0.0) -> dict:
    """Add a stock particle preset. x, y are canvas pixels from the top-left; overrides: count, rate, size, speed,
    lifetime, alpha (multipliers of the preset's own numbers) and color ("r g b" 0..1)."""
    info = A.particle_info(assets, preset)
    allowed = info["overrides"]
    for k in (overrides or {}):
        if k not in allowed:
            raise ValueError(f"override '{k}' unknown; overrides: {', '.join(allowed)}")
    sp = project / "scene.json"
    scene = P.read_json(sp)
    cw, ch = canvas(scene)
    copied = []
    for rel in info["dependencies"]:
        s, dst = Path(info["dir"]) / rel, project / rel
        if s.is_file() and not dst.is_file():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(s, dst)
            copied.append(rel)
    oid = P.next_id(scene)
    sx, sy = (scale if isinstance(scale, (list, tuple)) else (scale, scale))[:2]
    px = cw / 2 if x is None else float(x)
    py = ch / 2 if y is None else float(y)
    import math
    obj = {"angles": P.vec([0, 0, math.radians(angle)]), "id": oid, "name": _unique(scene, name or info["name"]),
           "origin": P.vec([px, ch - py, 0]), "particle": info["particle"], "scale": P.vec([sx, sy, 1]), "visible": True}
    ov = {k: _value(v) for k, v in (overrides or {}).items()}
    obj["instanceoverride"] = {"id": oid + 1, **ov}
    if parallax is not None:
        obj["parallaxDepth"] = P.vec([parallax, parallax])
    scene["objects"].append(obj)
    P.write_json(sp, scene)
    return {"layer": obj["name"], "id": oid, "preset": preset, "group": info["group"], "position": [px, py],
            "scale": [sx, sy], "overrides": ov, "maxcount": info["maxcount"], "copied": copied}


GENERAL_KEYS = {"bloom": bool, "bloomstrength": float, "bloomthreshold": float, "hdr": bool, "cameraparallax": bool,
                "cameraparallaxamount": float, "cameraparallaxdelay": float, "cameraparallaxmouseinfluence": float,
                "camerashake": bool, "camerashakeamplitude": float, "camerashakespeed": float, "camerashakeroughness": float,
                "clearcolor": str, "camerafade": bool}


def set_general(project: Path, values: dict) -> dict:
    sp = project / "scene.json"
    scene = P.read_json(sp)
    done = {}
    for k, v in values.items():
        if k not in GENERAL_KEYS:
            raise ValueError(f"'{k}' unknown; scene settings: {', '.join(GENERAL_KEYS)}")
        t = GENERAL_KEYS[k]
        done[k] = (str(v).lower() in ("1", "true", "on", "yes")) if t is bool else t(v)
    scene["general"].update(done)
    P.write_json(sp, scene)
    return done


def remove(project: Path, layer: str, effect_id: int | None = None) -> dict:
    """Remove a layer, or one effect of it by id. Files stay (other layers may share them)."""
    sp = project / "scene.json"
    scene = P.read_json(sp)
    obj = find_layer(scene, layer)
    if effect_id is None:
        scene["objects"].remove(obj)
        out = {"removed_layer": obj.get("name")}
    else:
        before = len(obj.get("effects", []))
        obj["effects"] = [e for e in obj.get("effects", []) if e.get("id") != effect_id]
        if len(obj["effects"]) == before:
            raise KeyError(f"layer '{layer}' has no effect with id {effect_id}")
        out = {"layer": obj.get("name"), "removed_effect": effect_id}
    P.write_json(sp, scene)
    return out


# ---------------------------------------------------------------- scripts, text, sound, user properties
# SceneScript binds to one property: the property's value becomes {"script": <source>, "scriptproperties": {...}, "value": <start value>}.
# The engine calls the script's exported functions (init, update, cursorClick, ...) with that value. Cursor events reach a
# layer only when it is marked solid.

SCRIPT_DIR = Path(__file__).resolve().parents[2] / "data" / "scripts"
LAYER_PROPS = {"origin": "0 0 0", "scale": "1 1 1", "angles": "0 0 0", "alpha": 1.0, "visible": True, "color": "1 1 1", "text": ""}
CURSOR_EVENTS = ("cursorEnter", "cursorLeave", "cursorMove", "cursorDown", "cursorUp", "cursorClick")
SCRIPT_EVENTS = ("init", "update", "destroy", "resizeScreen", "applyUserProperties", "applyGeneralSettings") + CURSOR_EVENTS + (
    "mediaPlaybackChanged", "mediaStatusChanged", "mediaPropertiesChanged", "mediaThumbnailChanged", "mediaTimelineChanged",
    "animationEvent", "cameraEvent", "editorDraw")


def script_library() -> list[dict]:
    out = []
    for f in sorted(SCRIPT_DIR.glob("*.js")):
        head = f.read_text(encoding="utf-8").split("\n", 1)[0]
        meta = json.loads(head.split("wpforge:", 1)[1]) if "wpforge:" in head else {}
        out.append({"id": f.stem, **meta, "file": str(f)})
    return out


def script_source(ref: str) -> tuple[str, dict]:
    """A library id, or @file.js / a path to your own script -> (source without the forge's header line, metadata)."""
    lib = {s["id"]: s for s in script_library()}
    if ref in lib:
        text = Path(lib[ref]["file"]).read_text(encoding="utf-8")
        return text.split("\n", 1)[1], lib[ref]
    p = Path(ref[1:] if ref.startswith("@") else ref)
    if not p.is_file():
        raise FileNotFoundError(f"no script '{ref}': library ids are {', '.join(lib)}; or pass a .js file")
    return p.read_text(encoding="utf-8"), {"id": p.stem, "property": None, "options": {}}


def script_check(src: str) -> dict:
    """What a script exports and declares, read from its text (the engine compiles it; this only catches the obvious)."""
    exports = re.findall(r"export\s+function\s+(\w+)", src)
    unknown = [e for e in exports if e not in SCRIPT_EVENTS]
    opts = re.findall(r"\.add(?:Slider|Checkbox|Text|Combo|Color)\(\s*\{[^}]*?name:\s*['\"]([^'\"]+)['\"][^}]*?value:\s*([^,}\n]+)", src, re.S)
    ranges = {}
    for body in re.findall(r"\.addSlider\(\s*\{([^}]*)\}", src):
        name = re.search(r"name:\s*['\"]([^'\"]+)['\"]", body)
        lo, hi = (re.search(rf"\b{k}:\s*(-?[\d.]+(?:e-?\d+)?)", body) for k in ("min", "max"))
        if name and lo and hi:
            ranges[name.group(1)] = (float(lo.group(1)), float(hi.group(1)))
    return {"events": exports, "unknown_exports": unknown, "cursor": any(e in CURSOR_EVENTS for e in exports),
            "options": {n: v.strip() for n, v in opts}, "slider_ranges": ranges,
            "declares_options": "createScriptProperties" in src,
            "braces_balanced": src.count("{") == src.count("}") and src.count("(") == src.count(")")}


def _option(v):
    if isinstance(v, bool):
        return v
    s = str(v).strip()
    if s.lower() in ("true", "false"):
        return s.lower() == "true"
    try:
        return float(s) if "." in s or "e" in s.lower() else int(s)
    except ValueError:
        return s


def add_script(project: Path, layer: str, prop: str, script: str, options: dict | None = None, effect_id: int | None = None) -> dict:
    """Bind a script to a layer property (origin, scale, angles, alpha, visible, color, text), to a particle override
    (rate, count, size, speed, alpha, lifetime) or, with effect_id, to one value of an effect on the layer."""
    src, meta = script_source(script)
    chk = script_check(src)
    if not chk["events"]:
        raise ValueError("the script exports no event function (update, init, cursorClick, ...): the engine would never call it")
    warn = []
    if chk["unknown_exports"]:
        # A newer engine may know it: say so, do not refuse the script.
        warn.append(f"{', '.join(chk['unknown_exports'])}: not an event this forge knows, so the engine may never call it; known: {', '.join(SCRIPT_EVENTS)}")
    for k in (options or {}):
        if k in chk["options"]:
            continue
        if chk["options"] or not chk["declares_options"]:
            raise ValueError(f"script '{meta['id']}' has no option '{k}'; options: {', '.join(chk['options']) or 'none'}")
        warn.append(f"could not read the options of script '{meta['id']}'; '{k}' was written unchecked")
    sp = project / "scene.json"
    scene = P.read_json(sp)
    obj = find_layer(scene, layer)
    kind = layer_kind(obj)
    if effect_id is not None:
        eff = next((e for e in obj.get("effects", []) if e.get("id") == effect_id), None)
        if not eff:
            raise KeyError(f"layer '{layer}' has no effect with id {effect_id} (see `wpforge layers`)")
        holder = next((ps.setdefault("constantshadervalues", {}) for ps in eff.get("passes", [])
                       if prop in (ps.get("constantshadervalues") or {})), None)
        if holder is None:
            eff.setdefault("passes", [{}])
            holder = eff["passes"][0].setdefault("constantshadervalues", {})
            if prop not in holder:
                raise KeyError(f"effect {effect_id} has no value '{prop}' set; set it first with add-effect --set {prop}=<start value>")
        where = f"effect {effect_id} value {prop}"
    elif kind == "particle" and prop in ("rate", "count", "size", "speed", "alpha", "lifetime"):
        holder = obj.setdefault("instanceoverride", {"id": P.next_id(scene)})
        holder.setdefault(prop, 1.0)
        where = f"particle override {prop}"
    else:
        if prop not in LAYER_PROPS:
            raise ValueError(f"property '{prop}' unknown; layer properties: {', '.join(LAYER_PROPS)} (or --effect <id> with an effect value)")
        if prop == "text" and kind != "text":
            raise ValueError(f"'{obj.get('name')}' is a {kind} layer; `text` scripts need a text layer (wpforge add-text)")
        holder = obj
        holder.setdefault(prop, LAYER_PROPS[prop])
        where = f"layer property {prop}"
    wants = meta.get("property")
    if wants and effect_id is None and prop not in wants and not ("number" in wants and prop == "alpha"):
        warn.append(f"script '{meta['id']}' is written for {', '.join(wants)}; on '{prop}' it may return the wrong type")
    if wants and effect_id is not None and "number" not in wants:
        warn.append(f"script '{meta['id']}' is written for {', '.join(wants)}, not for an effect value")
    cur = holder[prop]
    start = cur.get("value") if isinstance(cur, dict) else cur
    entry = {"script": src, "value": start}
    opts = {k: _option(v) for k, v in (options or {}).items()}
    # per-property defaults from the script's metadata (audio on scale: 1..1.2, not 0.3..1), unless given
    applied = {k: v for k, v in ((meta.get("property_defaults") or {}).get(prop) or {}).items() if k not in opts}
    opts = {**applied, **opts}
    for k, v in opts.items():
        rng = chk["slider_ranges"].get(k)
        if rng is None:
            continue
        if isinstance(v, bool) or not isinstance(v, (int, float)) or v != v or v in (float("inf"), float("-inf")):
            warn.append(f"option {k}={v!r} is not a number; the script's slider expects {rng[0]:g}..{rng[1]:g}")
        elif not rng[0] <= v <= rng[1]:
            warn.append(f"option {k}={v:g} is outside the script's slider range {rng[0]:g}..{rng[1]:g}; written as given")
    if isinstance(cur, dict) and "user" in cur:
        entry["user"] = cur["user"]
    if opts:
        entry["scriptproperties"] = opts
    holder[prop] = entry
    if chk["cursor"] and kind in ("image", "text", "solid"):
        obj["solid"] = True                      # cursor events only reach layers marked solid
    elif chk["cursor"]:
        warn.append(f"cursor events need an image or text layer; '{obj.get('name')}' is a {kind} layer")
    P.write_json(sp, scene)
    return {"layer": obj.get("name"), "bound": where, "script": meta["id"], "events": chk["events"], "options": opts,
            "defaults_applied": applied, "available_options": meta.get("options") or chk["options"], "warnings": warn}


def add_text(project: Path, assets: Path | None, text: str, x: float | None = None, y: float | None = None, pointsize: float = 32,
             font: str = "systemfont_arial", color: str = "1 1 1", alpha: float = 1.0, name: str | None = None,
             align: str = "center", parallax: float | None = None) -> dict:
    """A text layer. `font` is a system font (systemfont_arial, systemfont_consolas, ...) or a .ttf/.otf: a file path, or
    the name of one of the engine's bundled fonts (copied into the project)."""
    sp = project / "scene.json"
    scene = P.read_json(sp)
    cw, ch = canvas(scene)
    fref = font
    if not font.startswith("systemfont_"):
        src = Path(font)
        if not src.is_file() and assets:
            hits = [f for f in (assets / "fonts").glob("*") if f.suffix.lower() in (".ttf", ".otf") and font.lower() in (f.name.lower(), f.stem.lower())]
            src = hits[0] if hits else src
        if not src.is_file():
            have = ", ".join(sorted(f.stem for f in (assets / "fonts").glob("*.[to]tf"))) if assets else ""
            raise FileNotFoundError(f"font '{font}' not found; use systemfont_<name>, a .ttf/.otf path, or a bundled font: {have}")
        (project / "fonts").mkdir(exist_ok=True)
        if not (project / "fonts" / src.name).is_file():
            shutil.copy2(src, project / "fonts" / src.name)
        fref = f"fonts/{src.name}"
    lines = text.split("\n")
    bw = max(64, round(max(len(ln) for ln in lines) * pointsize * 1.4 + 64))
    bh = max(64, round(len(lines) * pointsize * 3.2 + 64))
    px = cw / 2 if x is None else float(x)
    py = ch / 2 if y is None else float(y)
    oid = P.next_id(scene)
    obj = {"alpha": float(alpha), "angles": "0.00000 0.00000 0.00000", "color": _value(color), "disablepropagation": False,
           "font": fref, "horizontalalign": align, "id": oid, "limitrows": False, "limituseellipsis": False, "limitwidth": False,
           "maxrows": 1, "maxwidth": 500.0, "name": _unique(scene, name or "text"), "origin": P.vec([px, ch - py, 0]),
           "padding": "32.00000 32.00000", "pointsize": float(pointsize), "scale": "1.00000 1.00000 1.00000",
           "size": P.vec([bw, bh]), "spacing": "0.00000 0.00000", "text": text, "verticalalign": "center", "visible": True}
    if parallax is not None:
        obj["parallaxDepth"] = P.vec([parallax, parallax])
    scene["objects"].append(obj)
    P.write_json(sp, scene)
    return {"layer": obj["name"], "id": oid, "font": fref, "pointsize": pointsize, "position": [px, py]}


def add_sound(project: Path, sound: Path, volume: float = 0.5, mode: str = "loop", name: str | None = None) -> dict:
    """A sound layer: loop (music, ambience), random (one-shots at random gaps) or single."""
    if mode not in ("loop", "random", "single"):
        raise ValueError("mode: loop, random, single")
    if sound.suffix.lower() not in (".mp3", ".ogg", ".wav", ".flac", ".m4a"):
        raise ValueError(f"{sound.suffix}: use mp3, ogg, wav, flac or m4a")
    sp = project / "scene.json"
    scene = P.read_json(sp)
    (project / "sounds").mkdir(exist_ok=True)
    dst = project / "sounds" / sound.name
    if not dst.is_file():
        shutil.copy2(sound, dst)
    oid = P.next_id(scene)
    obj = {"id": oid, "maxtime": 10.0, "mintime": 3.0, "muteineditor": False, "name": _unique(scene, name or sound.stem),
           "playbackmode": mode, "sound": [f"sounds/{sound.name}"], "startsilent": False, "volume": float(volume)}
    scene["objects"].append(obj)
    P.write_json(sp, scene)
    return {"layer": obj["name"], "id": oid, "sound": f"sounds/{sound.name}", "mode": mode, "volume": volume,
            "note": "people can mute wallpaper audio; never make the scene depend on it"}


def add_user_property(project: Path, key: str, spec: dict, binds: list[str] | None = None) -> dict:
    """Add a setting people can change in Wallpaper Engine's panel and tie it to the scene. A bind is
    `<layer>.<property>` (visible, alpha, color, scale ...), `<layer>.effect<id>.<value>`, `<layer>.effect<id>` (the
    effect on/off), `<layer>.script.<property>.<option>` (an option of a script on a layer property, or on the one
    effect value of that name), `<layer>.effect<id>.<value>.<option>` (an option of a script on an effect value, as
    `add-script --effect` writes it) or `<layer>.particle.<override>`."""
    if not P.NAME_RE.match(key):
        raise ValueError("property key: lower-case letters, digits and _ (starting with a letter)")
    pjp = project / "project.json"
    pj = P.read_json(pjp)
    if key in pj.get("general", {}).get("properties", {}):
        raise ValueError(f"user property '{key}' already exists")
    P.add_property(pj, key, spec)
    default = pj["general"]["properties"][key]["value"]
    sp = project / "scene.json"
    scene = P.read_json(sp)
    done = []

    def tie(holder: dict, k: str, fallback):
        cur = holder.get(k, fallback)
        if isinstance(cur, dict) and "script" in cur:
            cur["user"] = key
            holder[k] = cur
        else:
            holder[k] = {"user": key, "value": default if not isinstance(cur, dict) else cur.get("value", default)}

    def scripted_effect_values(obj: dict, value: str, eff: dict | None = None) -> list[tuple[dict, dict]]:
        """(effect, scripted value) pairs on the layer whose constantshadervalues[value] carries a script."""
        hits = []
        for e in ([eff] if eff else obj.get("effects", [])):
            for ps in e.get("passes", []):
                v = (ps.get("constantshadervalues") or {}).get(value)
                if isinstance(v, dict) and "script" in v:
                    hits.append((e, v))
        return hits

    for b in binds or []:
        parts = b.split(".")
        obj = find_layer(scene, parts[0])
        if len(parts) == 2 and parts[1].startswith("effect"):
            eff = next((e for e in obj.get("effects", []) if str(e.get("id")) == parts[1][6:]), None)
            if not eff:
                raise KeyError(f"{b}: no effect with that id on the layer")
            tie(eff, "visible", True)
        elif len(parts) == 4 and parts[1].startswith("effect"):
            eff = next((e for e in obj.get("effects", []) if str(e.get("id")) == parts[1][6:]), None)
            if not eff:
                raise KeyError(f"{b}: no effect with that id on the layer")
            hits = scripted_effect_values(obj, parts[2], eff)
            if not hits:
                raise KeyError(f"{b}: effect {parts[1][6:]} value '{parts[2]}' has no script "
                               f"(add-script <project> {parts[0]} {parts[2]} <script> --effect {parts[1][6:]} first)")
            hits[0][1].setdefault("scriptproperties", {})[parts[3]] = {"user": key, "value": default}
        elif len(parts) == 3 and parts[1].startswith("effect"):
            eff = next((e for e in obj.get("effects", []) if str(e.get("id")) == parts[1][6:]), None)
            if not eff:
                raise KeyError(f"{b}: no effect with that id on the layer")
            ps = next((p for p in eff.get("passes", []) if parts[2] in (p.get("constantshadervalues") or {})), None) or eff.setdefault("passes", [{}])[0]
            tie(ps.setdefault("constantshadervalues", {}), parts[2], default)
        elif len(parts) == 4 and parts[1] == "script":
            cur = obj.get(parts[2])
            if not (isinstance(cur, dict) and "script" in cur):
                hits = scripted_effect_values(obj, parts[2])      # a script on an effect value of that name
                if len(hits) > 1:
                    ids = ", ".join(str(e.get("id")) for e, _ in hits)
                    raise KeyError(f"{b}: effects {ids} each have a scripted value '{parts[2]}'; "
                                   f"name one: {parts[0]}.effect<id>.{parts[2]}.{parts[3]}")
                if not hits:
                    raise KeyError(f"{b}: neither layer property '{parts[2]}' nor an effect value '{parts[2]}' has a script "
                                   f"(forms: {parts[0]}.script.<property>.<option>, {parts[0]}.effect<id>.<value>.<option>)")
                cur = hits[0][1]
            cur.setdefault("scriptproperties", {})[parts[3]] = {"user": key, "value": default}
        elif len(parts) == 3 and parts[1] == "particle":
            tie(obj.setdefault("instanceoverride", {"id": P.next_id(scene)}), parts[2], default)
        elif len(parts) == 2:
            tie(obj, parts[1], LAYER_PROPS.get(parts[1], default))
        else:
            raise ValueError(f"bind '{b}': write <layer>.<property>, <layer>.effect<id>[.<value>[.<option>]], "
                             "<layer>.script.<property>.<option> or <layer>.particle.<override>")
        done.append(b)
    P.write_json(pjp, pj)
    P.write_json(sp, scene)
    return {"property": key, "type": spec.get("type", "slider"), "value": default, "bound": done}


# ---------------------------------------------------------------- editing layers, generated lights, cut-outs

def _plain(v):
    """The value behind a property that may be wrapped by a script or a user binding."""
    return v.get("value") if isinstance(v, dict) else v


def _put(obj: dict, key: str, value) -> None:
    if isinstance(obj.get(key), dict):
        obj[key]["value"] = value            # keep the script / user binding, change its start value
    else:
        obj[key] = value


def cover_margin(scene: dict, obj: dict) -> float | None:
    """How far the layer reaches past the canvas, as a share of the canvas (0 = exactly covers, negative = too small)."""
    try:
        cw, ch = canvas(scene)
        sw, sh = (float(x) for x in str(_plain(obj.get("size", ""))).split()[:2])
        sx, sy = (abs(float(x)) for x in str(_plain(obj.get("scale", "1 1 1"))).split()[:2])
        return round(min(sw * sx / cw, sh * sy / ch) - 1.0, 4)
    except (ValueError, TypeError):
        return None


def set_layer(project: Path, layer: str, x: float | None = None, y: float | None = None, scale: float | None = None,
              scale_by: float | None = None, alpha: float | None = None, parallax: float | None = None,
              visible: bool | None = None, angle: float | None = None, name: str | None = None, order: str | None = None) -> dict:
    """Move, scale, fade, rename or reorder a layer. x, y are canvas pixels from the top-left; order is top | bottom."""
    sp = project / "scene.json"
    scene = P.read_json(sp)
    obj = find_layer(scene, layer)
    _, ch = canvas(scene)
    done = {}
    if x is not None or y is not None:
        ox, oy, oz = (float(v) for v in str(_plain(obj.get("origin", "0 0 0"))).split()[:3])
        ox = ox if x is None else float(x)
        oy = oy if y is None else ch - float(y)
        _put(obj, "origin", P.vec([ox, oy, oz]))
        done["position"] = [ox, ch - oy]
    if scale is not None or scale_by is not None:
        sx, sy, sz = (float(v) for v in str(_plain(obj.get("scale", "1 1 1"))).split()[:3])
        if scale is not None:
            sx = sy = float(scale)
        if scale_by is not None:
            sx, sy = sx * float(scale_by), sy * float(scale_by)
        _put(obj, "scale", P.vec([sx, sy, sz]))
        done["scale"] = [round(sx, 5), round(sy, 5)]
    if alpha is not None:
        _put(obj, "alpha", float(alpha))
        done["alpha"] = float(alpha)
    if visible is not None:
        _put(obj, "visible", bool(visible))
        done["visible"] = bool(visible)
    if angle is not None:
        # scene.json stores angles in radians (stock scenes: 3.142 = half a turn); the command takes degrees
        import math
        _put(obj, "angles", P.vec([0, 0, math.radians(float(angle))]))
        done["angle"] = float(angle)
    if parallax is not None:
        obj["parallaxDepth"] = P.vec([parallax, parallax])
        done["parallax"] = float(parallax)
    if name:
        obj["name"] = _unique(scene, name) if name != obj.get("name") else name
        done["name"] = obj["name"]
    if order:
        if order not in ("top", "bottom"):
            raise ValueError("order: top or bottom")
        scene["objects"].remove(obj)
        scene["objects"].insert(len(scene["objects"]) if order == "top" else 0, obj)
        done["order"] = order
    if not done:
        raise ValueError("nothing to change: give --x/--y, --scale, --scale-by, --alpha, --parallax, --visible, --angle, --name or --order")
    P.write_json(sp, scene)
    done["cover_margin"] = cover_margin(scene, obj) if layer_kind(obj) == "image" else None
    return {"layer": obj.get("name"), **done}


def glow_png(size: int, color: tuple[float, float, float], power: float = 2.0) -> bytes:
    """A soft round light: colour everywhere, alpha falling smoothly to 0 at the edge."""
    from . import mask as M
    r, g, b = (max(0, min(255, int(c * 255 + 0.5))) for c in color)
    half = size / 2
    px = bytearray(size * size * 4)
    for yy in range(size):
        for xx in range(size):
            d = min(1.0, (((xx + 0.5 - half) ** 2 + (yy + 0.5 - half) ** 2) ** 0.5) / half)
            a = (1 - d * d * (3 - 2 * d)) ** power
            i = (yy * size + xx) * 4
            px[i], px[i + 1], px[i + 2], px[i + 3] = r, g, b, int(a * 255 + 0.5)
    return M.png_rgba(size, size, bytes(px))


def add_light(project: Path, x: float | None = None, y: float | None = None, size: float = 600, color: str = "1 0.9 0.7",
              alpha: float = 0.4, name: str | None = None, parallax: float | None = None) -> dict:
    """A generated soft glow as its own additive layer: a lamp halo, a sun patch, or a light that follows the cursor."""
    try:
        rgb = tuple(float(c) for c in color.replace(",", " ").split())
        assert len(rgb) == 3
    except (ValueError, AssertionError):
        raise ValueError('color: "r g b" with each 0..1, e.g. "1 0.9 0.7"') from None
    work = project / ".wpforge" / "sprites"
    work.mkdir(parents=True, exist_ok=True)
    scene = P.read_json(project / "scene.json")
    lname = _unique(scene, name or "light")
    f = work / f"{slug(lname)}.png"
    f.write_bytes(glow_png(128, rgb))
    r = add_image_layer(project, f, name=lname, x=x, y=y, scale=float(size) / 128, alpha=alpha, blend="add", parallax=parallax)
    r["note"] = "additive: it brightens what is under it. Bind a script to move or pulse it (cursor-follow, pulse, audio, night-only)."
    return r


def layer_picture(project: Path, obj: dict) -> tuple[Path, str, bytes] | None:
    """(tex path, 'png'|'jpg', picture bytes) of an image layer whose texture embeds a PNG or JPEG."""
    try:
        model = A.read_json(project / obj["image"])
        tname = A.read_json(project / model["material"])["passes"][0]["textures"][0]
        tfile = project / "materials" / f"{tname}.tex"
        got = tex.embedded_file(tfile.read_bytes())
        return (tfile, *got) if got else None
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        return None


def cut_layer(project: Path, name: str, shapes: list[dict], layer: str | None = None, fill: bool = False) -> dict:
    """Lift a region of a picture layer onto its own layer, exactly where it was, so a script can move it. With `fill`
    the hole it leaves in the picture is patched from its surroundings (the original texture is backed up)."""
    from . import imaging, mask as M
    if not imaging.available():
        raise ValueError("cut needs Windows PowerShell (System.Drawing); cut the sprite in an image tool and use add-image")
    sp = project / "scene.json"
    scene = P.read_json(sp)
    src = find_layer(scene, layer) if layer else next((o for o in scene["objects"] if layer_kind(o) == "image"), None)
    if src is None:
        raise KeyError("the scene has no image layer to cut from")
    pic = layer_picture(project, src)
    if not pic:
        raise ValueError(f"layer '{src.get('name')}' has no embedded picture to cut from")
    tfile, ext, body = pic
    _, iw, ih = tex.image_size(body)
    mw = 768 if iw >= ih else max(8, round(768 * iw / ih))
    mh = max(8, round(768 * ih / iw)) if iw >= ih else 768
    gray = M.rasterize(shapes, mw, mh)
    cols = [i % mw for i, g in enumerate(gray) if g > 5]
    if not cols:
        raise ValueError("the shapes cover nothing: coordinates are 0..1 from the top-left of the layer picture")
    rows = [i // mw for i, g in enumerate(gray) if g > 5]
    pad = 2
    box = (max(0, (min(cols) - pad) * iw // mw), max(0, (min(rows) - pad) * ih // mh),
           min(iw, (max(cols) + 1 + pad) * iw // mw + 1), min(ih, (max(rows) + 1 + pad) * ih // mh + 1))
    work = project / ".wpforge" / "sprites"
    work.mkdir(parents=True, exist_ok=True)
    stem = slug(name)
    picture = work / f"_source_{slug(str(src.get('name')))}.{ext}"
    picture.write_bytes(body)
    mpng = work / f"{stem}_mask.png"
    mpng.write_bytes(M.png_gray(mw, mh, gray))
    sprite = work / f"{stem}.png"
    patched = work / f"_patched_{slug(str(src.get('name')))}.{ext}" if fill else None
    got = imaging.cut(picture, mpng, box, sprite, patched)
    x0, y0, x1, y1 = got["box"]
    ox, oy, _ = (float(v) for v in str(_plain(src.get("origin"))).split()[:3])
    sx, sy = (float(v) for v in str(_plain(src.get("scale", "1 1 1"))).split()[:2])
    _, ch = canvas(scene)
    cx = ox + ((x0 + x1) / 2 - iw / 2) * sx
    cy_top = (ch - oy) + ((y0 + y1) / 2 - ih / 2) * sy
    out: dict = {"cut_from": src.get("name"), "box_pixels": [x0, y0, x1, y1]}
    if fill:
        bak = project / ".wpforge" / "backup-textures"
        bak.mkdir(parents=True, exist_ok=True)
        keep = bak / tfile.name
        if not keep.exists():
            shutil.copy2(tfile, keep)                      # the untouched picture, kept once
        tfile.write_bytes(tex.embedded_tex(patched.read_bytes())[0])
        out["hole_patched"] = True
        out["original_texture"] = str(keep)
    r = add_image_layer(project, sprite, name=name, x=cx, y=cy_top, scale=sx)
    scene = P.read_json(sp)
    new = find_layer(scene, r["layer"])
    if src.get("parallaxDepth"):
        new["parallaxDepth"] = src["parallaxDepth"]
    # sit directly above the picture it came from, under particles and lights added later
    scene["objects"].remove(new)
    scene["objects"].insert(scene["objects"].index(find_layer(scene, str(src.get("id")))) + 1, new)
    P.write_json(sp, scene)
    out.update(layer=r["layer"], id=r["id"], position=[round(cx, 1), round(cy_top, 1)], sprite=str(sprite),
               note="effects on the source layer no longer move this object; give it its own script or effect"
                    + ("" if fill else "; the original is still painted underneath (add --fill to patch it out)"))
    return out
