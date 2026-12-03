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
  public static IntPtr Find(string title) {
    IntPtr found = IntPtr.Zero;
    EnumWindows((h, l) => { var sb = new StringBuilder(512); GetWindowText(h, sb, 512);
      if (sb.ToString() == title && IsWindowVisible(h)) { found = h; return false; } return true; }, IntPtr.Zero);
    return found;
  }
  public static Bitmap Grab(IntPtr h) {
    RECT wr; GetWindowRect(h, out wr); RECT cr; GetClientRect(h, out cr);
    POINT pt = new POINT(); ClientToScreen(h, ref pt);
    int bw = wr.R - wr.L, bh = wr.B - wr.T;
    var bmp = new Bitmap(bw, bh, PixelFormat.Format32bppArgb);
    using (var g = Graphics.FromImage(bmp)) { IntPtr dc = g.GetHdc(); PrintWindow(h, dc, 2); g.ReleaseHdc(dc); }
    var rect = new Rectangle(pt.X - wr.L, pt.Y - wr.T, cr.R, cr.B);
    var crop = bmp.Clone(rect, PixelFormat.Format32bppArgb); bmp.Dispose(); return crop;
  }
  // max-channel histogram, exact-zero count, mean Rec.709 luma, GW x GH grid of mean luma (0..255)
  public static string Stats(Bitmap b, int GW, int GH) {
    var d = b.LockBits(new Rectangle(0, 0, b.Width, b.Height), ImageLockMode.ReadOnly, PixelFormat.Format32bppArgb);
    int n = b.Width * b.Height; byte[] px = new byte[d.Stride * b.Height];
    Marshal.Copy(d.Scan0, px, 0, px.Length); b.UnlockBits(d);
    long[] hist = new long[256]; long zero = 0; double lsum = 0;
    double[] grid = new double[GW * GH]; long[] cnt = new long[GW * GH];
    int FW = GW * 2, FH = GH * 2; int[] gmax = new int[FW * FH];
    for (int y = 0; y < b.Height; y++) { int row = y * d.Stride; int gy = y * GH / b.Height;
      for (int x = 0; x < b.Width; x++) { int i = row + x * 4; int B = px[i], G = px[i + 1], R = px[i + 2];
        int m = Math.Max(R, Math.Max(G, B)); hist[m]++; if (m == 0) zero++;
        double l = 0.2126 * R + 0.7152 * G + 0.0722 * B; lsum += l;
        int gi = gy * GW + x * GW / b.Width; grid[gi] += l; cnt[gi]++;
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
    sb.Append("]}"); return sb.ToString();
  }
}
'@
$h = [IntPtr]::Zero
for ($i = 0; $i -lt 40 -and $h -eq [IntPtr]::Zero; $i++) { $h = [WPF]::Find($env:WPF_TITLE); if ($h -eq [IntPtr]::Zero) { Start-Sleep -Milliseconds 250 } }
if ($h -eq [IntPtr]::Zero) { [Console]::Error.WriteLine('window not found'); exit 2 }
$frames = [int]$env:WPF_FRAMES; $iv = [int]$env:WPF_INTERVAL
$out = @()
$sw = [Diagnostics.Stopwatch]::StartNew()
for ($i = 0; $i -lt $frames; $i++) {
  if ($i -gt 0) { Start-Sleep -Milliseconds $iv }
  $t = $sw.ElapsedMilliseconds
  $bmp = [WPF]::Grab($h)
  $png = Join-Path $env:WPF_OUT ('frame' + $i + '.png')
  $bmp.Save($png, [System.Drawing.Imaging.ImageFormat]::Png)
  $s = [WPF]::Stats($bmp, 64, 36)
  $bmp.Dispose()
  $out += ('{"t_ms":' + $t + ',"png":' + (ConvertTo-Json $png) + ',"stats":' + $s + '}')
}
$closed = $false
if ($env:WPF_CLOSE -eq '1') {
  [void][WPF]::PostMessage($h, 0x0010, [IntPtr]::Zero, [IntPtr]::Zero)
  for ($i = 0; $i -lt 20; $i++) { Start-Sleep -Milliseconds 200; if ([WPF]::Find($env:WPF_TITLE) -eq [IntPtr]::Zero) { $closed = $true; break } }
}
[Console]::Out.Write('{"closed":' + $closed.ToString().ToLower() + ',"frames":[' + ($out -join ',') + ']}')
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


def shader_errors_in(lines: list[str], project: Path | None = None, effects: list[str] | None = None) -> list[str]:
    """WE writes compiler output to log.txt: `ps_5_0 shader <file> error:` then `<path>(line,col): error X####: ...`.

    Scoped to this project: a compiler line counts when it names one of the project's effects (the printed path is WE's own
    shader folder, not the project); a load failure counts only when it names the project path. Other wallpapers' noise in
    the shared log is ignored. With no project and no effects every error line counts.
    """
    proj = str(project).replace("\\", "/").lower() if project else None
    names = [e.lower() for e in (effects or [])]
    out = []
    for ln in lines:
        low = ln.replace("\\", "/").lower()
        mine = (proj is None and not names) or bool(proj and proj in low) or any(f"effects/{n}." in low for n in names)
        if mine and re.search(r"\berror x\d{4}\b|shader .* error:|failed (opening|parsing)", low):
            out.append(ln)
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


def capture(inst: we.WEInstall, project: Path, out_dir: Path, frames: int = 4, interval_ms: int = 1500, wait_ms: int = 6000,
            width: int = 1280, height: int = 720, title: str = "wpforge_capture", close: bool = True) -> dict:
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
    ok, msg = we.run_control(inst, ["-control", "openWallpaper", "-file", str(entry), "-playInWindow", title,
                                    "-width", str(width), "-height", str(height), "-x", "80", "-y", "60"])
    if not ok:
        return {"ok": False, "error": f"openWallpaper failed: {msg}", "we_started": started}
    time.sleep(wait_ms / 1000)
    env = {"WPF_TITLE": title, "WPF_OUT": str(out_dir), "WPF_FRAMES": str(frames), "WPF_INTERVAL": str(interval_ms),
           "WPF_CLOSE": "1" if close else "0"}
    r = _run_ps(env, timeout=60 + frames * interval_ms // 1000)
    log_lines = we.log_tail_since(inst, log_off)
    if r.returncode != 0:
        return {"ok": False, "error": (r.stderr or "capture failed").strip(), "log": log_lines, "we_started": started}
    res = json.loads(r.stdout)
    shots = res["frames"]
    shader_errors = shader_errors_in(log_lines, project, project_effects(project))
    proj_s = str(project).replace("\\", "/").lower()
    relevant = sorted(set([ln for ln in log_lines if proj_s in ln.replace("\\", "/").lower()] + shader_errors), key=log_lines.index)
    return {"ok": not shader_errors, "shader_errors": shader_errors, "window": title, "size": [width, height], "frames": shots,
            "log": relevant, "we_started": started, "closed": bool(res["closed"])}
