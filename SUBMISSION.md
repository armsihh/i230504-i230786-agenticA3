# G09 submission status

Group G09: Areej Fahim (i230504, leader) and Armish Tauqir (i230786). Memory **M2** (fact memory), training **A1** (QLoRA SFT).

The submission is complete for the two A0 versions (M0+A0, M2+A0) with seed 13. Everything that depends on the A1 adapter is marked **[TO BE ADDED]** in the files below; training was still running at the first submission.

## What is in this submission
| Item (assignment step) | Where | Status |
|---|---|---|
| Test questions and peer review (Step 1) | `contrib/G09.jsonl`, `review/G09.csv` | Done |
| Memory code (Step 2) | `agent/memory/m2_facts.py` (switch off with `--memory M0`) | Done |
| MEMORY.md (Step 2) | `MEMORY.md` | Done. Example 2's final model answer is [TO BE ADDED] |
| Adapter and model card (Step 3) | `MODEL_CARD.md`, `notebooks/finetune_qlora.ipynb` | Data, leakage check and settings done. Adapter link, training time, loss plot, results and failure cases are [TO BE ADDED] |
| Traces (Step 4) | `submission/G09_traces_dev.jsonl.gz`, `submission/G09_traces_test.jsonl.gz` | Done for M0+A0 and M2+A0; both pass `harness.trace_export` |
| Citation checker (Step 4) | `agent/cite_check.py` | Done |
| Automatic test (Step 4) | `.github/workflows/regression.yml`, `scripts/pre-push`, `results/accepted_smoke.json` (mock 53.67, real model 91.17) | Done |
| Dashboard (Step 4) | `report/dashboard_dev.png` (from `scripts/dashboard.py`) | Done for the A0 versions; A1 bars [TO BE ADDED] |
| 60 labelled mistakes (Step 4) | `ERRORS.csv` (built and checked with `scripts/label_errors.py`) | Done: 60 turns from M0+A0 and M2+A0 |
| Results (Step 5) | `results/` | Seed 13: M0+A0 and M2+A0 on dev and on the secret test, plus the memory experiment (`G09X1_M2+A0_dev_s13`). M0+A1 and M2+A1 are [TO BE ADDED]. Seeds 42 and 2026 were not run (see `DEVIATIONS.md`) |
| Paper section (Step 6) | `report/section.tex` (+ `report/dashboard_dev.png`) | Written; A1 numbers are [TO BE ADDED]. PDF compiled on Overleaf |
| Deviations | `DEVIATIONS.md` | Up to date |

## Coverage (`python scripts/merge_runs.py --status`)
```
 test | s13 | s42 | s2026          dev | s13 | s42 | s2026
M0+A0 |  ✓  |  ✗  |  ✗          M0+A0 |  ✓  |  ✗  |  ✗
M2+A0 |  ✓  |  ✗  |  ✗          M2+A0 |  ✓  |  ✗  |  ✗
M0+A1 |  ✗  |  ✗  |  ✗          M0+A1 |  ✗  |  ✗  |  ✗
M2+A1 |  ✗  |  ✗  |  ✗          M2+A1 |  ✗  |  ✗  |  ✗
memory experiment G09X1 (dev): seed 13
```

## Headline numbers (practice set, seed 13, from `harness.summarize`)
| Version | Score | Accuracy | Citation F1 | Memory recall | Tokens/turn |
|---|---|---|---|---|---|
| M0+A0 | 60.57 | 0.63 | 0.51 | 0.30 | 1691 |
| M2+A0 | 89.81 | 0.84 | 0.92 | 0.82 | 1404 |
| M0+A1 | [TO BE ADDED] | | | | |
| M2+A1 | [TO BE ADDED] | | | | |
