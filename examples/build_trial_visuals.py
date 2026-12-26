"""Render repeatability charts from checked-in trial data; no provider calls.

Run: uv run --no-sync --with vl-convert-python==1.9.0 python -m examples.build_trial_visuals
Use --refresh-local to re-export from locally retained, replay-verified episodes.
"""

import argparse
import csv
import gzip
import hashlib
import json
from collections import defaultdict
from itertools import groupby
from math import inf, isfinite
from statistics import mean
from uuid import UUID

from examples.build_benchmark_visuals import (
    MODELS as HISTORICAL_MODELS,
)
from examples.build_benchmark_visuals import (
    OUTPUT as HISTORICAL_OUTPUT,
)
from examples.build_benchmark_visuals import (
    ROOT,
    THEMES,
    figure_spec,
    load_rows,
)

OUTPUT = ROOT / "docs/benchmark"
SOURCE = OUTPUT / "ten-trial-results.csv"
SEEDS = (42, 101, 202, 303, 404, 505, 606, 707, 808, 909)
MODES = ("realtime", "lockstep")
ASTRA_MODEL = "openai-codex/gpt-6.3-astra"
ASTRA = "2026-12-21-gpt-6.3-astra-easy"
SOL_MODEL = "openai-codex/gpt-6.2-sol"
DECISION_RATES = {
    "Microsoft-Decision-1": ("decision-1", "input_tokens", 0.042),
    "Microsoft-Decision-1.1": ("decision-1-1", "input_tokens", 0.042),
    "gpt-6-luna": ("gpt-6-luna", "input_tokens", 0.10),
    "gemini-decision-2": ("gemini-decision-2", "total_input_tokens", 0.10),
    "gemini-decision-1": ("gemini-decision-1", "total_input_tokens", 0.10),
}
AUDITED_DECISION_CAMPAIGN = "2026-12-03-decision-apis"
CONTINUOUS_DECISION_CAMPAIGN = "2026-12-04-decision-realtime-continuous"
LIQUID_LOCKSTEP_CAMPAIGN = "2026-12-04-liquid-direct-lockstep"
GEMINI_2 = "2026-12-17-gemini-decision-2"
SNAP_13_CAMPAIGN = "2026-12-07-subq-snap-1.3"
COLAB_CAMPAIGN = "2026-12-03-colab-local-models"
COLAB_FOUR_MODELS = "2026-12-24-colab-four-models"
H2O_MODEL = "h2oai/h2o-lightning-31b"
# Number of replay-verified identical request, answer and action sequences.
AUDITED_LOCKSTEP_REPEATS = {
    "subq-snap-1.2": 10,
    "drex-max-v1.2": 10,
    "liquid/d1.3-ultra": 10,
    "perplexity/pplx-decider-v1.3:free": 2,
    "antdigital/lingdt-decision-fast-1.0:free": 2,
}
LOCKSTEP_REPEATS_BY_CAMPAIGN = {
    AUDITED_DECISION_CAMPAIGN: AUDITED_LOCKSTEP_REPEATS,
    LIQUID_LOCKSTEP_CAMPAIGN: {"d1-ultra": 2, "d1.2-ultra": 2},
    GEMINI_2: {"gemini-decision-2": 2},
    SNAP_13_CAMPAIGN: {"subq-snap-1.3": 2},
    COLAB_FOUR_MODELS: {"strands-decider-26b-a4b-gemma4-v2-2611": 2},
}
SCORED_STATUSES = {
    "landed",
    "unsafe_touchdown",
    "crash",
    "runway_excursion",
    "nose_first_contact",
    "out_of_bounds",
    "time_limit",
}
MODELS = {
    (model if model.startswith("jev-") else f"openai-codex/{model}"): (
        family,
        name,
        "" if model.startswith("jev-") else "low",
    )
    for model, (family, name) in HISTORICAL_MODELS.items()
} | {
    "jev-1.16.0": ("Jev", "Jev 1.16", ""),
    ASTRA_MODEL: ("GPT-6.3 Astra", "GPT-6.3 Astra", "low"),
    SOL_MODEL: ("GPT-6.2 Sol", "GPT-6.2 Sol", "low"),
    "Microsoft-Decision-1": ("Decision API", "Microsoft Decision 1", ""),
    "Microsoft-Decision-1.1": ("Decision API", "Microsoft Decision 1.1", ""),
    "gpt-6-luna": ("Decision API", "Luna Decision API", ""),
    "gemini-decision-2": ("Decision API", "Gemini Decision 2", ""),
    "gemini-decision-1": ("Decision API", "Gemini Decision 1", ""),
    "subq-snap-1.2": ("Decision API", "SubQ Snap 1.2", ""),
    "subq-snap-1.3": ("Decision API", "SubQ Snap 1.3", ""),
    "drex-max-v1.2": ("Decision API", "Drex Max v1.2", ""),
    "liquid/d1.3-ultra": ("Decision API", "Liquid d1.3-ultra", ""),
    "d1-ultra": ("Decision API", "Liquid d1-ultra", ""),
    "d1.2": ("Decision API", "Liquid d1.2", ""),
    "d1.2-ultra": ("Decision API", "Liquid d1.2-ultra", ""),
    "d1.3-ultra": ("Decision API", "Liquid d1.3-ultra", ""),
    "perplexity/pplx-decider-v1.3:free": ("Decision API", "Perplexity Decider v1.3", ""),
    "antdigital/lingdt-decision-fast-1.0:free": ("Decision API", "LingDT Decision Fast 1.0", ""),
    "glide-v1.2": ("Local", "GLiDE v1.2", ""),
    "bison-1": ("Local", "Bison 1", ""),
    "pplx-decider-v1.3": ("Local", "Decider v1.3 27B", ""),
    "knowline-31b-gen2": ("Local", "KnowLine-31B Gen2", ""),
    "groundhog-1": ("Local", "Groundhog 1", ""),
    "strands-decider-31B-gemma4-v2-2611": ("Local", "Strands Decider v2 31B", ""),
    "strands-decider-26b-a4b-gemma4-v2-2611": ("Local", "Strands v2 26B-A4B", ""),
    "kudhab": ("Local", "Kudhab", ""),
    "karpo-decision-31B": ("Local", "Karpo Decision 31B", ""),
    H2O_MODEL: ("Local", "H2O Lightning 31B", ""),
    "t-tech/T-Decision-1-27B": ("Local", "T-Decision 1 27B", ""),
    "vllm-sr/d3-turbo": ("Local", "d3-turbo", ""),
}
TRIAL_GROUPS = ("Jev", "Codex", "Local", "Decision API")
GLIDE = "2026-11-20-glide-v1.2-easy-20-continuous"
BISON = "2026-11-21-bison-31b-easy-20"
SOL = "2026-11-24-gpt-6.2-sol-easy"
MS_11 = "2026-11-19-microsoft-decision-1.1-easy"
MS_11_REALTIME = "2026-11-25-microsoft-decision-1.1-realtime"
DECISION_REALTIME_MODELS = {
    "2026-11-26-decision-realtime-microsoft": "Microsoft-Decision-1",
    "2026-11-26-decision-realtime-luna": "gpt-6-luna",
    "2026-11-26-decision-realtime-gemini": "gemini-decision-1",
}
A100 = "2026-11-25-a100-lockstep"
A100_FOLLOWUP = "2026-11-27-a100-lockstep"
JEV_REALTIME = "2026-11-27-jev-realtime"
JEV_116 = "2026-12-17-jev-1.16-easy"
PAIRED_CAMPAIGNS = {
    ASTRA: ("codex", ASTRA_MODEL, "6.3-astra-low"),
    JEV_116: ("jev", "jev-1.16.0", "jev-1.16"),
    GEMINI_2: (
        "examples.controllers.decision_apis:GeminiDecision2Controller",
        "gemini-decision-2",
        "gemini-decision-2",
    ),
}
CAMPAIGNS = (
    *PAIRED_CAMPAIGNS,
    "2026-11-15-ten-trial-easy",
    JEV_REALTIME,
    MS_11,
    MS_11_REALTIME,
    *DECISION_REALTIME_MODELS,
    GLIDE,
    BISON,
    SOL,
)
FIELDS = (
    "campaign",
    "group",
    "mode",
    "model",
    "seed",
    "run_id",
    "status",
    "score",
    "mean_latency_ms",
    "api_cost_usd",
    "episode_sha256",
)


