import pytest
from flask import Flask
from werkzeug.exceptions import BadRequest

from pokemon.game_api import parse_guesses


@pytest.mark.parametrize(
    "payload",
    [None, {}, {"guessed_letters": None}, {"guessed_letters": ""}, {"guessed_letters": "A1"}, {"guessed_letters": "A" * 27}],
)
def test_parse_guesses_rejects_missing_invalid_or_oversized_input(payload):
    app = Flask(__name__)
    with app.test_request_context("/game", method="PUT", json=payload):
        with pytest.raises(BadRequest):
            parse_guesses()


def test_parse_guesses_normalizes_valid_batch_to_uppercase():
    app = Flask(__name__)
    with app.test_request_context("/game", method="PUT", json={"guessed_letters": "aBc"}):
        assert parse_guesses() == "ABC"
