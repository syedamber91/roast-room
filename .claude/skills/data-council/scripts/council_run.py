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

# Probes 2026-12-21: run 50747942421 (qwen4 callable; nemotron-3-super, deepseek-v4.1, gemma-4, diffusiongemma = 410 EOL; minimax timeout) and
# run 50751078266 (8 ids, 1 try, 180 s): callable = lightning, inkling-2-small, inkling-2-mini, laguna-xs-2.1, nano-omni; failed = nemotron-3-ultra (400 DEGRADED),
# glm-5.3-flash and kimi-k3.1-pro (timeout). The probe proved only a 1-line reply works, NOT answer quality (laguna may lean code: UNCHECKED on prose).
# Four distinct labs, max 2 from NVIDIA. Reserves are health-checked only if a primary is dead.
SEATS = ["qwen/qwen4-35b-a3b", "poolside/laguna-xs-2.1", "nvidia/nemotron-3.5-lightning-30b-a3b", "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning"]
RESERVES = ["thinkingmachines/inkling-2-small", "thinkingmachines/inkling-2-mini"]
# Why this list (pilots 1-2): inkling-2-small got HTTP 529 in both pilots, so it is a reserve. omni replaces it (precheck ok, never answered yet: UNCHECKED).
# NVIDIA seats = 2 (lightning, omni), the maximum. laguna's answers are weak/variable (no ids in pilot 2); lightning invented thresholds in pilot 2. Quality UNCHECKED.
N_SEATS, MIN_SEATS, MAX_CALLS = 4, 3, 12
DEADLINE_SECS = 40 * 60  # the job ceiling is 45 min; no call starts and no read waits past 40, so results can still be written and pushed
# Pilots 1-2: reasoning models hit finish=length with ZERO content at 6000/8000 (inkling-mini 20.5k reasoning chars, lightning 29.9k). 16000 for both stages (owner, 2026-12-21).
# Risk: a longer generation can pass the 180 s read timeout (non-streaming). UNCHECKED.
S1_TOKENS, S2_TOKENS = 16000, 16000
TOKEN_OVERRIDES = {}
# Per-model extra request fields, e.g. a switch that turns reasoning off. None known for these models: UNCHECKED, needs a 1-call probe each.
EXTRA_BODY = {}  # reasoning models burn tokens before the answer; empty content + finish=length is named "length"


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
    ids = tags.essence_ids_by_point(essence)  # {point: ids}: a tag must cite an id that sits under its own point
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
    if members["status"].startswith("ADVISORY"):
        lines += ["", "## ADVISORY, NOT CONSENT: side by side (no Opus verdicts)"]
        short = {m: m.split("/")[-1] for m in members["verdicts"]}
        for sym in members.get("consent", {}):
            vs = {short[m]: v[sym]["verdict"] for m, v in members["verdicts"].items() if sym in v}
            lines.append(f"- {sym}: " + "; ".join(f"{k}={v}" for k, v in vs.items()) + (" (agree)" if len(set(vs.values())) == 1 and len(vs) > 1 else " (split or single)"))
    lines += ["", "## Member consent (Opus must still concur)"]
    lines += [f"- {s}: {c['verdict']} ({c['note']})" for s, c in members.get("consent", {}).items()] or ["- n/a"]
    lines += ["", f"Mean rank (lower better): {members.get('mean_rank', {})}", "", "Advice only. Never changes a threshold or verdict."]
    return "\n".join(lines) + "\n"


def stream_probe(model, out_dir, post_fn=None):
    """ONE streamed call (1 NVIDIA call, up to 3 tries) to learn whether stream:true works on this model. Writes probe.json."""
    from data_council.nvidia_call import make_call_fn
    budget, log = Budget(max_calls=1, max_attempts=3, deadline_secs=300), []
    call = make_call_fn(budget, log=log, stream=True, stream_fn=post_fn)
    text, reason = call(model, "Reply with exactly the single word: READY", 1000)
    rec = dict(log[0], model=model, reply_head=(text or "")[:40], reason=reason)
    rec["stream_worked"] = bool(text) and rec.get("stream") is True
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "probe.json").write_text(json.dumps(rec, indent=1))
    print(f"stream probe {model}: stream_worked={rec['stream_worked']} secs={rec.get('secs')} tries={rec.get('tries')} finish={rec.get('finish')}")
    return 0 if rec["stream_worked"] else 1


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
    ap.add_argument("--reserves", default=",".join(RESERVES))
    ap.add_argument("--stream", action="store_true", help="stream replies (idle timeout) instead of one 300 s read; default OFF until proven")
    ap.add_argument("--stream-probe", default="", help="ONE streamed call to this model id (1 NVIDIA call), writes probe.json, no question")
    ap.add_argument("--min-seats", type=int, default=MIN_SEATS)
    a = ap.parse_args(argv)
    if a.stream_probe:
        return stream_probe(a.stream_probe, a.out)
    qd = pathlib.Path(a.questions_dir)
    text, symbols, ids, _ = build_inputs(qd / f"{a.qid}.md", qd / f"{a.qid}.rows.json", a.essence, a.seed, a.glossary or None)
    if not a.rulebook_dir:
        print("council: WARNING licensed-quote overlap check SKIPPED (no --rulebook-dir)", file=sys.stderr)
    problems = guard.check_question(text, guard.load_rulebook_quotes(a.rulebook_dir) if a.rulebook_dir else ())
    if problems:
        print("council: guard refused; 0 calls made:", *problems, sep="\n  ", file=sys.stderr)
        return 2
    cands = [x for x in a.seats.split(",") if x]
    reserves = [x for x in a.reserves.split(",") if x and x not in cands]
    if len(cands) + len(reserves) < a.min_seats:
        print(f"council: {len(cands) + len(reserves)} candidate seats < minimum {a.min_seats}; 0 calls made", file=sys.stderr)
        return 2
    from data_council.nvidia_call import make_call_fn
    seats, reserves = cands[:N_SEATS], cands[N_SEATS:] + reserves
    budget = Budget(max_calls=MAX_CALLS, max_attempts=3 * MAX_CALLS, deadline_secs=DEADLINE_SECS)  # 4 S1 + <=2 backfills + <=4 S2 = 10 expected; 12 hard cap, 36 tries, 40 min wall clock
    call_log = []
    call_fn = make_call_fn(budget, log=call_log, extra_by_model=EXTRA_BODY, stream=a.stream)
    members = run_council(text, symbols, ids, seats, call_fn, budget, a.seed, S1_TOKENS, S2_TOKENS, TOKEN_OVERRIDES, reserves)
    members["call_log"] = call_log
    members["candidates"] = cands + reserves
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "members.json").write_text(json.dumps(members, indent=1))
    (out / "report.md").write_text(report(members, a.qid))
    if members["status"] == "OK":  # advisory / failed runs get NO chairman input: no Opus verdicts without consent
        (out / "chairman_input.json").write_text(json.dumps(chairman_input(members, a.seed), indent=1))
    return 0 if members["status"].startswith(("OK", "ADVISORY")) else 1


if __name__ == "__main__":
    sys.exit(main())
