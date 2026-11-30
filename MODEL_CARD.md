# MODEL_CARD.md: Group G09, training type A1

## Adapter
| Item | Value |
| --- | --- |
| Download link (Hugging Face or Google Drive) | TODO after training |
| Base model | Qwen/Qwen3-4B-Instruct-2507 (from harness/config.yaml) |
| Method | QLoRA SFT |

## Training data
- Built with `python -m harness.build_sft_data --out data_sft.jsonl` from the train split (1851 examples).
- Leakage check on those 1851 examples: `OK: no overlap with evaluation questions.`
- `scripts/train_sft.py` shortens the DOCUMENTS block of any prompt that, with its answer, exceeds
  `max_seq_len` (2048 tokens), so that the answer is never cut off. MEMORY, QUESTION and the answer
  are not changed. The counts are in the table below.
- Training prompts use the M0 window as MEMORY (fixed by the harness), so the model never saw
  our M2 fact format during training.

## Settings
All from `harness/config.yaml`: 2 epochs, LoRA r=16, alpha=32, dropout 0.05, learning rate 2e-4,
max length 2048, seed 13. Batch 1 with 8 accumulation steps, cosine schedule, 4-bit NF4.

## Cost, training numbers and practice-set results
Filled by `python scripts/make_outputs.py`.

<!-- numbers:start -->
(not run yet)
<!-- numbers:end -->

## Training curve
![SFT training loss](sft_loss.png)

## Known failure cases
TODO: at least 3 wrong answers from the M0+A1 results, with their E-codes.
