# G09 submission status

Group G09: Areej Fahim (i230504, leader) and Armish Tauqir (i230786). Memory **M2** (fact memory), training **A1** (QLoRA SFT).

All four versions are done on the practice set (dev) with all three seeds. On the secret test, M0+A0 and M2+A0 are done (seed 13); M0+A1 and M2+A1 are running. Items still open are marked **[TO BE ADDED]**.

## What is in this submission
| Item (assignment step) | Where | Status |
|---|---|---|
| Test questions and peer review (Step 1) | `contrib/G09.jsonl`, `review/G09.csv` | Done |
| Memory code (Step 2) | `agent/memory/m2_facts.py` (switch off with `--memory M0`) | Done |
| MEMORY.md (Step 2) | `MEMORY.md` | Done. Example 2's final model answer is [TO BE ADDED] |
| Adapter and model card (Step 3) | `MODEL_CARD.md`, `notebooks/kaggle_finetune.ipynb`, `notebooks/finetune_qlora.ipynb` | Data, leakage check, settings, adapter hash, dev results and failure cases done. Adapter link, training time, GPU-hours and loss plot are [TO BE ADDED] |
| Traces (Step 4) | `submission/G09_traces_dev.jsonl.gz`, `submission/G09_traces_test.jsonl.gz` | Dev: all four versions, 3 seeds. Test: M0+A0 and M2+A0; A1 [TO BE ADDED] |
| Citation checker (Step 4) | `agent/cite_check.py` | Done |
| Automatic test (Step 4) | `.github/workflows/regression.yml`, `scripts/pre-push`, `results/accepted_smoke.json` (mock 53.67, real model 91.17) | Done |
| Dashboard (Step 4) | `report/dashboard_dev.png` (from `scripts/dashboard.py`) | Done: all four versions, 3 seeds |
| 60 labelled mistakes (Step 4) | `ERRORS.csv` (built and checked with `scripts/label_errors.py`) | Done: 60 turns from M0+A0 and M2+A0; A1 failures are counted in the report and described in `MODEL_CARD.md` |
| Results (Step 5) | `results/` | Dev: 4 versions × 3 seeds. Test: M0+A0, M2+A0 seed 13; M0+A1, M2+A1 [TO BE ADDED]. Memory experiment `G09X1_M2+A0_dev_s13` |
| Paper section (Step 6) | `report/section.tex` (+ `report/dashboard_dev.png`) | Written with all dev results and effects. PDF compiled on Overleaf |
| Deviations | `DEVIATIONS.md` | Up to date |

## Coverage (`python scripts/merge_runs.py --status`)
```
 test | s13 | s42 | s2026          dev | s13 | s42 | s2026
M0+A0 |  ✓  |  ✗  |  ✗          M0+A0 |  ✓  |  ✓  |  ✓
M2+A0 |  ✓  |  ✗  |  ✗          M2+A0 |  ✓  |  ✓  |  ✓
M0+A1 |  ✗  |  ✗  |  ✗          M0+A1 |  ✓  |  ✓  |  ✓
M2+A1 |  ✗  |  ✗  |  ✗          M2+A1 |  ✓  |  ✓  |  ✓
memory experiment G09X1 (dev): seed 13
```

## Headline numbers (practice set, seeds 13/42/2026, from `harness.summarize`)
| Version | Score [95% CI] | Accuracy | Citation F1 | Abstain F1 | Memory recall | Tokens/turn |
|---|---|---|---|---|---|---|
| M0+A0 | 61.48 [54.32, 68.60] | 0.64 | 0.52 | 0.60 | 0.31 | 1696 |
| M0+A1 | 60.54 [55.25, 65.76] | 0.53 | 0.50 | 1.00 | 0.12 | 1616 |
| M2+A0 | 90.19 [85.02, 94.21] | 0.85 | 0.92 | 0.97 | 0.82 | 1405 |
| M2+A1 | 84.04 [78.55, 89.55] | 0.77 | 0.82 | 1.00 | 0.72 | 1375 |

Memory effect +26.23 [+20.00, +31.65]; training effect −3.42 [−7.44, +0.95]; interaction −5.25 [−13.08, +2.38].
