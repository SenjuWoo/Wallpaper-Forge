"""Effect masks from shapes, so a mask can be described instead of painted.

An effect only moves, lights or blurs the pixels its mask covers; the mask is what turns "the whole picture wobbles" into
"her hair sways". Shapes use the layer image's own coordinates, 0..1 from the top-left corner (x right, y down) - the same
numbers the `wpforge grid` overlay prints - so whoever looked at the picture can write them down.

  {"type": "ellipse", "cx": .5, "cy": .3, "rx": .1, "ry": .2, "rot": 0}
  {"type": "rect", "x0": .1, "y0": .6, "x1": .9, "y1": 1}
  {"type": "polygon", "points": [[.2, .1], [.4, .1], [.5, .6], [.1, .7]]}
  {"type": "gradient", "x0": .5, "y0": .2, "x1": .5, "y1": .8}       # 0 at the first point, 1 at the second
every shape: "value" 0..1 (default 1), "feather" as a share of the image width (default 0.02), "op" max|add|sub|mul|min.

Shapes apply in order. A gradient with "op": "mul" after a region makes the effect grow along it (hair moves more at the
tips than at the roots). Values matter: 1.0 is full strength; a distant tree or a far shoreline wants 0.2-0.5.
"""
from __future__ import annotations

import math
import struct
import zlib

OPS = ("max", "add", "sub", "mul", "min")


def _smooth(edge: float, d: float) -> float:
    """Coverage for signed distance d (negative inside) with a soft edge of half-width `edge` pixels."""
    if edge <= 0:
        return 1.0 if d <= 0 else 0.0
    t = 0.5 - d / (2 * edge)
    t = 0.0 if t < 0 else 1.0 if t > 1 else t
    return t * t * (3 - 2 * t)


def _poly_sd(px: float, py: float, pts: list[tuple[float, float]]) -> float:
    best, inside, n = 1e18, False, len(pts)
    for i in range(n):
        ax, ay = pts[i]
        bx, by = pts[(i + 1) % n]
        ex, ey, wx, wy = bx - ax, by - ay, px - ax, py - ay
        den = ex * ex + ey * ey
        t = 0.0 if den == 0 else max(0.0, min(1.0, (wx * ex + wy * ey) / den))
        dx, dy = wx - ex * t, wy - ey * t
        d = dx * dx + dy * dy
        if d < best:
            best = d
        if (ay > py) != (by > py) and px < ax + (py - ay) * (bx - ax) / (by - ay):
            inside = not inside
    d = math.sqrt(best)
    return -d if inside else d


def _shape(sh: dict, w: int, h: int):
    """-> (bbox x0, y0, x1, y1 in pixels, coverage function of pixel centre)."""
    kind = sh.get("type")
    f = max(0.5, float(sh.get("feather", 0.02)) * w)
    if kind == "ellipse":
        cx, cy, rx, ry = sh["cx"] * w, sh["cy"] * h, max(1e-6, sh["rx"] * w), max(1e-6, sh["ry"] * h)
        a = math.radians(float(sh.get("rot", 0)))
        ca, sa, rmin, rmax = math.cos(a), math.sin(a), min(rx, ry), max(rx, ry)

        def cov(x, y):
            dx, dy = x - cx, y - cy
            u, v = dx * ca + dy * sa, -dx * sa + dy * ca
            return _smooth(f, (math.sqrt((u / rx) ** 2 + (v / ry) ** 2) - 1.0) * rmin)
        return (cx - rmax - f, cy - rmax - f, cx + rmax + f, cy + rmax + f), cov
    if kind == "rect":
        x0, y0, x1, y1 = sh["x0"] * w, sh["y0"] * h, sh["x1"] * w, sh["y1"] * h
        mx, my, hx, hy = (x0 + x1) / 2, (y0 + y1) / 2, abs(x1 - x0) / 2, abs(y1 - y0) / 2

        def cov(x, y):
            qx, qy = abs(x - mx) - hx, abs(y - my) - hy
            return _smooth(f, math.hypot(max(qx, 0.0), max(qy, 0.0)) + min(max(qx, qy), 0.0))
        return (min(x0, x1) - f, min(y0, y1) - f, max(x0, x1) + f, max(y0, y1) + f), cov
    if kind == "polygon":
        pts = [(float(p[0]) * w, float(p[1]) * h) for p in sh["points"]]
        if len(pts) < 3:
            raise ValueError("polygon needs at least 3 points")
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        return (min(xs) - f, min(ys) - f, max(xs) + f, max(ys) + f), lambda x, y: _smooth(f, _poly_sd(x, y, pts))
    if kind == "gradient":
        x0, y0, x1, y1 = sh["x0"] * w, sh["y0"] * h, sh["x1"] * w, sh["y1"] * h
        dx, dy = x1 - x0, y1 - y0
        den = dx * dx + dy * dy or 1e-9
        return (0, 0, w, h), lambda x, y: max(0.0, min(1.0, ((x - x0) * dx + (y - y0) * dy) / den))
    raise ValueError(f"unknown shape type {kind!r} (ellipse, rect, polygon, gradient)")


