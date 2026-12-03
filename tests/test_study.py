"""Offline tests for scene study: scene.pkg unpack, .tex decode, scene summary. Synthetic fixtures only."""
import json
import os
import random
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from wpforge import pkg, study as S, tex, texdecode as T  # noqa: E402


# ------------------------------------------------------------------------------------------------- fixture builders

def lz4_compress(data: bytes) -> bytes:
    """Greedy LZ4 block encoder (test-only): 4-byte hash matches, extended lengths, overlapping matches on runs."""
    out, table, n, i, lit0 = bytearray(), {}, len(data), 0, 0

    def ext(x):
        while x >= 255:
            out.append(255)
            x -= 255
        out.append(x)

    def emit(lit, off=None, ml=4):
        L, M = len(lit), ml - 4
        out.append(min(L, 15) << 4 | (min(M, 15) if off else 0))
        if L >= 15:
            ext(L - 15)
        out.extend(lit)
        if off:
            out.extend(struct.pack("<H", off))
            if M >= 15:
                ext(M - 15)

    while i + 4 <= n:
        key = data[i:i + 4]
        j = table.get(key)
        table[key] = i
        if j is not None and i - j <= 0xFFFF:
            ml = 4
            while i + ml < n and data[j + ml] == data[i + ml]:
                ml += 1
            emit(data[lit0:i], i - j, ml)
            i += ml
            lit0 = i
        else:
            i += 1
    emit(data[lit0:])
    return bytes(out)


def tex_bytes(fmt, tw, th, iw, ih, block, mips, fif=-1, flags=2):
    """mips: [(w, h, payload, lz4, raw)] for image 0."""
    v = int(block[-1:])
    b = T.MAGIC_V + T.MAGIC_I + struct.pack("<6i", fmt, flags, tw, th, iw, ih) + b"\0\0\0\xff" + block + b"\0"
    b += struct.pack("<i", 1)
    if v >= 3:
        b += struct.pack("<i", fif)
    if v >= 4:
        b += struct.pack("<i", 0)
    b += struct.pack("<i", len(mips))
    for w, h, payload, lz4, raw in mips:
        b += struct.pack("<5i", w, h, lz4, raw, len(payload)) + payload
    return b


def pkg_bytes(entries):
    table, data = b"", b""
    for name, body in entries:
        nb = name.encode()
        table += struct.pack("<I", len(nb)) + nb + struct.pack("<II", len(data), len(body))
        data += body
    return struct.pack("<I", 8) + b"PKGV0019" + struct.pack("<I", len(entries)) + table + data


def px(rgba, w, x, y):
    return tuple(rgba[(y * w + x) * 4:(y * w + x) * 4 + 4])


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def write(self, rel, data):
        p = self.tmp / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data if isinstance(data, bytes) else json.dumps(data).encode())
        return p


# ---------------------------------------------------------------------------------------------------------- tests

class Pkg(Base):
    def test_unpack_streams_entries_and_skips_escapes(self):
        src = self.write("in/scene.pkg", pkg_bytes([("scene.json", b"{}"), ("materials/a.tex", b"x" * 3000),
                                                    ("../evil.txt", b"no"), ("/abs.txt", b"no")]))
        idx = pkg.read_index(src)
        self.assertEqual(idx["version"], "PKGV0019")
        self.assertEqual([e["size"] for e in idx["entries"]], [2, 3000, 2, 2])
        r = pkg.unpack(src, self.tmp / "out")
        self.assertEqual((r["files"], r["bytes"]), (2, 3002))
        self.assertEqual(sorted(r["skipped"]), ["../evil.txt", "/abs.txt"])
        self.assertEqual((self.tmp / "out/materials/a.tex").read_bytes(), b"x" * 3000)
        self.assertFalse((self.tmp / "evil.txt").exists())
        with self.assertRaises(pkg.PkgError):
            pkg.read_index(self.write("bad.pkg", b"\x04\0\0\0NOPE\0\0\0\0"))


