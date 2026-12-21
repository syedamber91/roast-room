"""Standalone NVIDIA chat caller (stdlib only; identical in the Roast Room copy). 3 tries per call; retries 429/500/502/503/504/529 and
timeouts/transport errors with backoff; every HTTP try is counted in the Budget. Key from env or $SOIC_ROOT/.env, never printed.
Each call appends one record to `log` (model, tries, status, finish, content_chars, reasoning_chars)."""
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


def make_call_fn(budget, timeout_seconds=180, post_fn=None, sleep_fn=time.sleep, api_key=None, log=None, extra_by_model=None):
    post = post_fn or _http_post
    key = api_key if api_key is not None else resolve_key()
    extra_by_model = extra_by_model or {}

    def call(model, prompt, max_tokens):
        rec = {"model": model, "tries": 0, "status": None, "finish": None, "content_chars": 0, "reasoning_chars": 0, "secs": 0.0}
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
                data = post(URL, headers, payload, timeout_seconds)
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
                if e.code not in RETRY_STATUS:
                    break
            except (urllib.error.URLError, TimeoutError, OSError, KeyError, IndexError, ValueError) as e:
                rec["secs"] = round(rec["secs"] + time.monotonic() - t0, 1)
                last = type(e).__name__
                rec["status"] = last
            if i < len(BACKOFF):
                sleep_fn(BACKOFF[i])
        return None, last.replace(key, "[REDACTED]")[:120]
    return call
