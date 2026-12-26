"""The README uses complete cohorts, not historical best-run selections."""

import csv
import json
import struct
import xml.etree.ElementTree as ET

import pytest

from examples import build_trial_visuals
from examples.build_benchmark_visuals import display_rows, figure_spec, load_rows
from examples.build_trial_visuals import (
    A100,
    A100_FOLLOWUP,
    AUDITED_DECISION_CAMPAIGN,
    AUDITED_LOCKSTEP_REPEATS,
    COLAB_CAMPAIGN,
    COLAB_FOUR_MODELS,
    CONTINUOUS_DECISION_CAMPAIGN,
    DECISION_REALTIME_MODELS,
    H2O_MODEL,
    HISTORICAL_OUTPUT,
    LIQUID_LOCKSTEP_CAMPAIGN,
    MS_11_REALTIME,
    OUTPUT,
    ROOT,
    SNAP_13_CAMPAIGN,
    SOL_MODEL,
    SOURCE,
    THEMES,
    chart,
    decision_flight_cost,
    jev_flight_cost,
    merge_rows,
    summarize,
)


@pytest.fixture
def trials():
    with SOURCE.open(newline="") as handle:
        return list(csv.DictReader(handle))


def test_cohorts_keep_modes_separate_and_average_only_successful_flights(trials):
    results = summarize(trials)
    a100_cohorts = {
        (t["mode"], t["model"]) for t in trials if t["campaign"] in (A100, A100_FOLLOWUP)
    }
    decision_cohorts = {
        (t["mode"], t["model"])
        for t in trials
        if t["campaign"] in (MS_11_REALTIME, *DECISION_REALTIME_MODELS)
    }
    new_cohorts = {
        (t["mode"], t["model"]) for t in trials if t["campaign"] == AUDITED_DECISION_CAMPAIGN
    }
    colab_cohorts = {
        (t["mode"], t["model"])
        for t in trials
        if t["campaign"] in (COLAB_CAMPAIGN, COLAB_FOUR_MODELS)
    }
    continuous_cohorts = {
        (t["mode"], t["model"]) for t in trials if t["campaign"] == CONTINUOUS_DECISION_CAMPAIGN
    }
    liquid_lockstep = {
        (t["mode"], t["model"]) for t in trials if t["campaign"] == LIQUID_LOCKSTEP_CAMPAIGN
    }
    snap_13 = {(t["mode"], t["model"]) for t in trials if t["campaign"] == SNAP_13_CAMPAIGN}
    assert snap_13 == {(mode, "subq-snap-1.3") for mode in ("lockstep", "realtime")}
    assert new_cohorts == {("lockstep", model) for model in AUDITED_LOCKSTEP_REPEATS} | {
        ("realtime", "drex-max-v1.2"),
        ("realtime", "antdigital/lingdt-decision-fast-1.0:free"),
    }
    assert len(results) == (
        23
        + len(
            a100_cohorts
            | decision_cohorts
            | new_cohorts
            | continuous_cohorts
            | colab_cohorts
            | liquid_lockstep
            | snap_13
        )
    )
    assert all(
        mode == "realtime"
        and results[mode, model]["successful"] + results[mode, model]["failed"] == 10
        for mode, model in decision_cohorts
    )
    assert all(
        results[key]["successful"] + results[key]["failed"] == (1 if key[0] == "lockstep" else 10)
        for key in a100_cohorts
    )
    assert sum(mode == "realtime" for mode, _ in results) == (
        7
        + len(decision_cohorts)
        + sum(
            mode == "realtime"
            for mode, _ in a100_cohorts | new_cohorts | continuous_cohorts | colab_cohorts | snap_13
        )
    )
    gemini = results["lockstep", "gemini-decision-2"]
    assert gemini["repeated"] and gemini["successful"] == 1
    assert gemini["best"] == 62.34
    assert gemini["api_cost_usd"] == pytest.approx(0.035343)
    assert results["realtime", "gemini-decision-2"]["failed"] == 10
    assert results["realtime", "jev-1.13.0"] | {"mean_latency_s": None} == {
        "mean_latency_s": None,
        "api_cost_usd": pytest.approx(0.0295522374),
        "successful": 7,
        "failed": 3,
        "best": 77.586,
        "average": pytest.approx(44.3002857143),
    }
    assert results["realtime", "jev-1.14.0"] | {"mean_latency_s": None} == {
        "mean_latency_s": None,
        "api_cost_usd": pytest.approx(0.0296864568),
        "successful": 8,
        "failed": 2,
        "best": 79.302,
        "average": pytest.approx(53.4795),
    }
    assert results["lockstep", "jev-1.14.0"] | {"mean_latency_s": None} == {
        "mean_latency_s": None,
        "api_cost_usd": pytest.approx(0.0147435036),
        "successful": 7,
        "failed": 3,
        "best": 79.825,
        "average": pytest.approx(75.1961428571),
    }
    assert results["lockstep", "gpt-6-luna"] | {"mean_latency_s": None} == {
        "mean_latency_s": None,
        "api_cost_usd": pytest.approx(0.0137289),
        "successful": 0,
        "failed": 10,
        "best": None,
        "average": None,
    }


