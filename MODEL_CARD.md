# MODEL_CARD.md: Group G09, training type A1 (QLoRA SFT)

> Settings are from `harness/config.yaml`; data numbers are copied from the training notebook's output; results from `harness.summarize`. Items still marked [TO BE ADDED] need files from the Kaggle fine-tune output (`train_info.json`, `sft_loss.png`) or the adapter link.

## Adapter
| Item | Value |
| --- | --- |
| Download link (Hugging Face or Google Drive) | [TO BE ADDED] (upload `G09_A1_adapter.zip`, 126 MB, and paste the share link) |
| Base model | Qwen/Qwen3-4B-Instruct-2507 (from harness/config.yaml) |
| Method | QLoRA SFT (4-bit NF4 base, LoRA adapter on q/k/v/o/gate/up/down projections). The adapter used for all A1 runs was trained with `notebooks/kaggle_finetune.ipynb` (same data, settings and fixes as `notebooks/finetune_qlora.ipynb`) |
| Adapter hash (from the run manifest `adapter_hash`) | `f927c9279f21` (same in all six A1 dev manifests) |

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
| Checkpoints | saved every 40 steps so a cut-off run can resume (no effect on the training itself). The Colab run stopped at step 80 when the free GPU time ran out; it was not resumed. The final adapter comes from one uninterrupted run on Kaggle, from step 0 |

## Cost
| Item | Value |
| --- | --- |
| GPU | Kaggle, NVIDIA Tesla T4 (16 GB) |
| Training time (wall clock) | [TO BE ADDED] (`train_minutes` in the Kaggle `train_info.json`; about 28 s per step was observed on Colab, so roughly 3.6 h for 464 steps) |
| GPU-hours | [TO BE ADDED] |

## Training curves
![SFT loss](report/sft_loss.png) [TO BE ADDED]

First logged values (training loss every 10 steps, from the run in progress): 1.250, 0.459, 0.314, 0.332, 0.226, 0.343, 0.215, 0.248, 0.214, 0.251, 0.202 (steps 10–110). The loss falls quickly because the target is a short JSON answer in a fixed format.

## Results on the practice set (dev, seeds 13, 42 and 2026)
From `python -m harness.summarize --group G09 --split dev` (95% CI).

| Version | Score | Accuracy | Citation F1 | Abstain F1 | Memory recall | Tokens/turn |
| --- | --- | --- | --- | --- | --- | --- |
| M0+A0 | 61.48 [54.32, 68.60] | 0.64 | 0.52 | 0.60 | 0.31 | 1696 |
| M0+A1 | 60.54 [55.25, 65.76] | 0.53 | 0.50 | 1.00 | 0.12 | 1616 |
| M2+A0 | 90.19 [85.02, 94.21] | 0.85 | 0.92 | 0.97 | 0.82 | 1405 |
| M2+A1 | 84.04 [78.55, 89.55] | 0.77 | 0.82 | 1.00 | 0.72 | 1375 |

Training effect -3.42 points (95% CI [-7.44, +0.95]); interaction with M2 -5.25 ([-13.08, +2.38]). Both intervals include zero.

Accuracy by question type (mean over seeds, from `scripts/dashboard.py`):

| Version | T1 | T2 | T3 | T4 | T5 |
| --- | --- | --- | --- | --- | --- |
| M0+A0 | 0.92 | 0.73 | 0.27 | 0.35 | 0.95 |
| M0+A1 | 0.90 | 0.52 | 0.13 | 0.12 | 1.00 |
| M2+A0 | 0.92 | 0.73 | 0.95 | 0.70 | 0.95 |
| M2+A1 | 0.90 | 0.52 | 0.95 | 0.48 | 1.00 |

What the adapter learned: it stopped abstaining on answerable turns (abstain F1 1.00; M0+A0 abstained on 60% of T3/T4 turns, M0+A1 on none) and it always refuses T5 (laws outside the corpus). What it got worse at: T2 and T4, because it copies the short answer templates of the training targets (see below). Its answers are shorter (54 vs 86 output tokens per turn) and it writes more citations that were not in the prompt; the citation checker removed 258 such ids from M0+A1 and 106 from M2+A1 over the three seeds (8 from M2+A0).

## Known failure cases
From `python scripts/error_triage.py --group G09 --split dev --config M0+A1` (and `--config M2+A1`), seed 13, each checked against the answer and the retrieved documents.

The training targets are the training split's gold answers, which are short templates: "Yes. The most recent amendment note for section N of ... reads: ..." (307 of 1851 examples), "The court considered CPC-11." (105 + more with several ids), "The court's decision: dismissed.". The adapter learned the templates more than the reading.

| Turn | Version | Code | What happened |
| --- | --- | --- | --- |
| DEV-T4-0061 (turn 4) | M2+A1 | E2 | Memory read `PPC-17` and retrieval put PPC-17 first. The answer: "The most recent amendment note for section 13 of the Transfer of Property Act, 1882 reads: Subs. by the Federal Adaptation of Laws Order, 1975 ...", no citation. M2+A0 answered this turn correctly (1960). In 6 of the 10 failed M2+A1 T4 turns the answer is about "section 13", whatever section was asked. |
| DEV-T2-0025 | M0+A1 and M2+A1 | E5 | The right judgment (SHC-140702) was retrieved and cited, but the answer is "The court considered PPC-324." The expected keyword is 149; A0 named section 149 PPC (and 367(5) CrPC). The template invites one id, and the model picked one it did not read. |
| DEV-T2-0036 | M0+A1 and M2+A1 | E5 | Right judgment retrieved; the answer is "The court's decision: acquitted." The gold decision is "set aside" (the lower courts' judgments were set aside after a compromise); A0 described this correctly. |
| DEV-T3-0045 (turn 4) | M0+A1 | E3 | Without memory the section was lost, and M0+A0 abstained. M0+A1 does not abstain; it answers "Section 361 of the Pakistan Penal Code, 1860 (Kidnapping or abducting a woman or a girl) applies." (gold PPC-145). It gives the same section 361 answer for 7 different T3 matters. |
| DEV-T1-0002 | M0+A1 and M2+A1 | E5 | TPA-63 was retrieved (2nd), but the answer cites the neighbouring TPA-70. |

## Note for the analysis
The SFT prompts use the **M0 window** as MEMORY (that is how `build_sft_data` builds them), so the adapter never saw M2's fact-list format during training. The results suggest this is not the main cause of the negative interaction: M2+A1 keeps T3 accuracy at 0.95, so the adapter does use the fact lines. The interaction comes from overlap instead: A1's one gain (no wrong abstentions) is something M2 had already fixed, so with memory only A1's T2 and T4 losses remain.
