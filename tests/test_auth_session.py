import pytest
from flask import Flask, session
from werkzeug.exceptions import Unauthorized

from pokemon import pages


def make_app(monkeypatch, environment="Production"):
    app = Flask(__name__)
    app.config.update(SECRET_KEY="test-secret", ENVIRONMENT=environment)
    app.register_blueprint(pages.bp)
    monkeypatch.setattr(
        pages,
        "get_user_from_access_token",
        lambda token: {"id": "user-id", "email": "user@example.com"}
        if token == "valid-token"
        else None,
    )
    return app


def test_session_endpoint_sets_http_only_secure_cookie(monkeypatch):
    app = make_app(monkeypatch)

    with app.test_request_context(
        "/auth/session",
        method="POST",
        json={"access_token": "valid-token"},
        headers={"X-CSRF-Token": "csrf-token"},
    ):
        session["csrf_token"] = "csrf-token"
        response = pages.create_auth_session()

    assert response.status_code == 200
    assert response.get_json() == {"next": None}
    cookie = response.headers["Set-Cookie"]
    assert "HttpOnly" in cookie
    assert "Secure" in cookie
    assert "SameSite=Lax" in cookie


def test_session_endpoint_rejects_invalid_token(monkeypatch):
    app = make_app(monkeypatch)

    with app.test_request_context(
        "/auth/session",
        method="POST",
        json={"access_token": "invalid-token"},
        headers={"X-CSRF-Token": "csrf-token"},
    ):
        session["csrf_token"] = "csrf-token"
        with pytest.raises(Unauthorized):
            pages.create_auth_session()


@pytest.fixture
def client(monkeypatch):
    from pokemon import create_app
    monkeypatch.setenv("FLASK_DATABASE_URL", "postgres://user:pass@localhost:5432/testdb")
    monkeypatch.setenv("FLASK_SECRET_KEY", "test-secret")
    monkeypatch.setenv("FLASK_SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("FLASK_SUPABASE_ANON_KEY", "anon-key")
    monkeypatch.setattr("pokemon.database._ensure_db", lambda: None)
    monkeypatch.setattr(pages, "get_user_from_access_token", lambda token: {"id": "user-id", "email": "a@b.c"})
    return create_app().test_client()


def finished_guest_game(score, player=None, user_id=None):
    return {"game_id": "g1", "lives": 0, "score": score, "player": player, "user_id": user_id}


@pytest.mark.parametrize("game, expected", [
    (finished_guest_game(120), "/play?game_id=g1"),            # lost as a guest, not saved yet
    (finished_guest_game(0), None),                            # no points: nothing to save
    (finished_guest_game(120, player="Ash"), None),            # already saved under a name
    (finished_guest_game(120, user_id="someone-else"), None),  # another player's game
    (dict(finished_guest_game(120), lives=3), None),           # still in play
])
def test_logging_in_after_losing_goes_back_to_save_the_score(client, monkeypatch, game, expected):
    monkeypatch.setattr("pokemon.game_logic.load_game", lambda game_id, **k: game if game_id == "g1" else None)
    with client.session_transaction() as s:
        s["csrf_token"] = "t"
        s["game_id"] = "g1"

    response = client.post("/auth/session", json={"access_token": "valid-token"}, headers={"X-CSRF-Token": "t"})

    assert response.status_code == 200
    assert response.get_json() == {"next": expected}
