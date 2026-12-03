import io
import json

import pytest

from evie.providers import hermes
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
