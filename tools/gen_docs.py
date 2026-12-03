"""Regenerate docs/COMMANDS.md from the live parser: python tools/gen_docs.py [--check]

--check exits 1 when the file is out of date (CI and the test suite run it), so the command reference can never drift
from the code.
"""
import io
import json
import sys
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from wpforge import cli  # noqa: E402

OUT = ROOT / "docs" / "COMMANDS.md"


def render() -> str:
    buf = io.StringIO()
    with redirect_stdout(buf):
        cli.main(["capabilities"])
    caps = json.loads(buf.getvalue())
    lines = ["# Command reference", "",
             "Generated from the live parser by `python tools/gen_docs.py`; do not edit by hand.", "",
             "Every command prints one JSON object. Exit codes: " +
             ", ".join(f"`{k}` {v}" for k, v in caps["exit_codes"].items()) + ".", ""]
    for c in caps["commands"]:
        lines += [f"## `wpforge {c['command']}`", "", c["help"] or "", ""]
        if c["args"]:
            lines += ["| Argument | Required | Description |", "|---|---|---|"]
            for a in c["args"]:
                lines.append(f"| `{a['name']}` | {'yes' if a['required'] else 'no'} | {a['help'] or ''} |")
            lines.append("")
    return "\n".join(lines).rstrip() + "\n"


if __name__ == "__main__":
    text = render()
    if "--check" in sys.argv:
        current = OUT.read_text(encoding="utf-8") if OUT.is_file() else ""
        if current != text:
            print("docs/COMMANDS.md is out of date: run python tools/gen_docs.py", file=sys.stderr)
            sys.exit(1)
        sys.exit(0)
    OUT.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {OUT.relative_to(ROOT)}")
