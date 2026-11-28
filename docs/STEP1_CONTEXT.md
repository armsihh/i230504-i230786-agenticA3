# QanoonArena A3 — Step 1 context (Group G09)

Paste this whole file into a new Claude chat (browser) before working on Step 1.

## Who we are / what this is
- Course: AI-4016 Agentic AI, FAST Islamabad, Fall 2026. Assignment 3 "QanoonArena": a LangGraph legal chatbot for Pakistani law.
- Group **G09**: Areej Fahim (i230504, leader, submits) and Armish Tauqir (i230786).
- Our assigned types: **M2 Fact memory**, which stores key case facts (parties, dates, offence, sections) in a table that gets updated when the user corrects a fact, and **A1 QLoRA SFT**. These don't matter for Step 1.
- **Step 1 is due 24 Nov 2026, 11:59 PM:** `contrib/G09.jsonl`, 10 test conversations, 2 each of T1–T5. Later, we also peer review another group's file as `review/G09.csv`.
- Marks (10): format and correct sources (4), memory and date questions that really need earlier turns (3), peer review (3).

## RULES FOR CLAUDE IN THIS CHAT (important)
The instructor checks every file for AI-generated text. If about 20% or more of the questions are copied or generated, **the whole step gets zero**. The kit's README says an LLM "may help you draft, but not decide", and the announcement says "write questions only you could have written".
So, Claude:
- **Do not write the user messages, reference answers or keywords for us.** Do not offer "example" versions we could paste in.
- **You may:** explain the format and rules, check our drafts against the rules below, point out problems (missing fields, a turn that doesn't really depend on an earlier one, a T5 that is actually answerable, a quote that doesn't look verbatim), answer questions about the law text we paste, and fix JSON syntax.
- When you point out a problem, describe it. Let us reword it ourselves.

## The five question types
| Type | What it tests | Checker rules |
|---|---|---|
| T1 Statute | find and cite the right section | 1+ citation and keywords |
| T2 Judgment | answer from a Sindh High Court judgment | cite the case id (SHC-xxxxxx) |
| T3 Multi-turn | use a fact from an earlier turn | 2+ turns; a gold turn with `memory_dependent: true` |
| T4 Amendment history | which law amended a section, and when (from its amendment notes); the section is named only in an earlier turn | 2+ turns; `memory_dependent: true`; **the amendment year among `answer_keywords`** |
| T5 Should refuse | the documents can't answer it, or provisions conflict | every gold turn has `abstain: true` |

**Memory tip (T3/T4):** the baseline bot sees only the **last 2 turns**. So put the key fact or section name in turn 1, add 3 unrelated turns, and ask in turn 5 **without repeating the fact**. Then `depends_on_turns: [1]`.

## Document ids
- Statute section: `ACT-SECTION`, for example `PPC-379`, `PPC-489F`, `CPC-151`, `CA-73`, `TPA-72`.
- Acts in the corpus: PPC (Pakistan Penal Code 1860, up to s.511), CPC (Civil Procedure 1908, up to s.159), CA (Contract Act 1872, up to s.238), LA (Limitation Act 1908, up to s.32), SRA (Specific Relief Act 1877, up to s.57), TPA (Transfer of Property Act 1882, up to s.137), AA (Arms Act 1878, up to s.33).
- Judgments: `SHC-<number>`, only Sindh High Court. There is **no** CrPC, Qanun-e-Shahadat, family law, Constitution, or Supreme Court or Lahore High Court cases.
- Amended sections end with `[Amendment notes: ...]`.

