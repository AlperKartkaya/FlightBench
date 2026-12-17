"""Rebuild the README's 3D charts: python -m examples.landing_space.build (requires rsvg-convert)."""

import argparse
import csv
import subprocess
from math import erfc, exp, isfinite, sqrt
from statistics import mean, pstdev

from examples.build_benchmark_visuals import THEMES, load_rows
from examples.build_trial_visuals import (
    HISTORICAL_OUTPUT,
    MODELS,
    OUTPUT,
    SEEDS,
    SOURCE,
    merge_rows,
    summarize,
)
from examples.landing_space.distribution import render_distribution
from examples.landing_space.figure import render

DEFAULT_ALPHA = 0.8
DEFAULT_BANDWIDTH = 0.1

PALETTES = {
    "light": {
        "Jev": ("#a8c5fa", "#7299d5"),
        "Liquid": ("#9bdabd", "#65aa8c"),
        "SubQ": ("#cbb2f3", "#9f7ece"),
        "GPT-6": ("#f0b3a6", "#c78778"),
        "Gemini": ("#e9afd9", "#bc75ad"),
        "Microsoft": ("#ebc88f", "#be995e"),
        "Drex": ("#b5c3d5", "#889bb2"),
        "Perplexity": ("#a2d2ec", "#6ea7c8"),
        "Groundhog": ("#c3cd89", "#99a65f"),
        "Kudhab": ("#e5aebb", "#c08294"),
        "Strands": ("#b5bcec", "#8b96c5"),
        "H2O": ("#a3dbdb", "#6db4b7"),
    },
    "dark": {
        "Jev": ("#162e63", "#4d72af"),
        "Liquid": ("#0b3a2a", "#3c886c"),
        "SubQ": ("#331b59", "#7b57a4"),
        "GPT-6": ("#4d1c17", "#a55f50"),
        "Gemini": ("#6a285d", "#a95c97"),
        "Microsoft": ("#52330c", "#9f7a38"),
        "Drex": ("#293549", "#6e7e92"),
        "Perplexity": ("#103748", "#427b92"),
        "Groundhog": ("#68732c", "#848d51"),
        "Kudhab": ("#8b4357", "#a66777"),
        "Strands": ("#52648a", "#7585a8"),
        "H2O": ("#347579", "#50979a"),
    },
}


def provider_colors(rows, theme):
    scores = {row["name"]: row["score"] for row in rows}
    colors = {}
    for prefix, (best, worst) in PALETTES[theme].items():
        names = [name for name in scores if name.split()[0].split(".")[0] == prefix]
        ranking = sorted({scores[name] for name in names}, reverse=True)
        for name in names:
            fraction = ranking.index(scores[name]) / max(len(ranking) - 1, 1)
            rgb = []
            for offset in (1, 3, 5):
                start = int(best[offset : offset + 2], 16)
                end = int(worst[offset : offset + 2], 16)
                rgb.append(round(start + (end - start) * fraction))
            colors[name] = "#" + bytes(rgb).hex()
    if colors.keys() != scores.keys():
        raise ValueError(f"Missing provider palette for {scores.keys() - colors.keys()}")
    return colors


def lockstep_scores(weighted, run_scores, alpha, bandwidth):
    """Return the sigmoid baseline and the bounded Gaussian KDE–CDF blend."""
    if not 0 <= alpha < 1 or not (isfinite(bandwidth) and bandwidth > 0):
        raise ValueError("alpha must be in [0, 1) and bandwidth must be finite and positive")
    center, spread = mean(weighted), pstdev(weighted)
    if not spread:
        return [(50.0, 50.0)] * len(weighted)
    result = []
    for value in weighted:
        sigmoid = 1 / (1 + exp((center - value) / spread))
        # Integrate each Gaussian exactly; bandwidth is measured in baseline z-score units.
        cdf = mean(
            0.5 * erfc(((sample - value) / spread) / bandwidth / sqrt(2)) for sample in run_scores
        )
        result.append((100 * sigmoid, 1 + 98 * ((1 - alpha) * sigmoid + alpha * cdf)))
    return result


