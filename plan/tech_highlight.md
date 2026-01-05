# Battery-Sim-Agent — Technical Highlights and Method Details

This document summarizes the concrete technical contributions and implementation details of Battery-Sim-Agent, with pointers to modules in this repository. It is intended to support the Method section of the paper and to guide reproducibility.

---

## System Overview

Battery-Sim-Agent is a closed-loop LLM-agent framework that iteratively proposes microscopic battery parameters, runs PyBaMM simulations, compares simulated outputs with real observations, and reasons about the next parameter update.

- Core components:
  - LLM agent and messaging: `battery_agent/utils/llm.py`, `battery_agent/memory.py`, `battery_agent/prompt.yaml`
  - Simulator integration: `battery_agent/pybamm_runner.py`, `battery_agent/configs/pybamm.yaml`
  - Optimization pipelines: `battery_agent/pipeline/first_cycle_pipeline.py`, `battery_agent/pipeline/degradation_pipeline.py`
  - Plotting and feedback extraction: `battery_agent/utils/plot.py`
  - Experiment I/O and configs: `battery_agent/utils/exp.py`, `battery_agent/configs/*.yaml`
  - Baselines for comparison: `baseline/bayesian_optimization/BO/*`

---

## Agent Loop: From Observation to Parameter Update

Two main pipelines share the same loop pattern: simulate → extract feedback → prompt LLM → parse updates → repeat.

- First-cycle calibration pipeline: `battery_agent/pipeline/first_cycle_pipeline.py`
  - Iterations: configurable via `exp.SEARCH_ROUNDS`.
  - Simulation: `simulate_capacity(...)` returns text context, capacity, and detail for plotting.
  - Feedback construction: `generate_first_cycle_message(...)` builds either text-only or multi-modal (text + image) prompts.
  - Memory: messages are appended to `BatteryAgentMemory` for persistent agent context.
  - Update proposal: `call_llm_for_params_to_update(mode="first_cycle", ...)`, with regex-based parsing via `get_first_cycle_params_from_response(...)`.

- Long-horizon degradation pipeline: `battery_agent/pipeline/degradation_pipeline.py`
  - Simulation: `build_simulation(...)` + `solve_simulation(...)` with `pybamm.CasadiSolver`.
  - Feedback construction: `generate_degradation_message(...)` builds a structured message that includes a subset of cycles’ capacity pairs (real vs sim) and saves per-round capacity data to JSONL.
  - Multi-vote aggregation: when `exp.MULTI_VOTE_NUMBER > 1`, the agent performs multiple independent LLM calls and aggregates them with a second-stage prompt (`MULTI_VOTE`) to reduce variance and improve robustness.

---

## PyBaMM Integration and Simulation Fidelity

- Simulation builder: `battery_agent/pybamm_runner.py::build_simulation(...)`
  - Models: `SPMe` (default) and `DFN` are supported; runtime-selectable via configs (`battery_agent/configs/pybamm.yaml`).
  - Parameters: base set chosen by `DEFAULT_PARAMS_SET` with per-iteration updates applied via `ParameterValues.update(..., check_already_exists=False)`.
  - Solver: `CasadiSolver(mode="safe", dt_max=60)` to improve stability on stiff dynamics; `sim.track_cycles = True` to enable per-cycle metric extraction.

- First-cycle simulator helper: `simulate_capacity(...)`
  - Builds a canonical protocol (CC/CV and discharge), solves, and produces comparison plots against real data.
  - Returns: textual context with computed capacity and an optional `detail_info` structure for downstream analysis/visualization.

- Config-driven protocols: `battery_agent/configs/pybamm.yaml` defines `SINGLE_CYCLE`, `MODEL_OPTIONS`, and degradation mechanisms (e.g., enabling SEI while disabling plating and LAM as needed).

---

## Feedback Construction: Multi-modal and Structured Signals

Battery-Sim-Agent merges heterogeneous signals into LLM-readable prompts.

