# Who's That Pokémon? (Flask)

A hangman game where you guess Pokemon names, with a persistent hi-scores leaderboard.

## Dependencies

Pokémon names come from `pokemon/data/pokedex.json` (Pokédex #1–898). Sprites are fetched
from pokemondb.net on first use and the silhouettes are made with Pillow, all in this app.
(This used to be a separate image API service, `stone-cedar-potassium`, now merged in.)

## Create a virtual environment
- `python -m venv venv`
- `.\venv\Scripts\activate`

## Install dependencies
- `python -m pip install -r requirements.txt`

## Environment variables

Create a `.env` file in the project root with:

```
FLASK_ENVIRONMENT=Development
FLASK_DATABASE_URL=<your Supabase Postgres connection string>
FLASK_SECRET_KEY=<any random string, used for sessions>
FLASK_SUPABASE_URL=<your Supabase project URL>
FLASK_SUPABASE_ANON_KEY=<your Supabase anon/public key>
```

## Initialize git (for a fresh clone pointing at the existing GitHub repo)
- `git init`
- `git branch -m main`
- `git remote add origin git@github.com:han-wong/whos-that-pokemon.git`
- `git fetch origin`
- `git branch --set-upstream-to=origin/main main`
- `git reset --hard origin/main`

## Initialize or reset the database

The database schema is created automatically on app startup, but you can also
trigger it manually:
- `python -m flask --app pokemon init-db`

## Clean up old, unfinished games (optional maintenance)
- `python -m flask --app pokemon prune-games` (deletes unfinished games older than 7 days)
- `python -m flask --app pokemon prune-games --days 14` (custom window)

## For development use (auto-reload, debug pages):
- `python -m flask --app pokemon run --debug`

## For production use:
- `python -m gunicorn "pokemon:create_app()" -w 1 --log-file - --bind 0.0.0.0:$PORT`