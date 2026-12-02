"""Run the three MEMORY.md example conversations with the real model (Step 2 evidence).

    python scripts/memory_examples.py                 # hf backend (GPU), M2, seed 13
    python scripts/memory_examples.py --memory M0     # the same conversations without memory, for contrast

Writes outputs/memory_examples/<memory>_examples.md (memory write/read per turn + the bot's
final answer, copied from the trace) and the trace itself next to it. These traces are kept
OUT of traces/ so they never mix with the evaluation runs. Paste the "Final answer" lines into
MEMORY.md; do not edit them.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from agent import build_agent  # noqa: E402
from harness.tracing import Tracer  # noqa: E402

EXAMPLES = {
    "Example 1: memory working normally (section named only in turn 1)": [
        "I am preparing a case note on section 72 of the Transfer of Property Act, 1882.",
        "Please keep your answer short.",
        "This is for a moot court preparation.",
        "Has this section been amended? Which law made the most recent change, and in which year?",
    ],
    "Example 2: the user corrects earlier facts": [
        "Someone took my mobile phone from my shop on 3 March 2025.",
        "I know who did it. It was my neighbour.",
        "Sorry, it was 5 March 2025, not 3 March. And it was my cousin, not my neighbour.",
        "Please keep your answer short.",
        "Based on what I told you, when did it happen, who did it, and which section of the Pakistan Penal Code applies?",
    ],
    "Example 3: a correction that has no typed fact (bailment)": [
        "I agreed to keep my cousin's sewing machine safely while she moved house. I initially thought she would pay me for storing it.",
        "Let me correct that: we agreed I would not receive any payment. I spent money on protective packing to keep the machine safe.",
        "It's been really hot in Islamabad today.",
        "With my correction in mind, who has to repay the packing expense under the Contract Act?",
    ],
}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--memory", default="M2")
    p.add_argument("--backend", default=None, help="default hf; 'mock' only to test this script")
    p.add_argument("--adapter-path", default=None)
    a = p.parse_args(argv)
    out_dir = ROOT / "outputs" / "memory_examples"
    out_dir.mkdir(parents=True, exist_ok=True)
    run_id = f"memory_examples_{a.memory}_{time.strftime('%Y%m%d-%H%M%S')}"
    tracer = Tracer(run_id, str(out_dir))
    bot = build_agent(a.memory, a.backend, a.adapter_path, seed=13, tracer=tracer)
    lines = [f"# MEMORY.md examples: {a.memory}, backend {bot.backend.name}, seed 13", f"Trace: `outputs/memory_examples/{run_id}.jsonl`", ""]
    for title, turns in EXAMPLES.items():
        sid = title.split(":")[0].replace(" ", "")
        bot.reset(sid)
        lines += [f"## {title}", ""]
        for i, user in enumerate(turns, 1):
            ans, info = bot.respond(sid, i, user, run_id=run_id, memory=a.memory)
            written = bot.memory.facts.get(sid, []) if hasattr(bot.memory, "facts") else []
            lines.append(f"**Turn {i}. User:** {user}")
            lines.append(f"- citations: {ans.citations} | abstain: {ans.abstain} | tokens in/out: {info['tokens_in']}/{info['tokens_out']} | memory tokens: {info['mem_tokens']}")
            if i == len(turns):
                lines.append(f"- **Final answer:** {ans.answer}")
            lines.append("")
        if written:
            lines.append("Memory table at the end (active = read back; inactive = superseded):")
            lines.append("```")
            for f in written:
                lines.append(f"{'active  ' if f['active'] else 'inactive'} turn {f['turn']}  {f['type']:<10} {f['value'][:90]}")
            lines.append("```")
        lines.append("")
    tracer.close()
    # copy the memory_read text of each final turn out of the trace
    spans = [json.loads(l) for l in open(out_dir / f"{run_id}.jsonl", encoding="utf-8")]
    turns = {s["span_id"]: s["attributes"] for s in spans if s["name"] == "turn"}
    reads = {}
    for s in spans:
        if s["name"] == "memory_read" and s.get("parent_id") in turns:
            t = turns[s["parent_id"]]
            reads[(t["session_id"], int(t["turn"]))] = s["attributes"].get("text", "")
    lines.append("## Memory read at each final turn (from the trace)")
    for title, turns_ in EXAMPLES.items():
        sid = title.split(":")[0].replace(" ", "")
        lines += [f"**{title}**", "```", reads.get((sid, len(turns_)), "(empty)"), "```", ""]
    out = out_dir / f"{a.memory}_examples.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
