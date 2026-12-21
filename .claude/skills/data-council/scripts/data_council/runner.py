"""Run S1 (answer) and S2 (anonymous rank). call_fn(model, prompt, max_tokens) -> (text or None, reason).
No network here: the caller supplies call_fn. The Opus chairman is NOT in this package."""
from concurrent.futures import ThreadPoolExecutor

from .anonymise import chairman_view, rank_view
from .budget import Budget, BudgetExceeded
from .consent import member_consent
from .limits import with_limits
from .rank_parse import parse_ranking, parse_verdicts

S1_FORMAT = ("For EACH item (a company packet or an essence point) give ONE line: SYMBOL | VERDICT | TAG | reason (<=40 words).\n"
             "VERDICT = SUPPORTED, NOT SUPPORTED or NOT ENOUGH EVIDENCE.\n"
             "TAG = 'BOOK:<essence #> <item id>' or DATA-ONLY or UNBACKED. Use only item ids from the essence list.")
S2_FORMAT = ("Score each answer 1-5 on: uses only given ids, answers the question, flags unknowns.\n"
             "Then a last block: the line FINAL RANKING: then lines '1. X2' ... best to worst. Labels only.")


def _ask(call_fn, budget, model, prompt, max_tokens, stage):
    try:
        budget.take_call()
    except BudgetExceeded:
        return None, {"model": model, "stage": stage, "reason": "cap"}
    try:
        text, reason = call_fn(model, prompt, max_tokens)
    except BudgetExceeded:
        return None, {"model": model, "stage": stage, "reason": "attempt cap"}
    if not text or not text.strip():
        return None, {"model": model, "stage": stage, "reason": reason or "empty"}
    return text, None


def precheck(seats, call_fn, budget, tokens=200):
    """Seat health: ONE cheap call per seat before a run. Returns (healthy seats in order, failures named)."""
    def one(m):
        text, fail = _ask(call_fn, budget, m, "Reply with exactly the single word: READY", tokens, "precheck")
        if fail:
            return m, fail
        if "READY" not in text.upper():
            return m, {"model": m, "stage": "precheck", "reason": "no READY in reply"}
        return m, None
    with ThreadPoolExecutor(max_workers=len(seats)) as ex:
        res = list(ex.map(one, seats))
    return [m for m, f in res if not f], [f for m, f in res if f]


def run_council(question, symbols, known_ids, seats, call_fn, budget=None, seed="0",
                s1_tokens=2000, s2_tokens=1500):
    budget = budget or Budget()
    failures = []
    p1 = with_limits(question + "\n\n" + S1_FORMAT)
    with ThreadPoolExecutor(max_workers=len(seats)) as ex:
        r1 = list(ex.map(lambda m: _ask(call_fn, budget, m, p1, s1_tokens, "S1"), seats))
    answers, verdicts, v_problems = {}, {}, {}
    for m, (text, fail) in zip(seats, r1):
        if fail:
            failures.append(fail)
            continue
        answers[m] = text
        verdicts[m], v_problems[m] = parse_verdicts(text, symbols, known_ids)
    out = {"status": "OK", "seats": list(seats), "answers": answers, "verdicts": verdicts,
           "verdict_problems": v_problems, "rankings": {}, "label_maps": {}, "failures": failures}
    if len(answers) < 2:
        out["status"] = "FAILED: fewer than 2 S1 answers"
        out.update(_counts(budget, failures, seats, answers, {}))
        return out

    def rank(m):
        view, lmap = rank_view(answers, m, seed)
        body = "\n\n".join(f"{lab}:\n{txt}" for lab, txt in view)
        p2 = with_limits(f"Question:\n{question}\n\nAnswers (anonymous):\n{body}\n\n{S2_FORMAT}")
        text, fail = _ask(call_fn, budget, m, p2, s2_tokens, "S2")
        if fail:
            return m, lmap, None, fail
        order = parse_ranking(text, list(lmap))
        if order is None:
            return m, lmap, None, {"model": m, "stage": "S2", "reason": "unparseable ranking"}
        return m, lmap, order, None

    with ThreadPoolExecutor(max_workers=len(answers)) as ex:
        for m, lmap, order, fail in ex.map(rank, list(answers)):
            out["label_maps"][m] = lmap
            if fail:
                failures.append(fail)
            else:
                out["rankings"][m] = [lmap[x] for x in order]
    out["mean_rank"] = _mean_rank(out["rankings"])
    out["consent"] = {s: member_consent({m: v for m, v in verdicts.items() if v}, s) for s in symbols}
    out.update(_counts(budget, failures, seats, answers, out["rankings"]))
    return out


def _mean_rank(rankings):
    pos = {}
    for order in rankings.values():
        for i, model in enumerate(order, 1):
            pos.setdefault(model, []).append(i)
    return {m: round(sum(v) / len(v), 2) for m, v in pos.items()}


def _counts(budget, failures, seats, answers, rankings):
    return {"s1_ok": f"{len(answers)}/{len(seats)}", "s2_ok": f"{len(rankings)}/{len(answers)}",
            "calls": budget.calls, "http_attempts": budget.attempts, "failures": failures}


def chairman_input(members, seed="0"):
    """Anonymised view for Opus: no model names on answers; failed members listed by id (they gave no answer)."""
    view, _ = chairman_view(members["answers"], seed)
    inv = {m: lab for lab, m in chairman_view(members["answers"], seed)[1].items()}
    ranks = {m: [inv[x] for x in order if x in inv] for m, order in members["rankings"].items()}
    return {"answers": [{"label": lab, "text": t} for lab, t in view],
            "rankings_by_anon_ranker": {f"R{i + 1}": r for i, r in enumerate(ranks.values())},
            "mean_rank": {inv[m]: v for m, v in members.get("mean_rank", {}).items() if m in inv},
            "failed_members": [{"model": f["model"], "stage": f["stage"], "reason": f["reason"]}
                               for f in members["failures"]],
            "consent": {sym: dict(c, votes={v: [inv[m] for m in ms if m in inv] for v, ms in c["votes"].items()})
                        for sym, c in members.get("consent", {}).items()}}
