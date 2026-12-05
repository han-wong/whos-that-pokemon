import pytest

from pokemon import create_app


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("FLASK_DATABASE_URL", "postgres://user:pass@localhost:5432/testdb")
    monkeypatch.setenv("FLASK_SECRET_KEY", "test-secret")
    monkeypatch.setenv("FLASK_SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("FLASK_SUPABASE_ANON_KEY", "anon-key")
    monkeypatch.setattr("pokemon.database._ensure_db", lambda: None)
    return create_app().test_client()


def lost_game(score):
    return {
        "game_id": "g1", "user_id": None, "player": None, "lives": 0, "score": score,
        "streak": 0, "masked_name": "P I K A C H U", "guessed_letters": "", "pokedex_number": 25,
    }


@pytest.fixture
def game_over(monkeypatch):
    """Stub the database for one finished game and record saves."""
    saved = []

    def setup(score, user=None, display_name=None):
        game = lost_game(score)
        monkeypatch.setattr("pokemon.game_logic.load_game", lambda *a, **k: game)
        monkeypatch.setattr("pokemon.game_logic.get_game_state", lambda g: ("It's PIKACHU!", 4040, "aW1n", None))
        monkeypatch.setattr("pokemon.game_repository.save_game", lambda g, **k: saved.append(dict(g)))
        monkeypatch.setattr("pokemon.play.get_current_user", lambda: user)
        monkeypatch.setattr(
            "pokemon.user_repository.get_user",
            lambda uid: {"display_name": display_name} if display_name else None,
        )
        monkeypatch.setattr("pokemon.auth.get_current_user", lambda: user)
        return game

    setup.saved = saved
    return setup


def test_logged_in_player_sees_the_reveal_and_the_score_is_saved(client, game_over):
    game_over(score=120, user={"id": "u1", "email": "a@b.c"}, display_name="Han")

    response = client.get("/play?game_id=g1")
    html = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "It&#39;s PIKACHU!" in html
    assert "Score saved as" in html and "Han" in html
    assert game_over.saved and game_over.saved[0]["player"] == "Han"


def test_zero_points_offers_no_save(client, game_over):
    game_over(score=0)

    html = client.get("/play?game_id=g1").get_data(as_text=True)

    assert "No points this time." in html
    assert 'name="player-name"' not in html
    assert not game_over.saved


def test_zero_points_logged_in_is_not_saved(client, game_over):
    game_over(score=0, user={"id": "u1", "email": "a@b.c"}, display_name="Han")

    html = client.get("/play?game_id=g1").get_data(as_text=True)

    assert "No points this time." in html
    assert not game_over.saved


def test_guest_with_points_gets_the_name_form(client, game_over):
    game_over(score=120)

    html = client.get("/play?game_id=g1").get_data(as_text=True)

    assert 'name="player-name"' in html
    assert not game_over.saved
