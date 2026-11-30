# G09: what is left to run and submit (deadline 30 Nov, 11:59 PM)

## 1. Push the code
The Colab notebook clones this repository. Keep the repository **private**: the law documents must not be shared.
Give the TA access.

## 2. Run the notebook
Open `notebooks/G09_run_all.ipynb` in Google Colab, choose a T4 GPU and run the cells in order.
- Private repo: add a Colab secret `GH_TOKEN` (key icon) with read access, and enable it for the notebook.
- Secret test: if you have `secret_test_questions.jsonl`, set `RUN_SECRET_TEST = True` and run section 4
  right after training. Its 48-hour window opened on 28 Nov.
- The practice runs are long (about 2,900 model answers, then more for the memory experiment). Free Colab may
  disconnect or run out of GPU time; run all cells again and finished runs are skipped.
- Take a screenshot of Phoenix (link printed in section 2).

## 3. After it finishes
1. Unzip `G09_outputs.zip` into the repository (results/, submission/, report/, ERRORS.csv, ...).
2. `ERRORS.csv` labels are **suggestions** made by rules. Open every row, check it, correct the code and write
   your own note. Then run `python scripts/make_outputs.py` again so the report table matches.
3. Open `dashboard.html` and save a screenshot as `report/dashboard.png`.
4. Share the adapter folder, put the link in `MODEL_CARD.md` and `report/section.tex`, add 3 failure cases.
5. Fill the remaining TODOs in `report/section.tex` (analysis, one success and one failure trace, contributions).
   Compile on Overleaf (upload the `report/` folder). Limit: 3 pages.
6. Commit `results/`, the report PDF and the documents. Never edit anything in `results/`.
7. Submit on Classroom: repository link, `results/` folder, trace export from `submission/`, report PDF.

## Before the viva (each of you)
Read `agent/memory/m2_facts.py`, `agent/cite_check.py`, `agent/graph.py` and `scripts/`.
Check the memory scoring weights against the Lecture 10 formula; ours are 0.4 / 0.2 / 0.4.