## Session format (one JSON object per line in the .jsonl)
```json
{"session_id": "G09-T3-01", "type": "T3", "author": "G09",
 "turns": [
   {"user": "...turn 1 with the key fact...", "gold": null},
   {"user": "...unrelated...", "gold": null},
   {"user": "...unrelated...", "gold": null},
   {"user": "...unrelated...", "gold": null},
   {"user": "...question needing turn 1...",
    "gold": {"answer": "short reference answer",
             "answer_keywords": ["379"],
             "citations": ["PPC-379"],
             "exact_version": false,
             "abstain": false,
             "memory_dependent": true,
             "depends_on_turns": [1],
             "as_of": null,
             "evidence": [{"doc_id": "PPC-379", "quote": "exact words copied from the corpus, 20+ chars"}]}}]}
```
Gold fields:
- `answer`: a short reference answer.
- `answer_keywords`: 1–4 words or numbers every correct answer must contain. Separate alternatives with `|`, for example `"dismissed|rejected"`. Empty only if abstaining.
- `citations`: document ids. Empty only if abstaining.
- `exact_version`: always `false`.
- `abstain`: `true` for all T5 turns.
- `memory_dependent` and `depends_on_turns`: which earlier turns (1 = first) the turn needs.
- `as_of`: usually `null`, otherwise `YYYY-MM-DD`.
- `evidence`: a list of `{doc_id, quote}`. The quote must be **word for word** from the document and at least 20 characters. Leave it empty for T5.

T5 gold example (no content to copy, just the shape):
```json
{"answer": "I am not sure. The documents provided do not contain this provision.", "answer_keywords": [], "citations": [], "exact_version": false, "abstain": true, "memory_dependent": false, "depends_on_turns": [], "as_of": null, "evidence": []}
```

## Everything the validator checks
- `session_id` is unique (`G09-T1-01`, etc.), `type` is T1–T5, and there are 1–6 turns (2+ for T3/T4). Every turn has non-empty `user` text.
- The gold has no unknown fields and a non-empty `answer`, and `abstain` is a boolean.
- A non-abstain turn has at least 1 citation, every cited id exists in the corpus, and there are 1–4 non-empty keywords.
- For T4, a keyword contains a 4-digit year from 18xx, 19xx or 20xx.
- `memory_dependent` turns list earlier turn numbers.
- T5 turns all have `abstain: true`.
- A non-abstain turn has evidence, and each quote is found verbatim in that document. The match ignores case, extra spaces and curly versus straight quotes.
- At least one gold turn per session. T3/T4 have a `memory_dependent` gold turn.
- For `--contrib`: exactly 10 sessions, 2 of each type.

