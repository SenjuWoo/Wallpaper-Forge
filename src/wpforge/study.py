"""Study an existing Wallpaper Engine scene: unpack it, decode its textures and summarise how it is built.

scene.json facts used here (checked on 8 Workshop scenes):
- objects[] is the draw order. A layer is a particle system ("particle"), sound ("sound": [paths]), text ("text"),
  3D model ("model": *.mdl), light ("light") or image ("image": models/<x>.json); image layers whose model is
  models/util/solidlayer*.json, composelayer.json or fullscreenlayer.json are solid / compose / fullscreen layers.
  Objects with none of these are groups. Particle layers also carry "image": null and "model": null.
- An image layer's model json has "puppet": models/<x>.mdl when the layer is puppet-warped; the object's
  "animationlayers" list holds its puppet animations.
- Any value may be wrapped: {"value": v, "script": js[, "scriptproperties"]} (SceneScript), {"value": v,
  "animation": {...}} (timeline), {"value": v, "user": key | {"name": key, "condition": ...}} (user property).
- effects[]: {"file": "effects/<name>/effect.json" or "effects/workshop/<id>/<name>/effect.json", "visible",
  "passes": [{"constantshadervalues", "combos", "textures": [path | null]}]}; painted masks are "masks/<x>".
- project.json (next to scene.pkg) holds the user properties in general.properties.
"""
from __future__ import annotations

import html
import json
import re
import statistics
from collections import Counter
from pathlib import Path

from . import pkg, texdecode

MARKS = ("script", "animation", "user")
GENERAL_KEYS = ("clearcolor", "clearenabled", "bloom", "bloomstrength", "bloomthreshold", "hdr", "bloomhdrstrength",
                "bloomhdrthreshold", "cameraparallax", "cameraparallaxamount", "cameraparallaxdelay",
                "cameraparallaxmouseinfluence", "camerashake", "camerashakeamplitude", "camerashakespeed",
                "camerashakeroughness", "camerafade", "zoom")
# Plain-language role of common stock effects, used only in the generated recipe text.
EFFECT_ROLE = {"waterwaves": "wave warp", "waterripple": "ripple refraction", "waterflow": "painted flow warp",
               "foliagesway": "sway", "shake": "wobble", "pulse": "pulsing brightness", "scroll": "texture scroll",
               "iris": "eye movement", "opacity": "masked opacity", "godrays": "light rays", "clouds": "moving clouds",
               "lightshafts": "light shafts", "blur": "blur", "blurradial": "radial blur", "filmgrain": "film grain",
               "vhs": "VHS distortion", "shimmer": "shimmer", "colorkey": "colour key", "tint": "tint",
               "spin": "spin", "depthparallax": "depth parallax"}
# (label, regex); a regex with a group reports the matched names instead of the label.
SCRIPT_USES = (
    ("engine.registerAudioBuffers", r"registerAudioBuffers"), ("thisLayer", r"\bthisLayer\b"),
    ("thisScene", r"\bthisScene\b"), ("thisObject", r"\bthisObject\b"), ("shared", r"\bshared\s*\."),
    ("engine.timeOfDay", r"engine\.timeOfDay"), ("engine.userProperties", r"engine\.userProperties"),
    ("engine.runtime", r"engine\.runtime"), ("engine.frametime", r"engine\.frametime"),
    ("engine.canvasSize", r"engine\.canvasSize"), ("engine.screenResolution", r"engine\.screenResolution"),
    (None, r"\b(input\.cursor\w*)"), (None, r"export\s+function\s+(cursor\w+|media\w+|applyUserProperties|init)\b"),
    ("createScriptProperties", r"createScriptProperties"), ("getLayer", r"\bgetLayer\s*\("),
    ("Date", r"\bnew\s+Date\b"), ("Math.random", r"Math\.random"), ("localStorage", r"\blocalStorage\b"),
    (None, r"\b(WEMath|WEVector|WEColor)\b"))


# ------------------------------------------------------------------------------------------------------------ helpers

def _unwrap(v) -> tuple[object, list[str]]:
    """A possibly wrapped value -> (plain value, markers among script/animation/user)."""
    if isinstance(v, dict) and "value" in v and any(m in v for m in MARKS):
        return v["value"], [m for m in MARKS if m in v]
    return v, []


