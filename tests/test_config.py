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

    for filename in ["app.css", "play.js", "site.js", "auth.js", "reset.js", "vendor/supabase.js", "wow_1.png", "bg.png"]:
        assert client.get(f"/static/{filename}").status_code == 200, filename


def test_responses_carry_security_headers(monkeypatch):
    setup_valid_env(monkeypatch)
    monkeypatch.setattr("pokemon.database._ensure_db", lambda: None)

    response = create_app().test_client().get("/auth")

    csp = response.headers["Content-Security-Policy"]
    assert "script-src 'self'" in csp
    assert "frame-ancestors 'none'" in csp
    assert "connect-src 'self' https://example.supabase.co" in csp
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"


def test_login_page_loads_no_third_party_scripts(monkeypatch):
    setup_valid_env(monkeypatch)
    monkeypatch.setattr("pokemon.database._ensure_db", lambda: None)

    html = create_app().test_client().get("/auth").get_data(as_text=True)

    assert "cdn.jsdelivr.net" not in html
    assert "<script>" not in html
    assert "onclick=" not in html


def test_session_cookie_is_secure_outside_development(monkeypatch):
    setup_valid_env(monkeypatch)
    monkeypatch.setenv("FLASK_ENVIRONMENT", "Production")
    monkeypatch.setattr("pokemon.database._ensure_db", lambda: None)

    app = create_app()

    assert app.config["SESSION_COOKIE_SECURE"] is True
    assert app.config["SESSION_COOKIE_HTTPONLY"] is True


def test_password_reset_pages(monkeypatch):
    setup_valid_env(monkeypatch)
    monkeypatch.setattr("pokemon.database._ensure_db", lambda: None)
    client = create_app().test_client()

    login = client.get("/auth").get_data(as_text=True)
    assert 'id="auth-forgot"' in login
    assert 'data-reset-path="/auth/reset"' in login

    reset = client.get("/auth/reset")
    html = reset.get_data(as_text=True)
    assert reset.status_code == 200
    assert 'id="reset-form"' in html
    assert "reset.js" in html
    assert "<script>" not in html