def local_flight_costs():
    """Price frozen token totals, keyed by the flight's recorded ID and episode hash."""
    with (OUTPUT / "landing-space-local-usage.csv").open(newline="") as f:
        return {
            (row["run_id"], row["episode_sha256"]): (
                int(row["input_tokens"]) * float(row["input_usd_per_million"])
                + int(row["output_tokens"]) * float(row["output_usd_per_million"])
            )
            / 1_000_000
            for row in csv.DictReader(f)
            if row["rate_source"]
        }


def summarize(trials):
    local_prices = local_flight_costs()
    groups = defaultdict(dict)
    run_ids = set()
    for row in trials:
        mode, model = row["mode"], row["model"]
        key = (mode, model, row["campaign"], row["group"])
        # Only the saved Colab status, not the episode ID/hash, survived for this reference run.
        status_only = (
            (mode, model, row["campaign"]) == ("lockstep", H2O_MODEL, COLAB_CAMPAIGN)
            and row["status"] == "landed"
            and not row["run_id"]
            and not row["episode_sha256"]
        )
        seed = int(row["seed"])
        run_id = None if status_only else UUID(row["run_id"])
        score = float(row["score"])
        latency = float(row["mean_latency_ms"])
        success = row["status"] == "landed"
        if (
            mode not in MODES
            or model not in MODELS
            or seed not in SEEDS
            or row["status"] not in SCORED_STATUSES
            or run_id in run_ids
            or seed in groups[key]
            or not isfinite(score)
            or not 0 <= score <= 100
            or (not success and score != 0)
            or not isfinite(latency)
            or latency <= 0
        ):
            raise ValueError(f"Invalid trial: {row}")
        if run_id is not None:
            run_ids.add(run_id)
        priced = (
            model.startswith("jev-")
            or model in (SOL_MODEL, ASTRA_MODEL)
            or MODELS[model][0] == "Decision API"
        )
        cost = float(row["api_cost_usd"]) if priced else None
        if MODELS[model][0] == "Local":
            cost = local_prices.get((row["run_id"], row["episode_sha256"]))
        if cost is not None and (
            not isfinite(cost) or cost < 0 or (cost == 0 and not model.endswith(":free"))
        ):
            raise ValueError(f"Invalid flight cost: {row}")
        groups[key][seed] = (score if success else None, latency, cost)

    results = {}
    for (mode, model, campaign, _), runs in groups.items():
        expected = SEEDS[:1] if mode == "lockstep" and MODELS[model][0] == "Local" else SEEDS
        repeats = (
            LOCKSTEP_REPEATS_BY_CAMPAIGN.get(campaign, {}).get(model)
            if mode == "lockstep"
            else None
        )
        if repeats:
            expected = SEEDS[:repeats]
        if set(runs) != set(expected) or (mode, model) in results:
            raise ValueError(f"Expected exactly one complete cohort for {mode}/{model}")
        successful = [score for score, _, _ in runs.values() if score is not None]
        stats = results[mode, model] = {
            "successful": len(successful),
            "failed": len(runs) - len(successful),
            "best": max(successful, default=None),
            "average": mean(successful) if successful else None,
            "mean_latency_s": mean(latency for _, latency, _ in runs.values()) / 1000,
        }
        if repeats:
            if len({score for score, _, _ in runs.values()}) != 1:
                raise ValueError(f"Verified repeat cohort has conflicting outcomes: {model}")
            stats.update(
                successful=int(bool(successful)), failed=int(not successful), repeated=True
            )
        if model in (SOL_MODEL, ASTRA_MODEL) and mode == "lockstep":
            # Match the historical columns: use the best flight, with the lowest seed on a tie.
            seed = max(runs, key=lambda s: (runs[s][0] if runs[s][0] is not None else -1, -s))
            _, latency, cost = runs[seed]
            stats.update(api_cost_usd=cost, mean_latency_s=latency / 1000)
        elif all(cost is not None for _, _, cost in runs.values()):
            stats["api_cost_usd"] = mean(cost for _, _, cost in runs.values())
    return results