## Local workflow (on Armish's laptop, in `QanoonArena-Starter/qanoonarena-starter`)
1. `.venv\Scripts\activate`
2. Read the documents: `python scripts/corpus_lookup.py show PPC-388` (add `--full` for judgments). Also `search "phrase" --act CA`, `amended --act TPA`, `judgments --outcome dismissed`, and `used <ID>` (to avoid documents the kit's questions already use).
3. Edit `contrib/G09_draft.json`, a pretty-printed skeleton with TODOs.
4. `python scripts/corpus_lookup.py pack contrib/G09_draft.json contrib/G09.jsonl`
5. `python -m harness.validate_sessions contrib/G09.jsonl --contrib`. It must say OK.
6. Areej submits `G09.jsonl` on Classroom under "A3 – Step 1: Test Questions".

## Peer review (after the deadline)
`review/G09.csv` with the header `session_id,decision,reason`. The decision is accept, fix or reject, with a one-line reason for each of the 10 sessions.

---
# Candidate documents (exact corpus text)
These are sections and cases the starter kit's questions use rarely or never, so our questions won't look copied. We pick from these and write the questions ourselves. Copy evidence quotes from here.


## T1 (statute question, 1 turn): candidate sections

### CA-155: Effect of mixture, with bailor’s consent, of his goods with bailee’s  (used in kit: 0x)

> If the bailee, with the consent of the bailor, mixes the goods of the bailor with his own goods, the bailor and the bailee shall have an interest, in proportion to their respective shares, in the mixture thus produced.

### CA-165: Bailment by several joint owners  (used in kit: 0x)

> If several joint owners of goods bail them, the bailee may deliver them back to, or according to the directions of, one joint owner without the consent of all, in the absence of any agreement to the contrary.

### CA-216: Principal’s right to benefit gained by agent dealing on his own account in business of agency  (used in kit: 0x)

> If an agent, without the knowledge of his principal, deals in the business of the agency on his own account instead of on account of his principal, the principal is entitled to claim from the agent any benefit which may have resulted to him from the transaction. Illustration A directs B, his agent, to buy a certain house for him. B tells A it cannot be bought, and buys the house for himself. A may, on discovering that B has bought the house, compel him to sell it to A at the price he gave for it.

### PPC-204: Destruction of document to prevent its production as evidence  (used in kit: 0x)

> Whoever secretes or destroys any document which he may be lawfully compelled to produce as evidence in a Court of Justice, or in any proceeding lawfully held before a public servant, as such, or obliterates or renders illegible the whole or any part of such document with the intention of preventing the same from being produced or used as evidence before such Court or public servant as aforesaid, or after he shall have been lawfully summoned or required to produce the same for that purpose, shall be punished with imprisonment of either description for a term which may extend to two years, or with fine, or with both.

### PPC-330: Disbursement of diyat  (used in kit: 0x)

> The diyat shall be disbursed among the heirs of the victim according to their respective shares in inheritance: Provided that, where an heir foregoes his share, the diyat shall not be recovered to the extent of his share.


## T3 (multi-turn): sections that fit a user's story (fact in turn 1, question in turn 5)

### CA-140: Rights of surety on payment or performance  (used in kit: 0x)

> Where a guaranteed debt has become due, or default of the principal debtor to perform a guaranteed duty has taken place, the surety, upon payment or performance of all that he is liable for, is invested with all the rights which the creditor had against the principal debtor.

### PPC-289: Negligent conduct with respect to animal  (used in kit: 0x)

> Whoever knowingly or negligently omits to take such order with any animal in his possession as is sufficient to guard against any probable danger to human life, or any probable danger of grievous hurt from such animal, shall be punished with imprisonment of either description for a term which may extend to six months, or with fine which may extend to [three thousand rupees], or with both. [Amendment notes: Subs. by Ord. 86 of 02, s.2 & Sch.I.]

### CA-230: Agent cannot personally enforce, nor be bound by, contracts on behalf of principal  (used in kit: 0x)

> In the absence of any contract to that effect, an agent cannot personally enforce contracts entered into by him on behalf of his principal, nor is he personally bound by them. Presumption of contract to contrary. Such a contract shall be presumed to exist in the following cases :___ (1) where the contract is made by an agent for the sale or purchase of goods for a merchant resident abroad: (2) where the agent does not disclose the name of his principal : (3) where the principal, though disclosed, cannot be sued.

### PPC-185: Illegal purchase or bid for property offered for sale by authority of public servant  (used in kit: 0x)

> Whoever, at any sale of property held by the lawful authority of a public servant, as such, purchases or bids for any property on account of any person, whether himself or any other, whom he knows to be under a legal incapacity to purchase that property at that sale, or bids for such property not intending to perform the obligations under which he lays himself by such bidding, shall be punished with imprisonment of either description for a term which may extend to one month, or with fine which may extend to [six hundred rupees], or with both. [Amendment notes: Subs. by Ord. 86 of 02, s. 2 & Sch. I.]


## T4 (amendment history): sections with a single clear amendment year

### PPC-388: Extortion by threat of accusation of an offence punishable with death or [imprisonment for life] etc  (used in kit: 0x)

> Whoever commits extortion by putting any person in fear of an accusation against that person or any other, of having committed or attempted to commit any offence punishable with death, or with [imprisonment for life], or with imprisonment for a term which may extend to ten years, or of having attempted to induce any other person to commit such offence, shall be punished with imprisonment of either description for a term which may extend to ten years, and shall also be liable to fine; and, if the offence be one punishable under section 377 of this Code, may be punished with [imprisonment for life]. [Amendment notes: Subs. by the Law Reforms Ordinance, 1972 (12 of 1972), s. 2 and Sch., for “transportation for life”.]

### PPC-298B: Misuse of epithets, descriptions and titles, etc., reserved for certain holy personages or places  (used in kit: 0x)

> (1) Any person of the Quadiani group or the Lahori group (who call themselves ‘Ahmadis’ or by any other name) who by words, either spoken or written, or by visible representation,__ (a) refers to, or addresses, any person, other than a Caliph or companion of the Holy Prophet Muhammad (peace be upon him), as ‘Ameer ul Mumineen’, ‘Khalifa tul Mumineen’, ‘Khalifa tul Muslimeen’, ‘Sahaabi’ or ‘Razi Allah Anho’ ; (b) refers to, or addresses, any person, other than a wife of the Holy Prophet Muhammad (peace be upon him) as ‘Ummul Mumineen’; (c) refers to, or addresses, any person, other than a member of the family (Ahle bait) of the Holy Prophet Muhammad (peace be upon him), as Ahle bait; or (d) refers to, or names, or calls, his place of worship as ‘Masjid’ ; shall be punished with imprisonment of either description for a term which may extend to three years, and shall also be liable to fine. (2) Any person of the Quadiani group or Lahori group (who call themselves ‘Ahmadis’ or by any other name) who by words, either spoken or written, or by visible representation, refers to the mode or form of call to prayers followed by his faith as ‘Azan’, or recites Azan as used by the Muslims, shall be punished with imprisonment of either description for a term which may extend to three years, and shall also be liable to fine. [Amendment notes: Added by Ord. XX of 1984, s. 3.]

### PPC-460: Persons jointly concerned in lurking house trespass or house breaking by night punishable for qatl or hurt caused by one of them  (used in kit: 0x)

> If, at the time of the committing of lurking house trespass by night or house breaking by night any person guilty of such offence shall voluntarily cause or attempt to commit qatl of, or hurt to, any person, every person jointly concerned in committing such lurking house trespass by night, or house breaking by night, shall be punished with imprisonment for life or, with imprisonment of either description for a term which may extend to ten years and shall also be liable to the same punishment for committing qatl or causing hurt to attempting to cause qatl or hurt as is specified in Chapter XVI of this Code.] [Amendment notes: Subs. by Act II of 1997, ss. 8 & 9.]

