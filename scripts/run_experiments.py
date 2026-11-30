"""Step 5: run every version with the 3 fixed seeds. Safe to restart after a disconnect.

    python scripts/run_experiments.py dev                     # 4 versions x 3 seeds
    python scripts/run_experiments.py test --questions secret_test_questions.jsonl
    python scripts/run_experiments.py ablation                # memory experiment, on dev
    python scripts/run_experiments.py dev --backup /content/drive/MyDrive/qanoonarena

A run whose results already exist (from the real model) is skipped. Nothing in
results/ is ever edited; the harness writes every file.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GROUP, MEMORY, TRAINED = "G09", "M2", "A1"
SEEDS = (13, 42, 2026)
VERSIONS = [("M0", "A0"), (MEMORY, "A0"), ("M0", TRAINED), (MEMORY, TRAINED)]   # baseline first
# memory experiment: one change at a time, compared with the default M2+A1 dev runs
ABLATIONS = {"G09nohint": {"QA_M2_HINT": "0"}, "G09top2": {"QA_M2_MAX_FACTS": "2"}}


def done(group, config, split, seed, backend):
    fp = ROOT / "results" / f"{group}_{config}_{split}_s{seed}.json"
    return fp.exists() and json.loads(fp.read_text())["backend"] == backend


def drop_partial_traces():
    """A run stopped half-way leaves a trace file with no results manifest; remove it."""
    finished = {json.loads(p.read_text())["run_id"]
                for p in (ROOT / "results").glob("*.json") if p.name != "accepted_smoke.json"}
    for trace in (ROOT / "traces").glob("G09*.jsonl"):
        if trace.stem not in finished:
            trace.unlink()


def backup(target):
    if target:
        for name in ("results", "traces"):
            if (ROOT / name).exists():
                shutil.copytree(ROOT / name, Path(target) / name, dirs_exist_ok=True)


def evaluate(group, memory, adapter, split, seed, a, extra_env=None):
    if done(group, f"{memory}+{adapter}", split, seed, a.backend):
        print(f"skip {group} {memory}+{adapter} {split} seed {seed} (already done)")
        return
    cmd = [sys.executable, "-m", "harness.evaluate", "--group", group, "--memory", memory,
           "--adapter", adapter, "--split", split, "--seed", str(seed), "--backend", a.backend]
    if adapter != "A0":
        cmd += ["--adapter-path", a.adapter_path]
    if a.questions:
        cmd += ["--questions", a.questions]
    if a.limit:
        cmd += ["--limit", str(a.limit)]
    subprocess.run(cmd, cwd=ROOT, check=True, env={**os.environ, **(extra_env or {})})
    backup(a.backup)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("what", choices=["dev", "test", "ablation"])
    p.add_argument("--questions")
    p.add_argument("--adapter-path", default="adapters/a1")
    p.add_argument("--backend", default="hf")
    p.add_argument("--seeds", type=int, nargs="+", default=list(SEEDS))
    p.add_argument("--backup", help="folder (e.g. on Google Drive) to copy results and traces to")
    p.add_argument("--limit", type=int, default=0)
    a = p.parse_args()
    if a.what == "test" and not a.questions:
        p.error("test needs --questions")
    drop_partial_traces()
    # seed by seed, so that one complete set of four versions exists as early as possible
    for seed in a.seeds:
        if a.what == "ablation":
            for group, env in ABLATIONS.items():
                evaluate(group, MEMORY, TRAINED, "dev", seed, a, env)
        else:
            for memory, adapter in VERSIONS:
                evaluate(GROUP, memory, adapter, a.what, seed, a)
    if a.what != "ablation":
        # the secret test has no reference answers, so there may be nothing to summarise
        subprocess.run([sys.executable, "-m", "harness.summarize", "--group", GROUP, "--split", a.what],
                       cwd=ROOT, check=False)
        subprocess.run([sys.executable, "-m", "harness.trace_export", "--group", GROUP, "--split", a.what],
                       cwd=ROOT, check=True)


if __name__ == "__main__":
    main()
