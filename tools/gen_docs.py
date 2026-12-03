"""Regenerate docs/COMMANDS.md from the live parser: python tools/gen_docs.py [--check]

--check exits 1 when the file is out of date (`wpforge verify` and the test suite make the same comparison), so the
command reference can never drift from the code.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from wpforge import docgen  # noqa: E402

OUT = ROOT / "docs" / "COMMANDS.md"

if __name__ == "__main__":
    text = docgen.render()
    if "--check" in sys.argv:
        current = OUT.read_text(encoding="utf-8") if OUT.is_file() else ""
        if current != text:
            print("docs/COMMANDS.md is out of date: run python tools/gen_docs.py", file=sys.stderr)
            sys.exit(1)
        sys.exit(0)
    OUT.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {OUT.relative_to(ROOT)}")