class Lz4(unittest.TestCase):
    def test_round_trips_with_long_literals_and_matches(self):
        rnd = random.Random(7)
        noise = bytes(rnd.randrange(256) for _ in range(700))  # > 270 literal bytes: two-byte length extension
        for data in (b"", b"abc", noise, b"z" * 5000, noise[:40] + b"q" * 600 + noise[:300] + noise,
                     bytes(rnd.choice(b"ab") for _ in range(4000))):
            self.assertEqual(T.lz4_block_decompress(lz4_compress(data), len(data)), data)

    def test_hand_encoded_overlapping_matches(self):
        # "ab" + match(offset 2, len 7) + "c"   -> pattern repeats through bytes written by the same match
        blk = bytes([0x23]) + b"ab" + b"\x02\x00" + bytes([0x10]) + b"c"
        self.assertEqual(T.lz4_block_decompress(blk, 10), b"ababababac")
        # "x" + match(offset 1, len 15+10+4 = 29) via the extension byte, no trailing literals
        blk = bytes([0x1F]) + b"x" + b"\x01\x00" + bytes([10]) + bytes([0x00])
        self.assertEqual(T.lz4_block_decompress(blk, 30), b"x" * 30)
        with self.assertRaises(T.TexError):
            T.lz4_block_decompress(bytes([0x1F]) + b"x" + b"\x05\x00" + bytes([0]), 20)  # offset before start
        with self.assertRaises(T.TexError):
            T.lz4_block_decompress(bytes([0x30]) + b"abc", 4)  # wrong declared size


