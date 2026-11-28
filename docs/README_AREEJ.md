# G09 (QanoonArena A3): where things stand

> **Update 29 Nov:** the current plan, split and next steps are in `docs/WORKPLAN.md`. This file is the Step 1 history.

For: Areej (group leader). From: Armish. Read this first. It covers what's done, where every file is, and what you need to do next.

## Our group
- **G09:** Areej Fahim (i230504, leader, submits everything) and Armish Tauqir (i230786).
- **Assigned types:** **M2 Fact memory** (a table of key case facts, updated when the user corrects one) and **A1 QLoRA fine-tuning (SFT)**. We build 4 versions: M0+A0 (baseline), M2+A0, M0+A1 and M2+A1.
- **Key dates:**
  - Secret test questions are posted **28 Nov** and stay open for 48 hours.
  - Final submission is **30 Nov, 11:59 PM**.
  - Viva after that: each of us is questioned separately on the *whole* code.
- The full assignment is `../QanoonArena_Assignment3_AI-4016.pdf`. The starter kit README is `../QanoonArena-Starter/qanoonarena-starter/README.md`.

## Folder layout
```
A3/
├── QanoonArena_Assignment3_AI-4016.pdf
├── QanoonArena-Starter/qanoonarena-starter/   <- the working starter kit (the commands run here)
│   ├── .venv/                                 Python 3.13 environment, all requirements installed
│   ├── contrib/G09.jsonl                      our Step 1 submission (validated)
│   ├── review/G17.jsonl, G17_findings.md, G09.csv   peer review inputs
│   └── scripts/corpus_lookup.py               our helper for browsing the law documents
└── i230504-i230786/                           <- our future git repo (copies of our files)
    ├── README_AREEJ.md                        this file
    ├── STEP1_CONTEXT.md                       full Step 1 rules and format (paste into Claude if needed)
    ├── contrib/   G09.jsonl, G09_draft.json, G09_candidates.md, G09_T2_judgments.md
    ├── review/    G17.jsonl, G17_findings.md, G09.csv
    └── scripts/   corpus_lookup.py
```

## Setup (already done on Armish's laptop)
There's no NVIDIA GPU locally, so the real model runs and the training happen on **Google Colab** (`notebooks/finetune_qlora.ipynb`). To set it up on your own machine:
```powershell
cd QanoonArena-Starter\qanoonarena-starter
py -3.13 -m venv .venv; .venv\Scripts\activate
pip install -r requirements.txt
python -m harness.evaluate --group G09 --memory M0 --adapter A0 --split smoke --backend mock
```
This test run uses a fake model and scored **31.58**, so the pipeline runs. Never submit results from the fake (mock) model.

---

## Step 1, part A: test questions (DONE, submitted)
- **File:** `contrib/G09.jsonl`. The checker prints `OK: 10 sessions in contrib/G09.jsonl are valid.`
- **Contents:**

| Session | Source | Notes |
|---|---|---|
| T1-01 | PPC-204 | Destroying a document a court ordered produced. Keyword `204` |
| T1-02 | PPC-330 | How diyat is divided among heirs. Keyword `330` |
| T2-01 | SHC-117956, Azeem v. State | Compromise accepted, convictions set aside |
| T2-02 | SHC-138279, Natiq Ali Lashari v. Rashid Khan | Appeal dismissed. The documents' tag says "set aside", but that comes from the appellant's prayer; the court dismissed the appeal |
| T3-01 | PPC-289 | Negligence with a dog. The fact is in turn 1, the question in turn 5 |
| T3-02 | PPC-185 | Fake bidding at a customs auction. Fact in turn 1, question in turn 5 |
| T4-01 | PPC-308 | Substituted by Act I of 2005. Keyword `2005\|05` |
| T4-02 | PPC-388 | Law Reforms Ordinance 1972. Keyword `1972` |
| T5-01 | Arms Act s.40 | Doesn't exist; the Arms Act in the documents stops at s.33 |
| T5-02 | Benazir Bhutto v. Federation (PLD 1988 SC 416) | No Supreme Court cases in the documents. We searched, and no judgment cites it |

