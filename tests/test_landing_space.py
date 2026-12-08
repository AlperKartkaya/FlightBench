from base64 import b64decode
from itertools import pairwise
from math import erf, exp, sqrt
from xml.etree import ElementTree

import pytest

from examples.build_trial_visuals import ROOT, THEMES
from examples.landing_space.build import (
    DEFAULT_ALPHA,
    DEFAULT_BANDWIDTH,
    PALETTES,
    load_modes,
    lockstep_scores,
    provider_colors,
)
from examples.landing_space.distribution import render_distribution
from examples.landing_space.figure import AIRFRAME, SCALES, position, project, render


def test_weighted_score_keeps_sigmoid_baseline_and_order_only_in_lockstep():
    for mode, rows in load_modes().items():
        raw = [r["best"] * (r["landed"] / r["n"]) for r in rows]
        weighted = [row["score"] for row in rows]
        if mode == "lockstep":
            center = sum(raw) / len(raw)
            spread = (sum((value - center) ** 2 for value in raw) / len(raw)) ** 0.5
            baseline = [row["baseline_score"] for row in rows]
            assert baseline == pytest.approx([100 / (1 + exp(-(v - center) / spread)) for v in raw])
            assert weighted != baseline
            assert raw == sorted(raw, reverse=True)
            assert all(1 <= value <= 99 for value in weighted)
        else:
            assert weighted == pytest.approx(raw)
        assert weighted == sorted(weighted, reverse=True)


def test_gaussian_cdf_blend_uses_flight_scores_and_preserves_ties():
    scores = [30, 50, 50, 70]
    runs = [0, 20, 50, 70]
    spread = sqrt(200)
    result = lockstep_scores(scores, runs, 0.6, 0.3)
    for value, (baseline, hybrid) in zip(scores, result, strict=True):
        cdf = sum((1 + erf((value - run) / (spread * 0.3 * sqrt(2)))) / 2 for run in runs) / len(
            runs
        )
        assert hybrid == pytest.approx(1 + 98 * (0.4 * baseline / 100 + 0.6 * cdf))
    assert result[0][1] < result[1][1] == result[2][1] < result[3][1]
    assert lockstep_scores([40, 40], runs, 0.6, 0.3) == [(50, 50)] * 2
    assert lockstep_scores(scores, runs, 0.6, 0.2) != result
    assert lockstep_scores(scores, runs, 0, 0.3)[0][1] == pytest.approx(1 + 0.98 * result[0][0])
    with pytest.raises(ValueError):
        lockstep_scores(scores, runs, 1, 0.3)
    with pytest.raises(ValueError):
        lockstep_scores(scores, runs, 0.6, 0)


def test_distribution_artifacts_use_the_same_cohort_and_shared_score_scale():
    rows = load_modes()["lockstep"]
    ns = "{http://www.w3.org/2000/svg}"
    for theme in THEMES:
        suffix = "-light" if theme == "light" else ""
        asset = ROOT / "docs" / "benchmark" / f"landing-space-lockstep-distribution{suffix}"
        rendered = render_distribution(rows, theme, DEFAULT_ALPHA, DEFAULT_BANDWIDTH)
        assert rendered == asset.with_suffix(".svg").read_text()
        assert asset.with_suffix(".png").read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
        svg = ElementTree.fromstring(rendered)
        assert len(svg.findall(f"{ns}polyline")) == 3
        marks = svg.findall(f".//{ns}line/{ns}title")
        assert len(marks) == 3 * len(rows)
        assert [mark.text for mark in marks[: len(rows)]] == [
            f"{row['name']}: {row['best'] * row['landed'] / row['n']:.2f}" for row in rows
        ]


def test_camera_places_metric_leaders_high_right_and_near():
    for mode, rows in load_modes().items():
        projected = {
            r["name"]: project(*position(r["score"], r["cost"], r["ms"], mode)) for r in rows
        }
        assert (
            max(projected, key=lambda name: projected[name][0])
            == max(rows, key=lambda r: r["score"])["name"]
        )
        assert (
            min(projected, key=lambda name: projected[name][1])
            == min(rows, key=lambda r: r["ms"])["name"]
        )
        assert (
            min(projected, key=lambda name: projected[name][2])
            == min(rows, key=lambda r: r["cost"])["name"]
        )


@pytest.mark.parametrize("mode", ["realtime", "lockstep"])
def test_grid_has_rear_edge_and_model_callouts_clear_near_left_edges(mode):
    ns = "{http://www.w3.org/2000/svg}"
    rows = load_modes()[mode]
    cmin, cmax, _, mmax = SCALES[mode]

    def floor_point(score, cost):
        x, y, _ = project(*position(score, cost, mmax, mode))
        return 160 + x, 492 + 0.86 * y

    svg = ElementTree.fromstring(render(rows, mode, provider_colors(rows, "dark"), "dark"))
    rx, ry = floor_point(100, cmax)
    lx, ly = floor_point(0, cmax)
    assert any(
        p.get("d") == f"M{rx:.2f} {ry:.2f} L{lx:.2f} {ly:.2f}" for p in svg.findall(f"{ns}path")
    )
    left, right = floor_point(0, cmin), floor_point(100, cmin)
    callouts = [n for n in svg.findall(f"{ns}text") if n.get("paint-order") == "stroke"]
    assert len(callouts) == len(rows)
    for n in callouts:
        x, y = float(n.get("x")), float(n.get("y"))
        cy = y - 5
        edge_y = left[1] + (right[1] - left[1]) * (x - left[0]) / (right[0] - left[0])
        assert y < edge_y - 7
        if cy >= ly - 9:
            edge_x = left[0] + (lx - left[0]) * (cy - left[1]) / (ly - left[1])
            assert abs(x - edge_x) > 16