def rasterize(shapes: list[dict], w: int, h: int) -> bytes:
    """Shapes -> w*h gray bytes (rows top to bottom)."""
    buf = [0.0] * (w * h)
    for sh in shapes:
        op = sh.get("op", "max")
        if op not in OPS:
            raise ValueError(f"unknown op {op!r} ({', '.join(OPS)})")
        val = float(sh.get("value", 1.0))
        (bx0, by0, bx1, by1), cov = _shape(sh, w, h)
        whole = op in ("mul", "min")          # these change pixels outside the shape too
        xa, xb = (0, w) if whole else (max(0, int(bx0)), min(w, int(bx1) + 2))
        ya, yb = (0, h) if whole else (max(0, int(by0)), min(h, int(by1) + 2))
        for y in range(ya, yb):
            row = y * w
            for x in range(xa, xb):
                c = cov(x + 0.5, y + 0.5) * val
                i = row + x
                if op == "max":
                    if c > buf[i]:
                        buf[i] = c
                elif op == "add":
                    buf[i] += c
                elif op == "sub":
                    buf[i] -= c
                elif op == "mul":
                    buf[i] *= c
                elif c < buf[i]:
                    buf[i] = c
    return bytes(0 if v <= 0 else 255 if v >= 1 else int(v * 255 + 0.5) for v in buf)


def flow_rgba(gray: bytes, angle_deg: float) -> bytes:
    """Gray strength -> flow-map RGBA: red/green hold the direction, 127 = still. The stock shaders read
    (rg - 0.498) * 2. Angle 0 points right, 90 up, in the picture as you look at it."""
    a = math.radians(angle_deg)
    fx, fy = math.cos(a), -math.sin(a)
    out = bytearray(len(gray) * 4)
    for i, g in enumerate(gray):
        s = g / 255.0
        out[i * 4] = max(0, min(255, int(127 + 127 * fx * s + 0.5)))
        out[i * 4 + 1] = max(0, min(255, int(127 + 127 * fy * s + 0.5)))
        out[i * 4 + 3] = 255
    return bytes(out)


def _png(w: int, h: int, color_type: int, rows: bytes) -> bytes:
    def chunk(t: bytes, d: bytes) -> bytes:
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, color_type, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows, 6)) + chunk(b"IEND", b""))


def png_gray(w: int, h: int, gray: bytes) -> bytes:
    return _png(w, h, 0, b"".join(b"\0" + gray[y * w:(y + 1) * w] for y in range(h)))


def png_rgba(w: int, h: int, rgba: bytes) -> bytes:
    return _png(w, h, 6, b"".join(b"\0" + rgba[y * w * 4:(y + 1) * w * 4] for y in range(h)))


def coverage(gray: bytes) -> dict:
    n = len(gray) or 1
    lit = sum(1 for g in gray if g > 12)
    return {"covered": round(lit / n, 4), "mean": round(sum(gray) / (255 * n), 4), "max": max(gray) if gray else 0}