def test_unfinished_a100_cohort_is_not_exported(tmp_path, monkeypatch):
    monkeypatch.setattr(build_trial_visuals, "ROOT", tmp_path)
    evidence = tmp_path / "docs/evaluations" / A100
    evidence.mkdir(parents=True)
    (evidence / "groundhog-1-status.json").write_text(
        '{"protocol":"one-lockstep-ten-realtime","state":"running",'
        '"groups":{"groundhog-1":[{"mode":"realtime","seed":42}]}}'
    )
    assert list(build_trial_visuals.a100_trials()) == []


def test_a100_followup_adds_only_verified_lockstep_rows(trials):
    followup = [t for t in trials if t["campaign"] == A100_FOLLOWUP]
    assert {(t["model"], t["mode"], t["status"], float(t["score"])) for t in followup} == {
        ("strands-decider-31B-gemma4-v2-2611", "lockstep", "landed", 74.504),
        ("kudhab", "lockstep", "landed", 67.141),
        ("karpo-decision-31B", "lockstep", "runway_excursion", 0.0),
    }
    rows = merge_rows(load_rows(HISTORICAL_OUTPUT / "results.json"), summarize(trials))
    assert all(row["family"] != "Local" for row in rows if row["mode"] == "realtime")
    by_name = {row["model"]: row for row in rows if row["mode"] == "lockstep"}
    assert by_name["Strands Decider v2 31B"]["trial_best"] == "74.50"
    assert by_name["Kudhab"]["trial_average"] == "67.14"
    assert by_name["Karpo Decision 31B"]["segments"][-1]["kind"] == "fail"


def test_unfinished_decision_realtime_cohort_is_not_exported(tmp_path, monkeypatch):
    campaign = next(iter(DECISION_REALTIME_MODELS))
    evidence = tmp_path / "docs/evaluations" / campaign
    evidence.mkdir(parents=True)
    (evidence / "status.json").write_text('{"state":"running","groups":{"current":[{}]}}')
    output = tmp_path / "trials.csv"
    monkeypatch.setattr(build_trial_visuals, "CAMPAIGNS", (campaign,))
    monkeypatch.setattr(build_trial_visuals, "ROOT", tmp_path)
    monkeypatch.setattr(build_trial_visuals, "SOURCE", output)
    build_trial_visuals.refresh_local()
    assert list(csv.DictReader(output.read_text().splitlines())) == []


def test_imported_trials_survive_refresh(tmp_path, monkeypatch, trials):
    output = tmp_path / "trials.csv"
    output.write_bytes(SOURCE.read_bytes())
    monkeypatch.setattr(build_trial_visuals, "SOURCE", output)
    monkeypatch.setattr(build_trial_visuals, "ROOT", tmp_path)
    monkeypatch.setattr(build_trial_visuals, "CAMPAIGNS", ())
    build_trial_visuals.refresh_local()
    assert list(csv.DictReader(output.read_text().splitlines())) == [
        row
        for row in trials
        if row["campaign"]
        in (
            AUDITED_DECISION_CAMPAIGN,
            CONTINUOUS_DECISION_CAMPAIGN,
            LIQUID_LOCKSTEP_CAMPAIGN,
            SNAP_13_CAMPAIGN,
            COLAB_CAMPAIGN,
            COLAB_FOUR_MODELS,
        )
    ]


def test_colab_trials_count_repeated_lockstep_once_and_hide_realtime_failures(trials):
    evidence = json.loads((OUTPUT / "colab-h2o-lockstep-status.json").read_text())
    runs = evidence["lockstep_runs"]
    assert len(runs) == 10 and all(r["replay_verified"] for r in runs)
    assert {r["quality"] for r in runs} == {9.849}
    results = summarize(trials)
    assert results["lockstep", H2O_MODEL]["mean_latency_s"] == runs[0]["lat_ms"] / 1000
    rows = merge_rows(load_rows(HISTORICAL_OUTPUT / "results.json"), results)
    by_key = {(r["mode"], r["model"]): r for r in display_rows(rows)}
    for model, name, score, outcome in (
        (H2O_MODEL, "H2O Lightning 31B", "9.85", "success"),
        ("t-tech/T-Decision-1-27B", "T-Decision 1 27B", "—", "fail"),
        ("vllm-sr/d3-turbo", "d3-turbo", "—", "fail"),
    ):
        row = by_key["lockstep", name]
        assert (row["trial_best"], row["trial_average"]) == (score, score)
        assert [s["kind"] for s in row["segments"]] == ["repeat"] * 9 + [outcome]
        assert row["latency_comparison"] != "—"
        assert results["realtime", model]["failed"] == 10
        assert ("realtime", name) not in by_key


