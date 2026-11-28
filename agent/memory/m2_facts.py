"""M2: Structured fact memory (group G09).

After every user message (memory_write) we extract typed case facts with deterministic
rules, score each candidate, and keep the useful ones in a small per-conversation table:

    {"type": "section", "value": "TPA-72", "label": "section 72 of the Transfer of Property Act, 1882",
     "turn": 1, "importance": 1.0, "active": True}

Before every answer (memory_read) the stored facts are scored against the new message
(relevance + recency + importance, the Lecture 10 memory-scoring formula), the best ones
that fit the token budget are written into the prompt as a short fact list, and the key
facts are added to the retrieval query so the right document is found again.

Design rules (also in MEMORY.md):
  * Only facts the USER states are stored. The bot's own answers, retrieved documents and
    other tool outputs are never stored (they stay in graph state and traces only).
  * Instructions and chit-chat ("please keep it short", "it's hot today") produce no facts.
  * A correction ("sorry, it was 5 March, not 3 March", "let me correct that ...") marks the
    older fact of the same type as superseded; superseded facts are never read back, and
    the correcting sentence itself is stored as a high-importance "correction" fact.
  * Extraction is rule-based, so M2 costs no extra model calls (helps the efficiency score).

Knob for the Step 5 memory experiment: environment variable QA_M2_MAX_FACTS
(maximum number of facts read back per turn; default 8).
"""
from __future__ import annotations

import math
import os
import re

from .base import Memory, MemoryRead

# ----------------------------------------------------------------------------- tables
ACTS = [  # (regex, short code, full name)
    (r"pakistan penal code|penal code|\bp\.?\s?p\.?\s?c\b", "PPC", "Pakistan Penal Code, 1860"),
    (r"code of civil procedure|civil procedure code|\bc\.?\s?p\.?\s?c\b", "CPC", "Code of Civil Procedure, 1908"),
    (r"contract act", "CA", "Contract Act, 1872"),
    (r"limitation act", "LA", "Limitation Act, 1908"),
    (r"specific relief act", "SRA", "Specific Relief Act, 1877"),
    (r"transfer of property act|\bt\.?\s?p\.?\s?a\b", "TPA", "Transfer of Property Act, 1882"),
    (r"arms act", "AA", "Arms Act, 1878"),
]
OUTSIDE_ACTS = [  # laws the user may name that are NOT in the corpus (useful for abstaining)
    (r"code of criminal procedure|criminal procedure code|\bcr\.?\s?p\.?\s?c\b", "Code of Criminal Procedure, 1898"),
    (r"qanun[- ]e[- ]shahadat", "Qanun-e-Shahadat Order, 1984"),
    (r"constitution of pakistan|\bconstitution\b", "Constitution of Pakistan"),
    (r"muslim family laws", "Muslim Family Laws Ordinance, 1961"),
]
ACT_NAME = {code: name for _, code, name in ACTS}

MONTHS = {m: i for i, m in enumerate(
    "january february march april may june july august september october november december".split(), 1)}
MON_RE = r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"

RELATIONS = (
    "brother-in-law|sister-in-law|father-in-law|mother-in-law|son-in-law|daughter-in-law|"
    "former employee|former employer|business partner|step-?brother|step-?sister|"
    "neighbou?r|brother|sister|cousin|uncle|aunt|father|mother|husband|wife|son|daughter|nephew|niece|"
    "landlord|landlady|tenant|employer|employee|boss|manager|partner|friend|colleague|supplier|customer|"
    "client|servant|maid|driver|guard|agent|buyer|seller|lender|borrower|debtor|creditor|contractor|"
    "builder|shopkeeper|guarantor|surety"
)

# words that make a narrative statement legally relevant (raise importance of an "event" fact)
LEGAL_WORDS = set("""
took taken stole stolen steal theft thief robbed robbery snatched hit beat beaten injured hurt killed murder
dead died death threatened threat blackmail cheated cheat fraud forged forgery fake counterfeit cheque bounced
dishonoured loan debt owe owed paid pay payment money contract agreement agreed promise promised sold sell
bought buy purchase sale lease rent rented tenant mortgage mortgaged pledged pawn gift gifted property land
house flat shop plot building auction bid bidding dog animal document destroyed tore weapon gun pistol rifle
arms licence license bail arrested arrest fir police court suit decree appeal found lost goods stored storage
deliver delivered delivery agent surety guarantee kept damaged broke broken fire burnt trespass entered
kidnapped abducted assault attacked harassed insulted defamed eviction evicted possession inheritance heir
heirs will deceased compensation damages refund deposit bailment bailee bailor pawnee finder accident
drunk intoxicated negligent negligence bribe dowry marriage divorce employment salary wages fired dismissed
injunction specific performance limitation time-barred registered deed title transfer
""".split())