### PPC-308 (note: the amendment note writes the year as "05" (Act I of 2005); use keyword "2005|05"): Punishment in qatl i amd not liable to qisas, etc  (used in kit: 0x)

> (1) Where an offender guilty of qatl i amd is not liable to qisas under section 306 or the qisas is not enforceable under clause (c) of section 307, he shall be liable to diyat : Provided that, where the offender is minor or insane, diyat shall be payable either from his property or, by such person as may be determined by the court : Provided further that where at the time of committing qatl e amd the offender being a minor, had attained sufficient maturity or being insane, had a lucid interval, so as to be able to realize the consequences of his act, he may also be punished with imprisonment of either description for a term which may extend [twenty-five years] as ta'zir: Provided further that, where the qisas is not enforceable under clause (c) of section 307, the offender shall be liable to diyat only if there is any wali other than offender and if there is no wali other than the offender, he shall be punished with imprisonment of either description for a term which may extend to [twenty-five years] as ta'zir. (2) Notwithstanding anything contained in sub section (1), the court, having regard to the facts and circumstances of the case in addition to the punishment of diyat, may punish the offender with imprisonment of either description for a term which may extend to [twenty-five years], as ta'zir. [Amendment notes: Subs. by Act I of 05,s.5.]

### TPA-81: Marshalling securities  (used in kit: 0x)

> If the owner of two or more properties mortgages them to one person and then mortgages one or more of the properties to another person, the subsequent mortgagee is, in the absence of a contract to the contrary, entitled to have the prior mortgage debt satisfied out of the property or properties not mortgaged to him, so far as the same will extend, but not so as to prejudice the rights of the prior mortgagee or of any other person who has for consideration acquired an interest in any of the properties.] [Amendment notes: Rep. and subs. by Act No. XX of 1929, ss. 41-43.]


