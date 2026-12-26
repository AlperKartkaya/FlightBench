"""Standalone axonometric projection of verified FlightBench cohorts, in print coordinates."""

from base64 import b64encode
from html import escape
from math import cos, log10, radians, sin

from examples.build_benchmark_visuals import ROOT, THEMES

# The nose points along +x; +y recedes along the cost axis.
AZ, EL = radians(-10), radians(16)
AIRFRAME = ROOT / "docs/benchmark/assets/FlightBench_3d_chart_plane_design.png"
SCALES = {"realtime": (0, 0.032, 200, 500), "lockstep": (0.005, 5.8, 180, 6000)}


def position(score, cost, ms, mode):
    cmin, cmax, mmin, mmax = SCALES[mode]
    cost_fraction = log10(cost / cmin) / log10(cmax / cmin) if cmin else cost / cmax
    return 790 * score / 100, 440 * cost_fraction, 385 * log10(mmax / ms) / log10(mmax / mmin)


def project(x, y, z):
    across = cos(AZ) * x - sin(AZ) * y
    away = sin(AZ) * x + cos(AZ) * y
    return across, -sin(EL) * away - cos(EL) * z, cos(EL) * away - sin(EL) * z


def aircraft(i, color):
    # Use the provider shade at 40% luminance and retain the airframe's shading around it.
    contrast = 0.52
    luminance = " ".join(f"{contrast * weight:.5f}" for weight in (0.2126, 0.7152, 0.0722))
    matrix = " ".join(
        f"{luminance} 0 {channel / 255 - 0.4 * contrast:.5f}"
        for channel in bytes.fromhex(color[1:])
    )
    return (
        f'<filter id="paint-{i}" color-interpolation-filters="sRGB">'
        f'<feColorMatrix type="matrix" values="{matrix} 0 0 0 1.12 -0.06"/></filter>'
        f'<g id="aircraft-{i}"><g filter="url(#paint-{i})"><use href="#airframe"/></g>'
        '<use href="#canopy"/></g>'
    )


