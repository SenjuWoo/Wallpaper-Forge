"""Render proof: open a project in a Wallpaper Engine pop-out window, grab real GPU frames, measure them, close the window.

The desktop wallpaper is not touched (-playInWindow). Frames are read with PrintWindow(PW_RENDERFULLCONTENT), which returns
the compositor's copy even when the window is covered (method verified with WE 2.8.52 on Windows 11). Pixel statistics are
computed in C# so the forge needs no Python imaging package. PNG frames are lossless: never measure black levels on JPEG.
"""
from __future__ import annotations

import json
import re
import os
import sys
import time
from pathlib import Path

from . import we
from .core import run_powershell

PS_SCRIPT = r"""
Add-Type -AssemblyName System.Drawing
Add-Type -ReferencedAssemblies System.Drawing -TypeDefinition @'
using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Imaging;
using System.Runtime.InteropServices;
using System.Text;
public static class WPF {
  public delegate bool EnumProc(IntPtr h, IntPtr l);
  [StructLayout(LayoutKind.Sequential)] public struct RECT { public int L, T, R, B; }
  [StructLayout(LayoutKind.Sequential)] public struct POINT { public int X, Y; }
  [DllImport("user32.dll")] static extern bool EnumWindows(EnumProc cb, IntPtr l);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
  [DllImport("user32.dll")] public static extern bool GetClientRect(IntPtr h, out RECT r);
  [DllImport("user32.dll")] public static extern bool ClientToScreen(IntPtr h, ref POINT p);
  [DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr h, IntPtr hdc, uint f);
  [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h, uint m, IntPtr w, IntPtr l);
  [DllImport("user32.dll")] public static extern bool IsWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
  [DllImport("user32.dll")] static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] static extern bool SetWindowPos(IntPtr h, IntPtr after, int x, int y, int cx, int cy, uint flags);
  [DllImport("user32.dll")] static extern bool IsIconic(IntPtr h);
  [DllImport("user32.dll")] static extern bool ShowWindow(IntPtr h, int cmd);
  [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
  [DllImport("user32.dll")] static extern bool AttachThreadInput(uint a, uint b, bool attach);
  [DllImport("kernel32.dll")] static extern uint GetCurrentThreadId();
  // The engine activates its new window, which takes the keyboard from whoever was typing. Send the pop-out behind
  // every other window (PrintWindow reads it there just the same) and hand the foreground back. Windows only lets the
  // foreground thread give focus away, so attach to the pop-out's input queue for the one call.
  // "untouched": it never had the foreground; "restored": handed back; "taken": Windows refused.
  public static string Yield(IntPtr h, IntPtr prev, int waitMs) {
    for (int t = 0; t < waitMs && GetForegroundWindow() != h; t += 15) System.Threading.Thread.Sleep(15);
    SetWindowPos(h, new IntPtr(1), 0, 0, 0, 0, 0x0013);          // HWND_BOTTOM, no move, no size, no activate
    if (GetForegroundWindow() != h) return "untouched";
    if (prev == IntPtr.Zero || prev == h || !IsWindow(prev)) return "taken";
    uint pid; uint target = GetWindowThreadProcessId(h, out pid); uint me = GetCurrentThreadId();
    AttachThreadInput(me, target, true); SetForegroundWindow(prev); AttachThreadInput(me, target, false);
    System.Threading.Thread.Sleep(30);
    return GetForegroundWindow() == h ? "taken" : "restored";
  }
  // wallpaper64.exe -control ... : argv built here because the engine is a windowed program (PowerShell's & would not wait)
  public static int Control(string exe, string[] args) {
    var sb = new StringBuilder();
    foreach (var a in args) { if (sb.Length > 0) sb.Append(' '); if (a.IndexOf(' ') >= 0 || a.Length == 0) sb.Append('"').Append(a).Append('"'); else sb.Append(a); }
    var psi = new System.Diagnostics.ProcessStartInfo(exe, sb.ToString()); psi.UseShellExecute = false; psi.CreateNoWindow = true;
    using (var p = System.Diagnostics.Process.Start(psi)) { if (!p.WaitForExit(15000)) return -1; return p.ExitCode; }
  }
  // A window counts only when it is visible AND has a client area: a dead 0x0 pop-out keeps its title.
  public static IntPtr Find(string title) {
    IntPtr found = IntPtr.Zero;
    EnumWindows((h, l) => { var sb = new StringBuilder(512); GetWindowText(h, sb, 512);
      if (sb.ToString() == title && IsWindowVisible(h)) { RECT c; GetClientRect(h, out c);
        if (c.R > 0 && c.B > 0) { found = h; return false; } } return true; }, IntPtr.Zero);
    return found;
  }
  // Show desktop (Win+D) or "minimise all" minimises the pop-out too and it has no client area to read. Restore it
  // without activating it, send it back to the bottom and give the engine a moment to draw again; at most 3 times.
  public static int Restored;
  public static Bitmap Grab(IntPtr h) {
    if (!IsWindow(h)) throw new InvalidOperationException("the pop-out window closed during capture");
    if (IsIconic(h)) {
      if (++Restored > 3) throw new InvalidOperationException("the pop-out window was minimised again after 3 restores (show desktop or minimise all during the capture)");
      ShowWindow(h, 4);                                          // SW_SHOWNOACTIVATE
      SetWindowPos(h, new IntPtr(1), 0, 0, 0, 0, 0x0013);
      for (int t = 0; t < 2000 && IsIconic(h); t += 50) System.Threading.Thread.Sleep(50);
      System.Threading.Thread.Sleep(400);
    }
    RECT wr; GetWindowRect(h, out wr); RECT cr; GetClientRect(h, out cr);
    if (cr.R <= 0 || cr.B <= 0) throw new InvalidOperationException("the pop-out window has no client area (minimised or closing)");
    POINT pt = new POINT(); ClientToScreen(h, ref pt);
    int bw = wr.R - wr.L, bh = wr.B - wr.T;
    var bmp = new Bitmap(bw, bh, PixelFormat.Format32bppArgb);
    using (var g = Graphics.FromImage(bmp)) { IntPtr dc = g.GetHdc(); PrintWindow(h, dc, 2); g.ReleaseHdc(dc); }
    var rect = new Rectangle(pt.X - wr.L, pt.Y - wr.T, cr.R, cr.B);
    var crop = bmp.Clone(rect, PixelFormat.Format32bppArgb); bmp.Dispose(); return crop;
  }
  static byte[] prevLuma; static int prevW, prevH; public static double[] Acc;
  // max-channel histogram, exact-zero count, mean Rec.709 luma, GW x GH grid of mean luma (0..255); from the second frame
  // on also `changed`: per cell, the share of pixels whose luma moved by more than 8/255 since the previous frame.
  public static string Stats(Bitmap b, int GW, int GH) {
    var d = b.LockBits(new Rectangle(0, 0, b.Width, b.Height), ImageLockMode.ReadOnly, PixelFormat.Format32bppArgb);
    int n = b.Width * b.Height; byte[] px = new byte[d.Stride * b.Height];
    Marshal.Copy(d.Scan0, px, 0, px.Length); b.UnlockBits(d);
    long[] hist = new long[256]; long zero = 0; double lsum = 0;
    double[] grid = new double[GW * GH]; long[] cnt = new long[GW * GH];
    int FW = GW * 2, FH = GH * 2; int[] gmax = new int[FW * FH];
    byte[] luma = new byte[n]; long[] chg = new long[GW * GH]; long chgAll = 0;
    bool cmp = prevLuma != null && prevW == b.Width && prevH == b.Height;
    if (Acc == null || Acc.Length != GW * GH) Acc = new double[GW * GH];
    for (int y = 0; y < b.Height; y++) { int row = y * d.Stride; int gy = y * GH / b.Height;
      for (int x = 0; x < b.Width; x++) { int i = row + x * 4; int B = px[i], G = px[i + 1], R = px[i + 2];
        int m = Math.Max(R, Math.Max(G, B)); hist[m]++; if (m == 0) zero++;
        double l = 0.2126 * R + 0.7152 * G + 0.0722 * B; lsum += l;
        int gi = gy * GW + x * GW / b.Width; grid[gi] += l; cnt[gi]++;
        int pi = y * b.Width + x; luma[pi] = (byte)l;
        if (cmp && Math.Abs(luma[pi] - prevLuma[pi]) > 8) { chg[gi]++; chgAll++; }
        int fi = (y * FH / b.Height) * FW + x * FW / b.Width; if (l > gmax[fi]) gmax[fi] = (int)l; } }
    var sb = new StringBuilder();
    sb.Append("{\"w\":").Append(b.Width).Append(",\"h\":").Append(b.Height).Append(",\"zero\":").Append(zero)
      .Append(",\"pixels\":").Append(n).Append(",\"mean_luma\":").Append((lsum / n).ToString("F4", System.Globalization.CultureInfo.InvariantCulture))
      .Append(",\"hist\":[");
    for (int i = 0; i < 256; i++) { if (i > 0) sb.Append(','); sb.Append(hist[i]); }
    sb.Append("],\"grid\":[");
    for (int i = 0; i < grid.Length; i++) { if (i > 0) sb.Append(','); sb.Append((cnt[i] > 0 ? grid[i] / cnt[i] : 0).ToString("F2", System.Globalization.CultureInfo.InvariantCulture)); }
    sb.Append("],\"gridmax\":[");
    for (int i = 0; i < gmax.Length; i++) { if (i > 0) sb.Append(','); sb.Append(gmax[i]); }
    sb.Append("]");
    if (cmp) {
      sb.Append(",\"changed_share\":").Append(((double)chgAll / n).ToString("F5", System.Globalization.CultureInfo.InvariantCulture)).Append(",\"changed\":[");
      for (int i = 0; i < chg.Length; i++) { double v = cnt[i] > 0 ? (double)chg[i] / cnt[i] : 0; if (v > Acc[i]) Acc[i] = v;
        if (i > 0) sb.Append(','); sb.Append(v.ToString("F3", System.Globalization.CultureInfo.InvariantCulture)); }
      sb.Append("]");
    }
    prevLuma = luma; prevW = b.Width; prevH = b.Height;
    sb.Append("}"); return sb.ToString();
  }
  static void SaveJpeg(Bitmap b, string path, long q) {
    ImageCodecInfo codec = null; foreach (var c in ImageCodecInfo.GetImageEncoders()) if (c.MimeType == "image/jpeg") codec = c;
    var ep = new EncoderParameters(1); ep.Param[0] = new EncoderParameter(System.Drawing.Imaging.Encoder.Quality, q); b.Save(path, codec, ep);
  }
  // One image of every frame (numbered, left to right, top to bottom) so a reader checks the whole run in one look.
  public static void Sheet(string[] files, string outJpg, int maxW) {
    int n = files.Length; if (n == 0) return; int cols = (int)Math.Ceiling(Math.Sqrt(n)); int rows = (n + cols - 1) / cols;
    using (var first = new Bitmap(files[0])) {
      int tw = Math.Min(960, maxW / cols), th = tw * first.Height / first.Width;
      using (var sheet = new Bitmap(tw * cols, th * rows, PixelFormat.Format24bppRgb)) using (var g = Graphics.FromImage(sheet))
      using (var font = new Font("Consolas", Math.Max(10, tw / 28), FontStyle.Bold)) {
        g.Clear(Color.Black); g.InterpolationMode = System.Drawing.Drawing2D.InterpolationMode.HighQualityBicubic;
        for (int i = 0; i < n; i++) { using (var f = new Bitmap(files[i])) { int x = (i % cols) * tw, y = (i / cols) * th;
          g.DrawImage(f, x, y, tw, th); g.DrawString(i.ToString(), font, Brushes.Black, x + 7, y + 5); g.DrawString(i.ToString(), font, Brushes.White, x + 5, y + 3); } }
        SaveJpeg(sheet, outJpg, 88L);
      }
    }
  }
  // Frame 0 with still cells darkened and every cell that changed during the run left bright with a red tint
  // (stronger = more of its pixels moved): the picture stays readable where it matters.
  public static void MotionMap(string firstPng, int GW, int GH, string outJpg) {
    if (Acc == null) return;
    using (var f = new Bitmap(firstPng)) { int w = Math.Min(1280, f.Width), h = w * f.Height / f.Width;
      using (var m = new Bitmap(w, h, PixelFormat.Format24bppRgb)) using (var g = Graphics.FromImage(m)) {
        g.InterpolationMode = System.Drawing.Drawing2D.InterpolationMode.HighQualityBicubic; g.DrawImage(f, 0, 0, w, h);
        using (var dim = new SolidBrush(Color.FromArgb(185, 0, 0, 0)))
        for (int i = 0; i < Acc.Length; i++) {
          int x0 = (i % GW) * w / GW, x1 = (i % GW + 1) * w / GW, y0 = (i / GW) * h / GH, y1 = (i / GW + 1) * h / GH;
          if (Acc[i] < 0.01) { g.FillRectangle(dim, x0, y0, x1 - x0, y1 - y0); continue; }
          int a = (int)(18 + 80 * Math.Min(1.0, Acc[i] * 3));
          using (var br = new SolidBrush(Color.FromArgb(a, 255, 40, 40))) g.FillRectangle(br, x0, y0, x1 - x0, y1 - y0); }
        SaveJpeg(m, outJpg, 85L);
      }
    }
  }
}
'@
$prev = [WPF]::GetForegroundWindow()                 # whoever has the keyboard now gets it back
$ctl = [string[]]($env:WPF_ARGS -split "`n")
$rc = [WPF]::Control($env:WPF_EXE, $ctl)
if ($rc -ne 0) { [Console]::Error.WriteLine('openWallpaper failed (exit ' + $rc + ')'); exit 4 }
$h = [IntPtr]::Zero; $retried = $false; $timeout = [int]$env:WPF_WINDOW_TIMEOUT
$start = [DateTime]::UtcNow; $deadline = $start.AddSeconds($timeout); $half = $start.AddSeconds($timeout / 2)
while ($h -eq [IntPtr]::Zero -and [DateTime]::UtcNow -lt $deadline) {
  $h = [WPF]::Find($env:WPF_TITLE)
  if ($h -eq [IntPtr]::Zero) {
    # half the time gone and no window: the engine may have dropped the request while it was starting; ask once more
    if (-not $retried -and [DateTime]::UtcNow -gt $half) { $retried = $true; [void][WPF]::Control($env:WPF_EXE, $ctl) }
    Start-Sleep -Milliseconds 30
  }
}
if ($h -eq [IntPtr]::Zero) { [Console]::Error.WriteLine('window not found: Wallpaper Engine did not open a pop-out titled ' + $env:WPF_TITLE + ' within ' + $timeout + ' s (asked twice)'); exit 2 }
$focus = [WPF]::Yield($h, $prev, 600)
$frames = [int]$env:WPF_FRAMES; $iv = [int]$env:WPF_INTERVAL
$out = @(); $files = @(); $err = $null
try {
  Start-Sleep -Milliseconds ([int]$env:WPF_SETTLE)   # shader compile and first frames
  $sw = [Diagnostics.Stopwatch]::StartNew()
  for ($i = 0; $i -lt $frames; $i++) {
    if ($i -gt 0) { Start-Sleep -Milliseconds $iv }
    if ([WPF]::GetForegroundWindow() -eq $h) { $again = [WPF]::Yield($h, $prev, 0); if ($focus -ne 'taken') { $focus = $again } }
    $t = $sw.ElapsedMilliseconds
    $bmp = [WPF]::Grab($h)
    $png = Join-Path $env:WPF_OUT ('frame' + $i + '.png')
    $bmp.Save($png, [System.Drawing.Imaging.ImageFormat]::Png)
    $s = [WPF]::Stats($bmp, 64, 36)
    $bmp.Dispose()
    $files += $png
    $out += ('{"t_ms":' + $t + ',"png":' + (ConvertTo-Json $png) + ',"stats":' + $s + '}')
  }
} catch { $err = $_.Exception.Message; if ($_.Exception.InnerException) { $err = $_.Exception.InnerException.Message } }
$closed = $false
if ($env:WPF_CLOSE -eq '1' -or $err) {   # a failed run never leaves its window behind
  [void][WPF]::PostMessage($h, 0x0010, [IntPtr]::Zero, [IntPtr]::Zero)
  for ($i = 0; $i -lt 20; $i++) { Start-Sleep -Milliseconds 200; if (-not [WPF]::IsWindow($h)) { $closed = $true; break } }
}
if ($err) { [Console]::Error.WriteLine($err); exit 3 }
# the frames are the evidence: a failed contact sheet or motion map costs only that picture, never the report
$sheet = $null; $motion = $null; $extraErr = $null
try { $sheet = Join-Path $env:WPF_OUT 'sheet.jpg'; [WPF]::Sheet([string[]]$files, $sheet, 1920) }
catch { $sheet = $null; $extraErr = 'sheet: ' + $_.Exception.Message }
if ($frames -gt 1) {
  try { $motion = Join-Path $env:WPF_OUT 'motion.jpg'; [WPF]::MotionMap($files[0], 64, 36, $motion) }
  catch { $motion = $null; $extraErr = (@($extraErr, ('motion map: ' + $_.Exception.Message)) | Where-Object { $_ }) -join '; ' }
}
# ConvertTo-Json writes nothing at all for $null in Windows PowerShell 5.1: spell null out
function JsonOrNull($v) { if ($null -eq $v) { 'null' } else { ConvertTo-Json ([string]$v) } }
[Console]::Out.Write('{"closed":' + $closed.ToString().ToLower() + ',"focus":"' + $focus + '","retried":' + $retried.ToString().ToLower() + ',"restored":' + [WPF]::Restored + ',"sheet":' + (JsonOrNull $sheet) + ',"motion":' + (JsonOrNull $motion) + ',"extra_error":' + (JsonOrNull $extraErr) + ',"frames":[' + ($out -join ',') + ']}')
"""