def test_audited_decision_repeats_and_realtime_outcomes(trials):
    results = summarize(trials)
    rows = merge_rows(load_rows(HISTORICAL_OUTPUT / "results.json"), results)
    by_key = {(r["mode"], r["model"]): r for r in display_rows(rows)}
    for name, green, best, average in (
        ("SubQ Snap 1.2", 8, "67.34", "62.99"),
        ("Drex Max v1.2", 1, "28.97", "28.97"),
    ):
        locked = by_key["lockstep", name]
        assert [s["kind"] for s in locked["segments"]] == ["repeat"] * 9 + ["fail"]
        assert locked["trial_best"] == locked["trial_average"] == "—"
        realtime = by_key["realtime", name]
        assert [s["kind"] for s in realtime["segments"]] == ["success"] * green + ["fail"] * (
            10 - green
        )
        assert (realtime["trial_best"], realtime["trial_average"]) == (best, average)
    liquid = by_key["lockstep", "Liquid d1.3-ultra"]
    assert (liquid["trial_best"], liquid["trial_average"]) == ("67.74", "67.74")
    assert [s["kind"] for s in liquid["segments"]] == ["repeat"] * 9 + ["success"]
    for name in ("Perplexity Decider v1.3", "LingDT Decision Fast 1.0"):
        free = by_key["lockstep", name]
        assert (free["cost_text"], free["cost_comparison"]) == ("$0.0000", "0.0×")
    changed = next(r for r in trials if r["model"] == "drex-max-v1.2" and r["mode"] == "lockstep")
    changed.update(status="landed", score="61")
    with pytest.raises(ValueError, match="conflicting outcomes"):
        summarize(trials)


@pytest.mark.parametrize(
    "damage",
    ["duplicate", "incomplete", "provider_error", "missing_sol_cost", "missing_decision_cost"],
)
def test_invalid_cohort_is_rejected(trials, damage):
    if damage == "duplicate":
        trials.append(trials[0])
    elif damage == "incomplete":
        trials.pop(0)
    elif damage == "missing_sol_cost":
        next(row for row in trials if row["model"] == SOL_MODEL)["api_cost_usd"] = ""
    elif damage == "missing_decision_cost":
        next(row for row in trials if row["model"] == "gemini-decision-1")["api_cost_usd"] = ""
    else:
        trials[0]["status"] = "controller_error"
    with pytest.raises(ValueError):
        summarize(trials)


def test_local_lockstep_cannot_count_an_extra_flight(trials):
    row = next(t for t in trials if t["model"] == "bison-1" and t["mode"] == "lockstep")
    trials.append(row | {"seed": 101, "run_id": "cbd2641b-b742-4f4f-af55-3b342fa2fefe"})
    with pytest.raises(ValueError, match="complete cohort"):
        summarize(trials)


