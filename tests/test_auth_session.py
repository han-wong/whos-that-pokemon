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

    assert response.status_code == 204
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