def read_json(path):
    return json.loads(path.read_bytes())


def sha(data):
    return hashlib.sha256(data).hexdigest()


def jev_flight_cost(run, responses):
    """Use provider input-token counts, including the drained realtime response."""
    from flightbench.benchmark import JEV_INPUT_RATE

    model = run["config"]["model"]
    realtime = run["config"]["mode"] == "realtime"
    decisions = run["decisions"]
    if (
        not responses
        or len(responses) != run["diagnostics"]["requests_started"]
        or not 0 <= len(responses) - len(decisions) <= int(realtime)
    ):
        raise ValueError("Incomplete Jev response journal")
    tokens = 0
    for index, event in enumerate(responses):
        response = event["response"]
        usage = response["usage"]
        count = usage["input_tokens"]
        if (
            event["status"] != 200
            or event["request"]["model"] != model
            or response["model"] != model
            or response.get("truncated")
            or response.get("truncation")
            or type(count) is not int
            or count <= 0
        ):
            raise ValueError("Invalid Jev pricing evidence")
        if index < len(decisions):
            info = decisions[index]["decision_info"]
            if (
                event["request"]["state"] != info["input"]
                or usage != info["usage"]
                or {axis: answer["choice"] for axis, answer in response["answers"].items()}
                != info["action_ids"]
            ):
                raise ValueError("Jev provider response does not match the recorded decision")
        tokens += count
    return tokens * JEV_INPUT_RATE / 1_000_000