def _user_key(v) -> str | None:
    u = v.get("user") if isinstance(v, dict) else None
    return u.get("name") if isinstance(u, dict) else u


def _round(x: float):
    x = round(x, 4)
    return int(x) if x.is_integer() and abs(x) < 1e15 else x


def _num(v):
    """Vector strings "1.0 2.5" -> [1, 2.5]; floats rounded to 4 places (integral ones as int); others unchanged."""
    if isinstance(v, str):
        try:
            nums = [_round(float(p)) for p in v.split()]
        except (ValueError, OverflowError):
            return v
        return nums if len(nums) != 1 else nums[0]
    if isinstance(v, float) and v == v and abs(v) != float("inf"):
        return _round(v)
    return v


def _plural(n: int, word: str) -> str:
    return f"{n} {word}" + ("" if n == 1 else "s")


def _first_num(v) -> float | None:
    v, _ = _unwrap(v)
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str) and v.split():
        try:
            return float(v.split()[0])
        except ValueError:
            return None
    return None


def _load_json(path: Path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def _effect_name(file: str) -> str:
    """'effects/waterwaves/effect.json' -> 'waterwaves'; workshop effects keep 'workshop/<id>/<name>'."""
    s = file.replace("\\", "/")
    s = s[len("effects/"):] if s.startswith("effects/") else s
    for tail in ("/effect.json", ".json"):
        if s.endswith(tail):
            s = s[:-len(tail)]
    return s


def _stem(path: str) -> str:
    return path.replace("\\", "/").rsplit("/", 1)[-1].rsplit(".", 1)[0]


def _plain_text(s, limit: int = 80) -> str:
    s = html.unescape(re.sub(r"<[^>]+>", " ", str(s)))
    s = " ".join(s.split())
    return s if len(s) <= limit else s[:limit - 3] + "..."


def _headline(src: str) -> str:
    """First informative comment line or the first export line of a SceneScript (JSDoc @tags and the editor's
    "Please note: Do not remove this line..." header are boilerplate)."""
    for line in src.splitlines():
        s = line.strip()
        if s.startswith(("//", "/*", "*")):
            t = s.lstrip("/*").strip().rstrip("*/").strip()
            if t and not t.startswith(("@", "Please note: Do not remove this line")):
                return t[:120]
        elif s.startswith("export"):
            return s[:120]
    return ""


def _script_entry(layer: str, prop: str, src: str) -> dict:
    uses: list[str] = []
    for label, rx in SCRIPT_USES:
        for m in re.finditer(rx, src):
            name = m.group(1) if m.groups() else label
            if name not in uses:
                uses.append(name)
            if label:
                break
    return {"layer": layer, "property": prop, "lines": src.count("\n") + 1, "first_line_comment_or_export":
            _headline(src), "uses": uses, "_key": (prop, src)}


# ------------------------------------------------------------------------------------------------------- summarize

def _kind(o: dict) -> str:
    if o.get("particle"):
        return "particle"
    if o.get("light") is not None:
        return "light"
    if o.get("sound"):
        return "sound"
    if o.get("text") is not None:
        return "text"
    if o.get("model"):
        return "model"
    img = o.get("image")
    if isinstance(img, str) and img:
        base = _stem(img)
        for prefix, kind in (("solidlayer", "solid"), ("composelayer", "compose"), ("fullscreenlayer", "fullscreen")):
            if base.startswith(prefix):
                return kind
        return "image"
    return "group"


def _effect(e: dict, layer: str, scripts: list, tally: Counter) -> dict:
    name = _effect_name(str(e.get("file", "")))
    vis, vmarks = _unwrap(e.get("visible", True))
    values, combos, driven, masks, textures = {}, {}, {}, [], []
    for p in e.get("passes") or []:
        for k, v in (p.get("constantshadervalues") or {}).items():
            plain, marks = _unwrap(v)
            values[k] = _num(plain)
            if marks:
                user = _user_key(v)
                driven[k] = "+".join(m if m != "user" or not user else f"user:{user}" for m in marks)
                if "script" in marks:
                    scripts.append(_script_entry(layer, f"{name}.{k}", str(v["script"])))
                tally.update(marks)
        combos.update(p.get("combos") or {})
        for t in p.get("textures") or []:
            if isinstance(t, str) and t:
                bucket = masks if t.startswith("masks/") else textures
                if t not in bucket:
                    bucket.append(t)
    r = {"effect": name, "visible": vis, "values": values}
    if name.startswith("workshop/") and e.get("name"):
        r["label"] = e["name"]
    if vmarks:
        driven["visible"] = "+".join(vmarks)
        tally.update(vmarks)
    for key, val in (("driven", driven), ("combos", combos), ("masks", masks), ("textures", textures)):
        if val:
            r[key] = val
    return r


def summarize(root: Path, project_json: Path | None = None) -> dict:
    """Summary of an unpacked scene folder (needs scene.json). project.json is read from `project_json`, or from
    root or its parent when present."""
    root = Path(root)
    scene = _load_json(root / "scene.json")
    if project_json is None:
        project_json = next((p for p in (root / "project.json", root.parent / "project.json") if p.is_file()), None)
    project = _load_json(project_json) if project_json and Path(project_json).is_file() else None

    g = scene.get("general") or {}
    general: dict = {}
    ortho = g.get("orthogonalprojection")
    if isinstance(ortho, dict) and ortho.get("width"):
        general.update(canvas=[ortho.get("width"), ortho.get("height")], projection="orthographic")
    else:
        general.update(canvas=None, projection="perspective")
    gdriven = {}
    tally: Counter = Counter()  # wrapper markers (script/animation/user) over the whole scene
    for k in GENERAL_KEYS:
        if k in g:
            plain, marks = _unwrap(g[k])
            general[k] = _num(plain)
            tally.update(marks)
            if marks:
                user = _user_key(g[k])
                gdriven[k] = "+".join(m if m != "user" or not user else f"user:{user}" for m in marks)
    if gdriven:
        general["driven"] = gdriven

    objects = scene.get("objects") or []
    models: dict[str, dict] = {}
    layers, scripts = [], []
    kinds, effects, particles = Counter(), Counter(), Counter()
    mask_uses, mask_files, effect_uses, puppets, puppet_anims = 0, set(), 0, 0, 0
    for o in objects:
        kind = _kind(o)
        name = str(_unwrap(o.get("name", ""))[0])
        kinds[kind] += 1
        layer: dict = {"name": name, "id": o.get("id"), "kind": kind}
        if kind == "particle":
            layer["source"] = o["particle"]
            particles[o["particle"]] += 1
        elif kind == "sound":
            snd = o["sound"] if isinstance(o["sound"], list) else [o["sound"]]
            layer["source"] = snd[0] if len(snd) == 1 else snd
        elif kind == "model":
            layer["source"] = o["model"]
        elif kind == "text":
            layer["text"] = _plain_text(_unwrap(o["text"])[0], 60)
        elif kind in ("image", "solid", "compose", "fullscreen"):
            layer["source"] = o["image"]
            if kind == "image":
                if o["image"] not in models:
                    mp = root / o["image"]
                    try:
                        models[o["image"]] = _load_json(mp) if mp.is_file() else {}
                    except (ValueError, OSError):
                        models[o["image"]] = {}
                model = models[o["image"]]
                mat = model.get("material")
                if isinstance(mat, str) and (root / mat).is_file():
                    try:
                        tex = _load_json(root / mat)["passes"][0]["textures"][0]
                        if tex:
                            layer["texture"] = tex
                    except (ValueError, OSError, KeyError, IndexError, TypeError):
                        pass
                if model.get("puppet"):
                    layer["puppet"] = True
                    puppets += 1
        for key, out in (("size", "size"), ("origin", "origin"), ("scale", "scale"), ("parallaxDepth", "parallax_depth"),
                         ("alpha", "alpha")):
            if key in o:
                layer[out] = _num(_unwrap(o[key])[0])
        rot = _num(_unwrap(o.get("angles", ""))[0])
        if isinstance(rot, list) and len(rot) == 3 and any(rot):
            # scene.json stores radians; report degrees, the unit `set-layer --angle` takes
            import math
            layer["angles_deg"] = [round(math.degrees(a), 2) for a in rot]
        layer["visible"] = _unwrap(o.get("visible", True))[0]
        anims = o.get("animationlayers")
        if isinstance(anims, list) and anims:
            layer["puppet_animations"] = len(anims)
            puppet_anims += len(anims)
        blend = o.get("colorBlendMode", o.get("blendmode"))
        if blend not in (None, 0):
            layer["blend"] = _unwrap(blend)[0]
        if o.get("parent") is not None:
            layer["parent"] = o["parent"]
        fx = []
        for e in o.get("effects") or []:
            ef = _effect(e, name, scripts, tally)
            fx.append(ef)
            effects[ef["effect"]] += 1
            effect_uses += 1
            if ef.get("masks"):
                mask_uses += 1
                mask_files.update(ef["masks"])
        if fx:
            layer["effects"] = fx
        io = o.get("instanceoverride")
        if isinstance(io, dict):
            ov = {k: _num(_unwrap(v)[0]) for k, v in io.items() if k != "id"}
            if ov:
                layer["overrides"] = ov
        scripted, animated, user_bound = [], [], []
        for k, v in o.items():
            if k == "animationlayers":
                continue
            _, marks = _unwrap(v)
            if "script" in marks:
                scripted.append(k)
                scripts.append(_script_entry(name, k, str(v["script"])))
            if "animation" in marks:
                animated.append(k)
            if "user" in marks:
                user_bound.append(k)
            tally.update(marks)
        if isinstance(io, dict):
            for k, v in io.items():
                _, marks = _unwrap(v)
                if "script" in marks:
                    scripted.append(f"overrides.{k}")
                    scripts.append(_script_entry(name, f"overrides.{k}", str(v["script"])))
                if "user" in marks:
                    user_bound.append(f"overrides.{k}")
                tally.update(marks)
        for key, val in (("scripted", scripted), ("animated", animated), ("user_bound", user_bound)):
            if val:
                layer[key] = val
        layers.append(layer)

    props = []
    if project:
        raw = (project.get("general") or {}).get("properties") or {}
        items = sorted(raw.items(), key=lambda kv: (kv[1].get("order", 1 << 30) if isinstance(kv[1], dict) else 0,
                                                    kv[0]))
        for key, p in items:
            if not isinstance(p, dict):
                continue
            entry = {"key": key, "type": p.get("type") or "label", "text": _plain_text(p.get("text", ""))}
            for f in ("value", "min", "max"):
                if f in p:
                    v = p[f]
                    entry[f] = _num(v) if p.get("type") == "color" or not isinstance(v, str) else _plain_text(v, 60)
            if isinstance(p.get("options"), list):
                entry["options"] = len(p["options"])
            props.append(entry)
    textures = []
    for t in sorted(root.rglob("*.tex")):
        h = texdecode.header_file(t)
        fmt = {"embedded": h.get("free_image"), "video": "mp4"}.get(h["kind"], h.get("format"))
        row = {"path": t.relative_to(root).as_posix(), "kind": h["kind"], "format": fmt, "size": h.get("image"),
               "bytes": h["bytes"]}
        if "sprite" in h:
            row["sprite_frames"] = h["sprite"].get("frames")
        if "error" in h:
            row["error"] = h["error"]
        textures.append(row)

    # The same script pasted on many layers is listed once with a count.
    merged: dict = {}
    for sc in scripts:
        key = sc.pop("_key")
        if key in merged:
            merged[key]["count"] = merged[key].get("count", 1) + 1
        else:
            merged[key] = sc
    counts = {"layers": dict(kinds.most_common()), "effects": dict(effects.most_common()),
              "particles": dict(particles.most_common()), "scripts": len(scripts),
              "script_targets": dict(Counter(sc["property"].rsplit(".", 1)[-1] for sc in scripts).most_common(8)),
              "script_uses": dict(Counter(u for sc in scripts for u in sc["uses"]).most_common(8)),
              "timeline_animations": tally["animation"], "user_bound": tally["user"], "puppets": puppets,
              "puppet_animations": puppet_anims, "effect_uses": effect_uses, "masked_effect_uses": mask_uses,
              "masks": len(mask_files), "user_properties": len(props),
              "user_property_types": dict(Counter(p["type"] for p in props).most_common()),
              "textures": dict(Counter(t["kind"] for t in textures).most_common())}
    summary = {"root": str(root), "title": (project or {}).get("title"), "general": general, "layers": layers,
               "counts": counts, "textures": textures, "scripts": list(merged.values()),
               "user_properties": props[:40], "user_properties_total": len(props)}
    summary["recipe"] = _recipe(summary)
    return summary


def _recipe(s: dict) -> list[str]:
    """3-8 deterministic sentences describing how the scene is built, from the summary's numbers."""
    g, c, layers = s["general"], s["counts"], s["layers"]
    out = []
    canvas = f"Canvas {g['canvas'][0]}x{g['canvas'][1]}" if g.get("canvas") else "Perspective camera (no fixed canvas)"
    kinds = ", ".join(f"{n} {k}" for k, n in c["layers"].items())
    out.append(f"{canvas}; {_plural(len(layers), 'layer')} in draw order ({kinds or 'none'}).")
    images = [la for la in layers if la["kind"] == "image"]
    if images:
        with_fx = sum(1 for la in images if la.get("effects"))
        t = f"{_plural(len(images), 'image layer')} ({with_fx} with effects)"
        if c["puppets"]:
            t += f"; {c['puppets']} puppet-warped (bone-rigged mesh"
            t += f", {_plural(c['puppet_animations'], 'puppet animation layer')})" if c["puppet_animations"] else ")"
        out.append(t + ".")
    if c["effects"]:
        stock = [(k, n) for k, n in c["effects"].items() if not k.startswith("workshop/")]
        shop = sum(n for k, n in c["effects"].items() if k.startswith("workshop/"))
        parts = [f"{n} {k}" + (f" ({EFFECT_ROLE[k]})" if k in EFFECT_ROLE else "") for k, n in stock[:8]]
        if shop:
            parts.append(_plural(shop, "custom Workshop effect"))
        t = "Effects: " + ", ".join(parts)
        t += f"; {c['masked_effect_uses']} of {c['effect_uses']} effect uses are limited by a painted mask."
        out.append(t)
    if c["particles"]:
        stems: Counter = Counter()
        for path, n in c["particles"].items():
            stems[_stem(path)] += n
        out.append(f"{_plural(sum(stems.values()), 'particle system')} ("
                   + ", ".join(f"{k} x{n}" for k, n in stems.most_common(6)) + (", ..." if len(stems) > 6 else "")
                   + ").")
    drivers = []
    if c["scripts"]:
        t = f"{_plural(c['scripts'], 'SceneScript-driven value')} ("
        t += ", ".join(f"{k} x{n}" for k, n in list(c["script_targets"].items())[:4]) + ")"
        if c["script_uses"]:
            t += " using " + ", ".join(list(c["script_uses"])[:5])
        drivers.append(t)
    if c["timeline_animations"]:
        drivers.append(_plural(c["timeline_animations"], "timeline-animated value"))
    if drivers:
        out.append("; ".join(drivers) + ".")
    if s["user_properties_total"]:
        types = ", ".join(f"{n} {k}" for k, n in list(c["user_property_types"].items())[:4])
        n = s["user_properties_total"]
        out.append(f"{n} user propert{'y' if n == 1 else 'ies'} ({types}); "
                   f"{c['user_bound']} bound to layer, effect or scene values.")

    def onoff(k: str) -> str:
        return "on" if g.get(k) else "off"
    t = f"Bloom {onoff('bloom')}"
    if g.get("bloom") and g.get("bloomstrength") is not None:
        t += f" (strength {g['bloomstrength']}, threshold {g.get('bloomthreshold')})"
    t += f", HDR {onoff('hdr')}; camera parallax {onoff('cameraparallax')}"
    if g.get("cameraparallax") and g.get("cameraparallaxamount") is not None:
        t += f" (amount {g['cameraparallaxamount']})"
    t += f", camera shake {onoff('camerashake')}"
    if g.get("clearcolor") is not None:
        t += f"; clear colour {g['clearcolor']}"
    out.append(t + ".")
    extra = []
    vids = c["textures"].get("video", 0)
    if vids:
        extra.append(_plural(vids, "video texture") + " (mp4 inside .tex)")
    for k, label in (("sound", "sound layer"), ("text", "text layer"), ("model", "3D model")):
        if c["layers"].get(k):
            extra.append(_plural(c["layers"][k], label))
    if extra and len(out) < 8:
        out.append("Also: " + ", ".join(extra) + ".")
    return out[:8]


# ---------------------------------------------------------------------------------------------------- effect_stats

def effect_stats(roots: list[Path]) -> dict:
    """Per stock effect across scenes: uses, share of uses that bind a masks/ texture, and {n, min, median, max} of
    every numeric constantshadervalue. Vector values contribute their first component only. Workshop effects are
    skipped (their values have no shared meaning)."""
    uses: Counter = Counter()
    masked: Counter = Counter()
    values: dict[str, dict[str, list[float]]] = {}
    scenes = 0
    for root in roots:
        try:
            scene = _load_json(Path(root) / "scene.json")
        except (OSError, ValueError):
            continue
        scenes += 1
        for o in scene.get("objects") or []:
            for e in o.get("effects") or []:
                name = _effect_name(str(e.get("file", "")))
                if name.startswith("workshop/"):
                    continue
                uses[name] += 1
                passes = e.get("passes") or []
                if any(isinstance(t, str) and t.startswith("masks/") for p in passes for t in p.get("textures") or []):
                    masked[name] += 1
                for p in passes:
                    for k, v in (p.get("constantshadervalues") or {}).items():
                        x = _first_num(v)
                        if x is not None:
                            values.setdefault(name, {}).setdefault(k, []).append(x)
    effects = {}
    for name, n in uses.most_common():
        vals = {k: {"n": len(xs), "min": round(min(xs), 4), "median": round(statistics.median(xs), 4),
                    "max": round(max(xs), 4)} for k, xs in sorted(values.get(name, {}).items())}
        effects[name] = {"uses": n, "mask_share": round(masked[name] / n, 3), "values": vals}
    return {"scenes": scenes, "note": "vector values: first component only", "effects": effects}


# ----------------------------------------------------------------------------------------------------------- study

def study(source: Path, out_dir: Path, textures: bool = False) -> dict:
    """`source` = a scene.pkg, a folder holding scene.pkg, or an unpacked folder with scene.json. Unpacks into
    out_dir when needed, summarises, and with textures=True decodes every .tex to out_dir/_decoded/<relative path>
    (.png / embedded extension / .mp4). Per-texture failures are recorded, never raised."""
    source, out_dir = Path(source), Path(out_dir)
    project_json = None
    unpack_info = None
    if source.is_file() and source.suffix.lower() == ".pkg":
        pkg_path = source
    elif source.is_dir() and (source / "scene.json").is_file():
        pkg_path = None
    elif source.is_dir() and (source / "scene.pkg").is_file():
        pkg_path = source / "scene.pkg"
    else:
        raise FileNotFoundError(f"{source}: not a scene.pkg, a folder with scene.pkg, or a folder with scene.json")
    if pkg_path is not None:
        unpack_info = pkg.unpack(pkg_path, out_dir)
        root = out_dir
        pj = pkg_path.parent / "project.json"
        project_json = pj if pj.is_file() else None
    else:
        root = source
    result = {"source": str(source), "unpacked_to": str(root), "summary": summarize(root, project_json),
              "textures_decoded": []}
    if unpack_info:
        result["unpack"] = {k: unpack_info[k] for k in ("version", "files", "bytes", "skipped")}
    if textures:
        dec_root = out_dir / "_decoded"
        for t in sorted(root.rglob("*.tex")):
            rel = t.relative_to(root)
            if rel.parts and rel.parts[0] == "_decoded":
                continue
            r = texdecode.decode(t, dec_root / rel.with_suffix(""))
            r["path"] = rel.as_posix()
            result["textures_decoded"].append(r)
        result["textures_decoded_counts"] = dict(Counter(r["kind"] for r in result["textures_decoded"]).most_common())
    return result
