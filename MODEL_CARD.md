# MODEL_CARD.md: Group G09, training type A1 (QLoRA SFT)

> Settings are from `harness/config.yaml`; data numbers are copied from the training notebook's output. Items marked [TO BE ADDED] are filled in once training and the A1 runs finish.

## Adapter
| Item | Value |
| --- | --- |
| Download link (Hugging Face or Google Drive) | [TO BE ADDED] (Google Drive folder `qanoonarena/G09_A1`) |
| Base model | Qwen/Qwen3-4B-Instruct-2507 (from harness/config.yaml) |
| Method | QLoRA SFT (4-bit NF4 base, LoRA adapter on q/k/v/o/gate/up/down projections), `notebooks/finetune_qlora.ipynb` sections 1–4 and 6 |
| Adapter hash (from the run manifest `adapter_hash`) | [TO BE ADDED] (from `results/G09_M0+A1_dev_s13.json`) |

## Training data
| Item | Value |
| --- | --- |
| Source | `python -m harness.build_sft_data --out data_sft.jsonl` on the train split (`harness/data/train.jsonl`, 1851 sessions / 1851 gold turns) |
| Prompt format | Exactly the run-time prompt: fixed system prompt, the BM25 top-5 documents, the earlier turns as MEMORY using the **M0 window**, and the question. The target is the JSON answer `{"answer", "citations", "abstain"}` built from the gold record. Loss is on the answer only (`completion_only_loss=True`). |
| Number of SFT examples | 1851 (`wrote 1851 SFT examples to data_sft.jsonl (limit 2000)`). 240 of them were longer than 2048 tokens; their retrieved-document text was shortened until each fit in 2040 tokens (the answer is never cut). Logged in `DEVIATIONS.md`. |
| Leakage check passed (output line) | `OK: no overlap with evaluation questions.` |
| Excluded data | No dev, smoke, secret-test, or other groups' (contrib) questions were used for training or tuning. |

## Settings (must match harness/config.yaml)
| Setting | Value |
| --- | --- |
| Epochs | 2 |
| LoRA r / alpha / dropout | 16 / 32 / 0.05 |
| Learning rate (SFT) | 2e-4, cosine schedule, 3% warm-up |
| Batch | 1 per device × 8 gradient accumulation = effective 8 |
| Max sequence length | 2048 |
| Precision | 4-bit NF4 base with double quantisation, fp16 compute, gradient checkpointing. Trainable LoRA weights that loaded as bfloat16 are cast to float32 (the T4 has no bfloat16; logged in `DEVIATIONS.md`) |
| Seed | 13 (first fixed seed) |
| Optimizer steps | 464 (1851 examples × 2 epochs / effective batch 8) |
| Checkpoints | the repo version of the notebook saves every 40 steps to Google Drive, so a run cut off by Colab resumes where it stopped (no effect on the training itself) |

## Cost
| Item | Value |
| --- | --- |
| GPU | Google Colab, NVIDIA Tesla T4 (16 GB) |
| Training time (wall clock) | [TO BE ADDED] (`sft_minutes`; about 28 s per step was observed, so roughly 3.6 h for 464 steps) |
| GPU-hours | [TO BE ADDED] |

## Training curves
![SFT loss](report/sft_loss.png) [TO BE ADDED]

First logged values (training loss every 10 steps, from the run in progress): 1.250, 0.459, 0.314, 0.332, 0.226, 0.343, 0.215, 0.248, 0.214, 0.251, 0.202 (steps 10–110). The loss falls quickly because the target is a short JSON answer in a fixed format.

## Results on the practice set (dev, seed 13 only; see `DEVIATIONS.md`)
From `python -m harness.summarize --group G09 --split dev`.

| Version | Score | Accuracy | Citation F1 |
| --- | --- | --- | --- |
| M0+A0 | 60.57 [53.16, 68.24] | 0.63 | 0.51 |
| M0+A1 | [TO BE ADDED] | [TO BE ADDED] | [TO BE ADDED] |

## Known failure cases
[TO BE ADDED]: at least 3 examples where the trained model is wrong, with the error code (E1 to E8), from `python scripts/error_triage.py --group G09 --split dev --config M0+A1`, each checked in the trace.

## Note for the analysis
The SFT prompts use the **M0 window** as MEMORY (that is how `build_sft_data` builds them), so the adapter never saw M2's fact-list format during training. If M2+A1 gains less than M0+A1 + M2+A0 would suggest (a negative interaction), this mismatch is a likely reason. Discuss it in the report.