def decision_flight_cost(run, responses):
    """Price recorded provider responses, including a drained realtime response."""
    from flightbench.benchmark import api_equivalent_cost

    config = run["config"]
    model = config["model"]
    request_model, tokens_key, rate = DECISION_RATES[model]
    diagnostics = run["diagnostics"]
    decisions = run["decisions"]
    realtime = config["mode"] == "realtime"
    if (
        not responses
        or len(decisions) != diagnostics["calls"]
        or len(responses) != diagnostics["requests_started" if realtime else "calls"]
        or not 0 <= len(responses) - len(decisions) <= int(realtime)
        or (
            model.startswith("Microsoft-")
            and config["controller_metadata"]["deployment_type"] != "GlobalStandard"
        )
    ):
        raise ValueError("Decision usage does not match the priced deployment or call count")
    costs = []
    for index, event in enumerate(responses):
        response = event["response"]
        answers = response["answers"]
        if isinstance(answers, list):
            answers = {answer["name"]: answer for answer in answers}
        usage = response["usage"]
        tokens = usage[tokens_key]
        if (
            event["at"] < run["started_at"]
            or (index < len(decisions) and event["at"] > run["finished_at"])
            or event["request"]["model"] != request_model
            or response.get("model", model).lower() != model.lower()
            or (
                index < len(decisions)
                and {axis: answer["choice"] for axis, answer in answers.items()}
                != decisions[index]["decision_info"]["action_ids"]
            )
            or type(tokens) is not int
            or tokens <= 0
        ):
            raise ValueError("Decision response does not match the flight evidence")
        if model == "gpt-6-luna":
            # The /decisions endpoint uses Luna's standard input/cache rates but no output fee.
            cost = api_equivalent_cost(model, usage | {"output_tokens": 0})
            if cost is None or tokens > 272_000:
                raise ValueError("Incomplete or ineligible Luna Decisions usage")
        else:
            cost = tokens * rate / 1_000_000
        costs.append(cost)
    return sum(costs)


