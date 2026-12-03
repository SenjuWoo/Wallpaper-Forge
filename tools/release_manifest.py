"""Release paperwork for one archive: python tools/release_manifest.py <archive.zip> <out-folder> [--tag vX.Y.Z] [--commit SHA]

Writes two files next to the archive, both a pure function of the archive and the commit (no clock, no host name), so a
rebuild of the same tag gives the same bytes:
  MANIFEST.json  every file in the archive with its size and sha256 - what a download must contain
  RECEIPT.json   which commit and tag the archive was built from, its size and sha256, and how to rebuild and check it
"""
from __future__ import annotations

import hashlib
import json
import sys
import zipfile
from pathlib import Path


def manifest(archive: Path) -> dict:
    files = []
    with zipfile.ZipFile(archive) as z:
        for info in sorted(z.infolist(), key=lambda i: i.filename):
            if info.is_dir():
                continue
            data = z.read(info)
            files.append({"path": info.filename, "size": len(data), "sha256": hashlib.sha256(data).hexdigest()})
    return {"schema": 1, "archive": archive.name, "files": files, "count": len(files),
            "bytes": sum(f["size"] for f in files)}


def receipt(archive: Path, tag: str, commit: str, man: dict) -> dict:
    blob = archive.read_bytes()
    listing = json.dumps(man["files"], sort_keys=True, separators=(",", ":")).encode()
    return {"schema": 1, "archive": archive.name, "size": len(blob), "sha256": hashlib.sha256(blob).hexdigest(),
            "tag": tag, "commit": commit, "files": man["count"], "manifest_sha256": hashlib.sha256(listing).hexdigest(),
            "rebuild": f"git archive --format=zip --prefix=wallpaper-forge/ -o {archive.name} {tag or commit}",
            "check": "sha256sum -c SHA256SUMS ; every file of the extracted folder matches MANIFEST.json"}


def main(argv: list[str]) -> int:
    opts = {"--tag": "", "--commit": ""}
    rest = []
    it = iter(argv)
    for a in it:
        if a in opts:
            opts[a] = next(it, "")
        else:
            rest.append(a)
    if len(rest) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    archive, out = Path(rest[0]), Path(rest[1])
    out.mkdir(parents=True, exist_ok=True)
    man = manifest(archive)
    rec = receipt(archive, opts["--tag"], opts["--commit"], man)
    for name, obj in (("MANIFEST.json", man), ("RECEIPT.json", rec)):
        (out / name).write_text(json.dumps(obj, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"archive": rec["archive"], "sha256": rec["sha256"], "files": rec["files"]}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