# The bundle's machine map names its own folder on a line such as `- This bundle: <path>` or
# `- This bundle (<bundle> below): <path>`: any label text before the first colon is accepted.
BUNDLE_LINE = re.compile(r"^- This bundle\b[^:\n]*:\s*(.+?)\s*$", re.M)


def bundle_roots() -> list[Path]:
    """Folders the AI starter bundle may live in: UABS_ROOT, the path its machine map records, the default install."""
    out = [os.environ.get("UABS_ROOT")]
    try:
        m = BUNDLE_LINE.search((Path.home() / ".uabs" / "profile" / "MACHINE-MAP.md").read_text(encoding="utf-8", errors="replace"))
        if m:
            out.append(m.group(1))
    except OSError:
        pass
    if os.environ.get("LOCALAPPDATA"):
        out.append(str(Path(os.environ["LOCALAPPDATA"]) / "Ultimate-AI-Starter-Bundle"))
    return [Path(p) for p in out if p]


def lock_tool() -> Path | None:
    """The machine lock tool, when one is installed: WPFORGE_LOCK_TOOL, or machine_lock.py of the AI starter bundle.
    Optional: without it captures run unlocked and say so (`lock` in the report, `machine_lock` in doctor)."""
    cands = [os.environ.get("WPFORGE_LOCK_TOOL")] + [str(b / "TOOLS" / "machine_lock.py") for b in bundle_roots()]
    return next((Path(c) for c in cands if c and Path(c).is_file()), None)


