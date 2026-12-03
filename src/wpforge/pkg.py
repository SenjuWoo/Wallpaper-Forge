"""Read and unpack Wallpaper Engine scene.pkg archives.

Layout (verified on Workshop packages PKGV0012..PKGV0023; all integers little-endian):
  uint32 n; n bytes ASCII version ("PKGV0001".."PKGV0024")
  uint32 count; count x (uint32 nameLen; name utf-8; uint32 offset; uint32 size)
  file data; each entry's offset is relative to the first byte after the table
"""
from __future__ import annotations

import struct
from pathlib import Path, PurePosixPath

CHUNK = 1 << 20


class PkgError(ValueError):
    """Not a scene.pkg, or a truncated/corrupt one."""


def _u32(f) -> int:
    b = f.read(4)
    if len(b) != 4:
        raise PkgError("truncated header")
    return struct.unpack("<I", b)[0]


def _table(f, file_size: int) -> tuple[str, int, list[tuple[str, int, int]]]:
    n = _u32(f)
    if not 0 < n <= 64:
        raise PkgError(f"implausible version length {n}")
    version = f.read(n).decode("ascii", "replace")
    if not version.startswith("PKGV"):
        raise PkgError(f"not a scene.pkg (version string {version!r})")
    count = _u32(f)
    if count > 1_000_000:
        raise PkgError(f"implausible entry count {count}")
    rows = []
    for _ in range(count):
        ln = _u32(f)
        if ln > 4096:
            raise PkgError(f"implausible name length {ln}")
        name = f.read(ln).decode("utf-8", "replace")
        off, size = _u32(f), _u32(f)
        rows.append((name, off, size))
    base = f.tell()
    for name, off, size in rows:
        if base + off + size > file_size:
            raise PkgError(f"entry {name!r} runs past the end of the file")
    return version, base, rows


def read_index(path: Path) -> dict:
    """Version and entry list of a scene.pkg without reading file data."""
    path = Path(path)
    with open(path, "rb") as f:
        version, base, rows = _table(f, path.stat().st_size)
    return {"version": version, "entries": [{"name": n, "size": s} for n, _, s in rows],
            "count": len(rows), "data_offset": base}


def _safe_target(out_dir: Path, name: str) -> Path | None:
    """out_dir/name, or None when the name is empty, absolute, has a drive, or climbs out with '..'."""
    norm = name.replace("\\", "/")
    parts = PurePosixPath(norm).parts
    if not parts or norm.startswith("/") or ":" in parts[0] or ".." in parts:
        return None
    target = (out_dir / Path(*parts)).resolve()
    if target != out_dir and out_dir not in target.parents:
        return None
    return target


def unpack(path: Path, out_dir: Path) -> dict:
    """Extract every entry of a scene.pkg into out_dir (streamed, one pass over the data). Entry names that would
    land outside out_dir are not written; they are listed under "skipped"."""
    path, out_dir = Path(path), Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_dir = out_dir.resolve()
    written, skipped, total = [], [], 0
    with open(path, "rb") as f:
        version, base, rows = _table(f, path.stat().st_size)
        for name, off, size in rows:
            target = _safe_target(out_dir, name)
            if target is None:
                skipped.append(name)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            f.seek(base + off)
            left = size
            with open(target, "wb") as o:
                while left:
                    b = f.read(min(CHUNK, left))
                    if not b:
                        raise PkgError(f"unexpected end of file in {name!r}")
                    o.write(b)
                    left -= len(b)
            written.append(name)
            total += size
    return {"version": version, "out_dir": str(out_dir), "files": len(written), "bytes": total, "skipped": skipped}
