# MODEL_CARD.md: Group G09, training type A1 (QLoRA SFT)

> Pre-filled with the fixed settings from `harness/config.yaml`. **Areej:** fill in every `TODO` from your Colab run. Never guess a number; copy it from the notebook output.

## Adapter
| Item | Value |
| --- | --- |
| Download link (Hugging Face or Google Drive) | TODO |
| Base model | Qwen/Qwen3-4B-Instruct-2507 (from harness/config.yaml) |
| Method | QLoRA SFT (4-bit NF4 base, LoRA adapter), `notebooks/finetune_qlora.ipynb` sections 1–4 and 6 |
| Adapter hash (from the run manifest `adapter_hash`) | TODO (any `results/G09_M0+A1_dev_s13.json`) |

## Training data
| Item | Value |
| --- | --- |
| Source | `python -m harness.build_sft_data --out data_sft.jsonl` on the train split (`harness/data/train.jsonl`, 1851 sessions / 1851 gold turns) |
| Prompt format | Exactly the run-time prompt: fixed system prompt, the BM25 top-5 documents, the earlier turns as MEMORY using the **M0 window**, and the question. The target is the JSON answer `{"answer", "citations", "abstain"}` built from the gold record. Loss is on the answer only (`completion_only_loss=True`). |
| Number of SFT examples | TODO (printed by the notebook; at most `max_train_examples` = 2000) |
| Leakage check passed (paste the output line) | TODO (`python -m harness.leakage_check data_sft.jsonl`) |
| Excluded data | No dev, smoke, secret-test, or other groups' (contrib) questions were used for training or tuning. |

## Settings (must match harness/config.yaml)
| Setting | Value |
| --- | --- |
| Epochs | 2 |
| LoRA r / alpha / dropout | 16 / 32 / 0.05 |
| Learning rate (SFT) | 2e-4, cosine schedule, 3% warm-up |
| Batch | 1 per device × 8 gradient accumulation = effective 8 |
| Max sequence length | 2048 |
| Precision | 4-bit NF4 base with double quantisation, fp16 compute, gradient checkpointing |
| Seed | 13 (first fixed seed) |

## Cost
| Item | Value |
| --- | --- |
| GPU (e.g. Colab T4 16 GB) | TODO |
| Training time (wall clock) | TODO (`sft_minutes` printed by the notebook) |
| GPU-hours | TODO (= minutes / 60 × number of GPUs) |

## Training curves
TODO: add `sft_loss.png` (saved by the notebook) to `report/` and link it here: `![SFT loss](report/sft_loss.png)`

## Results on the practice set (mean of 3 seeds)
Fill these in from `python -m harness.summarize --group G09 --split dev`. Don't type numbers by hand from memory.

| Version | Score | Accuracy | Citation F1 |
| --- | --- | --- | --- |
| M0+A0 | TODO | | |
| M0+A1 | TODO | | |

## Known failure cases
TODO: at least 3 examples where the trained model is wrong, with the error code (E1 to E8). Use `python scripts/error_triage.py --group G09 --split dev --config M0+A1` to find candidates, then check each one in the trace.

## Note for the analysis
The SFT prompts use the **M0 window** as MEMORY (that is how `build_sft_data` builds them), so the adapter never saw M2's fact-list format during training. If M2+A1 gains less than M0+A1 + M2+A0 would suggest (a negative interaction), this mismatch is a likely reason. Discuss it in the report.
