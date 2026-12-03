"""Pictures for the agent's eyes, and the one pixel edit the forge makes: lifting an object onto its own layer.

Windows only (PowerShell + System.Drawing, the same tooling `capture` uses); everything else in the forge works without
it. `grid` prints the 0..1 coordinates that `wpforge mask` shapes use, so a model that can look at a picture can say
where the hair is. `overlay` shows a mask on the picture it belongs to (covered area in colour, the rest grey) with
the same grid, so a wrong shape can be corrected from one look. `cut` copies the masked region into a transparent
sprite and can patch the hole it leaves.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

PS = r"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
Add-Type -ReferencedAssemblies System.Drawing -TypeDefinition @'
using System; using System.Drawing; using System.Drawing.Imaging; using System.Runtime.InteropServices;
public static class WPI {
  static byte[] Lock(Bitmap b, out BitmapData d, ImageLockMode m) {
    d = b.LockBits(new Rectangle(0, 0, b.Width, b.Height), m, PixelFormat.Format32bppArgb);
    byte[] a = new byte[d.Stride * b.Height]; Marshal.Copy(d.Scan0, a, 0, a.Length); return a; }
  static void Unlock(Bitmap b, BitmapData d, byte[] a, bool write) { if (write) Marshal.Copy(a, 0, d.Scan0, a.Length); b.UnlockBits(d); }
  public static Bitmap Scaled(string path, int w, int h) {
    var o = new Bitmap(w, h, PixelFormat.Format32bppArgb);
    using (var g = Graphics.FromImage(o)) using (var s = Image.FromFile(path)) {
      g.InterpolationMode = System.Drawing.Drawing2D.InterpolationMode.HighQualityBicubic;
      g.PixelOffsetMode = System.Drawing.Drawing2D.PixelOffsetMode.HighQuality; g.DrawImage(s, 0, 0, w, h); }
    return o; }
  // covered pixels keep their colours (slightly lifted toward green), everything else turns dark grey
  public static void Tint(Bitmap pic, Bitmap mask) {
    BitmapData pd, md; byte[] p = Lock(pic, out pd, ImageLockMode.ReadWrite), m = Lock(mask, out md, ImageLockMode.ReadOnly);
    for (int i = 0; i < p.Length; i += 4) { double a = m[i + 2] / 255.0;
      double grey = (0.114 * p[i] + 0.587 * p[i + 1] + 0.299 * p[i + 2]) * 0.42;
      p[i] = (byte)(grey * (1 - a) + (p[i] * 0.82) * a);
      p[i + 1] = (byte)(grey * (1 - a) + Math.Min(255.0, p[i + 1] * 0.82 + 46) * a);
      p[i + 2] = (byte)(grey * (1 - a) + (p[i + 2] * 0.82) * a); }
    Unlock(pic, pd, p, true); Unlock(mask, md, m, false); }
  static void PushPull(float[] c, float[] w, int W, int H) {
    if (W < 2 || H < 2) return;
    int W2 = (W + 1) / 2, H2 = (H + 1) / 2; float[] c2 = new float[W2 * H2 * 3], w2 = new float[W2 * H2];
    for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) { int i = y * W + x, j = (y / 2) * W2 + x / 2; float ww = w[i];
      w2[j] += ww; c2[j * 3] += c[i * 3] * ww; c2[j * 3 + 1] += c[i * 3 + 1] * ww; c2[j * 3 + 2] += c[i * 3 + 2] * ww; }
    bool holes = false;
    for (int j = 0; j < W2 * H2; j++) { if (w2[j] > 0) { c2[j * 3] /= w2[j]; c2[j * 3 + 1] /= w2[j]; c2[j * 3 + 2] /= w2[j]; }
      w2[j] = Math.Min(1f, w2[j]); if (w2[j] < 1f) holes = true; }
    if (holes) PushPull(c2, w2, W2, H2);
    for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) { int i = y * W + x; if (w[i] >= 1f) continue;
      float fx = Math.Max(0f, Math.Min(W2 - 1f, (x - 0.5f) / 2f)), fy = Math.Max(0f, Math.Min(H2 - 1f, (y - 0.5f) / 2f));
      int ax = (int)fx, ay = (int)fy, bx = Math.Min(W2 - 1, ax + 1), by = Math.Min(H2 - 1, ay + 1); float tx = fx - ax, ty = fy - ay;
      for (int k = 0; k < 3; k++) { float top = c2[(ay * W2 + ax) * 3 + k] * (1 - tx) + c2[(ay * W2 + bx) * 3 + k] * tx,
        bot = c2[(by * W2 + ax) * 3 + k] * (1 - tx) + c2[(by * W2 + bx) * 3 + k] * tx; float v = top * (1 - ty) + bot * ty;
        c[i * 3 + k] = c[i * 3 + k] * w[i] + v * (1 - w[i]); }
      w[i] = 1f; } }
  // sprite = the masked region with the mask as alpha; when fillOut is given the hole is patched from its surroundings
  public static string Cut(string src, string maskPath, int x0, int y0, int x1, int y1, string spriteOut, string fillOut, long quality) {
    using (var s0 = Image.FromFile(src)) { int W = s0.Width, H = s0.Height;
      x0 = Math.Max(0, x0); y0 = Math.Max(0, y0); x1 = Math.Min(W, x1); y1 = Math.Min(H, y1); int bw = x1 - x0, bh = y1 - y0;
      if (bw < 2 || bh < 2) throw new ArgumentException("the region is empty");
      using (var s = new Bitmap(W, H, PixelFormat.Format32bppArgb)) using (var m = Scaled(maskPath, W, H)) {
        using (var g = Graphics.FromImage(s)) g.DrawImage(s0, 0, 0, W, H);
        BitmapData sd, md; byte[] sb = Lock(s, out sd, ImageLockMode.ReadWrite), mb = Lock(m, out md, ImageLockMode.ReadOnly); int st = sd.Stride;
        using (var sp = new Bitmap(bw, bh, PixelFormat.Format32bppArgb)) { BitmapData pd; byte[] pb = Lock(sp, out pd, ImageLockMode.ReadWrite);
          for (int y = 0; y < bh; y++) for (int x = 0; x < bw; x++) { int i = (y + y0) * st + (x + x0) * 4, o = y * pd.Stride + x * 4;
            pb[o] = sb[i]; pb[o + 1] = sb[i + 1]; pb[o + 2] = sb[i + 2]; pb[o + 3] = (byte)(mb[i + 2] * sb[i + 3] / 255); }
          Unlock(sp, pd, pb, true); sp.Save(spriteOut, ImageFormat.Png); }
        if (!String.IsNullOrEmpty(fillOut)) {
          int P = Math.Max(24, Math.Max(bw, bh) / 3), rx = Math.Max(0, x0 - P), ry = Math.Max(0, y0 - P),
              rw = Math.Min(W, x1 + P) - rx, rh = Math.Min(H, y1 + P) - ry, R = Math.Max(3, Math.Max(W, H) / 500);
          bool[] hole = new bool[rw * rh], wide = new bool[rw * rh];
          for (int y = 0; y < rh; y++) for (int x = 0; x < rw; x++) hole[y * rw + x] = mb[(y + ry) * st + (x + rx) * 4 + 2] > 5;
          for (int y = 0; y < rh; y++) for (int x = 0; x < rw; x++) { bool h = false;      // widen the hole so no outline of the object stays
            for (int k = -R; k <= R && !h; k++) { int xx = x + k; if (xx >= 0 && xx < rw && hole[y * rw + xx]) h = true; } wide[y * rw + x] = h; }
          for (int y = 0; y < rh; y++) for (int x = 0; x < rw; x++) { bool h = false;
            for (int k = -R; k <= R && !h; k++) { int yy = y + k; if (yy >= 0 && yy < rh && wide[yy * rw + x]) h = true; } hole[y * rw + x] = h; }
          float[] c = new float[rw * rh * 3], w = new float[rw * rh];
          for (int y = 0; y < rh; y++) for (int x = 0; x < rw; x++) { int i = (y + ry) * st + (x + rx) * 4, j = y * rw + x;
            w[j] = hole[j] ? 0f : 1f; c[j * 3] = sb[i]; c[j * 3 + 1] = sb[i + 1]; c[j * 3 + 2] = sb[i + 2]; }
          PushPull(c, w, rw, rh);
          var rnd = new Random(7);
          for (int y = 0; y < rh; y++) for (int x = 0; x < rw; x++) { int j = y * rw + x; if (!hole[j]) continue; int i = (y + ry) * st + (x + rx) * 4;
            int n = rnd.Next(-3, 4);                                                       // a little grain so the patch is not glassy
            for (int k = 0; k < 3; k++) sb[i + k] = (byte)Math.Max(0, Math.Min(255, (int)(c[j * 3 + k] + 0.5f) + n)); }
          Unlock(s, sd, sb, true); Unlock(m, md, mb, false);
          if (fillOut.ToLower().EndsWith(".png")) s.Save(fillOut, ImageFormat.Png); else {
            using (var flat = new Bitmap(W, H, PixelFormat.Format24bppRgb)) { using (var g = Graphics.FromImage(flat)) g.DrawImage(s, 0, 0, W, H);
              ImageCodecInfo codec = null; foreach (var e in ImageCodecInfo.GetImageEncoders()) if (e.MimeType == "image/jpeg") codec = e;
              var ep = new EncoderParameters(1); ep.Param[0] = new EncoderParameter(System.Drawing.Imaging.Encoder.Quality, quality); flat.Save(fillOut, codec, ep); } }
        } else { Unlock(s, sd, sb, false); Unlock(m, md, mb, false); }
        return W + " " + H + " " + x0 + " " + y0 + " " + x1 + " " + y1; } } }
}
'@
function Save-Jpeg($bmp, $path, $q) {
  $c = [Drawing.Imaging.ImageCodecInfo]::GetImageEncoders() | Where-Object { $_.MimeType -eq 'image/jpeg' }
  $p = New-Object Drawing.Imaging.EncoderParameters 1
  $p.Param[0] = New-Object Drawing.Imaging.EncoderParameter([Drawing.Imaging.Encoder]::Quality, [long]$q)
  $flat = New-Object Drawing.Bitmap $bmp.Width, $bmp.Height, ([Drawing.Imaging.PixelFormat]::Format24bppRgb)
  $fg = [Drawing.Graphics]::FromImage($flat); $fg.DrawImage($bmp, 0, 0, $bmp.Width, $bmp.Height); $fg.Dispose()
  $flat.Save($path, $c, $p); $flat.Dispose()
}
if ($env:WPI_MODE -eq 'cut') {
  $b = $env:WPI_BOX.Split(',') | ForEach-Object { [int]$_ }
  [Console]::Out.Write([WPI]::Cut($env:WPI_SRC, $env:WPI_MASK, $b[0], $b[1], $b[2], $b[3], $env:WPI_OUT, $env:WPI_FILL, 95))
  exit 0
}
$src = [Drawing.Image]::FromFile($env:WPI_SRC)
$w = [Math]::Min([int]$env:WPI_MAXW, $src.Width); $h = [int]($src.Height * $w / $src.Width)
$src.Dispose()
$bmp = [WPI]::Scaled($env:WPI_SRC, $w, $h)
if ($env:WPI_MODE -eq 'overlay') {
  $m = [WPI]::Scaled($env:WPI_MASK, $w, $h)
  [WPI]::Tint($bmp, $m); $m.Dispose()
}
$g = [Drawing.Graphics]::FromImage($bmp)
$g.SmoothingMode = 'AntiAlias'
$step = [double]::Parse($env:WPI_STEP, [Globalization.CultureInfo]::InvariantCulture)
if ($step -gt 0) {
  $font = New-Object Drawing.Font('Consolas', [Math]::Max(9, [int]($w / 110)), [Drawing.FontStyle]::Bold)
  $dark = New-Object Drawing.Pen([Drawing.Color]::FromArgb(150, 0, 0, 0), 3)
  $lite = New-Object Drawing.Pen([Drawing.Color]::FromArgb(210, 255, 255, 255), 1)
  $n = [int][Math]::Round(1 / $step)
  for ($i = 1; $i -lt $n; $i++) {
    $x = [single]($w * $i * $step); $y = [single]($h * $i * $step)
    $g.DrawLine($dark, $x, 0, $x, $h); $g.DrawLine($lite, $x, 0, $x, $h)
    $g.DrawLine($dark, 0, $y, $w, $y); $g.DrawLine($lite, 0, $y, $w, $y)
  }
  for ($i = 1; $i -lt $n; $i++) {
    $t = ($i * $step).ToString('0.##', [Globalization.CultureInfo]::InvariantCulture)
    $x = [single]($w * $i * $step); $y = [single]($h * $i * $step)
    foreach ($pos in @(@(($x + 3), 2), @(($x + 3), ($h - $font.Height - 2)))) {
      $g.DrawString('x' + $t, $font, [Drawing.Brushes]::Black, ($pos[0] + 1), ($pos[1] + 1)); $g.DrawString('x' + $t, $font, [Drawing.Brushes]::Yellow, $pos[0], $pos[1]) }
    foreach ($pos in @(@(3, ($y + 2)), @(($w - $font.Height * 3), ($y + 2)))) {
      $g.DrawString('y' + $t, $font, [Drawing.Brushes]::Black, ($pos[0] + 1), ($pos[1] + 1)); $g.DrawString('y' + $t, $font, [Drawing.Brushes]::Cyan, $pos[0], $pos[1]) }
  }
}
$g.Dispose()
Save-Jpeg $bmp $env:WPI_OUT 88
[Console]::Out.Write($w.ToString() + ' ' + $h.ToString())
$bmp.Dispose()
"""


