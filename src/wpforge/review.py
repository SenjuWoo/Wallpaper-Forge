"""Judge a scene against what strong scenes are made of, and say what to do next.

`validate` asks "will it load", `capture` asks "did it render and move". `review` asks the question a viewer asks: is this
a picture with a filter on it, or a place that is alive? It reads the scene (never the engine) plus the latest capture and
returns a level and a to-do list, worst gap first:

  broken     does not validate, or the last capture failed
  draft      a still picture: nothing moves yet
  alive      some regions move and the render is proven
  showpiece  several separate motions, air (particles), light, depth or interaction, proven by a capture

The checks are evidence of craft, not a recipe: a scene can skip one on purpose (a calm room has little motion). Each
check says why it matters so the choice is informed.
"""
from __future__ import annotations

import json
from pathlib import Path

from . import assets as A
from . import project as P
from . import tex
from . import scene as S
from . import validate as V

# what an effect does to the picture, by stock effect name
WARP = {"waterwaves", "foliagesway", "shake", "waterripple", "waterflow", "cloudmotion", "iris", "skew", "twirl", "scroll",
        "swing", "spin", "perspective", "fisheye", "refraction", "depthparallax", "transform", "advancedfluidsimulation"}
LIGHT = {"pulse", "godrays", "lightshafts", "shine", "glitter", "shimmer", "reflection", "waterCaustics", "watercaustics",
         "localcontrast", "edgedetection", "fire", "nitro", "lightning"}
WHOLE_OK = {"filmgrain", "godrays", "depthparallax", "vhs", "chromaticaberration", "colorkey", "tint", "blend", "opacity",
            "blur", "blurprecise", "motionblur", "scroll", "cloudmotion", "clouds", "nitro", "x_ray", "xray"}
VRAM_BUDGET_MB = 300          # the official performance guide's working limit for texture memory


def _effect_name(file: str) -> str:
    parts = file.replace("\\", "/").split("/")
    return parts[-2] if len(parts) >= 2 else file


def _has_mask(e: dict) -> bool:
    return any(t and str(t).startswith("masks/") for ps in e.get("passes", []) or [] for t in ps.get("textures") or [])


def _scripts(o, n: int = 0) -> int:
    if isinstance(o, dict):
        return sum(_scripts(v) for v in o.values()) + (1 if isinstance(o.get("script"), str) else 0)
    if isinstance(o, list):
        return sum(_scripts(v) for v in o)
    return 0


def _texture_mb(project: Path) -> tuple[float, list]:
    total, rows = 0, []
    for f in (project / "materials").rglob("*.tex") if (project / "materials").is_dir() else []:
        try:
            with f.open("rb") as fh:              # format and sizes sit in the first 42 bytes: skip the mip data
                i = tex.info(fh.read(128))
            w, h = (i.get("image") or i.get("texture") or [0, 0])[:2]
        except (ValueError, OSError, KeyError, IndexError, TypeError):
            continue
        per = 1 if i.get("format") in ("R8", 9) else 4
        b = w * h * per
        total += b
        rows.append((b, f.relative_to(project).as_posix(), [w, h]))
    rows.sort(reverse=True)
    return total / 1048576, [{"texture": r[1], "size": r[2], "mb": round(r[0] / 1048576, 1)} for r in rows[:5]]


