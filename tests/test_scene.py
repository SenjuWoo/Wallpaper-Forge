"""Image scenes offline: masks, embedded textures, layers, stock effects, particles, scripts, user properties, review.

A small fake `assets` tree stands in for the Wallpaper Engine install, shaped like the real one (effect.json with
trailing commas, a material, an annotated shader with an opacity-mask sampler, a preset with dependencies).
"""
import json
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from wpforge import assets as A, mask as M, oled, project as P, review as R, scene as S, tex, validate as V  # noqa: E402


def png(w: int, h: int, rgb=(200, 120, 40)) -> bytes:
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    rows = b"".join(b"\0" + bytes(rgb) * w for _ in range(h))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b"")


FRAG = """
uniform sampler2D g_Texture0; // {"hidden":true}
uniform sampler2D g_Texture1; // {"label":"ui_editor_properties_opacity_mask","mode":"opacitymask","combo":"MASK","paintdefaultcolor":"0 0 0 1"}
uniform float g_Strength; // {"material":"strength","label":"ui_editor_properties_strength","default":0.1,"range":[0.01, 1]}
uniform float g_Speed; // {"material":"speed","label":"ui_editor_properties_speed","default":1,"range":[0, 10]}
void main() { gl_FragColor = texSample2D(g_Texture0, v_TexCoord.xy); }
"""


def fake_assets(root: Path) -> Path:
    a = root / "assets"
    e = a / "effects" / "wobble"
    (e / "materials" / "effects").mkdir(parents=True)
    (e / "shaders" / "effects").mkdir(parents=True)
    # the engine's own files carry trailing commas
    (e / "effect.json").write_text('{"name": "Wobble", "group": "animate", "dependencies": ["materials/effects/wobble.json", '
                                   '"shaders/effects/wobble.frag", "shaders/effects/wobble.vert",], '
                                   '"passes": [{"material": "materials/effects/wobble.json",}],}', encoding="utf-8")
    (e / "materials" / "effects" / "wobble.json").write_text('{"passes": [{"shader": "effects/wobble", "blending": "normal"}]}', encoding="utf-8")
    (e / "shaders" / "effects" / "wobble.frag").write_text(FRAG, encoding="utf-8")
    (e / "shaders" / "effects" / "wobble.vert").write_text("void main() {}\n", encoding="utf-8")
    p = a / "presets" / "air"
    (p / "particles").mkdir(parents=True)
    (p / "materials" / "particle").mkdir(parents=True)
    (p / "preset.json").write_text(json.dumps({"tag": "particle", "variants": [{"dependencies": ["particles/motes.json", "materials/particle/mote.json"],
                                   "objects": [{"name": "Motes", "particle": "particles/motes.json"}]}]}), encoding="utf-8")
    (p / "particles" / "motes.json").write_text(json.dumps({"maxcount": 200, "emitter": [{"name": "boxrandom", "rate": 10}],
                                                            "material": "materials/particle/mote.json"}), encoding="utf-8")
    (p / "materials" / "particle" / "mote.json").write_text('{"passes": [{"shader": "genericparticle"}]}', encoding="utf-8")
    return a


def new_project(d: Path, w=400, h=200) -> Path:
    proj = d / "proj"
    proj.mkdir()
    P.write_json(proj / "project.json", P.base_project("T"))
    P.write_json(proj / "scene.json", P.base_scene(w, h))
    P.set_forge_config(proj, profile="scene")
    (d / "pic.png").write_bytes(png(w, h))
    S.add_image_layer(proj, d / "pic.png", name="picture")
    return proj


