"""Read any Wallpaper Engine .tex texture: parse the header and decode mip 0 to PNG (or extract the embedded file).

Layout (checked against every .tex in the WE 2.8.52 assets/materials folder and 8 Workshop scenes):

  b"TEXV0005\\0" b"TEXI0001\\0"
  int32 format, flags, texW, texH, imgW, imgH             (offset 18)
  [int32 depth]                                          (flags & 64, seen only on the assets/materials/lut files:
                                                          32 there, read as the depth of a 32^3 LUT - inferred)
  4 bytes (often 00 00 00 ff; meaning unknown)
  b"TEXB000n\\0"  n = 1..4                               (offset 46, or 50 for volume textures)
  int32 imageCount; [int32 freeImageFormat (n >= 3)]; [int32 0 (n == 4; 0 on every sample, video ones included)]
  per image: int32 mipCount, then per mip:
     n == 1: w, h, [depth], size              + size bytes
     n >= 2: w, h, [depth], lz4, rawSize, size + size bytes  (lz4 == 1: one raw LZ4 block that inflates to rawSize)
  optional trailer b"TEXS000n\\0": sprite sheet (flags & 4); TEXS0003 = int32 frames, frameW, frameH + 8 floats/frame

freeImageFormat != -1: each mip is a complete image file (FreeImage enum: 13 PNG, 2 JPEG, ...), stored as-is.
freeImageFormat == -1: raw pixels in `format` (0 RGBA8888, 4 DXT5, 6 DXT3, 7 DXT1, 8 RG88, 9 R8), mip 0 is
texW x texH and the visible image is its top-left imgW x imgH. flags & 32: the mip is an mp4 (video texture).
"""
from __future__ import annotations

import mmap
import struct
import time
import zlib
from pathlib import Path

MAGIC_V, MAGIC_I = b"TEXV0005\0", b"TEXI0001\0"
# Format ids as defined in the engine's assets/shaders/common_fragment.h; DECODABLE are the ones seen in real files.
FORMATS = {0: "RGBA8888", 1: "RGB888", 2: "RGB565", 3: "ETC1_RGB8", 4: "DXT5", 5: "ETC2_RGBA8", 6: "DXT3", 7: "DXT1",
           8: "RG88", 9: "R8", 10: "RG1616F", 11: "R16F", 12: "BC7"}
DECODABLE = {"RGBA8888", "DXT5", "DXT3", "DXT1", "RG88", "R8"}
# Only bits whose meaning the samples prove: 4 is set exactly on the 53 files with a TEXS trailer, 32 on the mp4
# textures, 64 on the 28 colour LUTs (extra depth int). Bits 1, 2, 0x80000, 0x800000 also occur; meaning unverified.
FLAG_NAMES = {4: "sprite", 32: "video", 64: "volume"}
FLAG_SPRITE, FLAG_VIDEO, FLAG_VOLUME = 4, 32, 64
# FreeImage FREE_IMAGE_FORMAT ids -> (name, file extension)
FREE_IMAGE = {0: ("BMP", "bmp"), 1: ("ICO", "ico"), 2: ("JPEG", "jpg"), 10: ("PCX", "pcx"), 13: ("PNG", "png"),
              17: ("TARGA", "tga"), 18: ("TIFF", "tif"), 24: ("DDS", "dds"), 25: ("GIF", "gif"), 26: ("HDR", "hdr"),
              29: ("EXR", "exr"), 35: ("WEBP", "webp")}
_SNIFF = ((b"\x89PNG", "png"), (b"\xff\xd8\xff", "jpg"), (b"GIF8", "gif"), (b"BM", "bmp"), (b"DDS ", "dds"))


class TexError(ValueError):
    """The bytes are not a .tex variant this module understands (or are truncated)."""


# ---------------------------------------------------------------------------------------------------------------- LZ4

