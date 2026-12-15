import io
import json

import pytest

from evie.src.providers import hermes
from evie.utils import config


def fake_server(monkeypatch, enabled, sse=b""):
    sent = []

    def urlopen(request, timeout):
        sent.append(request)
        if request.full_url.endswith("/v1/toolsets"):
            return io.BytesIO(json.dumps({"data": [{"name": n, "enabled": True} for n in enabled]}).encode())
        return io.BytesIO(sse)

    monkeypatch.setattr(config, "HERMES_API_KEY", "test-key")
    monkeypatch.setattr(hermes.urllib.request, "urlopen", urlopen)
    return sent


def test_refuses_hermes_that_can_control_the_pc(monkeypatch):
    fake_server(monkeypatch, ["web", "terminal"])
    with pytest.raises(RuntimeError, match="terminal"):
        hermes.HermesProvider("")


def test_streams_text_and_sends_only_the_new_message(monkeypatch):
    sse = (b'data: {"choices":[{"delta":{"role":"assistant"}}]}\n\n'
           b'data: {"choices":[{"delta":{"content":"\\n\\n"}}]}\n\n'  # blank lines before the answer are dropped
           b'event: hermes.tool.progress\ndata: {"tool":"web_search"}\n\n'
           b'data: {"choices":[{"delta":{"content":"Hi "}}]}\n\n'
           b': keepalive\n\n'
           b'data: {"choices":[{"delta":{"content":"there"},"finish_reason":"stop"}]}\n\n'
           b'data: [DONE]\n\n')
    sent = fake_server(monkeypatch, ["web", "memory"], sse)
    provider = hermes.HermesProvider("")
    assert list(provider.stream("hello")) == ["Hi ", "there"]
    assert [m["role"] for m in json.loads(sent[-1].data)["messages"]] == ["system", "user"]
    assert sent[-1].get_header("X-hermes-session-id") == provider.session


def test_starts_hermes_when_it_is_not_running(monkeypatch):
    import subprocess
    up, started = [False], []

    def urlopen(request, timeout):
        if not up[0]:
            raise hermes.urllib.error.URLError("refused")
        return io.BytesIO(json.dumps({"data": [{"name": "web", "enabled": True}]}).encode())

    def run(argv, **kw):
        started.append(argv[1:3])
        up[0] = True
        return subprocess.CompletedProcess(argv, 0)

    monkeypatch.setattr(config, "HERMES_API_KEY", "k")
    monkeypatch.setattr(hermes.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(hermes.shutil, "which", lambda n: "hermes.exe")
    monkeypatch.setattr(hermes.subprocess, "run", run)
    hermes.HermesProvider("")
    assert started == [["gateway", "ensure"]]
