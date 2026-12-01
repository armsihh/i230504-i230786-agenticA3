"""Run G09's versions on a local NVIDIA GPU (Windows or Linux): the same steps as
notebooks/run_eval_colab.ipynb, without Colab.

    python scripts/run_local.py check   --member armish --secret path/to/secret_test_questions.jsonl
    python scripts/run_local.py quick   --member armish
    python scripts/run_local.py test    --member armish --secret path/to/secret_test_questions.jsonl
    python scripts/run_local.py dev     --member armish
    python scripts/run_local.py exp     --member armish           # memory experiment (Armish only)
    python scripts/run_local.py smoke   --member armish
    python scripts/run_local.py zip     --member armish           # results + traces -> one zip to hand back
    python scripts/run_local.py all     --member armish --secret ... # check, quick, test, dev, exp, smoke, zip

Options: --seeds 13            only these fixed seeds (comma list; default 13,42,2026)
         --versions M2+A0      only these of the member's versions (comma list)

Areej adds:  --adapter path/to/adapter_folder   (or a Hugging Face id)

Safe to stop and restart at any time: finished runs are skipped, and a run that was cut off
(trace written but no results file) is cleaned up and started again.
`--backend mock` exists only to test this script; mock results are never valid.
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GROUP = "G09"
SEEDS = [13, 42, 2026]
CONFIGS = {"armish": [("M0", "A0"), ("M2", "A0")], "areej": [("M0", "A1"), ("M2", "A1")]}
EXP_GROUP, EXP_ENV = "G09X1", {"QA_M2_MAX_FACTS": "1"}


def run(args: list[str], env_extra: dict | None = None, every: int = 25) -> None:
    """Run a command in the repo root and stream its output (progress thinned to every N sessions)."""
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", **(env_extra or {})}
    print("$", " ".join(args), flush=True)
    p = subprocess.Popen(args, cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         text=True, encoding="utf-8", errors="replace", bufsize=1)
    import re
    for line in p.stdout:
        m = re.search(r"session (\d+)/(\d+)", line)
        if m and int(m.group(1)) % every and m.group(1) not in ("1", m.group(2)):
            continue
        print(line.rstrip(), flush=True)
    if p.wait() != 0:
        sys.exit(f"\nFAILED (exit {p.returncode}): {' '.join(args)}")


def stem(group, mem, ad, split, seed):
    return f"{group}_{mem}+{ad}_{split}_s{seed}"


def evaluate(a, mem, ad, split, seed, extra=(), group=GROUP, env=None):
    s = stem(group, mem, ad, split, seed)
    if (ROOT / "results" / f"{s}.json").exists():
        print("skip (already done):", s)
        return
    for f in glob.glob(str(ROOT / "traces" / f"{s}_*.jsonl")):
        os.remove(f)
        print("removed partial trace:", Path(f).name)
    cmd = [sys.executable, "-m", "harness.evaluate", "--group", group, "--memory", mem, "--adapter", ad,
           "--split", split, "--seed", str(seed), *extra]
    if ad != "A0":
        cmd += ["--adapter-path", a.adapter]
    if a.backend:
        cmd += ["--backend", a.backend]
    print(f"\n>>> {s}   started {time.strftime('%H:%M:%S')}", flush=True)
    t0 = time.time()
    run(cmd, env)
    print(f"<<< {s} finished in {(time.time() - t0) / 60:.1f} min", flush=True)


def step_check(a):
    print("python", sys.version.split()[0], "| repo", ROOT)
    run([sys.executable, "-c",
         "import torch, transformers, sys; "
         "print('torch', torch.__version__, '| transformers', transformers.__version__); "
         "print('GPU:', torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'NONE'); "
         "sys.exit(0 if transformers.__version__.startswith('4.') else 3)"])
    if a.backend != "mock":
        import torch
        if not torch.cuda.is_available():
            sys.exit("No CUDA GPU visible to torch. Install the CUDA build of torch (see docs/UNI_PC.md) or use another machine.")
        try:
            import bitsandbytes  # noqa: F401
        except ImportError:
            sys.exit("bitsandbytes is missing (needed for 4-bit loading): pip install bitsandbytes")
    if a.secret:
        if not Path(a.secret).exists():
            sys.exit(f"secret test file not found: {a.secret}")
        n = sum(len(json.loads(l)["turns"]) for l in open(a.secret, encoding="utf-8") if l.strip())
        print("secret test turns:", n)
    if a.member == "areej" and not a.adapter:
        sys.exit("Areej's versions need --adapter <adapter folder or HF id>")
    print("checks passed")


def step_quick(a):
    mem, ad = CONFIGS[a.member][1]
    s = stem(GROUP, mem, ad, "dev", 13)
    def clean():
        for f in glob.glob(str(ROOT / "results" / f"{s}.*")) + glob.glob(str(ROOT / "traces" / f"{s}_*.jsonl")):
            os.remove(f)
    clean()
    cmd = [sys.executable, "-m", "harness.evaluate", "--group", GROUP, "--memory", mem, "--adapter", ad,
           "--split", "dev", "--seed", "13", "--limit", "2"]
    if ad != "A0":
        cmd += ["--adapter-path", a.adapter]
    if a.backend:
        cmd += ["--backend", a.backend]
    run(cmd)
    man = json.loads((ROOT / "results" / f"{s}.json").read_text())
    n = sum(1 for _ in open(ROOT / "results" / f"{s}.pred.jsonl", encoding="utf-8"))
    sec = man["wall_clock_s"] / max(1, n)
    print(f"\nspeed: {sec:.1f} s/turn  ->  one secret-test run ~ {sec * 931 / 60:.0f} min, one dev run ~ {sec * 241 / 60:.0f} min")
    clean()
    print("quick check OK (its files were removed)")


def configs(a):
    chosen = CONFIGS[a.member]
    if a.versions:
        want = {v.strip().upper() for v in a.versions.split(",")}
        chosen = [c for c in chosen if "+".join(c) in want]
    return chosen


def step_test(a):
    if not a.secret:
        sys.exit("pass --secret path/to/secret_test_questions.jsonl")
    secret = str(Path(a.secret).resolve())
    for seed in a.seeds:                    # seed 13 for every version first
        for mem, ad in configs(a):
            evaluate(a, mem, ad, "test", seed, ["--questions", secret])


def step_dev(a):
    for seed in a.seeds:
        for mem, ad in configs(a):
            evaluate(a, mem, ad, "dev", seed)


def step_exp(a):
    if a.member != "armish":
        print("memory experiment is run by Armish only")
        return
    for seed in a.seeds:
        evaluate(a, "M2", "A0", "dev", seed, group=EXP_GROUP, env=EXP_ENV)


def step_smoke(a):
    mem, ad = CONFIGS[a.member][1]
    cmd = [sys.executable, "-m", "harness.smoke", "--group", GROUP, "--memory", mem, "--adapter", ad, "--accept"]
    if ad != "A0":
        cmd += ["--adapter-path", a.adapter]
    if a.backend:
        cmd += ["--backend", a.backend]
    run(cmd)


def step_zip(a):
    out = ROOT / "outputs" / f"G09_{a.member}_runs_{time.strftime('%m%d-%H%M')}"
    out.mkdir(parents=True, exist_ok=True)
    for d in ("results", "traces"):
        shutil.copytree(ROOT / d, out / d, dirs_exist_ok=True)
    z = shutil.make_archive(str(out), "zip", out)
    shutil.rmtree(out)
    done = sorted(Path(f).stem for f in glob.glob(str(ROOT / "results" / "G09*.json")))
    print("finished runs:", done)
    print("zip to hand back:", z)


STEPS = {"check": step_check, "quick": step_quick, "test": step_test, "dev": step_dev,
         "exp": step_exp, "smoke": step_smoke, "zip": step_zip}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("step", choices=[*STEPS, "all"])
    p.add_argument("--member", required=True, choices=list(CONFIGS))
    p.add_argument("--secret", default=None, help="path to secret_test_questions.jsonl")
    p.add_argument("--adapter", default=None, help="Areej: adapter folder or Hugging Face id")
    p.add_argument("--backend", default=None, help="leave empty (= hf). 'mock' only to test this script")
    p.add_argument("--seeds", default="13,42,2026", help="comma list, e.g. 13 (default: all three fixed seeds)")
    p.add_argument("--versions", default=None, help="comma list, e.g. M2+A0 (default: both of this member's versions)")
    a = p.parse_args(argv)
    a.seeds = [int(x) for x in a.seeds.split(",")]
    bad = [x for x in a.seeds if x not in SEEDS]
    if bad:
        sys.exit(f"seeds must be among the fixed seeds {SEEDS}, got {bad}")
    os.chdir(ROOT)
    order = ["check", "quick", "test", "dev", "exp", "smoke", "zip"] if a.step == "all" else [a.step]
    for s in order:
        print(f"\n================ {s} ================", flush=True)
        STEPS[s](a)


if __name__ == "__main__":
    main()