def test_readme_assets_reproduce_with_realtime_first(trials):
    results = summarize(trials)
    rows = merge_rows(load_rows(HISTORICAL_OUTPUT / "results.json"), results)
    segment_kinds = [
        segment["kind"]
        for mode in ("realtime", "lockstep")
        for row in rows
        if row["mode"] == mode
        for segment in row["segments"]
    ]
    readme = (ROOT / "README.md").read_text()
    ns = {"s": "http://www.w3.org/2000/svg"}
    for theme in THEMES:
        path = OUTPUT / f"ten-trial-{theme}.svg"
        png = path.with_suffix(".png")
        assert f"docs/benchmark/{png.name}#gh-{theme}-mode-only" in readme
        raw = path.read_text()
        svg = ET.fromstring(raw)
        header = png.read_bytes()[:24]
        assert header[:8] == b"\x89PNG\r\n\x1a\n"
        assert struct.unpack(">II", header[16:24]) == (
            2 * int(svg.get("width")),
            2 * int(svg.get("height")),
        )
        labels = [" ".join(node.itertext()) for node in svg.findall(".//s:text", ns)]
        assert labels.index("REALTIME") < labels.index("LOCKSTEP")
        mode_titles = [
            node for node in svg.findall(".//s:text", ns) if node.text in ("REALTIME", "LOCKSTEP")
        ]
        assert [node.get("text-anchor") for node in mode_titles] == ["middle", "middle"]
        assert [node.get("font-size") for node in mode_titles] == ["17px", "17px"]
        realtime_note = "No other evaluated model achieved a successful realtime landing."
        assert labels.index("REALTIME") < labels.index(realtime_note) < labels.index("LOCKSTEP")
        for header in ("BEST SCORE", "AVERAGE SCORE", "API COST PER FLIGHT", "MEAN LATENCY"):
            assert labels.count(header) == 2
        assert labels.count("COMPARISON") == 4
        assert labels.count("MODEL") == 2
        assert "MODEL / REASONING EFFORT" not in labels
        assert not any((label or "").startswith("LANDING SCORE / 100") for label in labels)
        assert labels[-7:-1] == [
            "Models are ranked by success rate and best score, or by mean latency if unscored.",
            "All Codex runs shown used low reasoning effort.",
            "Local costs are hosted-rate estimates based on recorded flight tokens.",
            "Successful landing",
            "Failed landing",
            "Same outcome, not a separate landing",
        ]
        outcome_headings = {"Single counted outcome", "Multiple counted outcomes"}
        assert outcome_headings.isdisjoint(labels)
        assert not any(" · " in label for label in labels if label)
        model_nodes = [
            node
            for node in svg.findall(".//s:text", ns)
            if "; label:" in node.get("aria-label", "")
        ]
        model_labels = [node.text for node in model_nodes]
        assert {node.get("fill") for node in model_nodes} == {THEMES[theme]["fg"]}
        assert {node.get("text-anchor") for node in model_nodes} == {"start"}
        local = (
            ("strands-decider-31B-gemma4-v2-2611", "Strands Decider v2 31B"),
            ("kudhab", "Kudhab"),
            ("groundhog-1", "Groundhog 1"),
            (H2O_MODEL, "H2O Lightning 31B"),
            ("strands-decider-26b-a4b-gemma4-v2-2611", "Strands v2 26B-A4B"),
            ("karpo-decision-31B", "Karpo Decision 31B"),
            ("vllm-sr/d3-turbo", "d3-turbo"),
            ("t-tech/T-Decision-1-27B", "T-Decision 1 27B"),
            ("bison-1", "Bison 1"),
            ("glide-v1.2", "GLiDE v1.2"),
            ("pplx-decider-v1.3", "Decider v1.3 27B"),
            ("knowline-31b-gen2", "KnowLine-31B Gen2"),
        )
        assert model_labels == [
            "Jev 1.14",
            "Jev 1.13",
            "Jev 1.16",
            "SubQ Snap 1.2",
            "Liquid d1.2",
            "Liquid d1.2-ultra",
            "Liquid d1-ultra",
            "SubQ Snap 1.3",
            "Liquid d1.3-ultra",
            "Drex Max v1.2",
            "Perplexity Decider v1.3",
            "Jev 1.14",
            "Jev 1.13",
            "Jev 1.16",
            "GPT-6 Luna",
            "GPT-6.2 Sol",
            "GPT-6.3 Astra",
            "GPT-6.1 Sol",
            "GPT-6.1 Terra",
            "GPT-6 Astra",
            *[label for model, label in local if ("lockstep", model) in results],
            "SubQ Snap 1.3",
            "Liquid d1.2",
            "Liquid d1.2-ultra",
            "Liquid d1.3-ultra",
            "Liquid d1-ultra",
            "Gemini Decision 2",
            "Microsoft Decision 1.1",
            "Luna Decision API",
            "SubQ Snap 1.2",
            "Perplexity Decider v1.3",
            "Drex Max v1.2",
            "Microsoft Decision 1",
            "LingDT Decision Fast 1.0",
            "Gemini Decision 1",
        ]
        headings = [
            node.get("fill")
            for node in svg.findall(".//s:text", ns)
            if "; heading:" in node.get("aria-label", "")
        ]
        groups = THEMES[theme]["groups"]
        realtime_groups = dict.fromkeys(r["family"] for r in rows if r["mode"] == "realtime")
        assert headings == [*(groups[group] for group in realtime_groups), *groups.values()]
        segments = [
            node for node in svg.iter() if node.get("aria-label", "").startswith("segment_x:")
        ]
        assert len(segments) == len(segment_kinds)
        colors = dict(zip(("success", "fail", "repeat"), THEMES[theme]["outcomes"], strict=True))
        assert [node.get("fill") for node in segments] == [colors[kind] for kind in segment_kinds]
        swatches = [
            node
            for node in svg.iter()
            if node.get("aria-label", "").startswith("x:")
            and node.get("aria-roledescription") == "rect mark"
        ]
        assert [node.get("fill") for node in swatches] == list(colors.values())
        metrics = [
            node
            for node in svg.findall(".//s:text", ns)
            if any(
                f"; {field}:" in node.get("aria-label", "")
                for field in ("cost_text", "cost_comparison", "latency_text", "latency_comparison")
            )
        ]
        assert len(metrics) == 4 * len(rows)
        assert {node.get("fill") for node in metrics} == {THEMES[theme]["fg"]}
        for value, highlight in (
            ("trial_best", "trial_highest"),
            ("trial_average", "trial_average_highest"),
        ):
            highlighted = [
                node.text
                for node in svg.findall(".//s:text", ns)
                if f"{value}:" in node.get("aria-label", "")
                and node.get("fill") == THEMES[theme]["best"]
            ]
            assert highlighted
            assert highlighted == [row[value] for row in rows if row[highlight]]
    repeated = next(
        r for r in rows if r["model"] == "Microsoft Decision 1.1" and r["mode"] == "lockstep"
    )
    assert [s["kind"] for s in repeated["segments"]] == ["repeat"] * 9 + ["success"]
    assert repeated["success_rate"] is None
    for row in rows:
        if row["family"] == "Local" and row["mode"] == "lockstep":
            assert [s["kind"] for s in row["segments"]] == ["repeat"] * 9 + [
                "fail" if row["score"] is None else "success"
            ]