def astra_flight_cost(run, journal):
    from flightbench.benchmark import api_equivalent_cost

    replies = [e["response"]["response"] for e in journal if e["event"] == "response.completed"]
    decisions = run["decisions"]
    if (
        not replies
        or len(replies) != run["diagnostics"]["requests_started"]
        or not (0 <= len(replies) - len(decisions) <= int(run["config"]["mode"] == "realtime"))
    ):
        raise ValueError("Incomplete Astra journal")
    total = 0.0
    for i, reply in enumerate(replies):
        usage = reply["usage"]
        cost = api_equivalent_cost(ASTRA_MODEL, usage)
        if (
            reply["model"] != ASTRA_MODEL.removeprefix("openai-codex/")
            or reply["truncation"] != "disabled"
            or cost is None
            or usage["input_tokens"] > 272_000
            or (i < len(decisions) and usage != decisions[i]["decision_info"]["usage"])
        ):
            raise ValueError("Invalid Astra pricing evidence")
        total += cost
    return total


def refresh_local():
    from flightbench.benchmark import episode_rows

    trials = []
    for campaign in CAMPAIGNS:
        evidence = ROOT / "docs/evaluations" / campaign
        path = evidence / "status.json"
        if campaign in (SOL, MS_11_REALTIME, *DECISION_REALTIME_MODELS) and (
            not path.exists() or read_json(path)["state"] != "complete"
        ):
            continue
        status = read_json(path)
        if status["state"] != "complete":
            raise ValueError(f"Incomplete campaign: {campaign}")
        jev_realtime = campaign == JEV_REALTIME
        realtime_model = DECISION_REALTIME_MODELS.get(campaign)
        if jev_realtime:
            source_hash = status["source"]["source_hash"]
        elif realtime_model or campaign in PAIRED_CAMPAIGNS:
            source_hash = read_json(evidence / "source.json")["identity"]["source_hash"]
        elif campaign == MS_11_REALTIME:
            realtime_model = "Microsoft-Decision-1.1"
            source_hash = status["source_hash"]
        if campaign == MS_11:
            audit = read_json(evidence / "identical-score-audit.json")
            if (audit["audited_runs"], audit["unique_response_sequences"]) != (len(SEEDS), 1):
                raise ValueError("Microsoft Decision 1.1 repeats were not verified")

        glide_hashes = (
            read_json(evidence / "final-audit.json")["file_sha256"] if campaign == GLIDE else {}
        )
        bison_hashes = (
            {
                row["run_id"]: row["raw_episode_sha256"]
                for mode in read_json(evidence / "final-verification.json")["groups"].values()
                for row in mode["records"]
            }
            if campaign == BISON
            else {}
        )
        for group, runs in status["groups"].items():
            if (
                campaign == "2026-11-15-ten-trial-easy"
                and JEV_REALTIME in CAMPAIGNS
                and group.startswith("jev-")
                and group.endswith("-realtime")
            ):
                continue
            for row in runs:
                folder = ROOT / row["folder"]
                run_id = row["run_id"]
                episode_path = folder / f"{run_id}.json.gz"
                episode = episode_path.read_bytes()
                raw = gzip.decompress(episode)
                digest = "sha256:" + sha(episode)
                if campaign == GLIDE:
                    expected = "sha256:" + glide_hashes[str(episode_path.relative_to(ROOT))]
                elif campaign == BISON:
                    expected = digest if sha(raw) == bison_hashes[run_id] else None
                elif jev_realtime:
                    expected = "sha256:" + row["episode_sha256"]
                else:
                    (artifact,) = read_json(folder / "submission.json")["artifacts"]
                    expected = artifact["sha256"] if artifact["path"] == episode_path.name else None

                run, replay = json.loads(raw), read_json(folder / "replay.json")
                config, outcome = run["config"], run["outcome"]
                rescored = replay["rescored_result"]
                local = campaign in (GLIDE, BISON)
                continuous = (
                    jev_realtime
                    or (local and group == "realtime")
                    or (campaign in PAIRED_CAMPAIGNS and config["mode"] == "realtime")
                )
                schedule = "continuous" if continuous else "fixed"
                if not (
                    expected == digest
                    and replay["source_run_id"] == run["run_id"] == run_id
                    and replay["physics_replay_verified"]
                    and row["replay_verified"]
                    and all(outcome[f] == row[f] for f in ("status", "success", "quality"))
                    and outcome["status"] == rescored["reason"]
                    and all(outcome[f] == rescored[f] for f in ("success", "quality"))
                    and row["seed"] == config["seed"]
                    and outcome["success"] == (outcome["status"] == "landed")
                    and run["diagnostics"]["api_errors"] == 0
                    and config["scoring_version"] == "v2"
                    and config["scenario"] == "easy"
                    and config["decision_hz"] == 2
                    and config["time_scale"] == 1
                    and config["decision_schedule"] == schedule
                    and (not local or group == config["mode"])
                    and (
                        campaign not in PAIRED_CAMPAIGNS
                        or (
                            (
                                config["controller"],
                                config["model"],
                                group.removesuffix("-" + config["mode"]),
                            )
                            == PAIRED_CAMPAIGNS[campaign]
                            and group.endswith("-" + config["mode"])
                            and run["source_identity"]["source_hash"] == source_hash
                        )
                    )
                    and config["realtime_response_policy"]
                    == ("apply-on-arrival" if local or continuous else "discard-stale")
                    and config["reasoning_effort"] == "low"
                    and (
                        not jev_realtime
                        or (
                            config["mode"] == "realtime"
                            and config["controller"] == "jev"
                            and config["model"] == group
                            and row["input_question_answer_audit"]
                            and run["source_identity"]["source_hash"] == source_hash
                        )
                    )
                    and (
                        not realtime_model
                        or (
                            config["mode"] == "realtime"
                            and config["model"] == realtime_model
                            and run["source_identity"]["source_hash"] == source_hash
                        )
                    )
                ):
                    raise ValueError(f"Trial did not match its verified evidence: {folder}")
                if local and group == "lockstep" and row["seed"] != SEEDS[0]:
                    continue
                cost = None
                if campaign == ASTRA:
                    with (folder / "provider.jsonl").open() as journal:
                        cost = astra_flight_cost(run, map(json.loads, journal))
                elif campaign == SOL:
                    (usage,) = episode_rows([run])
                    cost = usage["cost_usd"]
                    if (
                        usage["missing_usage"]
                        or cost is None
                        or any(
                            decision["decision_info"]["usage"]["input_tokens"] > 272_000
                            for decision in run["decisions"]
                        )
                    ):
                        raise ValueError(f"Incomplete or ineligible short-context usage: {folder}")
                elif config["controller"] == "jev" or config["model"] in DECISION_RATES:
                    with (folder / "provider.jsonl").open() as journal:
                        responses = [json.loads(line) for line in journal]
                    if config["controller"] == "jev":
                        cost = jev_flight_cost(run, responses)
                        if campaign == JEV_116:
                            cost *= 0.5  # TypeSafe introductory rate through 2026-12-31 UTC.
                    else:
                        cost = decision_flight_cost(
                            run, [e for e in responses if e.get("status") == 200]
                        )
                trials.append(
                    {
                        "campaign": campaign,
                        "group": group,
                        "mode": config["mode"],
                        "model": config["model"],
                        "seed": row["seed"],
                        "run_id": run_id,
                        "status": outcome["status"],
                        "score": outcome["quality"],
                        "mean_latency_ms": run["diagnostics"]["mean_latency_ms"],
                        "api_cost_usd": cost,
                        "episode_sha256": digest,
                    }
                )
    for campaign in (A100, A100_FOLLOWUP):
        trials.extend(a100_trials(campaign))
    # Preserve audited imports that do not use the legacy campaign layout.
    if SOURCE.exists():
        with SOURCE.open(newline="") as handle:
            trials.extend(
                row
                for row in csv.DictReader(handle)
                if row["campaign"]
                in (
                    AUDITED_DECISION_CAMPAIGN,
                    CONTINUOUS_DECISION_CAMPAIGN,
                    LIQUID_LOCKSTEP_CAMPAIGN,
                    SNAP_13_CAMPAIGN,
                    COLAB_CAMPAIGN,
                    COLAB_FOUR_MODELS,
                )
            )
    summarize(trials)
    with SOURCE.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(trials)