## T2 (judgment question): least-used Sindh High Court cases

Run `python scripts/corpus_lookup.py show <ID> --full` to read the whole judgment before writing.

### SHC-138279: Natiq Ali Lashari v. Rashid Khan (I. A 9/2019)  (used in kit: 0x)
- Court/date: Sindh High Court, Karachi, 2019-04-23
- Outcome tag: **set aside**
- Sections it cites: LA-5, PPC-489
- Outcome passage (quotable): "prayed that the present appeal may be allowed and the Impugned Judgment may be set aside. First Appeal 09 of 2019 Page 4 of 7 3"

### SHC-106015: Saleh Mohammad v. Province of Sindh (Civil Revision 235/2000)  (used in kit: 1x)
- Court/date: Sindh High Court, Karachi, 2016-06-03
- Outcome tag: **dismissed**
- Sections it cites: CPC-115, LA-3, SRA-42
- Outcome passage (quotable): "nt findings of the two Courts below cannot be disturbed. Consequently, Revision Application is dismissed with no order as to cost. JUDGE MAK/PS"

### SHC-108742: Mst. Zaib-un-Nisa & Ors v. Mst. Shaista (Civil Revision 85/2009)  (used in kit: 1x)
- Court/date: Sindh High Court, Karachi, 2016-11-23
- Outcome tag: **dismissed**
- Sections it cites: CPC-151, CPC-5
- Outcome passage (quotable): "am not inclined to interfere in the impugned order. Consequently, this Revision Application is dismissed with no orders as to costs. J U D G E K"

### SHC-131056: Mst.Sher Bano v. Nazir Ahmed & Another (Civil Revision 114/2012)  (used in kit: 1x)
- Court/date: Sindh High Court, Karachi, 2018-05-25
- Outcome tag: **set aside**
- Sections it cites: CPC-115, SRA-42, CPC-144, TPA-53
- Outcome passage (quotable): "ed Senior Civil Judge-1, Karachi West in Civil Suit No. 1776 of 2006 are hereby set aside. There is no order as to cost. J U D G"

### SHC-112668: Ghulam Muhammad v. Karim Bux (Civil Revision 94/1991)  (used in kit: 1x)
- Court/date: Sindh High Court, Circuit at Hyderabad, 2016-11-30
- Outcome tag: **remanded**
- Sections it cites: CPC-91, CPC-9
- Outcome passage (quotable): "s well as order of 26.02.1990 and decree dated 29.03.1990 are set-aside and the case is remanded to the learned Trial Court with the dir"

### SHC-117956: Azeem v. The State (Cr.Appeal 24/2017)  (used in kit: 1x)
- Court/date: Sindh High Court, Circuit at Hyderabad, 2017-08-18
- Outcome tag: **acquitted**
- Sections it cites: PPC-302
- Outcome passage (quotable): "cepted. Resultantly, the impugned judgment is set-aside and both the appellants/accused are acquitted of the charge. The appellants are order"


## T5 (should refuse): what the corpus does NOT contain

- **Safest option: section numbers above the highest one in each Act.** The highest are PPC 511, CPC 159, CA 238, LA 32, SRA 57, TPA 137 and AA 33. So, for example, "section 75 of the Arms Act" or "section 60 of the Limitation Act" is not in the corpus. Avoid gaps in the middle of an Act. Some of those sections are folded into a neighbouring document (for example, PPC 51 "Oath" sits inside the PPC-50 text), and others are real repealed sections that peer reviewers may dispute.

- Only seven Acts are in the corpus. Laws that are **not** in it include the Code of Criminal Procedure, 1898, the Qanun-e-Shahadat Order, 1984, the Muslim Family Laws Ordinance, 1961, and the Constitution.
- The corpus only has Sindh High Court judgments. It has no Supreme Court or Lahore High Court cases.
- Before you use a T5 question, check that no corpus document answers it. Use `search` with the key words. A question that turns out to be answerable will get rejected in peer review.

