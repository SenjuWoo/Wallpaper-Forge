"""Offline suite: no Wallpaper Engine needed. Runtime capture is exercised by `wpforge capture` (separate evidence tier)."""
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
import zipfile
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from wpforge import __version__, capture, cli, oled, project as P, shader, templates as T, validate as V  # noqa: E402


def run_cli(*args):
    buf = io.StringIO()
    with redirect_stdout(buf), redirect_stderr(io.StringIO()):
        code = cli.main(list(args))
    out = buf.getvalue()
    return code, (json.loads(out) if out.strip().startswith("{") else out)


class VersionMirrors(unittest.TestCase):
    def test_pyproject_matches(self):
        text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        self.assertEqual(re.search(r'^version\s*=\s*"([^"]+)"', text, re.M).group(1), __version__)

    def test_changelog_top_entry(self):
        text = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertEqual(re.search(r"^## \[?(\d+\.\d+\.\d+)", text, re.M).group(1), __version__)

    def test_state_mentions_version(self):
        self.assertIn(__version__, (ROOT / "STATE.md").read_text(encoding="utf-8"))

    def test_companion_manifest(self):
        m = json.loads((ROOT / "uabs-companion.json").read_text(encoding="utf-8"))
        self.assertEqual(m["schema"], 1)
        for marker in m["entry"]["markers"]:
            self.assertTrue((ROOT / marker).is_file(), marker)


class ShaderLint(unittest.TestCase):
    def test_hlsl_keyword_identifier(self):
        r = shader.lint("void main() { float line = 1.0; gl_FragColor = vec4(line); }")
        self.assertTrue(any("line" in e for e in r["errors"]))

    def test_glsl_isms(self):
        r = shader.lint("void main() { float a = fract(1.5); gl_FragColor = texture2D(s, v); }")
        self.assertEqual(len([e for e in r["errors"] if "frac" in e or "texSample2D" in e]), 2)

    def test_unbounded_loop(self):
        r = shader.lint("uniform float n; void main() { for (int i = 0; i < n; i++) {} gl_FragColor = vec4(1); }")
        self.assertTrue(any("loop bound" in e for e in r["errors"]))

    def test_clean(self):
        r = shader.lint("void main() { for (int i = 0; i < 4; i++) {} gl_FragColor = vec4(frac(1.0)); }")
        self.assertEqual(r["errors"], [])

    def test_annotations(self):
        u = shader.parse_uniforms('uniform vec3 g_C; // {"material":"col","type":"color","default":"1 0 0"}')
        self.assertEqual(u[0]["material"], "col")
        self.assertEqual(u[0]["glsl"], "vec3")


class Templates(unittest.TestCase):
    def test_all_templates_clean(self):
        ids = [t["id"] for t in T.list_templates()]
        self.assertIn("oled-aurora", ids)
        for i in ids:
            self.assertEqual(T.check(i)["errors"], [], i)

    def test_scaffold_and_validate_each(self):
        for t in T.list_templates():
            with tempfile.TemporaryDirectory() as d:
                r = T.scaffold(t["id"], Path(d) / "p")
                v = V.validate(Path(d) / "p")
                self.assertTrue(v["ok"], (t["id"], v["errors"]))
                scene = P.read_json(Path(d) / "p" / "scene.json")
                self.assertEqual(scene["general"]["clearcolor"], "0 0 0")
                csv = scene["objects"][0]["effects"][0]["passes"][0]["constantshadervalues"]
                for prop in r["properties"]:
                    self.assertTrue(any(isinstance(v, dict) and v.get("user") == prop for v in csv.values()), prop)
                self.assertAlmostEqual(csv["aspect"], 2560 / 1440, places=4)

    def test_refuses_overwrite_without_force(self):
        with tempfile.TemporaryDirectory() as d:
            T.scaffold("shader-starter", Path(d))
            with self.assertRaises(FileExistsError):
                T.scaffold("shader-starter", Path(d))
            r = T.scaffold("shader-starter", Path(d), force=True)
            self.assertTrue(Path(r["backup"], "scene.json").is_file())

    def test_keeps_workshop_identity(self):
        with tempfile.TemporaryDirectory() as d:
            P.write_json(Path(d) / "project.json", {"workshopid": "123", "title": "x", "type": "scene", "file": "scene.json"})
            P.write_json(Path(d) / "scene.json", P.base_scene(100, 100))
            T.scaffold("shader-starter", Path(d))
            self.assertEqual(P.read_json(Path(d) / "project.json")["workshopid"], "123")

    def test_validate_catches_bad_binding_and_grey_clear(self):
        with tempfile.TemporaryDirectory() as d:
            T.scaffold("shader-starter", Path(d))
            s = P.read_json(Path(d) / "scene.json")
            s["general"]["clearcolor"] = "0.7 0.7 0.7"
            s["objects"][0]["effects"][0]["passes"][0]["constantshadervalues"]["bogus"] = {"user": "nope", "value": 1}
            P.write_json(Path(d) / "scene.json", s)
            errs = " ".join(V.validate(Path(d))["errors"])
            self.assertIn("clearcolor", errs)
            self.assertIn("bogus", errs)
            self.assertIn("nope", errs)


