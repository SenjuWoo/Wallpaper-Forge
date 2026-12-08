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
from itertools import accumulate
from pathlib import Path

MAGIC_V, MAGIC_I = b"TEXV0005\0", b"TEXI0001\0"
FLAG_VIDEO = 32


def _pow2(n: int) -> int:
    p = 1
    while p < n:
        p <<= 1
    return p


def read_png(path: Path) -> tuple[int, int, bytes]:
    """Decode an 8-bit, non-interlaced PNG (gray, gray+alpha, RGB, RGBA, palette) to RGBA bytes. Stdlib only.
    A damaged or truncated file raises ValueError naming the file, never a bare struct/zlib/index error."""
    try:
        return _read_png(Path(path).read_bytes())
    except ValueError as e:
        raise ValueError(f"{path}: {e}") from None
    except (struct.error, zlib.error, KeyError, IndexError, TypeError) as e:
        raise ValueError(f"{path}: damaged or truncated PNG ({type(e).__name__}: {e})") from None


def _read_png(b: bytes) -> tuple[int, int, bytes]:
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
    if len(raw) < h * (stride + 1):
        raise ValueError(f"image data holds {len(raw)} bytes, {h * (stride + 1)} needed")
    out = bytearray(h * stride)
    prev = bytes(stride)
    # Each row filter runs as whole-row operations where the filter allows it (pure Python loops over every byte took
    # 1.6 s for one 1080p picture). "Up" adds two rows bytewise without carries: the low 7 bits of every byte are summed
    # apart from the top bit, which is then the XOR of both top bits and the carry. "Sub" is a running sum per channel.
    # "Average" and "Paeth" depend on the byte just decoded, so they stay loops.
    low7 = int.from_bytes(b"\x7f" * stride, "big")
    top = int.from_bytes(b"\x80" * stride, "big")
    for y in range(h):
        s = y * (stride + 1)
        f = raw[s]
        if f == 0:
            line = raw[s + 1:s + 1 + stride]
        elif f == 2:
            a = int.from_bytes(raw[s + 1:s + 1 + stride], "big")
            b = int.from_bytes(prev, "big")
            line = (((a & low7) + (b & low7)) ^ ((a ^ b) & top)).to_bytes(stride, "big")
        elif f == 1:
            line = bytearray(raw[s + 1:s + 1 + stride])
            for c in range(ch):
                line[c::ch] = bytes(map((255).__and__, accumulate(line[c::ch])))
        elif f == 3:
            line = bytearray(raw[s + 1:s + 1 + stride])
            for x in range(ch):
                line[x] = (line[x] + (prev[x] >> 1)) & 255
            for x in range(ch, stride):
                line[x] = (line[x] + ((line[x - ch] + prev[x]) >> 1)) & 255
        elif f == 4:
            line = bytearray(raw[s + 1:s + 1 + stride])
            for x in range(ch):                         # left and upper-left are 0 here: Paeth picks "up"
                line[x] = (line[x] + prev[x]) & 255
            for x in range(ch, stride):
                a, up, c = line[x - ch], prev[x], prev[x - ch]
                pa, pb, pc = abs(up - c), abs(a - c), abs(a + up - 2 * c)
                line[x] = (line[x] + (a if pa <= pb and pa <= pc else up if pb <= pc else c)) & 255
        else:
            raise ValueError(f"row {y} has filter type {f}")
        out[y * stride:(y + 1) * stride] = line
        prev = line
    if ctype == 6:
        return w, h, bytes(out)
    n = w * h
    rgba = bytearray(n * 4)
    if ctype == 2:
        rgba[0::4], rgba[1::4], rgba[2::4], rgba[3::4] = out[0::3], out[1::3], out[2::3], b"\xff" * n
    elif ctype == 0:
        rgba[0::4] = rgba[1::4] = rgba[2::4] = out
        rgba[3::4] = b"\xff" * n
    elif ctype == 4:
        rgba[0::4] = rgba[1::4] = rgba[2::4] = out[0::2]
        rgba[3::4] = out[1::2]
    else:  # palette: one 256-entry lookup table per channel
        if not plte or max(out, default=0) * 3 + 3 > len(plte):
            raise ValueError("palette PNG without a palette entry for every index")
        pal = bytes(plte).ljust(768, b"\0")
        alpha = bytes(trns or b"")[:256].ljust(256, b"\xff")
        for k, table in enumerate((pal[0::3], pal[1::3], pal[2::3], alpha)):
            rgba[k::4] = out.translate(table)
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


