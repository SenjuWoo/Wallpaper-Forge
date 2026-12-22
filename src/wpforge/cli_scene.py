"""Commands for image scenes: catalogs, layers, effects, masks, particles, study and review."""
from __future__ import annotations

import json
from pathlib import Path

from . import project as P
from .core import EXIT_OK, EXIT_FAIL, EXIT_USAGE, EXIT_ENV, CliError, above, at_least, describe, lazy

A, imaging, M, R, S, tex, we = (lazy(n) for n in ("assets", "imaging", "mask", "review", "scene", "tex", "we"))

DATA = Path(__file__).resolve().parents[2] / "data"


def recipes() -> dict:
    return json.loads((DATA / "recipes.json").read_text(encoding="utf-8"))


def _kv(items: list[str] | None) -> dict:
    out = {}
    for it in items or []:
        if "=" not in it:
            raise ValueError(f"'{it}': write key=value")
        k, v = it.split("=", 1)
        out[k.strip()] = v.strip()
    return out


def _shapes(arg: str) -> list[dict]:
    """--shapes value: JSON text or @file.json (either slash direction)."""
    text = Path(arg[1:]).read_text(encoding="utf-8-sig") if arg.startswith("@") else arg
    try:
        shapes = json.loads(text)
    except ValueError as e:
        raise ValueError(f"--shapes is not JSON ({e}); shells often eat the quotes: write the list to a file and pass --shapes @file.json") from None
    return [shapes] if isinstance(shapes, dict) else shapes



def _assets(emit, command: str):
    inst = we.find_install()
    if not inst:
        return None, emit({"command": command, "error": "Wallpaper Engine not found (stock effects and presets come from its assets folder); "
                                                        "install it from Steam or set WE_INSTALL_PATH"}, EXIT_ENV)
    return Path(inst.assets), None


def layer_source(project: Path, layer: dict, out_dir: Path) -> Path | None:
    """The picture behind an image layer, written back out of its embedded .tex so it can be looked at."""
    pic = S.layer_picture(project, layer)
    if not pic:
        return None
    _, ext, body = pic
    out = out_dir / f"{S.slug(str(layer.get('name')))}.{ext}"
    out_dir.mkdir(parents=True, exist_ok=True)
    out.write_bytes(body)
    return out


