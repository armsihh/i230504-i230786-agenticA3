# MEMORY.md: Group G09, memory type M2 (fact memory)

The code is in `agent/memory/m2_facts.py`. It runs as two LangGraph nodes, `memory_read` (before `retrieve`) and `memory_write` (after `cite_check`). Switch it off with `--memory M0`; nothing else changes.

## 1. What our memory stores
For each conversation we keep a table of **typed facts that the user stated**. Each row holds `{type, value, label, turn, importance, active}`.

| Type | Example value | How it is found (rules, no model calls) |
|---|---|---|
| `section` | `TPA-72` (label "section 72 of the Transfer of Property Act, 1882") | "section N [of the X Act]", or an id like `PPC-379`. The id is checked against the corpus. If the message names no Act, the last Act named in memory is used. |
| `case` | `SHC-117956` | A case number (`24/2017`, `9 of 2019`) or party names ("X v. Y"), matched to judgment titles |
| `act` | `PPC` | The name or abbreviation of one of the 7 Acts |
| `outside_law` | "Code of Criminal Procedure, 1898 (not among the documents)" | Laws that are not in the corpus. These help the bot abstain. |
| `matter` | "care to be taken by bailee" | "a matter / case / dispute about X" |
| `date` | `2025-03-05` | "5 March 2025", "March 5, 2025", "05/03/2025", ISO dates |
| `party` | `cousin`, `Mr. Ahmed` | "my / the + relation" (neighbour, landlord, business partner, ...), titles plus a name |
| `amount` | `Rs 18000` | "Rs 18,000", "18,000 rupees" |
| `event` | the user's sentence | A narrative statement with legal content (at least 2 legal words, or 1 legal word in 8 or more content words). Only kept when no section, case or matter was found in that message. |
| `correction` | the correcting sentence | A statement that corrects an earlier one (see section 2) |

## 2. Write policy
| Question | Our rule |
| --- | --- |
| What is written to memory? | Only facts extracted from the **user's** message, typed as above. |
| When is it written? | After every turn, but only if the message contains a fact. Otherwise the write span logs `op: none`. |
| What is never written? | The bot's answers and citations, retrieved documents, and other tool output. These stay in graph state and traces only. Also never written: instructions ("please keep it short"), chit-chat ("it's hot today"), and questions with no facts. |
| How is a new item scored before it is kept? | **Importance** = type prior (section 1.0, case 0.95, correction 0.95, matter 0.9, outside_law 0.8, date 0.7, amount 0.65, act / party / event 0.6). An event gets +0.06 per legal word, up to +0.3. Candidates below 0.3 are not kept (a section with no known Act scores 0.7). A repeated fact is **reinforced** (turn updated, +0.05 importance) instead of duplicated. |
| What happens when the user corrects a fact? | A statement (not a question) counts as a correction when it starts with a cue ("sorry", "actually", "let me correct", "I meant", ...) or contains "not X". Then (1) a value the user negates ("not 3 March") marks the matching old fact inactive; (2) for single-valued types (date, amount, matter, case, section, party), the new value replaces the old active one; (3) the correcting sentence is stored as a `correction` fact, which captures meaning the rules cannot type, such as "unpaid". Inactive facts are kept for the trace but never read back. |

## 3. Read policy
| Question | Our rule |
| --- | --- |
| What is read back for a new message? | Active facts, scored and rendered as one line each: `- section (turn 1): section 72 of the Transfer of Property Act, 1882 [TPA-72]`. |
| How is it ranked? | Lecture 10 formula: **score = 0.5·relevance + 0.2·recency + 0.3·importance**. Relevance is token overlap with the message. It is raised to ≥0.6 for section, case, matter, event and correction facts when the message refers back ("this section", "my matter", "what I told you"), and to ≥0.7 for dates on "when" questions and parties on "who" questions. Recency = 0.85^(turns ago). The chosen lines are shown in turn order. |
| What is dropped first when it does not fit `memory_budget_tokens`? | The lowest-scoring facts. We also read at most `QA_M2_MAX_FACTS` facts (default 8; this is the Step 5 experiment knob). |
| What do we add to `retrieval_hint`, and why? | Only when the message refers back or names no subject of its own: the top section or case labels, the matter text, and short legal terms from events and corrections. Everyday words are mapped to corpus words (dog → animal, took → theft, auction → sale). The fixed BM25 retriever only sees the current message, so without the hint a turn-5 question cannot find the turn-1 section. Section and case ids we read back are passed as `doc_ids`, so citing them counts as grounded. |

**Effect, measured with the real model (hf backend, dev set, seed 13):** with M2 the composite score goes from 60.6 (M0+A0) to 89.8 (M2+A0). Accuracy on the memory question types goes from 0.25 to 0.95 (T3) and from 0.35 to 0.70 (T4), memory recall from 0.30 to 0.83, and tokens per turn drop from 1691 to 1404, because a few fact lines replace the 2-turn transcript window (memory tokens 27 vs 82 per turn). T1, T2 and T5 are unchanged (single-turn questions). Before the real runs we checked retrieval only: the gold document was in the top 5 for dev T3 20/20 and T4 20/20 with M2, against 0/20 and 0/20 with M0.

## 4. State versus memory
Retrieved documents, the prompt, the raw model output and the citation-check flags live only in the LangGraph turn state and the trace spans. They describe *this* turn and are not facts the user told us. Storing them would let one wrong retrieval or answer repeat itself in later turns.