def a100_trials(campaign=A100):
    evidence = ROOT / "docs/evaluations" / campaign
    lockstep_only = campaign == A100_FOLLOWUP
    protocol = "one-lockstep" if lockstep_only else "one-lockstep-ten-realtime"
    for path in sorted(evidence.glob("*-status.json")):
        status = read_json(path)
        if status.get("protocol") != protocol:
            continue
        ((model, runs),) = status["groups"].items()
        realtime_complete = {r["seed"] for r in runs if r["mode"] == "realtime"} == set(SEEDS)
        for row in runs:
            mode = row["mode"]
            if mode == "realtime" and (lockstep_only or not realtime_complete):
                continue
            folder = ROOT / "leaderboard/campaigns" / campaign / model
            if mode == "realtime":
                folder /= mode
            folder /= str(row["seed"])
            run_id = row["run_id"]
            data = (folder / f"{run_id}.json.gz").read_bytes()
            digest = "sha256:" + sha(data)
            run = json.loads(gzip.decompress(data))
            config, outcome = run["config"], run["outcome"]
            replay = read_json(folder / "replay.json")
            rescored = replay["rescored_result"]
            if not (
                digest == row["episode_sha256"]
                and run_id == run["run_id"] == replay["source_run_id"]
                and row["input_question_answer_audit"]
                and row["replay_verified"]
                and replay["physics_replay_verified"]
                and all(outcome[key] == row[key] for key in ("status", "quality", "success"))
                and outcome["status"] == rescored["reason"]
                and all(outcome[key] == rescored[key] for key in ("quality", "success"))
                and outcome["success"] == (outcome["status"] == "landed")
                and run["diagnostics"]["api_errors"] == 0
                and run["source_identity"]["source_hash"] == status["source_hash"]
                and config["controller_metadata"]["model_revision"] == status["revision"]
                and config["model"] == model
                and config["mode"] == mode
                and config["scenario"] == "easy"
                and config["scoring_version"] == "v2"
                and config["decision_hz"] == 2
                and config["decision_schedule"] == ("fixed" if mode == "lockstep" else "continuous")
                and config["realtime_response_policy"] == "apply-on-arrival"
                and config["time_scale"] == 1
                and config["seed"] == row["seed"]
            ):
                raise ValueError(f"A100 trial did not match its verified evidence: {folder}")
            yield {
                "campaign": campaign,
                "group": model,
                "mode": mode,
                "model": model,
                "seed": row["seed"],
                "run_id": run_id,
                "status": outcome["status"],
                "score": outcome["quality"],
                "mean_latency_ms": run["diagnostics"]["mean_latency_ms"],
                "api_cost_usd": None,
                "episode_sha256": digest,
            }


