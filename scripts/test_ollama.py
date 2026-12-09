import json
import time
import urllib.request

MODEL = "qwen3:4b-instruct-2507-q4_K_M"


QUESTIONS = [
    "Explique en deux phrases ce qu'est une assurance emprunteur.",
    "What is the difference between term life and whole life insurance? Answer in two sentences.",
    "ما هو التأمين على الحياة؟ أجب في جملتين.",
]

for question in QUESTIONS:
    payload = {
        "model": MODEL,
        "messages": [{"role": "user", "content": question}],
        "stream": False,
    }
    req = urllib.request.Request(
        "http://localhost:11434/api/chat",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=900) as resp:
        r = json.load(resp)
    print("\nQ :", question)
    print("R :", r["message"]["content"])
    print("tokens :", r["eval_count"], "|", round(r["eval_count"] / (r["eval_duration"] / 1e9), 2), "tokens/s")