# everyday words -> the corpus's legal vocabulary (added to the retrieval hint only)
LEGAL_TERMS = {
    "took": "theft", "taken": "theft", "stole": "theft", "stolen": "theft", "steal": "theft", "snatched": "theft",
    "robbed": "robbery", "robbery": "robbery", "dog": "animal", "dobermann": "animal", "doberman": "animal",
    "cat": "animal", "cow": "animal", "buffalo": "animal", "horse": "animal", "killed": "qatl", "murder": "qatl",
    "hit": "hurt", "beat": "hurt", "beaten": "hurt", "injured": "hurt", "cheated": "cheating", "cheat": "cheating",
    "forged": "forgery", "fake": "forgery", "tore": "destroys", "destroyed": "destroys", "auction": "sale",
    "bid": "bids", "bidding": "bids", "bounced": "dishonestly cheque", "found": "finder", "lost": "finder",
    "stored": "bailment bailee", "storing": "bailment bailee", "storage": "bailment bailee",
    "rent": "lease", "rented": "lease", "landlord": "lease lessor", "tenant": "lease lessee",
    "gun": "arms", "pistol": "arms", "rifle": "arms", "threatened": "intimidation", "kidnapped": "kidnapping",
    "abducted": "abduction", "drunk": "intoxicated", "loan": "debt", "owe": "debt", "guarantor": "surety",
    "evicted": "eviction possession", "negligent": "negligently", "accidentally": "negligently",
}
HINT_DROP = set("""sorry let correct correction actually luckily really pretty extremely just initially thought
mind given happened told mentioned earlier start based facts""".split())

STOP = set("""
a an and are as at be been being by for from has have had he her him his i if in into is it its me my of on
or our she so that the their them then there they this to was we were what when where which who will with
you your yours am do did does not no can could would should just also very really still some any all about
over after before up down out off than too here today yesterday tomorrow ago
""".split())

CORRECTION_CUE = re.compile(
    r"\b(correct(?:ion)?|let me correct|i meant|i mean|sorry|actually|my mistake|mistake|to clarify|"
    r"not\s+\w+\s+but|instead|rather than|wrong|update|changed?)\b", re.I)
INSTRUCTION = re.compile(
    r"^\s*(please|kindly|keep|give|answer|be brief|make it|use only|cite|i also need|i need the exact|"
    r"a short answer|there is no need|no need)\b", re.I)
REFERS_BACK = re.compile(
    r"\b(this|that|the same|the) (section|provision|case|judgment|matter|law|act)\b|"
    r"\b(earlier|before|at the start|i told you|i mentioned|mentioned|i named|i said|my matter|my case|"
    r"what happened|given what|based on what|with my correction|the facts i)\b", re.I)

TYPE_PRIOR = {"section": 1.0, "case": 0.95, "correction": 0.95, "matter": 0.9, "event": 0.6,
              "act": 0.6, "date": 0.7, "party": 0.6, "amount": 0.65, "outside_law": 0.8}
SINGLE_VALUED = {"date", "amount", "matter", "case", "section", "party"}  # replaced on correction
ADMIT_MIN = 0.3   # candidates below this importance are not kept
W_REL, W_REC, W_IMP = 0.5, 0.2, 0.3
RECENCY_DECAY = 0.85


def _hint_terms(text: str, limit: int = 12) -> list[str]:
    """Short retrieval terms for a stored statement: legal words first, mapped to corpus vocabulary."""
    toks = [t for t in _tokens(text) if not t.isdigit() and t not in HINT_DROP and t[:3] not in
            {m[:3] for m in MONTHS}]
    legal = [t for t in toks if t in LEGAL_WORDS or t in LEGAL_TERMS]
    mapped = [w for t in legal for w in LEGAL_TERMS.get(t, "").split()]
    out = list(dict.fromkeys(mapped + legal + toks))
    return out[:limit]


def _tokens(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in STOP and len(t) > 1]


def _corpus():
    """Shared, lazily loaded corpus (used only to validate ids and match case titles)."""
    if not hasattr(_corpus, "c"):
        from harness.common import Corpus
        c = Corpus()
        cases = []
        for d in c.docs.values():
            if d.kind != "judgment":
                continue
            title = d.title or ""
            nums = set(re.findall(r"(\d+)\s*(?:/|of)\s*(\d{4})", title))
            parties = title.split("(")[0]
            ptoks = {t for t in _tokens(parties) if not t.isdigit() and t not in {"state", "others", "ors", "another", "anr", "v", "vs"}}
            cases.append((d.doc_id, title, nums, ptoks))
        _corpus.c, _corpus.cases = c, cases
    return _corpus.c