def merge_rows(historical, results):
    """Keep historical metrics where cohort measurements are not used."""
    cohorts = {(mode, *MODELS[model]): stats for (mode, model), stats in results.items()}
    rows = []
    for row in historical:
        if row["effort"] not in ("", "low"):
            continue
        key = tuple(row[field] for field in ("mode", "family", "model", "effort"))
        stats = cohorts.pop(key, None)
        if row["family"] == "Jev" and stats and "api_cost_usd" in stats:
            row = row | {"api_cost_usd": stats["api_cost_usd"], "cost_lower_bound_usd": None}
        rows.append(with_scores(row, stats))
    reference = {r["mode"]: r for r in historical if r["model"] == "Jev 1.14"}
    for (mode, family, model, effort), stats in cohorts.items():
        cost = stats.get("api_cost_usd")
        reference_cost = reference[mode]["api_cost_usd"]
        reference_latency = reference[mode]["mean_latency_s"]
        row = {
            "mode": mode,
            "family": family,
            "model": model,
            "effort": effort,
            "api_cost_usd": cost,
            "cost_lower_bound_usd": None,
            "cost_ratio": cost / reference_cost if cost is not None and reference_cost else None,
            "mean_latency_s": stats["mean_latency_s"],
            "latency_ratio": stats["mean_latency_s"] / reference_latency
            if reference_latency
            else None,
        }
        rows.append(with_scores(row, stats))

    for row in rows:
        baseline = results.get((row["mode"], "jev-1.14.0"), {}).get("api_cost_usd")
        if baseline:
            cost, lower = row["api_cost_usd"], row["cost_lower_bound_usd"]
            row["cost_ratio"] = cost / baseline if cost is not None else None
            row["cost_ratio_lower_bound"] = lower / baseline if lower is not None else None

    def ranking_group(row):
        return (
            MODES.index(row["mode"]),
            TRIAL_GROUPS.index("Codex" if row["effort"] else row["family"]),
        )

    def sort_key(row):
        score, latency = row["score"], row["mean_latency_s"]
        rate = row.get("success_rate", 0) if row["mode"] == "realtime" else 0
        return (
            *ranking_group(row),
            score is None,
            -rate,
            -score if score is not None else (inf if latency is None else latency),
            row["model"],
        )

    ordered = sorted(
        (
            row
            for row in rows
            if row["mode"] != "realtime" or (row["segments"] and row["score"] is not None)
        ),
        key=sort_key,
    )
    for _, group_rows in groupby(ordered, key=ranking_group):
        group = list(group_rows)
        best = max((r["score"] for r in group if r["score"] is not None), default=None)
        average = max(
            (r["trial_average_score"] for r in group if r["trial_average_score"] is not None),
            default=None,
        )
        for row in group:
            row["trial_highest"] = best is not None and row["score"] == best
            row["trial_average_highest"] = (
                average is not None and row["trial_average_score"] == average
            )
    return ordered


