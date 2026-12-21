"""Council v0 tests. Fake call_fn only: no network, no NVIDIA."""
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from data_council import guard, packet, tags
from data_council.anonymise import chairman_view, rank_view
from data_council.budget import Budget
from data_council.consent import member_consent
from data_council.limits import LIMITS, with_limits
from data_council.rank_parse import parse_ranking, parse_verdicts
from data_council.runner import chairman_input, run_council

IDS = {"CH12#rule-1", "CH09#framework-1"}
SEATS = ["m1", "m2", "m3", "m4"]
SYMS = ["AAA", "BBB"]


def test_guard_ok_and_refusals():
    assert guard.check_question("short paraphrase, items CH12#rule-1") == []
    assert guard.check_question("x" * 12001)
    assert guard.check_question("key nvapi-ABCDEFGH12345678")
    assert guard.check_question('he said "' + "word " * 30 + '" end')
    assert guard.check_question("> " + "word " * 30)
    assert guard.check_question('see "quote": here')
    q = "the quick brown fox jumps over the lazy dog again and again today"
    assert guard.check_question("intro " + q + " outro", licensed_quotes=[q])


def test_limits_always_prepended():
    p = with_limits("hello")
    assert p.startswith(LIMITS) and "Kite read-only" in p and "NOT read raw" in p


def test_packet_cap_and_shortlist_deterministic():
    row = {"symbol": "AAA", "ladder_verdict": "CANDIDATE", "gates": "G0 pass", "pointers": "p" * 900}
    assert len(packet.build_packet(row)) <= 600
    rows = ([{"symbol": f"C{i}", "ladder_verdict": "CANDIDATE", "steady_earnings": "steady"} for i in range(10)] +
            [{"symbol": f"W{i}", "ladder_verdict": "WATCH", "book_fit": "CONFLICTS", "roce_level": "high"} for i in range(10)] +
            [{"symbol": "NM", "ladder_verdict": "CANDIDATE"}])
    a = packet.build_shortlist(rows, seed=1)
    b = packet.build_shortlist(list(reversed(rows)), seed=1)
    assert a == b and len(a) == 8
    assert sum(r["role"] == "control" for r in a) == 4 and "NM" not in [r["symbol"] for r in a]


def test_tags():
    assert tags.check_tag("BOOK:3 CH12#rule-1", IDS) == (True, "BOOK")
    assert tags.check_tag("BOOK:3 CH99#rule-9", IDS)[0] is False
    assert tags.check_tag("DATA-ONLY", IDS)[0] and tags.check_tag("UNBACKED", IDS)[0]
    assert tags.check_tag("because", IDS)[0] is False


def test_anonymise_excludes_own_and_is_seeded():
    ans = {m: f"text-{m}" for m in SEATS}
    v1, map1 = rank_view(ans, "m1", "s")
    assert "m1" not in map1.values() and len(v1) == 3
    assert rank_view(ans, "m1", "s")[1] == map1
    assert set(chairman_view(ans, "s")[1].values()) == set(SEATS)


def test_parse_ranking_strict():
    labs = ["X1", "X2", "X3"]
    assert parse_ranking("blah\nFINAL RANKING:\n1. X2\n2. X1\n3. X3", labs) == ["X2", "X1", "X3"]
    assert parse_ranking("FINAL RANKING:\n1. X2\n2. X2\n3. X3", labs) is None
    assert parse_ranking("FINAL RANKING:\n1. X1\n2. X2", labs) is None
    assert parse_ranking("no marker 1. X1", labs) is None


def test_parse_verdicts_rejects_bad_lines():
    txt = "AAA | SUPPORTED | BOOK:3 CH12#rule-1 | ok\nBBB | MAYBE | DATA-ONLY | x\nZZZ | SUPPORTED | DATA-ONLY | y"
    out, probs = parse_verdicts(txt, SYMS, IDS)
    assert list(out) == ["AAA"] and any("BBB" in p for p in probs) and any("ZZZ" in p for p in probs)


