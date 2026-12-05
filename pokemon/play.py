from flask import (
    Blueprint,
    abort,
    current_app,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from pokemon import game_logic, game_repository, user_repository, pokemon_repository
from pokemon.auth import get_current_user
from pokemon.limits import limiter
from pokemon.csrf import validate_csrf

bp = Blueprint("play", __name__)


@bp.route("/hi_scores", methods=["GET"])
def hi_scores():
    """Render the leaderboard for one game mode (?mode=letters or choices)."""
    mode = request.args.get("mode", "letters")
    if mode not in game_logic.MODES:
        mode = "letters"
    games = game_repository.get_games_by_score(mode)
    return render_template("pages/hi-scores.html", games=games, mode=mode)


@bp.route("/new_game", methods=["POST"])
@limiter.limit("10 per minute")
def new_game():
    """Start a new game for the current user or guest and redirect to play."""
    validate_csrf()
    current_user = get_current_user()
    user_id = current_user["id"] if current_user else None
    mode = request.form.get("mode", "letters")
    game_id = game_logic.start_new_game(user_id=user_id, mode=mode)
    return redirect(url_for("play.play", game_id=game_id))


@bp.route("/pick", methods=["POST"])
@limiter.limit("60 per minute")
def pick():
    """Pick one of the five names in a "choices" game.

    A plain form post redirects back to the game; play.js asks for JSON so
    a wrong pick can update the page without reloading it."""
    validate_csrf()
    game_id = request.args.get("game_id")
    game = game_logic.load_game(game_id, for_update=True)
    if not game:
        abort(404)
    current_user = get_current_user()
    if not game_logic.is_game_owner(game, current_user["id"] if current_user else None):
        abort(403)
    try:
        pokedex_number = int(request.form.get("pokedex_number", ""))
    except ValueError:
        abort(400)

    result = game_logic.pick(game, pokedex_number)
    if request.accept_mimetypes.best == "application/json":
        return jsonify(result=result, lives=game["lives"])
    return redirect(url_for("play.play", game_id=game_id))


@bp.route("/cash_out", methods=["POST"])
def cash_out():
    """Handle a player cashing out of an active game and redirect appropriately."""
    validate_csrf()
    game_id = request.args.get("game_id")
    game = game_logic.load_game(game_id, for_update=True)

    if not game:
        return redirect(url_for("pages.home"))

    current_user = get_current_user()
    user_id = current_user["id"] if current_user else None
    if not game_logic.is_game_owner(game, user_id):
        return redirect(url_for("pages.home"))

    # Only allow cash out on active games with something to show for it
    if not game["lives"] or not game["score"]:
        return redirect(url_for("play.play", game_id=game_id))

    # Quitting counts as a fail for the current unsolved Pokémon
    failure_recorded = game_repository.mark_failure_recorded(game_id, commit=False)
    if failure_recorded:
        pokemon_repository.record_failed(game["pokedex_number"], commit=False)

    if current_user:
        profile = user_repository.get_user(current_user["id"])
        if profile:
            game["user_id"] = current_user["id"]
            game["player"] = profile["display_name"]
            game["lives"] = 0
            game_repository.save_game(game, commit=False)
            game_repository.commit()
            session.pop("game_id", None)
            return redirect(url_for("play.hi_scores", mode=game.get("mode", "letters")))
        # Logged in but no display name — fall through to game over screen
        # so they can set a name via the profile prompt

    # Guest or logged-in without a display name: drain lives to trigger game-over
    game["lives"] = 0
    game_repository.save_game(game, commit=False)
    game_repository.commit()
    return redirect(url_for("play.play", game_id=game_id))


@bp.route("/play", methods=["GET", "POST"])
def play():
    """Render the play view for the current game or handle profile submission on game over."""
    game_id = request.args.get("game_id")
    game = game_logic.load_game(game_id, for_update=True)

    if not game:
        return redirect(url_for("pages.home"))

    current_user = get_current_user()
    user_id = current_user["id"] if current_user else None
    if not game_logic.is_game_owner(game, user_id):
        return redirect(url_for("pages.home"))

    session["game_id"] = game_id

    # Game over — try to finalise the score. A game with no points has
    # nothing for the hi-score list, so it isn't saved under a name.
    if not game["lives"] and not game["player"] and game["score"]:
        current_user = get_current_user()
        if current_user:
            profile = user_repository.get_user(current_user["id"])
            if profile:
                # Logged-in user with a display name: save the score under
                # their name (user_id too, so the leaderboard JOIN always shows
                # their current name), then show the game-over page with the
                # Pokémon revealed rather than jumping to the hi-scores.
                game["user_id"] = current_user["id"]
                game["player"] = profile["display_name"]
                game_repository.save_game(game)
                session.pop("game_id", None)
            # Logged in but no display name set yet — fall through to show the
            # profile prompt in the template.

    if request.method == "POST" and request.form:
        validate_csrf()
        current_app.logger.debug(f"request.form = {request.form}")
        player = request.form.get("player-name") or ""

        if not game["lives"] and game["score"] and not game["player"] and 3 <= len(player) <= 20:
            game["player"] = player
            game_repository.save_game(game)
            session.pop("game_id", None)
            return redirect(url_for("play.hi_scores", mode=game.get("mode", "letters")))

    (message, hi_score, image, points) = game_logic.get_game_state(game)
    return render_template(
        "pages/play.html",
        alphabet="ABCDEFGHIJKLMNOPQRSTUVWXYZ",
        masked_name=game["masked_name"],
        lives=game["lives"],
        guessed_letters=game["guessed_letters"],
        message=message,
        hi_score=hi_score,
        player=game["player"],
        pokemon=image,
        score=game["score"],
        streak=game["streak"],
        points=points,
        mode=game.get("mode", "letters"),
        # A new Pokémon, nothing tried yet: the silhouette swoops in.
        fresh_round=not game["guessed_letters"] and not game.get("wrong_picks"),
        max_lives=game_logic.CHOICE_LIVES if game.get("mode") == "choices" else game_logic.LETTER_LIVES,
        choices=game_logic.get_choices(game) if game.get("mode") == "choices" and game["lives"] and "_" in game["masked_name"] else [],
    )
