import pytest
from flask import Flask
from werkzeug.exceptions import BadRequest

from pokemon.csrf import get_csrf_token, validate_csrf


def test_csrf_validation_accepts_the_current_session_token():
    app = Flask(__name__)
    app.config["SECRET_KEY"] = "test-secret"
    with app.test_request_context("/profile", method="POST"):
        token = get_csrf_token()
    with app.test_request_context("/profile", method="POST", data={"csrf_token": token}):
        from flask import session
        session["csrf_token"] = token
        validate_csrf()


def test_csrf_validation_rejects_a_missing_token():
    app = Flask(__name__)
    app.config["SECRET_KEY"] = "test-secret"
    with app.test_request_context("/profile", method="POST"):
        with pytest.raises(BadRequest):
            validate_csrf()
