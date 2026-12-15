import os

from evie.utils import config


def test_child_env_drops_evie_keys(monkeypatch, tmp_path):
    """Programs Evie starts (Hermes, Claude Code) do not get the keys from Evie's .env."""
    env = tmp_path / ".env"
    env.write_text("NTFY_TOPIC=secret\nTELEGRAM_BOT_TOKEN=t\n", encoding="utf-8")
    monkeypatch.setattr(config, "ENV_FILE", env)
    monkeypatch.setenv("NTFY_TOPIC", "secret")
    monkeypatch.setenv("PATH_FOR_TEST", "kept")
    child = config.child_env()
    assert "NTFY_TOPIC" not in {k.upper() for k in child} and child["PATH_FOR_TEST"] == "kept"
    assert os.environ["NTFY_TOPIC"] == "secret"  # Evie itself still has it