def lz4_block_decompress(data: bytes, raw_size: int) -> bytes:
    """Inflate one raw LZ4 block (no frame header). Overlapping matches (offset < length) repeat the pattern."""
    src, n, i = data, len(data), 0
    dst = bytearray()
    while i < n:
        tok = src[i]
        i += 1
        lit = tok >> 4
        if lit == 15:
            while True:
                b = src[i]
                i += 1
                lit += b
                if b != 255:
                    break
        if lit:
            dst += src[i:i + lit]
            i += lit
        if i >= n:  # the last sequence carries literals only
            break
        off = src[i] | src[i + 1] << 8
        i += 2
        ml = tok & 15
        if ml == 15:
            while True:
                b = src[i]
                i += 1
                ml += b
                if b != 255:
                    break
        ml += 4
        start = len(dst) - off
        if off == 0 or start < 0:
            raise TexError(f"lz4: bad match offset {off} at output {len(dst)}")
        if off >= ml:
            dst += dst[start:start + ml]
        else:
            pat = dst[start:]
            q, r = divmod(ml, off)
            dst += pat * q + pat[:r]
    if len(dst) != raw_size:
        raise TexError(f"lz4: inflated to {len(dst)} bytes, header says {raw_size}")
    return bytes(dst)


# ------------------------------------------------------------------------------------------------------------- pixels

def _c565(c: int) -> tuple[int, int, int]:
    r, g, b = c >> 11 & 31, c >> 5 & 63, c & 31
    return r << 3 | r >> 2, g << 2 | g >> 4, b << 3 | b >> 2


_IDX4 = [tuple(v >> s & 3 for s in (0, 2, 4, 6)) for v in range(256)]          # one colour row byte -> 4 indices
_IDX12 = [tuple(v >> s & 7 for s in (0, 3, 6, 9)) for v in range(4096)]      # one DXT5 alpha row -> 4 indices
_NIB2 = [bytes(((v & 15) * 17, (v >> 4) * 17)) for v in range(256)]          # one DXT3 alpha byte -> 2 alphas


