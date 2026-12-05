import pytest

from pokemon import create_app


def setup_valid_env(monkeypatch):
    monkeypatch.setenv("FLASK_DATABASE_URL", "postgres://user:pass@localhost:5432/testdb")
    monkeypatch.setenv("FLASK_SECRET_KEY", "test-secret")
    monkeypatch.setenv("FLASK_SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("FLASK_SUPABASE_ANON_KEY", "anon-key")


def test_create_app_requires_all_required_config(monkeypatch):
    setup_valid_env(monkeypatch)
    monkeypatch.delenv("FLASK_DATABASE_URL", raising=False)
    monkeypatch.delenv("FLASK_SECRET_KEY", raising=False)

    with pytest.raises(RuntimeError, match=r"Missing required config: .*DATABASE_URL.*SECRET_KEY"):
        create_app()


def test_create_app_rejects_invalid_urls(monkeypatch):
    setup_valid_env(monkeypatch)
    monkeypatch.setenv("FLASK_SUPABASE_URL", "not-a-valid-url")

    with pytest.raises(RuntimeError, match="SUPABASE_URL must be a valid URL"):
        create_app()


def test_static_files_are_served_from_public(monkeypatch):
    setup_valid_env(monkeypatch)
    monkeypatch.setattr("pokemon.database._ensure_db", lambda: None)

    client = create_app().test_client()

    for filename in ["style.css", "base.js", "play.js", "wow_1.png", "bg.png"]:
        assert client.get(f"/static/{filename}").status_code == 200, filename
