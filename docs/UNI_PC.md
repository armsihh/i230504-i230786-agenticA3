# Running on a uni PC with an NVIDIA GPU (Windows)

The same runs as the Colab notebook, via `scripts/run_local.py`. An RTX 4080 is roughly 3× faster than Colab's T4.
**Rule: never run the same run on two machines.** Decide the split first (see the bottom of this file).

## 1. Check the GPU (in PowerShell or cmd)
```
nvidia-smi
```
It must show the GPU name. Note the **"CUDA Version"** in the top-right corner.

## 2. Get the code (no admin rights needed)
```
cd %USERPROFILE%\Desktop
git clone https://<YOUR_GITHUB_TOKEN>@github.com/armsihh/i230504-i230786-agenticA3.git g09
cd g09
git remote set-url origin https://github.com/armsihh/i230504-i230786-agenticA3.git
```
The last line removes the token from this shared PC's git config.

## 3. Python environment with the CUDA build of torch
Use Python 3.10–3.12 if available (`py -0` lists the installed versions).
```
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install --upgrade pip
.venv\Scripts\python -m pip install torch --index-url https://download.pytorch.org/whl/cu124
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m pip install bitsandbytes
```
- Use `cu124` if `nvidia-smi` shows CUDA Version **12.4 or higher**, and `cu121` if it's 12.1–12.3.
- The plain `pip install torch` on Windows is **CPU-only**, which is why torch is installed first from the CUDA index.
- We always call `.venv\Scripts\python` directly, so `activate` (which PowerShell sometimes blocks) isn't needed.

## 4. Put the secret test file in the repo folder
Download `secret_test_questions.jsonl` from Drive (`qanoonarena/`) into the `g09` folder. It is gitignored, so it can't be committed by accident.

## 5. Check, then a quick 2-conversation test
```
.venv\Scripts\python scripts\run_local.py check --member armish --secret secret_test_questions.jsonl
.venv\Scripts\python scripts\run_local.py quick --member armish
```
`check` must say `GPU: NVIDIA GeForce RTX 4080 ...` and `checks passed`. `quick` prints the speed and time estimates. The first time, it downloads the model (8 GB).

## 6. Runs (each command skips anything already finished; safe to Ctrl+C and restart)
```
.venv\Scripts\python scripts\run_local.py dev   --member armish --seeds 13
.venv\Scripts\python scripts\run_local.py exp   --member armish --seeds 13
.venv\Scripts\python scripts\run_local.py smoke --member armish
.venv\Scripts\python scripts\run_local.py dev   --member armish --seeds 42,2026
.venv\Scripts\python scripts\run_local.py test  --member armish --secret secret_test_questions.jsonl --seeds 42 --versions M0+A0
```
- If you Ctrl+C in the middle of a run, only that one run is lost. It restarts from zero the next time and its half-written trace is cleaned up automatically.
- Areej's versions: `--member areej --adapter path\to\adapter_folder`.

## 6b. MEMORY.md evidence (about 1 minute, any time the GPU is free)
```
.venv\Scripts\python scripts\memory_examples.py
```
This writes `outputs\memory_examples\M2_examples.md` plus its trace. Upload those along with the zip.

## 7. Hand back
```
.venv\Scripts\python scripts\run_local.py zip --member armish
```
It prints the zip path (in `outputs\`). Upload that zip to Drive or send it to Armish. **Don't edit any results file.**
When you're done on the shared PC, delete the `g09` folder; the model cache is in `%USERPROFILE%\.cache\huggingface` (8 GB).

## Current split (update as runs finish)
| Machine | Runs |
|---|---|
| Colab (Armish) | secret test: M0+A0 s13 ✅, M2+A0 s13 |
| Uni PC (Armish) | dev s13 (M0+A0, M2+A0), experiment s13, smoke, then dev s42/s2026, then extra secret-test seeds (pick ones Colab is NOT doing) |
| Areej (Colab) | M0+A1, M2+A1: secret test s13 first, then dev s13 |
