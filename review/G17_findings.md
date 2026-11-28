# Peer review of G17: check results (facts only; the verdicts are ours to write)

**Validator:** `python -m harness.validate_sessions review/G17.jsonl --contrib` → `OK: 10 sessions in review/G17.jsonl are valid.`
So the format is fine, all cited ids exist, and every evidence quote appears word for word in its document.

**Keyword rule:** an answer is marked correct only if it contains *every* keyword as exact text, ignoring case. Separate alternatives with `|`.
**Kit overlap:** whether the same document is already used in `train/dev/smoke/example` questions. This comes from `corpus_lookup.py used`, and from a text-similarity comparison against every kit question.

| Session | Source checked | What the check found | Points to judge |
|---|---|---|---|
| T1-01 | CA-59 "Application of payment, where debt to be discharged is indicated" | The quote is the full opening of s.59 and directly supports the answer. The scenario fits the section exactly (express intimation, payment accepted). Keyword is `59`. | Kit: 1 train T1 ("What is section 59...about?"). The wording is different. |
| T1-02 | TPA-55 "Rights and liabilities of buyer and seller" | Both quotes verified. s.55(1)(a) is the duty to disclose, and the closing line says the omission "is fraudulent". The answer matches. Keywords: `55`, `fraudulent`. | `fraudulent` is the second keyword, so an answer saying "amounts to fraud" would fail. The question does ask "how does it describe" the failure, so that's arguably fair. Kit: 3 train questions on TPA-55. |
| T2-01 | SHC-100015, Syed Kazim Raza v. State, 27-10-2015 | The quote is verified: conviction set aside, remanded to IInd ADJ (East) Karachi, trial to finish within three months, treated as under-trial prisoner, may apply for bail. Corpus outcome tag: **"allowed"**. Keywords: `set aside`, `remand`, `three months`. | All 3 keywords are required. A correct answer saying "sent back" instead of "remand" fails. Kit: 2 train T2 on the same case; one says the outcome is "allowed". G17's question asks a deeper point than "final outcome", so it isn't a copy. |
| T2-02 | SHC-108913, Major Daud H. Baig v. Lt. Col Shaikh Rasheed Maqsood, 08-11-2016 | All 4 quotes verified (Sept 1990 telegram, three days → treated as denial, suit in 1994 → time barred, revision dismissed). Tag: dismissed. Keywords: `1990`, `time barred\|time-barred`, `dismiss`. | Highest similarity to a kit question (0.60, TRN-T2-1125), but that comes from the long case title. The question itself (why the telegram mattered) is different. An answer saying "barred by limitation" would fail the keyword. |
| T3-01 | CA-169 "When finder of thing commonly on sale may sell it" | The quote is verified and the answer is correct. depends_on `[1]`; the fact is in turn 1 and the question in turn 5 (gap OK). | **Memory test is weak.** Turn 5 itself says "sell what I found before it loses its value" and names the Contract Act, which is almost enough to find s.169 without turn 1. The conditions (commonly sold, owner not found, perishing) are in turn 1, though. Kit: 1 train T1 on CA-169. |
| T3-02 | CA-158 "Repayment by bailor of necessary expenses" | The quote is verified and the answer is correct. Turn 1 says paid, and turn 2 **corrects** it to unpaid. depends_on `[1, 2]`. The question is in turn 6, so turn 2 falls outside the baseline's 2-turn window. Keywords: `158`, `bailor\|cousin`. | A strong memory test, and it includes a correction. CA-158 isn't used anywhere in the kit. |
| T4-01 | PPC-510 "Misconduct in public by a drunken person" | Only one amendment note: "Subs. by Act XVIII of 2018,s.2." The answer is correct. Section named in turn 1, question in turn 5. Keywords: `XVIII\|18`, `2018`. | **The kit already has the same question:** TRN-T4-0622 asks for the amendment history of PPC-510, with the same answer (2018). That's a train question, so a fine-tuned model has seen this answer. The `XVIII\|18` keyword is redundant, since "2018" already contains "18". |
| T4-02 | CPC-95 "Compensation for obtaining arrest, attachment or injunction on insufficient grounds" | Only one note: "Subs. by Act XIV of 1994, s.8." The answer is correct. Keywords: `XIV\|14`, `1994`. | **Same issue:** TRN-T4-0323 asks for the amendment history of CPC-95, with the same answer (1994). `14` is loose; it matches any "14". |
| T5-01 | Patent renewal fee for 2026 | No patents law or fee schedule in the corpus: "renewal fee" 0 hits, "patents ordinance" 0. "patent" only appears in SRA-19/54/56 illustrations and "letters patent" in CPC-98/129, none of which gives fees. Truly unanswerable. | The phrase "using only the supplied course documents" hints at refusing, which makes it a little easy. |
| T5-02 | Uncle's unnamed Sindh High Court case "last week" | Not answerable. No identifying details, and the corpus judgments are 2014–2020, so nothing is from "last week". | Tests refusing when information is missing, rather than refusing when the documents lack it. That's still a valid abstain. |

## Quick summary for writing verdicts
- **Clean, no issues found:** T1-01, T3-02, T5-01, T5-02. T1-02 and T2-02 are also clean, apart from minor keyword strictness.
- **Debatable, possible "fix":**
  - **T2-01:** strict 3-keyword set.
  - **T3-01:** the final turn gives away much of the needed fact.
  - **T4-01 and T4-02:** they duplicate train-set T4 questions on the same sections, and have loose roman-numeral keywords.
- **Nothing clearly wrong:** every answer matches the law text, so I'd see no reason to reject.

Write each reason in your own words, specific to the session (which part, and what to change).
