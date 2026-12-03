"""OLED gate: measure captured frames for true black, brightness, motion and burn-in risk.

Rules live in data/oled-rules.json (thresholds with the reason for each). Input is the capture result (C# frame statistics).
"""
from __future__ import annotations

import json
from pathlib import Path

RULES = Path(__file__).resolve().parents[2] / "data" / "oled-rules.json"


def load_rules() -> dict:
    return json.loads(RULES.read_text(encoding="utf-8"))


def metrics(frames: list[dict]) -> dict:
    stats = [f["stats"] for f in frames]
    n = len(stats)
    zero = [s["zero"] / s["pixels"] for s in stats]
    near = [sum(s["hist"][:3]) / s["pixels"] for s in stats]          # max channel <= 2/255
    apl = [s["mean_luma"] / 255 for s in stats]
    peak = [max(i for i, c in enumerate(s["hist"]) if c) if any(s["hist"]) else 0 for s in stats]
    motion = []
    for a, b in zip(stats, stats[1:]):
        ga, gb = a["grid"], b["grid"]
        motion.append(sum(abs(x - y) for x, y in zip(ga, gb)) / len(ga))
    # burn-in proxy: fine cells whose brightest pixel stays lit and unchanged in every frame. Uses the per-cell maximum so a
    # thin static line is caught (a cell mean would dilute it); older captures without gridmax fall back to the mean grid.
    key, lit, still = ("gridmax", 60, 6) if n and "gridmax" in stats[0] else ("grid", 40, 4)
    static_bright = 0
    cells = len(stats[0][key]) if n else 0
    if n >= 2:
        for i in range(cells):
            vals = [s[key][i] for s in stats]
            if min(vals) > lit and (max(vals) - min(vals)) < still:
                static_bright += 1
    # how much of the picture is alive: cells in which more than 2% of the pixels changed between two neighbouring frames
    ch = [s["changed"] for s in stats[1:] if "changed" in s]
    coverage = (sum(1 for i in range(len(ch[0])) if max(c[i] for c in ch) > 0.02) / len(ch[0])) if ch else None
    share = [s["changed_share"] for s in stats[1:] if "changed_share" in s]
    return {
        "frames": n,
        "motion_coverage": round(coverage, 4) if coverage is not None else None,
        "changed_share": round(sum(share) / len(share), 4) if share else None,
        # per cell (64 x 36, rows top to bottom): the largest share of pixels that changed between two neighbouring frames
        "changed_grid": [round(max(c[i] for c in ch), 3) for i in range(len(ch[0]))] if ch else None,
        "grid_size": [64, 36] if ch and len(ch[0]) == 64 * 36 else None,
        "frame_size": [stats[0].get("w"), stats[0].get("h")] if n else None,
        "burn_in_grid": key,
        "true_black_ratio": round(min(zero), 4) if n else 0,
        "near_black_ratio": round(min(near), 4) if n else 0,
        "apl_mean": round(sum(apl) / n, 4) if n else 0,
        "apl_max": round(max(apl), 4) if n else 0,
        "peak_level": max(peak) if n else 0,
        "motion_mean": round(sum(motion) / len(motion), 3) if motion else 0,
        "static_bright_cells": static_bright,
        "grid_cells": cells,
        "blank": bool(n) and all(p <= 3 for p in peak),
    }


def scene_gate(m: dict, rules: dict | None = None) -> dict:
    """Gate for lit image scenes: it rendered, and enough of it moves. Thresholds and the measured reference range of
    strong Workshop scenes are in data/oled-rules.json (`scene`)."""
    t = (rules or load_rules())["scene"]
    cov, share = m.get("motion_coverage"), m.get("changed_share")
    checks = [("not_blank", not m["blank"], "frames are not all black (the scene rendered)")]
    if m["frames"] < 2 or cov is None:
        checks.append(("frames", False, "needs >= 2 frames to measure motion"))
    else:
        checks.append(("alive", cov >= t["min_motion_coverage"] and share >= t["min_changed_share"],
                       f"motion coverage >= {t['min_motion_coverage']} of the picture and >= {t['min_changed_share']} of the pixels change between frames"))
    ref = t["reference"]
    notes = []
    if cov is not None and cov < ref["motion_coverage"][0]:
        notes.append(f"motion coverage {cov} is below the range measured on strong Workshop scenes with their cameras moving "
                     f"({ref['motion_coverage'][0]}-{ref['motion_coverage'][1]}): look at motion.jpg and bring more REGIONS to life "
                     "(masked motions, particles); a camera shake raises the number without adding life")
    return {"pass": all(c[1] for c in checks), "profile": "scene", "checks": [{"id": c[0], "pass": c[1], "rule": c[2]} for c in checks],
            "notes": notes}


def gate(m: dict, rules: dict | None = None, profile: str = "oled") -> dict:
    r = rules or load_rules()
    if profile == "scene":
        return scene_gate(m, r)
    t = r["thresholds"]
    checks = [
        ("not_blank", not m["blank"], "frames are not all black (the scene rendered)"),
        ("true_black", m["true_black_ratio"] >= t["min_true_black_ratio"], f"share of pixels at exact 0 >= {t['min_true_black_ratio']}"),
        ("apl", m["apl_max"] <= t["max_apl"], f"average picture level <= {t['max_apl']} (OLED power, ABL dimming)"),
        ("motion", m["motion_mean"] >= t["min_motion"], f"mean grid change between frames >= {t['min_motion']} (animated)"),
        ("burn_in", m["static_bright_cells"] / max(1, m["grid_cells"]) <= t["max_static_bright_fraction"],
         f"static bright area <= {t['max_static_bright_fraction'] * 100:.1f}% of the screen"),
    ]
    if m["frames"] < 2:
        checks.append(("frames", False, "needs >= 2 frames for motion and burn-in checks"))
    return {"pass": all(c[1] for c in checks), "profile": "oled", "checks": [{"id": c[0], "pass": c[1], "rule": c[2]} for c in checks]}