def test_highlights_are_independent_per_family_and_mode(trials):
    results = summarize(trials)
    results["lockstep", SOL_MODEL]["average"] = 78
    historical = load_rows(HISTORICAL_OUTPUT / "results.json")
    rows = merge_rows(historical, results)
    realtime_decision = [
        r for r in rows if r["mode"] == "realtime" and r["family"] == "Decision API"
    ]
    assert realtime_decision[0]["model"] == "SubQ Snap 1.2"
    assert (
        not realtime_decision[0]["trial_highest"]
        and not realtime_decision[0]["trial_average_highest"]
    )
    for column, codex in (
        ("trial_highest", "GPT-6 Luna"),
        ("trial_average_highest", "GPT-6.2 Sol"),
    ):
        assert [(r["mode"], r["model"]) for r in rows if r[column]] == [
            ("realtime", "Jev 1.14" if column == "trial_highest" else "Jev 1.16"),
            ("realtime", "Liquid d1-ultra" if column == "trial_highest" else "Liquid d1.3-ultra"),
            ("lockstep", "Jev 1.14"),
            ("lockstep", codex),
            ("lockstep", "Strands Decider v2 31B"),
            ("lockstep", "SubQ Snap 1.3"),
        ]


def test_realtime_hides_failures_and_shows_successful_microsoft_without_repeat_style(trials):
    results = summarize(trials)
    key = ("realtime", "Microsoft-Decision-1.1")
    results[key] = {
        "successful": 0,
        "failed": 10,
        "best": None,
        "average": None,
        "api_cost_usd": 0.005,
        "mean_latency_s": 0.8,
    }
    historical = load_rows(HISTORICAL_OUTPUT / "results.json")
    assert not any(
        r["model"] == "Microsoft Decision 1.1" and r["mode"] == "realtime"
        for r in merge_rows(historical, results)
    )
    results[key].update(successful=1, failed=9, best=60.0, average=60.0)
    (row,) = [
        r
        for r in merge_rows(historical, results)
        if r["mode"] == "realtime" and r["model"] == "Microsoft Decision 1.1"
    ]
    assert row["model"] == "Microsoft Decision 1.1"
    assert [s["kind"] for s in row["segments"]] == ["success"] + ["fail"] * 9


def test_historical_latency_and_non_jev_flight_costs_are_unchanged(trials):
    historical = load_rows(HISTORICAL_OUTPUT / "results.json")
    merged = merge_rows(historical, summarize(trials))
    updated = {(r["mode"], r["label"]): r for r in display_rows(merged)}
    for old in display_rows(historical):
        if old["effort"] not in ("", "low"):
            assert (old["mode"], old["label"]) not in updated
            continue
        new = updated[old["mode"], old["label"]]
        fields = ("latency_comparison", "latency_text")
        if old["family"] != "Jev":
            fields += ("cost_text",)
        for field in fields:
            assert new[field] == old[field]

    spec = figure_spec(merged, "light", trial_scores=True)
    assert spec["padding"] == 24
    for panel in (p for p in spec["vconcat"] if "hconcat" in p):
        columns = panel["hconcat"]
        assert {column["title"]["fontSize"] for column in columns} == {13}
        assert {column["title"]["anchor"] for column in columns} == {"middle"}
        assert [column["title"]["text"] for column in columns] == [
            "MODEL",
            "OUTCOMES",
            ["BEST", "SCORE"],
            ["AVERAGE", "SCORE"],
            ["API COST", "PER FLIGHT"],
            "COMPARISON",
            ["MEAN", "LATENCY"],
            "COMPARISON",
        ]
        assert columns[0]["width"] < 225
        assert columns[1]["layer"][0]["mark"] == {
            "type": "rect",
            "width": 10,
            "height": 10,
            "cornerRadius": 1.5,
        }