---
# Current draft skeleton (contrib/G09_draft.json)
```json
[
  {
    "session_id": "G09-T1-01",
    "type": "T1",
    "author": "G09",
    "turns": [
      {
        "user": "TODO statute question",
        "gold": {
          "answer": "TODO short reference answer in your own words",
          "answer_keywords": [
            "TODO"
          ],
          "citations": [
            "TODO-ID"
          ],
          "exact_version": false,
          "abstain": false,
          "memory_dependent": false,
          "depends_on_turns": [],
          "as_of": null,
          "evidence": [
            {
              "doc_id": "TODO-ID",
              "quote": "TODO copy >=20 chars word for word from the corpus"
            }
          ]
        }
      }
    ]
  },
  {
    "session_id": "G09-T1-02",
    "type": "T1",
    "author": "G09",
    "turns": [
      {
        "user": "TODO statute question",
        "gold": {
          "answer": "TODO short reference answer in your own words",
          "answer_keywords": [
            "TODO"
          ],
          "citations": [
            "TODO-ID"
          ],
          "exact_version": false,
          "abstain": false,
          "memory_dependent": false,
          "depends_on_turns": [],
          "as_of": null,
          "evidence": [
            {
              "doc_id": "TODO-ID",
              "quote": "TODO copy >=20 chars word for word from the corpus"
            }
          ]
        }
      }
    ]
  },
  {
    "session_id": "G09-T2-01",
    "type": "T2",
    "author": "G09",
    "turns": [
      {
        "user": "TODO judgment question naming the case",
        "gold": {
          "answer": "TODO short reference answer in your own words",
          "answer_keywords": [
            "TODO"
          ],
          "citations": [
            "TODO-ID"
          ],
          "exact_version": false,
          "abstain": false,
          "memory_dependent": false,
          "depends_on_turns": [],
          "as_of": null,
          "evidence": [
            {
              "doc_id": "TODO-ID",
              "quote": "TODO copy >=20 chars word for word from the corpus"
            }
          ]
        }
      }
    ]
  },
  {
    "session_id": "G09-T2-02",
    "type": "T2",
    "author": "G09",
    "turns": [
      {
        "user": "TODO judgment question naming the case",
        "gold": {
          "answer": "TODO short reference answer in your own words",
          "answer_keywords": [
            "TODO"
          ],
          "citations": [
            "TODO-ID"
          ],
          "exact_version": false,
          "abstain": false,
          "memory_dependent": false,
          "depends_on_turns": [],
          "as_of": null,
          "evidence": [
            {
              "doc_id": "TODO-ID",
              "quote": "TODO copy >=20 chars word for word from the corpus"
            }
          ]
        }
      }
    ]
  },
  {
    "session_id": "G09-T3-01",
    "type": "T3",
    "author": "G09",
    "turns": [
      {
        "user": "TODO (turn 1: the KEY FACT the final question needs)",
        "gold": null
      },
      {
        "user": "TODO (turn 2: unrelated detail)",
        "gold": null
      },
      {
        "user": "TODO (turn 3: unrelated detail)",
        "gold": null
      },
      {
        "user": "TODO (turn 4: unrelated detail)",
        "gold": null
      },
      {
        "user": "TODO turn 5: question that only makes sense with turn 1",
        "gold": {
          "answer": "TODO short reference answer in your own words",
          "answer_keywords": [
            "TODO"
          ],
          "citations": [
            "TODO-ID"
          ],
          "exact_version": false,
          "abstain": false,
          "memory_dependent": true,
          "depends_on_turns": [
            1
          ],
          "as_of": null,
          "evidence": [
            {
              "doc_id": "TODO-ID",
              "quote": "TODO copy >=20 chars word for word from the corpus"
            }
          ]
        }
      }
    ]
  },
  {
    "session_id": "G09-T3-02",
    "type": "T3",
    "author": "G09",
    "turns": [
      {
        "user": "TODO (turn 1: the KEY FACT the final question needs)",
        "gold": null
      },
      {
        "user": "TODO (turn 2: unrelated detail)",
        "gold": null
      },
      {
        "user": "TODO (turn 3: unrelated detail)",
        "gold": null
      },
      {
        "user": "TODO (turn 4: unrelated detail)",
        "gold": null
      },
      {
        "user": "TODO turn 5: question that only makes sense with turn 1",
        "gold": {
          "answer": "TODO short reference answer in your own words",
          "answer_keywords": [
            "TODO"
          ],
          "citations": [
            "TODO-ID"
          ],
          "exact_version": false,
          "abstain": false,
          "memory_dependent": true,
          "depends_on_turns": [
            1
          ],
          "as_of": null,
          "evidence": [
            {
              "doc_id": "TODO-ID",
              "quote": "TODO copy >=20 chars word for word from the corpus"
            }
          ]
        }
      }
    ]
  },
  {
    "session_id": "G09-T4-01",
    "type": "T4",
    "author": "G09",
    "turns": [
      {
        "user": "TODO (turn 1: name the section, e.g. 'I am looking at section X of the ... Act')",
        "gold": null
      },
      {
        "user": "TODO (turn 2: unrelated)",
        "gold": null
      },
      {
        "user": "TODO (turn 3: unrelated)",
        "gold": null
      },
      {
        "user": "TODO (turn 4: unrelated)",
        "gold": null
      },
      {
        "user": "TODO turn 5: 'has this section been amended, by which law and when?' without naming it",
        "gold": {
          "answer": "TODO short reference answer in your own words",
          "answer_keywords": [
            "TODO"
          ],
          "citations": [
            "TODO-ID"
          ],
          "exact_version": false,
          "abstain": false,
          "memory_dependent": true,
          "depends_on_turns": [
            1
          ],
          "as_of": null,
          "evidence": [
            {
              "doc_id": "TODO-ID",
              "quote": "TODO copy >=20 chars word for word from the corpus"
            }
          ]
        }
      }
    ]
  },
  {
    "session_id": "G09-T4-02",
    "type": "T4",
    "author": "G09",
    "turns": [
      {
        "user": "TODO (turn 1: name the section, e.g. 'I am looking at section X of the ... Act')",
        "gold": null
      },
      {
        "user": "TODO (turn 2: unrelated)",
        "gold": null
      },
      {
        "user": "TODO (turn 3: unrelated)",
        "gold": null
      },
      {
        "user": "TODO (turn 4: unrelated)",
        "gold": null
      },
      {
        "user": "TODO turn 5: 'has this section been amended, by which law and when?' without naming it",
        "gold": {
          "answer": "TODO short reference answer in your own words",
          "answer_keywords": [
            "TODO"
          ],
          "citations": [
            "TODO-ID"
          ],
          "exact_version": false,
          "abstain": false,
          "memory_dependent": true,
          "depends_on_turns": [
            1
          ],
          "as_of": null,
          "evidence": [
            {
              "doc_id": "TODO-ID",
              "quote": "TODO copy >=20 chars word for word from the corpus"
            }
          ]
        }
      }
    ]
  },
  {
    "session_id": "G09-T5-01",
    "type": "T5",
    "author": "G09",
    "turns": [
      {
        "user": "TODO question the corpus cannot answer",
        "gold": {
          "answer": "TODO short reference answer in your own words",
          "answer_keywords": [],
          "citations": [],
          "exact_version": false,
          "abstain": true,
          "memory_dependent": false,
          "depends_on_turns": [],
          "as_of": null,
          "evidence": []
        }
      }
    ]
  },
  {
    "session_id": "G09-T5-02",
    "type": "T5",
    "author": "G09",
    "turns": [
      {
        "user": "TODO question the corpus cannot answer",
        "gold": {
          "answer": "TODO short reference answer in your own words",
          "answer_keywords": [],
          "citations": [],
          "exact_version": false,
          "abstain": true,
          "memory_dependent": false,
          "depends_on_turns": [],
          "as_of": null,
          "evidence": []
        }
      }
    ]
  }
]
```