class ScreenLock:
    """One capture at a time per machine, so two agents never fight over the screen. Waits for a busy lock; when the
    tool is missing or fails for its own reasons the capture goes ahead and the report says it ran unlocked."""

    def __init__(self, ttl: int, wait: int = 240):
        self.tool, self.ttl, self.wait = lock_tool(), ttl, wait
        self.holder = f"wpforge capture (pid {os.getpid()})"
        self.state, self.detail = "none (no lock tool installed)", ""

    def _run(self, *args: str, timeout: int = 30):
        import subprocess
        return subprocess.run([sys.executable, "-I", str(self.tool), *args], capture_output=True, text=True, errors="replace", timeout=timeout)

    def __enter__(self):
        if self.tool:
            try:
                r = self._run("acquire", "screen", "--holder", self.holder, "--ttl", str(self.ttl), "--wait", str(self.wait),
                              "--pid", str(os.getpid()), timeout=self.wait + 30)
                self.state = "screen" if r.returncode == 0 else "busy" if r.returncode == 3 else f"none (lock tool exit {r.returncode})"
                self.detail = (r.stdout or r.stderr).strip()
            except Exception as e:                     # an optional tool never stops a capture
                self.state = f"none (lock tool failed: {e})"
        return self

    def __exit__(self, *exc):
        if self.state == "screen":
            try:
                self._run("release", "screen", "--holder", self.holder)
            except Exception:
                pass                                   # the lock names this process: it frees itself when we exit


