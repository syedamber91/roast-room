# Data-review council vs Roast Room council: keep them apart (2026-12-21)

Roast Room source read: github.com/syedamber91/roast-room (public), CLAUDE.md, README, roster.json, `.claude/skills/roast-room/SKILL.md`, docs/courtroom-design.md. Read by me today; not re-run.

| | Roast Room council | Data-review council (this repo) |
|---|---|---|
| Job | Debate ONE founder decision ("should I hire / raise / pivot") | Review whether our pulled data supports "these companies are worth investing in", and which book concept has concrete backing |
| Members | Personas: Bezos, Graham, Hormozi, Buffett etc. (12 seats + `council-soic`, `council-analyst`). Each is a Claude sub-agent reasoning like a person from a "brain" built from public work | 4 free NVIDIA models (qwen4, laguna-xs, nemotron lightning, nemotron omni; ids in `scripts/council_run.py`). No persona. Same prompt for all |
| Where it runs | Claude Code, your Claude plan, no API key | VPS job `council` in soic_run.sh, NVIDIA key from `$SOIC_ROOT/.env` |
| Stages | 3 rounds: open, debate (they read each other with names), ratify | S1 answer alone, S2 anonymous rank of the OTHER answers, Opus chairman collates |
| Anonymous? | No. Named seats argue | Yes. Labels shuffled, chairman sees no model names |
| Output | Scored options + verdict.md + PDF | One page: per-item SUPPORTED / NOT SUPPORTED / NOT ENOUGH EVIDENCE, agreed, split, matrix, risks, UNCHECKED |
| Consent | Chair scores and overrides | >=3 of 4 valid members AND Opus; dissent recorded |
| Input | A question the founder types | A code-built packet per company (numbers from our tables) + the essence list. Council never picks from 500 |
| Evidence rule | A seat's words are simulation, never "the person said" | Every reason tagged BOOK:<#> <id> / DATA-ONLY / UNBACKED; bad ids rejected by code |
| Stock call | Stock rating mode: Buy / Wait / Sell | NEVER buy/sell/hold. Advice only; owner decides |
| Data | Public repo, no private data | Per-company packets and answers are git-ignored here (public repo). Book item ids + paraphrase are in `references/book-essence.md` (owner's choice) |

Overlap, so nobody confuses them: Roast Room already has a SOIC seat and an Analyst seat that can rate a stock. That is a persona opinion on one stock. This council checks the DATA behind a list, with named failures and counts.

Rule: do not mix. Do not feed this council's output to Roast Room seats as fact, and do not seat Roast Room personas here. If the owner wants a persona debate on a company this council marked SUPPORTED, that is a separate Roast Room run on the owner's typed ask.

Where it lives (owner chose "everything in Roast Room", 2026-12-21): this skill folder holds the code, prompts, question format, tests and docs. Two things stay outside by design: (1) the VPS routing (`job_council` in soic-ladder's `scripts/soic_run.sh`, its allowed paths and the results PR), which still runs a copy of this code in soic-ladder until the two are reconciled (drift risk: UNCHECKED, no sync tool); (2) `results/` is git-ignored here because this repo is public and packets carry per-company numbers.