class Masks(unittest.TestCase):
    def test_shapes_cover_what_they_say(self):
        g = M.rasterize([{"type": "rect", "x0": 0, "y0": 0, "x1": 0.5, "y1": 1, "feather": 0}], 100, 50)
        self.assertEqual((g[0], g[10], g[90]), (255, 255, 0))
        self.assertAlmostEqual(M.coverage(g)["covered"], 0.5, delta=0.02)
        e = M.rasterize([{"type": "ellipse", "cx": 0.5, "cy": 0.5, "rx": 0.25, "ry": 0.5, "feather": 0}], 100, 50)
        self.assertEqual((e[25 * 100 + 50], e[0]), (255, 0))
        p = M.rasterize([{"type": "polygon", "points": [[0, 0], [1, 0], [0, 1]], "feather": 0, "value": 0.5}], 40, 40)
        self.assertEqual((p[5 * 40 + 5], p[39 * 40 + 39]), (128, 0))

    def test_gradient_mul_anchors_one_end(self):
        g = M.rasterize([{"type": "rect", "x0": 0, "y0": 0, "x1": 1, "y1": 1, "feather": 0},
                         {"type": "gradient", "x0": 0, "y0": 0, "x1": 1, "y1": 0, "op": "mul"}], 100, 4)
        self.assertLess(g[2], 10)
        self.assertGreater(g[97], 240)
        self.assertLess(g[30], g[70])
        with self.assertRaises(ValueError):
            M.rasterize([{"type": "blob"}], 4, 4)

    def test_flow_map_encodes_direction(self):
        rgba = M.flow_rgba(bytes([255, 0]), 0)          # full strength pointing right, then still
        self.assertEqual((rgba[0], rgba[1], rgba[4], rgba[5]), (254, 127, 127, 127))
        up = M.flow_rgba(bytes([255]), 90)
        self.assertEqual((up[0], up[1]), (127, 0))


class Textures(unittest.TestCase):
    def test_embedded_and_mask_tex(self):
        data, meta = tex.embedded_tex(png(30, 20))
        self.assertEqual((meta["image"], meta["file"], meta["padded"]), ([30, 20], "png", False))
        i = tex.info(data)
        self.assertEqual((i["kind"], i["image"], i["file"], i["complete"]), ("embedded", [30, 20], "png", True))
        self.assertTrue(i["flags"] & tex.FLAG_CLAMP)
        self.assertFalse(tex.info(tex.embedded_tex(png(8, 8), clamp=False)[0])["flags"] & tex.FLAG_CLAMP)
        m = tex.mask_tex(4, 2, bytes(range(8)))
        self.assertEqual(tex.info(m)["image"], [4, 2])
        self.assertTrue(m.endswith(bytes(range(8))))
        with self.assertRaises(ValueError):
            tex.embedded_tex(b"not a picture")


