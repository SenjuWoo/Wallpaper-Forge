"""The command-line contract: what a caller (a model, a script, CI) can rely on whatever the command does.

One JSON object on stdout, nothing on stderr, usage errors that carry their own fix, readers that name the damaged file,
a launcher nothing in the working folder can hijack, and a cache that keeps the current and the previous copy.
"""
import io
import json
import os
import shlex
import subprocess
import sys
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

from test_forge import run_cli  # noqa: E402
from wpforge import cli, project as P, templates as T, tex, we  # noqa: E402

LAUNCH = [sys.executable, "-I", "-S", "-c",
          "import os,sys;sys.path.insert(0,os.path.join(os.environ['WPFORGE_ROOT'],'src'));"
          "from wpforge.cli import main;sys.exit(main())"]


def launch(*args, cwd=None):
    """Run the forge the way wpforge.cmd does: isolated interpreter, pipes for stdout and stderr."""
    env = {**os.environ, "WPFORGE_ROOT": str(ROOT)}
    return subprocess.run([*LAUNCH, *args], cwd=cwd, env=env, capture_output=True, timeout=120)


class Usage(unittest.TestCase):
    def test_every_command_has_an_example_that_parses(self):
        parser = cli.build_parser()
        names = [c["command"] for c in run_cli("capabilities", "--brief")[1]["commands"]]
        self.assertEqual(sorted(names), sorted(cli.EXAMPLES))
        for name in names:
            argv = shlex.split(cli.EXAMPLES[name])
            self.assertEqual(argv[:2], ["wpforge", name], name)
            self.assertEqual(parser.parse_args(argv[1:]).cmd, name)

    def test_usage_error_is_json_with_the_fix(self):
        code, r = run_cli("validate")
        self.assertEqual(code, 2)
        self.assertFalse(r["ok"])
        self.assertIn("usage", r)
        self.assertEqual(r["example"], cli.EXAMPLES["validate"])

    def test_unknown_command_names_the_nearest(self):
        code, r = run_cli("captur", "x")
        self.assertEqual(code, 2)
        self.assertIn("capture", r["did_you_mean"])
        code, r = run_cli("zzzzzz")
        self.assertEqual(code, 2)
        self.assertNotIn("commands", r)              # a pointer to the list, never the list itself
        self.assertEqual(r["next"], "wpforge capabilities")
        self.assertTrue(r["fix"])
        code, r = run_cli("captur", "x")
        self.assertEqual(r["next"], "wpforge capabilities capture")       # names the subcommand, not the whole listing

    def test_usage_error_envelope_on_the_real_process(self):
        """--json usage error: one JSON object on stdout, stderr empty, exit 2, with error, fix and next."""
        for argv in (("validate", "--json"), ("capture", "--frames", "x", "p", "--json"), ("bogus", "--json"), ("--json",),
                     ("facts", "--nope", "--json"), ("tex", "image", "missing.png", "--json")):
            r = launch(*argv)
            self.assertEqual(r.returncode, 2, (argv, r.stdout[-300:]))
            self.assertEqual(r.stderr, b"", argv)
            out = json.loads(r.stdout.decode("utf-8"))
            for k in ("error", "fix", "next"):
                self.assertTrue(out.get(k), (argv, k, out))
            self.assertTrue(out["next"].startswith("wpforge capabilities"), out["next"])
            self.assertNotIn("\n", r.stdout.decode("utf-8").strip())     # compact when stdout is a pipe

    def test_missing_project_is_a_usage_error_that_says_where_it_looked(self):
        code, r = run_cli("validate", "no-such-project-anywhere")
        self.assertEqual(code, 2, r)
        self.assertTrue(r["tried"])
        self.assertIn("fix", r)

    def test_capabilities_brief_by_default_and_single_command(self):
        full = run_cli("capabilities", "--full")[1]
        brief = run_cli("capabilities")[1]
        self.assertEqual(brief, run_cli("capabilities", "--brief")[1])      # --brief stays accepted: same listing
        self.assertTrue(all(c["args"] for c in full["commands"] if c["command"] == "capture"))
        self.assertTrue(all("args" not in c for c in brief["commands"]))
        self.assertLess(len(json.dumps(brief)) * 3, len(json.dumps(full)))
        code, one = run_cli("capabilities", "capture")
        self.assertEqual(code, 0)
        self.assertEqual([c["command"] for c in one["commands"]], ["capture"])
        self.assertTrue(one["commands"][0]["args"])
        self.assertEqual(run_cli("capabilities", "nope")[0], 2)

    def test_examples_are_on_demand_not_in_default_listings_or_help(self):
        for argv in (("capabilities",), ("capabilities", "--brief")):
            _, listing = run_cli(*argv)
            self.assertTrue(all("example" not in c for c in listing["commands"]), argv)
        _, with_examples = run_cli("capabilities", "--brief", "--examples")
        self.assertEqual({c["command"] for c in with_examples["commands"]}, set(cli.EXAMPLES))
        self.assertTrue(all(c["example"] for c in with_examples["commands"]))
        _, one = run_cli("capabilities", "validate")
        self.assertEqual(one["commands"][0]["example"], cli.EXAMPLES["validate"])
        parser = cli.build_parser()
        sub = next(a for a in parser._actions if getattr(a, "choices", None) and "validate" in a.choices)
        text = sub.choices["validate"].format_help()
        self.assertNotIn(cli.EXAMPLES["validate"], text)   # --help points at the example, never prints the worked call
        self.assertIn("capabilities validate", text)

    def test_plan_offers_directions_once_and_a_motion_rubric(self):
        _, r = run_cli("plan", "make this picture of a girl alive")
        self.assertEqual(r["route"], "image-scene")
        self.assertTrue(2 <= len(r["confirm_once"]["options"]) <= 4)
        self.assertTrue(any("jiggle" in line for line in r["motion_rubric"]))

    def test_plan_reads_the_request_and_every_other_route_is_one_command_away(self):
        """A request without a route word (snow, a dragon) went to the shader route, and `alternatives` could not be opened."""
        for ask, route, recipes in (
                ("snow falling on a cabin", "image-scene", {"snow"}),
                ("girl breathing with jiggling breasts, rain on her hair, click her", "image-scene",
                 {"breathing", "hanging-mass-swing", "rain", "hair-sway", "poke"}),
                ("clock that reacts to music with neon lines", "interactive-scene", {"hud-clock"}),
                ("galaxy with stars, oled", "procedural-shader", set()),
                ("a true black oled design with moving lines", "procedural-shader", set()),
                ("my wallpaper is black", "troubleshoot", set()),
                ("improve the workshop scene I subscribed to", "study-edit", set())):
            _, r = run_cli("plan", ask)
            self.assertEqual(r["route"], route, ask)
            self.assertLessEqual(recipes, {x["id"] for x in r["recipes"]}, ask)
            self.assertNotIn("guess", r, ask)
        _, r = run_cli("plan", "a wallpaper of a dragon")                       # nothing to go on: says so, lists the rest
        self.assertTrue(r["guess"])
        self.assertGreater(len(r["other_routes"]), 4)
        import shlex
        for other in r["other_routes"]:
            code, o = run_cli(*shlex.split(other["steps"])[1:])
            self.assertEqual((code, o["route"]), (0, other["route"]))
        code, r = run_cli("plan", "x", "--route", "nope")
        self.assertEqual(code, 2)
        self.assertIn("image-scene", r["routes"])


