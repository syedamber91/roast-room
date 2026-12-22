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
- Column names: resolved, see Data sources.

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

## Data sources (resolved 2026-12-21; read and counted today, not recalled)
- Parag table `book_company_read`: SQLite on branch `claude/parag-company-test-prereg-draft`, `docs/idea/parag-company-test/results/book-company-read.db` (9.6 MB). Counted: 26,716 rows, 500 companies, 80 metrics, all as-of 2026-08-30. Matches the planner numbers.
- Dhandho table: branch `claude/dhandho-company-test-builder`, `docs/idea/dhandho-company-test/results/dhandho-company-read.db` (2.7 MB). Counted: 6,958 rows, 439 companies, 17 metrics, as-of 2026-08-30. Matches.
- Both: same schema, view `book_company_latest`. NOT on main (owner rule). Not in the claims DB. Whether the VPS holds copies: UNCHECKED, and not needed: rows are built offline here by `scripts/council_build_rows.py` and committed as `docs/council/questions/<id>.rows.json` on the run branch.
- Ladder verdict: committed `docs/reports/ladder-table-2026-08-29.csv`: 500 rows = CANDIDATE 48, WATCH 413, INSUFFICIENT 39. All 48 CANDIDATEs are in both book tables. File is dated 08-29, tables 08-30: same snapshot UNCHECKED, said in every question.
- Packet columns (9; real metric names in `src/soic_ladder/council/rows.py`): steady_earnings (p4_class), pe_vs_history (labels_F3 + labels_own_band_position), cashflow_label (labels_F1), sales_vs_economy (v24_l2_class), book_fit (v23_weighted_tier), roce_level (moat_moat_class + moat_roce_median5), mos_band, drawdown_class, operating_years; plus LENDER flag (v23_is_lender; 1 of 48 CANDIDATEs). Measured for the 48 CANDIDATEs: 36 to 48 each (p4_class 36, roce 44, sales_vs_economy 44, mos 47, rest 48).
- Controls (refined from "or" to "and"): ladder WATCH AND book_fit CONFLICTS (28 of 413 WATCH). Role hidden from members.
- Batches: the 48 CANDIDATEs sorted by code, 4 per run = 12 runs (b00..b11), each with 4 controls = 8 packets, 371-408 chars each, prompt about 9.5k chars.
- What the tables say before any model call: of the 48 CANDIDATEs, book_fit FITS 9, IN BETWEEN 31, NOT SCORED 7, CONFLICTS 1; margin-of-safety band >2/3 in 40, NO POSITIVE FCF 7; moat high 40.

## Seats and health (changed 2026-12-21 after model check run 50747942421)
Measured today (6 chat calls + 1 GET): ONLY `qwen/qwen4-35b-a3b` is callable (200, 1.5 s). `nvidia/nemotron-3-super-120b-a12b`, `deepseek-ai/deepseek-v4.1-flash`, `google/gemma-4-31b-it`, `google/diffusiongemma-26b-a4b-it` = 410 end of life. `minimaxai/minimax-m3.1-flash`: listed, read timeout at 180 s. The 4 seats named earlier are dead; there is no default list now.
- **Minimum viable council = 3 distinct healthy models, 4 target.** Below 3: no run, no member calls. With exactly 3 healthy, consent needs all 3 (>=3 of 3), so any single dissent = NOT ENOUGH EVIDENCE: say so in the report.
- **Same model at two temperatures is NOT a member.** Samples of one model share training and blind spots: not independent, cannot count toward consent. Allowed only as a stability check, reported as "1 seat, 2 samples".
- **Seat-health pre-check:** before any run, 1 cheap call per candidate seat ("reply READY", 200 tokens). Dead or silent seats are counted and named (stage `precheck`), the first 4 healthy sit. Budget per run = candidates + 8 calls, 3 HTTP tries per call (e.g. 6 candidates = 14 calls, cap 42 tries). Pre-check results are written to members.json.
- **Finding candidates:** (1) books-graph mode `nvidia-catalog`: 1 GET, 0 chat calls; prints only a sorted list of ids and a count to `docs/reports/books-graph/nvidia-catalog-<as_of>.md`. It does NOT say which are retired (listed is not callable; 2026-08-30 probe vs today shows that). (2) I pick <=8 ids from that list by rule: text instruct models, >=20B, different labs from qwen, not embed/rerank/vision/EOL names. (3) Probe them with the existing `nvidia-model-check` job, companies = that id list: N chat calls, owner typed yes with exact list and N. (4) Job `council` then takes the good ones: `companies=<qid>|seats=<id,id,...>`.
- Fewer than 3 distinct healthy models after the probe: the council is not run. Honest fallback is a single-seat review (qwen alone, labelled "1 model, no consent"), which is a different, weaker product and needs the owner's explicit yes.

