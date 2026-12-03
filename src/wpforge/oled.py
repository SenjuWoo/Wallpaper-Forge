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
    return {
        "frames": n,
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


def gate(m: dict, rules: dict | None = None) -> dict:
    r = rules or load_rules()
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
    return {"pass": all(c[1] for c in checks), "checks": [{"id": c[0], "pass": c[1], "rule": c[2]} for c in checks]}