class Pixels(Base):
    def test_dxt1_four_colour_and_punch_through(self):
        red, blue = 0xF800, 0x001F
        blk = struct.pack("<HH", red, blue) + bytes([0x00, 0x55, 0xAA, 0xFF])  # row y uses index y
        rgba = T.dxt_to_rgba(blk, 4, 4, "DXT1")
        self.assertEqual(px(rgba, 4, 0, 0), (255, 0, 0, 255))
        self.assertEqual(px(rgba, 4, 3, 1), (0, 0, 255, 255))
        self.assertEqual(px(rgba, 4, 1, 2), (170, 0, 85, 255))
        self.assertEqual(px(rgba, 4, 2, 3), (85, 0, 170, 255))
        blk = struct.pack("<HH", blue, red) + bytes([0xFF, 0xAA, 0, 0])  # c0 <= c1: 3 colours + transparent
        rgba = T.dxt_to_rgba(blk, 4, 4, "DXT1")
        self.assertEqual(px(rgba, 4, 0, 0)[3], 0)
        self.assertEqual(px(rgba, 4, 0, 1), (127, 0, 127, 255))

    def test_dxt5_alpha_both_modes(self):
        white = struct.pack("<HH", 0xFFFF, 0) + b"\0\0\0\0"
        idx = 0 | 1 << 3 | 2 << 6 | 7 << 9  # pixels 0..3 of row 0 -> indices 0, 1, 2, 7; the rest 0
        rgba = T.dxt_to_rgba(bytes([255, 0]) + idx.to_bytes(6, "little") + white, 4, 4, "DXT5")
        self.assertEqual([px(rgba, 4, x, 0)[3] for x in range(4)], [255, 0, 218, 36])
        self.assertEqual(px(rgba, 4, 3, 3), (255, 255, 255, 255))
        idx = 6 | 7 << 3 | 2 << 6  # a0 <= a1: index 6 -> 0, 7 -> 255, 2 -> 4/5 a0 + 1/5 a1
        rgba = T.dxt_to_rgba(bytes([50, 100]) + idx.to_bytes(6, "little") + white, 4, 4, "DXT5")
        self.assertEqual([px(rgba, 4, x, 0)[3] for x in range(3)], [0, 255, 60])
        rgba = T.dxt_to_rgba(bytes([0xF0, 0x21]) + bytes(6) + white, 4, 4, "DXT3")  # 4-bit alpha, low nibble first
        self.assertEqual([px(rgba, 4, x, 0)[3] for x in range(4)], [0, 255, 17, 34])
        self.assertEqual(px(rgba, 4, 0, 1), (255, 255, 255, 0))

    def test_r8_and_padded_lz4_rgba_decode_to_cropped_png(self):
        r8 = self.write("r8.tex", tex_bytes(9, 4, 2, 4, 2, b"TEXB0002", [(4, 2, bytes(range(0, 80, 10)), 0, 8)]))
        out = T.decode(r8, self.tmp / "o/r8")
        self.assertEqual((out["kind"], out["format"], out["size"]), ("image", "R8", [4, 2]))
        w, h, rgba = tex.read_png(Path(out["out"]))
        self.assertEqual(px(rgba, w, 3, 1), (70, 70, 70, 255))
        raw = bytes((x * 30, y * 30, 7, 255)[c] for y in range(8) for x in range(8) for c in range(4))
        comp = lz4_compress(raw)
        p = self.write("pad.tex", tex_bytes(0, 8, 8, 5, 3, b"TEXB0003", [(8, 8, comp, 1, len(raw))]))
        h = T.header_file(p)
        self.assertEqual((h["kind"], h["block"], h["texture"], h["image"], h["mips"][0]["lz4"]),
                         ("image", "TEXB0003", [8, 8], [5, 3], True))
        out = T.decode(p, self.tmp / "o/pad")
        w, hh, rgba = tex.read_png(Path(out["out"]))
        self.assertEqual((w, hh), (5, 3))
        self.assertEqual(px(rgba, w, 4, 2), (120, 60, 7, 255))

    def test_embedded_png_video_and_tex_writer_round_trip(self):
        T.write_png(self.tmp / "src.png", 2, 2, bytes([255, 0, 0, 255] * 4))
        png = (self.tmp / "src.png").read_bytes()
        p = self.write("emb.tex", tex_bytes(0, 4, 4, 2, 2, b"TEXB0004", [(2, 2, png, 0, 0)], fif=13))
        self.assertEqual((T.header_file(p)["kind"], T.header_file(p)["free_image"]), ("embedded", "PNG"))
        out = T.decode(p, self.tmp / "o/emb")
        self.assertTrue(out["out"].endswith("emb.png"))
        self.assertEqual(Path(out["out"]).read_bytes(), png)
        mp4 = b"\0\0\0\x20ftypisom" + b"\x11" * 100
        p = self.write("vid.tex", tex.video_tex(mp4, 64, 32)[0])
        out = T.decode(p, self.tmp / "o/vid")
        self.assertEqual((out["kind"], out["size"]), ("video", [64, 32]))
        self.assertEqual(Path(out["out"]).read_bytes(), mp4)
        rgba = bytes(range(5 * 3 * 4))
        p = self.write("w.tex", tex.image_tex(5, 3, rgba)[0])  # the forge's own writer pads to 8x4
        out = T.decode(p, self.tmp / "o/w")
        self.assertEqual(tex.read_png(Path(out["out"])), (5, 3, rgba))

    def test_unknown_and_truncated_textures_never_raise(self):
        bad_block = tex_bytes(0, 4, 4, 4, 4, b"TEXB0002", [(4, 4, bytes(64), 0, 64)]).replace(b"TEXB0002", b"TEXB0009")
        for name, data in (("blk", bad_block), ("junk", b"hello world" * 10), ("empty", b""),
                           ("cut", tex_bytes(0, 4, 4, 4, 4, b"TEXB0002", [(4, 4, bytes(64), 0, 64)])[:-10]),
                           ("bc7", tex_bytes(12, 4, 4, 4, 4, b"TEXB0002", [(4, 4, bytes(16), 0, 16)]))):
            p = self.write(f"{name}.tex", data)
            self.assertEqual(T.header_file(p)["kind"], "unknown", name)
            r = T.decode(p, self.tmp / "o" / name)
            self.assertEqual(r["kind"], "unknown", name)
            self.assertIn("error", r)


