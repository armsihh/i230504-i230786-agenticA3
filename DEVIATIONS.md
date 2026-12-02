# DEVIATIONS.md: Group G09

Changes from the fixed rules in `harness/config.yaml` or the harness code.

| Date | What we changed | Why | Which results it affects |
| --- | --- | --- | --- |
| 2026-11-30 | Pinned `transformers>=4.51,<5` in `requirements.txt` (the kit only said `>=4.51`) | transformers 5 changed `apply_chat_template(return_tensors="pt")` to return a dict, so the fixed `harness/backends.py` crashed (`AttributeError: shape`). Model, config, prompt and harness code are unchanged | None: this is an environment version only; every run uses transformers 4.x |
| 2026-12-02 | `notebooks/finetune_qlora.ipynb`: (a) 240 of the 1851 SFT examples were longer than `max_seq_len` 2048, so the retrieved-document text in their prompt was shortened (10% at a time) until each example fit in 2040 tokens; the instruction, memory block and target answer were never cut. (b) Trainable LoRA weights that loaded as bfloat16 are cast to float32 before training | (a) Otherwise TRL truncates from the end and cuts off the answer, the only part the loss is computed on. (b) The T4 has no bfloat16 support; with `fp16=True` training stopped with a gradient-unscaling error. Training settings (epochs, LR, LoRA r/alpha/dropout, max length, data) are otherwise unchanged | A1 adapter only (M0+A1, M2+A1) |
| 2026-12-02 | Runs use seed 13 only, not all three fixed seeds | GPU time: one secret-test run takes about 2.5 h on a Colab T4 and free Colab usage limits ran out | All results: no seed variance; the confidence intervals from `harness.summarize` come from bootstrapping turns within one seed |

Notes (not deviations): the memory-size experiment uses the env var `QA_M2_MAX_FACTS=1`, read inside our own `agent/memory/m2_facts.py`, and is saved under group id `G09X1` so it never mixes with the main results.
