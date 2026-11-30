"""M2: structured fact memory (Step 2).

A small table of typed case facts per conversation. Facts are extracted from the USER's
messages with plain rules (no model call, so it costs no extra tokens and a re-run with
the same seed gives the same memory). Bot answers and retrieved documents are never stored.

    {"type": "section", "value": "section 17 of the Pakistan Penal Code, 1860",
     "turn": 1, "importance": 1.0, "score": 0.83, "status": "active"}

Read score (memory-scoring formula: relevance, recency, importance):
    score = 0.4 * relevance + 0.2 * recency + 0.4 * importance

A correction ("sorry, it was 5 March, not 3 March") marks the old fact "superseded".
Superseded facts stay in the table for the trace but are never read back.

Two environment variables exist only for the Step 5 memory experiment:
    QA_M2_MAX_FACTS  read at most this many facts (default 12)
    QA_M2_HINT       "0" stops memory from adding words to the retrieval query
"""
from __future__ import annotations

import os
import re

from .base import Memory, MemoryRead

# ---------------------------------------------------------------- schema
IMPORTANCE = {
    "section": 1.0, "matter": 1.0, "detail": 0.8, "act": 0.7,
    "date": 0.7, "party": 0.6, "amount": 0.6,
}
WEIGHTS = {"relevance": 0.4, "recency": 0.2, "importance": 0.4}
RECENCY_DECAY = 0.9          # per turn of age
SINGLE_VALUED = ("section", "act", "matter", "date", "amount")   # a correction replaces these
DEFAULT_MAX_FACTS = 12

ACTS = {
    "PPC": ("pakistan penal code", "penal code", "ppc"),
    "CPC": ("code of civil procedure", "civil procedure code", "cpc"),
    "CA": ("contract act",),
    "LA": ("limitation act",),
    "SRA": ("specific relief act",),
    "TPA": ("transfer of property act",),
    "AA": ("arms act",),
}
ACT_NAMES = {
    "PPC": "Pakistan Penal Code, 1860", "CPC": "Code of Civil Procedure, 1908",
    "CA": "Contract Act, 1872", "LA": "Limitation Act, 1908",
    "SRA": "Specific Relief Act, 1877", "TPA": "Transfer of Property Act, 1882",
    "AA": "Arms Act, 1878",
}
MONTHS = ("january", "february", "march", "april", "may", "june", "july",
          "august", "september", "october", "november", "december")
PARTIES = (
    "neighbour", "neighbor", "business partner", "partner", "landlord", "tenant", "employer", "employee",
    "brother", "sister", "cousin", "uncle", "aunt", "father", "mother", "husband", "wife", "son", "daughter",
    "friend", "relative", "seller", "buyer", "shopkeeper", "driver", "supplier", "customer", "bank",
    "agent", "principal", "surety", "creditor", "debtor", "contractor", "police",
)

# ---------------------------------------------------------------- patterns
_SECTION = re.compile(r"\b(?:section|sec\.|s\.)\s*(\d+[A-Za-z]{0,2})\b", re.I)
_MATTER = re.compile(r"\b(?:a|my|the)\s+(?:matter|case|dispute|issue)\s+(?:about|regarding|concerning)\s+"
                     r"(.+?)(?=\.\s+(?:it|this|the)\b|\.$|$)", re.I)
_DATE_DMY = re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(" + "|".join(MONTHS) + r")\b(?:,?\s+(\d{4}))?", re.I)
_DATE_NUM = re.compile(r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{4})\b")
_DATE_ISO = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
_AMOUNT = re.compile(r"\b(?:rs\.?|pkr|rupees)\s*([\d,]+)|\b([\d,]+)\s*(?:rupees|lakh|crore)\b", re.I)
_CORRECTION = re.compile(r"\b(sorry|correction|let me correct|to correct|i was wrong|i made a mistake|"
                         r"i meant|actually|rather than|instead of what i said|not .{1,40}? but)\b", re.I)
_NEGATED = re.compile(r"\b(?:not|rather than|instead of)\s+(?:on\s+|the\s+|section\s+)?([\w ]{1,30})", re.I)
_CORRECTION_PREFIX = re.compile(r"^(?:sorry|actually|correction|let me correct that|to correct that|"
                                r"i was wrong|i made a mistake)\b[\s,:;.\-]*", re.I)

# Sentences that are about the chat itself, not about the case: never stored.
_META = re.compile(
    r"\b(keep (?:your|the) answer|short answer|answer (?:short|briefly)|exact citation|for my file|"
    r"moot court|my supervisor|check its history|please|thank|can you|could you|would you|"
    r"i want to (?:understand|know|ask|distinguish)|i would like|i am trying to|help me|"
    r"talked to my family|let me know|use only|this is for)\b", re.I)
