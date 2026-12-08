---
name: flightbench-3d-charts
description: Update FlightBench's README 3D landing charts after adding a model or revising scores, labels, colors, or density scaling. Use the benchmark skill for running and auditing flights.
---

# FlightBench 3D charts

## Add a model

1. Follow the [benchmark skill](../flightbench-benchmarks/SKILL.md) for audit and cohort rules. The inputs are [verified trials](../../../docs/benchmark/ten-trial-results.csv) and the [local usage snapshot](../../../docs/benchmark/landing-space-local-usage.csv). Update the display name/family in [the trial exporter](../../../examples/build_trial_visuals.py) and provider palette in [the 3D exporter](../../../examples/landing_space/build.py). Plot only models with at least one verified successful landing. Count collapsed Lockstep repeats once.
2. Use API-equivalent costs from logged billable tokens (including a final logged Realtime response) and an exact-model public rate, or verified provider cost. Look beyond OpenRouter to vendor or other hosted APIs; do not use a substitute checkpoint's price or price an incomplete cohort. If a local cost is unknown, plot it at the same-mode Jev 1.14 cost with an asterisk. That fallback is only a position: leave the upper table's cost blank.

## Keep the chart conventions

- Realtime above Lockstep, faster higher, higher score right, cheaper nearer. Keep the colored dots on the floor, without lines connecting them to the aircraft. Put numbers close to their aircraft without leader lines or overlap with grid edges or other labels.
- List models down the left column, then down the right. Left-align model names and center metric headings and values. Keep Best Score distinct from Weighted Score.
- Keep one hue per provider and use final Weighted Score to order shades within it. Higher scores are darker on the dark theme and lighter on the light theme; use light but distinguishable aircraft on the light theme. Inspect both themes, not just the SVG source.
- The [transparent airframe PNG](../../../docs/benchmark/assets/FlightBench_3d_chart_plane_design.png) is the shared source. The renderer embeds it once per SVG and tints each marker with its provider shade; recheck the visual center and canopy outline if the source is replaced.
- Realtime uses Best Score × Success Rate. Lockstep keeps that product → Z-score → sigmoid, then blends the Gaussian KDE CDF with the sigmoid score. Preserve ordering and ties, keep hybrid scores in 1–99, and do not substitute ranks or equal spacing. Compare the unscaled, sigmoid, and hybrid scores on the same axis; measure dense bands and check isolated scores before tuning. See the [benchmark methodology](../../../docs/benchmark/README.md) for the KDE input and bandwidth convention.

## Rebuild and verify

From the repo root with `rsvg-convert` installed (omit the flags for defaults):

```sh
uv run --no-sync python -m examples.landing_space.build --alpha 0.8 --bandwidth 0.1
uv run --no-sync --with pytest --with vl-convert-python==1.9.0 pytest -q tests/test_landing_space.py tests/test_trial_visuals.py
```

Check both themes' SVG/PNG pairs at `docs/benchmark/landing-space-{realtime,lockstep,lockstep-distribution}[-light].{svg,png}` and the README links. Do not hand-edit generated art. If removing drafts, check README and docs references first; never remove a live artifact.