## Glossary from trading-repo (added 2026-12-21, owner request)
- Repo `syedamber91/trading-repo` (private): a personal LLM wiki of investing terms. Content is on branch `claude/vigilant-heisenberg-pif8k6` (main holds only a README). Counted: 104 concept pages + 23 source pages; pinned commit 123b34e1. Sources it summarises include Buffett letters, Damodaran packets, Zerodha Varsity, Murphy, Nison. I read 6 of the pages for the glossary, not all 104.
- Used as: a 13-term GLOSSARY block in every prompt (`docs/council/inputs/glossary-2026-12-21.md`, 2097 chars) so all members read terms the same way (moat, margin of safety, intrinsic value, return on capital, owner earnings, P/E vs own history, drawdown, Mr Market, selling and concentration, investor vs trader, free cash flow). Wording is ours, short and plain, written from the pages; the builder copies no wiki text and only checks each page exists at the pinned commit (`scripts/council_build_glossary.py`).
- Prompt size with glossary: pilot 8188 chars, batch 0 11616 chars, cap 12000 (384 left). More terms = fewer packets per run.
- Not done (owner call): the wiki's 104 pages are NOT fed to members; a thin glossary is. Page content is summaries of third-party books and courses, so wholesale feeding to NVIDIA is not advised.
- This public copy takes an optional `--glossary` path and ships none (the file lives in the private soic-ladder repo).

## Seats (set 2026-12-21 from probes 50747942421 and 50751078266; supersedes the earlier list)
- **Primary 4 (distinct labs, 2 NVIDIA max):** `qwen/qwen4-35b-a3b` (Alibaba), `thinkingmachines/inkling-2-small` (Thinking Machines), `poolside/laguna-xs-2.1` (Poolside), `nvidia/nemotron-3.5-lightning-30b-a3b` (NVIDIA). **Reserves:** `thinkingmachines/inkling-2-mini` (same lab as inkling-2-small), `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning` (omni + reasoning; doubt). Reserves are health-checked only if a primary is dead.
- **Failed the probe, not used:** nemotron-3-ultra-550b (400 DEGRADED), glm-5.3-flash and kimi-k3.1-pro (timeouts at 180 s), plus the earlier 410 EOL ids.
- **What the probe proves:** a one-line reply works (0.35 s to 12.6 s). NOT answer quality. Laguna may lean code (UNCHECKED on prose). Three callable ones also return reasoning text (empty-content risk).
- **Consent with 4 healthy seats: unchanged, >=3 of 4 valid AND Opus.** With 3 healthy: 3 of 3.
- **Tokens (reasoning models burn tokens before the answer):** S1 max_tokens 6000, S2 4000, pre-check 1000 (was 200: too small for a reasoning model). Empty content with finish=length is named "length", never silently dropped. Timeout 180 s per call, 3 tries. Prompt 8-12k chars = about 3k input tokens, so not the problem; thinking is. Real answer quality and reasoning burn: UNCHECKED until the first run.
- **Calls per run:** 4 pre-check + 4 S1 + 4 S2 = 12 when all primaries are healthy; 14 if any primary is dead (both reserves are then checked). Hard cap = candidates + 8 calls, 3 tries each (42 tries max). Job ceiling 45 min.

## Flow v2 (2026-12-21, after pilots 1-2; supersedes the pre-check parts above)
- **No pre-check.** It predicted nothing (qwen passed it, then timed out on S1). Dead ids fail S1 and are replaced.
- **S1 with backfill:** top 4 seats answer in parallel. Each failed seat is replaced, in order, by the next reserve (rounds until none fail or reserves run out). Reserves: inkling-2-mini, nemotron-3-nano-omni.
- **S2 only with >=3 answers.** 2 answers = `ADVISORY, NOT CONSENT`: S2 skipped, report shows a side-by-side table, NO Opus verdicts, no chairman input. <2 answers = FAILED.
- **Calls:** S1 4 + backfills (<=2) + S2 (one per answer, <=4) = 8 to 10. Hard cap 10 calls, 30 HTTP tries (3 per call). Advisory run = 4 to 6 calls.
- **Tokens:** S1 16000, S2 16000 (was 6000/4000 + a lightning override). Reasoning models spent 5k-8k tokens before any content; both `length` stops had 0 content chars. Risk: longer generations vs the 180 s non-streaming read timeout (UNCHECKED; streaming not built).
- **S1 prompt:** two worked FORMAT examples (placeholder `<SYMBOL>`, a real essence id), the rejected forms named (`BOOK:D 1`, `BOOK:3` with no id, `UNCHECKED`, an id from another point), and "no invented numbers or thresholds".
- **Log:** call_log now has `secs` per call (all tries).

