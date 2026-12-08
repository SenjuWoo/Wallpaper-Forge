"""Write Wallpaper Engine scene projects: project.json, scene.json, project-local effects, user properties.

File shapes match what the WE 2.8 editor writes (checked against installed assets and Workshop scenes):
- user property binding in scene.json: {"user": "<property>", "value": <default>}
- constantshadervalues keys are the `material` names from the shader annotations
- project-local effect: effects/<name>/effect.json + materials/effects/<name>.json + shaders/effects/<name>.frag/.vert
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from . import shader

EFFECT_VERT = """uniform mat4 g_ModelViewProjectionMatrix;

attribute vec3 a_Position;
attribute vec2 a_TexCoord;

varying vec4 v_TexCoord;

void main() {
\tgl_Position = mul(vec4(a_Position, 1.0), g_ModelViewProjectionMatrix);
\tv_TexCoord = a_TexCoord.xyxy;
}
"""

SOLID_MODEL = "models/util/solidlayer.json"
NAME_RE = re.compile(r"^[a-z][a-z0-9_]*$")
# Files that belong to the forge workflow, not the wallpaper; package and WE never need them.
NON_RUNTIME = {"STATE.md", "PLAN.md", "DECISIONS.md", "CHANGELOG.txt", "CHANGELOG.md", "VALIDATION.md", "CURRENT.txt",
               "VERSION", "WORKSPACE_OWNERSHIP.md", "README.md", "AGENTS.md", "wpforge.json"}
NON_RUNTIME_DIRS = {".wpforge", ".git", "dist"}


FORGE_FILE = "wpforge.json"     # per-project forge settings: {"profile": "oled" | "scene", "exclude": ["art/", "*.psd"]}
PROFILES = ("oled", "scene")


def forge_config(project: Path) -> dict:
    f = project / FORGE_FILE
    try:
        return json.loads(f.read_text(encoding="utf-8-sig")) if f.is_file() else {}
    except ValueError:
        return {}


def set_forge_config(project: Path, **values) -> dict:
    cfg = forge_config(project)
    cfg.update({k: v for k, v in values.items() if v is not None})
    write_json(project / FORGE_FILE, cfg)
    return cfg


def profile(project: Path, override: str | None = None) -> str:
    """Which gate applies. `oled` (true black, low brightness, burn-in) is the default and what every project made before
    profiles existed gets; `scene` is for lit pictures, where the question is whether it is alive, not whether it is black."""
    p = override or forge_config(project).get("profile") or "oled"
    return p if p in PROFILES else "oled"


def vec(v) -> str:
    if isinstance(v, (int, float)):
        return f"{float(v):.5f}"
    if isinstance(v, str):
        return v
    return " ".join(f"{float(x):.5f}" for x in v)


def read_json(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8-sig"))


def replace(src: Path, dst: Path, tries: int = 8) -> None:
    """Atomic rename that survives Windows briefly holding a file: a virus scanner reading a file it just saw appear,
    or Wallpaper Engine reading scene.json, makes the rename fail with a sharing error for a few milliseconds.
    Retries with growing pauses (about 2.5 s in all), then raises the last error."""
    import time
    for i in range(tries):
        try:
            Path(src).replace(dst)
            return
        except PermissionError:
            if i == tries - 1:
                raise
            time.sleep(0.02 * 2 ** i)


def write_json(p: Path, data: dict) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent="\t", ensure_ascii=False) + "\n", encoding="utf-8")
    replace(tmp, p)


def write_text(p: Path, text: str) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8", newline="\n")
    replace(tmp, p)


def base_scene(width: int, height: int, clear: str = "0 0 0") -> dict:
    return {
        "camera": {"center": "0.00000 0.00000 -1.00000", "eye": "0.00000 0.00000 0.00000", "up": "0.00000 1.00000 0.00000"},
        "general": {
            "ambientcolor": "0.30000 0.30000 0.30000",
            "bloom": False,
            "camerafade": True,
            "cameraparallax": False,
            "cameraparallaxamount": 0.5,
            "cameraparallaxdelay": 0.1,
            "cameraparallaxmouseinfluence": 0.5,
            "camerapreview": True,
            "camerashake": False,
            "clearcolor": clear,
            "clearenabled": True,
            "farz": 10000.0,
            "fov": 50.0,
            "hdr": False,
            "nearz": 0.01,
            "orthogonalprojection": {"height": height, "width": width},
            "skylightcolor": "0.30000 0.30000 0.30000",
            "zoom": 1.0,
        },
        "objects": [],
        "version": 5,
    }


def base_project(title: str, description: str = "", tags: list[str] | None = None) -> dict:
    pj = {
        "file": "scene.json",
        "general": {"properties": {"schemecolor": {"order": 0, "text": "ui_browse_properties_scheme_color", "type": "color", "value": "0 0 0"}}},
        "title": title,
        "type": "scene",
        "version": 0,
    }
    if description:
        pj["description"] = description
    if tags:
        pj["tags"] = tags
    return pj


def backup(project: Path) -> Path | None:
    """Copy project.json/scene.json (and effect sources) to .wpforge/backup-<ts>/ before an overwrite."""
    files = [f for f in ("project.json", "scene.json") if (project / f).is_file()]
    if not files:
        return None
    import datetime
    import shutil
    dst = project / ".wpforge" / ("backup-" + datetime.datetime.now().strftime("%Y%m%d-%H%M%S"))
    dst.mkdir(parents=True, exist_ok=True)
    for f in files:
        shutil.copy2(project / f, dst / f)
    for sub in ("effects", "materials", "shaders/effects"):
        if (project / sub).is_dir():
            shutil.copytree(project / sub, dst / sub, dirs_exist_ok=True)
    prune(project / ".wpforge", keep=2, pattern="backup-[0-9]*")      # this backup and the one before it
    return dst


KEEP_CAPTURES = 5     # capture folders kept per project (each holds full-size PNG frames)
_VERSION = re.compile(r"(\d+)\.(\d+)\.(\d+)")


def version_key(p: Path) -> tuple | None:
    """Sort key of a release snapshot folder named x.y.z; None for anything else (left alone by prune)."""
    m = _VERSION.fullmatch(p.name)
    return tuple(int(x) for x in m.groups()) if m else None


def zip_version_key(p: Path) -> tuple | None:
    """Sort key of a package named <project>-x.y.z.zip."""
    m = re.search(r"-(\d+)\.(\d+)\.(\d+)\.zip$", p.name)
    return tuple(int(x) for x in m.groups()) if m else None


def prune(folder: Path, keep: int, pattern: str = "*", key=None, always: Path | None = None) -> list[str]:
    """Keep the newest `keep` entries of a forge-owned folder and delete the rest; returns what was removed.

    Order is `key(path)` when given (entries it returns None for are never touched), else modification time. Only
    folders inside a project's `.wpforge` are ever pruned: that is the forge's own cache, never the wallpaper or
    anything Git tracks. `always` names one entry that stays whatever its rank.
    """
    import shutil
    if ".wpforge" not in folder.parts or not folder.is_dir():
        return []
    items = []
    for q in folder.glob(pattern):
        k = key(q) if key else (q.stat().st_mtime, q.name)
        if k is not None and q != always:
            items.append((k, q))
    items.sort(reverse=True)
    removed = []
    for _, q in items[keep - 1 if always is not None and always.exists() else keep:]:
        try:
            shutil.rmtree(q) if q.is_dir() else q.unlink()
            removed.append(q.relative_to(folder.parent).as_posix())
        except OSError:
            pass                                  # in use (an open frame): the next run takes it
    return removed


def next_id(scene: dict) -> int:
    ids = [0]
    for o in scene.get("objects", []):
        ids.append(int(o.get("id", 0)))
        for e in o.get("effects", []) or []:
            ids.append(int(e.get("id", 0)))
            for p in e.get("passes", []) or []:
                ids.append(int(p.get("id", 0)))
    return max(ids) + 1


def write_effect(project: Path, name: str, frag: str, title: str | None = None) -> dict:
    """Project-local effect files. Returns the parsed material keys."""
    if not NAME_RE.match(name):
        raise ValueError(f"effect name '{name}': lower-case letters, digits and _ only")
    files = {"frag": f"shaders/effects/{name}.frag", "vert": f"shaders/effects/{name}.vert", "mat": f"materials/effects/{name}.json"}
    write_text(project / files["frag"], frag)
    write_text(project / files["vert"], EFFECT_VERT)
    write_json(project / files["mat"], {"passes": [{"blending": "normal", "cullmode": "nocull", "depthtest": "disabled",
                                                    "depthwrite": "disabled", "shader": f"effects/{name}"}]})
    write_json(project / "effects" / name / "effect.json", {
        "dependencies": [files["mat"], files["frag"], files["vert"]],
        "editable": True,
        "group": "localeffects",
        "name": title or name.replace("_", " ").title(),
        "passes": [{"material": files["mat"]}],
        "replacementkey": name,
        "version": 1,
    })
    return shader.material_keys(frag)


def add_property(pj: dict, key: str, spec: dict) -> None:
    props = pj.setdefault("general", {}).setdefault("properties", {})
    n = len([k for k in props if k != "schemecolor"])
    ptype = spec.get("type", "slider")
    d = {"index": n, "order": 100 + n, "text": spec.get("label", key), "type": ptype}
    if ptype == "slider":
        d.update(min=spec.get("min", 0), max=spec.get("max", 1), step=spec.get("step", 0.01), value=spec["value"])
        d["fraction"] = float(d["step"]) < 1
    elif ptype == "color":
        d["value"] = vec(spec["value"]) if not isinstance(spec["value"], str) else spec["value"]
    elif ptype == "bool":
        d["value"] = bool(spec["value"])
    elif ptype == "combo":
        d["options"] = spec["options"]
        d["value"] = spec["value"]
    else:
        d["value"] = spec.get("value", "")
    props[key] = d


def add_procedural_layer(project: Path, effect: str, values: dict, name: str = "procedural", bindings: dict | None = None) -> dict:
    """Full-canvas black solid layer carrying one project-local effect. `bindings` maps material key -> user property."""
    sp = project / "scene.json"
    scene = read_json(sp)
    ortho = scene["general"]["orthogonalprojection"]
    w, h = int(ortho["width"]), int(ortho["height"])
    oid = next_id(scene)
    csv = {}
    for k, v in values.items():
        csv[k] = {"user": bindings[k], "value": v} if bindings and k in bindings else v
    obj = {
        "castshadow": False,
        "color": "0.00000 0.00000 0.00000",
        "effects": [{"file": f"effects/{effect}/effect.json", "id": oid + 1, "name": "", "passes": [{"constantshadervalues": csv, "id": oid + 2}], "visible": True}],
        "id": oid,
        "image": SOLID_MODEL,
        "name": name,
        "origin": vec([w / 2, h / 2, 0]),
        "size": vec([w, h]),
        "visible": True,
    }
    scene["objects"].append(obj)
    write_json(sp, scene)
    return obj


def runtime_files(project: Path, exclude: list[str] | None = None) -> list[Path]:
    """Files Wallpaper Engine needs at runtime (what `package` ships). `exclude` adds glob patterns on the path relative
    to the project ("art/" = that folder, "*.psd", "source/*.png"); wpforge.json "exclude" always applies."""
    import fnmatch
    pats = list(forge_config(project).get("exclude") or []) + list(exclude or [])
    out = []
    for p in sorted(project.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(project)
        rp = rel.as_posix()
        if any((rp + "/").startswith(pt) if pt.endswith("/") else fnmatch.fnmatch(rp, pt) or fnmatch.fnmatch(rel.name, pt) for pt in pats):
            continue
        if any(part in NON_RUNTIME_DIRS for part in rel.parts) or rel.name in NON_RUNTIME or p.suffix.lower() in (".tmp", ".bak", ".zip"):
            continue
        if rel.parts[0] == "shaders" and len(rel.parts) > 1 and rel.parts[1].lower().startswith("blobs"):
            continue  # WE's compiled shader cache: rebuilt on load
        out.append(p)
    return out
