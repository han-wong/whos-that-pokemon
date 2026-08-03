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

load_dotenv()


def create_app():
    app = Flask(__name__)

    app.config.from_prefixed_env()
    app.logger.setLevel(
        "DEBUG" if app.config.get("ENVIRONMENT") == "Development" else "INFO"
    )
    database.init_app(app)

    app.register_blueprint(pages.bp)
    app.register_blueprint(play.bp)
    app.register_error_handler(404, errors.page_not_found)
    app.context_processor(auth.inject_current_user)
    app.logger.debug(f"Current Environment: {app.config.get('ENVIRONMENT')}")

    rest_api = Api(app)
    rest_api.add_resource(Game, '/game', endpoint='game')
    return app


if __name__ == "__main__":
    create_app()
