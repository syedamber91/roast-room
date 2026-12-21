"""Standalone NVIDIA chat caller (stdlib only; identical in the Roast Room copy). 3 tries per call; retries 429/500/502/503/504/529 and
timeouts/transport errors with backoff; every HTTP try is counted in the Budget. Key from env or $SOIC_ROOT/.env, never printed.
STREAMING (default OFF, `stream=True` or `--stream`): the reply arrives as server-sent chunks, so the socket timeout is an IDLE timeout (silence between
chunks, `idle_seconds`) instead of one long silent wait for the whole answer, plus a hard `max_seconds` per try. If the endpoint refuses
`stream` (HTTP 400/422) the call falls back to one non-stream read. UNCHECKED: whether these models stream; pilot 3 shows it in call_log.
Each call appends one record to `log` (model, tries, status, finish, content_chars, reasoning_chars, secs, stream)."""
import json
import os
import time
import urllib.error
import urllib.request

URL = "https://integrate.api.nvidia.com/v1/chat/completions"
RETRY_STATUS = {429, 500, 502, 503, 504, 529}
BACKOFF = (5, 20)  # 3 tries total


def resolve_key():
    k = os.environ.get("NVIDIA_API_KEY", "")
    root = os.environ.get("SOIC_ROOT", "")
    if not k and root and os.path.isfile(os.path.join(root, ".env")):
        for line in open(os.path.join(root, ".env")):
            if line.startswith("NVIDIA_API_KEY="):
                k = line.split("=", 1)[1].strip().strip("\"'")
    return k


def _http_post(url, headers, payload, timeout):
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


class MaxSecondsExceeded(TimeoutError):
    """One streamed try ran past MAX_SECONDS: the model is too slow for this prompt, retrying will not help."""


IDLE_SECONDS = 90   # silence between chunks that counts as a stall
MAX_SECONDS = 420   # hard ceiling for one streamed try (16000 tokens at >=40 tok/s)


def assemble_sse(lines, now=time.monotonic, max_seconds=MAX_SECONDS):
    """Fold server-sent chunks into one non-stream-shaped reply. Pure: `lines` is any iterable of bytes/str lines."""
    t0, content, reasoning, finish, n = now(), [], [], None, 0
    for raw in lines:
        line = raw.decode("utf-8", "replace") if isinstance(raw, bytes) else raw
        line = line.strip()
        if not line.startswith("data:"):
            continue  # blank lines and ": keepalive" comments
        body = line[5:].strip()
        if body == "[DONE]":
            break
        for ch in json.loads(body).get("choices", []):
            d = ch.get("delta") or {}
            content.append(d.get("content") or "")
            reasoning.append(d.get("reasoning_content") or d.get("reasoning") or "")
            finish = ch.get("finish_reason") or finish
            n += 1
        if now() - t0 > max_seconds:
            raise MaxSecondsExceeded("max_seconds")
    if n == 0:
        raise ValueError("empty stream")
    return {"choices": [{"message": {"content": "".join(content), "reasoning_content": "".join(reasoning)}, "finish_reason": finish}]}


def _http_stream(url, headers, payload, idle_seconds, max_seconds=MAX_SECONDS):
    req = urllib.request.Request(url, data=json.dumps(dict(payload, stream=True)).encode(), headers=headers)
    with urllib.request.urlopen(req, timeout=idle_seconds) as r:  # the timeout applies to EACH socket read: an idle timeout
        return assemble_sse(r, max_seconds=max_seconds)


def make_call_fn(budget, timeout_seconds=300, post_fn=None, sleep_fn=time.sleep, api_key=None, log=None, extra_by_model=None,
                 stream=False, stream_fn=None, idle_seconds=IDLE_SECONDS):
    post = post_fn or _http_post
    key = api_key if api_key is not None else resolve_key()
    extra_by_model = extra_by_model or {}
    # tests inject one transport (post_fn) for either mode; the real run uses _http_stream when streaming
    streamer = stream_fn or (post_fn if post_fn else None) or (lambda u, h, p, t: _http_stream(u, h, p, t, min(MAX_SECONDS, max(5.0, budget.time_left()))))

    def call(model, prompt, max_tokens):
        rec = {"model": model, "tries": 0, "status": None, "finish": None, "content_chars": 0, "reasoning_chars": 0, "secs": 0.0,
               "stream": bool(stream)}
        use_stream = bool(stream)
        if log is not None:
            log.append(rec)
        if not key:
            rec["status"] = "no_api_key"
            return None, "no_api_key"
        headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
        payload = {"model": model, "max_tokens": max_tokens, "temperature": 0.2,
                   "messages": [{"role": "user", "content": prompt}], **extra_by_model.get(model, {})}
        last = "error"
        for i in range(len(BACKOFF) + 1):
            budget.take_attempt()  # raises BudgetExceeded past the cap
            rec["tries"] += 1
            t0 = time.monotonic()
            try:
                left = max(5.0, budget.time_left())  # never read past the run's wall-clock deadline
                data = (streamer if use_stream else post)(URL, headers, payload, min(idle_seconds if use_stream else timeout_seconds, left))
                rec["secs"] = round(rec["secs"] + time.monotonic() - t0, 1)
                ch = data["choices"][0]
                msg = ch["message"]
                content = msg.get("content") or ""
                rec.update(status=200, finish=ch.get("finish_reason"), content_chars=len(content),
                           reasoning_chars=len(msg.get("reasoning_content") or msg.get("reasoning") or ""))
                return content, ("length" if rec["finish"] == "length" and not content.strip() else "")
            except urllib.error.HTTPError as e:
                rec["secs"] = round(rec["secs"] + time.monotonic() - t0, 1)
                last = f"http {e.code}"
                rec["status"] = e.code
                if use_stream and e.code in (400, 422):  # endpoint refused stream: one non-stream try instead
                    use_stream, rec["stream"] = False, False
                    continue
                if e.code not in RETRY_STATUS:
                    break
            except (urllib.error.URLError, TimeoutError, OSError, KeyError, IndexError, ValueError) as e:
                rec["secs"] = round(rec["secs"] + time.monotonic() - t0, 1)
                last = type(e).__name__
                rec["status"] = last
                if isinstance(e, MaxSecondsExceeded):
                    break  # not retried
                rec["status"] = last
            if i < len(BACKOFF):
                sleep_fn(BACKOFF[i])
        return None, last.replace(key, "[REDACTED]")[:120]
    return call
