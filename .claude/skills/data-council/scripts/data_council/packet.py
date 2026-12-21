"""Evidence packet per company (<=600 chars) and the code-built shortlist. Pure: takes row dicts."""
import random

MAX_PACKET = 600
COLUMNS = ["steady_earnings", "pe_vs_history", "cashflow_label", "sales_vs_economy", "roce_level", "book_fit"]
MISSING = "tangible book, cash, holdco, FCF/mcap, 13wk drop, news, mgmt"


def build_packet(row):
    """row: dict with symbol, ladder_verdict, gates (str), the 6 COLUMNS (None = not measured), pointers (str)."""
    cols = "; ".join(f"{c}={row.get(c) if row.get(c) is not None else 'NM'}" for c in COLUMNS)
    text = (f"[{row['symbol']}] ladder={row.get('ladder_verdict', 'NM')} gates={row.get('gates', 'NM')}\n"
            f"{cols}\nMISSING: {MISSING}\nraw: {row.get('pointers', 'none')}")
    if len(text) > MAX_PACKET:
        text = text[:MAX_PACKET - 3] + "..."
    return text


def _measured(row):
    return any(row.get(c) is not None for c in COLUMNS)


def build_shortlist(rows, seed, n_candidates=4, n_controls=4):
    """CANDIDATEs with measured columns + controls (WATCH or book_fit CONFLICTS). Seeded, deterministic.
    Total <= 8. Sorted by symbol before sampling so input order never matters."""
    rows = sorted(rows, key=lambda r: r["symbol"])
    cands = [r for r in rows if r.get("ladder_verdict") == "CANDIDATE" and _measured(r)]
    ctrls = [r for r in rows if (r.get("ladder_verdict") == "WATCH" or r.get("book_fit") == "CONFLICTS")
             and r.get("ladder_verdict") != "CANDIDATE" and _measured(r)]
    rng = random.Random(seed)
    pick_c = rng.sample(cands, min(n_candidates, len(cands)))
    pick_k = rng.sample(ctrls, min(n_controls, len(ctrls)))
    return [dict(r, role="candidate") for r in pick_c] + [dict(r, role="control") for r in pick_k]