_QUESTION_START = re.compile(r"^(what|which|who|whom|when|where|why|how|is|are|was|were|can|could|does|do|did|"
                             r"has|have|will|would|should|may|based on|given|with my|looking back|for the)\b", re.I)

_STOP = set("a an and are as at be by for from has have i in is it its my of on or that the this to was we were "
            "what which who with does do did can will about under section based told start applies matter".split())


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in _STOP}


def _sentences(text: str) -> list[str]:
    # do not split after the abbreviations "Rs.", "s.", "sec.", "v.", "No.", "Mr.", "Mst."
    parts = re.split(r"(?<!\bRs\.)(?<!\bs\.)(?<!\bsec\.)(?<!\bv\.)(?<!\bNo\.)(?<!\bMr\.)(?<!\bMst\.)"
                     r"(?<=[.!?])\s+", text.strip())
    return [p.strip() for p in parts if p.strip()]


def _find_acts(text: str) -> list[str]:
    low = text.lower()
    return [code for code, names in ACTS.items() if any(re.search(rf"\b{n}\b", low) for n in names)]


def _find_dates(text: str) -> list[str]:
    """Dates normalised to YYYY-MM-DD (or MM-DD when the user gave no year)."""
    out = []
    for d, month, year in _DATE_DMY.findall(text):
        md = f"{MONTHS.index(month.lower()) + 1:02d}-{int(d):02d}"
        out.append(f"{year}-{md}" if year else md)
    out += [f"{y}-{int(m):02d}-{int(d):02d}" for d, m, y in _DATE_NUM.findall(text)]
    out += ["-".join(g) for g in _DATE_ISO.findall(text)]
    return out


def extract_facts(message: str) -> list[dict]:
    """All candidate facts in one user message (not yet scored or merged)."""
    # a negated old value ("5 March, not 3 March") must not be stored as a new fact
    clean = re.sub(r",?\s*\b(?:and )?(?:not|rather than)\b\s+[^,.;!?]+", "", message, flags=re.I) \
        if _CORRECTION.search(message) else message
    found: list[tuple[str, str]] = []

    acts = _find_acts(clean)
    for num in _SECTION.findall(clean):
        value = f"section {num.upper()}"
        if acts:
            value += f" of the {ACT_NAMES[acts[0]]}"
        found.append(("section", value))
    found += [("act", ACT_NAMES[a]) for a in acts]
    m = _MATTER.search(clean)
    if m:
        found.append(("matter", m.group(1).strip(" .")))
    found += [("date", d) for d in _find_dates(clean)]
    found += [("amount", f"Rs {(a or b).strip(',')}") for a, b in _AMOUNT.findall(clean)]
    low = clean.lower()
    named = [p for p in PARTIES if re.search(rf"\b{p}s?\b", low)]
    # "business partner" already covers "partner"
    found += [("party", p) for p in named if not any(p != q and p in q for q in named)]

    # free-text case details: any statement (not a question, not about the chat itself)
    for sent in _sentences(clean):
        body = _CORRECTION_PREFIX.sub("", sent)
        if (sent.endswith("?") or _META.search(body) or _QUESTION_START.match(body)
                or len(_words(body)) < 3 or _MATTER.search(body)):
            continue
        found.append(("detail", body[:240]))

    seen, out = set(), []
    for ftype, value in found:
        if (ftype, value.lower()) not in seen:
            seen.add((ftype, value.lower()))
            out.append({"type": ftype, "value": value, "importance": IMPORTANCE[ftype]})
    return out