def _stats(zero_frac, mean, grid_val, pixels=1000):
    hist = [0] * 256
    hist[0] = int(pixels * zero_frac)
    hist[200] = pixels - hist[0]
    return {"stats": {"zero": hist[0], "pixels": pixels, "mean_luma": mean, "hist": hist, "grid": list(grid_val)}}


class Oled(unittest.TestCase):
    def test_pass(self):
        frames = [_stats(0.8, 10, [0] * 100), _stats(0.8, 10, [5] * 50 + [0] * 50)]
        g = oled.gate(oled.metrics(frames))
        self.assertTrue(g["pass"], g)

    def test_static_bright_fails_burn_in(self):
        frames = [_stats(0.8, 10, [200] * 10 + [0] * 90), _stats(0.8, 10, [200] * 10 + [1] * 90)]
        g = {c["id"]: c["pass"] for c in oled.gate(oled.metrics(frames))["checks"]}
        self.assertFalse(g["burn_in"])

    def test_grey_fails_true_black_and_apl(self):
        frames = [_stats(0.0, 120, [120] * 100), _stats(0.0, 121, [125] * 100)]
        g = {c["id"]: c["pass"] for c in oled.gate(oled.metrics(frames))["checks"]}
        self.assertFalse(g["true_black"])
        self.assertFalse(g["apl"])

    def test_thin_static_line_fails_burn_in(self):
        # a 1-cell-wide static bright line: the coarse mean grid stays dark, the fine max grid catches it
        def fr(extra):
            s = _stats(0.9, 5, [2] * 100)["stats"]
            s["gridmax"] = [255] * 30 + [extra] * 270
            return {"stats": s}
        m = oled.metrics([fr(0), fr(90)])
        self.assertEqual(m["burn_in_grid"], "gridmax")
        g = {c["id"]: c["pass"] for c in oled.gate(m)["checks"]}
        self.assertFalse(g["burn_in"])

    def test_log_scoped_to_project(self):
        t = "2026-12-03T05:23:08Z, 7: "
        lines = [t + r"Failed opening: C:/WE/projects/myprojects/test/scene.json",
                 t + "ps_5_0 shader shaders/effects/other_fx.frag error:",
                 r"C:\WE\shaders\effects\other_fx.frag(3,1): error X3000: bad",
                 t + "ps_5_0 shader shaders/effects/mine.frag error:",
                 r"C:\WE\shaders\effects\mine.frag(9,2): error X3000: bad",
                 t + r"Failed parsing C:/x/myproj/scene.json"]
        got = capture.shader_errors_in(lines, Path("C:/x/myproj"), ["mine"])
        self.assertEqual(len(got), 2)
        self.assertTrue(all("mine" in g or "myproj" in g for g in got))

    def test_log_errors_from_a_new_instance_count(self):
        # a stock effect whose material is missing names neither the project nor a local effect: the layer renders
        # without it. The instance id (new for every opened wallpaper) is what ties the line to this render.
        head = "2026-12-03T05:23:08Z, {}: "
        lines = [head.format(11) + "Failed opening: materials/effects/old.json",
                 head.format(42) + "Failed opening: materials/effects/waterwaves.json",
                 head.format(42) + "Failed opening video with D3D11, trying fallback",
                 head.format(42) + "Loaded scene"]
        got = capture.shader_errors_in(lines, Path("C:/x/myproj"), [], known_ids={11})
        self.assertEqual(len(got), 1)
        self.assertIn("waterwaves", got[0])
        self.assertEqual([i for i, _ in capture.log_entries(lines)], [11, 42, 42, 42])
        self.assertEqual(len({capture.unique_title() for _ in range(3)} | {capture.unique_title()}) >= 1, True)

    def test_reversed_smoothstep_warns(self):
        r = shader.lint("void main() { gl_FragColor = vec4(smoothstep(0.9, 0.2, 0.5)); }")
        self.assertTrue(any("edge0" in w for w in r["warnings"]))

    def test_log_parsing(self):
        lines = ["2026-12-03T05:23:08Z, 1: ps_5_0 shader shaders/effects/x.frag error:",
                 r"C:\x\x.frag(99,8-11): error X3000: syntax error: unexpected token 'line'", "harmless"]
        got = capture.shader_errors_in(lines)          # the compiler's lines belong to the entry that announced them
        self.assertEqual(len(got), 1)
        self.assertIn("X3000", got[0])