def _color_rows(blk: bytes, four: bool) -> tuple[bytes, bytes, bytes, bytes]:
    """8-byte BC1 colour block -> 4 rows of 16 RGBA bytes. `four` forces 4-colour mode (always so in DXT3/DXT5)."""
    c0, c1 = blk[0] | blk[1] << 8, blk[2] | blk[3] << 8
    r0, g0, b0 = _c565(c0)
    r1, g1, b1 = _c565(c1)
    if four or c0 > c1:
        p2 = bytes(((2 * r0 + r1) // 3, (2 * g0 + g1) // 3, (2 * b0 + b1) // 3, 255))
        p3 = bytes(((r0 + 2 * r1) // 3, (g0 + 2 * g1) // 3, (b0 + 2 * b1) // 3, 255))
    else:
        p2 = bytes(((r0 + r1) // 2, (g0 + g1) // 2, (b0 + b1) // 2, 255))
        p3 = b"\0\0\0\0"  # DXT1 punch-through: transparent black
    pal = (bytes((r0, g0, b0, 255)), bytes((r1, g1, b1, 255)), p2, p3)
    out = []
    for y in range(4):
        a, b, c, d = _IDX4[blk[4 + y]]
        out.append(pal[a] + pal[b] + pal[c] + pal[d])
    return tuple(out)


def _alpha5_rows(blk: bytes) -> tuple[bytes, bytes, bytes, bytes]:
    """8-byte BC3 alpha block -> 4 rows of 4 alpha bytes."""
    a0, a1 = blk[0], blk[1]
    if a0 > a1:
        ap = [a0, a1] + [((7 - k) * a0 + k * a1) // 7 for k in range(1, 7)]
    else:
        ap = [a0, a1] + [((5 - k) * a0 + k * a1) // 5 for k in range(1, 5)] + [0, 255]
    bits = int.from_bytes(blk[2:8], "little")
    return tuple(bytes(ap[k] for k in _IDX12[bits >> (12 * y) & 0xFFF]) for y in range(4))


def _alpha3_rows(blk: bytes) -> tuple[bytes, bytes, bytes, bytes]:
    """8-byte BC2 explicit 4-bit alpha block -> 4 rows of 4 alpha bytes."""
    return tuple(_NIB2[blk[2 * y]] + _NIB2[blk[2 * y + 1]] for y in range(4))


def dxt_to_rgba(data: bytes, w: int, h: int, fmt: str) -> bytes:
    """Decode DXT1/DXT3/DXT5 (BC1/BC2/BC3) to RGBA8888 rows (w x h). Identical blocks are decoded once."""
    bw, bh = (w + 3) // 4, (h + 3) // 4
    bsize = 8 if fmt == "DXT1" else 16
    if len(data) < bw * bh * bsize:
        raise TexError(f"{fmt}: {len(data)} bytes, need {bw * bh * bsize} for {w}x{h}")
    pw, ph = bw * 4, bh * 4
    stride = pw * 4
    out = bytearray(stride * ph)
    alpha = bytearray(pw * ph) if fmt != "DXT1" else None
    alpha_rows = _alpha5_rows if fmt == "DXT5" else _alpha3_rows
    four = fmt != "DXT1"
    ccache: dict = {}
    acache: dict = {}
    pos = 0
    for by in range(bh):
        row0 = by * 4 * stride
        arow0 = by * 4 * pw
        for bx in range(bw):
            if alpha is not None:
                ablk = data[pos:pos + 8]
                rows = acache.get(ablk)
                if rows is None:
                    rows = acache[ablk] = alpha_rows(ablk)
                o = arow0 + bx * 4
                alpha[o:o + 4] = rows[0]
                alpha[o + pw:o + pw + 4] = rows[1]
                alpha[o + 2 * pw:o + 2 * pw + 4] = rows[2]
                alpha[o + 3 * pw:o + 3 * pw + 4] = rows[3]
                pos += 8
            cblk = data[pos:pos + 8]
            pos += 8
            rows = ccache.get(cblk)
            if rows is None:
                rows = ccache[cblk] = _color_rows(cblk, four)
            o = row0 + bx * 16
            out[o:o + 16] = rows[0]
            out[o + stride:o + stride + 16] = rows[1]
            out[o + 2 * stride:o + 2 * stride + 16] = rows[2]
            out[o + 3 * stride:o + 3 * stride + 16] = rows[3]
        if len(ccache) > 200_000:
            ccache.clear()
        if len(acache) > 200_000:
            acache.clear()
    if alpha is not None:
        out[3::4] = alpha
    return _crop(bytes(out), pw, ph, w, h)


def r8_to_rgba(data: bytes, w: int, h: int) -> bytes:
    """R8 -> gray RGBA, alpha 255 (shows a mask as painted; the engine samples masks as .r and, when R8 is an albedo
    texture, expands it to vec4(1, 1, 1, r))."""
    n = w * h
    v = bytes(data[:n])
    out = bytearray(n * 4)
    out[0::4] = v
    out[1::4] = v
    out[2::4] = v
    out[3::4] = b"\xff" * n
    return bytes(out)


def rg88_to_rgba(data: bytes, w: int, h: int) -> bytes:
    """RG88 -> R=G=B = byte 0, A = byte 1: the engine's own expansion (ConvertTexture0Format returns _sample.rrrg in
    assets/shaders/common_fragment.h). Particle sheets (swirl_0: byte 0 = 255, shape in byte 1) look right this way;
    two-channel flow maps show their x in gray and y in alpha."""
    n = w * h
    lum, cov = bytes(data[0:2 * n:2]), bytes(data[1:2 * n:2])
    out = bytearray(n * 4)
    out[0::4] = lum
    out[1::4] = lum
    out[2::4] = lum
    out[3::4] = cov
    return bytes(out)


def _crop(rgba: bytes, w: int, h: int, cw: int, ch: int) -> bytes:
    if (cw, ch) == (w, h):
        return rgba
    s, cs = w * 4, cw * 4
    return b"".join(rgba[y * s:y * s + cs] for y in range(ch))


def write_png(path: Path, w: int, h: int, rgba: bytes) -> None:
    """RGBA8 rows -> PNG (filter 0 on every row, zlib level 6)."""
    if len(rgba) < w * h * 4:
        raise ValueError("rgba shorter than w*h*4")

    def chunk(typ: bytes, body: bytes) -> bytes:
        return struct.pack(">I", len(body)) + typ + body + struct.pack(">I", zlib.crc32(typ + body) & 0xFFFFFFFF)

    comp = zlib.compressobj(6)
    stride, parts = w * 4, []
    step = max(1, (1 << 20) // max(stride, 1))  # feed ~1 MB at a time
    for y0 in range(0, h, step):
        rows = b"".join(b"\0" + rgba[y * stride:(y + 1) * stride] for y in range(y0, min(h, y0 + step)))
        parts.append(comp.compress(rows))
    parts.append(comp.flush())
    Path(path).write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
                           + chunk(b"IDAT", b"".join(parts)) + chunk(b"IEND", b""))


# ------------------------------------------------------------------------------------------------------------- header

def _i32(data, pos: int, n: int = 1):
    if pos + 4 * n > len(data):
        raise TexError(f"truncated at offset {pos}")
    v = struct.unpack_from(f"<{n}i", data, pos)
    return v if n > 1 else v[0]


def _parse(data) -> dict:
    """Parse the header and mip table of `data` (bytes or mmap); raises TexError for anything unsupported."""
    if len(data) < 55 or data[:9] != MAGIC_V or data[9:18] != MAGIC_I:
        raise TexError("missing TEXV0005/TEXI0001 header")
    fmt, flags, tw, th, iw, ih = _i32(data, 18, 6)
    r: dict = {"kind": "image", "format": FORMATS.get(fmt, f"unknown({fmt})"), "format_id": fmt, "flags": flags,
               "flag_names": [v for k, v in FLAG_NAMES.items() if flags & k], "texture": [tw, th], "image": [iw, ih]}
    pos = 46
    if data[46:50] != b"TEXB" and data[50:54] == b"TEXB":  # volume texture: extra int32 depth at 42
        r["depth"] = _i32(data, 42)
        pos = 50
    tag = bytes(data[pos:pos + 9])
    if not (tag[:7] == b"TEXB000" and tag[7:8] in (b"1", b"2", b"3", b"4") and tag[8] == 0):
        raise TexError(f"unknown block tag {tag!r} (flags {flags})")
    ver = tag[7] - 48
    r["block"] = tag[:8].decode()
    pos += 9
    count = _i32(data, pos)
    pos += 4
    fif = None
    if ver >= 3:
        fif = _i32(data, pos)
        pos += 4
    if ver >= 4:
        r["block_field3"] = _i32(data, pos)  # 0 on every sample (video textures included); not a video flag
        pos += 4
    if not 0 < count <= 4096:
        raise TexError(f"implausible image count {count}")
    vol = "depth" in r
    images = []
    for _ in range(count):
        mc = _i32(data, pos)
        pos += 4
        if not 0 <= mc <= 32:
            raise TexError(f"implausible mip count {mc}")
        mips = []
        for _ in range(mc):
            if ver == 1:
                vals = _i32(data, pos, 4 if vol else 3)
                pos += 4 * len(vals)
                w, h, size = vals[0], vals[1], vals[-1]
                lz4, raw = 0, size
            else:
                vals = _i32(data, pos, 6 if vol else 5)
                pos += 4 * len(vals)
                w, h = vals[0], vals[1]
                lz4, raw, size = vals[-3:]
            if size < 0 or pos + size > len(data):
                raise TexError(f"mip data truncated (size {size} at {pos}, file {len(data)})")
            mips.append({"w": w, "h": h, "lz4": bool(lz4), "raw": raw, "size": size, "offset": pos})
            pos += size
        images.append(mips)
    if not images[0]:
        raise TexError("image 0 has no mips")
    r["images"] = count
    r["mips"] = images[0]
    if fif is not None and fif != -1:
        r["free_image"] = FREE_IMAGE.get(fif, (f"FIF{fif}", "bin"))[0]
        r["free_image_id"] = fif
    m0 = images[0][0]
    head = bytes(data[m0["offset"]:m0["offset"] + 12])
    if flags & FLAG_VIDEO or head[4:8] == b"ftyp":
        r["kind"] = "video"
    elif fif is not None and fif != -1:
        r["kind"] = "embedded"
    elif r["format"] not in DECODABLE:  # header still parsed; decode() reports it instead of guessing pixels
        r["kind"], r["error"] = "unknown", f"pixel format {r['format']} is not decodable"
    tail = bytes(data[pos:pos + 9])
    if tail[:4] == b"TEXS":
        sp: dict = {"version": tail[:8].decode("ascii", "replace")}
        if len(data) >= pos + 13:
            sp["frames"] = _i32(data, pos + 9)
        if tail[:8] == b"TEXS0003" and len(data) >= pos + 21:
            sp["frame_size"] = list(_i32(data, pos + 13, 2))
        r["sprite"] = sp
    elif pos < len(data):
        r["trailing_bytes"] = len(data) - pos
    r["bytes"] = len(data)
    return r


def header(data) -> dict:
    """Parsed header of .tex bytes (or an mmap). Unsupported variants come back as {kind: "unknown", error}."""
    try:
        return _parse(data)
    except (TexError, struct.error, IndexError) as e:
        return {"kind": "unknown", "error": str(e), "bytes": len(data)}


def header_file(path: Path) -> dict:
    """header() for a file on disk without reading mip data into memory."""
    with open(path, "rb") as f:
        if Path(path).stat().st_size == 0:
            return {"kind": "unknown", "error": "empty file", "bytes": 0}
        with mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as mm:
            return header(mm)


# ------------------------------------------------------------------------------------------------------------- decode

def _ext(payload: bytes, fif_ext: str) -> str:
    for magic, ext in _SNIFF:
        if payload.startswith(magic):
            return ext
    if payload[:4] == b"RIFF" and payload[8:12] == b"WEBP":
        return "webp"
    return fif_ext


def decode(tex_path: Path, out_stem: Path) -> dict:
    """Decode mip 0 of image 0: raw formats -> `<out_stem>.png` cropped to the image size; embedded image files ->
    `<out_stem>.<ext>` as stored; video -> `<out_stem>.mp4`. Never raises for bad input: returns {kind, error}."""
    t0 = time.perf_counter()
    tex_path, out_stem = Path(tex_path), Path(out_stem)
    try:
        if tex_path.stat().st_size == 0:
            return {"kind": "unknown", "error": "empty file"}
        with open(tex_path, "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as mm:
            h = header(mm)
            if h["kind"] == "unknown":
                return h
            m0 = h["mips"][0]
            out_stem.parent.mkdir(parents=True, exist_ok=True)
            r = {"kind": h["kind"], "images": h["images"], "flags": h["flags"]}
            if h["kind"] == "video":
                out = out_stem.with_name(out_stem.name + ".mp4")
                with open(out, "wb") as o:
                    for p in range(m0["offset"], m0["offset"] + m0["size"], 1 << 24):
                        o.write(mm[p:min(p + (1 << 24), m0["offset"] + m0["size"])])
                r.update(out=str(out), size=h["image"], format="mp4", bytes=m0["size"])
            else:
                payload = mm[m0["offset"]:m0["offset"] + m0["size"]]
                if m0["lz4"]:
                    payload = lz4_block_decompress(payload, m0["raw"])
                if h["kind"] == "embedded":
                    ext = _ext(payload, FREE_IMAGE.get(h["free_image_id"], ("", "bin"))[1])
                    out = out_stem.with_name(out_stem.name + "." + ext)
                    out.write_bytes(payload)
                    r.update(out=str(out), size=[m0["w"], m0["h"]], format=h["free_image"], bytes=len(payload))
                else:
                    w, hh, fmt = m0["w"], m0["h"], h["format"]
                    if fmt.startswith("DXT"):
                        rgba = dxt_to_rgba(payload, w, hh, fmt)
                    else:
                        need = w * hh * {"RGBA8888": 4, "RG88": 2, "R8": 1}[fmt]
                        if len(payload) < need:
                            raise TexError(f"{fmt}: {len(payload)} bytes, need {need} for {w}x{hh}")
                        rgba = (bytes(payload[:need]) if fmt == "RGBA8888" else
                                rg88_to_rgba(payload, w, hh) if fmt == "RG88" else r8_to_rgba(payload, w, hh))
                    cw, ch = min(h["image"][0], w) or w, min(h["image"][1], hh) or hh
                    rgba = _crop(rgba, w, hh, cw, ch)
                    out = out_stem.with_name(out_stem.name + ".png")
                    write_png(out, cw, ch, rgba)
                    r.update(out=str(out), size=[cw, ch], format=fmt, texture=[w, hh])
            if "sprite" in h:
                r["sprite"] = h["sprite"]
            r["ms"] = round((time.perf_counter() - t0) * 1000)
            return r
    except (TexError, struct.error, IndexError, KeyError, OSError, ValueError) as e:
        return {"kind": "unknown", "error": f"{type(e).__name__}: {e}"}
