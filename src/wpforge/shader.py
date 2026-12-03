"""Read Wallpaper Engine shader annotations and lint fragment shaders against WE's GLSL dialect.

WE reads the JSON comment after a uniform (`uniform float g_X; // {"material":"key",...}`) to build editor controls; the
`material` value is the key used in scene.json `constantshadervalues`. Verified against WE 2.8.52 built-in effects.
"""
from __future__ import annotations

import json
import re

UNIFORM_RE = re.compile(r"^\s*uniform\s+(\w+)\s+(\w+)\s*;\s*//\s*(\{.*\})\s*$")
COMBO_RE = re.compile(r"^\s*//\s*\[COMBO\]\s*(\{.*\})\s*$")

# WE translates its GLSL dialect to HLSL. These GLSL spellings are absent from every built-in effect (WE 2.8.52 scan) and
# are either rejected or mistranslated; the HLSL-style names on the right are what the built-ins use.
FORBIDDEN = {
    r"\bfract\s*\(": "use frac() (WE dialect)",
    r"\btexture2D\s*\(": "use texSample2D()",
    r"\btexture\s*\(": "use texSample2D()",
    r"\bgl_FragCoord\b": "derive pixel position from v_TexCoord and a resolution uniform",
    r"\biResolution\b|\biTime\b|\bmainImage\b": "Shadertoy names: use g_Time and v_TexCoord",
    r"\bprecision\s+\w+\s+float\b": "no precision qualifiers",
    r"\bmat2\s*\(": "mat2 constructors translate poorly: rotate with rotateVec2() or explicit math",
    r"\binverse\s*\(": "not available",
}
WARN = {
    r"\bmod\s*\(": "mod() differs from HLSL fmod for negatives; prefer frac()-based wrapping",
    r"\bwhile\s*\(": "unbounded loops are a GPU hang risk; use a for loop with a constant bound",
}


# HLSL keywords that are legal GLSL identifiers. WE compiles to HLSL (ps_5_0), so naming a variable one of these fails with
# X3000 "unexpected token" (seen live: `float line` in WE 2.8.52). `sample` is absent on purpose: built-in pulse.frag uses it.
HLSL_RESERVED = ("line", "point", "triangle", "lineadj", "triangleadj", "linear", "centroid", "noperspective", "nointerpolation",
                 "precise", "groupshared", "vector", "matrix", "string", "texture", "half", "dword", "register", "packoffset",
                 "technique", "pass", "compile", "snorm", "unorm", "row_major", "column_major", "cbuffer", "tbuffer",
                 "namespace", "sampler", "static", "extern", "export", "shared", "volatile", "inline", "typedef", "globallycoherent")
DECL_RE = re.compile(r"\b(?:float|int|uint|bool|vec[234]|ivec[234]|mat[234]|half)\s+(\w+)\s*(?:[=;,)\[])")


def parse_uniforms(frag: str) -> list[dict]:
    out = []
    for line in frag.splitlines():
        m = UNIFORM_RE.match(line)
        if not m:
            continue
        gtype, name, ann = m.groups()
        try:
            meta = json.loads(ann)
        except ValueError as e:
            out.append({"name": name, "glsl": gtype, "error": f"annotation is not JSON: {e}"})
            continue
        out.append({"name": name, "glsl": gtype, **meta})
    return out


def parse_combos(frag: str) -> list[dict]:
    out = []
    for line in frag.splitlines():
        m = COMBO_RE.match(line)
        if m:
            try:
                out.append(json.loads(m.group(1)))
            except ValueError as e:
                out.append({"error": f"combo annotation is not JSON: {e}"})
    return out


def material_keys(frag: str) -> dict[str, dict]:
    return {u["material"]: u for u in parse_uniforms(frag) if "material" in u}


def _strip_comments(src: str) -> str:
    src = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
    return re.sub(r"//[^\n]*", "", src)


def lint(frag: str) -> dict:
    errors: list[str] = []
    warnings: list[str] = []
    code = _strip_comments(frag)
    for pat, why in FORBIDDEN.items():
        if re.search(pat, code):
            errors.append(f"{pat.strip(chr(92) + 'b')}: {why}")
    for pat, why in WARN.items():
        if re.search(pat, code):
            warnings.append(f"{pat.strip(chr(92) + 'b')}: {why}")
    for m in re.finditer(r"smoothstep\s*\(\s*(-?[\d.]+)\s*,\s*(-?[\d.]+)\s*,", code):
        if float(m.group(1)) >= float(m.group(2)):
            warnings.append(f"smoothstep({m.group(1)}, {m.group(2)}, x): edge0 >= edge1 is undefined in GLSL; use 1.0 - smoothstep(lo, hi, x)")
    for m in DECL_RE.finditer(code):
        if m.group(1) in HLSL_RESERVED:
            errors.append(f"identifier '{m.group(1)}' is an HLSL keyword: WE compiles to HLSL and fails with X3000; rename it")
    if "void main()" not in code.replace("void main ()", "void main()"):
        errors.append("no void main()")
    if "gl_FragColor" not in code:
        errors.append("never writes gl_FragColor")
    for m in re.finditer(r"for\s*\(([^;]*);([^;]*);", code):
        cond = m.group(2)
        if not re.search(r"<=?\s*[\d.]+\s*$", cond.strip()) and not re.search(r"<=?\s*[A-Z_][A-Z0-9_]*\s*$", cond.strip()):
            errors.append(f"loop bound is not a constant: for({m.group(1)};{cond};...)")
    for u in parse_uniforms(frag):
        if "error" in u:
            errors.append(f"uniform {u['name']}: {u['error']}")
    opens, closes = code.count("{"), code.count("}")
    if opens != closes:
        errors.append(f"unbalanced braces ({opens} open, {closes} close)")
    return {"errors": errors, "warnings": warnings}
