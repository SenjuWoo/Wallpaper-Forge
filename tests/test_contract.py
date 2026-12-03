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
        self.assertIn("capabilities --brief", r["next"])

    def test_missing_project_is_a_usage_error_that_says_where_it_looked(self):
        code, r = run_cli("validate", "no-such-project-anywhere")
        self.assertEqual(code, 2, r)
        self.assertTrue(r["tried"])
        self.assertIn("fix", r)

    def test_capabilities_brief_and_single_command(self):
        full = json.dumps(run_cli("capabilities")[1])
        brief = json.dumps(run_cli("capabilities", "--brief")[1])
        self.assertLess(len(brief) * 3, len(full))
        code, one = run_cli("capabilities", "capture")
        self.assertEqual(code, 0)
        self.assertEqual([c["command"] for c in one["commands"]], ["capture"])
        self.assertTrue(one["commands"][0]["args"])
        self.assertEqual(run_cli("capabilities", "nope")[0], 2)

    def test_plan_offers_directions_once_and_a_motion_rubric(self):
        _, r = run_cli("plan", "make this picture of a girl alive")
        self.assertEqual(r["route"], "image-scene")
        self.assertTrue(2 <= len(r["confirm_once"]["options"]) <= 4)
        self.assertTrue(any("jiggle" in line for line in r["motion_rubric"]))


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
        self.assertIn("capabilities --brief", r["next"])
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


if __name__ == "__main__":
    unittest.main()