# FreeImage format ids the engine accepts for an image file stored as-is inside TEXB0004 (seen in stock and Workshop
# textures: 13 PNG, 2 JPEG; 17 TARGA is the id FreeImage gives the one TGA the stock effects ship).
FIF = {"png": 13, "jpg": 2, "tga": 17}
FLAG_CLAMP = 2        # TEXI flags bit 1: clamp uvs at the edge. 0 = repeat (tiling noise and normal maps use 0)


def _sized(kind: str, w: int, h: int) -> tuple[str, int, int]:
    if not (0 < w <= 65535 and 0 < h <= 65535):          # far above the engine's own limit: this catches a damaged header
        raise ValueError(f"damaged {kind.upper()} header (size {w}x{h})")
    return kind, w, h


def picture(path) -> tuple[bytes, str, int, int]:
    """(file bytes, kind, width, height) of a PNG or JPEG on disk; a file that is neither, or a damaged one, raises
    ValueError naming the file."""
    data = Path(path).read_bytes()
    try:
        kind, w, h = image_size(data)
        whole(data, kind)
        return data, kind, w, h
    except (ValueError, struct.error, IndexError) as e:
        raise ValueError(f"{path}: {e}") from None


def whole(data: bytes, kind: str) -> None:
    """Raise ValueError when a picture file stops early: a PNG must walk chunk by chunk (each with a matching checksum)
    to IEND, a JPEG must end with its end-of-image marker. A header alone says nothing about the pixels behind it."""
    if kind == "png":
        i = 8
        while i + 12 <= len(data):
            n = struct.unpack(">I", data[i:i + 4])[0]
            end = i + 12 + n
            if end > len(data):
                break
            if zlib.crc32(data[i + 4:i + 8 + n]) != struct.unpack(">I", data[end - 4:end])[0]:
                raise ValueError(f"damaged PNG (chunk {data[i + 4:i + 8]!r} at byte {i} fails its checksum)")
            if data[i + 4:i + 8] == b"IEND":
                return
            i = end
        raise ValueError(f"truncated PNG (the file ends at byte {len(data)} before its IEND chunk)")
    if data.rfind(b"\xff\xd9", max(0, len(data) - 65536)) < 0:
        raise ValueError(f"truncated JPEG (no end-of-image marker in {len(data)} bytes)")


def image_size(data: bytes) -> tuple[str, int, int]:
    """(kind, width, height) of a PNG or JPEG file without decoding it."""
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        if len(data) < 24:
            raise ValueError("truncated PNG (no header)")
        w, h = struct.unpack(">II", data[16:24])
        return _sized("png", w, h)
    if data[:2] == b"\xff\xd8":
        i = 2
        while i + 9 < len(data):
            if data[i] != 0xFF:
                i += 1
                continue
            m = data[i + 1]
            if m in (0xD8, 0x01) or 0xD0 <= m <= 0xD7:
                i += 2
                continue
            n = struct.unpack(">H", data[i + 2:i + 4])[0]
            if 0xC0 <= m <= 0xCF and m not in (0xC4, 0xC8, 0xCC):
                h, w = struct.unpack(">HH", data[i + 5:i + 9])
                return _sized("jpg", w, h)
            i += 2 + n
        raise ValueError("JPEG without a frame header")
    raise ValueError("not a PNG or JPEG (convert it first, e.g. `magick in.webp out.png`)")


def embedded_tex(data: bytes, clamp: bool = True) -> tuple[bytes, dict]:
    """A PNG or JPEG file stored as-is in a .tex (TEXB0004 with a FreeImage format id): the engine decodes it at load.

    This is what the editor writes for imported images: any size, no padding, the file's own compression. Verified in
    Wallpaper Engine 2.8.52 as an image-layer texture (JPEG 1600x640, PNG 1920x1080) and as an effect mask (PNG).
      TEXV0005 TEXI0001, int32 format 0, flags, w, h, w, h, 4 bytes 00 00 00 ff, TEXB0004,
      int32 imageCount 1, freeImageFormat, 0, mipCount 1, then w, h, lz4 0, rawSize 0, fileSize, file bytes.
    """
    kind, w, h = image_size(data)
    head = MAGIC_V + MAGIC_I + struct.pack("<6i", 0, FLAG_CLAMP if clamp else 0, w, h, w, h) + b"\x00\x00\x00\xff"
    head += b"TEXB0004\0" + struct.pack("<4i", 1, FIF[kind], 0, 1) + struct.pack("<5i", w, h, 0, 0, len(data))
    return head + data, {"kind": "embedded", "file": kind, "image": [w, h], "texture": [w, h], "padded": False}


