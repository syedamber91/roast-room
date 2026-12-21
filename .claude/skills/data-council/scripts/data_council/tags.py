"""Strict reason tags: BOOK:<essence #> <item id> [pNN] | DATA-ONLY | UNBACKED.
The item id must exist in the essence file AND belong to the point cited (a miscited point is rejected and named)."""
import re

ITEM_RE = re.compile(r"\b(CH\d{2}#[a-z]+-\d+)\b")
RANGE_RE = re.compile(r"\b(CH\d{2}#[a-z]+)-(\d+)\.\.(\d+)\b")  # e.g. CH08#warning-7..10
POINT_RE = re.compile(r"^(\d{1,2})\.\s", re.M)
TAG_RE = re.compile(r"BOOK:(\d{1,2})\s+(CH\d{2}#[a-z]+-\d+)(?:\.\.\d+)?(?:\s+p\d+(?:-\d+)?)?")  # a range like warning-7..10 cites its first id


def _ids(text):
    out = set(ITEM_RE.findall(text))
    for stem, a, b in RANGE_RE.findall(text):
        out |= {f"{stem}-{n}" for n in range(int(a), int(b) + 1)}
    return out


def essence_ids(essence_text):
    return _ids(essence_text)


def essence_ids_by_point(essence_text):
    """{point number: ids listed under that point} from Part A ('N. ...' lines up to the next number)."""
    part_a = essence_text.split("PART A: BOOK ONLY", 1)[-1].split("AGREE:", 1)[0]
    marks = list(POINT_RE.finditer(part_a))
    out = {}
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(part_a)
        out[int(m.group(1))] = _ids(part_a[m.end():end])
    return out


def check_tag(tag, known):
    """known: a set of ids, or {point: ids}. Returns (ok, kind); kind in BOOK / DATA-ONLY / UNBACKED / or a named failure."""
    t = tag.strip()
    if t == "DATA-ONLY":
        return True, "DATA-ONLY"
    if t == "UNBACKED":
        return True, "UNBACKED"
    m = TAG_RE.fullmatch(t)
    if not m:
        return False, "bad format"
    n, item = int(m.group(1)), m.group(2)
    allids = set().union(*known.values()) if isinstance(known, dict) else known
    if item not in allids:
        return False, "unknown id"
    if isinstance(known, dict) and item not in known.get(n, set()):
        return False, "id not under that point"
    return True, "BOOK"