def test_consent_rule():
    pm = {m: {"AAA": {"verdict": "SUPPORTED"}} for m in ["m1", "m2", "m3"]}
    pm["m4"] = {"AAA": {"verdict": "NOT SUPPORTED"}}
    assert member_consent(pm, "AAA")["verdict"] == "SUPPORTED"
    pm["m3"]["AAA"]["verdict"] = "NOT SUPPORTED"
    assert member_consent(pm, "AAA")["verdict"] == "NOT ENOUGH EVIDENCE"
    assert member_consent({"m1": pm["m1"], "m2": pm["m2"]}, "AAA")["note"].startswith("fewer than 3")


def _good(model, prompt, max_tokens):
    if "FINAL RANKING" in prompt:
        labs = sorted({w.strip(":") for w in prompt.split() if w.strip(":").startswith("X") and w.strip(":")[1:].isdigit()})
        return "scores\nFINAL RANKING:\n" + "\n".join(f"{i + 1}. {l}" for i, l in enumerate(labs)), ""
    return "AAA | SUPPORTED | BOOK:3 CH12#rule-1 | r\nBBB | NOT SUPPORTED | DATA-ONLY | r", ""


def test_full_run_counts_and_chairman_input_has_no_names():
    b = Budget()
    out = run_council("q", SYMS, IDS, SEATS, _good, b, seed="s")
    assert out["status"] == "OK" and out["calls"] == 8 and out["s1_ok"] == "4/4" and out["s2_ok"] == "4/4"
    assert out["consent"]["AAA"]["verdict"] == "SUPPORTED"
    ci = chairman_input(out, "s")
    blob = json.dumps(ci)
    assert not any(m in blob for m in SEATS) and len(ci["answers"]) == 4


def test_failures_counted_and_named():
    def flaky(model, prompt, mt):
        if model == "m2":
            return None, "503"
        if model == "m3" and "FINAL RANKING" not in prompt:
            return "  ", ""
        return _good(model, prompt, mt)
    out = run_council("q", SYMS, IDS, SEATS, flaky, Budget(), seed="s")
    names = {(f["model"], f["stage"]) for f in out["failures"]}
    assert ("m2", "S1") in names and ("m3", "S1") in names
    assert out["s1_ok"] == "2/4" and out["consent"]["AAA"]["verdict"] == "NOT ENOUGH EVIDENCE"
    ci = chairman_input(out, "s")
    assert {f["model"] for f in ci["failed_members"]} >= {"m2", "m3"}


def test_too_few_answers_fails_and_skips_s2():
    out = run_council("q", SYMS, IDS, SEATS, lambda m, p, t: (None, "boom"), Budget(), seed="s")
    assert out["status"].startswith("FAILED") and out["calls"] == 4


def test_call_cap_hard():
    b = Budget(max_calls=5)
    out = run_council("q", SYMS, IDS, SEATS, _good, b, seed="s")
    assert b.calls == 5 and any(f["reason"] == "call cap" for f in out["failures"])


def test_attempt_cap_wrapper():
    b = Budget(max_attempts=2)
    post = b.counting_post(lambda *a, **k: {})
    post(); post()
    try:
        post()
        assert False
    except Exception as e:
        assert "attempt cap" in str(e)


def test_pilot_question_builds_passes_guard_and_has_17_items():
    import importlib.util
    here = pathlib.Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location("council_run", here / "council_run.py")
    cr = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cr)
    skill = here.parent
    text, symbols, ids, _ = cr.build_inputs(skill / "questions/q-books-essence-01.md", None,
                                            skill / "references/book-essence.md", "s")
    assert symbols == [f"P{i}" for i in range(1, 18)]
    assert "CH12#rule-1" in ids[3] and "ESSENCE LIST" in text
    assert guard.check_question(text) == [], guard.check_question(text)
    assert "PACKETS:" not in text


def test_standalone_nvidia_call_counts_tries_and_hides_key():
    import urllib.error
    from data_council.nvidia_call import make_call_fn
    b = Budget(max_attempts=5)
    seq = iter([urllib.error.HTTPError("u", 503, "x", {}, None), {"choices": [{"message": {"content": "hi"}, "finish_reason": "stop"}]}])

    def post(url, headers, payload, timeout):
        r = next(seq)
        if isinstance(r, Exception):
            raise r
        return r
    call = make_call_fn(b, post_fn=post, sleep_fn=lambda s: None, api_key="SECRETKEY")
    assert call("m", "p", 10) == ("hi", "") and b.attempts == 2
    nokey = make_call_fn(Budget(), post_fn=post, api_key="")
    assert nokey("m", "p", 10) == (None, "no_api_key")


