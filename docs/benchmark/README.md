# Benchmark flight data

[CSV](ten-trial-results.csv) contains one row per scored flight: campaign and group,
model, mode, seed, run ID, terminal status, V2 score, mean latency, API-equivalent
cost for Jev, GPT‑6.2 Sol and the Decision APIs, and SHA-256 of the compressed episode.
Failures count in the outcome bar, but not in the best or average score. No successful
landing means both scores are unavailable. The H2O Lockstep reference row was recovered
from the Colab status capture, so its episode ID and hash are left blank.

The ten seed labels (42, 101, …, 909) identify ten repeats of the same calm-air Easy
scenario; they are not ten different weather conditions. Lockstep waits for each
response at fixed 2 Hz. All new realtime benchmark runs use 1× speed, start the
next request when the previous reply arrives, and apply replies on arrival.
The displayed realtime cohorts use that policy except Drex Max v1.2, whose
earlier fixed 2 Hz cohort discarded stale replies. A gray block adds
neither a success nor a failure:
for local lockstep only the reference flight (seed 42) is counted; for Microsoft Decision 1.1
and the audited Decision API repeats below, one colored block represents the identical
Lockstep results. Codex ten-flight rows use
low reasoning. No score-based retries are part of the data. Realtime cohorts in the
CSV are shown only if at least one flight landed.

Within each family, Realtime ranks by landing success rate, with best score breaking
ties. Lockstep ranks by best score because a single counted outcome does not give
a comparable success rate. Unscored models follow by mean latency, fastest first.
The highest best and average scores are highlighted in each family and mode.

For the dates below, we use the general-availability launch where documented; otherwise we use
the provider's public release announcement or the first published model weights if
there is no dated announcement. Decision APIs are dated by endpoint release.

