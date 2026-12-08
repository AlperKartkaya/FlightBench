"""Compare the three Lockstep score distributions on common axes."""

from html import escape
from math import ceil, exp, pi, sqrt

from examples.build_benchmark_visuals import THEMES

PLOT_BANDWIDTH = 3


def render_distribution(rows, theme, alpha, bandwidth):
    """Render one density curve and one rug per scoring method, without jitter."""
    if not rows:
        raise ValueError("Cannot plot an empty Lockstep cohort")
    palette = THEMES[theme]
    bg, fg, muted, grid = (palette[k] for k in ("bg", "fg", "muted", "line"))
    before, after = ("#9baec3", "#70cfbb") if theme == "dark" else ("#57708a", "#0d776a")
    raw = "#e8ac72" if theme == "dark" else "#9e5c24"
    series = [
        ("Unscaled", "raw_score", raw, 321, ' stroke-dasharray="2 4" stroke-linecap="round"'),
        ("Sigmoid only", "baseline_score", before, 346, ' stroke-dasharray="6 5"'),
        ("Hybrid KDE–CDF", "score", after, 371, ""),
    ]
    xs = range(101)
    # The comparison uses the same smoothing in score points, independent of KDE scaling.
    densities = [
        [
            sum(exp(-0.5 * ((x - r[key]) / PLOT_BANDWIDTH) ** 2) for r in rows)
            * 100
            / (len(rows) * PLOT_BANDWIDTH * sqrt(2 * pi))
            for x in xs
        ]
        for _, key, _, _, _ in series
    ]
    ymax = max(2, 2 * ceil(max(map(max, densities)) / 2))

    def chart_x(score):
        return 170 + 9.6 * score

    def chart_y(density):
        return 293 - 180 * density / ymax

    s = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="451" viewBox="0 0 1200 451" role="img" aria-labelledby="title desc">',
        '<title id="title">Lockstep weighted score distribution</title>',
        '<desc id="desc">Score densities and exact per-model marks compare unscaled Best Score times Success Rate, sigmoid, and hybrid KDE-CDF scores on one scale from 0 to 100.</desc>',
        f'<rect width="1200" height="451" fill="{bg}"/>',
    ]

    def text(x, y, value, size, *, color=muted, anchor="start", weight=400):
        s.append(
            f'<text x="{x:.2f}" y="{y:.2f}" fill="{color}" font-family="Helvetica Neue,Arial,sans-serif" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}">{escape(str(value))}</text>'
        )

    def line(x1, y1, x2, y2, color=grid):
        s.append(
            f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" stroke="{color}"/>'
        )

    text(50, 55, "Lockstep score distribution", 33, color=fg, weight=650)
    text(1150, 54, f"Scaling: α = {alpha:g}  ·  bandwidth = {bandwidth:g}", 18, anchor="end")
    line(50, 76, 1150, 76)
    text(170, 102, "Density (% of models per score point)", 16)
    text(1130, 102, f"Same {PLOT_BANDWIDTH}-point smoothing for all curves", 16, anchor="end")
    for density in (0, ymax / 2, ymax):
        y = chart_y(density)
        line(170, y, 1130, y)
        text(157, y + 5, f"{density:g}%", 16, anchor="end")
    for tick in (0, 25, 50, 75, 100):
        x = chart_x(tick)
        line(x, 113, x, 383)
        text(x, 404, tick, 17, anchor="middle")

    for (label, key, color, rug_y, dash), density in zip(series, densities, strict=True):
        points = " ".join(
            f"{chart_x(x):.2f},{chart_y(y):.2f}" for x, y in zip(xs, density, strict=True)
        )
        s.append(
            f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="2.75"{dash}/>'
        )
        text(50, rug_y + 5, label, 15, color=color, weight=600)
        for row in rows:
            x = chart_x(row[key])
            title = escape(f"{row['name']}: {row[key]:.2f}")
            s.append(
                f'<line x1="{x:.2f}" y1="{rug_y - 6}" x2="{x:.2f}" y2="{rug_y + 6}" stroke="{color}" stroke-width="2"><title>{title}</title></line>'
            )
    text(650, 431, "Weighted Score", 19, color=fg, anchor="middle", weight=600)
    return "".join(s) + "</svg>"
