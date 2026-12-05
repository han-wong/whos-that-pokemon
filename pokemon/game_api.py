import re

from flask import abort, request

from flask_restful import Resource, fields, marshal_with, reqparse

from pokemon import game_logic, game_repository, user_repository
from pokemon.auth import get_current_user
from pokemon.limits import limiter
from pokemon.csrf import validate_csrf

game_fields = dict(
    masked_name=fields.String,
    game_id=fields.String,
    guessed_letters=fields.String,
    lives=fields.Integer,
    player=fields.String,
    score=fields.Integer,
    streak=fields.Integer,
)


def min_length(min_length):
    """Return a validator that enforces a minimum string length."""
    def validate(s):
        if len(s) >= min_length:
            return s
        raise ValueError("String must be at least %i characters long" % min_length)
    return validate


def parse_guesses():
    """Read a bounded batch of alphabetic guesses from a JSON request."""
    payload = request.get_json(silent=True)
    guesses = payload.get("guessed_letters") if isinstance(payload, dict) else None
    if not isinstance(guesses, str) or not re.fullmatch(r"[A-Za-z]{1,26}", guesses):
        abort(400, "Invalid guess. Submit one to 26 letters A-Z.")
    return guesses.upper()


def parse_player_name():
    """Read a bounded guest display name from a JSON request."""
    payload = request.get_json(silent=True)
    name = payload.get("name") if isinstance(payload, dict) else None
    if not isinstance(name, str):
        abort(400, "A display name is required.")
    name = name.strip()
    if not 3 <= len(name) <= 20:
        abort(400, "Display name must be between 3 and 20 characters.")
    return name


class Game(Resource):
    """RESTful resource for creating, reading, and updating games."""

    def __init__(self):
        self.reqparse = reqparse.RequestParser()
        self.reqparse.add_argument('game_id', location="args", type=str)
        super(Game, self).__init__()

    @marshal_with(game_fields)
    @limiter.limit("60 per minute")
    def get(self):
        game_id = self.reqparse.parse_args()["game_id"]
        game = game_logic.load_game(game_id)
        if not game:
            raise abort(404, 'Game not found!')

        current_user = get_current_user()
        user_id = current_user["id"] if current_user else None
        if not game_logic.is_game_owner(game, user_id):
            raise abort(403, 'You do not have access to this game.')

        return game, 200

    @marshal_with(game_fields)
    @limiter.limit("10 per minute")
    def post(self):
        validate_csrf()
        current_user = get_current_user()
        user_id = current_user["id"] if current_user else None
        game_id = game_logic.start_new_game(user_id=user_id)
        game = game_logic.load_game(game_id)
        return game, 201

    @marshal_with(game_fields)
    @limiter.limit("60 per minute")
    def put(self):
        validate_csrf()
        game_id = self.reqparse.parse_args()["game_id"]
        game = game_logic.load_game(game_id, for_update=True)
        if not game:
            raise abort(404, 'Game not found!')

        current_user = get_current_user()
        user_id = current_user["id"] if current_user else None
        if not game_logic.is_game_owner(game, user_id):
            raise abort(403, 'You do not have access to this game.')

        if not game["lives"]:
            if game["player"]:
                raise abort(400, 'Game is over!')
            if not game["score"]:
                raise abort(400, 'A game with no points is not saved.')
            if current_user:
                profile = user_repository.get_user(current_user["id"])
                if not profile:
                    raise abort(400, "Set a display name before finalising your score.")
                game["user_id"] = current_user["id"]
                game["player"] = profile["display_name"]
            else:
                game["player"] = parse_player_name()
            game_repository.save_game(game)
            return game, 201

        if game.get("mode") == "choices":
            raise abort(400, 'This game is played by picking a name, not letters.')

        guesses = parse_guesses()

        new_letters = "".join(
            dict.fromkeys(c for c in guesses if c not in game["guessed_letters"])
        )
        if not new_letters:
            raise abort(400, 'You already tried that guess!')

        game = game_logic.handle_guess(game, new_letters)
        return game, 201