class FactMemory(Memory):
    code = "M2"
    backend = None
    seed = 13

    def __init__(self, max_facts: int | None = None, use_hint: bool | None = None):
        self.max_facts = max_facts if max_facts is not None else int(os.environ.get("QA_M2_MAX_FACTS", DEFAULT_MAX_FACTS))
        self.use_hint = use_hint if use_hint is not None else os.environ.get("QA_M2_HINT", "1") != "0"
        self.facts: dict[str, list[dict]] = {}
        self.turn_no: dict[str, int] = {}

    def reset(self, session_id):
        self.facts[session_id] = []
        self.turn_no[session_id] = 0

    # ------------------------------------------------------------ scoring
    def score(self, fact: dict, query_words: set[str], now: int) -> float:
        fw = _words(fact["value"]) | {fact["type"]}
        relevance = len(fw & query_words) / len(query_words) if query_words else 0.0
        recency = RECENCY_DECAY ** max(0, now - fact["turn"])
        return round(WEIGHTS["relevance"] * min(1.0, relevance) + WEIGHTS["recency"] * recency
                     + WEIGHTS["importance"] * fact["importance"], 4)

    # ------------------------------------------------------------ read
    def read(self, session_id, query, budget_tokens, count_tokens) -> MemoryRead:
        active = [f for f in self.facts.get(session_id, []) if f["status"] == "active"]
        if not active:
            return MemoryRead()
        now, qw = self.turn_no.get(session_id, 0) + 1, _words(query)
        for f in active:
            f["score"] = self.score(f, qw, now)
        ranked = sorted(active, key=lambda f: (-f["score"], f["turn"]))

        header = "Facts the user told you (latest corrections applied):"
        used, kept = count_tokens(header), []
        for f in ranked:
            if len(kept) >= self.max_facts:
                break
            line = f"- {f['type']}: {f['value']} (turn {f['turn']})"
            cost = count_tokens(line) + 1
            if used + cost > budget_tokens:
                continue            # a shorter, lower-ranked fact may still fit
            used += cost
            kept.append((f, line))
        if not kept:
            return MemoryRead()

        text = "\n".join([header] + [line for _, line in sorted(kept, key=lambda k: k[0]["turn"])])
        items = [{k: f[k] for k in ("type", "value", "turn", "score")} for f, _ in kept]
        hint = self._hint([f for f, _ in kept]) if self.use_hint else ""
        # doc_ids stays empty: facts hold the user's words, not documents the bot has seen
        return MemoryRead(text=text, doc_ids=[], items=items, retrieval_hint=hint)

    @staticmethod
    def _hint(facts: list[dict]) -> str:
        """Words that help the fixed retriever: sections, Act and subject. Not dates or parties."""
        by_type = lambda t: [f["value"] for f in facts if f["type"] == t]
        parts = by_type("section")[:2] + by_type("matter")[:1] + by_type("act")[:1]
        if not by_type("section") and not by_type("matter"):
            parts += by_type("detail")[:2]
        return " ".join(parts)

    # ------------------------------------------------------------ write
    def write(self, session_id, turn, user_msg, answer, state):
        """Only user_msg is read. `answer` and `state` (documents, tool output) are ignored on purpose."""
        table = self.facts.setdefault(session_id, [])
        self.turn_no[session_id] = turn
        new = extract_facts(user_msg)
        correcting = bool(_CORRECTION.search(user_msg))
        changes = []
        if correcting:
            changes += self._supersede(table, new, user_msg, turn)
        for fact in new:
            same = next((f for f in table if f["status"] == "active" and f["type"] == fact["type"]
                         and f["value"].lower() == fact["value"].lower()), None)
            if same:                      # said again: refresh its recency
                same["turn"] = turn
                continue
            if correcting:
                fact["importance"] = min(1.0, fact["importance"] + 0.1)
            row = {**fact, "turn": turn, "status": "active"}
            row["score"] = self.score(row, set(), turn)
            table.append(row)
            changes.append({"op": "add", **row})
        return changes

    def _supersede(self, table, new, message, turn) -> list[dict]:
        """Retire the facts that this correction replaces."""
        negated = [n.strip().lower() for n in _NEGATED.findall(message)]
        negated += [d for n in negated for d in _find_dates(n)]
        changes = []

        def retire(f, reason):
            if f["status"] != "active":
                return
            f["status"] = "superseded"
            f["superseded_at"] = turn
            changes.append({"op": "supersede", "type": f["type"], "value": f["value"], "reason": reason})

        for ftype in sorted({f["type"] for f in new}):
            old = [f for f in table if f["status"] == "active" and f["type"] == ftype and f["turn"] < turn]
            if not old:
                continue
            gone = [f for f in old if any(n and (n in f["value"].lower() or f["value"].lower() in n)
                                          for n in negated)]
            if gone:
                reason = "user said it is not this"
            elif ftype in SINGLE_VALUED:
                gone, reason = [max(old, key=lambda f: f["turn"])], "replaced by a newer value"
            elif ftype == "detail":
                corrected = set().union(*[_words(f["value"]) for f in new if f["type"] == "detail"])
                best = max(old, key=lambda f: len(_words(f["value"]) & corrected))
                if len(_words(best["value"]) & corrected) >= 2:
                    gone, reason = [best], "restated differently"
            for f in gone:
                retire(f, reason)
            if ftype == "section":
                self._keep_act(gone, new)
            self._retire_stale_details(table, gone, retire)
        return changes

    @staticmethod
    def _keep_act(old_sections, new):
        """'I meant section 74' keeps the Act of the section it replaces."""
        for old in old_sections:
            _, of, act = old["value"].partition(" of the ")
            for f in new:
                if of and f["type"] == "section" and " of the " not in f["value"]:
                    f["value"] += of + act

    @staticmethod
    def _retire_stale_details(table, gone, retire):
        """A stored sentence that still quotes a replaced section or date is stale too."""
        for old in gone:
            if old["type"] not in ("section", "date"):
                continue
            for f in table:
                if f["type"] != "detail":
                    continue
                if old["type"] == "section":
                    stale = old["value"].split()[1] in [n.upper() for n in _SECTION.findall(f["value"])]
                else:
                    stale = old["value"] in _find_dates(f["value"])
                if stale:
                    retire(f, "quotes a replaced value")