SCRIPT = ("'use strict';\n// Pulse the alpha with the bass\nexport function update(value) {\n"
          "  return engine.registerAudioBuffers(16) && thisLayer.alpha;\n}\n")


def scene(effects, extra=()):
    return {"general": {"orthogonalprojection": {"width": 2560, "height": 1440}, "bloom": False,
                        "hdr": {"user": "hdrprop", "value": True}, "clearcolor": "0.00000 0.00000 0.00000"},
            "objects": [{"id": 1, "name": "bg", "image": "models/bg.json", "size": "2560.00000 1440.00000",
                         "alpha": {"script": SCRIPT, "value": 1.0},
                         "origin": {"animation": {"c0": []}, "value": "1280.0 720.0 0.0"},
                         "animationlayers": [{"id": 9, "animation": 1, "name": "idle"}], "effects": effects},
                        *extra]}


class Summary(Base):
    def test_summarize_layers_effects_scripts_and_recipe(self):
        fx = [{"file": "effects/waterwaves/effect.json", "visible": True, "passes": [
            {"constantshadervalues": {"strength": {"user": {"name": "wave", "condition": "1"}, "value": 0.05},
                                      "speed": 2.5}, "textures": [None, "masks/waterwaves_mask_1"]}]},
              {"file": "effects/workshop/123/glow/effect.json", "name": "Glow", "visible": False,
               "passes": [{"constantshadervalues": {"amount": {"script": SCRIPT, "value": 2}}, "combos": {"A": 1},
                           "textures": [None, "util/noise"]}]}]
        particle = {"id": 2, "name": "fog", "particle": "particles/presets/fog1.json", "image": None, "model": None,
                    "instanceoverride": {"id": 77, "rate": 2.0, "colorn": "1.0 0.5 0.0"}, "parent": 1}
        self.write("proj/scene/scene.json", scene(fx, [particle, {"id": 3, "name": "solid",
                                                                  "image": "models/util/solidlayer.json"}]))
        self.write("proj/scene/models/bg.json", {"material": "materials/bg.json", "puppet": "models/bg_puppet.mdl"})
        self.write("proj/scene/materials/bg.json", {"passes": [{"textures": ["bg"]}]})
        self.write("proj/scene/materials/bg.tex", tex_bytes(9, 4, 4, 4, 4, b"TEXB0002", [(4, 4, bytes(16), 0, 16)]))
        self.write("proj/project.json", {"title": "T", "general": {"properties": {
            "wave": {"type": "slider", "text": "<b>Wave</b> strength", "value": 0.05, "min": 0, "max": 1, "order": 2},
            "hdrprop": {"type": "bool", "text": "HDR", "value": True, "order": 1}}}})
        s = S.summarize(self.tmp / "proj/scene")
        self.assertEqual(s["general"]["canvas"], [2560, 1440])
        self.assertEqual((s["general"]["hdr"], s["general"]["driven"]["hdr"]), (True, "user:hdrprop"))
        bg, fog, solid = s["layers"]
        self.assertEqual((bg["kind"], fog["kind"], solid["kind"]), ("image", "particle", "solid"))
        self.assertEqual((bg["puppet"], bg["puppet_animations"], bg["texture"], bg["size"]), (True, 1, "bg", [2560, 1440]))
        self.assertEqual((bg["scripted"], bg["animated"]), (["alpha"], ["origin"]))
        ww, glow = bg["effects"]
        self.assertEqual((ww["effect"], ww["masks"], ww["values"]["strength"], ww["driven"]["strength"]),
                         ("waterwaves", ["masks/waterwaves_mask_1"], 0.05, "user:wave"))
        self.assertEqual((glow["effect"], glow["label"], glow["visible"], glow["textures"], glow["combos"]),
                         ("workshop/123/glow", "Glow", False, ["util/noise"], {"A": 1}))
        self.assertEqual((fog["overrides"], fog["parent"]), ({"rate": 2, "colorn": [1, 0.5, 0]}, 1))
        self.assertEqual(s["counts"]["scripts"], 2)
        self.assertEqual(len(s["scripts"]), 2)  # same source, different properties: both listed
        sc = s["scripts"][0]
        self.assertEqual(sc["first_line_comment_or_export"], "Pulse the alpha with the bass")
        self.assertEqual(sc["uses"], ["engine.registerAudioBuffers", "thisLayer"])
        self.assertNotIn("registerAudioBuffers", json.dumps(s["layers"]))  # script sources are never dumped
        self.assertEqual([p["key"] for p in s["user_properties"]], ["hdrprop", "wave"])
        self.assertEqual(s["user_properties"][1]["text"], "Wave strength")
        self.assertEqual((s["counts"]["masked_effect_uses"], s["counts"]["puppets"], s["counts"]["user_bound"]),
                         (1, 1, 2))
        self.assertEqual(s["textures"][0]["path"], "materials/bg.tex")
        recipe = " ".join(s["recipe"])
        self.assertTrue(3 <= len(s["recipe"]) <= 8)
        for needle in ("2560x1440", "1 puppet-warped", "1 waterwaves", "1 of 2 effect uses", "fog1 x1",
                       "2 SceneScript-driven", "HDR on"):
            self.assertIn(needle, recipe)

    def test_effect_stats_across_scenes(self):
        def ww(strength, masked):
            return {"file": "effects/waterwaves/effect.json", "passes": [
                {"constantshadervalues": {"strength": strength, "scale": "0.07 0.07"},
                 "textures": [None, "masks/m" if masked else None]}]}
        shop = {"file": "effects/workshop/9/x/effect.json", "passes": [{"constantshadervalues": {"a": 1}}]}
        self.write("a/scene.json", scene([ww(0.1, True), shop]))
        self.write("b/scene.json", scene([ww({"script": "x", "value": 0.3}, False), ww(0.5, False)]))
        st = S.effect_stats([self.tmp / "a", self.tmp / "b", self.tmp / "missing"])
        self.assertEqual(st["scenes"], 2)
        self.assertEqual(list(st["effects"]), ["waterwaves"])
        e = st["effects"]["waterwaves"]
        self.assertEqual((e["uses"], e["mask_share"]), (3, 0.333))
        self.assertEqual(e["values"]["strength"], {"n": 3, "min": 0.1, "median": 0.3, "max": 0.5})
        self.assertEqual(e["values"]["scale"]["median"], 0.07)

    def test_study_unpacks_pkg_and_decodes_textures(self):
        t = tex_bytes(9, 4, 4, 4, 4, b"TEXB0002", [(4, 4, bytes(16), 0, 16)])
        self.write("ws/scene.pkg", pkg_bytes([("scene.json", json.dumps(scene([])).encode()),
                                              ("models/bg.json", b"{}"), ("materials/bg.tex", t),
                                              ("materials/broken.tex", b"TEXV0005\0junk")]))
        self.write("ws/project.json", {"title": "Pkg scene", "general": {"properties": {}}})
        r = S.study(self.tmp / "ws", self.tmp / "out", textures=True)
        self.assertEqual(r["unpacked_to"], str(self.tmp / "out"))
        self.assertEqual(r["summary"]["title"], "Pkg scene")
        kinds = {d["path"]: d["kind"] for d in r["textures_decoded"]}
        self.assertEqual(kinds, {"materials/bg.tex": "image", "materials/broken.tex": "unknown"})
        self.assertTrue((self.tmp / "out/_decoded/materials/bg.png").is_file())
        again = S.study(self.tmp / "out", self.tmp / "out")  # already unpacked folder: no unpack step
        self.assertNotIn("unpack", again)
        with self.assertRaises(FileNotFoundError):
            S.study(self.tmp / "nowhere", self.tmp / "o2")


if __name__ == "__main__":
    unittest.main()