class Launcher(unittest.TestCase):
    def test_a_module_in_the_working_folder_cannot_run_inside_the_forge(self):
        with tempfile.TemporaryDirectory() as d:
            for name in ("json.py", "argparse.py", "wpforge.py"):
                (Path(d) / name).write_text("raise SystemExit('hijacked')\n")
            r = launch("verify", "--quick", cwd=d)
            self.assertEqual(r.returncode, 0, r.stdout[-400:] + r.stderr[-400:])
            self.assertTrue(json.loads(r.stdout)["ok"])
            self.assertEqual(r.stderr, b"")

    def test_output_is_utf8_whatever_the_console_code_page(self):
        with tempfile.TemporaryDirectory() as d:
            target = Path(d) / "壁紙 – señal"
            r = launch("new", "demo", "--into", str(target))
            self.assertEqual(r.returncode, 0, r.stderr[-400:])
            self.assertEqual(r.stderr, b"")
            out = json.loads(r.stdout.decode("utf-8"))
            self.assertTrue(Path(out["project"]).is_dir(), out["project"])
            r = launch("validate", str(target))
            self.assertEqual(r.returncode, 0, r.stdout[-400:])


class Readers(unittest.TestCase):
    def test_damaged_pictures_and_textures_name_the_file(self):
        with tempfile.TemporaryDirectory() as d:
            for i, blob in enumerate((b"", b"\x89PNG\r\n\x1a\n", b"\x89PNG\r\n\x1a\n" + b"\x00" * 40, b"not a png at all")):
                f = Path(d) / f"bad{i}.png"
                f.write_bytes(blob)
                with self.assertRaises(ValueError) as cm:
                    tex.read_png(f)
                self.assertIn(f.name, str(cm.exception))
            code, r = run_cli("new", "x", "--into", str(Path(d) / "p"), "--image", str(Path(d) / "bad2.png"))
            self.assertEqual(code, 1, r)
            self.assertIn("bad2.png", r["error"])
            import struct
            import zlib

            def chunk(t, body):
                return struct.pack(">I", len(body)) + t + body + struct.pack(">I", zlib.crc32(t + body))

            good = (bytes([0x89]) + b"PNG" + bytes([13, 10, 26, 10]) + chunk(b"IHDR", struct.pack(">IIBBBBB", 4, 4, 8, 6, 0, 0, 0))
                    + chunk(b"IDAT", zlib.compress(bytes(68))) + chunk(b"IEND", b""))
            (Path(d) / "good.png").write_bytes(good)
            self.assertEqual(tex.picture(Path(d) / "good.png")[1:], ("png", 4, 4))
            (Path(d) / "cut.png").write_bytes(good[:-20])              # header intact, pixels cut off
            code, r = run_cli("new", "x", "--into", str(Path(d) / "q"), "--image", str(Path(d) / "cut.png"))
            self.assertEqual(code, 1, r)
            self.assertIn("cut.png", r["error"])
            junk = Path(d) / "junk.tex"
            junk.write_bytes(b"garbage")
            code, r = run_cli("tex", "info", str(junk))
            self.assertEqual((code, r["ok"]), (1, False))
        code, r = run_cli()
        self.assertEqual(code, 2)
        self.assertEqual(r["next"], "wpforge capabilities")
        for n in (0, 3, 8, 20, 60):
            self.assertEqual(tex.info(b"TEXV0005\x00TEXI0001\x00"[:n] if n < 18 else b"TEXV0005\x00TEXI0001\x00" + b"\x01" * (n - 18))["kind"], "unknown")