def mask_tex(w: int, h: int, gray: bytes) -> bytes:
    """One byte per pixel (format 9, R8), rows top to bottom: the format the editor writes for painted effect masks."""
    if len(gray) != w * h:
        raise ValueError("mask size does not match w*h")
    head = MAGIC_V + MAGIC_I + struct.pack("<6i", 9, FLAG_CLAMP, w, h, w, h) + b"\x00\x00\x00\xff"
    return head + b"TEXB0004\0" + struct.pack("<4i", 1, -1, 0, 1) + struct.pack("<5i", w, h, 0, len(gray), len(gray)) + gray


def video_tex(mp4: bytes, w: int, h: int) -> tuple[bytes, dict]:
    """mp4 bytes -> .tex bytes (video texture)."""
    if mp4[4:8] != b"ftyp":
        raise ValueError("not an mp4 (no ftyp box)")
    head = MAGIC_V + MAGIC_I + struct.pack("<6i", 0, 2 | FLAG_VIDEO, w, h, w, h) + b"\x00\x00\x00\x00"
    head += b"TEXB0004\0" + struct.pack("<9i", 1, -1, 0, 1, w, h, 0, 0, len(mp4))
    return head + mp4, {"kind": "video", "size": [w, h], "mp4_bytes": len(mp4)}


EMBEDDED_DATA = 91        # offset of the stored PNG, JPEG or mp4 in a TEXB0004 texture


def embedded_file(data: bytes) -> tuple[str, bytes] | None:
    """('png' | 'jpg', file bytes) when the texture stores a picture file as it is, else None."""
    if info(data).get("kind") != "embedded":
        return None
    body = data[EMBEDDED_DATA:]
    return ("png" if body[:4] == b"\x89PNG" else "jpg"), body


def info(data: bytes) -> dict:
    """Parse a .tex header (the layouts above; other variants are reported as unknown, and so is a truncated file)."""
    try:
        return _info(data)
    except struct.error:
        return {"kind": "unknown", "error": f"truncated .tex ({len(data)} bytes)", "bytes": len(data)}


def _info(data: bytes) -> dict:
    if data[:9] != MAGIC_V or data[9:18] != MAGIC_I:
        return {"kind": "unknown", "error": "missing TEXV0005/TEXI0001 header"}
    fmt, flags, tw, th, iw, ih = struct.unpack_from("<6i", data, 18)
    block = data[46:55].rstrip(b"\0").decode("ascii", "replace")
    r = {"format": fmt, "flags": flags, "texture": [tw, th], "image": [iw, ih], "block": block, "bytes": len(data)}
    if flags & FLAG_VIDEO and block == "TEXB0004":
        n = struct.unpack_from("<i", data, 87)[0]
        r.update(kind="video", mp4_bytes=n, complete=len(data) == EMBEDDED_DATA + n, mp4_ok=data[95:99] == b"ftyp")
    elif block == "TEXB0004" and struct.unpack_from("<i", data, 59)[0] != -1:
        fif, _, mips, w, h, _, _, size = struct.unpack_from("<8i", data, 59)
        r.update(kind="embedded", file={v: k for k, v in FIF.items()}.get(fif, f"fif{fif}"), mips=mips, mip0=[w, h],
                 data_bytes=size, complete=len(data) >= EMBEDDED_DATA + size)
    elif block == "TEXB0004":
        _, _, mips, w, h, lz4, raw, size = struct.unpack_from("<8i", data, 59)
        r.update(kind="image", mips=mips, mip0=[w, h], lz4=bool(lz4), data_bytes=size, complete=len(data) >= EMBEDDED_DATA + size)
    elif block == "TEXB0002":
        cnt, mips, w, h, lz4, raw, size = struct.unpack_from("<7i", data, 55)
        r.update(kind="image", images=cnt, mips=mips, mip0=[w, h], lz4=bool(lz4), data_bytes=size,
                 complete=len(data) >= 83 + size)
    else:
        r["kind"] = "unknown"
    return r
