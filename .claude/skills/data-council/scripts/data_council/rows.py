"""Build council rows from the two committed book tables + the ladder table. Pure functions + tiny readers. Offline.
Tables: book_company_read SQLite files (Parag: parag-stocks-to-riches, Dhandho: dhandho), view book_company_latest."""
import csv
import sqlite3

# packet column -> (db key, metric, how to show)
SOURCES = {
    "steady_earnings": ("parag", ["p4_class"]),
    "pe_vs_history": ("parag", ["labels_F3", "labels_own_band_position"]),
    "cashflow_label": ("parag", ["labels_F1"]),
    "sales_vs_economy": ("parag", ["v24_l2_class"]),
    "book_fit": ("parag", ["v23_weighted_tier"]),
    "roce_level": ("dhandho", ["moat_moat_class", "moat_roce_median5"]),
    "mos_band": ("dhandho", ["margin_of_safety_mos_band"]),
    "drawdown_class": ("dhandho", ["distressed_drawdown_class"]),
    "operating_years": ("dhandho", ["existing_existing_class"]),
}
EXTRA = {"parag": ["v23_is_lender"]}


def read_metrics(db_path, metrics):
    """{code: {metric: text-or-number}} from book_company_latest. Read-only."""
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    q = ",".join("?" * len(metrics))
    out = {}
    for code, m, v, vn in con.execute(f"select code, metric, value, value_num from book_company_latest where metric in ({q})", metrics):
        out.setdefault(code, {})[m] = v if v not in (None, "") else vn
    con.close()
    return out


def read_ladder(csv_path):
    """{code: {verdict, gates}} from docs/reports/ladder-table-*.csv (columns Company, Verdict, G0, G1, G3, G8)."""
    out = {}
    for r in csv.DictReader(open(csv_path)):
        out[r["Company"]] = {"ladder_verdict": r["Verdict"],
                             "gates": " ".join(f"{g}={r.get(g, '?')}" for g in ("G0", "G1", "G3", "G8"))}
    return out


def _fmt(vals):
    vals = [v for v in vals if v is not None]
    if not vals:
        return None
    return "/".join(f"{v:g}" if isinstance(v, float) else str(v) for v in vals)


def make_rows(ladder, parag, dhandho, pointer="book_company_read {code} as-of 2026-08-30 (parag+dhandho)"):
    """One row dict per code in ladder, in the shape packet.build_packet wants. None = not measured."""
    dbs = {"parag": parag, "dhandho": dhandho}
    rows = []
    for code, lad in ladder.items():
        row = {"symbol": code, **lad, "pointers": pointer.format(code=code)}
        for col, (db, metrics) in SOURCES.items():
            have = dbs[db].get(code, {})
            row[col] = _fmt([have.get(m) for m in metrics])
        lender = parag.get(code, {}).get("v23_is_lender")
        row["lender"] = str(lender).lower() == "true"
        rows.append(row)
    return rows