class Package(unittest.TestCase):
    def test_an_archive_that_would_not_load_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "proj"
            T.scaffold("shader-starter", p)
            out = Path(d) / "out"
            code, r = run_cli("package", str(p), "--out", str(out), "--exclude", "shaders/*")
            self.assertEqual(code, 1, r)
            self.assertTrue(r["validate"]["errors"])
            self.assertIn("fix", r)
            self.assertEqual(list(out.glob("*.zip")), [])       # no broken zip left behind
            code, r = run_cli("package", str(p), "--out", str(out))
            self.assertEqual(code, 0, r)
            with zipfile.ZipFile(r["zip"]) as z:
                self.assertIn("scene.json", z.namelist())


class Prune(unittest.TestCase):
    def test_bump_keeps_the_current_and_the_previous_release(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "proj"
            T.scaffold("shader-starter", p)
            for v in ("1.0.0", "1.0.1", "1.1.0", "1.10.0"):
                code, r = run_cli("bump", str(p), v)
                self.assertEqual(code, 0, r)
            self.assertEqual(sorted(q.name for q in (p / ".wpforge/releases").iterdir()), ["1.1.0", "1.10.0"])
            self.assertEqual(r["rollback"], "1.1.0")

    def test_only_the_forge_cache_is_ever_pruned(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "proj"
            for name in ("a", "b", "c"):
                P.write_text(p / "mine" / name / "f.txt", "x")
                P.write_text(p / ".wpforge" / "backup-textures" / name / "f.txt", "x")
                P.write_text(p / ".wpforge" / f"backup-2026010{ord(name) - 96}-000000" / "f.txt", "x")
            self.assertEqual(P.prune(p / "mine", 1), [])
            self.assertEqual(len(list((p / "mine").iterdir())), 3)
            removed = P.prune(p / ".wpforge", 2, "backup-[0-9]*")
            self.assertEqual(removed, [".wpforge/backup-20260101-000000"] if removed and "/" in removed[0] else removed)
            left = sorted(q.name for q in (p / ".wpforge").iterdir())
            self.assertEqual(left, ["backup-20260102-000000", "backup-20260103-000000", "backup-textures"])
            self.assertEqual(len(list((p / ".wpforge/backup-textures").iterdir())), 3)


class Engine(unittest.TestCase):
    def test_log_tail_survives_a_restarted_engine(self):
        with tempfile.TemporaryDirectory() as d:
            log = Path(d) / "log.txt"
            log.write_bytes(b"old line\nfresh error\n")
            inst = we.WEInstall(d, "0", None, d, d, str(log))
            self.assertEqual(we.log_tail_since(inst, 9), ["fresh error"])
            self.assertEqual(we.log_tail_since(inst, 5000), ["old line", "fresh error"])   # shorter than before: a new log

    def test_install_is_found_in_a_library_only_the_registry_knows(self):
        with tempfile.TemporaryDirectory() as d:
            steam, lib = Path(d) / "Steam", Path(d) / "Games Library"
            root = lib / "steamapps/common/wallpaper_engine"
            (root / "assets").mkdir(parents=True)
            (root / "wallpaper64.exe").write_bytes(b"MZ")
            (root / "version.json").write_text('{"version": "9.9.9"}')
            (steam / "steamapps").mkdir(parents=True)
            (steam / "steamapps/libraryfolders.vdf").write_text(
                '"libraryfolders"\n{\n "0"\n {\n  "path"  "%s"\n }\n}\n' % str(lib).replace("\\", "\\\\"))
            saved = we._registry_steam, we.DEFAULT_STEAM, os.environ.pop("WE_INSTALL_PATH", None)
            we._registry_steam, we.DEFAULT_STEAM = (lambda: [steam]), []
            we._found.clear()
            try:
                inst = we.find_install()
                self.assertIsNotNone(inst)
                self.assertEqual(Path(inst.root), root)
                self.assertEqual(inst.version, "9.9.9")
            finally:
                we._registry_steam, we.DEFAULT_STEAM = saved[0], saved[1]
                if saved[2] is not None:
                    os.environ["WE_INSTALL_PATH"] = saved[2]
                we._found.clear()


class Verify(unittest.TestCase):
    def test_quick_verify_reports_checks_and_an_empty_failure_list(self):
        code, r = run_cli("verify", "--quick")
        self.assertEqual(code, 0, r)
        self.assertEqual(r["failures"], [])
        self.assertEqual(r["mode"], "quick")
        self.assertTrue(r["checks"])

    def test_release_paperwork_is_a_pure_function_of_the_archive(self):
        sys.path.insert(0, str(ROOT / "tools"))
        import release_manifest as rm
        with tempfile.TemporaryDirectory() as d:
            z = Path(d) / "a.zip"
            with zipfile.ZipFile(z, "w") as f:
                f.writestr("wallpaper-forge/b.txt", "two")
                f.writestr("wallpaper-forge/a.txt", "one")
            outs = []
            for sub in ("o1", "o2"):
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(rm.main([str(z), str(Path(d) / sub), "--tag", "v1", "--commit", "abc"]), 0)
                outs.append(((Path(d) / sub / "MANIFEST.json").read_bytes(), (Path(d) / sub / "RECEIPT.json").read_bytes()))
            self.assertEqual(outs[0], outs[1])
            man = json.loads(outs[0][0])
            self.assertEqual([f["path"] for f in man["files"]], ["wallpaper-forge/a.txt", "wallpaper-forge/b.txt"])
            self.assertEqual(json.loads(outs[0][1])["commit"], "abc")


class Regressions07(unittest.TestCase):
    """Defects reproduced in the 0.7.0 audit; each test failed on 0.6.0."""

    def setUp(self):
        sys.path.insert(0, str(ROOT / "tests"))
        from test_scene import new_project
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)
        self.proj = new_project(self.d)

    def tearDown(self):
        self.tmp.cleanup()

    def scene(self):
        return json.loads((self.proj / "scene.json").read_text(encoding="utf-8"))

    def test_set_layer_angle_is_stored_in_radians(self):
        code, r = run_cli("set-layer", str(self.proj), "picture", "--angle", "90")
        self.assertEqual(code, 0, r)
        self.assertEqual(r["angle"], 90.0)
        self.assertAlmostEqual(float(self.scene()["objects"][0]["angles"].split()[2]), 1.5708, places=4)

    def test_study_reports_rotation_in_degrees(self):
        from wpforge import study
        self.assertEqual(run_cli("set-layer", str(self.proj), "picture", "--angle", "-30")[0], 0)
        layer = study.summarize(self.proj)["layers"][0]
        self.assertEqual(layer["angles_deg"], [0.0, 0.0, -30.0])

    def test_zero_or_negative_numbers_are_usage_errors(self):
        for argv in (("sweep", str(self.proj), "--frames", "0"), ("capture", str(self.proj), "--wait", "-1"),
                     ("sweep", str(self.proj), "--period", "0"), ("grid", str(self.proj), "--step", "0"),
                     ("mask", str(self.proj), "m", "--size", "2"), ("capture", str(self.proj), "--frames", "x"),
                     ("add-light", str(self.proj), "--size", "inf"), ("sweep", str(self.proj), "--period", "nan")):
            code, r = run_cli(*argv)
            self.assertEqual(code, 2, (argv, r))
            self.assertNotIn("report", r)                      # never "this is a forge defect"

    def test_grid_without_an_image_layer_is_a_usage_error(self):
        p2 = self.d / "p2"
        self.assertEqual(run_cli("new", "p2", "--into", str(p2))[0], 0)
        code, r = run_cli("grid", str(p2))
        self.assertEqual(code, 2, r)
        self.assertIn("no image layer", r["error"])

    def test_validate_names_missing_sound_and_font_files(self):
        from wpforge import scene as S
        (self.d / "a.ogg").write_bytes(b"OggS" + bytes(60))
        S.add_sound(self.proj, self.d / "a.ogg")
        (self.d / "f.ttf").write_bytes(b"TTF0" + bytes(60))
        S.add_text(self.proj, None, "hi", font=str(self.d / "f.ttf"))
        self.assertEqual(run_cli("validate", str(self.proj))[0], 0)
        (self.proj / "sounds" / "a.ogg").unlink()
        (self.proj / "fonts" / "f.ttf").unlink()
        r = run_cli("validate", str(self.proj))[1]
        text = " ".join(r["errors"] + r["warnings"])
        self.assertIn("sound sounds/a.ogg missing", text)
        self.assertIn("font fonts/f.ttf missing", text)

    def test_dead_user_bindings_are_reported_in_both_forms(self):
        sc = self.scene()
        sc["objects"][0]["visible"] = {"user": "gone", "value": True}
        sc["objects"][0]["alpha"] = {"user": {"name": "gone2", "condition": "1"}, "value": 1.0}
        P.write_json(self.proj / "scene.json", sc)
        code, r = run_cli("validate", str(self.proj))
        self.assertEqual(code, 0, r)                           # the engine falls back to the start value: a warning
        self.assertTrue(any("'gone'" in w for w in r["warnings"]) and any("'gone2'" in w for w in r["warnings"]), r)
        sc["objects"][0]["alpha"] = {"user": ["not", "a", "key"], "value": 1.0}   # malformed: no crash, no binding
        P.write_json(self.proj / "scene.json", sc)
        self.assertEqual(run_cli("validate", str(self.proj))[0], 0)

    def test_review_reads_a_script_bound_scale(self):
        self.assertEqual(run_cli("add-script", str(self.proj), "picture", "scale", "pulse")[0], 0)
        r = run_cli("review", str(self.proj))[1]
        self.assertTrue(next(c for c in r["checks"] if c["id"] == "picture")["pass"], r)

    def test_log_head_is_kept_when_read_from_the_start(self):
        log = self.d / "log.txt"
        log.write_bytes(b"2026-01-01T00:00:00Z, 7: first\nsecond\n")
        inst = we.WEInstall(str(self.d), "0", None, str(self.d), str(self.d), str(log))
        self.assertEqual(we.log_tail_before(inst, log.stat().st_size)[0], "2026-01-01T00:00:00Z, 7: first")

    def test_capture_helper_timeout_is_reported_and_the_window_closed(self):
        import subprocess
        from unittest import mock
        from wpforge import capture as C
        log = self.d / "log.txt"
        log.write_text("", encoding="utf-8")
        inst = we.WEInstall(str(self.d), "0", "we.exe", str(self.d), str(self.d), str(log))

        def boom(*a, **k):
            raise subprocess.TimeoutExpired("powershell", 5)
        with mock.patch.object(C.we, "is_running", return_value=True), mock.patch.object(C, "run_powershell", boom), \
                mock.patch.object(C, "close_window", return_value=True) as closer:
            r = C._capture(inst, self.proj, self.proj / "project.json", self.d / "out", 1, 0, 0, 64, 64, "wpf-t", True, 5, 5)
        self.assertFalse(r["ok"])
        self.assertTrue(r["closed"])
        self.assertIn("5 s budget", r["error"])
        closer.assert_called_once_with("wpf-t")

    def test_atomic_replace_rides_out_a_briefly_held_file(self):
        from unittest import mock
        src, dst = self.d / "a.tmp", self.d / "a.json"
        src.write_text("x", encoding="utf-8")
        real, calls = Path.replace, []

        def flaky(self_, target):
            calls.append(1)
            if len(calls) < 3:
                raise PermissionError(32, "being used by another process")
            return real(self_, target)
        with mock.patch.object(Path, "replace", flaky), mock.patch("time.sleep"):
            P.replace(src, dst)
        self.assertEqual((dst.read_text(encoding="utf-8"), len(calls)), ("x", 3))
        with mock.patch.object(Path, "replace", side_effect=PermissionError(32, "held")), mock.patch("time.sleep"):
            with self.assertRaises(PermissionError):
                P.replace(dst, src)

    def test_ai_setup_names_the_interpreter_floor_before_any_download(self):
        from unittest import mock
        from wpforge import aiprov
        from wpforge.core import CliError, EXIT_ENV
        spec = {**aiprov.pins(), "python_min": "99.0"}
        root = self.d / "ai"
        with mock.patch.object(aiprov, "pins", return_value=spec):
            with self.assertRaises(CliError) as cm:
                aiprov.setup(root)
        self.assertEqual(cm.exception.code, EXIT_ENV)
        self.assertIn("99.0", str(cm.exception))
        self.assertFalse(root.exists())                        # nothing created, nothing downloaded
        self.assertEqual(aiprov.pins()["python_min"], "3.12")

    def test_gpu_probe_stops_when_the_helper_raises(self):
        from unittest import mock
        from wpforge import capture as C
        log = self.d / "log.txt"
        log.write_text("", encoding="utf-8")
        inst = we.WEInstall(str(self.d), "0", "we.exe", str(self.d), str(self.d), str(log))
        stops = []
        with mock.patch.object(C.we, "is_running", return_value=True), \
                mock.patch.object(C, "run_powershell", side_effect=OSError("powershell vanished")), \
                mock.patch.object(C.GpuProbe, "stop", lambda self_: stops.append(1)):
            with self.assertRaises(OSError):
                C._capture(inst, self.proj, self.proj / "project.json", self.d / "out", 1, 0, 0, 64, 64, "wpf-t", True, 5, 5)
        self.assertEqual(stops, [1])

    def test_gpu_probe_reports_idle_and_delta_or_says_why_not(self):
        from unittest import mock
        from wpforge import capture as C
        with mock.patch.dict(os.environ, {"WPFORGE_NVIDIA_SMI": ""}), mock.patch("shutil.which", return_value=None):
            g = C.GpuProbe()
            g.start(); g.stop()
            self.assertEqual(g.report()["available"], False)
        self.assertEqual(C.GpuProbe._parse("0, NVIDIA GeForce RTX 4080 SUPER, 7, 1830"), ("NVIDIA GeForce RTX 4080 SUPER", 7.0, 1830.0))
        self.assertIsNone(C.GpuProbe._parse("1, Other, 5, 10"))
        self.assertIsNone(C.GpuProbe._parse("0, X, [N/A], 10"))
        g = C.GpuProbe()
        g.exe, g.idle, g.samples = "nvidia-smi", ("G", 5.0, 1000.0), [("G", 20.0, 1100.0), ("G", 40.0, 1300.0)]
        r = g.report()
        self.assertEqual(r["during"], {"util_mean_pct": 30.0, "util_peak_pct": 40.0, "mem_peak_mb": 1300.0})
        self.assertEqual(r["delta"], {"util_mean_pct": 25.0, "mem_peak_mb": 300})
        self.assertIn("machine-wide", r["scope"])

    def test_add_script_warns_on_out_of_range_options_and_rejects_unknown_ones(self):
        code, r = run_cli("add-script", str(self.proj), "picture", "origin", "bob", "--set", "seconds=0", "--set", "distance=nan")
        self.assertEqual(code, 0, r)
        self.assertTrue(any("seconds=0" in w and "0.2..120" in w for w in r["warnings"]), r["warnings"])
        self.assertTrue(any("distance='nan'" in w for w in r["warnings"]), r["warnings"])
        code, r = run_cli("add-script", str(self.proj), "picture", "origin", "drag", "--set", "foo=1")   # drag has no options
        self.assertEqual(code, 1, r)                                  # same exit as any other unknown option
        self.assertIn("no option 'foo'", r["error"])

    def test_audio_on_scale_gets_scale_defaults_unless_given(self):
        code, r = run_cli("add-script", str(self.proj), "picture", "scale", "audio")
        self.assertEqual(code, 0, r)
        self.assertEqual(r["defaults_applied"], {"low": 1, "high": 1.2})
        self.assertEqual(self.scene()["objects"][0]["scale"]["scriptproperties"], {"low": 1, "high": 1.2})
        code, r = run_cli("add-script", str(self.proj), "picture", "scale", "audio", "--set", "low=0.9")
        self.assertEqual((r["defaults_applied"], r["options"]), ({"high": 1.2}, {"high": 1.2, "low": 0.9}))
        code, r = run_cli("add-script", str(self.proj), "picture", "alpha", "audio")
        self.assertEqual(r["defaults_applied"], {})

    @unittest.skipUnless(__import__("shutil").which("node"), "node not on PATH")
    def test_library_scripts_stay_finite_with_hostile_options(self):
        def run(script, opts, start, frames=120, later=None):
            argv = ["node", str(ROOT / "tests" / "script_harness.js"), str(ROOT / "data" / "scripts" / f"{script}.js"),
                    json.dumps(opts), start, str(frames)] + ([json.dumps(later)] if later else [])
            p = subprocess.run(argv, capture_output=True, text=True, timeout=60)
            self.assertEqual(p.returncode, 0, p.stderr)
            return json.loads(p.stdout)["values"]

        def finite(vals):
            flat = [x for v in vals for x in (v if isinstance(v, list) else [v])]
            return all(isinstance(x, (int, float)) and x == x and abs(x) != float("inf") for x in flat)

        for script, start in (("bob", "vec3"), ("sway", "vec3"), ("pulse", "number")):
            self.assertTrue(finite(run(script, {"seconds": 0}, start)), script)
        # a fractional band used to make `level` NaN for good: it feeds back into itself
        self.assertTrue(finite(run("audio", {"band": 1.5}, "number", later={"band": 1})))
        self.assertTrue(finite(run("audio", {"band": "x", "smooth": -3}, "vec3")))
        # `wander` is pixels per second from the first frame, not 1.166x until the first click
        vals = run("click-target", {"wander": 100, "margin": 0}, "vec3", frames=60)
        moved = ((vals[-1][0] - 50000) ** 2 + (vals[-1][1] - 50000) ** 2) ** 0.5
        self.assertAlmostEqual(moved, 100.0, delta=0.5)

    def test_plan_merges_the_shared_motion_rubric_into_interactive_scenes(self):
        code, r = run_cli("plan", "interactive wallpaper with cursor click reactions")
        self.assertEqual((code, r["route"]), (0, "interactive-scene"))
        labels = [line.split(":", 1)[0] for line in r["motion_rubric"]]
        self.assertEqual(len(labels), len(set(labels)))
        for want in ("amplitude", "attachment", "settle", "response", "idle", "proof"):
            self.assertIn(want, labels)
        self.assertIn("cursor, click and audio", r["motion_rubric"][-1])     # its own proof line wins over the shared one

    def test_bundle_path_is_read_from_either_machine_map_form(self):
        from wpforge import capture as C
        for line in (r"- This bundle: Z:\B\U", r"- This bundle (<bundle> below): Z:\B\U"):
            self.assertEqual(C.BUNDLE_LINE.search("x\n" + line + "\n").group(1), r"Z:\B\U")


class AgentSurface(unittest.TestCase):
    CEILING = 8 * 1024

    def raw(self, *argv) -> bytes:
        buf = io.StringIO()
        with redirect_stdout(buf):
            cli.main(list(argv))
        return buf.getvalue().encode("utf-8")

    def test_default_listings_stay_under_the_byte_ceiling(self):
        # listings and catalogs; `plan` is a task answer (steps, the route's facts in full, rubric), not a listing
        listings = [("capabilities",), ("doctor",), ("facts",), ("templates",), ("recipes",), ("scripts",),
                    ("verify", "--quick"), ("ai", "status")]
        if we.find_install():
            listings += [("effects",), ("particles",)]
        for argv in listings:
            n = len(self.raw(*argv))
            self.assertLess(n, self.CEILING, f"{' '.join(argv)}: {n} bytes by default")
        self.assertGreater(len(self.raw("capabilities", "--full")), self.CEILING)        # everything is still one flag away
        self.assertGreater(len(self.raw("facts", "--all")), self.CEILING)
        _, idx = run_cli("facts")
        self.assertTrue(idx["index"] and all(len(r["fact"]) <= 80 for r in idx["index"]))
        _, one = run_cli("facts", idx["index"][0]["id"])
        self.assertTrue(one["facts"][0]["source"])

    def test_help_and_version_never_start_an_action(self):
        from unittest import mock
        from wpforge import capture as Cm
        parser = cli.build_parser()
        sub = next(a for a in parser._actions if getattr(a, "choices", None) and "capture" in a.choices)
        with mock.patch.object(Cm, "capture", side_effect=AssertionError("an action started")):
            for name in sub.choices:
                code, out = run_cli(name, "--help")
                self.assertEqual(code, 0, name)
                self.assertIn("usage:", out, name)
            code, out = run_cli("--version")
            self.assertEqual(code, 0)
        self.assertNotRegex((ROOT / "src" / "wpforge" / "cli.py").read_text(encoding="utf-8"), r"\binput\(")

    def test_doctor_reports_installed_skill_drift_by_content(self):
        from wpforge import verify
        with tempfile.TemporaryDirectory() as d:
            same, other, empty = (Path(d) / n for n in ("same", "other", "empty"))
            import shutil
            shutil.copytree(ROOT / "skills" / "wallpaper-forge", same / "wallpaper-forge")
            shutil.copytree(ROOT / "skills" / "wallpaper-forge", other / "wallpaper-forge")
            (other / "wallpaper-forge" / "SKILL.md").write_bytes(b"old text")
            empty.mkdir()
            got = {Path(s["path"]).parent.name: s for s in verify.skill_drift([same, other, empty])}
            self.assertEqual(got["same"]["state"], "match")
            self.assertEqual((got["other"]["state"], got["other"]["files"]), ("differs", ["SKILL.md"]))
            self.assertEqual(got["empty"]["state"], "missing")
            from unittest import mock
            with mock.patch.dict(os.environ, {"WPFORGE_AI_ROOT": str(Path(d) / "gone")}):
                self.assertEqual([s["setting"] for s in verify.missing_settings()], ["WPFORGE_AI_ROOT"])
                with mock.patch.object(verify, "skill_targets", return_value=[other]):
                    _, doc = run_cli("doctor")
            areas = [w["area"] for w in doc["warnings"]]
            self.assertIn("agent skill", areas)
            self.assertIn("setting", areas)
            self.assertEqual([f["area"] for f in doc["failures"] if f["area"] in ("agent skill", "setting")], [])

    @unittest.skipUnless(sys.platform == "win32" and __import__("shutil").which("powershell.exe"), "Windows PowerShell 5.1")
    def test_documented_installer_dry_run_under_windows_powershell(self):
        env = {k: v for k, v in os.environ.items() if k.upper() != "PSMODULEPATH"}   # a pwsh 7 parent's modules break 5.1
        r = subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ROOT / "Install.ps1"), "-DryRun"],
                           capture_output=True, text=True, errors="replace", timeout=120, env=env, stdin=subprocess.DEVNULL)
        self.assertEqual(r.returncode, 0, r.stdout[-600:] + r.stderr[-600:])
        self.assertIn("Dry run: nothing will be changed.", r.stdout)
        self.assertEqual(r.stderr.strip(), "")


