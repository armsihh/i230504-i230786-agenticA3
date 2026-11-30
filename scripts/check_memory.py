"""Checks for M2 and the citation monitor, plus a retrieval comparison. No model needed.

    python scripts/check_memory.py             # unit checks
    python scripts/check_memory.py --recall    # does M2 help the retriever find the gold document?
    python scripts/check_memory.py --examples  # print the memory trace of our 3 MEMORY.md examples
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agent import cite_check  # noqa: E402
from agent.graph import LegalAgent  # noqa: E402
from agent.memory import get_memory  # noqa: E402
from harness.answer import Answer  # noqa: E402
from harness.backends import MockBackend  # noqa: E402
from harness.common import Corpus, approx_tokens, load_config, read_jsonl  # noqa: E402

EXAMPLES = {
    "1: normal use": [
        "I need help with a matter about theft in a dwelling house. It happened on 4 May 2025.",
        "The other person involved is my tenant.",
        "I still have some messages from that time on my phone.",
        "Based on what I told you at the start, which section of the Pakistan Penal Code, 1860 applies to my matter?",
    ],
    "2: the user corrects a fact": [
        "I am checking section 73 of the Contract Act, 1872. The contract was broken on 3 March 2025.",
        "Sorry, I meant section 74, and it was 5 March 2025, not 3 March 2025.",
        "Please keep your answer short.",
        "What does the section I am checking say?",
    ],
    "3: a case where it fails": [
        "My shop was broken into on 3 June 2025.",
        "The break-in was on 7 June 2025.",
        "When did it happen?",
    ],
}


def run(memory, turns):
    """Feed turns to a memory and return (reads, writes) per turn."""
    memory.reset("s")
    out = []
    for i, msg in enumerate(turns, 1):
        read = memory.read("s", msg, 768, approx_tokens)
        written = memory.write("s", i, msg, Answer("BOT GUESS", ["PPC-1"]), {"hits": ["DOCUMENT TEXT"]})
        out.append((read, written))
    return out


def active(memory, ftype=None):
    return [f["value"] for f in memory.facts["s"] if f["status"] == "active" and ftype in (None, f["type"])]


def unit_checks():
    m = get_memory("M2")
    run(m, EXAMPLES["2: the user corrects a fact"])
    assert active(m, "date") == ["2025-03-05"], active(m, "date")
    assert active(m, "section") == ["section 74 of the Contract Act, 1872"], active(m, "section")
    old = [f["value"] for f in m.facts["s"] if f["status"] == "superseded"]
    assert "2025-03-03" in old and any("73" in v for v in old), old
    text = m.read("s", "when did it happen?", 768, approx_tokens).text
    assert "2025-03-03" not in text and "2025-03-05" in text, text
    assert not any("73" in v or "3 March" in v for v in active(m)), active(m)
    assert "BOT GUESS" not in str(m.facts) and "DOCUMENT TEXT" not in str(m.facts)
    assert not any("short" in v.lower() for v in active(m)), "chat instructions must not be stored"

    run(m, EXAMPLES["1: normal use"])
    assert active(m, "matter") == ["theft in a dwelling house"], active(m, "matter")
    r = m.read("s", "which section applies?", 768, approx_tokens)
    assert "theft in a dwelling house" in r.retrieval_hint
    small = m.read("s", "which section applies?", 30, approx_tokens)
    assert approx_tokens(small.text) <= 30, "budget respected"
    m.reset("s")
    assert m.read("s", "anything", 768, approx_tokens).text == "", "reset clears the conversation"

    corpus = Corpus()
    a, f = cite_check.check(Answer("x", ["PPC-379", "PPC-9999"]), {"PPC-379"}, corpus)
    assert a.citations == ["PPC-379"] and f["action"] == "dropped"
    a, f = cite_check.check(Answer("x", ["PPC-302"]), {"PPC-379"}, corpus)
    assert a.abstain and not a.citations and f["action"] == "blocked"
    a, f = cite_check.check(Answer("x", ["PPC-379"]), {"PPC-379"}, corpus)
    assert f["action"] == "none" and not a.abstain
    print("OK: memory and citation checks passed.")


def recall(split):
    """Share of memory-dependent turns where the gold document reaches the retrieved top 5."""
    cfg, corpus = load_config(), Corpus()
    sessions = read_jsonl(Path(__file__).resolve().parent.parent / "harness" / "data" / f"{split}.jsonl")
    for code in ("M0", "M2"):
        agent = LegalAgent(get_memory(code), MockBackend(), cfg, corpus)
        hit, total = {}, {}
        for s in sessions:
            agent.reset(s["session_id"])
            for i, t in enumerate(s["turns"], 1):
                _, info = agent.respond(s["session_id"], i, t["user"])
                g = t.get("gold")
                if g and g.get("memory_dependent"):
                    k = s["type"]
                    total[k] = total.get(k, 0) + 1
                    got = {d.split("@")[0] for d in info["retrieved"]}
                    hit[k] = hit.get(k, 0) + any(c in got for c in g["citations"])
        print(code, split, {k: f"{hit[k]}/{total[k]}" for k in sorted(total)})


def examples():
    for name, turns in EXAMPLES.items():
        print(f"\n### Example {name}")
        m = get_memory("M2")
        for i, ((read, written), msg) in enumerate(zip(run(m, turns), turns), 1):
            print(f"\nTurn {i} user: {msg}")
            print("  memory_read :", read.text.replace("\n", " | ") or "(empty)")
            if read.retrieval_hint:
                print("  hint        :", read.retrieval_hint)
            for w in written:
                print(f"  memory_write: {w['op']} {w['type']} = {w['value']}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--recall", action="store_true")
    p.add_argument("--examples", action="store_true")
    p.add_argument("--split", default="dev")
    a = p.parse_args()
    if a.recall:
        recall(a.split)
    elif a.examples:
        examples()
    else:
        unit_checks()