def load_modes(alpha=DEFAULT_ALPHA, bandwidth=DEFAULT_BANDWIDTH):
    with SOURCE.open() as f:
        trials = list(csv.DictReader(f))
    summary = summarize(trials)
    modes = {"realtime": [], "lockstep": []}
    for (mode, model), stats in summary.items():
        family, name, _ = MODELS[model]
        if (
            mode != "realtime"
            or stats["best"] is None
            or ("api_cost_usd" not in stats and family != "Local")
        ):
            continue
        modes["realtime"].append(
            {
                "name": name,
                "best": stats["best"],
                "cost": stats.get("api_cost_usd"),
                "ms": stats["mean_latency_s"] * 1000,
                "landed": stats["successful"],
                "n": stats["successful"] + stats["failed"],
            }
        )
    # Lockstep uses merge_rows so Codex costs/latencies and 1/1 collapsed repeats match ten-trial-*.png.
    reference_rows = merge_rows(load_rows(HISTORICAL_OUTPUT / "results.json"), summary)
    collapsed = {
        (row["family"], row["model"], row["effort"])
        for row in reference_rows
        if row["mode"] == "lockstep" and any(seg["kind"] == "repeat" for seg in row["segments"])
    }
    run_scores = [
        float(trial["score"])
        for trial in trials
        if trial["mode"] == "lockstep"
        and (int(trial["seed"]) == SEEDS[0] or MODELS[trial["model"]] not in collapsed)
    ]
    for row in reference_rows:
        if (
            row["mode"] != "lockstep"
            or row["trial_average_score"] is None
            or (row["api_cost_usd"] is None and row["family"] != "Local")
        ):
            continue
        kinds = [seg["kind"] for seg in row["segments"]]
        landed = kinds.count("success")
        n = len(kinds) - kinds.count("repeat")
        modes["lockstep"].append(
            {
                "name": row["model"],
                "best": row["score"],
                "cost": row["api_cost_usd"],
                "ms": row["mean_latency_s"] * 1000,
                "landed": landed,
                "n": n,
            }
        )
    for mode, rows in modes.items():
        for row in rows:
            row["cost_assumed"] = row["cost"] is None
            if row["cost_assumed"]:
                row["cost"] = summary[mode, "jev-1.14.0"]["api_cost_usd"]
            row["score"] = row["best"] * row["landed"] / row["n"]
        if mode == "lockstep" and rows:
            scores = lockstep_scores([row["score"] for row in rows], run_scores, alpha, bandwidth)
            for row, (baseline, score) in zip(rows, scores, strict=True):
                row.update(raw_score=row["score"], baseline_score=baseline, score=score)
        rows.sort(key=lambda r: -r["score"])
        assert all(
            r["landed"] and 0 <= r["score"] <= 100 and r["ms"] > 0 and r["cost"] >= 0 for r in rows
        )
    return modes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--alpha", type=float, default=DEFAULT_ALPHA, help="KDE-CDF weight [0, 1)")
    parser.add_argument(
        "--bandwidth", type=float, default=DEFAULT_BANDWIDTH, help="Gaussian width in z-score units"
    )
    args = parser.parse_args()
    if not 0 <= args.alpha < 1 or not (isfinite(args.bandwidth) and args.bandwidth > 0):
        parser.error("alpha must be in [0, 1) and bandwidth must be finite and positive")
    modes = load_modes(args.alpha, args.bandwidth)
    for theme in THEMES:
        figures = {
            mode: render(rows, mode, provider_colors(rows, theme), theme)
            for mode, rows in modes.items()
        }
        figures["lockstep-distribution"] = render_distribution(
            modes["lockstep"], theme, args.alpha, args.bandwidth
        )
        suffix = "-light" if theme == "light" else ""
        for name, figure in figures.items():
            stem = OUTPUT / f"landing-space-{name}{suffix}"
            svg = stem.with_suffix(".svg")
            svg.write_text(figure)
            subprocess.run(
                ["rsvg-convert", "-z", "2", str(svg), "-o", str(stem.with_suffix(".png"))],
                check=True,
            )


if __name__ == "__main__":
    main()
