# G09 work plan and split (final stretch, deadline 30 Nov 11:59 PM)

Repo (private): https://github.com/armsihh/i230504-i230786-agenticA3. Clone it and work from the repo root. `harness/` must stay **unchanged**; CI checks this.
Both of us must understand **all** of the code for the viva, not just our own half.

## Status
| Item | Status |
|---|---|
| Step 1: `contrib/G09.jsonl`, `review/G09.csv` | Done and submitted |
| Step 2: M2 fact memory (`agent/memory/m2_facts.py`) and `MEMORY.md` | Code done and tested with the mock model. The final answers in the MEMORY.md examples still need pasting from real (hf) traces |
| Step 4: citation checker (`agent/cite_check.py`, repair then drop) | Done |
| Step 4: automatic test: CI workflow, `results/accepted_smoke.json` (mock score 53.67), `scripts/pre-push` set to G09/M2 | Done. The real-model reference score is still needed (notebook section 5) |
| `DEVIATIONS.md` | "None so far" |
| GPU runner: `notebooks/run_eval_colab.ipynb` | Ready |
| Step 3: A1 adapter and `MODEL_CARD.md` | **Areej: start now** |
| Step 5: runs (dev and secret test, 3 seeds each) | Waiting on GPU time |
| Step 4: dashboard (`scripts/dashboard.py` writes `report/dashboard_<split>.html`) | Built and tested on mock data. Run it on the real results, then screenshot it |
| Step 4: `ERRORS.csv` (60 rows) | Helper built: `scripts/error_triage.py` lists failed turns with a suggested E-code and evidence. Labelling happens after the runs |
| `MODEL_CARD.md` | Pre-filled with the fixed settings. **Areej fills the TODOs** |
| Step 6: `report/section.tex` | Memory, citation monitor and monitoring method written. Training method, results, analysis and limitations are TODO (compile on Overleaf, since there's no LaTeX installed locally) |

## Split
| | Armish | Areej |
|---|---|---|
| Built | M2 memory, MEMORY.md, citation checker, smoke gate and CI, run notebook | **A1 training** (Step 3) and **MODEL_CARD.md** |
| GPU runs (own Colab) | `M0+A0`, `M2+A0` on dev and the secret test, 3 seeds each, plus the memory experiment `G09X1` (top-1 fact only) | `M0+A1`, `M2+A1` on dev and the secret test, 3 seeds each |
| Step 4 | Real-model smoke score; final `trace_export` after merging; run `scripts/dashboard.py` and screenshot it | Optional: also view traces in Arize Phoenix (`pip install arize-phoenix opentelemetry-sdk opentelemetry-exporter-otlp`, `phoenix serve`, set `OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:6006`) |
| ERRORS.csv | 30 labelled mistakes from the A0 runs | 30 labelled mistakes from the A1 runs |
| Report (`report/`, from `harness/paper/section_template.tex`) | Memory method, citation checker and monitoring; memory experiment; cost table | Training method, the 2x2 results tables (`summarize --latex`), 2 example traces (one success, one failure), limitations |
| Final | Merge results, `trace_export`, checklist | Submit on Classroom (as leader) |

## Areej: what to do now (Step 3, A1)
1. **Get repo access.** Armish adds you as a collaborator (Settings > Collaborators). Then make a GitHub *fine-grained token* with read access to this repo, because Colab needs it to clone a private repo.
2. **Open `notebooks/finetune_qlora.ipynb` in Colab** (T4 GPU). In the first cell set:
   - `REPO_URL = "https://<YOUR_TOKEN>@github.com/armsihh/i230504-i230786-agenticA3.git"`
   - `GROUP = "G09"`
   - `TRAIN_TYPE = "A1"`

   Don't commit the token anywhere.
3. **Run sections 1–4, then 6** (skip 5, which is DPO for A2 groups only).
   - Section 2 prints the leakage-check line. Paste it into MODEL_CARD.md.
   - Training is about 1851 examples × 2 epochs, roughly 1–2 hours.
   - Save `sft_loss.png` and the training time.
4. **Save the adapter** to Drive as `MyDrive/qanoonarena/G09_A1` (the last cell does this), and/or push it to Hugging Face (private). Put the link in `MODEL_CARD.md`.
5. **Fill in the TODOs in `MODEL_CARD.md`** (already at the repo root with the fixed settings pre-filled): link, leakage line, number of examples, GPU, time, loss plot, results, and at least 3 failure cases with their E-codes (find candidates with `scripts/error_triage.py --config M0+A1`).
6. **Then run your versions** with `notebooks/run_eval_colab.ipynb`: set `MEMBER = "areej"` and `ADAPTER_PATH` to the adapter folder. Run dev first, then the secret test while the window is open.
   - Efficiency is measured against the baseline. If Armish's `results/G09_M0+A0_*_s*.json` files are ready, copy them into your `results/` before running, so your run manifests compute efficiency correctly. `harness.summarize` recomputes everything from the CSVs anyway.

## Armish: what to do now
1. **Add Areej and the TA as collaborators.** Set the repo Actions variables: Settings > Secrets and variables > Actions > Variables: `QA_GROUP=G09`, `QA_MEMORY=M2`.
2. **Commit and push** the M2, citation checker and notebook work, so Areej's M2+A1 runs use it.
3. **Run `notebooks/run_eval_colab.ipynb`** with `MEMBER = "armish"`: sections 1, 2 (dev), 3 (secret test), 4 (experiment), 5 (smoke reference). Commit `results/accepted_smoke.json` afterwards.
4. **Install the pre-push hook locally:** `cp scripts/pre-push .git/hooks/pre-push`. Note that it runs the real model, so it's slow on CPU. Use `QA_BACKEND=mock git push` on this laptop.

## Priority if GPU time runs short
1. **Secret test**, all 4 versions × 3 seeds. The competition marks and leaderboard depend on it.
2. **Dev**, all 4 versions, as many seeds as fit.
3. The memory experiment, 1 seed if needed.

Anything we can't finish goes into `DEVIATIONS.md` and the report's limitations, stated honestly. **Never edit results by hand, and never train on dev, test or other groups' questions.**

## After the runs (both)
```bash
python -m harness.summarize --group G09 --split dev
python -m harness.summarize --group G09 --split test
python -m harness.summarize --group G09 --split dev --latex > report/table_2x2.tex
python -m harness.trace_export --group G09 --split dev
python -m harness.trace_export --group G09 --split test     # -> submission/G09_traces_test.jsonl.gz
python scripts/dashboard.py --group G09 --split dev           # -> report/dashboard_dev.html (screenshot -> report/dashboard_dev.png)
python scripts/error_triage.py --group G09 --split dev        # -> outputs/error_candidates_dev.csv (label 60 into ERRORS.csv)
```
Merge every machine's zip **before** running `trace_export` and `summarize`: `python scripts/merge_runs.py zip1.zip zip2.zip ...` copies new files, never overwrites, refuses mock runs, and prints a coverage table (`--status` prints the table only).

## Final checklist (from the README)
- [x] `contrib/G09.jsonl` passes the checker; `review/G09.csv` complete
- [x] `agent/` contains the memory and the citation checker
- [ ] `MEMORY.md` (final answers pasted), `MODEL_CARD.md`, `ERRORS.csv`, `DEVIATIONS.md`
- [ ] Adapter link in `MODEL_CARD.md`
- [ ] `results/`: 4 versions × 3 seeds on dev and on the secret test, unchanged
- [ ] `submission/G09_traces*.jsonl.gz` passes `harness.trace_export`
- [ ] Dashboard screenshot and report PDF with its LaTeX source in `report/`