def register(add, emit, project_of) -> None:
    def guard(command, fn):
        def run(a):
            try:
                return fn(a)
            except (ValueError, KeyError, RuntimeError) as e:      # a wrong value or name: the message says which
                if isinstance(e, CliError):
                    raise
                return emit({"command": command, "error": describe(e)}, EXIT_FAIL)
        return run

    def known(command, name, ids, project="<project>"):
        """A recipe or stock name that does not exist is answered with the nearest ones, not with a path error."""
        if name in ids:
            return
        import difflib
        near = difflib.get_close_matches(name.lower(), ids, n=3, cutoff=0.5) or [i for i in ids if name.lower() in i][:3]
        what, listing = ("effect", "effects") if command == "add-effect" else ("particle preset", "particles")
        raise CliError(f"no recipe or stock {what} '{name}'", EXIT_USAGE, **({"did_you_mean": near} if near else {}),
                       fix=f"use `{near[0]}`" if near else f"`wpforge recipes` lists the tuned ones, `wpforge {listing}` every stock one",
                       next=f"wpforge recipes {near[0]}" if near and any(r["id"] == near[0] for r in recipes()[listing]) else
                            f"wpforge {listing}" + (f" {near[0]}" if near else ""))

    # ------------------------------------------------------------ catalogs
    def cmd_effects(a) -> int:
        assets, err = _assets(emit, "effects")
        if err is not None:
            return err
        rec = recipes()
        if a.name:
            info = A.effect_info(assets, a.name)
            uses = [{"recipe": r["id"], "for": r["for"]} for r in rec["effects"] if r["effect"] == a.name]
            stats = rec.get("measured", {}).get(a.name)
            return emit({"command": "effects", "effect": a.name, "group": info["group"], "cost": info["cost"],
                         "values": {k: {x: v[x] for x in ("type", "default", "range") if v.get(x) is not None} for k, v in info["params"].items()},
                         "mask": bool(info["mask"]), "textures": [{"kind": t["kind"], "slot": t["slot"], "default": t.get("default")} for t in info["textures"]],
                         "combos": sorted({c["combo"] for ps in info["passes"] for c in ps["combos"]}), "passes": len(info["passes"]),
                         "recipes": uses, "measured_in_workshop_scenes": stats,
                         "next": f"wpforge add-effect <project> <layer> {a.name} --mask masks/<name> --set key=value"})
        rows = A.effect_catalog(assets)
        if not a.full:                    # the full catalog passes 10 KB: the short row is enough to pick one
            rows = [{k: r[k] for k in ("name", "group", "cost", "mask", "error") if k in r} for r in rows]
        return emit({"command": "effects", "effects": rows,
                     "note": "`wpforge effects <name>` shows values with defaults and ranges; `--full` adds every effect's value "
                             "names and textures; `wpforge recipes` says which effect brings which part of a picture to life"})

    def cmd_particles(a) -> int:
        assets, err = _assets(emit, "particles")
        if err is not None:
            return err
        if a.name:
            return emit({"command": "particles", **A.particle_info(assets, a.name),
                         "next": f"wpforge add-particles <project> {a.name} --x <px> --y <px> --scale 1 --set rate=0.5"})
        rows = [{"id": p["id"], "group": p["group"], "name": p["name"]} for p in A.particle_presets(assets)]
        return emit({"command": "particles", "presets": rows, "note": "`wpforge particles <id>` shows count, size and lifetime"})

    def cmd_recipes(a) -> int:
        rec = recipes()
        every = rec["effects"] + rec["particles"] + rec["looks"] + rec.get("interactions", []) + rec.get("techniques", [])
        if a.id:
            hit = [r for r in every if r["id"] == a.id]
            if not hit:
                return emit({"command": "recipes", "error": f"no recipe '{a.id}'", "ids": [r["id"] for r in every]}, EXIT_FAIL)
            return emit({"command": "recipes", "recipe": hit[0]})
        return emit({"command": "recipes", "how_to_read": rec["how_to_read"],
                     "effects": [{"id": r["id"], "for": r["for"], "effect": r["effect"]} for r in rec["effects"]],
                     "particles": [{"id": r["id"], "for": r["for"], "preset": r["preset"]} for r in rec["particles"]],
                     "looks": [{"id": r["id"], "for": r["for"]} for r in rec["looks"]],
                     "interactions": [{"id": r["id"], "for": r["for"]} for r in rec.get("interactions", [])],
                     "techniques": [{"id": r["id"], "for": r["for"]} for r in rec.get("techniques", [])],
                     "note": "`wpforge recipes <id>` shows values, mask advice and the reason; effect and particle ids work in "
                             "add-effect and add-particles; a technique is a project-local shader you write (its recipe says how)"})

    # ------------------------------------------------------------ layers
    def cmd_layers(a) -> int:
        proj = project_of(a.project)
        scene = P.read_json(proj / "scene.json")
        return emit({"command": "layers", "project": str(proj), "canvas": list(S.canvas(scene)), "profile": P.profile(proj),
                     "layers": S.list_layers(proj), "draw_order": "first layer is at the back"})

    def cmd_add_image(a) -> int:
        proj = project_of(a.project)
        r = S.add_image_layer(proj, Path(a.image), name=a.name, fit=a.fit, x=a.x, y=a.y, scale=a.scale, alpha=a.alpha,
                              blend=a.blend, parallax=a.parallax)
        return emit({"command": "add-image", "project": str(proj), **r,
                     "next": f"wpforge grid \"{a.image}\"   (coordinates for masks), then wpforge mask / add-effect"})

    def cmd_add_effect(a) -> int:
        proj = project_of(a.project)
        assets, err = _assets(emit, "add-effect")
        if err is not None:
            return err
        rec = {r["id"]: r for r in recipes()["effects"]}
        known("add-effect", a.effect, list(rec) + [e["name"] for e in A.effect_catalog(assets)])
        effect, values, combos, used = a.effect, {}, {}, None
        if effect in rec:
            used = rec[effect]
            effect, values, combos = used["effect"], dict(used.get("values", {})), dict(used.get("combos", {}))
        values.update(_kv(a.set))
        combos.update(_kv(a.combo))
        textures, mask, notes = _kv(a.texture), a.mask, []
        if used and used.get("mask") == "required" and not a.mask and not a.texture:
            # asked for, so written; but say what it does to the picture and how to limit it
            notes.append(f"recipe '{used['id']}' is meant for one region and now runs over the whole layer: {used['mask_advice']} "
                         f"Limit it: wpforge mask \"{proj}\" <name> --layer {a.layer} --shapes '[...]', remove this effect, "
                         "add it again with --mask masks/<name>")
        try:
            slots = A.effect_info(assets, effect).get("textures", [])
        except (ValueError, KeyError, OSError):
            slots = []
        flow_slot = next((t for t in slots if t.get("kind") == "flowmask"), None)
        if flow_slot and "flowmask" not in textures and str(flow_slot["slot"]) not in textures:
            # effects such as shake and waterflow push pixels ALONG A FLOW MAP; an opacity mask alone moves nothing
            stem = S.slug(mask.replace("\\", "/").split("/")[-1]) if mask else None
            got = R._mask_gray(proj, f"masks/{stem}") if stem else None      # the kept PNG, else the mask texture itself
            if got:
                angle = a.flow if a.flow is not None else float((used or {}).get("flow", 90))
                w, h, gray = got
                ref = S.write_mask(proj, f"{stem}_flow", w, h, rgba=M.flow_rgba(bytes(gray), angle))
                textures["flowmask"], mask = ref, None
                notes.append(f"{effect} moves pixels along a flow map: made {ref} from {a.mask} (direction {angle:g} degrees, "
                             "0 = right, 90 = up; change with --flow)")
            else:
                notes.append(f"{effect} moves pixels along a flow map and none was given, so nothing will move: "
                             f"wpforge mask \"{proj}\" <name> --shapes ... then add-effect with --mask masks/<name> [--flow <degrees>]")
        r = S.add_effect(proj, assets, a.layer, effect, values, mask=mask, textures=textures, combos=combos)
        if notes:
            r["notes"] = notes
        if used:
            r["recipe"] = used["id"]
        r["next"] = (f"wpforge capture \"{proj}\"   (then look at sheet.jpg and motion.jpg); "
                     f"undo with: wpforge remove \"{proj}\" {a.layer} --effect {r.get('id')}")
        return emit({"command": "add-effect", "project": str(proj), **r})

    def cmd_add_particles(a) -> int:
        proj = project_of(a.project)
        assets, err = _assets(emit, "add-particles")
        if err is not None:
            return err
        rec = {r["id"]: r for r in recipes()["particles"]}
        known("add-particles", a.preset, list(rec) + [p["id"] for p in A.particle_presets(assets)])
        preset, ov, scale, used = a.preset, {}, a.scale, None
        if preset in rec:
            used = rec[preset]
            preset, ov = used["preset"], dict(used.get("overrides", {}))
            scale = a.scale if a.scale is not None else used.get("scale", 1.0)
        ov.update(_kv(a.set))
        r = S.add_particle(proj, assets, preset, x=a.x, y=a.y, scale=1.0 if scale is None else scale, overrides=ov,
                           name=a.name, parallax=a.parallax, angle=a.angle)
        if used:
            r["recipe"] = used["id"]
        return emit({"command": "add-particles", "project": str(proj), **r})

    def cmd_set_layer(a) -> int:
        proj = project_of(a.project)
        vis = None if a.visible is None else a.visible.lower() in ("1", "true", "on", "yes")
        r = S.set_layer(proj, a.layer, x=a.x, y=a.y, scale=a.scale, scale_by=a.scale_by, alpha=a.alpha, parallax=a.parallax,
                        visible=vis, angle=a.angle, name=a.name, order=a.order)
        return emit({"command": "set-layer", "project": str(proj), **r})

    def cmd_add_light(a) -> int:
        proj = project_of(a.project)
        r = S.add_light(proj, x=a.x, y=a.y, size=a.size, color=a.color, alpha=a.alpha, name=a.name, parallax=a.parallax)
        r["next"] = f"wpforge add-script \"{proj}\" {r['layer']} origin cursor-follow   (or: alpha pulse / alpha audio / alpha night-only)"
        return emit({"command": "add-light", "project": str(proj), **r})

    def cmd_cut(a) -> int:
        proj = project_of(a.project)
        if a.box:
            x0, y0, x1, y1 = (float(v) for v in a.box.split(","))
            shapes = [{"type": "rect", "x0": x0, "y0": y0, "x1": x1, "y1": y1, "feather": 0.002}]
        elif a.shapes:
            shapes = _shapes(a.shapes)
        else:
            return emit({"command": "cut", "error": "give --shapes '<json list>' / @file.json (the object's outline) or --box x0,y0,x1,y1"}, EXIT_USAGE)
        r = S.cut_layer(proj, a.name, shapes, layer=a.layer, fill=a.fill)
        r["next"] = (f"wpforge add-script \"{proj}\" {r['layer']} scale click-pop   (or origin bob / angles sway / origin drag); "
                     f"then wpforge capture \"{proj}\" and look at the sheet: the patch should not show")
        return emit({"command": "cut", "project": str(proj), **r})

    def cmd_remove(a) -> int:
        proj = project_of(a.project)
        return emit({"command": "remove", "project": str(proj), **S.remove(proj, a.layer, a.effect)})

    def cmd_scene_set(a) -> int:
        proj = project_of(a.project)
        done = S.set_general(proj, _kv(a.values))
        out = {"command": "scene-set", "project": str(proj), "set": done}
        if done.get("cameraparallax") or done.get("camerashake"):
            scene = P.read_json(proj / "scene.json")
            margins = [(o.get("name"), S.cover_margin(scene, o)) for o in scene["objects"] if S.layer_kind(o) == "image"]
            big = max(margins, key=lambda m: m[1] if m[1] is not None else -9, default=None)
            if big and big[1] is not None and big[1] < 0.03:
                out["warning"] = (f"the camera now moves, and layer '{big[0]}' only just covers the canvas: its edge will show. "
                                  f"Run: wpforge set-layer \"{proj}\" {big[0]} --scale-by 1.04")
            if done.get("cameraparallax") and len({str(o.get("parallaxDepth")) for o in scene["objects"]}) < 2:
                out["note"] = "parallax shows depth only when layers have different --parallax values (set-layer --parallax, or cut objects onto their own layers)"
        return emit(out)

    # ------------------------------------------------------------ scripts, text, sound, user properties
    def cmd_scripts(a) -> int:
        lib = S.script_library()
        if a.id:
            hit = next((x for x in lib if x["id"] == a.id), None)
            if not hit:
                return emit({"command": "scripts", "error": f"no script '{a.id}'", "ids": [x["id"] for x in lib]}, EXIT_FAIL)
            src = Path(hit["file"]).read_text(encoding="utf-8").split("\n", 1)[1]
            return emit({"command": "scripts", **{k: hit[k] for k in ("id", "property", "for", "options")}, "events": S.script_check(src)["events"],
                         "needs_solid_layer": bool(hit.get("cursor")), "source": src,
                         "next": f"wpforge add-script <project> <layer> {hit['property'][0]} {hit['id']} --set option=value"})
        return emit({"command": "scripts", "scripts": [{"id": x["id"], "property": x.get("property"), "for": x.get("for"),
                                                       "reacts_to_cursor": bool(x.get("cursor"))} for x in lib],
                     "how": "a script drives ONE property of a layer (origin, scale, angles, alpha, visible, color, text) or one effect value, "
                            "every frame or on cursor events; scripts talk to each other through the `shared` object. "
                            "`wpforge scripts <id>` prints the source: copy it to write your own and pass the .js file to add-script",
                     "api": "wpforge facts scenescript"})

    def cmd_add_script(a) -> int:
        proj = project_of(a.project)
        r = S.add_script(proj, a.layer, a.property, a.script, _kv(a.set), effect_id=a.effect)
        r["next"] = f"wpforge capture \"{proj}\"   (script errors appear in the capture's log; cursor reactions need a person or `apply`)"
        return emit({"command": "add-script", "project": str(proj), **r})

    def cmd_add_text(a) -> int:
        proj = project_of(a.project)
        inst = we.find_install()
        r = S.add_text(proj, Path(inst.assets) if inst else None, a.text.replace("\\n", "\n"), x=a.x, y=a.y, pointsize=a.size, font=a.font,
                       color=a.color, alpha=a.alpha, name=a.name, align=a.align, parallax=a.parallax)
        r["next"] = f"wpforge add-script \"{proj}\" {r['layer']} text clock   (or date, counter)"
        return emit({"command": "add-text", "project": str(proj), **r})

    def cmd_add_sound(a) -> int:
        proj = project_of(a.project)
        return emit({"command": "add-sound", "project": str(proj), **S.add_sound(proj, Path(a.sound), volume=a.volume, mode=a.mode, name=a.name)})

    def cmd_add_property(a) -> int:
        proj = project_of(a.project)
        spec: dict = {"type": a.type, "label": a.label or a.key.replace("_", " ").title()}
        if a.type == "slider":
            spec.update(min=a.min, max=a.max, step=a.step, value=float(a.value if a.value is not None else a.max))
        elif a.type == "bool":
            spec["value"] = str(a.value if a.value is not None else "true").lower() in ("1", "true", "on", "yes")
        elif a.type == "color":
            spec["value"] = a.value or "1 1 1"
        elif a.type == "combo":
            if not a.option:
                return emit({"command": "add-property", "error": "combo needs --option label=value (repeatable)"}, EXIT_USAGE)
            spec["options"] = [{"label": k, "value": v} for k, v in _kv(a.option).items()]
            spec["value"] = a.value if a.value is not None else spec["options"][0]["value"]
        else:
            spec["value"] = a.value or ""
        r = S.add_user_property(proj, a.key, spec, a.bind)
        return emit({"command": "add-property", "project": str(proj), **r})

    # ------------------------------------------------------------ masks
    def cmd_mask(a) -> int:
        proj = project_of(a.project)
        scene = P.read_json(proj / "scene.json")
        layer = S.find_layer(scene, a.layer) if a.layer else next((o for o in scene["objects"] if S.layer_kind(o) == "image"), None)
        work = proj / ".wpforge" / "masks"
        work.mkdir(parents=True, exist_ok=True)
        stem = S.slug(a.name)
        out: dict = {"command": "mask", "project": str(proj)}
        if a.image:
            data, kind, w, h = tex.picture(a.image)
            ref = S.write_mask(proj, a.name, w, h, png=data)
            out.update(mask=ref, size=[w, h], source=f"{kind} file stored as-is: its RED channel is the mask (white = full effect)")
            preview = Path(a.image)
        else:
            if not a.shapes:
                return emit({"command": "mask", "error": "give --shapes '<json list>' (or @file.json), or --image <png>"}, EXIT_USAGE)
            shapes = _shapes(a.shapes)
            lw, lh = (float(v) for v in str(layer.get("size", "16 9")).split()[:2]) if layer else (16.0, 9.0)
            w = a.size if lw >= lh else max(8, round(a.size * lw / lh))
            h = max(8, round(a.size * lh / lw)) if lw >= lh else a.size
            gray = M.rasterize(shapes, w, h)
            preview = work / f"{stem}.png"
            preview.write_bytes(M.png_gray(w, h, gray))
            (work / f"{stem}.json").write_text(json.dumps(shapes, indent=1), encoding="utf-8")
            if a.flow is not None:
                ref = S.write_mask(proj, a.name, w, h, rgba=M.flow_rgba(gray, a.flow))
                out.update(kind="flow map", flow_angle=a.flow, use=f"--texture flowmask={ref}")
            else:
                ref = S.write_mask(proj, a.name, w, h, gray=gray)
                out.update(kind="opacity mask", use=f"--mask {ref}")
            cov = M.coverage(gray)
            out.update(mask=ref, size=[w, h], shapes=len(shapes), **cov, shapes_saved=str(work / f"{stem}.json"))
            if cov["covered"] < 0.002:
                out["warning"] = ("the mask covers under 0.2% of the layer: right for something tiny (eyes, a lamp), otherwise check the "
                                  "coordinates (0..1 from the top-left of the layer image) on the overlay")
            elif cov["covered"] > 0.85 and a.flow is None:
                out["warning"] = "the mask covers nearly the whole layer: an effect this wide moves the whole picture"
        if layer and imaging.available():
            src = layer_source(proj, layer, work / "_layers")
            if src:
                try:
                    out.update(imaging.overlay(src, preview, work / f"{stem}_over.jpg"))
                    out["look"] = ("open the overlay: what stays in colour is what the effect will touch, grey is untouched; the grid "
                                   "on it is the same 0..1 grid, so read corrected coordinates straight off it and run mask again")
                except RuntimeError as e:
                    out["overlay_error"] = str(e)
        return emit(out)

    def cmd_grid(a) -> int:
        import tempfile
        src = Path(a.image)
        home = Path(tempfile.gettempdir())
        if not src.is_file():
            proj = project_of(a.image)
            scene = P.read_json(proj / "scene.json")
            layer = S.find_layer(scene, a.layer) if a.layer else next((o for o in scene["objects"] if S.layer_kind(o) == "image"), None)
            if layer is None:
                return emit({"command": "grid", "error": f"{proj.name} has no image layer to draw the grid on",
                             "fix": "pass an image file, or add a picture first: wpforge add-image <project> <picture>"}, EXIT_USAGE)
        if not imaging.available():                  # after the usage checks: a wrong argument is reported on any OS
            return emit({"command": "grid", "error": "grid needs Windows PowerShell (System.Drawing)"}, EXIT_ENV)
        if not src.is_file():
            src = layer_source(proj, layer, proj / ".wpforge" / "masks" / "_layers")
            if not src:
                return emit({"command": "grid", "error": "that layer's picture cannot be read back; pass the image file"}, EXIT_FAIL)
            home = proj / ".wpforge"
        out = Path(a.out) if a.out else home / f"grid-{src.stem}.jpg"
        r = imaging.grid(src, out, step=a.step)
        return emit({"command": "grid", **r, "how": "x runs 0..1 left to right, y 0..1 top to bottom; read region corners off the "
                                                    "labelled lines and use them in `wpforge mask --shapes`",
                     "next": "open the picture, list what could move, then: wpforge recipes ; wpforge mask <project> <name> --shapes @<name>.json"})

    # ------------------------------------------------------------ study / review
    def cmd_unpack(a) -> int:
        from . import pkg
        return emit({"command": "unpack", **pkg.unpack(Path(a.pkg), Path(a.out))})

    def cmd_study(a) -> int:
        from . import study
        src = Path(a.source)
        if not src.exists():
            inst = we.find_install()
            ws = Path(inst.root).parents[1] / "workshop" / "content" / "431960" / a.source if inst else None
            if not ws or not ws.is_dir():
                return emit({"command": "study", "error": f"not found: {a.source} (a scene.pkg, a project folder, or a Workshop id you are subscribed to)"}, EXIT_USAGE)
            src = ws
        import tempfile
        out = Path(a.out) if a.out else Path(tempfile.gettempdir()) / "wpforge-study" / src.name
        r = study.study(src, out, textures=a.textures)
        full = out / "study.json"
        out.mkdir(parents=True, exist_ok=True)          # a folder source is read in place: nothing was unpacked here
        full.write_text(json.dumps(r, indent=1, ensure_ascii=False), encoding="utf-8")
        if a.full:
            return emit({"command": "study", **r, "report": str(full)})
        sm = r.get("summary", {})
        return emit({"command": "study", "source": r.get("source"), "title": sm.get("title"), "recipe": sm.get("recipe"),
                     "counts": sm.get("counts"), "unpacked_to": r.get("unpacked_to"), "textures_decoded": r.get("textures_decoded"),
                     "report": str(full), "read": "the recipe says how the scene is built; the report file has every layer, effect value, "
                     "mask and script (or pass --full). With --textures, open the decoded masks to see how they were painted."})

    def cmd_review(a) -> int:
        proj = project_of(a.project)
        inst = we.find_install()
        r = R.review(proj, Path(inst.assets) if inst else None)
        return emit({"command": "review", "project": str(proj), **r}, EXIT_OK if r["level"] != "broken" else EXIT_FAIL)

    sp = add("effects", guard("effects", cmd_effects), "List the stock effects of the installed Wallpaper Engine, or one effect's values, mask and textures",
             'wpforge effects waterwaves')
    sp.add_argument("name", nargs="?", help="effect name, e.g. waterwaves")
    sp.add_argument("--full", action="store_true", help="every effect with its value names, passes and textures (large; default: name, group, cost, mask)")
    sp = add("particles", guard("particles", cmd_particles), "List the stock particle presets, or one preset's numbers",
             'wpforge particles fog1')
    sp.add_argument("name", nargs="?", help="preset id, e.g. fog1")
    sp = add("recipes", guard("recipes", cmd_recipes), "Tuned recipes: which effect or preset brings which part of a picture to life, with values",
             'wpforge recipes hair-sway')
    sp.add_argument("id", nargs="?", help="recipe id, e.g. hair-sway")
    sp = add("layers", guard("layers", cmd_layers), "List a scene's layers with their effects (back to front)",
             'wpforge layers lake_dusk')
    sp.add_argument("project", help="project folder or name")
    sp = add("add-image", guard("add-image", cmd_add_image), "Import a PNG or JPEG as an image layer (on top of the existing layers)",
             'wpforge add-image lake_dusk moon.png --name moon --x 1500 --y 240 --blend add')
    sp.add_argument("project", help="project folder or name")
    sp.add_argument("image", help="PNG or JPEG file")
    sp.add_argument("--name", help="layer name (default: the file name)")
    sp.add_argument("--fit", choices=["cover", "contain", "none"], default="cover", help="size when no --scale is given (default cover)")
    sp.add_argument("--x", type=float, help="centre x in canvas pixels from the left (default: centre)")
    sp.add_argument("--y", type=float, help="centre y in canvas pixels from the top (default: centre)")
    sp.add_argument("--scale", type=float, help="scale factor (overrides --fit)")
    sp.add_argument("--alpha", type=float, default=1.0, help="opacity 0..1")
    sp.add_argument("--blend", choices=["normal", "add"], default="normal", help="add = light layers (glows, rays) on top")
    sp.add_argument("--parallax", type=float, help="parallax depth (0 = fixed; larger moves more with the mouse)")
    sp = add("add-effect", guard("add-effect", cmd_add_effect), "Add a stock effect (or a recipe) to a layer, limited by a mask",
             'wpforge add-effect lake_dusk picture water-ripple --mask masks/water')
    sp.add_argument("project", help="project folder or name")
    sp.add_argument("layer", help="layer name or id (see `wpforge layers`)")
    sp.add_argument("effect", help="stock effect name (see `wpforge effects`) or recipe id (see `wpforge recipes`)")
    sp.add_argument("--mask", help="mask texture, e.g. masks/hair (from `wpforge mask`)")
    sp.add_argument("--set", action="append", metavar="key=value", help="effect value; repeatable (vectors: \"0.1 0.1\")")
    sp.add_argument("--texture", action="append", metavar="kind=name", help="other texture by kind or slot, e.g. flowmask=masks/drift, depth=depth")
    sp.add_argument("--flow", type=float, help="for effects that push along a flow map (shake, waterflow): direction in degrees "
                                               "(0 right, 90 up); the flow map is made from --mask")
    sp.add_argument("--combo", action="append", metavar="NAME=1", help="shader switch; repeatable")
    sp = add("add-particles", guard("add-particles", cmd_add_particles), "Add a stock particle preset (or a recipe) at a position",
             'wpforge add-particles lake_dusk fireflies --x 960 --y 700')
    sp.add_argument("project", help="project folder or name")
    sp.add_argument("preset", help="preset id (see `wpforge particles`) or recipe id (see `wpforge recipes`)")
    sp.add_argument("--x", type=float, help="x in canvas pixels from the left (default: centre)")
    sp.add_argument("--y", type=float, help="y in canvas pixels from the top (default: centre)")
    sp.add_argument("--scale", type=float, help="size of the whole system (default 1, or the recipe's)")
    sp.add_argument("--set", action="append", metavar="key=value", help="override: count, rate, size, speed, lifetime, alpha (multipliers), color")
    sp.add_argument("--name", help="layer name")
    sp.add_argument("--angle", type=float, default=0.0, help="rotation in degrees")
    sp.add_argument("--parallax", type=float, help="parallax depth")
    sp = add("scripts", guard("scripts", cmd_scripts), "SceneScript library: ready scripts for motion, cursor and click reactions, music, clock and small games",
             'wpforge scripts cursor-follow')
    sp.add_argument("id", nargs="?", help="script id, e.g. cursor-follow (prints options and source)")
    sp = add("add-script", guard("add-script", cmd_add_script), "Bind a script to a layer property or an effect value (library id or your own .js)",
             'wpforge add-script lake_dusk moon origin bob')
    sp.add_argument("project", help="project folder or name")
    sp.add_argument("layer", help="layer name or id")
    sp.add_argument("property", help="origin, scale, angles, alpha, visible, color, text; a particle override (rate, count, ...); or an effect value with --effect")
    sp.add_argument("script", help="library id (see `wpforge scripts`) or a .js file")
    sp.add_argument("--set", action="append", metavar="option=value", help="script option; repeatable")
    sp.add_argument("--effect", type=int, help="effect id: bind to that effect's value instead of a layer property")
    sp = add("add-text", guard("add-text", cmd_add_text), "Add a text layer (titles, clock, date, score)",
             'wpforge add-text lake_dusk "12:34" --x 960 --y 120 --size 48')
    sp.add_argument("project", help="project folder or name")
    sp.add_argument("text", help="the text (\\n for a new line); a text script replaces it at run time")
    sp.add_argument("--x", type=float, help="centre x in canvas pixels from the left (default: centre)")
    sp.add_argument("--y", type=float, help="centre y in canvas pixels from the top (default: centre)")
    sp.add_argument("--size", type=above(0), default=32, help="point size (default 32)")
    sp.add_argument("--font", default="systemfont_arial", help="systemfont_<name>, a bundled font name, or a .ttf/.otf file")
    sp.add_argument("--color", default="1 1 1", help="\"r g b\" 0..1 (default white)")
    sp.add_argument("--alpha", type=float, default=1.0, help="opacity 0..1")
    sp.add_argument("--align", choices=["left", "center", "right"], default="center", help="horizontal alignment")
    sp.add_argument("--name", help="layer name")
    sp.add_argument("--parallax", type=float, help="parallax depth")
    sp = add("add-sound", guard("add-sound", cmd_add_sound), "Add a sound layer (ambience or music loop, or random one-shots)",
             'wpforge add-sound lake_dusk crickets.ogg --volume 0.3')
    sp.add_argument("project", help="project folder or name")
    sp.add_argument("sound", help="mp3, ogg, wav, flac or m4a file (copied into the project)")
    sp.add_argument("--volume", type=float, default=0.5, help="0..1 (default 0.5)")
    sp.add_argument("--mode", choices=["loop", "random", "single"], default="loop", help="playback mode (default loop)")
    sp.add_argument("--name", help="layer name")
    sp = add("add-property", guard("add-property", cmd_add_property), "Add a user setting (checkbox, slider, colour, list, text) and tie it to layers, effects or script options",
             'wpforge add-property lake_dusk show_clock --label "Clock" --bind text.visible')
    sp.add_argument("project", help="project folder or name")
    sp.add_argument("key", help="property key: lower-case letters, digits, _")
    sp.add_argument("--type", choices=["bool", "slider", "color", "combo", "text"], default="bool", help="default bool (a checkbox)")
    sp.add_argument("--label", help="text shown in Wallpaper Engine")
    sp.add_argument("--value", help="start value")
    sp.add_argument("--min", type=float, default=0.0, help="slider minimum")
    sp.add_argument("--max", type=float, default=1.0, help="slider maximum")
    sp.add_argument("--step", type=above(0), default=0.01, help="slider step")
    sp.add_argument("--option", action="append", metavar="label=value", help="combo entry; repeatable")
    sp.add_argument("--bind", action="append", metavar="TARGET", help="<layer>.<property> | <layer>.effect<id>[.<value>] | <layer>.script.<property>.<option> | <layer>.effect<id>.<value>.<option> (a script option on an effect value) | <layer>.particle.<override>; repeatable")
    sp = add("mask", guard("mask", cmd_mask), "Make an effect mask from shapes (0..1 coordinates of the layer image) or from a PNG; writes an overlay to look at",
             'wpforge mask lake_dusk water --shapes @water.json')
    sp.add_argument("project", help="project folder or name")
    sp.add_argument("name", help="mask name, e.g. hair")
    sp.add_argument("--shapes", help="JSON list of shapes (ellipse, rect, polygon, gradient) or @file.json")
    sp.add_argument("--image", help="a PNG whose red channel is the mask (from a segmentation or paint tool)")
    sp.add_argument("--layer", help="layer the mask is for (default: the first image layer)")
    sp.add_argument("--size", type=at_least(8), default=512, help="long side of the mask in pixels (default 512; masks are soft)")
    sp.add_argument("--flow", type=float, help="make a flow map instead: direction in degrees (0 right, 90 up) for waterflow, shake, fire")
    sp = add("grid", guard("grid", cmd_grid), "Draw a labelled 0..1 coordinate grid over an image so regions can be written down as mask shapes",
             'wpforge grid lake_dusk')
    sp.add_argument("image", help="image file, or a project (then --layer picks the layer)")
    sp.add_argument("--layer", help="layer name when the first argument is a project")
    sp.add_argument("--out", help="output JPEG (default: temp folder)")
    sp.add_argument("--step", type=above(0), default=0.1, help="grid spacing (default 0.1)")
    sp = add("set-layer", guard("set-layer", cmd_set_layer), "Move, scale, fade, rename or reorder a layer",
             'wpforge set-layer lake_dusk picture --scale-by 1.04')
    sp.add_argument("project", help="project folder or name")
    sp.add_argument("layer", help="layer name or id")
    sp.add_argument("--x", type=float, help="centre x in canvas pixels from the left")
    sp.add_argument("--y", type=float, help="centre y in canvas pixels from the top")
    sp.add_argument("--scale", type=float, help="new scale factor")
    sp.add_argument("--scale-by", type=float, help="multiply the current scale (1.04 = 4%% overscan so parallax and camera shake never show the edge)")
    sp.add_argument("--alpha", type=float, help="opacity 0..1")
    sp.add_argument("--parallax", type=float, help="parallax depth (0 fixed; background 0.3, subject 0.6, foreground 1)")
    sp.add_argument("--visible", help="true or false")
    sp.add_argument("--angle", type=float, help="rotation in degrees, counter-clockwise (stored as radians)")
    sp.add_argument("--name", help="new layer name")
    sp.add_argument("--order", choices=["top", "bottom"], help="draw order: top = in front of everything")
    sp = add("add-light", guard("add-light", cmd_add_light), "Add a generated soft glow layer (lamp halo, sun patch, cursor light); needs no art",
             'wpforge add-light lake_dusk --name glow --x 1500 --y 240 --size 700')
    sp.add_argument("project", help="project folder or name")
    sp.add_argument("--x", type=float, help="centre x in canvas pixels from the left (default: centre)")
    sp.add_argument("--y", type=float, help="centre y in canvas pixels from the top (default: centre)")
    sp.add_argument("--size", type=above(0), default=600, help="diameter in canvas pixels (default 600)")
    sp.add_argument("--color", default="1 0.9 0.7", help="\"r g b\" 0..1 (default warm white)")
    sp.add_argument("--alpha", type=float, default=0.4, help="strength 0..1 (default 0.4)")
    sp.add_argument("--name", help="layer name (default light)")
    sp.add_argument("--parallax", type=float, help="parallax depth")
    sp = add("cut", guard("cut", cmd_cut), "Lift an object out of a picture layer onto its own layer, in place, so it can move or be clicked",
             'wpforge cut lake_dusk boat --shapes @boat.json --fill')
    sp.add_argument("project", help="project folder or name")
    sp.add_argument("name", help="name of the new layer, e.g. crab")
    sp.add_argument("--shapes", help="outline of the object: JSON list of shapes (0..1 coordinates) or @file.json")
    sp.add_argument("--box", help="or a plain rectangle: x0,y0,x1,y1 in 0..1 coordinates")
    sp.add_argument("--layer", help="layer to cut from (default: the first image layer)")
    sp.add_argument("--fill", action="store_true", help="patch the hole in the picture from its surroundings (plain backgrounds; original texture backed up)")
    sp = add("remove", guard("remove", cmd_remove), "Remove a layer, or one effect of a layer",
             'wpforge remove lake_dusk picture --effect 12')
    sp.add_argument("project", help="project folder or name")
    sp.add_argument("layer", help="layer name or id")
    sp.add_argument("--effect", type=int, help="effect id to remove (see `wpforge layers`)")
    sp = add("scene-set", guard("scene-set", cmd_scene_set), "Set scene options: bloom, hdr, cameraparallax, camerashake and their amounts",
             'wpforge scene-set lake_dusk bloom=true bloomstrength=1.2')
    sp.add_argument("project", help="project folder or name")
    sp.add_argument("values", nargs="+", metavar="key=value", help="e.g. bloom=true bloomstrength=1.2 cameraparallax=true")
    sp = add("unpack", guard("unpack", cmd_unpack), "Extract a scene.pkg",
             'wpforge unpack scene.pkg unpacked')
    sp.add_argument("pkg", help="scene.pkg")
    sp.add_argument("out", help="output folder")
    sp = add("study", guard("study", cmd_study), "Take a scene apart to learn from it: layers, effects with values and masks, particles, scripts, textures",
             'wpforge study 1234567890 --textures')
    sp.add_argument("source", help="scene.pkg, project folder, or the Workshop id of a subscribed wallpaper")
    sp.add_argument("--out", help="where to unpack (default: temp folder)")
    sp.add_argument("--textures", action="store_true", help="also decode every texture to PNG/JPEG to look at")
    sp.add_argument("--full", action="store_true", help="print every layer, effect and script instead of the short recipe")
    sp = add("review", guard("review", cmd_review), "Judge a scene against what strong Workshop scenes are made of; returns a level and a to-do list",
             'wpforge review lake_dusk')
    sp.add_argument("project", help="project folder or name")
