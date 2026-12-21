"""Evidence packet per company (<=600 chars) and the code-built shortlist. Pure: takes row dicts."""
import random

MAX_PACKET = 600
COLUMNS = ["steady_earnings", "pe_vs_history", "cashflow_label", "sales_vs_economy", "book_fit",
           "roce_level", "mos_band", "drawdown_class", "operating_years"]
MISSING = "tangible book, cash, holdco, FCF/mcap, 13wk drop, news, mgmt"


def build_packet(row):
    """row: dict with symbol, ladder_verdict, gates (str), the 6 COLUMNS (None = not measured), pointers (str)."""
    cols = "; ".join(f"{c}={row.get(c) if row.get(c) is not None else 'NM'}" for c in COLUMNS)
    lend = " LENDER(own rules)" if row.get("lender") else ""
    text = (f"[{row['symbol']}] ladder={row.get('ladder_verdict', 'NM')} gates={row.get('gates', 'NM')}{lend}\n"
            f"{cols}\nMISSING: {MISSING}\nraw: {row.get('pointers', 'none')}")
    if len(text) > MAX_PACKET:
        text = text[:MAX_PACKET - 3] + "..."
    return text


def _measured(row):
    return any(row.get(c) is not None for c in COLUMNS)


def build_shortlist(rows, seed, n_candidates=4, n_controls=4, batch=None):
    """CANDIDATEs with measured columns + controls (WATCH or book_fit CONFLICTS). Seeded, deterministic.
    Total <= 8. Sorted by symbol before sampling so input order never matters."""
    rows = sorted(rows, key=lambda r: r["symbol"])
    cands = [r for r in rows if r.get("ladder_verdict") == "CANDIDATE" and _measured(r)]
    # controls: deliberately weak = ladder WATCH AND book-fit CONFLICTS (stricter than "or", so the contrast is real)
    ctrls = [r for r in rows if r.get("ladder_verdict") == "WATCH" and r.get("book_fit") == "CONFLICTS" and _measured(r)]
    rng = random.Random(seed)
    if batch is None:
        pick_c = rng.sample(cands, min(n_candidates, len(cands)))
    else:  # fixed disjoint slices of the sorted CANDIDATE list: 48 -> 12 batches of 4
        pick_c = cands[batch * n_candidates:(batch + 1) * n_candidates]
    pick_k = rng.sample(ctrls, min(n_controls, len(ctrls)))
    return [dict(r, role="candidate") for r in pick_c] + [dict(r, role="control") for r in pick_k]