def test_astra63_prices_best_lockstep_and_all_realtime_replies(trials):
    results = summarize(trials)
    lock = results["lockstep", "openai-codex/gpt-6.3-astra"]
    assert (lock["successful"], lock["best"]) == (8, 78.574)
    assert lock["average"] == pytest.approx(73.130375)
    assert lock["api_cost_usd"] == pytest.approx(2.818592)
    assert lock["mean_latency_s"] == pytest.approx(2.582994)
    realtime = results["realtime", "openai-codex/gpt-6.3-astra"]
    assert realtime["failed"] == 10
    assert realtime["api_cost_usd"] == pytest.approx(0.213184)


def test_sol62_uses_best_flight_cost_and_latency(trials):
    rows = merge_rows(load_rows(HISTORICAL_OUTPUT / "results.json"), summarize(trials))
    sol = next(row for row in display_rows(rows) if row["model"] == "GPT-6.2 Sol")
    assert sol["trial_best"] == "80.04"
    assert sol["trial_average"] == "70.40"
    assert sol["api_cost_usd"] == pytest.approx(0.700822)
    assert sol["cost_text"] == "$0.701"
    assert sol["cost_comparison"] == "47.5×"
    assert sol["latency_text"] == "2.213 s"
    assert sol["latency_comparison"] == "9.2×"


def test_local_latency_comparison_does_not_require_api_cost(trials):
    historical = load_rows(HISTORICAL_OUTPUT / "results.json")
    reference = {r["mode"]: r["mean_latency_s"] for r in historical if r["model"] == "Jev 1.14"}
    results = summarize(trials)
    results["realtime", "bison-1"].update(successful=1, failed=9, best=60, average=60)
    rows = [r for r in display_rows(merge_rows(historical, results)) if r["family"] == "Local"]
    assert {r["mode"] for r in rows} == {"lockstep", "realtime"}
    for row in rows:
        assert row["latency_comparison"] == f"{row['mean_latency_s'] / reference[row['mode']]:.1f}×"
    h2o = next(row for row in rows if row["model"] == "H2O Lightning 31B")
    assert (h2o["cost_text"], h2o["cost_comparison"]) == ("—", "—")


def test_local_costs_use_logged_tokens_and_mode_specific_jev_reference(trials):
    results = summarize(trials)
    rows = merge_rows(load_rows(HISTORICAL_OUTPUT / "results.json"), results)
    local_lockstep = {
        row["model"]: row
        for row in display_rows(rows)
        if row["family"] == "Local" and row["mode"] == "lockstep"
    }
    for name, expected, text, ratio in (
        ("Groundhog 1", 0.01320431, "$0.0132", "0.9×"),
        ("Bison 1", 0.03173130, "$0.0317", "2.2×"),
        ("GLiDE v1.2", 0.02239488, "$0.0224", "1.5×"),
        ("Decider v1.3 27B", 0.01123024, "$0.0112", "0.8×"),
    ):
        row = local_lockstep[name]
        assert row["api_cost_usd"] == pytest.approx(expected)
        assert row["cost_ratio"] == pytest.approx(
            expected / results["lockstep", "jev-1.14.0"]["api_cost_usd"]
        )
        assert (row["cost_text"], row["cost_comparison"]) == (text, ratio)
    assert results["realtime", "h2oai/h2o-lightning-31b"]["api_cost_usd"] == pytest.approx(
        0.0020314695
    )
    assert "api_cost_usd" not in results["lockstep", "h2oai/h2o-lightning-31b"]


def test_local_cost_requires_token_evidence_for_every_counted_flight(trials):
    edited = [
        row | {"episode_sha256": "sha256:" + "0" * 64}
        if (row["mode"], row["model"], int(row["seed"])) == ("realtime", "bison-1", 101)
        else row
        for row in trials
    ]
    assert "api_cost_usd" not in summarize(edited)["realtime", "bison-1"]


