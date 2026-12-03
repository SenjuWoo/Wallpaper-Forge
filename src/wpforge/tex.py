"""Write and read Wallpaper Engine .tex textures without the editor.

Layouts (verified in Wallpaper Engine 2.8.52: power-of-two RGBA atlases and H.264 yuv420p videos written this way load
as effect textures; padded non-power-of-two images are not yet verified in the engine):

image (uncompressed RGBA8888, one mip)
  b"TEXV0005\\0" b"TEXI0001\\0"
  int32 format=0, flags=2, texW, texH, imgW, imgH        (offset 18)
  4 bytes 00 00 00 ff                                    (offset 42)
  b"TEXB0002\\0"                                         (offset 46)
  int32 imageCount=1, mipCount=1, w, h, lz4=0, rawSize, dataSize   (offset 55)
  raw RGBA bytes, rows top to bottom                     (offset 83)

video (an mp4 stored inside the .tex; WE decodes it with Media Foundation, so use H.264 yuv420p)
  b"TEXV0005\\0" b"TEXI0001\\0"
  int32 format=0, flags=34 (2 | 32 = video), w, h, w, h  (offset 18)
  4 bytes 00 00 00 00                                    (offset 42)
  b"TEXB0004\\0"                                         (offset 46)
  int32 1, -1, 0, 1, w, h, 0, 0, mp4Size                 (offset 55)
  mp4 bytes                                              (offset 91)
"""
from __future__ import annotations

import struct
import zlib
from pathlib import Path

MAGIC_V, MAGIC_I = b"TEXV0005\0", b"TEXI0001\0"
FLAG_VIDEO = 32


def _pow2(n: int) -> int:
    p = 1
    while p < n:
        p <<= 1
    return p


def read_png(path: Path) -> tuple[int, int, bytes]:
    """Decode an 8-bit, non-interlaced PNG (gray, gray+alpha, RGB, RGBA, palette) to RGBA bytes. Stdlib only."""
    b = Path(path).read_bytes()
    if b[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG")
    pos, idat, plte, trns = 8, [], None, None
    w = h = depth = ctype = inter = None
    while pos < len(b):
        n, typ = struct.unpack_from(">I4s", b, pos)
        data = b[pos + 8:pos + 8 + n]
        pos += 12 + n
        if typ == b"IHDR":
            w, h, depth, ctype, _, _, inter = struct.unpack(">IIBBBBB", data)
        elif typ == b"PLTE":
            plte = data
        elif typ == b"tRNS":
            trns = data
        elif typ == b"IDAT":
            idat.append(data)
        elif typ == b"IEND":
            break
    if depth != 8 or inter != 0:
        raise ValueError(f"unsupported PNG (bit depth {depth}, interlace {inter}); save as 8-bit non-interlaced")
    ch = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[ctype]
    raw = zlib.decompress(b"".join(idat))
    stride = w * ch
    out = bytearray(h * stride)
    prev = bytearray(stride)
    for y in range(h):
        f = raw[y * (stride + 1)]
        line = bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        for x in range(stride):
            a = line[x - ch] if x >= ch else 0
            c = prev[x - ch] if x >= ch else 0
            up = prev[x]
            if f == 1:
                line[x] = (line[x] + a) & 255
            elif f == 2:
                line[x] = (line[x] + up) & 255
            elif f == 3:
                line[x] = (line[x] + ((a + up) >> 1)) & 255
            elif f == 4:
                pa, pb, pc = abs(up - c), abs(a - c), abs(a + up - 2 * c)
                line[x] = (line[x] + (a if pa <= pb and pa <= pc else up if pb <= pc else c)) & 255
        out[y * stride:(y + 1) * stride] = line
        prev = line
    if ctype == 6:
        return w, h, bytes(out)
    rgba = bytearray(w * h * 4)
    for i in range(w * h):
        if ctype == 2:
            rgba[i * 4:i * 4 + 4] = bytes((out[i * 3], out[i * 3 + 1], out[i * 3 + 2], 255))
        elif ctype == 0:
            v = out[i]
            rgba[i * 4:i * 4 + 4] = bytes((v, v, v, 255))
        elif ctype == 4:
            v = out[i * 2]
            rgba[i * 4:i * 4 + 4] = bytes((v, v, v, out[i * 2 + 1]))
        else:  # palette
            k = out[i]
            alpha = trns[k] if trns and k < len(trns) else 255
            rgba[i * 4:i * 4 + 4] = bytes((plte[k * 3], plte[k * 3 + 1], plte[k * 3 + 2], alpha))
    return w, h, bytes(rgba)


def image_tex(w: int, h: int, rgba: bytes) -> tuple[bytes, dict]:
    """RGBA rows -> .tex bytes. Sizes that are not powers of two are padded (transparent) to the next power of two;
    texW/texH then hold the padded size and imgW/imgH the image size (shaders get both in g_TextureNResolution)."""
    if len(rgba) != w * h * 4:
        raise ValueError("rgba size does not match w*h*4")
    tw, th = _pow2(w), _pow2(h)
    if (tw, th) != (w, h):
        pad = bytearray(tw * th * 4)
        for y in range(h):
            pad[y * tw * 4:y * tw * 4 + w * 4] = rgba[y * w * 4:(y + 1) * w * 4]
        rgba = bytes(pad)
    head = MAGIC_V + MAGIC_I + struct.pack("<6i", 0, 2, tw, th, w, h) + b"\x00\x00\x00\xff"
    head += b"TEXB0002\0" + struct.pack("<7i", 1, 1, tw, th, 0, len(rgba), len(rgba))
    return head + rgba, {"kind": "image", "image": [w, h], "texture": [tw, th], "padded": (tw, th) != (w, h)}


def video_tex(mp4: bytes, w: int, h: int) -> tuple[bytes, dict]:
    """mp4 bytes -> .tex bytes (video texture)."""
    if mp4[4:8] != b"ftyp":
        raise ValueError("not an mp4 (no ftyp box)")
    head = MAGIC_V + MAGIC_I + struct.pack("<6i", 0, 2 | FLAG_VIDEO, w, h, w, h) + b"\x00\x00\x00\x00"
    head += b"TEXB0004\0" + struct.pack("<9i", 1, -1, 0, 1, w, h, 0, 0, len(mp4))
    return head + mp4, {"kind": "video", "size": [w, h], "mp4_bytes": len(mp4)}


def info(data: bytes) -> dict:
    """Parse a .tex header (the layouts above; other variants are reported as unknown)."""
    if data[:9] != MAGIC_V or data[9:18] != MAGIC_I:
        return {"kind": "unknown", "error": "missing TEXV0005/TEXI0001 header"}
    fmt, flags, tw, th, iw, ih = struct.unpack_from("<6i", data, 18)
    block = data[46:55].rstrip(b"\0").decode("ascii", "replace")
    r = {"format": fmt, "flags": flags, "texture": [tw, th], "image": [iw, ih], "block": block, "bytes": len(data)}
    if flags & FLAG_VIDEO and block == "TEXB0004":
        n = struct.unpack_from("<i", data, 87)[0]
        r.update(kind="video", mp4_bytes=n, complete=len(data) == 91 + n, mp4_ok=data[95:99] == b"ftyp")
    elif block == "TEXB0002":
        cnt, mips, w, h, lz4, raw, size = struct.unpack_from("<7i", data, 55)
        r.update(kind="image", images=cnt, mips=mips, mip0=[w, h], lz4=bool(lz4), data_bytes=size,
                 complete=len(data) >= 83 + size)
    else:
        r["kind"] = "unknown"
    return r
