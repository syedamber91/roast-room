"""Parse the ranking block and the verdict lines. Strict: bad shape = None, never guessed."""
import re

VERDICTS = ("SUPPORTED", "NOT SUPPORTED", "NOT ENOUGH EVIDENCE")


def parse_ranking(text, labels):
    """After the last 'FINAL RANKING:' read lines 'N. <label>'. Must be an exact permutation of labels, else None."""
    if not text or "FINAL RANKING:" not in text:
        return None
    block = text.rsplit("FINAL RANKING:", 1)[1]
    got = []
    for line in block.splitlines():  # tolerant of "1. X2", "1) **X2**", "2. Response X1 (worse)"; strict on the final set
        m = re.match(r"^\s*(?:\d+\s*[.)]\s*)?[*_`>\-\s]*(?:Response\s+)?(X\d+|[A-Z])\b", line)
        if m:
            got.append(m.group(1))
    return got if sorted(got) == sorted(labels) else None


def parse_verdicts(text, symbols, known_ids):
    """Lines: SYMBOL | VERDICT | TAG | reason. Returns {symbol: {verdict, tag_kind, reason}} and a list of problems.
    A line with an unknown symbol, bad verdict, or bad tag is a problem and is NOT kept."""
    from .tags import check_tag
    out, problems = {}, []
    for line in text.splitlines():
        if line.count("|") < 3:
            continue
        sym, verdict, tag, reason = [p.strip() for p in line.split("|", 3)]
        if sym not in symbols:
            problems.append(f"unknown symbol {sym}")
        elif verdict not in VERDICTS:
            problems.append(f"{sym}: bad verdict")
        else:
            ok, kind = check_tag(tag, known_ids)
            if not ok:
                problems.append(f"{sym}: bad tag ({kind})")
            else:
                out[sym] = {"verdict": verdict, "tag_kind": kind, "reason": reason[:300]}
    for s in symbols:
        if s not in out:
            problems.append(f"{s}: no valid verdict line")
    return out, problems
