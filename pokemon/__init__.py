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
from pokemon.limits import limiter

load_dotenv()


def create_app():
    app = Flask(__name__)

    app.config.from_prefixed_env()
    app.config.setdefault("MAX_CONTENT_LENGTH", 16 * 1024)
    app.config.setdefault("RATELIMIT_STORAGE_URI", "memory://")
    app.logger.setLevel(
        "DEBUG" if app.config.get("ENVIRONMENT") == "Development" else "INFO"
    )
    database.init_app(app)
    limiter.init_app(app)

    app.register_blueprint(pages.bp)
    app.register_blueprint(play.bp)
    app.register_error_handler(404, errors.page_not_found)
    app.context_processor(auth.inject_current_user)
    app.context_processor(csrf.inject_csrf_token)
    app.logger.debug(f"Current Environment: {app.config.get('ENVIRONMENT')}")

    rest_api = Api(app)
    rest_api.add_resource(Game, '/game', endpoint='game')
    return app


if __name__ == "__main__":
    create_app()
