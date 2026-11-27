import os
import requests

for l in open(".env", encoding="utf-8"):
    if "=" in l and not l.startswith("#"):
        k, v = l.strip().split("=", 1)
        os.environ[k] = v.strip()

for m in ["openai/gpt-oss-120b", "openai/gpt-oss-20b", "qwen/qwen3.8-27b"]:
    r = requests.post("https://api.groq.com/openai/v1/chat/completions",
                      headers={"Authorization": f"Bearer {os.environ['GROQ_API_KEY']}"},
                      json={"model": m, "messages": [{"role": "user", "content": "hi"}], "max_tokens": 5})
    print(m, "->", r.status_code)
    for h in ("x-ratelimit-limit-requests", "x-ratelimit-remaining-requests",
              "x-ratelimit-limit-tokens", "x-ratelimit-remaining-tokens",
              "x-ratelimit-reset-tokens", "retry-after"):
        if h in r.headers:
            print("   ", h, "=", r.headers[h])
    if r.status_code != 200:
        try:
            print("   ", r.json()["error"]["message"][:400])
        except Exception:
            print("   ", r.text[:400])