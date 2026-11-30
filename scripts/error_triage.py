"""Step 4 helper: list failed turns with the evidence needed to label them E1-E8.

    python scripts/error_triage.py --group G09 --split dev                 # all configs, seed 13
    python scripts/error_triage.py --group G09 --split dev --config M2+A1  # one version

Writes outputs/error_candidates_<split>.csv (gitignored). Each row has a SUGGESTED code from
simple rules plus the evidence (gold citations, what was retrieved, what memory held, the answer).
The suggestion is only a starting point: read the evidence (and the trace if needed), decide the
code yourself, and copy your final 60 rows into ERRORS.csv
(columns: config,seed,session_id,turn,code,secondary_code,note).

Rules for the suggestion (first match wins):
  E8  the reply was not valid JSON (parse_ok = 0)
  E6  should abstain, but answered
  E7  abstained, but the turn was answerable
  E3  memory-dependent turn, and the gold document was neither retrieved nor in memory
  E1  the gold document was not retrieved (and not in memory)
  E2  T4 turn: right document found, but the amendment year in the answer is wrong
  E4  memory held a superseded / wrong value that the answer repeats (needs manual check: flagged as "E4?")
  E5  cited a document that is not a gold citation, or the answer is wrong despite the right document
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from harness.common import load_config, read_jsonl  # noqa: E402
from harness.evaluate import SPLIT_FILES  # noqa: E402


def memory_reads(traces_dir: Path, group: str, config: str, split: str, seed: int) -> dict:
    """(session_id, turn) -> memory text read at that turn (from the memory_read span)."""
    out = {}
    for fp in sorted(traces_dir.glob(f"{group}_{config}_{split}_s{seed}_*.jsonl")):
        spans = [json.loads(line) for line in open(fp, encoding="utf-8")]
        turns = {s["span_id"]: s["attributes"] for s in spans if s["name"] == "turn"}
        for s in spans:
            if s["name"] == "memory_read" and s.get("parent_id") in turns:
                t = turns[s["parent_id"]]
                out[(t.get("session_id"), int(t.get("turn", 0)))] = s["attributes"].get("text", "")
    return out


def suggest(row, gold, pred, mem_text, family, config=""):
    if row["parse_ok"] in ("0", "False", "false"):
        return "E8", "reply was not valid JSON"
    exp, did = row["abstain_expected"] in ("1", "True"), row["abstained"] in ("1", "True")
    if exp and not did:
        return "E6", "answered a question the documents cannot answer"
    if did and not exp:
        return "E7", "said 'not sure' on an answerable turn"
    gold_c = {c.split("@")[0] for c in gold.get("citations", [])}
    seen = {c.split("@")[0] for c in pred.get("allowed_ids", [])}
    if gold_c and not gold_c & seen:
        if gold.get("memory_dependent"):
            return "E3", f"memory-dependent; gold {sorted(gold_c)} not retrieved and not in memory"
        return "E1", f"gold {sorted(gold_c)} not among retrieved {pred.get('retrieved', [])[:5]}"
    ans = pred["answer"]["answer"]
    if family == "T4" and row["correct"] in ("0",):
        return "E2", f"right document seen; expected keywords {gold.get('answer_keywords')}"
    if mem_text and not config.startswith("M0") and gold.get("memory_dependent") and row["correct"] == "0":
        return "E4?", "memory was read but the answer is wrong: check whether memory held a wrong/old fact"
    cites = {c.split("@")[0] for c in pred["answer"].get("citations", [])}
    if cites - gold_c:
        return "E5", f"cited {sorted(cites - gold_c)} (gold {sorted(gold_c)})"
    return "E5", f"right document seen but answer wrong (keywords {gold.get('answer_keywords')})"


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--group", required=True)
    p.add_argument("--split", default="dev")
    p.add_argument("--seed", type=int, default=13)
    p.add_argument("--config", default=None, help="e.g. M2+A1 (default: every config found)")
    p.add_argument("--questions", default=None, help="question file with gold (default: the split's file)")
    a = p.parse_args(argv)
    cfg = load_config()
    rdir, tdir = ROOT / cfg["paths"]["results_dir"], ROOT / cfg["paths"]["traces_dir"]
    qfile = a.questions or ROOT / cfg["paths"]["data_dir"] / SPLIT_FILES[a.split]
    sessions = {s["session_id"]: s for s in read_jsonl(qfile)}

    out_rows = []
    for fp in sorted(rdir.glob(f"{a.group}_*_{a.split}_s{a.seed}.csv")):
        rows = list(csv.DictReader(open(fp, encoding="utf-8")))
        if not rows or (a.config and rows[0]["config"] != a.config):
            continue
        config = rows[0]["config"]
        preds = {(p["session_id"], int(p["turn"])): p for p in read_jsonl(fp.with_suffix(".pred.jsonl"))}
        mem = memory_reads(tdir, a.group, config, a.split, a.seed)
        for r in rows:
            failed = (r["correct"] == "0" or r["abstain_expected"] != r["abstained"]
                      or (r["cite_recall"] not in ("", None) and float(r["cite_recall"]) < 1)
                      or r["parse_ok"] in ("0", "False"))
            if not failed:
                continue
            key = (r["session_id"], int(r["turn"]))
            sess = sessions.get(r["session_id"], {})
            gold = (sess.get("turns", [{}] * key[1])[key[1] - 1] or {}).get("gold") or {}
            pred = preds.get(key, {"answer": {"answer": "", "citations": []}})
            code, why = suggest(r, gold, pred, mem.get(key, ""), r["family"], config)
            out_rows.append({
                "config": config, "seed": a.seed, "session_id": r["session_id"], "turn": r["turn"],
                "family": r["family"], "suggested_code": code, "why": why,
                "question": sess.get("turns", [{}] * key[1])[key[1] - 1].get("user", "")[:200],
                "gold_citations": " ".join(gold.get("citations", [])),
                "gold_keywords": " | ".join(gold.get("answer_keywords", [])),
                "retrieved": " ".join(pred.get("retrieved", [])[:5]),
                "cited": " ".join(pred["answer"].get("citations", [])),
                "abstained": r["abstained"],
                "answer": pred["answer"].get("answer", "")[:300].replace("\n", " "),
                "memory_read": mem.get(key, "")[:300].replace("\n", " | "),
            })
    out = ROOT / "outputs" / f"error_candidates_{a.split}.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    if not out_rows:
        print("No failed turns found (or no results for these settings).")
        return
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(out_rows[0]))
        w.writeheader()
        w.writerows(out_rows)
    from collections import Counter
    print(f"wrote {len(out_rows)} failed turns to {out}")
    for cfg_id in sorted({r['config'] for r in out_rows}):
        c = Counter(r["suggested_code"] for r in out_rows if r["config"] == cfg_id)
        print(f"  {cfg_id}: {dict(sorted(c.items()))}")


if __name__ == "__main__":
    main()
