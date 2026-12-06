from flask import (
    Blueprint,
    abort,
    current_app,
    jsonify,
    make_response,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from pokemon import game_logic
from pokemon import user_repository
from pokemon.auth import get_current_user, get_user_from_access_token
from pokemon.csrf import validate_csrf

bp = Blueprint("pages", __name__)


def unsaved_score_url(user_id):
    """The game page of this browser's last game, if it ended with points
    that aren't saved under a name yet and this user may claim it.

    A guest who loses and then logs in (or sets a display name) is sent
    back there, and the game page saves the score under their account."""
    game_id = session.get("game_id")
    game = game_logic.load_game(game_id) if game_id else None
    if (
        game
        and not game["lives"]
        and game["score"]
        and not game["player"]
        and game_logic.is_game_owner(game, user_id)
    ):
        return url_for("play.play", game_id=game_id)
    return None


@bp.route("/")
def home():
    """Render the home page and preserve an active game if one exists."""

    active_game_id = session.get("game_id")
    active_game = None

    if active_game_id:
        game = game_logic.load_game(active_game_id)
        if game and game["lives"] > 0:
            active_game = game

    return render_template("pages/home.html", active_game=active_game)


@bp.route("/about")
def about():
    """Render the about page."""

    return render_template("pages/about.html")


@bp.route("/auth")
def auth():
    """Render the authentication page where Supabase sign-in occurs."""

    return render_template("pages/auth.html")


@bp.route("/auth/reset")
def reset_password():
    """Page the password-reset email links to: choose a new password.

    The link's one-time login is in the URL fragment, which browsers never
    send to the server; reset.js reads it and talks to Supabase directly."""

    return render_template("pages/reset.html")


@bp.route("/auth/session", methods=["POST"])
def create_auth_session():
    """Verify a short-lived Supabase token before storing it in a secure cookie."""
    validate_csrf()
    payload = request.get_json(silent=True) or {}
    user = get_user_from_access_token(payload.get("access_token"))
    if not user:
        abort(401)

    secure_cookie = current_app.config.get(
        "AUTH_COOKIE_SECURE",
        current_app.config.get("ENVIRONMENT") != "Development",
    )
    # Tell the page where to go next: back to an unsaved score, if any.
    response = make_response(jsonify(next=unsaved_score_url(user["id"])), 200)
    response.set_cookie(
        "sb_access_token",
        payload["access_token"],
        max_age=3600,
        httponly=True,
        secure=secure_cookie,
        samesite="Lax",
        path="/",
    )
    return response


@bp.route("/logout", methods=["POST"])
def logout():
    """Log the current user out by deleting the auth cookie."""

    validate_csrf()
    response = make_response(redirect(url_for("pages.home")))
    response.delete_cookie("sb_access_token")
    return response


@bp.route("/profile", methods=["GET", "POST"])
def profile():
    """Render or submit the current user's profile display name."""
    current_user = get_current_user()
    if not current_user:
        return redirect(url_for("pages.auth"))

    user = user_repository.get_user(current_user["id"])
    error = None

    if request.method == "POST":
        validate_csrf()
        display_name = request.form.get("display_name", "").strip()
        if len(display_name) < 3 or len(display_name) > 20:
            error = "Name must be between 3 and 20 characters."
        else:
            try:
                if user:
                    user = user_repository.update_display_name(current_user["id"], display_name)
                else:
                    user = user_repository.create_user(current_user["id"], display_name)
                return redirect(unsaved_score_url(current_user["id"]) or url_for("pages.profile"))
            except ValueError as e:
                error = str(e)

    return render_template("pages/profile.html", user=user, error=error)