def test_provider_shades_and_readme_panels_match_rendered_cohorts():
    modes = load_modes()
    source = AIRFRAME.read_bytes()
    ns = "{http://www.w3.org/2000/svg}"
    readme = (ROOT / "README.md").read_text()
    assert readme.index("landing-space-realtime.png") < readme.index("landing-space-lockstep.png")
    for theme, palette in THEMES.items():
        for mode, rows in modes.items():
            colors = provider_colors(rows, theme)
            suffix = "-light" if theme == "light" else ""
            asset = ROOT / "docs" / "benchmark" / f"landing-space-{mode}{suffix}"
            svg = render(rows, mode, colors, theme)
            assert svg == asset.with_suffix(".svg").read_text()
            assert svg.count('<use href="#aircraft-') == len(rows)
            panel = ElementTree.fromstring(svg)
            (image,) = panel.findall(f"{ns}defs/{ns}image")
            assert image.attrib["id"] == "airframe"
            assert b64decode(image.attrib["href"].removeprefix("data:image/png;base64,")) == source
            canopy = panel.find(f"{ns}defs/{ns}path[@id='canopy']")
            assert canopy is not None and canopy.attrib["fill"] == "#000"
            assert svg.count('<use href="#canopy"/>') == len(rows)
            assert all(
                mark.attrib["transform"].endswith(" scale(1.3)")
                for mark in panel.findall(f"{ns}use")
            )
            assert {p.attrib["stroke"] for p in panel.findall(f"{ns}path")} == {
                palette["muted"],
                palette["line"],
            }
            assert [dot.attrib["fill"] for dot in panel.findall(f"{ns}ellipse")] == [
                colors[row["name"]] for row in rows
            ]
            assert ("plotted at the same-mode Jev 1.14 cost" in svg) == any(
                row["cost_assumed"] for row in rows
            )
            assert f'fill="{palette["bg"]}"/>' in svg
            assert "Easy / V2" not in svg
            assert ("Z-score sigmoid" in svg) == (mode == "lockstep")
            assert "Best Score × Success Rate" in svg
            for i in range(len(rows)):
                assert svg.count(f">{i + 1:02}</text>") == 2
                assert f'filter="url(#paint-{i})"><use href="#airframe"/>' in svg
            assert asset.with_suffix(".png").read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
            url = f"docs/benchmark/{asset.name}.png#gh-{theme}-mode-only"
            assert f"({url})]({url})" in readme


def test_local_models_keep_logged_cost_or_use_same_mode_jev_for_plotting():
    modes = load_modes()
    lockstep = {row["name"]: row for row in modes["lockstep"]}
    assert lockstep["Groundhog 1"]["cost"] == pytest.approx(377_266 * 0.035 / 1_000_000)
    assert lockstep["Groundhog 1"]["cost"] / lockstep["Jev 1.14"]["cost"] == pytest.approx(
        0.895602, abs=1e-6
    )
    assumed = {name: row["cost"] for name, row in lockstep.items() if row["cost_assumed"]}
    assert assumed == dict.fromkeys(
        ("Kudhab", "Strands Decider v2 31B", "H2O Lightning 31B"), lockstep["Jev 1.14"]["cost"]
    )
    assert not any(row["cost_assumed"] for row in modes["realtime"])
    assert all(row["name"] != "Groundhog 1" for row in modes["realtime"])


def test_shades_follow_weighted_score_in_each_mode():
    modes = load_modes()
    for theme in THEMES:
        best, worst = PALETTES[theme]["SubQ"]
        realtime = provider_colors(modes["realtime"], theme)
        lockstep = provider_colors(modes["lockstep"], theme)
        assert realtime["SubQ Snap 1.2"] == best
        assert realtime["SubQ Snap 1.3"] == worst
        assert lockstep["SubQ Snap 1.3"] == best

        for rows in modes.values():
            liquid = sorted(
                (r for r in rows if r["name"].startswith("Liquid ")), key=lambda r: -r["score"]
            )
            colors = provider_colors(rows, theme)
            shades = [bytes.fromhex(colors[r["name"]][1:]) for r in liquid]
            for better, worse in pairwise(shades):
                if theme == "light":
                    assert all(a > b for a, b in zip(better, worse))
                else:
                    assert all(a < b for a, b in zip(better, worse))


def test_index_reads_down_each_column_and_matches_its_score_headings():
    modes = load_modes()
    for mode, rows in modes.items():
        svg = render(rows, mode, provider_colors(rows, "dark"), "dark")
        elements = ElementTree.fromstring(svg).findall("{http://www.w3.org/2000/svg}text")
        labels = {
            (float(e.attrib["x"]), float(e.attrib["y"])): (
                e.text,
                e.attrib.get("text-anchor", "start"),
            )
            for e in elements
        }
        for x in (50, 630):
            assert [labels[x + dx, 625] for dx in (157, 310, 407, 489)] == [
                ("Model", "middle"),
                ("Weighted Score", "middle"),
                ("Landed", "middle"),
                ("Best Score", "middle"),
            ]
        split = (len(rows) + 1) // 2
        for i, row in enumerate(rows):
            x, slot = (50, i) if i < split else (630, i - split)
            y = 656 + 29 * slot
            assert [labels[x + dx, y] for dx in (12, 62, 310, 407, 489)] == [
                (f"{i + 1:02}", "middle"),
                (row["name"] + ("*" if row["cost_assumed"] else ""), "start"),
                (f"{row['score']:.2f}", "middle"),
                (f"{row['landed']}/{row['n']}", "middle"),
                (f"{row['best']:.2f}", "middle"),
            ]
