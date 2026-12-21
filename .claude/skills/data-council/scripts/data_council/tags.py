"""Strict reason tags: BOOK:<essence #> <item id> | DATA-ONLY | UNBACKED. Item ids must exist in the essence file."""
import re

ITEM_RE = re.compile(r"\b(CH\d{2}#[a-z]+-\d+)\b")


def essence_ids(essence_text):
    return set(ITEM_RE.findall(essence_text))


def check_tag(tag, known_ids):
    """Returns (ok, kind). kind in BOOK / DATA-ONLY / UNBACKED / BAD."""
    t = tag.strip()
    if t == "DATA-ONLY":
        return True, "DATA-ONLY"
    if t == "UNBACKED":
        return True, "UNBACKED"
    m = re.fullmatch(r"BOOK:(\d{1,2})\s+(CH\d{2}#[a-z]+-\d+)", t)
    if m and m.group(2) in known_ids:
        return True, "BOOK"
    return False, "BAD"