def save_jpeg(png: Path, jpg: Path, width: int = 1280) -> None:
    """Downscaled JPEG for project.json preview (PowerShell/System.Drawing, no Python imaging package)."""
    script = (
        "Add-Type -AssemblyName System.Drawing; $s=[Drawing.Image]::FromFile($env:WPF_IN); $w=[int]$env:WPF_W; "
        "$h=[int]($s.Height*$w/$s.Width); $b=New-Object Drawing.Bitmap $w,$h; $g=[Drawing.Graphics]::FromImage($b); "
        "$g.InterpolationMode='HighQualityBicubic'; $g.DrawImage($s,0,0,$w,$h); $g.Dispose(); $s.Dispose(); "
        "$c=[Drawing.Imaging.ImageCodecInfo]::GetImageEncoders()|?{$_.MimeType -eq 'image/jpeg'}; "
        "$p=New-Object Drawing.Imaging.EncoderParameters 1; $p.Param[0]=New-Object Drawing.Imaging.EncoderParameter([Drawing.Imaging.Encoder]::Quality,[long]90); "
        "$b.Save($env:WPF_OUTJ,$c,$p); $b.Dispose()"
    )
    r = run_powershell(script, {"WPF_IN": png, "WPF_OUTJ": jpg, "WPF_W": width}, timeout=60)
    if r.returncode != 0 or not jpg.is_file():
        raise RuntimeError(f"jpeg conversion failed: {r.stderr.strip()}")


