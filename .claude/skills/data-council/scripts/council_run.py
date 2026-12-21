#!/usr/bin/env python3
"""Run one council question: S1 answer + S2 anonymous rank on 4 free NVIDIA models. No Opus here.
Writes members.json, chairman_input.json, packets.txt, report.md under --out. Exit 2 = guard refused (0 calls),
1 = run FAILED, 0 = ok. Key from env / $SOIC_ROOT/.env at call time, never printed."""
import argparse
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
SKILL = HERE.parent
sys.path.insert(0, str(HERE))
from data_council import guard, packet, tags  # noqa: E402
from data_council.budget import Budget  # noqa: E402
from data_council.runner import chairman_input, run_council  # noqa: E402

# Model check 2026-12-21 (run 50747942421): ONLY qwen/qwen4-35b-a3b callable. nemotron-3-super, deepseek-v4.1-flash, gemma-4-31b-it,
# diffusiongemma = 410 end of life; minimax-m3.1-flash timed out at 180 s. So no default list: pass probed ids with --seats.
SEATS = ["qwen/qwen4-35b-a3b"]
N_SEATS, MIN_SEATS = 4, 3


def build_inputs(question_path, rows_path, essence_path, seed, glossary_path=None):
    """Pure: returns (full question text, symbols, known item ids, packet text)."""
    q = pathlib.Path(question_path).read_text()
    pk, symbols = "", []
    if rows_path and pathlib.Path(rows_path).exists():
        rows = json.loads(pathlib.Path(rows_path).read_text())
        short = packet.build_shortlist(rows, seed)
        symbols = [r["symbol"] for r in short]
        pk = "\n\n".join(f"{packet.build_packet(r)} (role hidden)" for r in short)
    essence = pathlib.Path(essence_path).read_text()
    ids = tags.essence_ids(essence)
    m = re.search(r"^ITEMS:\s*(.+)$", q, flags=re.M)  # a question may list its own items (e.g. P1,P2 for essence points)
    if m:
        symbols += [x.strip() for x in m.group(1).split(",") if x.strip()]
    part_a = essence.split("PART A: BOOK ONLY", 1)[-1].split("PART B", 1)[0].strip()
    gloss = pathlib.Path(glossary_path).read_text().strip() if glossary_path and pathlib.Path(glossary_path).exists() else ""
    text = q + ("\n\nGLOSSARY:\n" + gloss if gloss else "") + "\n\nESSENCE LIST (the only ids you may cite):\n" + part_a + ("\n\nPACKETS:\n" + pk if pk else "")
    return text, symbols, ids, pk


def report(members, qid):
    lines = [f"# Council run {qid}", "", f"status: {members['status']}  S1 {members['s1_ok']}  S2 {members['s2_ok']}  "
             f"calls {members['calls']}  http attempts {members['http_attempts']}", "", "## Failures (counted, named)"]
    lines += [f"- {f['model']} {f['stage']}: {f['reason']}" for f in members["failures"]] or ["- none"]
    lines += ["", "## Member consent (Opus must still concur)"]
    lines += [f"- {s}: {c['verdict']} ({c['note']})" for s, c in members.get("consent", {}).items()] or ["- n/a"]
    lines += ["", f"Mean rank (lower better): {members.get('mean_rank', {})}", "", "Advice only. Never changes a threshold or verdict."]
    return "\n".join(lines) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--qid", required=True)
    ap.add_argument("--questions-dir", default=str(SKILL / "questions"))
    ap.add_argument("--essence", default=str(SKILL / "references" / "book-essence.md"))
    ap.add_argument("--rulebook-dir", default="", help="soic-ladder rulebook dir for the licensed-quote check; blank = check SKIPPED (said out loud)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--glossary", default="", help="optional plain-definitions file (none shipped in this public repo)")
    ap.add_argument("--seed", default="0")
    ap.add_argument("--seats", default=",".join(SEATS), help="candidate ids, best first; up to 4 healthy ones sit, 3 is the minimum")
    ap.add_argument("--min-seats", type=int, default=MIN_SEATS)
    a = ap.parse_args(argv)
    qd = pathlib.Path(a.questions_dir)
    text, symbols, ids, _ = build_inputs(qd / f"{a.qid}.md", qd / f"{a.qid}.rows.json", a.essence, a.seed, a.glossary or None)
    if not a.rulebook_dir:
        print("council: WARNING licensed-quote overlap check SKIPPED (no --rulebook-dir)", file=sys.stderr)
    problems = guard.check_question(text, guard.load_rulebook_quotes(a.rulebook_dir) if a.rulebook_dir else ())
    if problems:
        print("council: guard refused; 0 calls made:", *problems, sep="\n  ", file=sys.stderr)
        return 2
    cands = [x for x in a.seats.split(",") if x]
    if len(cands) < a.min_seats:
        print(f"council: {len(cands)} candidate seats < minimum {a.min_seats}; 0 calls made", file=sys.stderr)
        return 2
    from data_council.nvidia_call import make_call_fn
    from data_council.runner import precheck
    budget = Budget(max_calls=len(cands) + 8, max_attempts=3 * (len(cands) + 8))
    call_fn = make_call_fn(budget)
    healthy, pre_fail = precheck(cands, call_fn, budget)
    seats = healthy[:N_SEATS]
    if len(seats) < a.min_seats:
        members = {"status": f"FAILED: {len(seats)} healthy seats < {a.min_seats}", "failures": pre_fail, "s1_ok": "0/0", "s2_ok": "0/0",
                   "calls": budget.calls, "http_attempts": budget.attempts, "answers": {}, "verdicts": {}, "rankings": {}}
    else:
        members = run_council(text, symbols, ids, seats, call_fn, budget, a.seed)
        members["failures"] = pre_fail + members["failures"]
        members["calls"], members["http_attempts"] = budget.calls, budget.attempts
    members["precheck_candidates"] = cands
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "members.json").write_text(json.dumps(members, indent=1))
    (out / "report.md").write_text(report(members, a.qid))
    if members["status"] == "OK":
        (out / "chairman_input.json").write_text(json.dumps(chairman_input(members, a.seed), indent=1))
    return 0 if members["status"] == "OK" else 1


if __name__ == "__main__":
    sys.exit(main())
