from pokemon.database import get_db



def record_solved(pokedex_number, commit=True):
    """Increment the solved counter for a Pokémon."""
    db = get_db()
    cur = db.cursor()
    cur.execute(
        """INSERT INTO pokemon_stats (pokedex_number, solved, failed)
           VALUES (%s, 1, 0)
           ON CONFLICT (pokedex_number)
           DO UPDATE SET solved = pokemon_stats.solved + 1""",
        (str(pokedex_number),),
    )
    if commit:
        db.commit()


def record_failed(pokedex_number, commit=True):
    """Increment the failed counter for a Pokémon."""
    db = get_db()
    cur = db.cursor()
    cur.execute(
        """INSERT INTO pokemon_stats (pokedex_number, solved, failed)
           VALUES (%s, 0, 1)
           ON CONFLICT (pokedex_number)
           DO UPDATE SET failed = pokemon_stats.failed + 1""",
        (str(pokedex_number),),
    )
    if commit:
        db.commit()