def test_rows_from_fake_tables_and_batches(tmp_path):
    import csv
    import sqlite3
    from data_council import rows as R
    db = tmp_path / "p.db"
    con = sqlite3.connect(db)
    con.execute("create table book_company_latest(code, metric, value, value_num)")
    con.executemany("insert into book_company_latest values(?,?,?,?)", [
        ("AAA", "p4_class", "steady", None), ("AAA", "v23_weighted_tier", "FITS", None),
        ("AAA", "v23_is_lender", "False", None), ("WW", "v23_weighted_tier", "CONFLICTS", None),
        ("WW", "p4_class", "mixed", None), ("CCC", "p4_class", "steady", None), ("AAA", "moat_roce_median5", None, 21.0)])
    con.commit(); con.close()
    csvp = tmp_path / "l.csv"
    with open(csvp, "w", newline="") as f:
        w = csv.writer(f); w.writerow(["Company", "Verdict", "G0", "G1", "G3", "G8"])
        w.writerow(["AAA", "CANDIDATE", "PASS", "PASS", "PASS", "PASS"]); w.writerow(["WW", "WATCH", "FAIL", "PASS", "PASS", "FAIL"])
        w.writerow(["CCC", "CANDIDATE", "PASS", "PASS", "PASS", "PASS"])
    ms = ["p4_class", "v23_weighted_tier", "v23_is_lender"]
    p = R.read_metrics(db, ms)
    d = R.read_metrics(db, ["moat_roce_median5"])
    allrows = R.make_rows(R.read_ladder(csvp), p, d)
    a = next(r for r in allrows if r["symbol"] == "AAA")
    assert a["steady_earnings"] == "steady" and a["book_fit"] == "FITS" and a["roce_level"] == "21" and a["lender"] is False
    assert "CCC" in [r["symbol"] for r in allrows]
    b0 = packet.build_shortlist(allrows, "s", n_candidates=1, n_controls=1, batch=0)
    b1 = packet.build_shortlist(allrows, "s", n_candidates=1, n_controls=1, batch=1)
    assert [r["symbol"] for r in b0 if r["role"] == "candidate"] == ["AAA"]
    assert [r["symbol"] for r in b1 if r["role"] == "candidate"] == ["CCC"]
    assert [r["symbol"] for r in b0 if r["role"] == "control"] == ["WW"]
    assert len(packet.build_packet(a)) <= 600


def test_precheck_names_dead_seats_and_budget_scales():
    from data_council.runner import precheck

    def call(m, p, t):
        return (None, "410") if m.startswith("dead") else ("READY", "")
    b = Budget(max_calls=6)
    healthy, fails = precheck(["ok1", "dead1", "ok2", "dead2"], call, b)
    assert healthy == ["ok1", "ok2"] and {f["model"] for f in fails} == {"dead1", "dead2"} and b.calls == 4


def test_default_seats_are_four_distinct_labs_max_two_nvidia():
    import importlib.util
    here = pathlib.Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location("council_run3", here / "council_run.py")
    cr = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cr)
    assert len(cr.SEATS) == 4 and len(set(cr.SEATS)) == 4 and sum(s.startswith("nvidia/") for s in cr.SEATS) <= 2
    assert cr.S1_TOKENS == 16000 and cr.S2_TOKENS == 16000 and cr.TOKEN_OVERRIDES == {}


def test_backfill_replaces_each_failed_seat_from_reserves_in_order():
    calls = []

    def call(m, p, t):
        calls.append(m)
        if m in ("s2", "s3"):
            return None, "529"
        return _good(m, p, t)
    out = run_council("q", SYMS, IDS, ["s1", "s2", "s3", "s4"], call, Budget(max_calls=10), "s", reserves=["r1", "r2", "r3"])
    assert out["backfilled"] == ["r1", "r2"] and out["seats_sat"] == ["s1", "s2", "s3", "s4", "r1", "r2"]
    assert "r3" not in calls and out["s1_ok"] == "4/6" and out["status"] == "OK"
    assert {f["model"] for f in out["failures"]} == {"s2", "s3"}
    assert out["calls"] == 10  # 6 S1 + 4 S2


