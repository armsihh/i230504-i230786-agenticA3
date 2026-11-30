# MEMORY.md: Group G09, memory type M2 (structured fact memory)

Code: `agent/memory/m2_facts.py`. Switch with `--memory M2` or `--memory M0`; nothing else changes.

## 1. What our memory stores
One table per conversation. Each row: `type, value, turn, importance, score, status`.

| Type | Example value | Importance |
| --- | --- | --- |
| section | section 74 of the Contract Act, 1872 | 1.0 |
| matter | theft in a dwelling house | 1.0 |
| detail (a statement about the case) | The other person involved is my tenant. | 0.8 |
| act | Contract Act, 1872 | 0.7 |
| date (normalised) | 2025-03-05 | 0.7 |
| party | tenant | 0.6 |
| amount | Rs 18,000 | 0.6 |

## 2. Write policy
| Question | Our rule |
| --- | --- |
| What is written? | Typed facts and case statements found in the user's message by rules (no model call). |
| When? | After every answer (`memory_write` node); only if a fact is found. |
| What is never written? | Retrieved documents, tool output, the bot's answers and citations, questions, and instructions about the chat ("keep your answer short"). |
| Scoring | `score = 0.4 relevance + 0.2 recency + 0.4 importance`. Relevance: word overlap with the new message. Recency: 0.9 per turn of age. |
| Corrections | Cue words ("sorry", "actually", "correction", "I meant", "not X but Y") mark the replaced fact `superseded`. A named old value is replaced exactly; otherwise the newest fact of the same type (section, act, matter, date, amount). Stored sentences that quote a replaced section or date are retired too. A new section number keeps the old section's Act. |

## 3. Read policy
| Question | Our rule |
| --- | --- |
| What is read back? | Active facts only, at most 12, under a "Facts the user told you" header. |
| Order | Chosen by score; printed in the order the user said them. |
| Over budget | Lowest-scored facts are dropped first (`memory_budget_tokens` = 768). |
| `retrieval_hint` | Up to 2 sections, the matter and the Act; case details only if there is no section or matter. Dates and names are left out because they pull the search away from the law. |

## 4. State versus memory
Retrieved documents, prompts, raw model output and citation flags stay in graph state and traces.
Memory holds only what the user said. `doc_ids` is empty, so memory never makes a citation "grounded".

## 5. Three example conversations
These are the memory operations, which do not depend on the model. Reproduce with
`python scripts/check_memory.py --examples`. Model answers are in the traces of the real runs.

### Example 1: normal use
| Turn | User | Memory change |
| --- | --- | --- |
| 1 | I need help with a matter about theft in a dwelling house. It happened on 4 May 2025. | add matter, date 2025-05-04, detail |
| 2 | The other person involved is my tenant. | add party "tenant", detail |
| 3 | I still have some messages from that time on my phone. | add detail |
| 4 | Based on what I told you at the start, which section of the Pakistan Penal Code, 1860 applies to my matter? | reads the matter; hint "theft in a dwelling house"; adds the Act |

### Example 2: the user corrects an earlier fact
| Turn | User | Memory change |
| --- | --- | --- |
| 1 | I am checking section 73 of the Contract Act, 1872. The contract was broken on 3 March 2025. | add section 73, act, date 2025-03-03, 2 details |
| 2 | Sorry, I meant section 74, and it was 5 March 2025, not 3 March 2025. | supersede section 73, date 2025-03-03 and both old sentences; add section 74 of the Contract Act, date 2025-03-05, detail |
| 3 | Please keep your answer short. | nothing stored |
| 4 | What does the section I am checking say? | reads section 74 only; hint "section 74 of the Contract Act, 1872 Contract Act, 1872" |

### Example 3: a case where our memory still fails
| Turn | User | Memory change |
| --- | --- | --- |
| 1 | My shop was broken into on 3 June 2025. | add date 2025-06-03, detail |
| 2 | The break-in was on 7 June 2025. | add date 2025-06-07, detail |
| 3 | When did it happen? | reads **both** dates |

Why: the second message corrects the first without any cue word, so the rules treat it as a second
event. Recency ranks the newer date higher, but the old one is still in the prompt.
