"""Runtime citation monitor (Step 4, item 2) - group G09 policy: REPAIR then DROP.

The agent calls check() in the cite_check node, after generation and before memory_write.
`allowed_ids` holds every document id the bot saw this turn (retrieved + memory).

Policy:
  1. Repair: normalise the model's citation strings to corpus ids when the intent is clear
     ("PPC 379", "ppc-379", "[PPC-379#2]", "Section 379 PPC" -> "PPC-379"). A repaired id is
     kept only if it was among the documents the bot saw.
  2. Drop: any citation that was not seen this turn (or does not exist in the corpus) is
     removed from the answer. This raises citation precision and keeps every shown source
     grounded in the documents the bot was actually given.
  3. We do NOT block the answer or force an abstain when citations are dropped: forcing
     "I am not sure" would turn many correct answers into E7 errors. Instead the turn is
     flagged (`no_grounded_citation`) so it shows up in traces and the dashboard.

Every decision is returned in `flags` and written to the cite_check span of the trace.
"""
from __future__ import annotations

import re
from dataclasses import replace

ACT_CODES = ("PPC", "CPC", "CA", "LA", "SRA", "TPA", "AA", "SHC")
_RAW = re.compile(r"^\[?\s*(" + "|".join(ACT_CODES) + r")\s*[-_ ]?\s*(\d+[A-Za-z]{0,2})\s*\]?$", re.I)
_SEC_ACT = re.compile(r"^(?:section|sec\.?|s\.)\s*(\d+[A-Za-z]{0,2})\s*(?:of\s+(?:the\s+)?)?(" + "|".join(ACT_CODES) + r")\b", re.I)


def normalise(cite: str) -> str:
    c = str(cite).strip().strip("[]").split("#")[0].strip()
    m = _RAW.match(c)
    if m:
        return f"{m.group(1).upper()}-{m.group(2).upper()}"
    m = _SEC_ACT.match(c)
    if m:
        return f"{m.group(2).upper()}-{m.group(1).upper()}"
    return c


def check(answer, allowed_ids: set[str], corpus) -> tuple[object, dict]:
    allowed_base = {a.split("@")[0].split("#")[0] for a in allowed_ids}
    kept, repaired, dropped = [], [], []
    for raw in answer.citations:
        c = normalise(raw)
        if c != raw:
            repaired.append({"from": raw, "to": c})
        if (c in allowed_ids or c.split("@")[0] in allowed_base) and c not in kept:
            kept.append(c)
        else:
            dropped.append({"cite": raw, "reason": "not in corpus" if corpus is not None and not corpus.exists(c.split("@")[0]) else "not seen this turn"})

    ungrounded = [d["cite"] for d in dropped]
    action = "dropped" if dropped else ("repaired" if repaired else "none")
    flags = {
        "ungrounded": ungrounded,
        "n_ungrounded": len(ungrounded),
        "action": action,
        "policy": "repair+drop",
        "repaired": repaired,
        "dropped": dropped,
        "kept": kept,
        "no_grounded_citation": bool(not kept and not answer.abstain),
    }
    if kept != list(answer.citations):
        answer = replace(answer, citations=kept)
    return answer, flags