def _load(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None
    except ValueError:
        return None


def _mask_gray(project: Path, ref: str) -> tuple[int, int, bytes] | None:
    """A mask as gray bytes: the PNG `wpforge mask` keeps beside the project, else the R8 texture itself."""
    stem = ref.split("/")[-1]
    png = project / ".wpforge" / "masks" / f"{stem}.png"
    if not png.is_file() and stem.endswith("_flow"):          # a flow map add-effect made from an ordinary mask
        png = png.with_name(f"{stem[:-5]}.png")
    try:
        if png.is_file():
            w, h, rgba = tex.read_png(png)
            return w, h, rgba[0::4]
        data = (project / "materials" / f"{ref}.tex").read_bytes()
        i = tex.info(data)
        w, h = i["image"]
        if i.get("format") == 9 and len(data) >= w * h:
            return w, h, data[-w * h:]
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        pass
    return None


def _tex_rgba(path: Path) -> tuple[int, int, bytes, str] | None:
    """Pixels of a project texture as RGBA (raw formats, or an embedded PNG), with its format; None when unreadable."""
    import tempfile
    from . import texdecode
    try:
        fmt = texdecode.header_file(path).get("format") or ""
        with tempfile.TemporaryDirectory(prefix="wpforge-review-") as d:
            r = texdecode.decode(path, Path(d) / "t")
            out = Path(r.get("out") or "")
            if r.get("kind") == "unknown" or out.suffix.lower() != ".png":
                return None
            w, h, rgba = tex.read_png(out)
        return w, h, rgba, str(fmt)
    except (OSError, ValueError, KeyError, TypeError):
        return None


LIT = bytes(13) + b"\x01" * 243                # a channel value above 5% of full scale counts as painted


def mask_channels(project: Path, e: dict) -> list[dict]:
    """The painted regions of a (project-local) effect's mask textures: one per texture slot after the picture, and per
    RGBA channel when the channels differ (a multi-region mask packs one region per channel). A channel counts when its
    background (most common value) is black and more than 1% of it is painted: a normal map (neutral 128 / 255) or an
    opaque alpha is a texture, not a region."""
    out = []
    for ps in e.get("passes", []) or []:
        for slot, ref in enumerate(ps.get("textures") or []):
            if slot == 0 or not ref:
                continue
            f = project / "materials" / f"{ref}.tex"
            got = _tex_rgba(f) if f.is_file() else None
            if not got:
                continue
            w, h, rgba, fmt = got
            step = max(1, (w * h) // 65536)            # a sample of about 64k pixels per channel is plenty for a share
            chans = [rgba[c::4][::step] for c in range(4)]
            gray = fmt in ("R8", "RG88") or chans[0] == chans[1] == chans[2]
            for c, name in ((0, "R"),) if gray else ((0, "R"), (1, "G"), (2, "B"), (3, "A")):
                ch = chans[c]
                if not ch or min(ch) == max(ch) or max(range(256), key=ch.count) > 12:
                    continue
                cov = ch.translate(LIT).count(1) / len(ch)
                if cov > 0.01:
                    out.append({"mask": ref, "slot": slot, "channel": name, "coverage": round(cov, 3), "pixels": (w, h, rgba[c::4])})
    return out


def is_local(project: Path, e: dict) -> bool:
    """A project-local effect (the forge's or the author's own shader), as opposed to a stock effect copied in."""
    f = project / str(e.get("file", ""))
    try:
        return f.is_file() and A.read_json(f).get("group") == "localeffects"
    except ValueError:
        return False


def region_motion(project: Path, scene: dict, capture: dict | None) -> list[dict]:
    """For every masked effect: how much of the mask's region actually changed in the capture. A mask that sits on the
    wrong thing, or an effect too weak to see, shows up here as a number instead of a hunch. A project-local effect packs
    a region per painted channel, so it gets one row per channel (`local`: the channel may steer light, not motion)."""
    m = (capture or {}).get("metrics") or {}
    grid, size = m.get("changed_grid"), m.get("grid_size")
    if not grid or not size:
        return []
    gw, gh = size
    ortho = scene.get("general", {}).get("orthogonalprojection") or {}
    cw, ch = float(ortho.get("width") or 1920), float(ortho.get("height") or 1080)
    out = []
    for o in scene.get("objects", []):
        try:
            ox, oy = (float(v) for v in str(o["origin"].get("value") if isinstance(o.get("origin"), dict) else o.get("origin")).split()[:2])
            sx, sy = (float(v) for v in str(o["scale"].get("value") if isinstance(o.get("scale"), dict) else o.get("scale", "1 1 1")).split()[:2])
            iw, ih = (float(v) for v in str(o.get("size")).split()[:2])
        except (ValueError, TypeError, AttributeError, KeyError):
            continue
        for e in o.get("effects", []) or []:
            if is_local(project, e):
                masks = [({"mask": c["mask"], "channel": c["channel"], "local": True}, c["pixels"]) for c in mask_channels(project, e)]
            else:
                ref = next((t for ps in e.get("passes", []) or [] for t in ps.get("textures") or [] if t and str(t).startswith("masks/")), None)
                masks = [({"mask": ref}, _mask_gray(project, ref) if ref else None)]
            for row, got in masks:
                if not got:
                    continue
                mw, mh, gray = got
                wsum = moved = 0.0
                for gy in range(gh):
                    for gx in range(gw):
                        px, py = (gx + 0.5) / gw * cw, (gy + 0.5) / gh * ch       # cell centre, canvas pixels from the top-left
                        u = ((px - ox) / sx + iw / 2) / iw
                        v = ((py - (ch - oy)) / sy + ih / 2) / ih
                        if not (0 <= u < 1 and 0 <= v < 1):
                            continue
                        a = gray[int(v * mh) * mw + int(u * mw)] / 255.0
                        if a > 0.05:
                            wsum += a
                            moved += a * (1.0 if grid[gy * gw + gx] > 0.02 else 0.0)
                if wsum >= 1.0:
                    out.append({"layer": o.get("name"), "effect": _effect_name(e.get("file", "")), "id": e.get("id"), **row,
                                "moving_share": round(moved / wsum, 2), "cells": round(wsum)})
    return out


def review(project: Path, assets: Path | None = None) -> dict:
    v = V.validate(project, assets)
    checks: list[dict] = []
    todo: list[str] = []

    def check(cid: str, ok, why: str, fix: str | None = None, weight: str = "core") -> bool:
        checks.append({"id": cid, "pass": bool(ok), "weight": weight, "why": why})
        if not ok and fix:
            todo.append(fix)
        return bool(ok)

    if not v["ok"]:
        return {"level": "broken", "checks": [{"id": "validate", "pass": False, "weight": "core", "why": "the engine cannot load it"}],
                "todo": v["errors"], "validate": v}
    pj = P.read_json(project / "project.json")
    if str(pj.get("type", "")).lower() != "scene":
        return {"level": "not a scene", "checks": [], "todo": [], "note": "review reads scene wallpapers; web and video projects are judged by `capture`"}
    scene = P.read_json(project / "scene.json")
    gen = scene.get("general", {})
    ortho = gen.get("orthogonalprojection") or {}
    cw, ch = float(ortho.get("width") or 1920), float(ortho.get("height") or 1080)
    objs = scene.get("objects", [])
    q = f'"{project}"'

    images, particles, texts, sounds, procedural = [], [], [], [], []
    regions, unmasked, light, costly, effect_count = [], [], [], [], 0
    local = []                                    # (layer, effect) of project-local effects: their regions are counted below
    for o in objs:
        if o.get("particle"):
            particles.append(o)
        elif "text" in o:
            texts.append(o)
        elif o.get("sound"):
            sounds.append(o)
        elif o.get("image"):
            images.append(o)
        moved = [k for k in ("origin", "scale", "angles", "alpha") if isinstance(o.get(k), dict) and "update" in str(o[k].get("script", ""))]
        if moved and not o.get("sound"):
            regions.append({"layer": o.get("name"), "script": "+".join(moved)})   # a scripted layer is a motion of its own
        for e in o.get("effects", []) or []:
            if e.get("visible") is False:
                continue
            effect_count += 1
            name = _effect_name(e.get("file", ""))
            if is_local(project, e):
                procedural.append(name)
                local.append((o, e, name))
                continue
            masked = _has_mask(e)
            if name in WARP or (masked and name not in LIGHT):
                (regions if masked or name in WHOLE_OK else unmasked).append({"layer": o.get("name"), "effect": name})
            if name in LIGHT:
                light.append({"layer": o.get("name"), "effect": name})
            if assets:
                try:
                    if A.effect_info(assets, name).get("cost") == "expensive":
                        costly.append(name)
                except (ValueError, KeyError, FileNotFoundError, OSError):
                    pass

    if images:
        # on a picture, a project-local effect moves the regions its masks paint: one region per painted mask channel
        # (a multi-region mask packs one region per RGBA channel), one region when its masks cannot be read
        for o, e, name in local:
            chans = mask_channels(project, e)
            for c in chans:
                regions.append({"layer": o.get("name"), "effect": name, "id": e.get("id"), "mask": c["mask"], "channel": c["channel"]})
            if not chans:
                has = any(t for ps in e.get("passes", []) or [] for t in (ps.get("textures") or [])[1:])
                regions.append({"layer": o.get("name"), "effect": name, "id": e.get("id"),
                                "mask": "unread or unpainted (counted once)" if has else "none (counted once)"})

    def covers(o: dict) -> bool:
        try:                              # size or scale may be wrapped by a script or a user binding: use the start value
            sw, sh = (float(x) for x in str(S._plain(o.get("size", "0 0"))).split()[:2])
            sx, sy = (abs(float(x)) for x in str(S._plain(o.get("scale", "1 1 1"))).split()[:2])
            return sw * sx >= cw - 2 and sh * sy >= ch - 2
        except (ValueError, TypeError):
            return False

    scripts = _scripts(objs)
    par_layers = {str(o.get("parallaxDepth")) for o in objs if o.get("parallaxDepth")}
    depth = (bool(gen.get("cameraparallax")) and len(objs) >= 2) or bool(gen.get("camerashake")) or \
        any(r.get("effect") == "depthparallax" for r in regions)
    last = _load(project / ".wpforge" / "last-capture.json")
    still = _load(project / ".wpforge" / "last-capture-still.json")
    camera_moves = bool(gen.get("cameraparallax")) or bool(gen.get("camerashake"))
    cursor_scripts = sum(str(o).count("export function cursor") > 0 or "input.cursor" in str(o) for o in objs)
    facts = {"canvas": [int(cw), int(ch)], "layers": len(objs), "image_layers": len(images), "particle_layers": len(particles),
             "text_layers": len(texts), "sound_layers": len(sounds), "effects": effect_count, "moving_regions": regions,
             "unmasked_motion": unmasked, "light": light, "scripts": scripts, "procedural_effects": procedural,
             "bloom": bool(gen.get("bloom")), "camera_parallax": bool(gen.get("cameraparallax")), "camera_shake": bool(gen.get("camerashake"))}

    if procedural and not images:
        # a shader wallpaper: the picture is the shader, so the capture gate is the judge
        ok = bool(last and last.get("capture_ok") and (last.get("gate") or {}).get("pass"))
        check("render_proven", ok, "a shader wallpaper is judged by real frames", f"wpforge capture {q} --preview, then wpforge sweep {q}")
        check("preview", bool(pj.get("preview")), "the tile people see in the browser", f"wpforge capture {q} --preview", "polish")
        return {"level": "alive" if ok else "draft", "kind": "procedural", "checks": checks, "todo": todo, "facts": facts}

    check("picture", any(covers(o) for o in images) or bool(procedural),
          "one layer has to fill the canvas or the clear colour shows at the edges",
          f"wpforge add-image {q} <picture> --fit cover   (or raise the layer's scale)")
    n = len(regions)
    check("motion", n >= 1, f"{n} moving region(s)" if n else "nothing moves: it is a still picture",
          f"wpforge grid {q}, name what could move (hair, cloth, water, leaves, lights), then wpforge recipes + wpforge mask + wpforge add-effect")
    check("several_motions", n >= 3, f"{n} moving region(s); scenes that read as alive move three or more things, each differently",
          f"add motions for other parts of the picture (wpforge recipes lists what fits what): {n} so far", "showpiece")
    check("masked", not unmasked, "a warp without a mask moves the whole picture like a filter: " +
          ", ".join(f"{u['effect']} on {u['layer']}" for u in unmasked) if unmasked else "every warp is limited to a region",
          "give each of these a mask (wpforge mask ... then wpforge remove --effect <id> and add it again with --mask): "
          + ", ".join(f"{u['effect']} on {u['layer']}" for u in unmasked))
    check("air", len(particles) >= 1, "particles (dust, fog, embers, snow, rays) put air between the viewer and the picture",
          f"wpforge recipes  (particles), then wpforge add-particles {q} <recipe> --x <px> --y <px>", "showpiece")
    for o in objs:                       # an additive glow layer (add-light) is a light too
        try:
            model = _load(project / str(o.get("image", ""))) or {}
            mat = _load(project / str(model.get("material", ""))) or {}
            if o.get("image") and (mat.get("passes") or [{}])[0].get("blending") == "additive":
                light.append({"layer": o.get("name"), "effect": "additive layer"})
        except (OSError, TypeError, AttributeError, IndexError):
            pass
    check("light", bool(light) or bool(gen.get("bloom")), "a light that breathes (pulse, rays, glitter) or bloom makes a lit scene feel on",
          f"wpforge add-effect {q} <layer> glow-pulse --mask masks/<lamp>   (or light-rays, sparkle, or wpforge add-light)", "showpiece")
    check("depth_or_interaction", depth or scripts > 0,
          "depth (mouse parallax across layers, a slow camera drift) or a reaction to the cursor, the clock or music is what "
          "separates a wallpaper from a looping picture",
          "wpforge recipes  (see `looks` and `interactions`: camera-drift, mouse-parallax, cursor-light, lean, poke). "
          "When the request asks for a still camera and no interaction, leave this open and say so: `alive` with every "
          "region moving is the finished level for that brief", "showpiece")
    checks.append({"id": "interaction", "pass": cursor_scripts > 0, "weight": "optional",
                   "why": f"{cursor_scripts} layer(s) react to the cursor" if cursor_scripts else
                          "nothing reacts to the cursor or a click (optional, but it is what people remember): "
                          "`wpforge recipes cursor-light` works on any picture, `wpforge recipes poke` makes an object clickable"})
    if camera_moves:
        full = [o for o in images if covers(o)]
        margin = max((S.cover_margin(scene, o) or 0 for o in full), default=0)
        check("edges", margin >= 0.02, f"the camera moves and the picture reaches {margin:.1%} past the canvas (2% or more keeps its edge hidden)",
              f"wpforge set-layer {q} {(full[0].get('name') if full else 'picture')} --scale-by 1.04", "core")
    if depth and gen.get("cameraparallax") and len(par_layers) < 2 and len(objs) >= 2:
        todo.append("camera parallax is on but the layers share one depth: give layers different --parallax values")
    mb, biggest = _texture_mb(project)
    facts["texture_memory_mb"] = round(mb, 1)
    check("memory", mb <= VRAM_BUDGET_MB, f"textures decode to about {mb:.0f} MB of video memory (keep under {VRAM_BUDGET_MB})",
          "shrink the largest pictures: " + ", ".join(f"{b['texture']} {b['size'][0]}x{b['size'][1]}" for b in biggest[:3]), "polish")
    check("cost", len(costly) <= 3, f"{len(costly)} expensive effect(s): {', '.join(costly) or 'none'}",
          "each expensive effect (blur, godrays, depth parallax, fluid) is several full-screen passes: compare the GPU change "
          "`capture` reports with and without them, and keep the ones that earn it", "polish")
    max_particles = 0
    if assets:
        for o in particles:
            try:
                pf = next((r / o["particle"] for r in (project, assets) if (r / o["particle"]).is_file()), None)
                mult = float((o.get("instanceoverride") or {}).get("count", 1) or 1) if not isinstance((o.get("instanceoverride") or {}).get("count"), dict) else 1.0
                max_particles += int(A.read_json(pf).get("maxcount", 0) * mult) if pf else 0
            except (ValueError, OSError, TypeError):
                pass
        facts["max_particles"] = max_particles
        check("particle_count", max_particles <= 6000, f"up to {max_particles} particles at once",
              "lower --set count=<multiplier> on the heaviest particle layers", "polish")
    check("preview", bool(pj.get("preview")) and (project / str(pj.get("preview"))).is_file(), "the tile people see in the browser and on the Workshop",
          f"wpforge capture {q} --preview", "polish")
    proven = bool(last and last.get("capture_ok") and (last.get("gate") or {}).get("pass") and not last.get("shader_errors"))
    check("render_proven", proven, "only real frames show whether the motions read: " +
          ("the last capture passed" if proven else "no passing capture yet" if not last else "the last capture failed"),
          f"wpforge capture {q}, then open sheet.jpg and motion.jpg")
    # which capture shows what the REGIONS do: with a moving camera every pixel changes, so only a still-camera one does
    regional = still if camera_moves else last
    if camera_moves and not still and n:
        todo.append(f"the camera moves every pixel, so the capture cannot show which regions move: wpforge capture {q} --still-camera")
    if last and last.get("metrics"):
        facts["last_capture"] = {k: last["metrics"].get(k) for k in ("motion_coverage", "changed_share", "apl_max", "true_black_ratio")}
    if regional and regional.get("metrics"):
        cov = regional["metrics"].get("motion_coverage")
        facts["regional_motion_coverage"] = cov
        rm = region_motion(project, scene, regional)
        if rm:
            facts["mask_regions"] = rm
            dead = [r for r in rm if r["moving_share"] < 0.25 and not r.get("local")]
            still_channels = [r for r in rm if r["moving_share"] < 0.25 and r.get("local")]
            if still_channels:
                todo.append("painted channel(s) that barely moved: " + ", ".join(
                    f"{r['effect']} (effect {r['id']}, {r['mask']} {r['channel']}) {r['moving_share']:.0%}" for r in still_channels) +
                    ". Right for a channel that steers light, a clean plate or a click; for a motion, check the shader reads that "
                    "channel and raise its amplitude")
            check("regions_move", not dead, "each masked effect should visibly move its region: " +
                  ", ".join(f"{r['effect']} [{r['mask']}{' ' + r['channel'] if r.get('channel') else ''}] {r['moving_share']:.0%}" for r in rm),
                  "barely moving: " + ", ".join(f"{r['effect']} (effect {r['id']}, {r['mask']})" for r in dead) +
                  ". Open the mask overlay: is it on the right thing? If yes, raise the strength by a third "
                  "(remove --effect <id>, add-effect again with --set); effects that only change light (pulse, glitter) "
                  "can read low here and still be right - look at the sheet. So can a pale, even region (clouds, haze, "
                  "fog): its pixels barely change however far they travel - raise the speed before the strength and judge "
                  "it on motion.jpg", "showpiece")
        if cov is not None and n >= 1 and cov < 0.25:
            todo.append(f"motion covers {cov:.0%} of the picture; unless the scene is meant to be calm, look at motion.jpg and "
                        "bring the still areas to life (particles reach where masks do not)")
    core = all(c["pass"] for c in checks if c["weight"] == "core")
    show = all(c["pass"] for c in checks if c["weight"] in ("core", "showpiece"))
    level = "showpiece" if show else "alive" if core else "draft"
    out = {"level": level, "kind": "image scene", "checks": checks, "todo": todo, "facts": facts,
           "note": "levels: draft (still) -> alive (moves, proven) -> showpiece (several motions, air, light, depth or interaction). "
                   "The checks measure structure; whether it looks good is decided by looking at the capture sheet."}
    if v.get("warnings"):
        out["warnings"] = v["warnings"]
    return out
