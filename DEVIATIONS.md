# DEVIATIONS.md: Group G09

No value in `harness/config.yaml` and no file in `harness/` was changed.

Notes for reproducibility (not changes to the fixed controls):

| Date | What | Why | Affects |
| --- | --- | --- | --- |
| 2026-11-29 | `requirements.txt` pins `transformers<5` | the fixed `harness/backends.py` uses the 4.x chat-template API | all runs |
| 2026-11-29 | Training prompts longer than 2048 tokens have their DOCUMENTS block shortened | otherwise truncation removes the answer | A1 training only |
| 2026-11-29 | The memory experiment sets `QA_M2_HINT=0` or `QA_M2_MAX_FACTS=2`; results are under groups G09nohint and G09top2 | Step 5 memory experiment | those runs only |
