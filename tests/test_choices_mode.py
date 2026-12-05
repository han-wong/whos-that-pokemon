import pytest

from pokemon import game_logic, game_repository, pokemon_client, pokemon_repository

NAMES = {1: "BULBASAUR", 4: "CHARMANDER", 7: "SQUIRTLE", 25: "PIKACHU", 133: "EEVEE"}


@pytest.fixture
def fake_pokemon(monkeypatch):
    monkeypatch.setattr(
        pokemon_client, "get_pokemon",
        lambda n: {"name": NAMES.get(int(n), f"POKEMON{int(n)}"), "original": "o", "silhouette": "s"},
    )


@pytest.fixture
def saved(monkeypatch):
    calls = []
    monkeypatch.setattr(game_repository, "save_game", lambda g, **k: calls.append(dict(g)) or g)
    monkeypatch.setattr(game_repository, "commit", lambda: None)
    monkeypatch.setattr(pokemon_repository, "record_solved", lambda n, **k: None)
    return calls


def choices_game(answer=25, lives=5, wrong="", score=0, streak=0):
    game = {
        "game_id": "g1", "mode": "choices", "pokedex_number": str(answer), "lives": lives,
        "score": score, "streak": streak, "guessed_letters": "", "choices": "1,4,7,25,133",
        "wrong_picks": wrong, "user_id": None, "player": None,
    }
    return game


@pytest.mark.parametrize("answer", [1, 151, 152, 386, 493, 649, 721, 809, 898])
def test_make_choices_gives_five_from_the_same_generation(answer):
    first, last = game_logic.generation_range(answer)
    picks = game_logic.split_numbers(game_logic.make_choices(answer))

    assert len(picks) == 5 and len(set(picks)) == 5
    assert answer in picks
    assert all(first <= n <= last for n in picks)


def test_right_pick_solves_the_round(app_context, fake_pokemon, saved):
    game = choices_game()
    game["masked_name"] = game_logic.get_masked_name(game)

    assert game_logic.pick(game, 25) == "correct"
    game["masked_name"] = game_logic.get_masked_name(game)
    assert game_logic.get_round_outcome(game) == "won_round"
    assert game["lives"] == 5


def test_wrong_pick_costs_a_heart_and_is_remembered(app_context, fake_pokemon, saved):
    game = choices_game()
    game["masked_name"] = game_logic.get_masked_name(game)

    assert game_logic.pick(game, 4) == "wrong"
    assert game["lives"] == 4
    assert game["wrong_picks"] == "4"
    # The same wrong name can't cost a second heart.
    assert game_logic.pick(game, 4) == "ignored"
    assert game["lives"] == 4


def test_last_heart_ends_the_game(app_context, fake_pokemon, saved):
    game = choices_game(lives=1)
    game["masked_name"] = game_logic.get_masked_name(game)

    assert game_logic.pick(game, 7) == "over"
    assert game["lives"] == 0


def test_pick_ignores_names_that_are_not_options(app_context, fake_pokemon, saved):
    game = choices_game()
    game["masked_name"] = game_logic.get_masked_name(game)

    assert game_logic.pick(game, 150) == "ignored"
    assert not saved


def test_next_round_keeps_hearts_and_deals_new_choices(app_context, fake_pokemon, saved):
    game = choices_game(lives=3, streak=2, score=100)
    game["guessed_letters"] = "ACHIKPU"

    result, (points, parts) = game_logic.load_next_pokemon(game)

    assert game["lives"] == 3  # not refilled in this mode
    assert game["wrong_picks"] == ""
    assert int(game["pokedex_number"]) in game_logic.split_numbers(game["choices"])
    # first try (no wrong picks): 100 + 50 + 2 solved * 10
    assert points == 170
    assert game["score"] == 270


def test_choice_points_without_first_try():
    total, parts = game_logic.choice_round_points(first_try=False, solved_before=0)
    assert total == 100
    assert dict(parts)["First try"] == 0


@pytest.fixture
def client(monkeypatch):
    from pokemon import create_app
    monkeypatch.setenv("FLASK_DATABASE_URL", "postgres://user:pass@localhost:5432/testdb")
    monkeypatch.setenv("FLASK_SECRET_KEY", "test-secret")
    monkeypatch.setenv("FLASK_SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("FLASK_SUPABASE_ANON_KEY", "anon-key")
    monkeypatch.setattr("pokemon.database._ensure_db", lambda: None)
    app = create_app()
    app.config["RATELIMIT_ENABLED"] = False
    return app.test_client()


def csrf(client):
    with client.session_transaction() as s:
        s["csrf_token"] = "t"
    return "t"


def test_pick_route_answers_json_for_a_wrong_pick(client, monkeypatch, fake_pokemon, saved):
    game = choices_game()
    monkeypatch.setattr(game_logic, "load_game", lambda *a, **k: dict(game, masked_name="_ _ _ _ _ _ _"))
    monkeypatch.setattr("pokemon.play.get_current_user", lambda: None)
    token = csrf(client)

    response = client.post("/pick?game_id=g1", data={"csrf_token": token, "pokedex_number": "4"},
                           headers={"Accept": "application/json"})

    assert response.get_json() == {"result": "wrong", "lives": 4}


def test_hi_scores_page_lists_the_chosen_mode(client, monkeypatch):
    asked = []
    monkeypatch.setattr(game_repository, "get_games_by_score", lambda mode: asked.append(mode) or [])

    html = client.get("/hi_scores?mode=choices").get_data(as_text=True)

    assert asked == ["choices"]
    assert "Pick from 5" in html and 'aria-current="page"' in html