def available() -> bool:
    return sys.platform == "win32" and bool(shutil.which("powershell.exe") or shutil.which("powershell"))


def _run(env: dict) -> list[int]:
    import base64
    b64 = base64.b64encode(PS.encode("utf-16-le")).decode("ascii")
    r = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-EncodedCommand", b64],
                       capture_output=True, text=True, timeout=300, env={**os.environ, **env})
    if r.returncode != 0:
        raise RuntimeError(f"image tool failed: {(r.stderr or r.stdout).strip()[:400]}")
    return [int(v) for v in r.stdout.split()]


def grid(src: Path, out: Path, step: float = 0.1, max_width: int = 1600) -> dict:
    out.parent.mkdir(parents=True, exist_ok=True)
    w, h = _run({"WPI_MODE": "grid", "WPI_SRC": str(src), "WPI_OUT": str(out), "WPI_STEP": repr(float(step)), "WPI_MAXW": str(max_width)})[-2:]
    return {"grid": str(out), "size": [w, h], "step": step}


def overlay(src: Path, mask_png: Path, out: Path, max_width: int = 1600, step: float = 0.1) -> dict:
    """The picture with the mask's area in colour and the rest grey, plus the coordinate grid."""
    out.parent.mkdir(parents=True, exist_ok=True)
    w, h = _run({"WPI_MODE": "overlay", "WPI_SRC": str(src), "WPI_MASK": str(mask_png), "WPI_OUT": str(out),
                 "WPI_MAXW": str(max_width), "WPI_STEP": repr(float(step))})[-2:]
    return {"overlay": str(out), "size": [w, h]}


def cut(src: Path, mask_png: Path, box: tuple[int, int, int, int], sprite_out: Path, fill_out: Path | None = None) -> dict:
    """Copy the masked region of `src` (box in its pixels) to a transparent PNG; with fill_out also write the picture with
    the hole patched from its surroundings (good on plain backgrounds, soft on busy ones)."""
    sprite_out.parent.mkdir(parents=True, exist_ok=True)
    v = _run({"WPI_MODE": "cut", "WPI_SRC": str(src), "WPI_MASK": str(mask_png), "WPI_BOX": ",".join(str(int(b)) for b in box),
              "WPI_OUT": str(sprite_out), "WPI_FILL": str(fill_out) if fill_out else ""})
    return {"picture": v[0:2], "box": v[2:6]}
