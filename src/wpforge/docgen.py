"""The command reference, rendered from the live parser (docs/COMMANDS.md). `tools/gen_docs.py` writes it, `wpforge verify`
and the test suite compare it, so the reference cannot drift from the code."""
from __future__ import annotations


def render() -> str:
    from .verify import _cli
    _, caps = _cli("capabilities", "--full", "--examples")
    lines = ["# Command reference", "",
             "Generated from the live parser by `python tools/gen_docs.py`; do not edit by hand.", "",
             "Every command prints one JSON object on stdout; stderr stays empty. Exit codes: " +
             ", ".join(f"`{k}` {v}" for k, v in caps["exit_codes"].items()) + ".",
             "A usage error is JSON too (exit 2, stderr empty): `error`, `fix`, `next` (the command to run next), "
             "the command's `usage` and a working `example`.", ""]
    for c in caps["commands"]:
        lines += [f"## `wpforge {c['command']}`", "", c["help"] or "", ""]
        if c.get("example"):
            lines += [f"Example: `{c['example']}`", ""]
        if c["args"]:
            lines += ["| Argument | Required | Description |", "|---|---|---|"]
            for a in c["args"]:
                lines.append(f"| `{a['name']}` | {'yes' if a['required'] else 'no'} | {a['help'] or ''} |")
            lines.append("")
    return "\n".join(lines).rstrip() + "\n"
