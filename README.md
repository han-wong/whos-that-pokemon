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
## Deploying to Vercel
The app runs on Vercel as a single Python function in Frankfurt (`fra1`, next to the Supabase database).

- `app.py` is the entrypoint Vercel looks for. It calls `create_app()`.
- `vercel.json` sets the region and the function's 30 s time limit.
- `.python-version` pins Python 3.14.
- Static files live in `public/static/`, which Vercel serves from its CDN. Flask serves the same folder locally.

Set these environment variables in the Vercel project:

| Variable | Value |
|---|---|
| `FLASK_DATABASE_URL` | Supabase **transaction** pooler URL (port **6543**), which suits short-lived serverless connections |
| `FLASK_SECRET_KEY` | A long random string |
| `FLASK_SUPABASE_URL` | Your Supabase project URL |
| `FLASK_SUPABASE_ANON_KEY` | Your Supabase anon/public key |
| `FLASK_ENVIRONMENT` | `Production` (makes the login cookie `Secure`) |

Rate limiting (Flask-Limiter) keeps its counters in memory, so on Vercel each function instance counts separately. That's fine for a hobby game. Use a shared store such as Redis via `FLASK_RATELIMIT_STORAGE_URI` if it ever matters.

## Styling (Tailwind CSS + daisyUI)
The look comes from Tailwind CSS v4 and daisyUI 5, with a custom `pokedex` theme in `assets/app.css`.
The built file, `public/static/app.css`, is committed, so deploys need no Node step.
After changing a template's classes or `assets/app.css`, rebuild it:

- `npm install` (once)
- `npm run build:css`, or `npm run watch:css` while you work

## Security headers and scripts
Every response carries a Content-Security-Policy (`pokemon/security_headers.py`): only this site's own scripts, styles and images, browser requests only to this site and Supabase, and no framing by other sites. So templates have no inline `<script>` blocks or `onclick` handlers. Put code in `public/static/*.js`; for a submit button that should ask first, add `data-confirm="Question?"` (handled in `site.js`).

Supabase's login library is served from this site, not a CDN, because it runs on the page where people type their password. It's pinned in `package.json`. To update it: change the version, run `npm install`, then `npm run vendor`, and commit `public/static/vendor/supabase.js`.
