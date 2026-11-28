"""Corpus lookup helper for writing Step 1 questions (G09). Read-only; does not touch harness/.

Run from the repo root:

    python scripts/corpus_lookup.py show PPC-379              # full text of a section or judgment
    python scripts/corpus_lookup.py search "criminal breach" --act PPC
    python scripts/corpus_lookup.py amended --act TPA          # sections that have amendment notes
    python scripts/corpus_lookup.py missing --act LA           # section numbers NOT in the corpus (T5 ideas)
    python scripts/corpus_lookup.py judgments --outcome dismissed
    python scripts/corpus_lookup.py used PPC-379               # is this doc already used in train/dev/smoke/examples?
    python scripts/corpus_lookup.py pack contrib/G09_draft.json contrib/G09.jsonl

`pack` turns a pretty-printed JSON list of sessions (easy to edit by hand) into one-line JSONL.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from harness.common import Corpus, norm_text, read_jsonl, write_jsonl  # noqa: E402

AMEND = re.compile(r"\[Amendment notes:(.*?)\]\s*$", re.S)
DATA_FILES = ["train.jsonl", "dev.jsonl", "smoke.jsonl", "example_sessions.jsonl"]


def sec_key(doc_id: str):
    sec = doc_id.split("-", 1)[1]
    m = re.match(r"(\d+)(.*)", sec)
    return (int(m.group(1)), m.group(2)) if m else (10**9, sec)


def statutes(corpus: Corpus, act: str | None):
    docs = [d for d in corpus.docs.values() if d.kind == "statute"]
    if act:
        docs = [d for d in docs if d.meta.get("act_short") == act.upper()]
    return sorted(docs, key=lambda d: (d.meta.get("act_short", ""), sec_key(d.doc_id)))


def cmd_show(c: Corpus, a):
    d = c.get(a.doc_id)
    if d is None:
        sys.exit(f"{a.doc_id} is not in the corpus")
    print(f"== {d.doc_id}  [{d.kind}]  {d.title}")
    for k, v in d.meta.items():
        if k not in ("source_url",):
            print(f"   {k}: {v}")
    print()
    text = d.text if a.full or len(d.text) < 4000 else d.text[:4000] + "\n... (use --full)"
    print(text)


def cmd_search(c: Corpus, a):
    q = norm_text(a.query)
    docs = statutes(c, a.act) if a.kind == "statute" else [
        d for d in c.docs.values() if a.kind in (None, d.kind) and (not a.act or d.meta.get("act_short") == a.act.upper())]
    n = 0
    for d in docs:
        t = norm_text(d.title + " " + d.text)
        i = t.find(q)
        if i < 0:
            continue
        snip = t[max(0, i - 80): i + 120]
        print(f"{d.doc_id:14} {d.title[:60]}\n    ...{snip}...")
        n += 1
        if n >= a.limit:
            break
    print(f"({n} shown)")


def cmd_amended(c: Corpus, a):
    for d in statutes(c, a.act):
        m = AMEND.search(d.text)
        if m:
            years = sorted(set(re.findall(r"\b(1[89]\d\d|20\d\d)\b", m.group(1))))
            print(f"{d.doc_id:12} {d.title[:45]:45} years={','.join(years)}")
            if a.notes:
                print(f"    {m.group(1).strip()[:300]}")


def cmd_missing(c: Corpus, a):
    docs = statutes(c, a.act)
    nums = sorted({sec_key(d.doc_id)[0] for d in docs if sec_key(d.doc_id)[0] < 10**9})
    if not nums:
        sys.exit("no sections for that act")
    gaps = [n for n in range(1, nums[-1] + 1) if n not in nums]
    print(f"{a.act.upper()}: {len(nums)} section numbers present, highest {nums[-1]}")
    print(f"numbers missing below the highest: {gaps[:200]}")
    print("(numbers above the highest are also absent; check the real Act too, so the question is fair)")


def cmd_judgments(c: Corpus, a):
    js = [d for d in c.docs.values() if d.kind == "judgment"]
    if a.outcome:
        js = [d for d in js if a.outcome.lower() in str(d.meta.get("outcome", "")).lower()]
    print(Counter(str(d.meta.get("outcome")) for d in js).most_common())
    for d in sorted(js, key=lambda d: d.doc_id)[: a.limit]:
        print(f"{d.doc_id:12} {d.meta.get('date')}  {d.meta.get('outcome',''):10} "
              f"{','.join(d.meta.get('cited_sections') or [])[:30]:30} {d.title[:70]}")


def used_index():
    idx: dict[str, list[str]] = {}
    for name in DATA_FILES:
        fp = ROOT / "harness" / "data" / name
        if not fp.exists():
            continue
        for s in read_jsonl(fp):
            for t in s.get("turns", []):
                g = t.get("gold") or {}
                for cid in g.get("citations", []) or []:
                    idx.setdefault(cid.split("@")[0], []).append(f"{name}:{s.get('session_id')}:{s.get('type')}")
    return idx


def cmd_used(c: Corpus, a):
    idx = used_index()
    for doc_id in a.doc_ids:
        hits = idx.get(doc_id, [])
        print(f"{doc_id}: used {len(hits)} time(s)" + ("" if not hits else "  e.g. " + ", ".join(hits[:6])))


def cmd_pack(c: Corpus, a):
    with open(a.src, encoding="utf-8") as f:
        sessions = json.load(f)
    write_jsonl(a.dst, sessions)
    print(f"wrote {len(sessions)} sessions to {a.dst}")
    idx = used_index()
    for s in sessions:
        for t in s.get("turns", []):
            for cid in ((t.get("gold") or {}).get("citations") or []):
                if cid in idx:
                    print(f"  note: {s['session_id']} cites {cid}, also used in {len(idx[cid])} kit question(s) "
                          f"- make sure your wording is your own")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("show"); s.add_argument("doc_id"); s.add_argument("--full", action="store_true")
    s = sub.add_parser("search"); s.add_argument("query"); s.add_argument("--act")
    s.add_argument("--kind", choices=["statute", "judgment"]); s.add_argument("--limit", type=int, default=25)
    s = sub.add_parser("amended"); s.add_argument("--act"); s.add_argument("--notes", action="store_true")
    s = sub.add_parser("missing"); s.add_argument("--act", required=True)
    s = sub.add_parser("judgments"); s.add_argument("--outcome"); s.add_argument("--limit", type=int, default=60)
    s = sub.add_parser("used"); s.add_argument("doc_ids", nargs="+")
    s = sub.add_parser("pack"); s.add_argument("src"); s.add_argument("dst")
    a = p.parse_args(argv)
    c = Corpus()
    {"show": cmd_show, "search": cmd_search, "amended": cmd_amended, "missing": cmd_missing,
     "judgments": cmd_judgments, "used": cmd_used, "pack": cmd_pack}[a.cmd](c, a)


if __name__ == "__main__":
    main()
