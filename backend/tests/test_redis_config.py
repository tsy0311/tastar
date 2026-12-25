"""Check password plumbing without contacting a real Redis server."""
import asyncio
from pathlib import Path
import yaml
from app.database import redis_client


def test_redis_connection_uses_configured_password(monkeypatch):
    monkeypatch.setattr(redis_client, "redis_client", None)
    monkeypatch.setattr(redis_client.settings, "REDIS_URL", "redis://localhost:6379")
    monkeypatch.setattr(redis_client.settings, "REDIS_PASSWORD", "dummy-test-only")
    async def check():
        connection = await redis_client.get_redis()
        try:
            opts = connection.connection_pool.connection_kwargs
            assert opts["password"] == "dummy-test-only"
            assert opts["host"] == "localhost"
        finally:
            await redis_client.close_redis()

    asyncio.run(check())


def test_compose_requires_password_and_authenticated_healthcheck():
    root = Path(__file__).resolve().parents[2]
    config = yaml.safe_load((root / "docker-compose.yml").read_text())["services"]["redis"]
    assert config["environment"]["REDIS_PASSWORD"].startswith("${REDIS_PASSWORD:?")
    assert '--requirepass "$$REDIS_PASSWORD"' in config["command"][-1]
    assert 'REDISCLI_AUTH="$$REDIS_PASSWORD"' in config["healthcheck"]["test"][-1]
    assert "grep -qx PONG" in config["healthcheck"]["test"][-1]
    assert config["ports"] == ["127.0.0.1:6379:6379"]
