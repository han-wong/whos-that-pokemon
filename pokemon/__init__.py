import os

from dotenv import load_dotenv
from flask import Flask
from flask_restful import Api
from pokemon import (
    database,
    errors,
    play,
    pages,
)
from pokemon import game_api as api_module
from pokemon.game_api import Game
from pokemon import auth
from pokemon import csrf
from pokemon import security_headers
from pokemon.limits import limiter
from urllib.parse import urlparse

load_dotenv()


REQUIRED_CONFIG = [
    "DATABASE_URL",
    "SECRET_KEY",
    "SUPABASE_URL",
    "SUPABASE_ANON_KEY",
]


def _validate_url(value, key, allowed_schemes):
    """Validate that a config value is a URL with an allowed scheme."""
    parsed = urlparse(value)
    if parsed.scheme not in allowed_schemes or not parsed.netloc:
        raise RuntimeError(
            f"{key} must be a valid URL with scheme {', '.join(sorted(allowed_schemes))}."
        )


def _validate_config(app):
    """Ensure required app config is present and has valid URL settings."""
    missing = [key for key in REQUIRED_CONFIG if not app.config.get(key)]
    if missing:
        raise RuntimeError(
            "Missing required config: " + ", ".join(missing)
        )

    _validate_url(app.config["DATABASE_URL"], "DATABASE_URL", {"postgres", "postgresql"})
    _validate_url(app.config["SUPABASE_URL"], "SUPABASE_URL", {"http", "https"})


def create_app():
    """Create and configure the Flask application for Pokemon Hangman."""
    # Static files live in public/static so Vercel can serve them from its CDN.
    # Flask serves the same folder when the app runs anywhere else.
    app = Flask(__name__, static_folder="../public/static")

    app.config.from_prefixed_env()
    app.config.setdefault("MAX_CONTENT_LENGTH", 16 * 1024)
    app.config.setdefault("RATELIMIT_STORAGE_URI", "memory://")
    _validate_config(app)
    # Flask's own session cookie (CSRF token, current game): HTTPS-only
    # outside development, never readable by page scripts.
    # (Flask's defaults already exist, so setdefault wouldn't apply; set
    # them unless FLASK_SESSION_COOKIE_* says otherwise.)
    if "FLASK_SESSION_COOKIE_SECURE" not in os.environ:
        app.config["SESSION_COOKIE_SECURE"] = app.config.get("ENVIRONMENT") != "Development"
    if "FLASK_SESSION_COOKIE_SAMESITE" not in os.environ:
        app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    app.logger.setLevel(
        "DEBUG" if app.config.get("ENVIRONMENT") == "Development" else "INFO"
    )
    database.init_app(app)
    limiter.init_app(app)

    app.register_blueprint(pages.bp)
    app.register_blueprint(play.bp)
    app.register_error_handler(404, errors.page_not_found)
    app.after_request(security_headers.add_security_headers)
    app.context_processor(auth.inject_current_user)
    app.context_processor(csrf.inject_csrf_token)
    app.logger.debug(f"Current Environment: {app.config.get('ENVIRONMENT')}")

    rest_api = Api(app)
    rest_api.add_resource(Game, '/game', endpoint='game')
    return app


if __name__ == "__main__":
    create_app()