def test_decision_rows_use_mean_logged_cost(trials):
    rows = merge_rows(load_rows(HISTORICAL_OUTPUT / "results.json"), summarize(trials))
    decisions = [
        r for r in display_rows(rows) if r["family"] == "Decision API" and r["mode"] == "lockstep"
    ]
    assert {
        r["model"]: (r["latency_text"], r["cost_text"], r["cost_comparison"]) for r in decisions
    } == {
        "Microsoft Decision 1.1": ("0.778 s", "$0.0149", "1.0×"),
        "Gemini Decision 2": ("3.975 s", "$0.0353", "2.4×"),
        "Gemini Decision 1": ("3.988 s", "$0.0313", "2.1×"),
        "Luna Decision API": ("0.275 s", "$0.0137", "0.9×"),
        "Microsoft Decision 1": ("0.895 s", "$0.0116", "0.8×"),
        "SubQ Snap 1.2": ("0.318 s", "$0.0110", "0.7×"),
        "SubQ Snap 1.3": ("0.342 s", "$0.0124", "0.8×"),
        "Drex Max v1.2": ("0.574 s", "$0.0087", "0.6×"),
        "Liquid d1-ultra": ("0.299 s", "$0.0121", "0.8×"),
        "Liquid d1.2": ("0.265 s", "$0.0058", "0.4×"),
        "Liquid d1.2-ultra": ("0.281 s", "$0.0123", "0.8×"),
        "Liquid d1.3-ultra": ("1.013 s", "$0.0127", "0.9×"),
        "Perplexity Decider v1.3": ("0.402 s", "$0.0000", "0.0×"),
        "LingDT Decision Fast 1.0": ("0.941 s", "$0.0000", "0.0×"),
    }
    assert {r["model"]: r["api_cost_usd"] for r in decisions} == pytest.approx(
        {
            "Microsoft Decision 1.1": 0.01493877,
            "Gemini Decision 2": 0.035343,
            "Gemini Decision 1": 0.0313087,
            "Luna Decision API": 0.0137289,
            "Microsoft Decision 1": 0.0116339706,
            "SubQ Snap 1.2": 0.01098544,
            "SubQ Snap 1.3": 0.01241492,
            "Drex Max v1.2": 0.00871905,
            "Liquid d1-ultra": 0.012068658,
            "Liquid d1.2": 0.00583059,
            "Liquid d1.2-ultra": 0.012328722,
            "Liquid d1.3-ultra": 0.012699288,
            "Perplexity Decider v1.3": 0,
            "LingDT Decision Fast 1.0": 0,
        }
    )


def test_liquid_lockstep_repeats_are_counted_once(trials):
    rows = merge_rows(load_rows(HISTORICAL_OUTPUT / "results.json"), summarize(trials))
    lockstep = {r["model"]: r for r in rows if r["mode"] == "lockstep"}
    for model, best, average, outcomes in (
        ("d1-ultra", "64.01", "64.01", ["repeat"] * 9 + ["success"]),
        ("d1.2", "74.21", "55.54", ["success"] * 8 + ["fail"] * 2),
        ("d1.2-ultra", "71.07", "71.07", ["repeat"] * 9 + ["success"]),
    ):
        row = lockstep[f"Liquid {model}"]
        assert [segment["kind"] for segment in row["segments"]] == outcomes
        assert (row["trial_best"], row["trial_average"]) == (best, average)


def test_realtime_decision_cost_comparisons_use_realtime_jev_reference(trials):
    rows = merge_rows(load_rows(HISTORICAL_OUTPUT / "results.json"), summarize(trials))
    assert {
        row["model"]: (row["cost_text"], row["cost_comparison"], row["latency_comparison"])
        for row in display_rows(rows)
        if row["mode"] == "realtime" and row["family"] == "Decision API"
    } == {
        "Liquid d1-ultra": ("$0.0197", "0.7×", "1.4×"),
        "Liquid d1.2": ("$0.0111", "0.4×", "1.2×"),
        "Liquid d1.3-ultra": ("$0.0155", "0.5×", "1.8×"),
        "SubQ Snap 1.2": ("$0.0196", "0.7×", "1.5×"),
        "SubQ Snap 1.3": ("$0.0160", "0.5×", "1.8×"),
        "Liquid d1.2-ultra": ("$0.0218", "0.7×", "1.3×"),
        "Drex Max v1.2": ("$0.0062", "0.2×", "2.3×"),
        "Perplexity Decider v1.3": ("$0.0000", "0.0×", "2.0×"),
    }


def test_snap_13_counts_two_lockstep_replays_once_but_all_ten_realtime_flights(trials):
    rows = merge_rows(load_rows(HISTORICAL_OUTPUT / "results.json"), summarize(trials))
    snap = {r["mode"]: r for r in rows if r["model"] == "SubQ Snap 1.3"}
    lockstep, realtime = snap["lockstep"], snap["realtime"]
    assert [s["kind"] for s in lockstep["segments"]] == ["repeat"] * 9 + ["success"]
    assert lockstep["success_rate"] is None
    assert (lockstep["trial_best"], lockstep["trial_average"]) == ("74.36", "74.36")
    assert [s["kind"] for s in realtime["segments"]] == ["success"] * 2 + ["fail"] * 8
    assert (realtime["trial_best"], realtime["trial_average"]) == ("63.88", "59.30")


def test_continuous_realtime_import_has_only_selected_cohorts(trials):
    results = summarize(trials)
    cohorts = {
        (r["mode"], r["model"]) for r in trials if r["campaign"] == CONTINUOUS_DECISION_CAMPAIGN
    }
    assert {
        (mode, model): (results[mode, model]["successful"], results[mode, model]["failed"])
        for mode, model in cohorts
    } == {
        ("realtime", "subq-snap-1.2"): (8, 2),
        ("realtime", "d1-ultra"): (4, 6),
        ("realtime", "d1.2"): (6, 4),
        ("realtime", "d1.2-ultra"): (5, 5),
        ("realtime", "d1.3-ultra"): (1, 9),
        ("realtime", "perplexity/pplx-decider-v1.3:free"): (1, 9),
    }


