---
name: data-council
description: Use only when the owner asks for the DATA COUNCIL, a review of whether pulled company data supports "these companies are worth investing in", or which book concept (Parag, Dhandho) has concrete backing. Not for a founder's business decision (that is /roast-room). Runs on free NVIDIA models plus one Opus chairman call. Advice only, never a buy/sell/hold.
argument-hint: "run <question-id> | chairman <question-id> | explain"
---

## What this is (and is not)

A second skill beside `/roast-room`, NOT a mode of it. Roast Room = named persona seats debating ONE founder decision. Data council = 4 anonymous free NVIDIA models reviewing evidence packets, then one Opus chairman. Read `references/VS-ROAST-ROOM.md` first when unsure which to use. Never mix: do not seat Roast Room personas here, do not feed this output to them as fact.

Spec: `references/SPEC.md`. Chairman prompt: `references/CHAIRMAN-PROMPT.md`. Essence list: `references/book-essence.md`.

**Old parts (2026-12-22):** this skill does not yet use the per-company evidence files, the number checker or the point checks built in soic-case-study. A run here may not match the newest code there.

## Steps

1. **Question** lives in `questions/<id>.md` (optional `<id>.rows.json` = per-company rows, see SPEC section c). A line `ITEMS: P1,P2,...` lists the items to judge. Pilot: `questions/q-books-essence-01.md`.
2. **Guard** runs first, offline: refuses a prompt over 12000 chars, a secret pattern, a quote over 25 words, or a 12-word overlap with a licensed quote (needs `--rulebook-dir`; blank = skipped and said out loud). Refused = 0 NVIDIA calls.
3. **Run** (VPS, owner typed yes with the exact call count): `python3 scripts/council_run.py --qid <id> --out results/<id> --rulebook-dir <soic-ladder>/rulebook`. About 8-10 NVIDIA calls (4 answer, up to 2 backfills, up to 4 anonymous rank); hard cap 12 calls, 36 HTTP tries. Key from env or `$SOIC_ROOT/.env`, never printed. In soic-ladder the same code runs as job `council`.
4. **Chairman** (Opus, ONE read-only Agent call, `model: "opus"`): feed ONLY `results/<id>/chairman_input.json` and the question, with the prompt in `references/CHAIRMAN-PROMPT.md`. Save the page as `results/<id>/collation.md`.
5. **Report** to the owner: the one page, plus counts (S1 n/4, S2 n/n, failures named). Short sentences.

## Hard rules

- Needs the owner's typed yes before any NVIDIA call and before the Opus call. Say the exact call count.
- Advice only. Never buy/sell/hold. Never changes a rulebook threshold or a verdict. Kite stays read-only.
- No book text, no `provenance.quote`. Item ids and paraphrase only.
- Failures (empty, error, unparseable) are counted and named, never dropped.
- `results/` is git-ignored: per-company packets and answers stay off this public repo unless the owner lifts that.

## Tests

`cd .claude/skills/data-council/scripts && python3 -m pytest tests -q` (fake calls, no network).
