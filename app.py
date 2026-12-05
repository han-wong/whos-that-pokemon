"""Entrypoint for Vercel, which looks for a Flask instance named `app` here.

Locally and on Render the app is still started with the factory:
    flask --app pokemon run --debug
    gunicorn "pokemon:create_app()"
"""
from pokemon import create_app

app = create_app()
