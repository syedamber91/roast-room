"""Consent rule: >=3 of 4 valid members agree (and, later, Opus concurs). Else NOT ENOUGH EVIDENCE."""
from collections import Counter

NEED = 3


def member_consent(per_member, symbol):
    """per_member: {model: {symbol: {verdict,...}}} for VALID members only.
    Returns {verdict, votes {verdict: [models]}, n_valid, note}. Opus concurrence is added by the chairman step."""
    votes = {}
    for m, v in per_member.items():
        if symbol in v:
            votes.setdefault(v[symbol]["verdict"], []).append(m)
    n_valid = sum(len(x) for x in votes.values())
    if n_valid < NEED:
        return {"verdict": "NOT ENOUGH EVIDENCE", "votes": votes, "n_valid": n_valid, "note": "fewer than 3 valid members"}
    top, n = Counter({k: len(v) for k, v in votes.items()}).most_common(1)[0]
    if n >= NEED and top != "NOT ENOUGH EVIDENCE":
        return {"verdict": top, "votes": votes, "n_valid": n_valid, "note": "member consent; Opus must concur"}
    return {"verdict": "NOT ENOUGH EVIDENCE", "votes": votes, "n_valid": n_valid, "note": "split or no 3-of-valid"}