def _frame(luma: int, changed: float | None, png: str = "f.png") -> dict:
    """One frame as the capture helper reports it (64 x 36 grid, 128 x 72 max grid, 100 pixels)."""
    hist = [0] * 256
    hist[luma] = 100
    s = {"w": 10, "h": 10, "zero": 100 if luma == 0 else 0, "pixels": 100, "mean_luma": float(luma), "hist": hist,
         "grid": [float(luma)] * (64 * 36), "gridmax": [luma] * (128 * 72)}
    if changed is not None:
        s.update(changed_share=changed, changed=[changed] * (64 * 36))
    return {"t_ms": 0, "png": png, "stats": s}


class Regressions08(unittest.TestCase):
    """Defects and gaps closed in 0.8.0; each test failed (or could not run) on 0.7.3."""

    def setUp(self):
        from test_scene import new_project
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)
        self.proj = new_project(self.d)

    def tearDown(self):
        self.tmp.cleanup()

    def capture(self, grabs: list[dict], **over):
        """_capture_report with the engine helper stubbed: each call returns the next grab."""
        from types import SimpleNamespace
        from unittest import mock
        from wpforge import capture as C
        a = SimpleNamespace(**{**dict(frames=4, interval=10, wait=0, width=64, height=36, keep_open=False, title=None, profile=None,
                                      preview=False, no_gate=False, still_camera=False, out=str(self.d / "out")), **over})
        calls = []

        def fake(*args, **kw):
            calls.append(kw)
            return {"ok": True, "frames": grabs[min(len(calls), len(grabs)) - 1], "seconds": 1.0}
        buf = io.StringIO()
        with mock.patch.object(C, "capture", fake), redirect_stdout(buf):
            code = cli._capture_report(a, None, self.proj, self.d / "out", "capture")
        return code, json.loads(buf.getvalue()), len(calls)

    def test_one_frame_capture_reports_the_gate_instead_of_crashing(self):
        from wpforge import oled
        m = oled.metrics([_frame(120, None)])
        self.assertIsNone(m["motion_coverage"])
        self.assertIn("sheet.jpg", cli._look_hint(m, "capture", False))
        code, r, _ = self.capture([[_frame(120, None)]], frames=1)
        self.assertEqual(code, 1, r)
        self.assertNotIn("report", r)                                   # not "this is a forge defect"
        self.assertIn("frames", [c["id"] for c in r["gate"]["checks"] if not c["pass"]])

    def test_blank_or_frozen_frames_are_grabbed_once_more(self):
        moving = [_frame(120, None), _frame(130, 0.5), _frame(120, 0.5)]
        blank = [_frame(0, None), _frame(0, 0.0), _frame(0, 0.0)]
        code, r, calls = self.capture([blank, moving])
        self.assertEqual((calls, r["retried"]["reason"].split(":")[0]), (2, "blank"), r)
        self.assertIn("ok", r["retried"]["second"])
        self.assertFalse(r["metrics"]["blank"])
        code, r, calls = self.capture([blank, blank])
        self.assertEqual(calls, 2)                                      # once more, never a loop
        self.assertIn("blank", r["retried"]["second"])
        frozen = [_frame(120, None), _frame(120, 0.0), _frame(120, 0.0)]
        code, r, calls = self.capture([frozen, moving])                 # a bare picture may stay still: no retry
        self.assertEqual(calls, 1)
        self.assertNotIn("retried", r)
        from wpforge import scene as S
        S.add_script(self.proj, "picture", "origin", "bob")             # now it should move
        code, r, calls = self.capture([frozen, moving])
        self.assertEqual((calls, r["retried"]["reason"].split(":")[0]), (2, "frozen"), r)
        code, r, calls = self.capture([blank, moving], keep_open=True)
        self.assertEqual(calls, 1)                                      # the kept window is never doubled


if __name__ == "__main__":
    unittest.main()