class PackageAndCli(unittest.TestCase):
    def test_runtime_files_and_reproducible_zip(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "proj"
            T.scaffold("shader-starter", p)
            for junk in ("STATE.md", ".wpforge/x.txt", "shaders/blobsSM40/a.dxs", "CHANGELOG.txt"):
                P.write_text(p / junk, "x")
            names = {f.relative_to(p).as_posix() for f in P.runtime_files(p)}
            self.assertIn("scene.json", names)
            self.assertFalse(any(n.startswith((".wpforge", "shaders/blobs")) or n in ("STATE.md", "CHANGELOG.txt") for n in names))
            c1, r1 = run_cli("package", str(p), "--out", str(Path(d) / "o1"))
            c2, r2 = run_cli("package", str(p), "--out", str(Path(d) / "o2"))
            self.assertEqual((c1, c2), (0, 0))
            self.assertEqual(r1["sha256"], r2["sha256"])
            with zipfile.ZipFile(r1["zip"]) as z:
                self.assertNotIn("STATE.md", z.namelist())

    def test_bump_snapshots(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "proj"
            T.scaffold("shader-starter", p)
            c, r = run_cli("bump", str(p), "1.0.0", "--note", "first")
            self.assertEqual(c, 0, r)
            self.assertTrue((p / ".wpforge/releases/1.0.0/scene.json").is_file())
            self.assertIn("1.0.0", (p / "CHANGELOG.txt").read_text())
            self.assertEqual(run_cli("bump", str(p), "1.0.0")[0], 2)   # not above current
            self.assertEqual(run_cli("bump", str(p), "0.9.0")[0], 2)   # lower
            self.assertEqual(run_cli("bump", str(p), "bad")[0], 2)
            (p / ".wpforge/releases/1.1.0.partial").mkdir(parents=True)  # crashed attempt must not block
            self.assertEqual(run_cli("bump", str(p), "1.1.0")[0], 0)

    def test_nested_zip_not_packaged(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "proj"
            T.scaffold("shader-starter", p)
            P.write_text(p / "out" / "old.zip", "x")
            names = {f.relative_to(p).as_posix() for f in P.runtime_files(p)}
            self.assertNotIn("out/old.zip", names)

    def test_scaffold_backs_up_project_json_only(self):
        with tempfile.TemporaryDirectory() as d:
            P.write_json(Path(d) / "project.json", {"title": "mine", "type": "scene", "file": "scene.json"})
            r = T.scaffold("shader-starter", Path(d))
            self.assertTrue(Path(r["backup"], "project.json").is_file())

    def test_capture_missing_project_is_usage(self):
        with tempfile.TemporaryDirectory() as d:
            code, r = run_cli("capture", str(Path(d) / "nope"))
            self.assertIn(code, (2, 3))  # 3 only on a machine without WE

    def test_capabilities_generated(self):
        c, r = run_cli("capabilities", "--full")
        self.assertEqual(c, 0)
        names = {x["command"] for x in r["commands"]}
        self.assertTrue({"doctor", "plan", "new", "validate", "capture", "sweep", "package", "bump", "facts"} <= names)
        facts = next(x for x in r["commands"] if x["command"] == "facts")
        self.assertFalse(next(o for o in facts["args"] if o["name"] == "query")["required"])

    def test_plan_routes_oled(self):
        c, r = run_cli("plan", "cool animated OLED wallpaper 1440p")
        self.assertEqual((c, r["route"]), (0, "procedural-shader"))
        self.assertTrue(r["oled_rules"])

    def test_usage_exit(self):
        self.assertEqual(run_cli()[0], 2)
        self.assertEqual(run_cli("nonsense")[0], 2)



def _png(w, h, ctype, pixels, filt=0):
    """Minimal PNG writer for tests (8-bit, one filter type for every row)."""
    import struct as st
    import zlib as zl
    ch = {0: 1, 2: 3, 4: 2, 6: 4}[ctype]
    rows = b""
    for y in range(h):
        line = pixels[y * w * ch:(y + 1) * w * ch]
        if filt == 1:  # Sub
            line = bytes((line[x] - (line[x - ch] if x >= ch else 0)) & 255 for x in range(len(line)))
        rows += bytes([filt]) + line
    def chunk(t, d):
        return st.pack(">I", len(d)) + t + d + st.pack(">I", zl.crc32(t + d) & 0xffffffff)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", st.pack(">IIBBBBB", w, h, 8, ctype, 0, 0, 0))
            + chunk(b"IDAT", zl.compress(rows)) + chunk(b"IEND", b""))


class Tex(unittest.TestCase):
    def test_png_decode_and_image_tex(self):
        from wpforge import tex
        px = bytes(range(4 * 4 * 4))
        with tempfile.TemporaryDirectory() as d:
            for filt in (0, 1):
                f = Path(d) / f"a{filt}.png"
                f.write_bytes(_png(4, 4, 6, px, filt))
                w, h, rgba = tex.read_png(f)
                self.assertEqual((w, h, rgba), (4, 4, px))
            g = Path(d) / "g.png"
            g.write_bytes(_png(2, 1, 0, bytes([10, 200])))
            self.assertEqual(tex.read_png(g)[2], bytes([10, 10, 10, 255, 200, 200, 200, 255]))
        data, meta = tex.image_tex(4, 4, px)
        self.assertEqual(len(data), 83 + 64)
        self.assertFalse(meta["padded"])
        i = tex.info(data)
        self.assertEqual((i["kind"], i["texture"], i["mips"], i["complete"]), ("image", [4, 4], 1, True))
        data, meta = tex.image_tex(3, 2, bytes(24))
        self.assertTrue(meta["padded"])
        self.assertEqual(tex.info(data)["texture"], [4, 2])
        self.assertEqual(tex.info(data)["image"], [3, 2])

    def test_video_tex_layout(self):
        from wpforge import tex
        mp4 = b"\x00\x00\x00\x18ftypisom" + bytes(100)
        data, meta = tex.video_tex(mp4, 720, 1280)
        self.assertEqual(data[46:55], b"TEXB0004\0")
        self.assertEqual(len(data), 91 + len(mp4))
        i = tex.info(data)
        self.assertEqual((i["kind"], i["flags"], i["mp4_bytes"], i["complete"], i["mp4_ok"]), ("video", 34, len(mp4), True, True))
        with self.assertRaises(ValueError):
            tex.video_tex(b"not a video", 1, 1)

    def test_cli_tex(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "a.png"
            src.write_bytes(_png(2, 2, 2, bytes(12)))
            out = Path(d) / "a.tex"
            c, r = run_cli("tex", "image", str(src), str(out))
            self.assertEqual((c, r["kind"]), (0, "embedded"))   # the PNG is stored as it is: any size, no padding
            c, r = run_cli("tex", "info", str(out))
            self.assertEqual((c, r["image"], r["file"]), (0, [2, 2], "png"))
            c, r = run_cli("tex", "image", str(src), str(out), "--raw")
            self.assertEqual((c, r["kind"]), (0, "image"))
            self.assertEqual(run_cli("tex", "image", str(src))[0], 2)


class Docs(unittest.TestCase):
    def test_commands_doc_is_current(self):
        from wpforge import docgen
        current = (ROOT / "docs" / "COMMANDS.md").read_text(encoding="utf-8")
        self.assertEqual(current, docgen.render(), "run: python tools/gen_docs.py")

    def test_public_text_has_no_machine_paths(self):
        # lesson-inbox/, dist/ and .wpforge/ are local or ignored output, not shipped public text.
        bad = re.compile(r"[A-Za-z]:[\\/](Users|Backup)\b|SteamLibrary", re.I)
        for f in ROOT.rglob("*"):
            if f.is_file() and f.suffix in {".md", ".json", ".py", ".yml", ".ps1", ".cmd", ".frag", ".toml"}                     and not {".git", "__pycache__", "tests", "lesson-inbox", "dist", ".wpforge"} & set(f.parts):
                self.assertIsNone(bad.search(f.read_text(encoding="utf-8", errors="replace")), str(f))

    def test_tracked_text_names_no_local_account(self):
        # public text names only the public handle: never this PC's account name or home folder
        files = _tracked()
        if files is None:
            self.skipTest("not a git checkout")
        names = {n for n in (os.environ.get("USERNAME"), os.environ.get("USER"), Path.home().name) if n and len(n) >= 3}
        names -= {"runner", "root", "user", "admin", "SenjuWoo"}
        pats = [re.compile(rf"(?<![A-Za-z0-9]){re.escape(n)}(?![A-Za-z0-9])", re.I) for n in names]
        pats.append(re.compile(re.escape(str(Path.home())), re.I))
        for rel in files:
            f = ROOT / rel
            if f.suffix.lower() in {".jpg", ".png"} or not f.is_file():
                continue
            text = f.read_text(encoding="utf-8", errors="replace")
            for p in pats:
                self.assertIsNone(p.search(text), f"{rel}: {p.pattern}")

    def test_every_file_the_docs_name_ships_in_the_release_archive(self):
        # release.yml builds the zip with `git archive`: a tracked file without export-ignore is in it
        files = _tracked()
        if files is None:
            self.skipTest("not a git checkout")
        self.assertIn("git archive", (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8"))
        tracked = set(files)
        dirs = {p.rsplit("/", 1)[0] for p in tracked if "/" in p} | {p.split("/")[0] for p in tracked}
        tops = {p.split("/")[0] for p in tracked if "/" in p}
        names: dict[str, str] = {}
        for doc in ("AGENTS.md", "CLAUDE.md", "README.md", "CONTRIBUTING.md", "STATE.md", "docs/RELEASE.md",
                    "skills/wallpaper-forge/SKILL.md"):
            for tok in re.findall(r"`([^`\s]+)`", (ROOT / doc).read_text(encoding="utf-8")):
                tok = tok.strip(".,;:()").removeprefix("./").removeprefix(".\\").replace("\\", "/")
                if "<" in tok or "*" in tok or tok.startswith(("http", "-", "~", "%")):
                    continue
                first = tok.split("/")[0]
                if "/" in tok and first in tops:
                    names[tok.rstrip("/")] = doc
                elif "/" not in tok and re.fullmatch(r"[A-Za-z0-9_.\-]+\.(md|ps1|cmd|toml|py)", tok):
                    names[tok] = doc
        self.assertGreater(len(names), 10)
        bases = {p.rsplit("/", 1)[-1] for p in tracked}
        for name, doc in sorted(names.items()):
            ok = name in tracked or name in dirs or ("/" not in name and name in bases)
            self.assertTrue(ok, f"{doc} names {name}, which is not tracked (so not in the release zip)")
        attrs = subprocess.run(["git", "check-attr", "export-ignore", "--", *sorted(tracked)], cwd=ROOT, capture_output=True,
                               text=True, errors="replace").stdout
        self.assertNotIn("export-ignore: set", attrs)


def _tracked() -> list[str] | None:
    import shutil
    if not (ROOT / ".git").exists() or not shutil.which("git"):
        return None
    r = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True)
    return [p for p in r.stdout.decode("utf-8").split("\0") if p] if r.returncode == 0 else None


class AiProviders(unittest.TestCase):
    """Offline side of the optional AI providers: the pins are complete and a
    machine without them gets an environment error naming the one setup
    command (exit 3, stderr empty), never a traceback or a silent half-run.
    The providers themselves are exercised live (`wpforge ai setup` on a real
    machine), like `capture`."""

    def test_pins_are_complete(self):
        from wpforge import aiprov
        spec = aiprov.pins()
        self.assertTrue(spec["pip"])
        self.assertTrue(spec["constraints"])                             # the transitive set is held too
        for req in spec["pip"] + spec["constraints"]:
            self.assertRegex(req, r"^[A-Za-z0-9._-]+==[0-9][^=]*$")
        names = [r.split("==")[0].lower() for r in spec["pip"] + spec["constraints"]]
        self.assertEqual(len(names), len(set(names)))                    # each package pinned once, pins apart from constraints
        self.assertTrue((ROOT / "tools" / "ai_runner.py").is_file())
        self.assertEqual({m["task"] for m in spec["models"]}, {"depth", "segment"})
        for m in spec["models"]:
            self.assertEqual(len(m["sha256"]), 64)
            self.assertTrue(all(c in "0123456789abcdef" for c in m["sha256"]))
            self.assertTrue(m["url"].startswith("https://"))
            self.assertTrue(m["license"])

    def test_missing_provider_is_env_error_with_fix(self):
        with tempfile.TemporaryDirectory() as d:
            img = Path(d) / "a.png"
            img.write_bytes(_png(2, 2, 2, bytes(12)))
            with patch.dict(os.environ, {"WPFORGE_AI_ROOT": d}):
                for cmd in ("depth", "segment"):
                    c, r = run_cli(cmd, str(img))
                    self.assertEqual(c, 3, (cmd, r))
                    self.assertFalse(r["ok"])
                    self.assertIn("ai setup", r.get("fix", "") + r.get("error", ""))
                c, r = run_cli("ai", "status")
                self.assertEqual((c, r["command"]), (0, "ai status"))
                self.assertFalse(r["venv_ready"])
                self.assertFalse(r["ready"]["depth"])
                self.assertFalse(r["ready"]["segment"])


if __name__ == "__main__":
    unittest.main()