class Authoring(unittest.TestCase):
    def test_image_effect_particles_validate_review(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            assets = fake_assets(d)
            proj = new_project(d)
            self.assertEqual(A.effect_info(assets, "wobble")["mask"], {"pass": 0, "slot": 1})
            self.assertEqual(R.review(proj, assets)["level"], "draft")
            gray = M.rasterize([{"type": "rect", "x0": 0, "y0": 0, "x1": 0.3, "y1": 1}], 64, 32)
            ref = S.write_mask(proj, "Left Side", 64, 32, gray=gray)
            self.assertEqual(ref, "masks/left_side")
            r = S.add_effect(proj, assets, "picture", "wobble", {"strength": "0.2"}, mask=ref)
            self.assertTrue((proj / "effects" / "wobble" / "effect.json").is_file())          # stock effects must be copied in
            self.assertTrue((proj / "shaders" / "effects" / "wobble.frag").is_file())
            e = P.read_json(proj / "scene.json")["objects"][0]["effects"][0]
            self.assertEqual(e["passes"][0]["textures"], [None, "masks/left_side"])
            self.assertEqual(e["passes"][0]["constantshadervalues"]["strength"], 0.2)
            with self.assertRaises((ValueError, KeyError)):
                S.add_effect(proj, assets, "picture", "wobble", {"nonsense": 1})
            self.assertTrue(S.add_effect(proj, assets, "picture", "wobble", {"strength": 5})["warnings"])   # out of range: said, not refused
            S.remove(proj, "picture", P.read_json(proj / "scene.json")["objects"][0]["effects"][1]["id"])
            p = S.add_particle(proj, assets, "motes", x=100, y=50, overrides={"rate": 0.5})
            self.assertTrue((proj / "particles" / "motes.json").is_file())
            with self.assertRaises(ValueError):
                S.add_particle(proj, assets, "motes", overrides={"wrong": 1})
            v = V.validate(proj, assets)
            self.assertEqual((v["ok"], v["errors"], v["info"]["profile"]), (True, [], "scene"))
            rev = R.review(proj, assets)
            got = {c["id"]: c["pass"] for c in rev["checks"]}
            self.assertTrue(got["motion"] and got["masked"] and got["air"] and got["picture"])
            self.assertFalse(got["several_motions"] or got["render_proven"])
            self.assertEqual(rev["facts"]["max_particles"], 200)
            self.assertEqual(r["effect"], "wobble")
            self.assertEqual(p["position"], [100.0, 50.0])

    def test_validate_catches_uninstalled_stock_effect_and_missing_mask(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            assets = fake_assets(d)
            proj = new_project(d)
            sj = proj / "scene.json"
            sc = P.read_json(sj)
            sc["objects"][0]["effects"] = [{"file": "effects/wobble/effect.json", "id": 99, "passes": [{"textures": [None, "masks/nope"]}]}]
            P.write_json(sj, sc)
            errs = V.validate(proj, assets)["errors"]
            self.assertTrue(any("not installed in the project" in e for e in errs), errs)
            S.install_effect(proj, assets, "wobble")
            errs = V.validate(proj, assets)["errors"]
            self.assertTrue(any("masks/nope" in e for e in errs), errs)

    def test_a_picture_becomes_a_package_through_the_commands(self):
        """The documented loop as an agent types it, from a picture to the zip, with one mistyped name on the way."""
        import contextlib
        import io
        import zipfile
        from types import SimpleNamespace
        from unittest import mock
        from wpforge import cli
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            assets = fake_assets(d)
            (d / "lake.png").write_bytes(png(400, 200))
            (d / "hair.json").write_text('[{"type": "rect", "x0": 0.1, "y0": 0, "x1": 0.4, "y1": 1, "feather": 0.02}]', encoding="utf-8")
            proj = d / "lake"

            def run(*argv, code=0):
                with contextlib.redirect_stdout(io.StringIO()) as buf:
                    got = cli.main([str(x) for x in argv])
                r = json.loads(buf.getvalue())
                self.assertEqual(got, code, (argv, r))
                return r
            with mock.patch("wpforge.we.find_install", return_value=SimpleNamespace(assets=str(assets), projects=str(d))):
                run("new", "lake", "--image", d / "lake.png", "--into", proj)
                ref = run("mask", proj, "Hair", "--shapes", f"@{d / 'hair.json'}")["mask"]
                r = run("add-effect", proj, "picture", "wobbel", "--mask", ref, code=2)
                self.assertEqual((r["did_you_mean"], r["next"]), (["wobble"], "wpforge effects wobble"))
                run("add-effect", proj, "picture", "wobble", "--mask", ref, "--set", "strength=0.2")
                run("add-particles", proj, "motes", "--x", "100", "--y", "50")
                run("add-text", proj, "12:34", "--x", "200", "--y", "40")
                run("add-script", proj, "text", "text", "clock")
                run("add-property", proj, "show_clock", "--label", "Clock", "--bind", "text.visible")
                self.assertTrue(run("validate", proj)["ok"])
                self.assertEqual(run("review", proj)["level"], "draft")            # nothing is proven before a capture
                run("bump", proj, "1.0.0", "--note", "first")
                z = run("package", proj)["zip"]
            with zipfile.ZipFile(z) as zf:
                names = set(zf.namelist())
                self.assertLessEqual({"scene.json", "project.json", "materials/picture.tex", f"materials/{ref}.tex",
                                      "effects/wobble/effect.json", "shaders/effects/wobble.frag", "particles/motes.json"}, names)
                self.assertFalse([n for n in names if n.startswith(".wpforge")])
                objs = json.loads(zf.read("scene.json"))["objects"]
            self.assertEqual(objs[0]["effects"][0]["passes"][0]["textures"], [None, ref])
            self.assertEqual(next(o for o in objs if "text" in o)["visible"]["user"], "show_clock")

    def test_unmasked_warp_is_called_out(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            assets = fake_assets(d)
            proj = new_project(d)
            S.add_effect(proj, assets, "picture", "wobble", {})
            R.WARP.add("wobble")
            try:
                rev = R.review(proj, assets)
            finally:
                R.WARP.discard("wobble")
            self.assertFalse({c["id"]: c["pass"] for c in rev["checks"]}["masked"])
            self.assertEqual(rev["level"], "draft")


class Scripts(unittest.TestCase):
    def test_library_is_consistent(self):
        lib = S.script_library()
        self.assertGreaterEqual(len(lib), 12)
        for s in lib:
            src, meta = S.script_source(s["id"])
            c = S.script_check(src)
            self.assertTrue(c["events"] and not c["unknown_exports"] and c["braces_balanced"], s["id"])
            self.assertEqual(set(c["options"]), set(meta["options"]), s["id"])     # documented options = declared options
            self.assertEqual(bool(meta.get("cursor")), c["cursor"], s["id"])
            self.assertNotIn("deg2rad(", src, s["id"])                               # a constant in the engine, not a function
            self.assertNotIn("wpforge:", src)
            for prop, defaults in (meta.get("property_defaults") or {}).items():     # only real options, in range
                self.assertIn(prop, meta["property"], s["id"])
                for k, v in defaults.items():
                    lo, hi = c["slider_ranges"][k]
                    self.assertTrue(lo <= v <= hi, (s["id"], k, v))

    def test_bind_script_text_and_user_property(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            proj = new_project(d)
            r = S.add_script(proj, "picture", "origin", "click-target", {"wander": "50"})
            o = P.read_json(proj / "scene.json")["objects"][0]
            self.assertEqual(o["origin"]["scriptproperties"], {"wander": 50})
            self.assertIn("cursorClick", o["origin"]["script"])
            self.assertEqual(o["origin"]["value"], "200.00000 100.00000 0.00000")
            self.assertTrue(o["solid"])                                              # cursor events need a solid layer
            self.assertIn("cursorClick", r["events"])
            with self.assertRaises(ValueError):
                S.add_script(proj, "picture", "origin", "bob", {"nope": 1})
            with self.assertRaises(ValueError):
                S.add_script(proj, "picture", "text", "clock")
            bad = d / "bad.js"
            bad.write_text("function update(v) { return v; }", encoding="utf-8")       # exports nothing: never called
            with self.assertRaises(ValueError):
                S.add_script(proj, "picture", "alpha", str(bad))
            t = S.add_text(proj, None, "12:34", x=10, y=10, pointsize=20)
            S.add_script(proj, t["layer"], "text", "clock")
            S.add_user_property(proj, "show_clock", {"type": "bool", "value": True, "label": "Clock"}, [f"{t['layer']}.visible"])
            S.add_user_property(proj, "drift", {"type": "slider", "value": 50, "min": 0, "max": 500, "step": 1},
                                ["picture.script.origin.wander"])
            sc = P.read_json(proj / "scene.json")
            self.assertEqual(sc["objects"][1]["visible"], {"user": "show_clock", "value": True})
            self.assertEqual(sc["objects"][0]["origin"]["scriptproperties"]["wander"], {"user": "drift", "value": 50})
            self.assertIn("show_clock", P.read_json(proj / "project.json")["general"]["properties"])
            v = V.validate(proj, None)
            self.assertEqual((v["ok"], v["errors"]), (True, []))
            rev = R.review(proj, None)
            self.assertTrue({c["id"]: c["pass"] for c in rev["checks"]}["depth_or_interaction"])

    def test_bind_reaches_a_script_option_on_an_effect_value(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            assets = fake_assets(d)
            proj = new_project(d)
            eid = S.add_effect(proj, assets, "picture", "wobble", {"strength": "0.2"})["id"]
            S.add_script(proj, "picture", "strength", "pulse", {"seconds": 4}, effect_id=eid)
            S.add_user_property(proj, "beat", {"type": "slider", "value": 6, "min": 1, "max": 20, "step": 1},
                                [f"picture.effect{eid}.strength.seconds"])
            csv = P.read_json(proj / "scene.json")["objects"][0]["effects"][0]["passes"][0]["constantshadervalues"]
            self.assertEqual(csv["strength"]["scriptproperties"]["seconds"], {"user": "beat", "value": 6})
            S.add_user_property(proj, "beat2", {"type": "slider", "value": 8, "min": 1, "max": 20, "step": 1},
                                ["picture.script.strength.seconds"])          # the short form finds the one scripted value
            csv = P.read_json(proj / "scene.json")["objects"][0]["effects"][0]["passes"][0]["constantshadervalues"]
            self.assertEqual(csv["strength"]["scriptproperties"]["seconds"], {"user": "beat2", "value": 8})
            self.assertIn("script", csv["strength"])
            v = V.validate(proj, assets)
            self.assertEqual((v["ok"], v["errors"]), (True, []))
            with self.assertRaises(KeyError):
                S.add_user_property(proj, "nope", {"type": "slider", "value": 1, "min": 0, "max": 2},
                                    [f"picture.effect{eid}.speed.seconds"])          # no script on that value
            with self.assertRaises(KeyError) as cm:
                S.add_user_property(proj, "nope2", {"type": "slider", "value": 1, "min": 0, "max": 2},
                                    ["picture.script.speed.seconds"])
            self.assertIn("effect<id>", str(cm.exception))


class GatesAndPackaging(unittest.TestCase):
    def test_scene_gate_asks_for_life_not_black(self):
        m = {"blank": False, "frames": 4, "motion_coverage": 0.5, "changed_share": 0.1, "true_black_ratio": 0.0, "apl_max": 0.6}
        self.assertTrue(oled.gate(m, profile="scene")["pass"])
        still = dict(m, motion_coverage=0.01, changed_share=0.001)
        self.assertFalse(oled.gate(still, profile="scene")["pass"])
        self.assertFalse(oled.gate(dict(m, blank=True), profile="scene")["pass"])

    def test_web_project_validates_and_excludes_apply(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            P.write_json(p / "project.json", {"type": "web", "file": "index.html", "title": "W"})
            (p / "index.html").write_text("<html></html>", encoding="utf-8")
            (p / "src").mkdir()
            (p / "src" / "big.psd").write_text("x", encoding="utf-8")
            v = V.validate(p, None)
            self.assertEqual((v["ok"], v["info"]["type"]), (True, "web"))
            names = {f.relative_to(p).as_posix() for f in P.runtime_files(p, exclude=["src/*"])}
            self.assertEqual(names, {"project.json", "index.html"})
            P.set_forge_config(p, exclude=["*.psd"])
            self.assertNotIn("src/big.psd", {f.relative_to(p).as_posix() for f in P.runtime_files(p)})
            self.assertFalse(V.validate(Path(d) / "missing", None)["ok"])

    def test_layout_light_and_region_motion(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            assets = fake_assets(d)
            proj = new_project(d)
            scene = P.read_json(proj / "scene.json")
            self.assertEqual(S.cover_margin(scene, scene["objects"][0]), 0.0)
            r = S.set_layer(proj, "picture", scale_by=1.04, parallax=0.5)
            self.assertAlmostEqual(r["cover_margin"], 0.04, places=3)
            with self.assertRaises(ValueError):
                S.set_layer(proj, "picture")
            S.add_script(proj, "picture", "origin", "cursor-lean")
            S.set_layer(proj, "picture", x=210, y=90)                      # a scripted property keeps its script
            o = P.read_json(proj / "scene.json")["objects"][0]
            self.assertIn("script", o["origin"])
            self.assertTrue(o["origin"]["value"].startswith("210.00000 110.00000"))
            lt = S.add_light(proj, x=100, y=50, size=256, name="lamp")
            lamp = S.find_layer(P.read_json(proj / "scene.json"), "lamp")
            self.assertEqual(lt["layer"], "lamp")
            self.assertTrue((proj / "materials" / "lamp.tex").is_file())
            self.assertEqual(tex.image_size(S.glow_png(16, (1, 0.5, 0)))[1:], (16, 16))
            self.assertTrue(V.validate(proj, assets)["ok"])
            self.assertIsNotNone(lamp)
            # a mask on the left third whose region did not move is named; one that moved is not
            S.set_layer(proj, "picture", x=200, y=100, scale=1.0)
            gray = M.rasterize([{"type": "rect", "x0": 0, "y0": 0, "x1": 0.3, "y1": 1}], 64, 32)
            ref = S.write_mask(proj, "left", 64, 32, gray=gray)
            S.add_effect(proj, assets, "picture", "wobble", {"strength": "0.2"}, mask=ref)
            scene = P.read_json(proj / "scene.json")
            gw, gh = 64, 36
            right = [0.5 if x >= gw // 2 else 0.0 for _ in range(gh) for x in range(gw)]
            left = [0.5 if x < gw // 2 else 0.0 for _ in range(gh) for x in range(gw)]
            still = R.region_motion(proj, scene, {"metrics": {"changed_grid": right, "grid_size": [gw, gh]}})
            moved = R.region_motion(proj, scene, {"metrics": {"changed_grid": left, "grid_size": [gw, gh]}})
            self.assertEqual((still[0]["mask"], still[0]["moving_share"]), ("masks/left", 0.0))
            self.assertEqual(moved[0]["moving_share"], 1.0)
            self.assertEqual(R.region_motion(proj, scene, None), [])

    def test_review_counts_each_painted_channel_of_a_local_effect_mask(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            proj = new_project(d)
            e = proj / "effects" / "swing"
            (e / "materials" / "effects").mkdir(parents=True)
            (proj / "shaders" / "effects").mkdir(parents=True)
            P.write_json(proj / "effects" / "swing" / "effect.json", {
                "name": "Swing", "group": "localeffects", "dependencies": ["shaders/effects/swing.frag", "shaders/effects/swing.vert"],
                "passes": [{"material": "materials/effects/swing.json"}]})
            P.write_json(proj / "materials" / "effects" / "swing.json", {"passes": [{"shader": "effects/swing", "blending": "normal"}]})
            (proj / "shaders" / "effects" / "swing.frag").write_text(FRAG, encoding="utf-8")
            (proj / "shaders" / "effects" / "swing.vert").write_text("void main() {}\n", encoding="utf-8")
            w, h = 32, 16
            px = bytearray(w * h * 4)
            for y in range(h):
                for x in range(w):
                    i = (y * w + x) * 4
                    px[i] = 255 if x < 8 else 0                      # region 1 in red
                    px[i + 1] = 255 if 8 <= x < 16 else 0            # region 2 in green
                    px[i + 2] = 255 if 16 <= x < 24 else 0           # region 3 in blue
                    px[i + 3] = 255                                  # alpha uniform: not a region
            (proj / "materials" / "masks").mkdir(parents=True, exist_ok=True)
            (proj / "materials" / "masks" / "multi.tex").write_bytes(tex.image_tex(w, h, bytes(px))[0])
            sc = P.read_json(proj / "scene.json")
            sc["objects"][0]["effects"] = [{"file": "effects/swing/effect.json", "id": 50, "name": "", "visible": True,
                                            "passes": [{"id": 51, "textures": [None, "masks/multi"]}]}]
            P.write_json(proj / "scene.json", sc)
            rev = R.review(proj, None)
            self.assertNotEqual(rev["level"], "broken", rev)
            got = [(r["effect"], r.get("channel")) for r in rev["facts"]["moving_regions"]]
            self.assertEqual(got, [("swing", "R"), ("swing", "G"), ("swing", "B")])
            self.assertTrue({c["id"]: c["pass"] for c in rev["checks"]}["several_motions"])
            # each painted channel is measured against the capture: only red's third moves here, green and blue are named
            gw, gh = 64, 36
            P.write_json(proj / ".wpforge" / "last-capture.json", {"capture_ok": True, "gate": {"pass": True}, "metrics": {
                "changed_grid": [0.5 if x < gw // 4 else 0.0 for _ in range(gh) for x in range(gw)], "grid_size": [gw, gh]}})
            rev = R.review(proj, None)
            self.assertEqual({r["channel"]: r["moving_share"] for r in rev["facts"]["mask_regions"]}, {"R": 1.0, "G": 0.0, "B": 0.0})
            dead = next(line for line in rev["todo"] if "painted channel" in line)
            self.assertTrue("masks/multi G" in dead and "masks/multi B" in dead and "masks/multi R" not in dead, dead)
            self.assertTrue({c["id"]: c["pass"] for c in rev["checks"]}["regions_move"])   # it may steer light: named, not failed
            (proj / "materials" / "masks" / "multi.tex").write_bytes(b"not a texture")
            regions = R.review(proj, None)["facts"]["moving_regions"]
            self.assertEqual(len(regions), 1)                         # unreadable: counted once, said so
            self.assertIn("unread", regions[0]["mask"])

    def test_capture_window_takes_the_canvas_shape(self):
        from wpforge import cli
        with tempfile.TemporaryDirectory() as d:
            proj = new_project(Path(d), w=1414, h=2000)
            self.assertEqual(cli._window_size(proj, None, None), (764, 1080, None))            # portrait: whole picture in frame
            self.assertEqual(cli._window_size(proj, 1920, 1080)[:2], (1920, 1080))
            self.assertIn("cropped", cli._window_size(proj, 1920, 1080)[2])                    # asked for: said, not refused
            self.assertEqual(cli._window_size(Path(d) / "none", None, None), (1920, 1080, None))
            wide = new_project(Path(tempfile.mkdtemp(dir=d)), w=2560, h=1440)
            self.assertEqual(cli._window_size(wide, None, None), (1920, 1080, None))

    def test_study_of_a_project_folder_writes_its_report(self):
        import contextlib
        import io
        from wpforge import cli
        with tempfile.TemporaryDirectory() as d:
            proj = new_project(Path(d))
            out = Path(d) / "not" / "there" / "yet"
            with contextlib.redirect_stdout(io.StringIO()) as buf:
                code = cli.main(["study", str(proj), "--out", str(out)])
            self.assertEqual(code, 0, buf.getvalue())
            self.assertTrue((out / "study.json").is_file())

    def test_mask_name_is_accepted_as_typed(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            assets = fake_assets(d)
            proj = new_project(d)
            ref = S.write_mask(proj, "body-left", 16, 8, gray=bytes(128))
            self.assertEqual(ref, "masks/body_left")
            S.add_effect(proj, assets, "picture", "wobble", {}, mask="masks/body-left")
            e = P.read_json(proj / "scene.json")["objects"][0]["effects"][0]
            self.assertEqual(e["passes"][0]["textures"], [None, "masks/body_left"])
            with self.assertRaises(ValueError) as cm:
                S.add_effect(proj, assets, "picture", "wobble", {}, mask="masks/nope")
            self.assertIn("masks/body_left", str(cm.exception))

    def test_metrics_report_where_pixels_changed(self):
        self.assertIn("changed_grid", (ROOT / "src" / "wpforge" / "oled.py").read_text(encoding="utf-8"))

    def test_recipes_point_at_real_things(self):
        rec = json.loads((ROOT / "data" / "recipes.json").read_text(encoding="utf-8"))
        ids = [r["id"] for r in rec["effects"] + rec["particles"] + rec["looks"] + rec["techniques"]]
        self.assertEqual(len(ids), len(set(ids)))
        for r in rec["techniques"]:                 # written by hand per project: how to build it, never a stock effect id
            self.assertTrue(r["for"] and r["how"] and r["why"], r["id"])
        from wpforge import cli
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()) as buf:
            self.assertEqual(cli.main(["recipes", "hanging-mass-swing"]), 0)
        self.assertIn("clean plate", json.loads(buf.getvalue())["recipe"]["how"])
        for r in rec["effects"]:
            self.assertTrue(r["for"] and r["effect"] and r["mask"] in ("required", "optional", "none", "flow") and r["mask_advice"], r["id"])
        scripts = {x["id"] for x in S.script_library()}
        import re
        for r in rec["interactions"]:
            self.assertTrue(r["for"] and r["commands"] and r["why"], r["id"])
            for c in r["commands"]:
                m = re.match(r"wpforge add-script \S+ \S+ \S+ ([a-z-]+)", c)
                if m:
                    self.assertIn(m.group(1), scripts, c)
        routes = json.loads((ROOT / "data" / "routes.json").read_text(encoding="utf-8"))["routes"]
        facts = {f["id"] for f in json.loads((ROOT / "data" / "we-facts.json").read_text(encoding="utf-8"))["facts"]}
        for r in routes:
            self.assertFalse([f for f in r["facts"] if f not in facts], r["id"])


if __name__ == "__main__":
    unittest.main()
