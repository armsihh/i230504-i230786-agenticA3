# Running A1 on Kaggle (free: about 30 GPU hours a week)

Two notebooks, run one after the other, each with **Save Version > Save & Run All (Commit)**, so they run on Kaggle's servers even with the laptop closed (up to 12 h per run).

| Notebook | What it does | Time (T4) | Output |
|---|---|---|---|
| `notebooks/kaggle_finetune.ipynb` | QLoRA SFT (A1), same settings and fixes as `finetune_qlora.ipynb`, checkpoints every 40 steps | about 3.5–4 h | `G09_A1/` (adapter), `sft_loss.png`, `train_info.json` |
| `notebooks/kaggle_eval.ipynb` | M0+A1 and M2+A1 at the same time (one per GPU): secret test, then dev; MEMORY.md examples; summary; trace check | about 3.5–4 h with 2 GPUs | `G09_kaggle_runs.zip`, `memory_examples/`, `summary_dev.txt`, `table_2x2.tex` |

## 0. One-time setup
1. Sign in at kaggle.com. Under **Settings > Phone verification**, verify a phone number. Without it there is no GPU and no internet in notebooks.
2. **Upload the secret test as a private dataset.**
   - **Datasets > New Dataset**, then upload `secret_test_questions.jsonl`.
   - Title it `g09-secret` and keep it **Private**. It is course material, so never make it public.
3. **GitHub token as a Kaggle secret.** This is done per notebook, in step 1.3 below. Use the same read-only fine-grained token as on Colab.

## 1. Fine-tune
1. **Create > New Notebook**, then **File > Import Notebook**, and upload `notebooks/kaggle_finetune.ipynb`. Name the notebook `g09-finetune`.
2. In the right panel, **Settings**:
   - **Accelerator: GPU T4 x2**
   - **Internet: On**
3. **Add-ons > Secrets > Add a new secret:**
   - Label: `GITHUB_TOKEN`
   - Value: the token
   - Make sure its checkbox is ticked for this notebook.
4. Optional, but it catches setup mistakes in 2 minutes: run the first 4 code cells by hand. You should see:
   - the git log line,
   - `transformers 4.x`,
   - `GPU: Tesla T4`.

   Then **Run > Stop session**.
5. **Save Version > Save & Run All (Commit) > Save.** Follow it under **Your Work > g09-finetune > Versions**; the log updates live.
6. When it finishes, the **Output** tab has `G09_A1/`, `G09_A1_adapter.zip`, `sft_loss.png` and `train_info.json`. That file holds the training minutes, GPU-hours and losses for MODEL_CARD.md.

If the run is cut off, open the notebook again, use **Add Input > Your Work > g09-finetune** and pick the cut-off version, then commit again. It resumes from the last checkpoint.

## 2. A1 runs
1. New notebook, then **File > Import Notebook**, and upload `notebooks/kaggle_eval.ipynb`. Name it `g09-a1-runs`.
2. Settings:
   - **GPU T4 x2**
   - **Internet On**
   - Secret `GITHUB_TOKEN` ticked
3. **Add Input:**
   - **Your Work > g09-finetune**: its output contains `G09_A1/`.
   - **Your Datasets > g09-secret**.
4. **Save Version > Save & Run All (Commit).**
   - The log prints progress every 10 minutes for each GPU.
   - Each run prints `>>> ... started` and `<<< ... finished`.
5. When it's done, go to **Output** and download `G09_kaggle_runs.zip` and the `memory_examples/` folder. Then merge on the laptop:
   ```
   python scripts/merge_runs.py path\to\G09_kaggle_runs.zip
   ```

Seed 13 is the default. For more seeds later, set `SEEDS = "42,2026"` in the first code cell and commit again. Finished runs are skipped.

## Using an adapter trained somewhere else (for example on Colab)
Use only **one** adapter for all A1 runs. If the Colab adapter finishes first:
- zip its `G09_A1` folder,
- upload it as a private dataset,
- add that dataset as the input in step 2.3 instead of the fine-tune notebook.

The notebook finds any folder named `G09_A1` that has an `adapter_config.json`.