def test_backfill_chains_when_a_reserve_also_fails_and_stops_when_reserves_run_out():
    def call(m, p, t):
        return (None, "x") if m != "s1" else _good(m, p, t)
    out = run_council("q", SYMS, IDS, ["s1", "s2"], call, Budget(), "s", reserves=["r1"])
    assert out["seats_sat"] == ["s1", "s2", "r1"] and out["status"].startswith("FAILED")
    assert out["calls"] == 3


def test_two_answers_is_advisory_no_s2_and_three_runs_s2():
    def call(m, p, t):
        return (None, "x") if m in ("s3", "s4") else _good(m, p, t)
    adv = run_council("q", SYMS, IDS, ["s1", "s2", "s3", "s4"], call, Budget(), "s")
    assert adv["status"].startswith("ADVISORY, NOT CONSENT") and adv["calls"] == 4 and adv["rankings"] == {}
    three = run_council("q", SYMS, IDS, ["s1", "s2", "s3", "s4"], lambda m, p, t: (None, "x") if m == "s4" else _good(m, p, t), Budget(), "s")
    assert three["status"] == "OK" and three["calls"] == 4 + 3


def test_s1_prompt_has_worked_examples_with_a_real_id_and_the_rejected_forms():
    from data_council.runner import s1_format
    f = s1_format(["AAA", "BBB"], {3: {"CH12#rule-2", "CH12#rule-1"}, 1: {"CH02#framework-1"}})
    assert "<SYMBOL> | SUPPORTED | BOOK:1 CH02#framework-1 |" in f and "<SYMBOL> | NOT ENOUGH EVIDENCE | DATA-ONLY |" in f
    assert "AAA |" not in f and "BBB |" not in f
    assert "'BOOK:D 1'" in f and "no id" in f and "invent numbers" in f
    assert "BOOK:1 " not in s1_format([], set()).split("Format examples")[1]  # no ids known: no BOOK example, no crash


def _sse(*chunks, done=True):
    out = [": keepalive", ""]
    for c in chunks:
        out += ["data: " + json.dumps(c), ""]
    return out + (["data: [DONE]"] if done else [])


def test_assemble_sse_folds_content_reasoning_and_finish():
    from data_council.nvidia_call import assemble_sse
    lines = _sse({"choices": [{"delta": {"reasoning_content": "think "}}]},
                 {"choices": [{"delta": {"content": "AAA | "}}]},
                 {"choices": [{"delta": {"content": "SUPPORTED"}, "finish_reason": "stop"}]})
    r = assemble_sse([x.encode() for x in lines])
    msg = r["choices"][0]
    assert msg["message"]["content"] == "AAA | SUPPORTED" and msg["message"]["reasoning_content"] == "think " and msg["finish_reason"] == "stop"
    import pytest as _p
    with _p.raises(ValueError):
        assemble_sse([": only keepalive", "", "data: [DONE]"])


def test_assemble_sse_hard_max_seconds_uses_the_clock():
    from data_council.nvidia_call import MaxSecondsExceeded, assemble_sse
    ticks = iter([0, 1, 500])
    import pytest as _p
    with _p.raises(MaxSecondsExceeded):
        assemble_sse(_sse({"choices": [{"delta": {"content": "a"}}]}, {"choices": [{"delta": {"content": "b"}}]}), now=lambda: next(ticks), max_seconds=420)


def test_streaming_call_logs_stream_secs_and_is_retried_on_idle_timeout_but_not_on_max_seconds():
    import urllib.error
    from data_council.nvidia_call import MaxSecondsExceeded, make_call_fn
    ok = {"choices": [{"message": {"content": "hi", "reasoning_content": "rr"}, "finish_reason": "stop"}]}
    seq = iter([TimeoutError("idle"), ok])
    log = []

    def stream(u, h, p, t):
        r = next(seq)
        if isinstance(r, Exception):
            raise r
        return r
    b = Budget()
    call = make_call_fn(b, stream_fn=stream, stream=True, sleep_fn=lambda s: None, api_key="K", log=log)
    assert call("m", "p", 10) == ("hi", "") and log[0]["tries"] == 2 and log[0]["stream"] is True and "secs" in log[0]

    def slow(u, h, p, t):
        raise MaxSecondsExceeded("max_seconds")
    b2 = Budget()
    out = make_call_fn(b2, stream_fn=slow, stream=True, sleep_fn=lambda s: None, api_key="K")("m", "p", 10)
    assert out[0] is None and b2.attempts == 1  # too slow: not retried


