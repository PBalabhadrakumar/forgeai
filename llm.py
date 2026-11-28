import json
import os
import re
import time
import unicodedata
from collections import defaultdict, deque

import requests

if os.path.exists(".env"):   # also works when the key is already set as an environment variable
    for _line in open(".env", encoding="utf-8"):
        if "=" in _line and not _line.startswith("#"):
            _k, _v = _line.strip().split("=", 1)
            os.environ.setdefault(_k.strip(), _v.strip().strip('"').strip("'"))

MODEL = os.getenv("FORGE_MODEL", "openai/gpt-oss-120b")
TPM_BUDGET = 6500          # stay under the free-tier limit of 8000 tokens per minute per model
_USED = defaultdict(deque)  # model -> deque of (timestamp, tokens used)
_LOGGED_LIMIT = [False]
TOKENS = defaultdict(int)   # tokens used per model in this run (printed after every test run)


def clean(t):
    """Invisible characters become spaces (the model uses them between words); fix odd hyphens/quotes."""
    out = []
    for ch in t:
        cat = unicodedata.category(ch)
        if ch == "\u00ad":                 # soft hyphen: just drop
            continue
        out.append(" " if cat in ("Zs", "Cf") else ch)
    t = re.sub(r"[ ]{2,}", " ", "".join(out))
    for a, b in {"\u2011": "-", "\u2010": "-", "\u2019": "'", "\u2018": "'"}.items():
        t = t.replace(a, b)
    return t


def _wait_for_budget(model, est):
    """Sleep only as long as needed so the last 60 seconds stay under the token budget."""
    q = _USED[model]
    while True:
        now = time.time()
        while q and now - q[0][0] > 60:
            q.popleft()
        if not q or sum(t for _, t in q) + est <= TPM_BUDGET:
            return
        wait = max(60 - (now - q[0][0]) + 0.5, 1)
        print(f"  [pacing: waiting {wait:.0f}s for the token budget]", flush=True)
        time.sleep(wait)


def chat(prompt, system=None, model=None, temperature=0.2, json_mode=False):
    model = model or MODEL
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})
    body = {"model": model, "messages": messages, "temperature": temperature}
    if json_mode:
        body["response_format"] = {"type": "json_object"}
    if "gpt-oss" in model:              # keep hidden reasoning short: reasoning tokens count against the daily limit
        body["reasoning_effort"] = "low"
    key = os.environ.get("GROQ_API_KEY")
    if not key:
        raise RuntimeError("GROQ_API_KEY is not set. Put it in the .env file.")

    est = min((len(prompt) + len(system or "")) // 3 + 1500, TPM_BUDGET)
    last = None
    for attempt in range(10):
        _wait_for_budget(model, est)
        try:
            r = requests.post("https://api.groq.com/openai/v1/chat/completions",
                              headers={"Authorization": f"Bearer {key}"}, json=body, timeout=120)
        except (requests.ConnectionError, requests.Timeout) as e:
            last = e
            print(f"  [network problem, waiting {5 * (attempt + 1)}s]", flush=True)
            time.sleep(5 * (attempt + 1))
            continue
        if r.status_code == 429 or r.status_code >= 500:
            last = f"HTTP {r.status_code}"
            if not _LOGGED_LIMIT[0]:
                _LOGGED_LIMIT[0] = True
                print("  [limit message from Groq:", r.text[:300].replace("\n", " "), "]", flush=True)
            try:
                wait = float(r.headers.get("retry-after", 0))
            except ValueError:
                wait = 0
            wait = (wait if wait > 0 else 20) + 1
            print(f"  [rate limited, waiting {wait:.0f}s, try {attempt + 1}/10]", flush=True)
            time.sleep(wait)
            continue
        if r.status_code == 400 and "tool_use_failed" in r.text:
            # the model wrote a tool call in its own format: hand the text back so our runner can parse it
            try:
                return clean(r.json()["error"]["failed_generation"])
            except Exception:
                pass
        if r.status_code >= 400:
            raise RuntimeError(f"Model call failed ({r.status_code}): {r.text[:300]}")
        data = r.json()
        used = data.get("usage", {}).get("total_tokens", est)
        _USED[model].append((time.time(), used))
        TOKENS[model] += used
        return clean(data["choices"][0]["message"]["content"] or "")
    raise RuntimeError(f"Model call failed after retries: {last}")


def extract_json(text):
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        s, e = text.find("{"), text.rfind("}")
        return json.loads(text[s:e + 1])


def chat_json(prompt, system=None, model=None, temperature=0.2, retries=2):
    """Ask for JSON; if the reply is not valid JSON, tell the model and retry."""
    p = prompt
    for _ in range(retries + 1):
        raw = chat(p, system=system, model=model, temperature=temperature, json_mode=True)
        try:
            return extract_json(raw)
        except Exception as e:
            p = prompt + f"\n\nYour previous reply was not valid JSON ({e}). Reply with ONLY valid JSON."
    raise RuntimeError("Model did not return valid JSON")