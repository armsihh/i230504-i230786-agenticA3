"""Runtime citation monitor (Step 4, item 2).

The agent calls check() in the cite_check node, after generation and before memory_write.
`allowed_ids` holds every document id the bot saw this turn (retrieved + memory).

Our policy:
  * a cited id is UNGROUNDED if the bot did not see it this turn, or it does not exist;
  * ungrounded citations are DROPPED when at least one grounded citation remains;
  * if EVERY citation is ungrounded, the answer is BLOCKED: the bot says it is not sure,
    because nothing it saw supports the claim;
  * an answer with no citation at all, or one that already abstains, is only reported.
The flags are written to the cite_check span of every trace, so the dashboard can count
what the model tried to cite even after we removed it.
"""
from __future__ import annotations

from dataclasses import replace

BLOCKED_TEXT = "I am not sure. The documents I found do not support an answer to this question."


def check(answer, allowed_ids: set[str], corpus) -> tuple[object, dict]:
    allowed_base = {a.split("@")[0] for a in allowed_ids}

    def grounded(cite: str) -> bool:
        return corpus.exists(cite) and (cite in allowed_ids or cite.split("@")[0] in allowed_base)

    good = [c for c in answer.citations if grounded(c)]
    bad = [c for c in answer.citations if not grounded(c)]
    action = "none"
    if bad and good:
        answer, action = replace(answer, citations=good), "dropped"
    elif bad and not answer.abstain:
        answer, action = replace(answer, answer=BLOCKED_TEXT, citations=[], abstain=True), "blocked"
    elif bad:
        answer, action = replace(answer, citations=[]), "dropped"

    flags = {
        "ungrounded": bad,
        "n_ungrounded": len(bad),
        "action": action,
    }
    return answer, flags