LOG_HEAD = re.compile(r"^\d{4}-\d\d-\d\dT[\d:]+Z, (\d+): ")
ERROR_RE = re.compile(r"\berror x\d{4}\b|shader .* error:|failed (opening|parsing)|material .* error|\berror\b.*\bline \d+"
                      r"|uncaught \w*\s*error|\b(syntax|type|reference|range)error\b")   # second line: SceneScript errors
SOFT_RE = re.compile(r"failed opening video")   # the engine tries several video back ends in turn; one failing is routine


def log_entries(lines: list[str]) -> list[tuple[int | None, str]]:
    """Group log.txt lines into (instance id, text) entries: an entry starts with `<UTC time>, <id>: ` and compiler output
    continues on the following lines without a head. The id is a thread id of the wallpaper instance that logged the line
    (not the process id and not the window's thread): every opened wallpaper gets a new one."""
    out: list[tuple[int | None, str]] = []
    for ln in lines:
        m = LOG_HEAD.match(ln)
        if m:
            out.append((int(m.group(1)), ln))
        elif out:
            out[-1] = (out[-1][0], out[-1][1] + "\n" + ln)
        else:
            out.append((None, ln))
    return out


def shader_errors_in(lines: list[str], project: Path | None = None, effects: list[str] | None = None,
                     known_ids: set[int] | None = None) -> list[str]:
    """Engine errors that belong to this render. WE writes compiler output to log.txt (`ps_5_0 shader <file> error:` then
    `<path>(line,col): error X####: ...`) and load failures as `Failed opening: <file>` / `Material <file> error: ...`.

    A line counts when it names one of the project's local effects or the project path. With `known_ids` (instance ids
    already in the log before this render started) an error from an id that is NEW also counts: a missing material of a
    stock effect names neither the project nor one of its effects, and the layer renders without the effect. Wallpapers
    that were already running keep their old id, so their noise stays out. With no project, no effects and no known ids
    every error line counts.
    """
    proj = str(project).replace("\\", "/").lower() if project else None
    names = [e.lower() for e in (effects or [])]
    everything = proj is None and not names and known_ids is None
    out = []
    for eid, text in log_entries(lines):
        low = text.replace("\\", "/").lower()
        if not ERROR_RE.search(low) or SOFT_RE.search(low):
            continue
        named = bool(proj and proj in low) or any(f"effects/{n}." in low for n in names)
        fresh = known_ids is not None and eid is not None and eid not in known_ids
        if everything or named or fresh:
            out.append(text)
    return out


