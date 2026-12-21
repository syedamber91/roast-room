# Council SPEC v0 (2026-12-21)

Advice only. Owner decides. Never changes a rulebook threshold or a verdict. Kite read-only, no trades. Paraphrase only: no book text, no `provenance.quote`.
Owner answers captured in `brainstorms/2026-12-21-council-purpose.md` (gitignored).

## Purpose
Review: is the data we pulled enough to say "these companies are worth investing in", and which book concept is backed by evidence and which is not.

## (a) Output per run
- Per company: SUPPORTED / NOT SUPPORTED / NOT ENOUGH EVIDENCE + reasons. No ranking.
- One page "what to aim for".
- Book-backing matrix: essence point x {Parag, Dhandho, data, n verdicts using it}.

## (b) Who enters
- Code builds the list, never the council. Ladder CANDIDATEs with measured book columns + 4 controls (WATCH or book-fit CONFLICTS; picked by seeded deterministic rule).
- Cap 8 companies per run; more = more runs. CANDIDATE count for 2026-08-30 UNCHECKED (48 is from the stock-level pass doc).

## (c) What the council sees
- Packet per company <=600 chars, built by code on the VPS: ladder verdict + gates; 6 columns (steady earnings, price vs own P/E history, cash-flow label, sales vs economy, ROCE level, v23 book-fit); MISSING list; pointers (file, field).
- Raw: pointers + code-derived counts only (announcements in window, transcript present Y/N, page present Y/N). Members are told "raw not read by you".
- Guard cap for council prompts: 12000 chars (was 6000; 10000 in the owner grill, raised because essence list 5117 + 8 packets 4800 + question does not fit 10000; owner to confirm). Packet files committed under docs/council/results/<run>/ so Opus reads them read-only. Raw pages are not in the cloud.
- Column names in book_company_read: UNCHECKED, read at build.

## (d) Book backing (strict)
Each reason carries exactly one tag:
- `BOOK:<essence #> <item id>` (flag BOTH / ONE BOOK / OPPOSITE from `docs/council/inputs/book-essence-2026-12-21.md`)
- `DATA-ONLY`
- `UNBACKED`
Code rejects a reason whose item id is not in the essence file. Data-testable points: 1, 3, 5, 6, 7, 15. Behaviour/portfolio (no company test): 2, 9, 11-13, 16, 17. No data: 4, 10. (Planner numbers, UNCHECKED.)

## (e) Consent
SUPPORTED / NOT SUPPORTED only if >=3 of 4 valid members agree AND Opus concurs. Else NOT ENOUGH EVIDENCE. <3 valid members = no consent. Dissent recorded by seat label. Failed members counted and named.

## (f)(g) Fixed LIMITS block (code prepends to every prompt; test enforces)
1 Bars are ours; a failed bar is not a wrong book. 2 Some labels are base-rate-only. 3 Universe = survivor-only NIFTY500 as of 2026-08-30. 4 Per-company tables not yet in claims DB. 5 Missing: tangible book, cash, holdco stakes, FCF level vs market cap, 13-week drop, dated news, management quality. 6 Gate v2 = two graders = one opinion. 7 Advice only; no buy/sell/hold; Kite read-only; no threshold or verdict change. 8 Every claim cites a packet field or essence id, else UNCHECKED.

## Pipeline (from design v0, unchanged)
4 seats (nemotron-3-super, qwen4-35b-a3b, deepseek-v4.1-flash, gemma-4-31b-it; status UNCHECKED until the model check). S1 answer, S2 anonymous rank of the OTHER 3 (per-ranker shuffle, exact-permutation parse, no re-prompt), chairman = Opus via parent, sees no model names. Budget 8 NVIDIA calls, cap 24 HTTP attempts, 0 Opus in the job.
Note for S1/S2 with packets: 8 companies per answer means longer replies; S1 max_tokens 2000 may be too small. UNCHECKED, decide at build (budget stays 8 calls).

## Build order (fake tests only, no network)
guard -> limits block -> packet builder (pure, takes rows) -> anonymise -> rank_parse + consent -> budget -> runner -> soic_run.sh job `council` -> docs.
