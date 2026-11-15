# Blockchain Core Engine (BCE) - Research Notes & Experiment Framework

This document defines the research methodology and logging template for all experiments conducted within the Blockchain Core Engine project.

---

## Experiment Documentation Template

Each research experiment conducted in `research/experiments/` must follow this standard format:

```markdown
# Experiment [EXP-XXX]: [Experiment Title]

## 1. Objective & Hypothesis
* **Objective:** Clear, concise statement of what is being investigated.
* **Hypothesis:** Testable, falsifiable prediction regarding system behavior or performance.

## 2. Experimental Setup
* **Hardware Environment:** CPU, Memory, Operating System.
* **Runtime:** Python version, interpreter flags.
* **Software Commit:** Git SHA-256 commit hash of the engine codebase.
* **Configuration:** Parameters (e.g., difficulty, block size, transaction count, hashing algorithm).

## 3. Dataset & Input Generation
* Description of synthetic or deterministic test vectors used.
* Random seed (if pseudo-random data is utilized) to guarantee exact reproducibility.

## 4. Methodology & Execution
* Step-by-step description of the execution process.
* Commands executed to initiate the test.

## 5. Empirical Results & Data
* Tabulated measurements (latency, throughput, hash rates, memory consumption).
* Plots or summary statistics.
* Edge-case findings and failure modes.

## 6. Analysis & Discussion
* Evaluation of hypothesis against observed empirical data.
* Comparison between theoretical complexity and empirical results.
* Security or integrity implications.

## 7. Limitations & Future Work
* Constraints of the experiment (e.g., single-node vs. distributed network, synthetic vs. real workloads).
* Next research questions arising from findings.
```

---

## Research Experiment Log

| ID | Date | Subject / Focus | Status | Linked Report |
|---|---|---|---|---|
| EXP-001 | Pending | SHA-256 Avalanche Effect & Determinism | Proposed | `research/experiments/exp_001_avalanche.md` |
| EXP-002 | Pending | Tamper Detection Sensitivity & Fault Localization | Proposed | `research/experiments/exp_002_tamper_detection.md` |
| EXP-003 | Pending | Merkle Tree Verification Performance vs. Linear Hash Lists | Proposed | `research/experiments/exp_003_merkle_trees.md` |
| EXP-004 | Pending | Proof of Work Difficulty Scaling & Hash Rate Invariance | Proposed | `research/experiments/exp_004_pow_difficulty.md` |
