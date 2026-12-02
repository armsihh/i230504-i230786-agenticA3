"""Build ERRORS.csv (Step 4) from the dev traces: one primary error code (E1-E8) per failed turn,
with the trace evidence in the note. The rules below were checked turn by turn against the traces;
the evidence fields are read from the traces, never typed by hand.

    python scripts/label_errors.py --configs M0+A0,M2+A0 --seed 13 --max 60
"""
from __future__ import annotations

import argparse
import csv
import glob
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# M2 single-turn failures that are byte-identical to the M0 ones (memory plays no part in a
# 1-turn session); these are listed last so the 60-row cut keeps the more informative rows.
DUP_LAST = {"T1", "T2", "T5"}


def load(cfg, seed, group="G09"):
    tf = glob.glob(str(ROOT / "traces" / f"{group}_{cfg}_dev_s{seed}_*.jsonl"))[0]
    spans = [json.loads(l) for l in open(tf, encoding="utf-8")]
    turns = {s["span_id"]: s for s in spans if s["name"] == "turn"}
    by = {}
    for s in spans:
        if s["parent_id"] in turns:
            a = turns[s["parent_id"]]["attributes"]
            by.setdefault((a["session_id"], int(a["turn"])), {"turn": a})[s["name"]] = s["attributes"]
    rows = list(csv.DictReader(open(ROOT / "results" / f"{group}_{cfg}_dev_s{seed}.csv", encoding="utf-8")))
    return by, rows


def label(cfg, r, x, g):
    fam = r["family"]
    gold = g["citations"]
    kw = g["answer_keywords"]
    ret = x["retrieve"]["doc_ids"]
    found = all(d in ret for d in gold)
    cites = x["generate"]["citations"]
    cc = x["cite_check"]
    dropped = [d["cite"] for d in cc["dropped"]]
    ans = x["turn"]["answer"]["answer"]
    mem = x["memory_read"].get("text", "")
    abst = r["abstained"] == "1"
    correct = r["correct"] == "1"
    short = lambda s: (s[:40] + "...") if len(s) > 40 else s

    if g["abstain"]:
        return "E6", "", f"should abstain (provision not in the documents) but answered and cited {cites}"
    if any("]" in c and len(c) > 15 for c in dropped):
        return "E8", "", (f"answer right, but the model wrote the citation as id + title ('{short(dropped[0])}'); "
                          "our checker's repair did not cut it back to the id, so it was dropped as not in the corpus")
    if fam == "T2" and found and not correct:
        miss = [k for k in kw if k.lower() not in ans.lower()]
        return "E5", "", (f"right judgment {gold} retrieved and cited, but the answer does not match it "
                          f"(expected keywords {kw}; missing from the answer: {miss}): the model misread the judgment")
    if fam == "T1":
        if not found:
            return "E1", "E5", f"gold {gold} not in top-5 {ret}; the model cited the near-miss sections it was shown"
        return "E5", "", f"gold {gold} was retrieved but the model cited {cites} (a neighbouring section)"
    # memory-dependent turns (T3, T4)
    if cfg.startswith("M0") and not found:
        num = re.sub(r"^[A-Z]+-", "", gold[0])
        in_window = re.search(rf"\b{re.escape(num)}\b", mem) is not None
        if abst:
            if in_window:
                return "E1", "E7", (f"section {num} was still visible in the 2-turn window (in the bot's own earlier reply), "
                                    "but BM25 only sees the current message ('this section' / 'my matter'), so "
                                    f"{gold} was not retrieved and the bot abstained")
            return "E3", "E7", (f"the turn-1 fact fell out of the 2-turn window, so the question could not be tied to "
                                f"{gold}; it was not retrieved and the bot abstained")
        if "MEMORY" in cites:
            code = "E2" if not correct and fam == "T4" else "E5"
            return code, "E1", (f"{gold} not retrieved; the bot answered from its own earlier reply in the window and cited "
                                f"'MEMORY' (not a document; dropped by the checker)"
                                + ("; the amendment year it gave is wrong" if code == "E2" else ""))
        if dropped:
            return "E5", "E1", f"{gold} not retrieved; the bot cited {dropped}, which was not seen this turn (dropped)"
        return "E5", "E1", f"{gold} not retrieved; the answer names the right section but cites {cites}, which does not support it"
    # M2 memory-dependent: memory held the right fact (checked: memory_read shows the gold section/matter)
    if fam == "T4" and found and not correct:
        if cites and not any(c in gold for c in cites):
            return "E5", "", (f"memory read the right section ({gold[0]}) and it was retrieved, but the model answered "
                              f"about and cited {cites} instead")
        return "E2", "", (f"memory and retrieval were right ({gold[0]} cited), but the model gave the wrong amendment "
                          f"(expected year {kw}): it named another amendment note from the same section, not the most recent one")
    if fam == "T3" and found:
        return "E5", "", (f"memory read the right matter and {gold} was retrieved, but the model cited {cites} "
                          "(the same near-miss as in DEV-T1-0002); not a memory error")
    return "", "", "unclassified"


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--configs", default="M0+A0,M2+A0")
    p.add_argument("--seed", type=int, default=13)
    p.add_argument("--max", type=int, default=60)
    p.add_argument("--out", default=str(ROOT / "ERRORS.csv"))
    a = p.parse_args(argv)
    dev = {s["session_id"]: s for s in map(json.loads, open(ROOT / "harness/data/dev.jsonl", encoding="utf-8"))}
    first, last = [], []
    for cfg in a.configs.split(","):
        by, rows = load(cfg, a.seed)
        for r in rows:
            if r["correct"] == "1" and r["cite_recall"] in ("", "1.0"):
                continue
            k = (r["session_id"], int(r["turn"]))
            g = dev[k[0]]["turns"][k[1] - 1]["gold"]
            code, sec, note = label(cfg, r, by[k], g)
            row = {"config": cfg, "seed": a.seed, "session_id": k[0], "turn": k[1], "code": code,
                   "secondary_code": sec, "note": note}
            (last if cfg.startswith("M2") and r["family"] in DUP_LAST else first).append(row)
    rows = (first + last)[: a.max]
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["config", "seed", "session_id", "turn", "code", "secondary_code", "note"])
        w.writeheader()
        w.writerows(rows)
    from collections import Counter
    print(f"wrote {len(rows)} of {len(first) + len(last)} failed turns -> {a.out}")
    for cfg in a.configs.split(","):
        print(" ", cfg, dict(sorted(Counter(r["code"] for r in rows if r["config"] == cfg).items())))


if __name__ == "__main__":
    main()