# ----------------------------------------------------------------------------- extraction
def extract(text: str, last_act: str | None = None) -> list[dict]:
    """Rule-based fact candidates from one user message (no model calls)."""
    facts: list[dict] = []
    low = text.lower()

    def negated(start: int) -> bool:
        pre = low[max(0, start - 14):start]
        return bool(re.search(r"(\bnot|instead of|rather than|and not)\s*(on\s+|the\s+)?$", pre))

    def add(typ, value, label, start=0, extra=0.0):
        facts.append({"type": typ, "value": value, "label": label,
                      "importance": min(1.0, TYPE_PRIOR[typ] + extra), "negated": negated(start)})

    # acts named in the message
    acts_here = []
    for rx, code, name in ACTS:
        for m in re.finditer(rx, low):
            acts_here.append((m.start(), code))
    acts_here.sort()
    for code in dict.fromkeys(c for _, c in acts_here):
        add("act", code, ACT_NAME[code])
    for rx, name in OUTSIDE_ACTS:
        if re.search(rx, low):
            add("outside_law", name, f"{name} (not among the documents)")

    # sections: explicit ids (PPC-379) and "section 72 of the X Act"
    c = _corpus()
    for m in re.finditer(r"\b(PPC|CPC|CA|LA|SRA|TPA|AA)-(\d+[A-Z]{0,2})\b", text):
        did = f"{m.group(1)}-{m.group(2)}"
        if c.exists(did):
            add("section", did, f"section {m.group(2)} of the {ACT_NAME[m.group(1)]}", m.start())
    for m in re.finditer(r"\b(?:section|sec\.?|s\.)\s*(\d+)\s*[- ]?([a-z]{1,2})?\b(?:\s*\(\w+\))*", low):
        num = m.group(1) + ((m.group(2) or "").upper() if m.group(2) and m.group(2) not in ("of", "in", "on", "is", "or", "an", "as", "at", "to", "by") else "")
        # the act is the nearest one named after the section in the same message, else before, else memory
        after = [code for pos, code in acts_here if pos > m.start()]
        before = [code for pos, code in acts_here if pos < m.start()]
        code = (after[0] if after else (before[-1] if before else last_act))
        did = f"{code}-{num}" if code else None
        if did and not c.exists(did) and num[-1:].isalpha():
            did = f"{code}-{m.group(1)}" if c.exists(f"{code}-{m.group(1)}") else did
        if did and c.exists(did):
            add("section", did, f"section {did.split('-', 1)[1]} of the {ACT_NAME[code]}", m.start())
        elif code is None:
            add("section", f"s.{num}", f"section {num} (Act not stated)", m.start(), extra=-0.3)
        else:
            add("section", f"{code}-{num}", f"section {num} of the {ACT_NAME[code]} (not in the documents)", m.start(), extra=-0.2)

    # Sindh High Court cases: by case number (184/2014, 9 of 2019) or by party names "X v. Y"
    nums = set(re.findall(r"(\d+)\s*(?:/|of)\s*(\d{4})", low))
    has_vs = re.search(r"\bv(?:s)?\.?\s|\bversus\b", low)
    if nums or has_vs:
        qtok = set(_tokens(text))
        best, best_s = None, 0.0
        for did, title, cnums, ptoks in _corpus.cases:
            s = 0.0
            if nums & cnums:
                s += 1.0
            if ptoks:
                s += len(qtok & ptoks) / len(ptoks)
            if s > best_s:
                best, best_s = (did, title), s
        if best and best_s >= 0.75:
            add("case", best[0], best[1])

    # dates
    for m in re.finditer(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?" + MON_RE + r",?\s+(\d{4})\b", low):
        add("date", _iso(m.group(3), m.group(2), m.group(1)), m.group(0), m.start())
    for m in re.finditer(MON_RE + r"\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})\b", low):
        add("date", _iso(m.group(3), m.group(1), m.group(2)), m.group(0), m.start())
    for m in re.finditer(r"\b(\d{1,2})[./-](\d{1,2})[./-](\d{4})\b", low):
        add("date", f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}", m.group(0), m.start())
    for m in re.finditer(r"\b(\d{4})-(\d{2})-(\d{2})\b", low):
        add("date", m.group(0), m.group(0), m.start())

    # parties
    for m in re.finditer(r"\b(?:my|our|the|his|her)\s+((?:ex-|former |late )?(?:" + RELATIONS + r"))\b", low):
        add("party", m.group(1), m.group(1), m.start())
    for m in re.finditer(r"\b(?:Mr|Mrs|Ms|Mst|Syed|Haji|Dr)\.?\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?", text):
        add("party", m.group(0), m.group(0), m.start())

    # money
    for m in re.finditer(r"(?:rs\.?|pkr|rupees)\s*([\d,]+(?:\.\d+)?(?:\s*(?:lakh|lac|million|crore))?)|"
                         r"\b([\d,]{3,}(?:\.\d+)?)\s*(?:rupees|rs\b|pkr)", low):
        amt = (m.group(1) or m.group(2)).replace(",", "").strip()
        add("amount", f"Rs {amt}", m.group(0), m.start())

    # the legal matter: "a matter about X", "case regarding X", "dispute over X"
    m = re.search(r"\b(?:matter|case|problem|issue|dispute|complaint|question)\s+(?:about|regarding|concerning|"
                  r"involving|related to|relating to|over|of)\s+(.+?)(?:[.?!;]|\bit happened\b|$)", low)
    if m and len(_tokens(m.group(1))) >= 1:
        add("matter", m.group(1).strip(" ,"), m.group(1).strip(" ,"), m.start())

    # a narrative statement with legal content becomes an "event" fact (keeps the story's key words)
    is_question = text.strip().endswith("?")
    toks = _tokens(text)
    legal_hits = [t for t in toks if t in LEGAL_WORDS]
    substantive = len(legal_hits) >= 2 or (legal_hits and len(toks) >= 8)
    if not is_question and not INSTRUCTION.search(text) and substantive and not any(f["type"] in ("matter", "section", "case") for f in facts):
        keep = [t for t in dict.fromkeys(toks) if not t.isdigit()][:30]
        add("event", " ".join(keep), text.strip()[:300], extra=min(0.3, 0.06 * len(legal_hits)))
    return facts


def _iso(year: str, mon: str, day: str) -> str:
    mnum = next(i for name, i in MONTHS.items() if name.startswith(mon[:3]))
    return f"{int(year):04d}-{mnum:02d}-{int(day):02d}"


# ----------------------------------------------------------------------------- memory
class FactMemory(Memory):
    code = "M2"
    backend = None
    seed = 13

    def __init__(self, max_facts: int | None = None):
        self.facts: dict[str, list[dict]] = {}
        self.turns: dict[str, int] = {}
        self.max_facts = max_facts or int(os.environ.get("QA_M2_MAX_FACTS", "8"))

    def reset(self, session_id):
        self.facts[session_id] = []
        self.turns[session_id] = 0

    # ------------------------------------------------------------------ helpers
    def _active(self, sid):
        return [f for f in self.facts.get(sid, []) if f["active"]]

    def _last_act(self, sid):
        acts = [f for f in self._active(sid) if f["type"] in ("act", "section") and "-" in f["value"]]
        return acts[-1]["value"].split("-")[0] if acts else None

    @staticmethod
    def _score(f: dict, qtok: set, now: int, refers_back: bool, query: str) -> float:
        ftok = set(_tokens(f["value"] + " " + f["label"]))
        rel = len(qtok & ftok) / math.sqrt(len(ftok) or 1) if qtok else 0.0
        rel = min(1.0, rel)
        if refers_back and f["type"] in ("section", "case", "matter", "event", "correction"):
            rel = max(rel, 0.6)
        if f["type"] == "date" and re.search(r"\b(when|date|time|limitation|how long|period|years?)\b", query, re.I):
            rel = max(rel, 0.7)
        if f["type"] == "party" and re.search(r"\b(who|whom|against|person|party)\b", query, re.I):
            rel = max(rel, 0.7)
        rec = RECENCY_DECAY ** max(0, now - f["turn"])
        return round(W_REL * rel + W_REC * rec + W_IMP * f["importance"], 4)

    # ------------------------------------------------------------------ read
    def read(self, session_id, query, budget_tokens, count_tokens) -> MemoryRead:
        facts = self._active(session_id)
        if not facts:
            return MemoryRead()
        now = self.turns.get(session_id, 0) + 1
        qtok = set(_tokens(query))
        back = bool(REFERS_BACK.search(query))
        scored = sorted(((self._score(f, qtok, now, back, query), f) for f in facts),
                        key=lambda x: (-x[0], -x[1]["turn"]))

        header = "Facts the user stated earlier in this conversation (turn in brackets; corrections override older facts):"
        used = count_tokens(header) + 1
        chosen = []
        for s, f in scored[: self.max_facts]:
            line = self._line(f)
            t = count_tokens(line) + 1
            if used + t > budget_tokens:
                continue
            chosen.append((s, f, line))
            used += t
        chosen.sort(key=lambda x: (x[1]["turn"], list(TYPE_PRIOR).index(x[1]["type"])))
        text = "\n".join([header] + [c[2] for c in chosen]) if chosen else ""

        doc_ids = [f["value"] for _, f, _ in chosen if f["type"] in ("section", "case") and "-" in f["value"]]
        # retrieval hint: only when the message leans on earlier turns, or names no subject of its own
        own = [x for x in extract(query, self._last_act(session_id))
               if x["type"] in ("section", "case", "matter", "event") and not x["negated"]]
        hint = ""
        if back or not own:
            parts = []
            for _, f, _ in sorted(chosen, key=lambda x: -x[0]):
                if f["type"] == "section" and "-" in f["value"]:
                    parts.append(f["label"].replace("(not in the documents)", ""))
                elif f["type"] == "case":
                    parts.append(f["label"])
                elif f["type"] == "matter":
                    parts.append(f["value"])
                elif f["type"] in ("event", "correction"):
                    parts.append(" ".join(_hint_terms(f["label"])))
            hint = " ".join(parts[:3])
        items = [{"type": f["type"], "value": f["value"], "turn": f["turn"], "score": s} for s, f, _ in chosen]
        return MemoryRead(text=text, doc_ids=doc_ids, items=items, retrieval_hint=hint)

    @staticmethod
    def _line(f: dict) -> str:
        t, v, lab = f["type"], f["value"], f["label"]
        if t == "section":
            body = f"{lab} [{v}]" if "-" in v else lab
        elif t == "case":
            body = f"{lab} [{v}]"
        elif t in ("event", "correction"):
            body = f'"{lab}"'
        elif t == "date":
            body = f"{v} ({lab})"
        else:
            body = lab
        return f"- {t} (turn {f['turn']}): {body}"

    # ------------------------------------------------------------------ write
    def write(self, session_id, turn, user_msg, answer, state):
        """Store facts from the USER message only. `answer` and `state` (retrieved docs, bot
        output) are deliberately ignored: tool outputs never enter memory."""
        table = self.facts.setdefault(session_id, [])
        self.turns[session_id] = turn
        log: list[dict] = []
        cands = extract(user_msg, self._last_act(session_id))
        correcting = (turn > 1 and not user_msg.strip().endswith("?")
                      and bool(CORRECTION_CUE.search(user_msg[:80]) or any(c["negated"] for c in cands)))

        # values the user explicitly negates ("not 3 March") supersede matching old facts
        for c in [c for c in cands if c["negated"]]:
            for f in table:
                if f["active"] and f["type"] == c["type"] and f["value"] == c["value"]:
                    f["active"] = False
                    log.append({"op": "supersede", "type": f["type"], "value": f["value"], "by_turn": turn})
        cands = [c for c in cands if not c["negated"]]

        for c in cands:
            if c["importance"] < ADMIT_MIN:
                log.append({"op": "skip", "type": c["type"], "value": c["value"], "reason": "low importance"})
                continue
            same = [f for f in table if f["active"] and f["type"] == c["type"] and f["value"] == c["value"]]
            if same:  # repeated fact: reinforce instead of duplicating
                same[0]["turn"] = turn
                same[0]["importance"] = min(1.0, same[0]["importance"] + 0.05)
                log.append({"op": "reinforce", "type": c["type"], "value": c["value"], "turn": turn})
                continue
            if correcting and c["type"] in SINGLE_VALUED:
                for f in table:
                    if f["active"] and f["type"] == c["type"]:
                        f["active"] = False
                        log.append({"op": "supersede", "type": f["type"], "value": f["value"], "by_turn": turn})
            table.append({**{k: c[k] for k in ("type", "value", "label", "importance")}, "turn": turn, "active": True})
            log.append({"op": "add", "type": c["type"], "value": c["value"], "turn": turn,
                        "importance": round(c["importance"], 3)})

        if correcting:
            # keep the correcting sentence itself; it carries facts the rules cannot type (e.g. "unpaid")
            if any(f["type"] == "event" and f["turn"] == turn for f in table):
                for f in table:
                    if f["type"] == "event" and f["turn"] == turn:
                        f["active"] = False
            table.append({"type": "correction", "value": " ".join(_tokens(user_msg))[:300],
                          "label": user_msg.strip()[:300], "importance": TYPE_PRIOR["correction"],
                          "turn": turn, "active": True})
            log.append({"op": "add", "type": "correction", "value": user_msg.strip()[:120], "turn": turn})
        if not log:
            log.append({"op": "none", "turn": turn, "reason": "no facts in message (instruction or chit-chat)"})
        return log
