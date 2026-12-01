# DEVIATIONS.md: Group G09

Changes from the fixed rules in `harness/config.yaml` or the harness code.

| Date | What we changed | Why | Which results it affects |
| --- | --- | --- | --- |
| 2026-11-30 | Pinned `transformers>=4.51,<5` in `requirements.txt` (the kit only said `>=4.51`) | transformers 5 changed `apply_chat_template(return_tensors="pt")` to return a dict, so the fixed `harness/backends.py` crashed (`AttributeError: shape`). Model, config, prompt and harness code are unchanged | None: this is an environment version only; every run uses transformers 4.x |

Notes (not deviations): the memory-size experiment uses the env var `QA_M2_MAX_FACTS=1`, read inside our own `agent/memory/m2_facts.py`, and is saved under group id `G09X1` so it never mixes with the main results.
