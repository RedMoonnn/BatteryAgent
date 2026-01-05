# Method (Sketch/Outline)

This outline follows a total–part structure: we first describe the overall agent loop and core components, then detail the design contributions and scenario pipelines. Each H2 section has exactly four H3 subsections.

---

## 3. Method Overview (Total)

### 3.1 Problem Setup and Notation
- Define the inverse estimation task: find microscopic parameters θ so that simulator S(θ) matches observed macroscopic data Y (curves, capacities). θ ∈ R^d; S is PyBaMM (SPMe/DFN). Loss L compares Y_real vs. Y_sim. Gradients unavailable.

### 3.2 Battery-Sim-Agent Loop (Overall Pipeline)
- Round t: propose θ_t → simulate Y_sim^t → construct feedback F_t (multi-modal/structured) with memory M_{1:t-1} → LLM agent returns Δθ_t → update θ_{t+1}. Emphasize closed-loop, reasoning-driven optimization.

### 3.3 Core Components
- Simulator interface (model/options, protocol, per-cycle metrics), feedback builder (image + JSON summaries), LLM agent (prompts, memory, parsers), orchestration (first-cycle / degradation pipelines).

### 3.4 Objective and Stopping Criteria
- Objectives: curve alignment RMSE, capacity trajectory MAPE, and runtime cost. Stopping by improvement plateau, budget, or tolerance thresholds.

---

## 4. Design Contributions (Part)

### 4.1 Reasoning Optimizer (Reframing)
- Parameter search as hypothesis–test: explain discrepancies and propose physics-grounded updates; generalizes across models/protocols via prompting, no surrogate/acquisition design.

### 4.2 Multi-modal and Structured Feedback
- First cycle: text context + curve image; instruct LLM to analyze CC/CV durations and shapes; return dict literal `updated_params`.
- Degradation: strict JSON schema with `diff`, `diff_reason`, `params_to_update` (numeric values), enabling causal, actionable updates and simple parsing.

### 4.3 Robustness Mechanisms
- Persistent conversational memory; warm-up via first-cycle calibration; multi-vote aggregation with second-stage merging; optional self-revision/human checks and trial-and-error knowledge correction.

### 4.4 Efficiency Mechanisms
- Selective cycle indexing; toggled multi-modal and multi-vote; stable Casadi solver and lightweight JSONL I/O; extensions: caching, parallel top-k, fidelity scheduling (SPMe→DFN).

---

## 5. Scenario Pipelines

### 5.1 First-Cycle Calibration Pipeline
- Goal: match early-cycle capacity/shape; coarse but physically consistent θ. Multi-modal prompt, dict-literal updates, early stopping by RMSE/capacity tolerance.

### 5.2 Long-Horizon Degradation Pipeline
- Goal: fit capacity trajectory with SEI-centric options; predictive θ. JSON supervision, periodic plotting, multi-vote for stability, stopping by plateau/budget.

### 5.3 Data Settings and Protocols
- Simulator protocols (CC/CV + discharge), model options (SPMe/DFN, SEI toggles), cycle indices for supervision, and mapping from real datasets to feedback.

### 5.4 Update Rules, Stopping, and Metrics
- Update application with bounds/constraints; metrics per round (RMSE, MAPE, calls/time); convergence criteria and checkpointing.

---

## 6. Practical Considerations & Reproducibility

### 6.1 Configurations and Defaults
- Centralized YAML (models/options/protocols/votes/indices); default SPMe + SEI and DFN variants; seeds and temperatures.

### 6.2 Safety and Physical Constraints
- Enforce parameter ranges and relations (e.g., volume fraction ordering); reject/clip invalid proposals; unit consistency.

### 6.3 Evaluation and Logging
- Compute metrics per round; store plots and JSONL streams of params, capacities, and messages; artifact folder structure.

### 6.4 Implementation Notes
- Module pointers (runner, pipelines, prompts, memory); environment/requirements; reproducible scripts and expected runtimes.

---

## 7. Method Summary

### 7.1 Loop Recap
- Closed-loop LLM agent with PyBaMM, updating θ via reasoning.

### 7.2 Feedback Recap
- Multi-modal (curves) and structured JSON for long-horizon signals.

### 7.3 Robustness Recap
- Memory, warm-up, and multi-vote stabilize suggestions.

### 7.4 Efficiency Recap
- Selective indexing, toggles, and stable solver reduce cost; extensions enable further acceleration.