- Multi-modal prompts for first-cycle alignment: `generate_first_cycle_message(...)`
  - When `multi_modal=True`, constructs an OpenAI-compatible message with `[{type: "text"}, {type: "image_url", image_url: data_uri}]`, where `image_url` is a base64 data URI (`create_data_uri(...)`).
  - Text content is templatized via Jinja (`FIRST_CYCLE_PROMPT`) and includes (1) current parameter values, (2) qualitative rules-of-thumb we curated, (3) capacity and curve alignment goals, (4) explicit instruction to return updates as a Python dict literal.

- Structured, long-horizon feedback for degradation: `generate_degradation_message(...)`
  - Aggregates real vs simulated discharge capacity for a subset of cycles (configurable by `exp.INDEX_TO_SEARCH`).
  - Emits a compact JSON-rendered string (via Jinja `DEGREDATION_PROMPT`) that requires the LLM to return strictly JSON with:
    - `diff`: per-cycle discrepancies
    - `diff_reason`: hypothesized physical causes
    - `params_to_update`: parameter-level adjustments including amplitude, final value, and rationale
  - This structure encourages grounded, explainable updates and simplifies parsing.

- Persistent conversational memory: `BatteryAgentMemory`
  - Initializes with a `SYSTEM_PROMPT` role message.
  - Appends each round’s user messages and saves to JSONL (`results/.../memory.jsonl`) to preserve cross-round context and reduce prompt reconstruction.

---

## Reasoning Stabilization: Multi-Vote Aggregation

- Variance reduction via ensembling: `call_llm_for_params_to_update(mode="degradation", multi_vote_number=K)`
  - Gathers K independent LLM responses (JSON), then triggers a second-stage aggregation prompt `MULTI_VOTE` that:
    - Majority-votes or averages `diff` and `diff_reason`.
    - Groups `params_to_update` by name, consolidates `value_amplitude`, recomputes `value` deterministically, and merges rationales.
  - This improves stability under stochastic decoding and mitigates single-sample hallucinations.

---

## Efficiency in the Agent Loop

- Selective supervision on cycles: Instead of supervising all cycles each round, we use a configurable index subset (`exp.INDEX_TO_SEARCH`) to minimize prompt length and focus on the most informative points across the trajectory.
- Lightweight solver configuration: `CasadiSolver(mode="safe", dt_max=60)` balances stability and throughput; `track_cycles=True` allows direct extraction of per-cycle metrics without extra post-processing.
- Logging and minimal I/O overhead: Per-round results (params, capacities, messages) are streamed to JSONL with append semantics to avoid heavy serialization.
- Multi-modal only when needed: First-cycle pipeline toggles `multi_modal` to include images only when they provide discriminative cues (curve-shape mismatches), reducing token footprint otherwise.
- Multi-vote only when needed: `exp.MULTI_VOTE_NUMBER` allows switching between single-pass and ensemble aggregation depending on budget and variance.

Potential extensions (method section “efficiency” ablations):
- Memoization/cache of simulation results keyed by parameter hashes to avoid recomputation of revisited points.
- Parallel simulation of top-k candidate updates from multi-vote instead of serializing them.
- Fidelity scheduling: start with SPMe for fast search; switch to DFN near convergence.
- Early stopping based on no-improvement over N rounds or confidence heuristics from LLM rationales.

---

## Prompting Design: Physics-Grounded and Actionable

- Domain priors: `FIRST_CYCLE_PROMPT` encodes interpretable qualitative relationships (e.g., capacity vs. electrode thickness/volume fraction) that orient the LLM’s reasoning.
- Actionable outputs: prompts explicitly require outputs in machine-parseable formats:
  - First cycle: Python dict literal `updated_params = {...}` parsed via regex (`get_first_cycle_params_from_response`).
  - Degradation: strict JSON schema with numeric `value` fields.
