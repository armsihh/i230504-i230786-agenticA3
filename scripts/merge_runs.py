"""Merge run zips from several machines (Colab, uni PC, Areej) into results/ and traces/,
and show which runs exist.

    python scripts/merge_runs.py path/to/G09_armish_runs_1201-1830.zip path/to/other.zip ...
    python scripts/merge_runs.py --status            # only print the coverage table

Rules:
  * A file that does not exist yet is copied in.
  * An identical file is skipped.
  * A DIFFERENT file with the same name is never overwritten; it is reported as a conflict
    (that would mean the same run was done twice; keep one and note it).
  * Mock-backend runs are refused (they are never valid results).
"""
from __future__ import annotations

import argparse
import filecmp
import json
import re
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERSIONS = ["M0+A0", "M2+A0", "M0+A1", "M2+A1"]
SEEDS = [13, 42, 2026]
RUN = re.compile(r"^(G09\w*)_(M\d\+A\d)_(\w+)_s(\d+)\.json$")


def is_mock(manifest: Path) -> bool:
    try:
        return json.loads(manifest.read_text()).get("backend") == "mock"
    except Exception:
        return False


def merge(zips: list[str]) -> int:
    conflicts = 0
    for z in zips:
        print(f"\n== {z}")
        with tempfile.TemporaryDirectory() as tmp:
            with zipfile.ZipFile(z) as zf:
                zf.extractall(tmp)
            tmp = Path(tmp)
            mock_stems = {m.stem for m in tmp.rglob("*.json") if RUN.match(m.name) and is_mock(m)}
            added = same = 0
            for src in sorted(p for p in tmp.rglob("*") if p.is_file()):
                parts = src.relative_to(tmp).parts
                if "results" in parts:
                    sub = "results"
                elif "traces" in parts:
                    sub = "traces"
                else:
                    continue
                name = src.name
                if name == "accepted_smoke.json":
                    merge_accepted(src)
                    continue
                if any(name.startswith(s) for s in mock_stems) or name.startswith(("MOCK", "NBTEST")):
                    print("  refused (mock run):", name)
                    continue
                dst = ROOT / sub / name
                if not dst.exists():
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src, dst)
                    added += 1
                elif filecmp.cmp(src, dst, shallow=False):
                    same += 1
                else:
                    conflicts += 1
                    print(f"  CONFLICT (not overwritten): {sub}/{name}")
            print(f"  added {added}, identical {same}")
    return conflicts


def merge_accepted(src: Path) -> None:
    """accepted_smoke.json holds one score per '<config>|<backend>' key: merge the keys."""
    dst = ROOT / "results" / "accepted_smoke.json"
    cur = json.loads(dst.read_text()) if dst.exists() else {}
    new = json.loads(src.read_text())
    for k, v in new.items():
        if k not in cur:
            cur[k] = v
            print(f"  accepted_smoke: added {k} = {v}")
        elif cur[k] != v and not k.endswith("|mock"):
            print(f"  accepted_smoke: {k} differs ({cur[k]} here vs {v} in zip); kept {cur[k]}")
    dst.write_text(json.dumps(cur, indent=2))


def status() -> None:
    have = {}
    for m in (ROOT / "results").glob("G09*.json"):
        r = RUN.match(m.name)
        if r:
            have[(r.group(1), r.group(2), r.group(3), int(r.group(4)))] = "mock" if is_mock(m) else "ok"
    traces = {p.name for p in (ROOT / "traces").glob("G09*.jsonl")}
    for split in ("test", "dev"):
        print(f"\n{split:>5} | " + " | ".join(f"s{s:<4}" for s in SEEDS))
        print("-" * 32)
        for v in VERSIONS:
            cells = []
            for s in SEEDS:
                st = have.get(("G09", v, split, s))
                tr = any(t.startswith(f"G09_{v}_{split}_s{s}_") for t in traces)
                cells.append(" ✗   " if not st else ("MOCK " if st == "mock" else (" ✓   " if tr else " ✓(no trace)")))
            print(f"{v:>5} | " + " | ".join(cells))
    exp = [s for s in SEEDS if ("G09X1", "M2+A0", "dev", s) in have]
    print(f"\nmemory experiment G09X1 (dev): seeds {exp or 'none'}")
    acc = ROOT / "results" / "accepted_smoke.json"
    print("accepted smoke scores:", json.loads(acc.read_text()) if acc.exists() else "none")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("zips", nargs="*")
    p.add_argument("--status", action="store_true")
    a = p.parse_args(argv)
    if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
        sys.stdout.reconfigure(encoding="utf-8")
    conflicts = merge(a.zips) if a.zips else 0
    status()
    if conflicts:
        print(f"\n{conflicts} conflict(s): the same file name with different content. Nothing was overwritten.")
        sys.exit(1)


if __name__ == "__main__":
    main()
