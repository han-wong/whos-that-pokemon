import re
import random
from flask import current_app
from pokemon import game_repository
from pokemon import pokemon_client
from pokemon import pokemon_repository

# Characters that map to a guessable A-Z equivalent
CHAR_MAP = {
    "É": "E",
    "♀": "F",
    "♂": "M",
    "2": "TWO",
}
MIN_POKEMON_NUMBER = 1
MAX_POKEMON_NUMBER = 899


def normalize_name(name):
    """Convert a raw Pokémon name to a guessable form using only A-Z and spaces.
    Non-letter characters are either transliterated via CHAR_MAP or dropped.
    Runs of spaces are collapsed to a single space and the result is stripped.
    Examples:
      "TYPE: NULL"  -> "TYPE NULL"
      "NIDORAN♀"   -> "NIDORAN F"
      "NIDORAN♂"   -> "NIDORAN M"
      "MR. MIME"    -> "MR MIME"
      "FLABÉBÉ"    -> "FLABEBE"
      "HO-OH"       -> "HO OH"
      "PORYGON2"    -> "PORYGON TWO"
    """
    result = []

    for ch in name:
        if ch in CHAR_MAP:
            result.append(CHAR_MAP[ch])

        elif ch.isalpha():
            result.append(ch)

        else:
            # Replace any non-letter (space, hyphen, colon, period, etc.) with a space
            result.append(" ")

    return re.sub(r" +", " ", "".join(result)).strip()


def start_new_game(user_id=None):
    """Pick a random starting Pokemon and create a fresh game. Returns the new game_id."""
    starting_pokemon = random.randrange(MIN_POKEMON_NUMBER, MAX_POKEMON_NUMBER)
    return game_repository.create_game(starting_pokemon, user_id=user_id)


def load_game(game_id, for_update=False):
    """Fetch a game row and enrich it with the current masked display word."""

    get_game = game_repository.get_game_for_update if for_update else game_repository.get_game
    game = get_game(game_id)
    if game:
        game = dict(game)
        game["masked_name"] = get_masked_name(game)
        return game


def get_masked_name(game):
    """Build the partially-revealed Pokemon name, e.g. 'P _ _ H A _ H U'.
    Operates on the normalized name so every character is either a space
    (always shown) or an A-Z letter the player can actually guess.
    """

    pokemon = pokemon_client.get_pokemon(game["pokedex_number"])
    name = normalize_name(pokemon["name"])
    current_app.logger.debug(f"get_masked_name, normalized name = {name}")

    return " ".join(
        [
            letter if letter == " " or letter in game["guessed_letters"] else "_"
            for letter in name
        ]
    )


def handle_guess(game, letters):
    """Apply one or more new guessed letters in order, updating lives/guessed_letters.
    Stops early if lives run out mid-batch. Writes to the database once, after the whole batch.
    """

    pokemon = pokemon_client.get_pokemon(game["pokedex_number"])
    name = normalize_name(pokemon["name"])
    changed = False

    for letter in letters.upper():
        if game["lives"] <= 0 or "_" not in game["masked_name"]:
            break

        if letter in game["guessed_letters"]:
            continue

        if letter not in name:
            game["lives"] -= 1

        game["guessed_letters"] += letter
        game["masked_name"] = get_masked_name(game)
        changed = True

    if changed:
        game_repository.save_game(game)

    return load_game(game["game_id"])


BASE_POINTS = 100
SHORT_NAME_LETTERS = 12  # names this long or longer get no short-name bonus
POINTS_PER_LETTER_UNDER = 10
POINTS_PER_LIFE = 10
POINTS_PER_SOLVED = 10


def round_points(name, lives_left, solved_before):
    """Points for solving one Pokemon, as (total, parts).

    - 100 base
    - short-name bonus: 10 for each letter under 12, since a short name gives
      fewer letters to go on (MEW +90, CRABOMINABLE +0)
    - 10 per life left when it was solved
    - 10 per Pokemon already solved this game

    parts is a list of (label, points) for the breakdown on the reveal.
    """
    letters = sum(1 for c in normalize_name(name) if c != " ")
    parts = [
        ("Base", BASE_POINTS),
        ("Short name", max(0, SHORT_NAME_LETTERS - letters) * POINTS_PER_LETTER_UNDER),
        ("Lives left", lives_left * POINTS_PER_LIFE),
        ("In a row", solved_before * POINTS_PER_SOLVED),
    ]
    return sum(p for _, p in parts), parts


def load_next_pokemon(game):
    """Round was won: award points, count it as solved, and move to a new Pokemon.

    game["streak"] counts the Pokemon solved this game (missing one ends the
    game, so that is also how many are solved in a row). Lives are reset
    after scoring so the lives bonus uses the lives left when it was solved.
    Returns the saved game and the round's points as (total, parts).
    """
    pokemon = pokemon_client.get_pokemon(game["pokedex_number"])
    points, parts = round_points(pokemon["name"], game["lives"], game["streak"])
    game["score"] += points
    pokemon_repository.record_solved(game["pokedex_number"], commit=False)
    game["streak"] += 1
    game["guessed_letters"] = ""
    game["lives"] = 7
    game["pokedex_number"] = random.randrange(MIN_POKEMON_NUMBER, MAX_POKEMON_NUMBER)
    saved_game = game_repository.save_game(game, commit=False)
    game_repository.commit()
    return saved_game, (points, parts)


def is_game_owner(game, user_id):
    """Return True if the request is allowed to act on this game.

    Rules:
    - Guest games (no user_id) are open to anyone.
    - User-owned games may only be acted on by that user.
    """
    return game.get("user_id") is None or game.get("user_id") == user_id


def get_round_outcome(game):
    """Pure decision, no side effects: what state is this round actually in?"""
    if not game["lives"]:
        return "game_over"
    if "_" in game["masked_name"]:
        return "guessing"
    return "won_round"



def get_game_state(game):
    """Orchestrates: checks the round outcome, applies the matching side effect
    (advance to next Pokemon / persist game-over), and returns what to display:
    (message, hi_score, image, points), where points is the solved round's
    (total, parts) and None otherwise."""

    pokemon = pokemon_client.get_pokemon(game["pokedex_number"])
    outcome = get_round_outcome(game)
    current_app.logger.debug(
        f"get_game_state, name = {pokemon['name']}, outcome = {outcome}"
    )

    if outcome == "guessing":
        return (
            "Who's That Pokémon?",
            game_repository.get_hi_score(),
            pokemon["silhouette"],
            None,
        )

    points = None
    if outcome == "won_round":
        _, points = load_next_pokemon(game)
    else:  # game_over
        # get_game_state is reached on every page load.  Claim the terminal
        # update atomically so refreshing a game-over page cannot inflate the
        # community failure rate.
        if game_repository.mark_failure_recorded(game["game_id"], commit=False):
            pokemon_repository.record_failed(game["pokedex_number"], commit=False)
            game_repository.commit()

    message = "It's {}!".format(pokemon["name"])
    return (message, game_repository.get_hi_score(), pokemon["original"], points)
