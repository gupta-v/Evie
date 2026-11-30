"""Measure Hermes' API server (plan step H.1-H.3): time to first text, exposed tools, run events.

    uv run python scripts/hermes_spike.py

Starts a temporary `hermes gateway run` with a throwaway key, then stops it. Close any running
gateway first. The gateway also runs due cron jobs and connected chat platforms while it is up.
"""
import json
import os
import secrets
import shutil
import subprocess
import tempfile
import time
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:8642"
PROMPTS = ["Say hi in five words.", "What is 17 times 3? Answer in one sentence.", "Name one planet."]


def request(path, key, body=None):
    headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
    data = json.dumps(body).encode() if body else None
    return urllib.request.urlopen(urllib.request.Request(BASE + path, data, headers), timeout=90)


def events(response):
    """(event name, parsed data) pairs from a server-sent event stream."""
    name = ""
    for raw in response:
        line = raw.decode("utf-8").strip()
        if line.startswith("event:"):
            name = line[6:].strip()
        elif line.startswith("data:") and line[5:].strip() != "[DONE]":
            yield name, json.loads(line[5:])
            name = ""


def chat(key, prompt):
    start, first, text = time.perf_counter(), None, ""
    body = {"messages": [{"role": "user", "content": prompt}], "stream": True}
    with request("/v1/chat/completions", key, body) as r:
        for _, data in events(r):
            piece = (data.get("choices") or [{}])[0].get("delta", {}).get("content")
            if piece:
                first = first or time.perf_counter() - start
                text += piece
    first_text = f"{first:.2f}s" if first else "none"
    print(f"chat: first text {first_text}, done {time.perf_counter() - start:.2f}s: {text[:100]!r}")


def run(key):
    with request("/v1/runs", key, {"input": PROMPTS[0]}) as r:
        run_id = json.load(r)["run_id"]
    seen = []
    with request(f"/v1/runs/{run_id}/events", key) as r:
        for name, data in events(r):
            kind = data.get("event") or data.get("type") or name
            if kind not in seen:
                seen.append(kind)
            if kind in ("run.completed", "run.failed", "run.cancelled"):
                break
    print("run events:", ", ".join(seen))


def main():
    key = secrets.token_hex(24)
    env = os.environ | {"API_SERVER_ENABLED": "true", "API_SERVER_KEY": key}
    log = tempfile.NamedTemporaryFile("w+", delete=False, suffix=".log", encoding="utf-8", errors="replace")
    gateway = subprocess.Popen([shutil.which("hermes"), "gateway", "run"], env=env, stdout=log, stderr=log)
    print("gateway log:", log.name)
    try:
        start = time.perf_counter()
        while True:
            try:
                with request("/v1/toolsets", key) as r:
                    toolsets = json.load(r)
                break
            except (urllib.error.URLError, ConnectionError, TimeoutError):
                if gateway.poll() is not None or time.perf_counter() - start > 90:
                    raise SystemExit("gateway API did not come up, see the log")
                time.sleep(1)
        print(f"gateway up in {time.perf_counter() - start:.1f}s")
        print("toolsets:", json.dumps(toolsets)[:1500])
        for step in [lambda p=p: chat(key, p) for p in PROMPTS] + [lambda: run(key)]:
            try:
                step()
            except urllib.error.HTTPError as e:
                print("HTTP", e.code, e.read()[:300])
    finally:
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(gateway.pid)], capture_output=True)


if __name__ == "__main__":
    main()