def with_scores(row, stats):
    if stats is None:
        return dict(
            row,
            segments=[],
            trial_best=f"{row['score']:.2f}" if row["score"] is not None else "—",
            trial_average="—",
            trial_average_score=None,
            score_source="Historical",
        )
    count = stats["successful"]
    if row["mode"] == "lockstep" and row["model"] == "Microsoft Decision 1.1":
        if count != len(SEEDS) or stats["best"] != stats["average"]:
            raise ValueError("Microsoft Decision 1.1 display requires ten identical successes")
        kinds = ["repeat"] * 9 + ["success"]
    elif row["mode"] == "lockstep" and (row["family"] == "Local" or stats.get("repeated")):
        if count + stats["failed"] != 1:
            raise ValueError("Collapsed lockstep requires exactly one counted flight")
        kinds = ["repeat"] * 9 + ["success" if count else "fail"]
    else:
        kinds = ["success"] * count + ["fail"] * stats["failed"]
    return dict(
        row,
        score=stats["best"],
        success_rate=None if "repeat" in kinds else count / (count + stats["failed"]),
        segments=[{"i": i, "kind": kind} for i, kind in enumerate(kinds)],
        trial_best=f"{stats['best']:.2f}" if count else "—",
        trial_average=f"{stats['average']:.2f}" if count else "—",
        trial_average_score=stats["average"],
        score_source="",
    )


def chart(results, theme):
    import vl_convert as vlc

    historical = load_rows(HISTORICAL_OUTPUT / "results.json")
    spec = figure_spec(merge_rows(historical, results), theme, trial_scores=True)
    return vlc.vegalite_to_svg(spec, vl_version="6.4") + "\n"


def main():
    import vl_convert as vlc

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh-local", action="store_true")
    if parser.parse_args().refresh_local:
        refresh_local()
    with SOURCE.open(newline="") as handle:
        results = summarize(csv.DictReader(handle))
    for theme in THEMES:
        svg = chart(results, theme)
        (OUTPUT / f"ten-trial-{theme}.svg").write_text(svg)
        (OUTPUT / f"ten-trial-{theme}.png").write_bytes(vlc.svg_to_png(svg, scale=2))


if __name__ == "__main__":
    main()
