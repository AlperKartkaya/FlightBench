# How we ran the local models on Colab

We ran every model in the benchmark’s **Local** group on Google Colab. “Local” means the model and FlightBench run on the same Colab VM, not on a developer’s laptop. FlightBench talks to a model server on `127.0.0.1` rather than to a hosted inference API.

## Set up and run the models

We checked the GPU and available memory, pinned the model weights and inference runtime, and kept the model’s Python environment separate from FlightBench’s. For gated Hugging Face weights, the download token stayed in Colab Secrets. A small adapter translated FlightBench’s standard decision requests into the model’s native format. We loaded one model at a time and stopped its server before loading the next.

FlightBench ran the same landing scenario for each model. In Lockstep, it waits for each reply on a fixed 2 Hz simulation schedule. In Realtime, it applies replies on arrival and sends the next request as soon as the previous reply returns. For new cohorts, we start with two Lockstep flights and count them as one outcome if the replay confirms the same flight result and final aircraft state; otherwise, we run ten. We run ten Realtime flights regardless of the Lockstep result. See the [benchmark records](README.md) for the coverage of earlier campaigns.

## Control the jobs through a tunnel

We paste the [Colab bridge cell](../../scripts/colab_bridge.py) into the notebook and configure the working directory, a dedicated export folder, and a list of named jobs. Each job specifies exactly which program and arguments to run. The cell starts a small server on the VM and exposes **only that bridge** through a temporary Cloudflare Quick Tunnel. It prints a URL and a bearer token, which the notebook owner shares privately with the coding agent, never in Git.

With that token, the agent can start one registered job at a time, check whether it is still running, and download logs and recordings from the export folder. The bridge doesn’t accept arbitrary shell commands or file uploads. The model server is not exposed: all inference requests stay on the VM, so the tunnel is not part of the measured latency.

If the tunnel drops, the benchmark can still be running. Rerunning the bridge cell on the same VM gives a fresh URL and token without stopping the job. We check its status and logs before starting anything again.

## Save and verify the flights

We copy the flight recordings, full request and response logs, and run metadata out of Colab as runs finish. We replay the recorded controls to verify the result and keep any final reply that arrived after a Realtime flight ended in the log, without counting it as a flown action. We verify that the files were copied before ending the runtime: a tunnel reconnect can restore access to the same VM, but it cannot recover files from a replaced VM.

See the [Colab runbook](../../.agents/skills/flightbench-colab-local-models/SKILL.md) for the exact bridge commands and recovery steps.