## Flow v3 (2026-12-21, owner "yes council fixes"; supersedes seat and call numbers above)
- **Seats now:** qwen/qwen4-35b-a3b, poolside/laguna-xs-2.1, nvidia/nemotron-3.5-lightning-30b-a3b, nvidia/nemotron-3-nano-omni-30b-a3b-reasoning (2 NVIDIA = the maximum). **Reserves, in order:** thinkingmachines/inkling-2-small, thinkingmachines/inkling-2-mini. Why: inkling-2-small got HTTP 529 in both pilots, so it moved to reserve; omni replaces it (it passed the 1-line probe, has never answered a real prompt: UNCHECKED). Known weak spots: laguna cited no ids in pilot 2 and called a portfolio rule SUPPORTED; lightning invented thresholds.
- **Streaming reads (default ON, `--no-stream` to turn off):** `stream:true`, so the timeout is an IDLE timeout (90 s of silence between chunks) plus a hard 420 s per try (not retried: too slow). HTTP 400/422 on stream falls back to one non-stream read. UNCHECKED whether these models stream; each call_log record has `stream` true/false, `tries`, `secs`, `finish`, `content_chars`, `reasoning_chars`.
- **Call cap 12 logical calls, 36 HTTP tries** (3 per call). Expected 8 to 10 (4 S1 + <=2 backfill + <=4 S2); advisory 4 to 6. Job ceiling 90 min (worst case, never expected).
- **Advisory mode** unchanged: exactly 2 valid answers = ADVISORY, NOT CONSENT, S2 skipped, side-by-side table, no chairman input, no Opus verdicts. <2 = FAILED, exit 1.

## Flow v4 (2026-12-21, parent message after owner "yes council fixes"; overrides v3 where it differs)
- **Streaming is OFF by default** until proven. Turn on with job option `stream=1` (script flag `--stream`): idle timeout 90 s between chunks + 420 s hard per try; HTTP 400/422 falls back to a normal read. Default read = ONE 300 s read per try (was 180 s), 3 tries, backoff 5 s then 20 s.
- **Wall clock:** `DEADLINE_SECS` = 40 min. No call starts and no read waits past it (each read timeout is clipped to the time left); calls cut off are named `deadline` in failures. Job ceiling stays 45 min. Worst case without the deadline would be 3 x 300 s + 25 s = 925 s per call, x up to 3 S1 rounds + S2 = about 62 min: the deadline is what keeps 45 true. A run that hits it ends as FAILED or ADVISORY with the reasons named, not silently.
- **Stream probe:** job string `council` with `companies=stream-probe|seats=<one model id>` makes ONE streamed call (hard cap 1 call, 3 tries, 5 min), writes `docs/council/results/stream-probe/probe.json` (stream_worked, secs, tries, finish, reply head). No question, no Opus.
- **Seats and reserves:** as v3 (qwen, laguna, lightning, omni; reserves inkling-2-small, inkling-2-mini). Job ceiling back to 45.

## Pipeline (from design v0, unchanged)
Seats: see "Seats and health" (4 target, 3 minimum, health pre-check). S1 answer, S2 anonymous rank of the OTHER 3 (per-ranker shuffle, exact-permutation parse, no re-prompt), chairman = Opus via parent, sees no model names. Budget 8 NVIDIA calls, cap 24 HTTP attempts, 0 Opus in the job.
Note for S1/S2 with packets: 8 companies per answer means longer replies; S1 max_tokens 2000 may be too small. UNCHECKED, decide at build (budget stays 8 calls).

## Build order (fake tests only, no network)
guard -> limits block -> packet builder (pure, takes rows) -> anonymise -> rank_parse + consent -> budget -> runner -> soic_run.sh job `council` -> docs.
