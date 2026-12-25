import importlib
import pytest


def load(monkeypatch, **env):
    for k in ("DEBUG", "JWT_SECRET", "SECRET_KEY"):
        monkeypatch.delenv(k, raising=False)
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    import app.core.config as config
    return importlib.reload(config).settings


def test_debug_defaults_to_false(monkeypatch):
    s = load(monkeypatch, JWT_SECRET="a" * 40, SECRET_KEY="b" * 40)
    assert s.DEBUG is False


def test_missing_secrets_fail_when_not_debug(monkeypatch):
    with pytest.raises(RuntimeError):
        load(monkeypatch)


def test_debug_generates_random_ephemeral_secrets(monkeypatch):
    s = load(monkeypatch, DEBUG="true")
    assert len(s.JWT_SECRET) >= 32 and len(s.SECRET_KEY) >= 32
    assert "change-in-production" not in s.JWT_SECRET + s.SECRET_KEY
    assert s.JWT_SECRET != s.SECRET_KEY


def test_explicit_secrets_are_used(monkeypatch):
    s = load(monkeypatch, JWT_SECRET="j" * 40, SECRET_KEY="k" * 40)
    assert s.JWT_SECRET == "j" * 40 and s.SECRET_KEY == "k" * 40


def test_placeholder_secret_rejected_when_not_debug(monkeypatch):
    with pytest.raises(RuntimeError):
        load(monkeypatch, JWT_SECRET="your-super-secret-jwt-key-change-in-production", SECRET_KEY="k" * 40)