def project_effects(project: Path) -> list[str]:
    """Names of the project-local effects the scene uses (effects/<name>/effect.json present in the project)."""
    try:
        scene = json.loads((project / "scene.json").read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return []
    names = []
    for o in scene.get("objects", []):
        for e in o.get("effects", []) or []:
            m = re.match(r"effects/([^/]+)/effect\.json$", e.get("file", ""))
            if m and (project / e["file"]).is_file():
                names.append(m.group(1))
    return names


def close_window(title: str) -> bool:
    """Ask a top-level window with exactly this title to close (WM_CLOSE). True when one was found and asked."""
    if sys.platform != "win32":
        return False
    import ctypes
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.FindWindowW.restype = ctypes.c_void_p
    user32.FindWindowW.argtypes = (ctypes.c_wchar_p, ctypes.c_wchar_p)
    user32.PostMessageW.argtypes = (ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t)
    h = user32.FindWindowW(None, title)
    return bool(h) and bool(user32.PostMessageW(h, 0x0010, 0, 0))


class GpuProbe:
    """GPU load around a capture, from `nvidia-smi`: one sample before the pop-out opens, then one every 500 ms while
    the capture helper runs (window open, settle, frames). The numbers are machine-wide - every program on the GPU
    counts - so the report gives the idle sample and the change, never a per-wallpaper figure. Without the tool (no
    NVIDIA card or driver) the report says so and the capture runs as before."""

    QUERY = ["--query-gpu=index,name,utilization.gpu,memory.used", "--format=csv,noheader,nounits"]

    def __init__(self):
        import shutil
        self.exe = os.environ.get("WPFORGE_NVIDIA_SMI") or shutil.which("nvidia-smi")
        self.idle, self.samples, self.proc, self.thread, self.error = None, [], None, None, None

    @staticmethod
    def _parse(line: str):
        parts = [p.strip() for p in line.split(",")]
        if len(parts) < 4 or parts[0] != "0":            # the first GPU; a second one is named in the report
            return None
        try:
            return parts[1], float(parts[2]), float(parts[3])
        except ValueError:
            return None

    def start(self) -> None:
        if not self.exe:
            return
        import subprocess
        import threading
        try:
            r = subprocess.run([self.exe, *self.QUERY], capture_output=True, text=True, errors="replace", timeout=10)
            lines = r.stdout.splitlines()
            self.gpus = len(lines)
            self.idle = next((s for s in map(self._parse, lines) if s), None)
            self.proc = subprocess.Popen([self.exe, *self.QUERY, "-lms", "500"], stdout=subprocess.PIPE,
                                         stderr=subprocess.DEVNULL, text=True, errors="replace")
        except (OSError, subprocess.SubprocessError) as e:
            self.error = str(e)
            return

        def read():
            for line in self.proc.stdout:
                s = self._parse(line)
                if s:
                    self.samples.append(s)
        self.thread = threading.Thread(target=read, daemon=True)
        self.thread.start()

    def stop(self) -> None:
        """End the sampling process; safe to call more than once."""
        proc, self.proc = self.proc, None
        if proc is not None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except Exception:                            # noqa: BLE001 - a stuck probe must never fail the capture
                proc.kill()
            if self.thread is not None:
                self.thread.join(timeout=2)

    def report(self) -> dict:
        if not self.exe:
            return {"available": False, "why": "nvidia-smi not found (no NVIDIA driver): GPU load not measured"}
        if self.error or self.idle is None:
            return {"available": False, "why": f"nvidia-smi did not answer: {self.error or 'no reading for GPU 0'}"}
        name, idle_util, idle_mem = self.idle
        out = {"available": True, "gpu": name, "scope": "machine-wide (every program on the GPU counts)",
               "idle": {"util_pct": idle_util, "mem_mb": idle_mem}, "samples": len(self.samples)}
        if getattr(self, "gpus", 1) > 1:
            out["note"] = f"{self.gpus} GPUs: GPU 0 measured"
        if self.samples:
            util = [s[1] for s in self.samples]
            mem = [s[2] for s in self.samples]
            mean = sum(util) / len(util)
            out["during"] = {"util_mean_pct": round(mean, 1), "util_peak_pct": max(util), "mem_peak_mb": max(mem)}
            out["delta"] = {"util_mean_pct": round(mean - idle_util, 1), "mem_peak_mb": round(max(mem) - idle_mem)}
        return out


def unique_title() -> str:
    """One pop-out per run: Wallpaper Engine reuses a window by title, so a shared title lets a second capture replace the
    first one's content mid-run (frames of the wrong wallpaper, scored as if they were right)."""
    return f"wpforge_{os.getpid()}_{int(time.time() * 1000) % 100000000}"


class EnginePath:
    """The project folder under a name the engine can open. Wallpaper Engine reads `-file` in the system's ANSI code
    page: a folder with letters outside it (Japanese on a Western system) arrives as `??` and the scene never loads.
    Such a project is reached through a junction with a plain name in the temp folder, removed after the run; the
    project itself is never moved or renamed."""

    def __init__(self, project: Path):
        self.project, self.path, self.link = project, project, None

    def __enter__(self):
        try:
            str(self.project).encode("mbcs" if sys.platform == "win32" else "utf-8", "strict")
        except UnicodeEncodeError:
            import _winapi
            import tempfile
            link = Path(tempfile.mkdtemp(prefix="wpforge-")) / "project"
            _winapi.CreateJunction(str(self.project.resolve()), str(link))
            self.link = self.path = link
        return self

    def __exit__(self, *exc):
        if self.link is not None:
            for q in (self.link, self.link.parent):      # rmdir removes the junction, never what it points at
                try:
                    os.rmdir(q)
                except OSError:
                    pass
        return False


def capture(inst: we.WEInstall, project: Path, out_dir: Path, frames: int = 4, interval_ms: int = 1500, wait_ms: int = 6000,
            width: int = 1280, height: int = 720, title: str | None = None, close: bool = True,
            window_timeout_s: int = 45) -> dict:
    title = title or unique_title()
    entry = project / "project.json"
    if not entry.is_file():
        return {"ok": False, "error": f"no project.json in {project}", "usage": True}
    out_dir.mkdir(parents=True, exist_ok=True)
    budget = 90 + window_timeout_s + (wait_ms + frames * interval_ms) // 1000
    t0 = time.monotonic()
    with ScreenLock(ttl=budget + 60) as lock:
        if lock.state == "busy":
            return {"ok": False, "lock": "busy", "error": f"the screen is held by another capture ({lock.detail}) and did not come free in {lock.wait} s",
                    "fix": "wait for the other run, or see who holds it: machine_lock.py status"}
        with EnginePath(project) as seen:
            r = _capture(inst, seen.path, seen.path / "project.json", out_dir, frames, interval_ms, wait_ms, width, height, title,
                         close, window_timeout_s, budget)
            if seen.link is not None:
                r["engine_path"] = "the folder name has letters outside the system code page: the engine opened it through a temporary junction"
    r.update(lock=lock.state, seconds=round(time.monotonic() - t0, 1))
    return r


def _capture(inst, project: Path, entry: Path, out_dir: Path, frames: int, interval_ms: int, wait_ms: int, width: int, height: int,
             title: str, close: bool, window_timeout_s: int, budget: int) -> dict:
    import subprocess
    started = False
    if not we.is_running():
        subprocess.Popen([inst.exe], close_fds=True)
        started = True
        for _ in range(60):                        # it answers -control a few seconds after its process appears
            time.sleep(0.5)
            if we.is_running():
                break
        time.sleep(4)
    log_off = we.log_size(inst)
    known = {i for i, _ in log_entries(we.log_tail_before(inst, log_off)) if i is not None}
    control = ["-control", "openWallpaper", "-file", str(entry), "-playInWindow", title,
               "-width", str(width), "-height", str(height), "-x", "80", "-y", "60"]
    env = {"WPF_TITLE": title, "WPF_OUT": out_dir, "WPF_FRAMES": frames, "WPF_INTERVAL": interval_ms, "WPF_CLOSE": "1" if close else "0",
           "WPF_SETTLE": wait_ms, "WPF_WINDOW_TIMEOUT": window_timeout_s, "WPF_EXE": inst.exe, "WPF_ARGS": "\n".join(control)}
    gpu = GpuProbe()
    gpu.start()
    try:
        r = run_powershell(PS_SCRIPT, env, timeout=budget)
    except subprocess.TimeoutExpired:
        gpu.stop()
        # the helper is killed by the timeout; its pop-out is not, so close it by its (unique) title
        closed = close_window(title)
        return {"ok": False, "error": f"the capture helper did not finish within its {budget} s budget", "window": title,
                "closed": closed, "we_started": started, "log": we.log_tail_since(inst, log_off)[-40:], "gpu": gpu.report(),
                "fix": "check that Wallpaper Engine responds (tray icon) and the machine is not overloaded, then capture again"
                       + ("" if closed else f"; close the window titled {title} by hand")}
    finally:
        gpu.stop()                                     # whatever the helper did, the sampling process never outlives it
    log_lines = we.log_tail_since(inst, log_off)
    if r.returncode != 0:
        fail = {"ok": False, "error": (r.stderr or "capture failed").strip(), "log": log_lines[-40:], "we_started": started, "window": title}
        if r.returncode == 2:
            fail["fix"] = ("open Wallpaper Engine once by hand and check it answers (its tray icon), then run the capture again; "
                           "`wpforge doctor` shows whether the engine is running")
        return fail
    try:
        res = json.loads(r.stdout)
    except ValueError:
        return {"ok": False, "error": f"the capture helper printed no report: {(r.stdout or r.stderr).strip()[:300]}", "window": title,
                "we_started": started}
    shots = res["frames"]
    shader_errors = shader_errors_in(log_lines, project, project_effects(project), known_ids=known)
    proj_s = str(project).replace("\\", "/").lower()
    relevant = [t for i, t in log_entries(log_lines) if proj_s in t.replace("\\", "/").lower() or t in shader_errors
                or (i is not None and i not in known)]
    focus = {"untouched": "your window kept the keyboard (the pop-out never took it)", "restored": "the pop-out took the keyboard and it was handed straight back",
             "taken": "the pop-out kept the keyboard (Windows refused to hand it back): click your window"}.get(res.get("focus"), res.get("focus"))
    return {"ok": not shader_errors, "shader_errors": shader_errors, "window": title, "size": [width, height], "frames": shots,
            "log": relevant, "we_started": started, "closed": bool(res["closed"]), "sheet": res.get("sheet"),
            "motion_map": res.get("motion"), "focus": focus, "asked_twice": bool(res.get("retried")), "gpu": gpu.report(),
            **({"picture_error": res["extra_error"]} if res.get("extra_error") else {}),
            **({"restored_from_minimised": res["restored"]} if res.get("restored") else {})}