def test_jev_cost_includes_the_drained_realtime_response():
    model = "jev-1.14.0"
    state = {"time_s": 1}
    usage = {"input_tokens": 1000, "output_tokens": 3000}
    run = {
        "config": {"model": model, "mode": "realtime"},
        "diagnostics": {"requests_started": 2},
        "decisions": [
            {"decision_info": {"input": state, "usage": usage, "action_ids": {"aileron": "3"}}}
        ],
    }
    response = {
        "status": 200,
        "request": {"model": model, "state": state},
        "response": {"model": model, "usage": usage, "answers": {"aileron": {"choice": "3"}}},
    }
    assert jev_flight_cost(run, [response, response]) == pytest.approx(0.000084)
    with pytest.raises(ValueError, match="Incomplete Jev response journal"):
        jev_flight_cost(run, [response])
    response["response"]["truncated"] = True
    with pytest.raises(ValueError, match="Invalid Jev pricing evidence"):
        jev_flight_cost(run, [response, response])


def test_luna_decisions_prices_cache_but_not_output():
    run = {
        "config": {"model": "gpt-6-luna", "mode": "lockstep"},
        "started_at": "2026-11-15T10:00:00+00:00",
        "finished_at": "2026-11-15T10:00:02+00:00",
        "diagnostics": {"calls": 1},
        "decisions": [{"decision_info": {"action_ids": {"aileron": "3"}}}],
    }
    response = {
        "at": "2026-11-15T10:00:01+00:00",
        "request": {"model": "gpt-6-luna"},
        "response": {
            "model": "gpt-6-luna",
            "answers": [{"name": "aileron", "choice": "3"}],
            "usage": {
                "input_tokens": 2400,
                "output_tokens": 200,
                "input_tokens_details": {
                    "cached_tokens": 400,
                    "cache_write_tokens": 300,
                    "cache_write_tokens_details": {"ttl_30m_tokens": 200, "ttl_12h_tokens": 100},
                },
            },
        },
    }
    assert decision_flight_cost(run, [response]) == pytest.approx(0.000224)
    response["response"]["answers"][0]["choice"] = "2"
    with pytest.raises(ValueError, match="does not match"):
        decision_flight_cost(run, [response])


def test_microsoft_realtime_prices_one_drained_response():
    run = {
        "config": {
            "model": "Microsoft-Decision-1.1",
            "mode": "realtime",
            "controller_metadata": {"deployment_type": "GlobalStandard"},
        },
        "started_at": "2026-11-25T20:00:00+00:00",
        "finished_at": "2026-11-25T20:00:02+00:00",
        "diagnostics": {"calls": 1, "requests_started": 2},
        "decisions": [{"decision_info": {"action_ids": {"aileron": "3"}}}],
    }
    applied = {
        "at": "2026-11-25T20:00:01+00:00",
        "request": {"model": "decision-1-1"},
        "response": {
            "model": "Microsoft-Decision-1.1",
            "answers": {"aileron": {"choice": "3"}},
            "usage": {"input_tokens": 2000},
        },
    }
    drained = applied | {"at": "2026-11-25T20:00:03+00:00"}
    assert decision_flight_cost(run, [applied, drained]) == pytest.approx(0.000168)
    with pytest.raises(ValueError):
        decision_flight_cost(run, [applied])


def test_rendered_labels_reproduce(trials):
    pytest.importorskip("vl_convert")
    results = summarize(trials)
    ns = {"s": "http://www.w3.org/2000/svg"}
    for theme in THEMES:
        prev = ET.parse(OUTPUT / f"ten-trial-{theme}.svg").getroot()
        fresh = ET.fromstring(chart(results, theme))
        assert [list(n.itertext()) for n in prev.findall(".//s:text", ns)] == [
            list(n.itertext()) for n in fresh.findall(".//s:text", ns)
        ]


def test_strands_26b_verified_cohort(trials):
    model = "strands-decider-26b-a4b-gemma4-v2-2611"
    results = summarize(trials)
    lockstep = results["lockstep", model]
    assert lockstep["repeated"] and lockstep["successful"] == 1
    assert lockstep["best"] == lockstep["average"] == 1.085
    assert lockstep.get("api_cost_usd") is None
    assert results["realtime", model]["failed"] == 10
    rows = display_rows(merge_rows(load_rows(HISTORICAL_OUTPUT / "results.json"), results))
    strands = [r for r in rows if r["model"] == "Strands v2 26B-A4B"]
    assert len(strands) == 1 and strands[0]["mode"] == "lockstep"
    assert [s["kind"] for s in strands[0]["segments"]] == ["repeat"] * 9 + ["success"]
