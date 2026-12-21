"""Standalone NVIDIA chat caller (stdlib only). Counts every HTTP try in the Budget. Key from env or $SOIC_ROOT/.env, never printed."""
import json
import os
import time
import urllib.error
import urllib.request

URL = "https://integrate.api.nvidia.com/v1/chat/completions"
RETRY_STATUS = {429, 500, 502, 503, 504}
BACKOFF = (2, 8)  # 3 tries total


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


def make_call_fn(budget, timeout_seconds=180, post_fn=None, sleep_fn=time.sleep, api_key=None):
    post = post_fn or _http_post
    key = api_key if api_key is not None else resolve_key()

    def call(model, prompt, max_tokens):
        if not key:
            return None, "no_api_key"
        headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
        payload = {"model": model, "max_tokens": max_tokens, "temperature": 0.2,
                   "messages": [{"role": "user", "content": prompt}]}
        last = "error"
        for i in range(len(BACKOFF) + 1):
            budget.take_attempt()  # raises BudgetExceeded past the cap
            try:
                data = post(URL, headers, payload, timeout_seconds)
                msg = data["choices"][0]["message"]
                return (msg.get("content") or ""), ("length" if data["choices"][0].get("finish_reason") == "length" else "")
            except urllib.error.HTTPError as e:
                last = f"http {e.code}"
                if e.code not in RETRY_STATUS:
                    break
            except (urllib.error.URLError, TimeoutError, OSError, KeyError, IndexError, ValueError) as e:
                last = type(e).__name__
            if i < len(BACKOFF):
                sleep_fn(BACKOFF[i])
        return None, last.replace(key, "[REDACTED]")[:120]
    return call
