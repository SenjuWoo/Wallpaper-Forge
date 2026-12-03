"""Render proof: open a project in a Wallpaper Engine pop-out window, grab real GPU frames, measure them, close the window.

The desktop wallpaper is not touched (-playInWindow). Frames are read with PrintWindow(PW_RENDERFULLCONTENT), which returns
the compositor's copy even when the window is covered (method verified with WE 2.8.52 on Windows 11). Pixel statistics are
computed in C# so the forge needs no Python imaging package. PNG frames are lossless: never measure black levels on JPEG.
"""
from __future__ import annotations

import json
import re
import os
import subprocess
import time
from pathlib import Path

from . import we

PS_SCRIPT = r"""
$ErrorActionPreference = 'Stop'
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
  // A window counts only when it is visible AND has a client area: a dead 0x0 pop-out keeps its title.
  public static IntPtr Find(string title) {
    IntPtr found = IntPtr.Zero;
    EnumWindows((h, l) => { var sb = new StringBuilder(512); GetWindowText(h, sb, 512);
      if (sb.ToString() == title && IsWindowVisible(h)) { RECT c; GetClientRect(h, out c);
        if (c.R > 0 && c.B > 0) { found = h; return false; } } return true; }, IntPtr.Zero);
    return found;
  }
  public static Bitmap Grab(IntPtr h) {
    if (!IsWindow(h)) throw new InvalidOperationException("the pop-out window closed during capture");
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
$h = [IntPtr]::Zero
$deadline = [DateTime]::UtcNow.AddSeconds([int]$env:WPF_WINDOW_TIMEOUT)
while ($h -eq [IntPtr]::Zero -and [DateTime]::UtcNow -lt $deadline) { $h = [WPF]::Find($env:WPF_TITLE); if ($h -eq [IntPtr]::Zero) { Start-Sleep -Milliseconds 250 } }
if ($h -eq [IntPtr]::Zero) { [Console]::Error.WriteLine('window not found: Wallpaper Engine did not open a pop-out titled ' + $env:WPF_TITLE + ' within ' + $env:WPF_WINDOW_TIMEOUT + ' s'); exit 2 }
$frames = [int]$env:WPF_FRAMES; $iv = [int]$env:WPF_INTERVAL
$out = @(); $files = @(); $err = $null
try {
  Start-Sleep -Milliseconds ([int]$env:WPF_SETTLE)   # shader compile and first frames
  $sw = [Diagnostics.Stopwatch]::StartNew()
  for ($i = 0; $i -lt $frames; $i++) {
    if ($i -gt 0) { Start-Sleep -Milliseconds $iv }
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
$sheet = $null; $motion = $null
try {
  $sheet = Join-Path $env:WPF_OUT 'sheet.jpg'; [WPF]::Sheet([string[]]$files, $sheet, 1920)
  if ($frames -gt 1) { $motion = Join-Path $env:WPF_OUT 'motion.jpg'; [WPF]::MotionMap($files[0], 64, 36, $motion) }
} catch { $sheet = $null; $motion = $null }
[Console]::Out.Write('{"closed":' + $closed.ToString().ToLower() + ',"sheet":' + (ConvertTo-Json $sheet) + ',"motion":' + (ConvertTo-Json $motion) + ',"frames":[' + ($out -join ',') + ']}')
"""


def _run_ps(env: dict, timeout: int) -> subprocess.CompletedProcess:
    import base64
    b64 = base64.b64encode(PS_SCRIPT.encode("utf-16-le")).decode("ascii")
    return subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-EncodedCommand", b64],
                          capture_output=True, text=True, timeout=timeout, env={**os.environ, **env})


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
    r = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script], capture_output=True, text=True,
                       timeout=60, env={**os.environ, "WPF_IN": str(png), "WPF_OUTJ": str(jpg), "WPF_W": str(width)})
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


def unique_title() -> str:
    """One pop-out per run: Wallpaper Engine reuses a window by title, so a shared title lets a second capture replace the
    first one's content mid-run (frames of the wrong wallpaper, scored as if they were right)."""
    return f"wpforge_{os.getpid()}_{int(time.time() * 1000) % 100000000}"


def capture(inst: we.WEInstall, project: Path, out_dir: Path, frames: int = 4, interval_ms: int = 1500, wait_ms: int = 6000,
            width: int = 1280, height: int = 720, title: str | None = None, close: bool = True,
            window_timeout_s: int = 45) -> dict:
    title = title or unique_title()
    out_dir.mkdir(parents=True, exist_ok=True)
    entry = project / "project.json"
    if not entry.is_file():
        return {"ok": False, "error": f"no project.json in {project}", "usage": True}
    started = False
    if not we.is_running():
        subprocess.Popen([inst.exe], close_fds=True)
        started = True
        for _ in range(30):
            time.sleep(1)
            if we.is_running():
                break
        time.sleep(4)
    log_off = we.log_size(inst)
    known = {i for i, _ in log_entries(we.log_tail_before(inst, log_off)) if i is not None}
    ok, msg = we.run_control(inst, ["-control", "openWallpaper", "-file", str(entry), "-playInWindow", title,
                                    "-width", str(width), "-height", str(height), "-x", "80", "-y", "60"])
    if not ok:
        return {"ok": False, "error": f"openWallpaper failed: {msg}", "we_started": started}
    env = {"WPF_TITLE": title, "WPF_OUT": str(out_dir), "WPF_FRAMES": str(frames), "WPF_INTERVAL": str(interval_ms),
           "WPF_CLOSE": "1" if close else "0", "WPF_SETTLE": str(wait_ms), "WPF_WINDOW_TIMEOUT": str(window_timeout_s)}
    r = _run_ps(env, timeout=90 + window_timeout_s + (wait_ms + frames * interval_ms) // 1000)
    log_lines = we.log_tail_since(inst, log_off)
    if r.returncode != 0:
        return {"ok": False, "error": (r.stderr or "capture failed").strip(), "log": log_lines, "we_started": started,
                "window": title}
    res = json.loads(r.stdout)
    shots = res["frames"]
    shader_errors = shader_errors_in(log_lines, project, project_effects(project), known_ids=known)
    proj_s = str(project).replace("\\", "/").lower()
    relevant = [t for i, t in log_entries(log_lines) if proj_s in t.replace("\\", "/").lower() or t in shader_errors
                or (i is not None and i not in known)]
    return {"ok": not shader_errors, "shader_errors": shader_errors, "window": title, "size": [width, height], "frames": shots,
            "log": relevant, "we_started": started, "closed": bool(res["closed"]), "sheet": res.get("sheet"),
            "motion_map": res.get("motion")}