We wrote the questions ourselves. The instructor checks for AI-generated questions, and if about 20% or more are generated the whole step gets zero.

## Step 1, part B: peer review of G17 (TO DO, 3 marks)
We were assigned **G17's** file. All the checking is done. **You write the verdicts and submit.**

1. Open `review/G17_findings.md`. It has a table for each session with what was verified against the documents and the points to judge.
2. Fill in `review/G09.csv`. The rows are already there; add `decision` (accept, fix or reject) and a one-line, specific reason **in your own words**.
3. Submit it on Classroom as **`G09_review.csv`**. The instructions say `G07_review.csv`, but G07 is the example group.

**Summary of the findings:**
- **Validator:** G17's file passes, so the format, citations and word-for-word quotes are all fine.
- **Answers:** all 10 answers match the law text or judgment. No clear reason to reject any.
- **Clean:** T1-01 (CA-59), T1-02 (TPA-55), T2-02 (SHC-108913), T3-02 (CA-158, a strong memory test that includes a correction), T5-01 (no patent law or fees in the documents) and T5-02 (the case can't be identified).
- **Possible "fix":**
  - **T3-01 (CA-169):** the final turn itself says "sell what I found before it loses its value" and names the Contract Act. That nearly answers it without turn 1, so it's a weak memory test.
  - **T4-01 (PPC-510) and T4-02 (CPC-95):** the training data already has the same amendment question with the same answer (TRN-T4-0622, TRN-T4-0323). Also, the keywords `18` and `14` are so loose they match almost any answer.
  - **T2-01 (SHC-100015):** all 3 keywords (`set aside`, `remand`, `three months`) are required, so a correct answer saying "sent back" would be marked wrong.

How the scoring treats keywords: an answer is correct only if it contains *every* keyword as exact text, ignoring case. Alternatives are separated with `|`.

---

## Helper script (`scripts/corpus_lookup.py`, run from the starter kit folder)
```
python scripts/corpus_lookup.py show PPC-379 [--full]     # full text of a section or judgment
python scripts/corpus_lookup.py search "phrase" --act CA   # search the documents
python scripts/corpus_lookup.py amended --act TPA          # sections with amendment notes
python scripts/corpus_lookup.py judgments --outcome dismissed
python scripts/corpus_lookup.py used PPC-379               # is this document used in the kit's questions?
python scripts/corpus_lookup.py pack draft.json out.jsonl  # pretty JSON -> JSONL
python -m harness.validate_sessions <file>.jsonl --contrib
```

## What's next (due 30 Nov)
1. **Step 2, M2 memory (13 marks):** implement `agent/memory/m2_facts.py`, the fact table. It's read before answering and written after, must handle the user correcting a fact, and must be switchable to M0. Then write `MEMORY.md` with our rules and 3 example conversations, one of them a correction.
2. **Step 3, A1 training (12 marks):**
   1. Build the training data: `python -m harness.build_sft_data --out data_sft.jsonl`, then check it with `python -m harness.leakage_check data_sft.jsonl`.
   2. Train with QLoRA on Colab.
   3. Upload the adapter and write `MODEL_CARD.md`.
3. **Step 4, monitoring (20 marks):**
   - Traces of every run, with Langfuse or Phoenix.
   - The citation checker in `agent/cite_check.py`.
   - The automatic test (smoke gate plus GitHub Actions).
   - A dashboard comparing the 4 versions.
   - `ERRORS.csv` with 60 labelled mistakes.
4. **Step 5, experiments (20 marks):** `bash scripts/run_all.sh G09 M2 A1 ./adapters/a1` runs 4 versions × 3 seeds on dev. Add one memory experiment and the costs. Then the secret test on 28–29 Nov.
5. **Step 6, report (15 marks):** the 3-page LaTeX template, ending with one line per member on what they did.
6. **Repo:** make `i230504-i230786` a GitHub repo, holding the starter kit plus our work, and give the TA access. Don't change anything in `harness/`, and never edit results by hand.
