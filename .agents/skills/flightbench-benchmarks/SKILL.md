---
name: flightbench-benchmarks
description: Run, resume, and audit FlightBench model benchmarks and update the README landing score, API cost, and latency charts. Use for cohort planning, comparing decision traces, inspecting campaign logs, or regenerating benchmark SVG and PNG assets.
---

# FlightBench benchmarks

## Run and audit

- Inventory existing results and partial attempts before spending credits or GPU time. Start with [benchmark data and methodology](../../../docs/benchmark/README.md), the trial CSV, and the relevant campaign status, then check the raw journals and episodes. Preserve the requested cohort, order, provider, and budget. For Colab setup, authentication, and artifact collection, use the [Colab runtime skill](../flightbench-colab-local-models/SKILL.md).
- Keep Easy, scoring V2, canonical `flightbench-v1` state and action IDs, 1× speed, and ten repeat seeds (42, 101, 202, …, 909). They are repeats of one calm-air setup, not different weather. Codex uses low reasoning. Lockstep waits for each reply on a fixed 2 Hz simulation schedule. For all new realtime runs, send the next request when the last reply arrives and apply responses on arrival. Preserve historical fixed 2 Hz / discard-stale evidence separately; don't pool it with the new policy.
- For an adaptive lockstep cohort, run seeds 42 and 101 first. Verify both replays and compare the physical results: terminal reason, score, touchdown (if any), and final simulator observation. If these match at the recorded precision, retain both journals but count one distinct outcome. Differences in choices or probabilities alone do not require eight more flights; document them without treating them as different landings. If the physical results differ, run the eight remaining seeds. A repeatable flight outcome is not a guarantee of identical model replies.
- Run all ten realtime flights for every benchmarked model, regardless of lockstep outcomes or latency. Don't stop because an early seed fails to land. A successful landing is a chart inclusion rule, not a rule for starting or finishing a realtime cohort.
- Keep the pinned model/runtime, simulator source and config, provider request/response JSONL, manifest and episode hash, replay, and per-seed status. Use [the campaign verifier](../../../examples/run_ten_trial_campaign.py) to check canonical input, action IDs, application times, and V2 replay. Reject truncated inputs and unauditable terminal states. A replay-verified crash, nose-first contact, or runway excursion is a scored failure. Controller/API errors, quota interruptions, or missing mid-flight commands are not. Check the sequence on both sides of any resume; if continuity cannot be proven, preserve the failed attempt and rerun that seed from the start. Never retry a valid flight just to get a higher score.

## Chart and README

- Preserve the existing columns and layout: **Realtime above Lockstep**, centered headings, left-aligned model names, family colors (Jev, Codex, Local, Decision API), and metrics aligned with their column headers. Keep the ten outcome boxes and legend: green successful landing, red failed landing, gray for the remaining slots when a verified repeated lockstep outcome counts once. Don't add score bars or a reasoning-effort column.
- Within each family, rank realtime rows by landing success rate, then best score. Rank all lockstep rows together by best score; a collapsed repeat or reference flight is not a comparable success rate. Put unscored rows last, fastest mean latency first. Compute best and average from successful flights only, show two decimals, and highlight only those two leaders per family and mode. Don't show a realtime row unless the verified cohort includes a successful landing; keep its failures in the data. Include verified lockstep failures. Recheck the realtime footnote when a new family lands.
- Keep cost and latency comparisons aligned to the documented same-mode reference; don't make up missing usage or rates. Use provider-recorded costs or logged billable usage times the official rate, including a billable final reply drained after the flight. Keep estimates separate from actual billing and local GPU costs. A low cost per realtime flight can also reflect fewer calls or an early crash, not better performance.
- Edit the [trial data and methodology](../../../docs/benchmark/README.md) and [exporter](../../../examples/build_trial_visuals.py), not the generated art. The README embeds the light and dark **PNGs**. Keep both SVG sources and regenerate both PNGs in the same pass. Leave the separate historical cost scatter plot alone unless asked to change it.

Run from the repo root after a data or chart change:

```sh
uv run --no-sync --with vl-convert-python==1.9.0 python -m examples.build_trial_visuals
uv run --no-sync --with pytest --with vl-convert-python==1.9.0 pytest -q tests/test_trial_visuals.py tests/test_benchmark_visuals.py tests/test_ten_trial_campaign.py
git diff --check
```

Use `--refresh-local` only where the original logs and replays are available. Confirm
both generated PNGs exist and both README theme links point to them. Keep work
unstaged unless the user explicitly asks to stage, commit, push, or deploy.