def test_stream_refused_falls_back_to_one_non_stream_read():
    import urllib.error
    from data_council.nvidia_call import make_call_fn
    log = []

    def stream(u, h, p, t):
        raise urllib.error.HTTPError(u, 400, "stream not supported", {}, None)

    def post(u, h, p, t):
        assert "stream" not in p
        return {"choices": [{"message": {"content": "plain"}, "finish_reason": "stop"}]}
    b = Budget()
    call = make_call_fn(b, post_fn=post, stream_fn=stream, stream=True, sleep_fn=lambda s: None, api_key="K", log=log)
    assert call("m", "p", 10) == ("plain", "") and log[0]["stream"] is False and log[0]["tries"] == 2 and b.attempts == 2


def test_budget_cap_12_calls_36_tries_and_seats_and_reserves():
    import importlib.util
    here = pathlib.Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location("council_run4", here / "council_run.py")
    cr = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cr)
    assert cr.MAX_CALLS == 12 and sum(s.startswith("nvidia/") for s in cr.SEATS) == 2
    assert cr.RESERVES[0] == "thinkingmachines/inkling-2-small"


def test_streaming_is_off_by_default_and_read_timeout_is_300():
    import inspect
    from data_council.nvidia_call import make_call_fn
    sig = inspect.signature(make_call_fn).parameters
    assert sig["stream"].default is False and sig["timeout_seconds"].default == 300
    seen = {}

    def post(u, h, p, t):
        seen.update(p=p, t=t)
        return {"choices": [{"message": {"content": "ok"}, "finish_reason": "stop"}]}
    log = []
    assert make_call_fn(Budget(), post_fn=post, api_key="K", log=log)("m", "p", 5) == ("ok", "")
    assert "stream" not in seen["p"] and seen["t"] == 300 and log[0]["stream"] is False


def test_deadline_stops_new_calls_and_clips_the_read_timeout():
    from data_council.budget import Budget as B, BudgetExceeded
    from data_council.nvidia_call import make_call_fn
    now = [0.0]
    b = B(max_calls=5, max_attempts=15, deadline_secs=100, clock=lambda: now[0])
    seen = []

    def post(u, h, p, t):
        seen.append(t)
        return {"choices": [{"message": {"content": "ok"}, "finish_reason": "stop"}]}
    call = make_call_fn(b, post_fn=post, api_key="K")
    now[0] = 70.0
    assert call("m", "p", 5) == ("ok", "") and seen == [30.0]  # 300 s read clipped to the 30 s left
    now[0] = 101.0
    import pytest as _p
    with _p.raises(BudgetExceeded, match="deadline"):
        b.take_call()
    out = run_council("q", SYMS, IDS, ["a", "b", "c"], _good, b, "s")  # after the deadline every call is named, none is made
    assert out["status"].startswith("FAILED") and {f["reason"] for f in out["failures"]} == {"deadline"}


def test_stream_probe_writes_one_record_and_reports_stream_worked(tmp_path):
    import importlib.util
    import pathlib
    root = pathlib.Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location("council_run5", root / "council_run.py")
    cr = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cr)
    ok = {"choices": [{"message": {"content": "READY", "reasoning_content": ""}, "finish_reason": "stop"}]}
    import os
    os.environ["NVIDIA_API_KEY"] = "K"
    try:
        assert cr.stream_probe("m/x", tmp_path, post_fn=lambda u, h, p, t: ok) == 0
    finally:
        del os.environ["NVIDIA_API_KEY"]
    rec = json.loads((tmp_path / "probe.json").read_text())
    assert rec["stream_worked"] is True and rec["stream"] is True and rec["reply_head"] == "READY" and rec["model"] == "m/x"
