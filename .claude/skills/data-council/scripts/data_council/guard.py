"""Pre-send guard. Offline. Returns a list of problems; empty = ok. Nothing is sent if any."""
import re

MAX_CHARS = 12000
MAX_QUOTE_WORDS = 25
SHINGLE = 12

SECRET_PATTERNS = {
    "nvidia key": r"nvapi-[A-Za-z0-9_-]{8,}",
    "sk key": r"\bsk-[A-Za-z0-9]{16,}",
    "github token": r"\bgh[pousr]_[A-Za-z0-9]{16,}",
    "aws key": r"\bAKIA[0-9A-Z]{12,}",
    "bearer": r"Bearer\s+[A-Za-z0-9._-]{8,}",
    "api_key assign": r"(?i)api[_-]?key\s*[=:]\s*\S{6,}",
    "private key": r"BEGIN [A-Z ]*PRIVATE KEY",
    "long hex/b64": r"[A-Fa-f0-9]{32,}|[A-Za-z0-9+/]{40,}={0,2}",
}
_QUOTED = re.compile(r'"([^"\n]{20,})"|\u201c([^\u201d\n]{20,})\u201d')


def _words(s):
    return re.findall(r"[a-z0-9']+", s.lower())


def _shingles(words, n=SHINGLE):
    return {" ".join(words[i:i + n]) for i in range(len(words) - n + 1)}


def check_question(text, licensed_quotes=()):
    """licensed_quotes: strings (e.g. rulebook provenance.quote values). Any 12-word overlap = refuse."""
    problems = []
    if len(text) > MAX_CHARS:
        problems.append(f"too long: {len(text)} > {MAX_CHARS} chars")
    for name, pat in SECRET_PATTERNS.items():
        if re.search(pat, text):
            problems.append(f"secret pattern: {name}")
    for m in _QUOTED.finditer(text):
        span = m.group(1) or m.group(2)
        if len(span.split()) > MAX_QUOTE_WORDS:
            problems.append(f"long quoted span: {len(span.split())} words")
    for line in text.splitlines():
        if line.lstrip().startswith(">") and len(line.split()) > MAX_QUOTE_WORDS:
            problems.append("long blockquote line")
    if re.search(r'"quote"\s*:', text) or "provenance.quote" in text:
        problems.append("mentions a quote field")
    mine = _shingles(_words(text))
    for q in licensed_quotes:
        if mine & _shingles(_words(q)):
            problems.append("12-word overlap with a licensed quote")
            break
    return problems


def load_rulebook_quotes(rulebook_dir):
    """Collect every `quote:` string from rulebook/*.yaml (pyyaml). Missing dir -> []."""
    import pathlib
    import yaml
    out = []

    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k == "quote" and isinstance(v, str):
                    out.append(v)
                else:
                    walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)

    for p in sorted(pathlib.Path(rulebook_dir).glob("*.yaml")):
        walk(yaml.safe_load(p.read_text()) or {})
    return out