- Tool awareness: `SYSTEM_PROMPT` sets the agent persona as a PyBaMM-savvy expert that reasons with the simulator as a tool.

---

## Baselines and Fairness

- BO baseline uses the same simulator harness: `baseline/bayesian_optimization/BO/pybamm_runner.py` (`build_simulation`, `solve_simulation`) mirroring the agent’s configuration to ensure fair comparison.
- A single `black_box_function(...)` interface encapsulates evaluation logic for BO.
- Shared plotting utilities (`baseline/.../utils/plot.py`) reflect identical post-processing pathways.

---

## What Makes Battery-Sim-Agent Novel (Technical Contributions)

- LLM-as-Reasoning Optimizer for scientific inverse problems: reframes parameter search as a hypothesis-test loop rather than purely numeric optimization.
- Multi-modal grounding for first-cycle calibration: integrates curve-shape visual evidence with textual context, enabling image-grounded reasoning.
- Structured, long-horizon supervision: compresses multi-cycle degradation data into a strict JSON interface that elicits causal explanations and parameterized actions.
- Variance-reduced decision-making via multi-vote aggregation: prompt-level ensembling to stabilize updates under stochastic generation.
- Tool-augmented, config-driven simulator control: consistent PyBaMM integration with track-cycles extraction and SEI-focused options for interpretable degradation alignment.
- Efficiency-aware loop design: selective cycle indexing, controllable multi-modal and multi-vote toggles, and stable solver settings.

---

## Suggested Ablations and Diagnostics (Mapping to Code Switches)

- Remove multi-modal images in first cycle (`multi_modal=False`).
- Disable multi-vote (`exp.MULTI_VOTE_NUMBER=1`).
- Swap models: SPMe → DFN (`pybamm.yaml: MODEL_NAME`).
- Vary cycle supervision density (`exp.INDEX_TO_SEARCH`).
- Memory ablation: restart memory per round vs. persistent `BatteryAgentMemory`.
- Prompt ablation: remove domain priors from `FIRST_CYCLE_PROMPT`.

These toggles isolate the contribution of each design choice.

---

## Method Storyline (Camera-Ready Draft Aid)

- Problem: Real battery testing is time-consuming and costly; to scale experimentation, we need high-fidelity digital twins. However, simulators operate on microscopic parameters while measurements are macroscopic → inverse problem.
- Insight: Treat parameter estimation as a scientific reasoning task. An LLM agent can inspect simulator outputs, compare to targets, hypothesize physical causes of discrepancies, and propose next experiments.
- Approach: Battery-Sim-Agent runs a closed loop with PyBaMM. For first-cycle calibration, it uses multi-modal evidence (voltage/current curves). For long-horizon degradation, it supervises on a subset of cycles and elicits structured JSON updates. A multi-vote aggregator improves stability.
- Results: On PyBaMM benchmarks (SPMe/DFN), the agent achieves <4% MAPE with fewer simulations than BO/CMA-ES. Parameters inferred from real data improve downstream SOH prediction over purely data-driven baselines.
- Takeaway: A general, extensible recipe for “reasoning optimizers” that close the loop with scientific simulators, accelerating digital twin construction.

---

## Reproducibility Notes

- Configs: `battery_agent/configs/pybamm.yaml` and `battery_agent/configs/exp.yaml` (and `llm.yaml`) centralize experiment control.
- Logs and artifacts: Per-run JSONL files record parameters, capacities, and all LLM messages; plots are stored under `results/<time_stamp>/plot`.
- Environment: `requirements.txt` lists Python dependencies; PyBaMM is required with CasADi backend.

---

## Next Engineering Steps (Optional)

- Add a simulation result cache and early stopping criteria.
- Implement fidelity scheduling (SPMe warm start, DFN refinement) as a first-class feature.
- Parallelize candidate evaluation from multi-vote.
- Add uncertainty estimation (e.g., bootstrap over LLM suggestions) to drive adaptive exploration.