| Group | Release dates (2026) |
| --- | --- |
| Jev | [1.14: Oct 14](https://typesafe.ai/blog/jev-1-14), [1.13: Sep 15](https://typesafe.ai/blog/introducing-system-one-models-and-jev) |
| Codex | [OpenAI changelog](https://developers.openai.com/api/docs/changelog): 6.2 Sol: Nov 17; 6.1 Terra: Oct 26; 6.1 Sol: Sep 29; 6 Luna: Sep 22; 6 Astra: Sep 3 |
| Local | [Bison 1: Nov 20](https://www.baseten.co/resources/changelog/bison-1-and-groundhog-1-available-on-baseten/), [GLiDE v1.2: Oct 22](https://fastino.ai/blog/training-glide-sota-decision-model) |
| Decision API | [Microsoft Decision 1.1: Nov 17](https://commandline.microsoft.com/microsoft-decision-model-ga/), [Gemini Decision 1: Nov 11](https://blog.google/innovation-and-ai/technology/developers-tools/gemini-decisions-api/), [Luna: Oct 22](https://openai.com/index/decisions-api/), [Microsoft Decision 1: Oct 9](https://commandline.microsoft.com/microsoft-decision-1-model-foundry/) |

| Local campaign | Eligible evidence | Excluded attempts |
| --- | --- | ---: |
| `2026-11-15-ten-trial-easy` | 110 audited flights; both Jev modes, Codex and three Decision APIs in lockstep | 21 |
| `2026-11-19-microsoft-decision-1.1-easy` | 10 audited Microsoft Decision 1.1 lockstep flights | 1 |
| `2026-11-20-glide-v1.2-easy-20-continuous` | GLiDE v1.2: 0/1 lockstep, 0/10 realtime | 9 identical lockstep repeats not plotted |
| `2026-11-21-bison-31b-easy-20` | Bison 1: 0/1 lockstep, 0/10 realtime | 9 identical lockstep repeats not plotted |
| `2026-11-24-gpt-6.2-sol-easy` | 10 audited GPT‑6.2 Sol lockstep flights; 8/10 | 1 |
| `2026-11-25-microsoft-decision-1.1-realtime` | 10 audited realtime flights; 0/10 (9 nose-first contacts, 1 runway excursion) | 0 |
| `2026-11-26-decision-realtime-microsoft` | Microsoft Decision 1: 0/10 realtime (9 nose-first contacts, 1 runway excursion) | 0 |
| `2026-11-26-decision-realtime-luna` | Luna: 0/10 realtime (6 nose-first contacts, 2 runway excursions, 2 out of bounds) | 0 |
| `2026-11-26-decision-realtime-gemini` | Gemini Decision 1: 0/10 realtime (10 out of bounds) | 0 |
| `2026-11-27-jev-realtime` | 20 audited realtime flights: Jev 1.13 7/10; Jev 1.14 8/10 | 0 |

The first A100 campaign (`2026-11-25-a100-lockstep`) completed all 33 scored flights.
Decider's first audited lockstep flight is retained; extra lockstep repeats and
the interrupted tenth lockstep attempt are not counted. The follow-up
(`2026-11-27-a100-lockstep`) adds one replay-verified lockstep flight per model.
Its exploratory realtime flights are kept out of the chart and CSV.

| Colab model and release date | Lockstep landings | Realtime landings |
| --- | ---: | ---: |
| Strands Decider v2 31B ([Nov 23](https://strandsagents.com/blog/introducing-strands-decider-v2/)) | 1/1 (74.50) | 0/10 (exploratory) |
| Groundhog 1 ([Nov 20](https://www.baseten.co/resources/changelog/bison-1-and-groundhog-1-available-on-baseten/)) | 1/1 (64.61) | 0/10 |
| Kudhab ([Nov 17](https://huggingface.co/plantwaterer/kudhab/commits/main)) | 1/1 (67.14) | 0/10 |
| Karpo Decision 31B ([Nov 13](https://karpo.ai/blog/karpo-decision-31b)) | 0/1 | Not run |
| KnowLine‑31B Gen2 ([Nov 13](https://huggingface.co/PelaAI/KnowLine-31B-Gen2#releases)) | 0/1 | 0/10 |
| Decider v1.3 27B ([Nov 12](https://www.perplexity.ai/hub/blog/perplexity-decider)) | 0/1 | 0/10 |

Campaigns have a `status.json` and audit report under `docs/evaluations/<campaign>/`.
The corresponding manifests, episode archives, replays and provider journals are
retained locally under `leaderboard/campaigns/<campaign>/`, not bundled in this checkout.
The local cohorts were replay-audited in their original environment; no strict leaderboard
submission or hosted Bison API parity is claimed. Earlier Decision API realtime pilots are not
pooled across different timing policies. The Gemini Decision 1 realtime adapter spaces HTTP
requests by at least four seconds for quota; its result reflects that pacing, not unthrottled
provider performance. Microsoft Decision 1.1's realtime series uses
the archived seed-42 flight plus nine repeats on the same simulator source and protocol.
Its ten lockstep flights had identical requests, answers and applied actions. In realtime,
all ten applied action sequences differed even though identical recorded requests received
identical categorical answers and probabilities.

The original `2026-12-03-decision-apis` import contained 84 replay-verified flights. In Lockstep,
the requests, returned answers (including probabilities and confidence), and applied
actions matched across every run of each model. Request IDs and timing are not model outputs.

| Decision API | Lockstep landings / flights run | Original realtime landings / flights run |
| --- | ---: | ---: |
| SubQ Snap 1.2 | 0/10 | 2/10 |
| Drex Max v1.2 | 0/10 | 1/10 |
| Liquid d1.3-ultra (OpenRouter) | 10/10 | 0/10 |
| Perplexity Decider v1.3 (OpenRouter Free) | 0/2 | 0/10 |
| LingDT Decision Fast 1.0 (OpenRouter Free) | 0/2 | 0/10 |

Drex was paced for quota; latency is measured at the controller and includes any
wait from pacing. The chart prices recorded input usage at the published
[SubQ rate](https://docs.subq.ai/using-the-api/release-notes/#subq-snap-13) ($0.04 per million) and the
[Nace API reference rate](https://console.nace.ai/docs/drex/reference/models)
($0.03 per million), before credits. The three OpenRouter rows use the costs returned
in the API responses. HTTP 402 is not a landing failure.

The `2026-12-04-decision-realtime-continuous` import uses the ten-flight cohorts below.
SubQ Snap 1.2, Liquid d1.3-ultra and Perplexity Decider v1.3 replace their earlier
realtime cohorts. Liquid results below used the direct Liquid API, not
OpenRouter. Perplexity used OpenRouter's free endpoint.
Costs use the recorded provider charges (including the final reply, if billed)
or, for SubQ, the logged input tokens at the rate above.

| Decision API | Realtime landings |
| --- | ---: |
| SubQ Snap 1.2 | 8/10 |
| Liquid d1-ultra | 4/10 |
| Liquid d1.2 | 6/10 |
| Liquid d1.2-ultra | 5/10 |
| Liquid d1.3-ultra | 1/10 |
| Perplexity Decider v1.3 | 1/10 |

Drex Max v1.2 retains its original realtime cohort (1/10); its later continuous
cohort (0/10) is archived separately. The two timing policies are not pooled.

The `2026-12-04-liquid-direct-lockstep` import adds 14 replay-verified flights via
the direct Liquid API. d1-ultra and d1.2-ultra each landed twice with the same
touchdown, final state and score, so each counts as one outcome in the chart.
d1.2's first two flights differed; it landed 8 of 10 in the full cohort.
Cost uses the charges recorded in the API responses. The d1.3-ultra lockstep
cohort remains the OpenRouter one above.

The `2026-12-03-colab-local-models` import uses one Lockstep reference flight per
model. [H2O Lightning 31B](colab-h2o-lockstep-status.json) landed 10/10 with the
same 9.849 score, touchdown and final state, despite a few differing choices.
T-Decision 1 27B repeated a nose-first contact (0/2), and d3-turbo repeated a
runway excursion (0/2). All three went 0/10 in Realtime. Those flights are in the
CSV but do not appear in the Realtime chart.

Jev Realtime sends the next request as soon as the previous one returns, rather than
waiting for the next 2 Hz tick. Jev cost per flight is the mean across all ten flights in
each mode. We use logged input
tokens, including the final Realtime response when it arrives after the flight ends, at
[TypeSafe's $0.042 per million input tokens](https://help.typesafe.ai/articles/5187202169-how-much-does-jev-cost).
Cost comparisons use the Jev 1.14 mean in the same mode. Latency comparisons still use
the historical Jev 1.14 reference for that mode.

The original Codex rows retain their historical cost and latency values.
GPT‑6.2 Sol uses the best-scoring flight (seed 101) for cost and latency. Cost uses the
recorded provider token usage and [OpenAI Standard short-context rates](https://developers.openai.com/api/docs/models/gpt-6.2-sol),
not actual Codex billing. Local models show average per-flight latency relative to the
same mode's historical Jev 1.14 time, without assuming a comparable API price.
The separate historical cost chart is unchanged.

Decision API costs are the arithmetic mean of the recorded per-flight costs, including
failed landings. The exporter prices successful responses from the provider
journals; transport retries without reported usage are not included.
The estimates and costs reported by API responses are not invoice totals.

| Decision endpoint | Input tokens across ten flights | Published USD per 1M input tokens |
| --- | ---: | --- |
| Luna Decision API | 1,372,890 | [$0.10 uncached](https://developers.openai.com/api/docs/guides/decisions#pricing-and-availability); the journals show no cache activity |
| Microsoft Decision 1.1 | 3,556,850 | [$0.042 Global Standard](https://techcommunity.microsoft.com/blog/azure-ai-foundry-blog/introducing-microsoft-decision-1-1-build-faster-more-efficient-ai-applications-w/4573877) |
| Microsoft Decision 1 | 2,769,993 | [$0.042](https://commandline.microsoft.com/microsoft-decision-1-model-foundry/) |
| Gemini Decision 1 | 3,130,870 | [$0.10 paid tier](https://blog.google/innovation-and-ai/technology/developers-tools/gemini-decisions-api/) |

All four endpoints have no output-token charge.

Rebuild the SVG and PNG for both themes from the CSV:

```sh
uv run --no-sync --with vl-convert-python==1.9.0 python -m examples.build_trial_visuals
```

On the machine with the original logs, add `--refresh-local` to re-export the CSV
after checking the manifests and replay outputs. The audited December 3 and 4 imports
are preserved on refresh. The Sol 6.2 campaign is included
only after all ten runs pass its audit.