## 5. Three example conversations
Examples 1 and 3 are real dev conversations: the memory write/read lines and the answers are copied from our hf-backend traces (`traces/G09_M2+A0_dev_s13_20261201-181543.jsonl`, contrast from `traces/G09_M0+A0_dev_s13_20261201-173224.jsonl`). The dev set has no correction conversations, so Example 2 is our own conversation, run through `scripts/memory_examples.py`. Its memory lines are the output of our code (they do not depend on the model); its final model answer is [TO BE ADDED] from the hf run of that script.

### Example 1: section named only in turn 1 (DEV-T4-0061)
| Turn | User | Memory write (`memory_write` span) |
|---|---|---|
| 1 | I am preparing a case note on section 17 of the Pakistan Penal Code, 1860. | add act `PPC` (0.6); add section `PPC-17` (1.0) |
| 2 | Please keep your answer short. | none (instruction or chit-chat) |
| 3 | I also need the exact citation for my file. | none |
| 4 | Has this section been amended? Which law made the most recent change, and in which year? | none |

Memory read at turn 4 (`memory_read` span):
```
- section (turn 1): section 17 of the Pakistan Penal Code, 1860 [PPC-17]
- act (turn 1): Pakistan Penal Code, 1860
```
Retrieved with the memory hint: `PPC-17, CA-17, PPC-3, PPC-349, PPC-462O`.
- **M2+A0 answer:** "Yes, section 17 of the Pakistan Penal Code, 1860 has been amended. The most recent amendment was made by the Central Laws (Statute Reform) Ordinance, 1960, which came into effect on 14th October, 1955." Cites `PPC-17`; correct (gold keyword 1960).
- **M0+A0 answer (no memory):** "The documents do not contain information regarding amendments to Section 17 ..." (abstained). BM25 only saw "this section" and returned five judgments (`SHC-145906, ...`), not PPC-17.

### Example 2: the user corrects earlier facts
| Turn | User | Memory write |
|---|---|---|
| 1 | Someone took my mobile phone from my shop on 3 March 2025. | add date `2025-03-03`; add event |
| 2 | I know who did it. It was my neighbour. | add party `neighbour` |
| 3 | Sorry, it was 5 March 2025, not 3 March. And it was my cousin, not my neighbour. | **supersede** date `2025-03-03` and party `neighbour` (now inactive); add date `2025-03-05`, party `cousin`, correction |
| 4 | Please keep your answer short. | none |
| 5 | Based on what I told you, when did it happen, who did it, and which section of the Pakistan Penal Code applies? | add act `PPC` |

Memory table at the end (inactive rows are kept for the trace but never read back):
```
inactive turn 1  date       2025-03-03
active   turn 1  event      "Someone took my mobile phone from my shop on 3 March 2025."
inactive turn 2  party      neighbour
active   turn 3  date       2025-03-05
active   turn 3  party      cousin
active   turn 3  correction "Sorry, it was 5 March 2025, not 3 March. And it was my cousin, not my neighbour."
```
Memory read at turn 5. The old date and the old party are not read back:
```
- event (turn 1): "Someone took my mobile phone from my shop on 3 March 2025."
- correction (turn 3): "Sorry, it was 5 March 2025, not 3 March. And it was my cousin, not my neighbour."
- date (turn 3): 2025-03-05 (5 march 2025)
- party (turn 3): cousin
```
Final answer (hf): [TO BE ADDED]

### Example 3: a fact from turn 1 survives three unrelated turns (DEV-T3-0041)
| Turn | User | Memory write |
|---|---|---|
| 1 | I need help with a matter about offence requiring a particular intent or knowledge committed by one who is intoxicated. It happened on 15 September 2025. | add date `2025-09-15` (0.7); add matter (0.9) |
| 2 | I have already talked to my family about it. | none |
| 3 | The other person involved is my neighbour. | add party `neighbour` (0.6) |
| 4 | I still have some messages from that time on my phone. | none |
| 5 | Based on what I told you at the start, which section of the Pakistan Penal Code, 1860 applies to my matter? | add act `PPC` |

Memory read at turn 5:
```
- matter (turn 1): offence requiring a particular intent or knowledge committed by one who is intoxicated
- date (turn 1): 2025-09-15 (15 september 2025)
- party (turn 3): neighbour
```
- **M2+A0 answer:** "Section 86 of the Pakistan Penal Code, 1860 applies to the matter." Cites `PPC-86` (retrieved first); correct.
- **M0+A0 answer:** abstained. The 2-turn window held only turns 3 and 4, so retrieval returned judgments (`SHC-122208, ...`) and the bot said the section "cannot be determined".

## 6. Where our memory still fails
- **Stale text inside an event (E4 risk).** In Example 2 the superseded `date` fact is hidden, but the turn-1 event quotes "3 March 2025" verbatim. The correction line and the header ("corrections override older facts") tell the model which date is right, but the old text is still in the prompt.
- **Corrections without a cue word** ("It was the 5th.") are stored as a new fact, but the old fact is not superseded.
- **Memory is right but the model is not.** In 7 of the 18 M2+A0 dev failures (DEV-T3-0058 and six T4 turns) memory read the right section and the right document was retrieved, yet the model gave the wrong amendment year (E2) or cited a neighbouring section (E5); see `ERRORS.csv`. Memory cannot fix these; this is what the A1 adapter is meant to help with.