def render(rows, mode, colors, theme):
    palette = THEMES[theme]
    fg, muted, grid = (palette[key] for key in ("fg", "muted", "line"))
    lockstep = mode == "lockstep"
    label = "Lockstep" if lockstep else "Realtime"
    cmin, cmax, mmin, mmax = SCALES[mode]
    has_assumed_cost = any(row["cost_assumed"] for row in rows)
    if any(not (cmin <= r["cost"] <= cmax and mmin <= r["ms"] <= mmax) for r in rows):
        raise ValueError(f"{label} cohort is outside the plotted cost or latency range")
    cost_ticks = (0.005, 0.05, 0.5, 5) if lockstep else (0, 0.01, 0.02, 0.03)
    ms_ticks = (180, 300, 600, 1500, 5000) if lockstep else (200, 250, 300, 400, 500)
    score_ticks = (0, 25, 50, 75, 100)
    column_rows = (len(rows) + 1) // 2
    index_bottom = 656 + 29 * (column_rows - 1)
    height = index_bottom + (98 if has_assumed_cost else 72)

    def point(score, cost, ms=mmax):
        x, y, depth = project(*position(score, cost, ms, mode))
        return 160 + x, 492 + 0.86 * y, depth

    sprite = b64encode(AIRFRAME.read_bytes()).decode("ascii")
    # Center the visible airframe, not the transparent 418 × 418 canvas, on the data point.
    x, y, size = -26.85, -30.21, 51.97
    image = f'<image id="airframe" x="{x}" y="{y}" width="{size}" height="{size}" href="data:image/png;base64,{sprite}"/>'
    # Trace the canopy in source PNG coordinates so only the glass darkens.
    canopy = (
        f'<path id="canopy" transform="translate({x} {y}) scale({size / 418:.6f})" '
        'd="M272 192 C271 183 288 175 304 172 C319 168 328 174 339 178 L349 182 '
        'C340 191 315 197 293 198 C281 198 274 196 272 192Z" fill="#000" opacity=".42"/>'
    )
    s = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="{height}" viewBox="0 0 1200 {height}" role="img" aria-labelledby="title desc">',
        f'<title id="title">FlightBench · {label}</title>',
        '<desc id="desc">Aircraft fly right as their weighted landing score increases, rise as their latency falls, and appear nearer as their API cost falls.</desc>',
        "<defs>"
        + image
        + canopy
        + "".join(aircraft(i, colors[row["name"]]) for i, row in enumerate(rows))
        + "</defs>",
        f'<rect width="1200" height="{height}" fill="{palette["bg"]}"/>',
    ]

    def line(a, b, color, width=1):
        s.append(
            f'<path d="M{a[0]:.2f} {a[1]:.2f} L{b[0]:.2f} {b[1]:.2f}" stroke="{color}" stroke-width="{width}"/>'
        )

    def text(x, y, value, size, attr="", color=fg):
        s.append(
            f'<text x="{x:.2f}" y="{y:.2f}" fill="{color}" font-family="Helvetica Neue,Arial,sans-serif" font-size="{size}" {attr}>{escape(str(value))}</text>'
        )

    text(50, 55, label, 28, 'font-weight="650"')
    text(1150, 55, "FlightBench", 20, 'text-anchor="end"', muted)
    line((50, 77), (1150, 77), grid)

    corners = [point(x, c) for x, c in [(0, cmin), (100, cmin), (100, cmax), (0, cmax)]]
    for score in score_ticks:
        a, b = point(score, cmin), point(score, cmax)
        if 0 < score < 100:
            line(a, b, grid)
        text(a[0], a[1] + 29, score, 20, 'text-anchor="middle"', muted)
    for cost in cost_ticks:
        a, b = point(0, cost), point(100, cost)
        if cmin < cost < cmax:
            if b[1] - corners[2][1] >= 8:
                line(a, b, grid)
            else:
                line(b, (b[0] + 6, b[1]), muted)
        text(b[0] + 13, b[1] + 6, f"${cost:g}", 20, color=muted)
    for i, corner in enumerate(corners):
        line(corner, corners[(i + 1) % len(corners)], muted if i < 2 else grid, 1.6 if i < 2 else 1)

    a, b = point(0, cmin), point(0, cmin, mmin)
    # Separate the latency scale from aircraft at the near-left corner.
    axis_x = a[0] - 30
    line((axis_x, a[1]), (axis_x, b[1]), muted, 1.6)
    for ms in ms_ticks:
        _, y, _ = point(0, cmin, ms)
        line((axis_x - 6, y), (axis_x, y), muted)
        text(axis_x - 13, y + 6, ms, 20, 'text-anchor="end"', muted)
    text(axis_x + 8, b[1] - 10, "Latency · ms (log)", 19, 'font-weight="600"')
    text(axis_x + 8, b[1] + 14, "Faster ↑", 17, color=muted)
    text(560, 580, "Weighted landing score →", 21, 'text-anchor="middle" font-weight="600"')
    text(944, 365, "API cost / flight" + (" (log)" if lockstep else ""), 19, 'font-weight="600"')
    text(944, 389, "Cheaper toward the front", 17, color=muted)

    craft = []
    aircraft_scale = 1.3
    for i, row in enumerate(rows):
        a = point(row["score"], row["cost"])
        b = point(row["score"], row["cost"], row["ms"])
        color = colors[row["name"]]
        s.append(f'<ellipse cx="{a[0]:.2f}" cy="{a[1]:.2f}" rx="4" ry="2" fill="{color}"/>')
        craft.append((b[2], b[0], b[1], i))
    for _, x, y, i in sorted(craft, reverse=True):
        s.append(
            f'<use href="#aircraft-{i}" transform="translate({x:.2f} {y:.2f}) scale({aircraft_scale})"/>'
        )

    # Keep numeric callouts clear of neighboring jets and the near-left grid edges.
    occupied = [(x, y, 23 * aircraft_scale, 12 * aircraft_scale) for _, x, y, _ in craft]
    front_left, front_right = corners[:2]
    rear_left = corners[3]
    front_slope = (front_right[1] - front_left[1]) / (front_right[0] - front_left[0])
    left_slope = (rear_left[0] - front_left[0]) / (rear_left[1] - front_left[1])
    for _, x, y, i in sorted(craft, key=lambda marker: marker[2]):
        for dx, dy in [
            (0, -26),
            (0, 26),
            (21, -26),
            (-21, -26),
            (21, 26),
            (-21, 26),
            (41, 0),
            (-41, 0),
            (33, -26),
            (-33, -26),
            (33, 26),
            (-33, 26),
            (0, -44),
            (0, 44),
            (24, -44),
            (-24, -44),
            (24, 44),
            (-24, 44),
            (48, -44),
            (-48, -44),
            (48, 44),
            (-48, 44),
        ]:
            lx, ly = x + dx, y + dy
            front_y = front_left[1] + (lx - front_left[0]) * front_slope
            left_x = front_left[0] + (ly - front_left[1]) * left_slope
            if (
                lx > axis_x + 16
                and ly <= front_y - 13
                and (ly < rear_left[1] - 10 or abs(lx - left_x) >= 17)
                and all(
                    abs(lx - ox) >= w + 11 or abs(ly - oy) >= h + 10 for ox, oy, w, h in occupied
                )
            ):
                break
        else:
            raise ValueError(f"No callout space for {rows[i]['name']} ({mode})")
        occupied.append((lx, ly, 11, 10))
        text(
            lx,
            ly + 5,
            f"{i + 1:02}",
            17,
            f'text-anchor="middle" font-weight="600" stroke="{palette["bg"]}" stroke-width="3" paint-order="stroke"',
            muted,
        )

    line((50, 600), (1150, 600), grid)
    centered = 'text-anchor="middle"'
    for x in (50, 630):
        text(x + 157, 625, "Model", 17, centered, muted)
        text(x + 310, 625, "Weighted Score", 17, centered, muted)
        text(x + 407, 625, "Landed", 17, centered, muted)
        text(x + 489, 625, "Best Score", 17, centered, muted)
    for i, row in enumerate(rows):
        column, slot = divmod(i, column_rows)
        x, y = (50, 630)[column], 656 + 29 * slot
        text(x + 12, y, f"{i + 1:02}", 17, centered, muted)
        color = colors[row["name"]]
        s.append(f'<rect x="{x + 37}" y="{y - 12}" width="13" height="13" fill="{color}"/>')
        text(x + 62, y, row["name"] + ("*" if row["cost_assumed"] else ""), 19)
        text(x + 310, y, f"{row['score']:.2f}", 18, centered)
        text(x + 407, y, f"{row['landed']}/{row['n']}", 18, centered, muted)
        text(x + 489, y, f"{row['best']:.2f}", 18, centered)
    line((50, index_bottom + 21), (1150, index_bottom + 21), grid)
    text(
        50,
        index_bottom + 50,
        "Weighted Score = Best Score × Success Rate → Z-score sigmoid → hybrid KDE–CDF"
        if lockstep
        else "Weighted Score = Best Score × Success Rate",
        18,
        color=muted,
    )
    if has_assumed_cost:
        text(
            50,
            index_bottom + 76,
            "* No verified cost per flight; plotted at the same-mode Jev 1.14 cost.",
            18,
            color=muted,
        )
    return "".join(s) + "</svg>"
