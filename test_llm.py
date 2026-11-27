import os
import requests

for line in open(".env", encoding="utf-8"):
    if "=" in line and not line.startswith("#"):
        k, v = line.strip().split("=", 1)
        os.environ[k] = v

H = {"Authorization": f"Bearer {os.environ['GROQ_API_KEY']}"}

# 1) list the models available to your key
m = requests.get("https://api.groq.com/openai/v1/models", headers=H)
print("MODELS:", sorted(x["id"] for x in m.json().get("data", [])))

# 2) send a test message
r = requests.post(
    "https://api.groq.com/openai/v1/chat/completions",
    headers=H,
    json={
        "model": "openai/gpt-oss-120b",
        "messages": [{"role": "user", "content": "Say hello in one short sentence."}],
    },
)
print(r.status_code)
print(r.text if r.status_code != 200 else r.json()["choices"][0]["message"]["content"])