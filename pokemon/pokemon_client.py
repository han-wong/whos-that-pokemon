"""Pokémon names, sprites and silhouettes.

This used to call a separate image API service (stone-cedar-potassium).
It now does the same work in-process: names come from a bundled Pokédex
list, sprites are fetched from pokemondb.net, and silhouettes are made
with Pillow.
"""
import base64
import io
import json
from functools import lru_cache
from pathlib import Path

import requests
from flask import current_app
from PIL import Image

SPRITE_BASE_URL = "https://img.pokemondb.net/sprites/home/normal/"
SPRITE_TIMEOUT_SECONDS = 10
# Pixels brighter than this (in grayscale) stay white in the silhouette;
# everything else becomes black. Matches the old OpenCV threshold.
SILHOUETTE_THRESHOLD = 240

POKEDEX_PATH = Path(__file__).parent / "data" / "pokedex.json"

cache = {}


@lru_cache(maxsize=1)
def load_pokedex():
    """Pokédex number (as a string) -> {"name": ..., "sprite": ...}."""
    with POKEDEX_PATH.open(encoding="utf-8") as f:
        return json.load(f)


def fetch_sprite(filename):
    """Download a sprite PNG from pokemondb.net and return its bytes."""
    url = SPRITE_BASE_URL + filename
    try:
        res = requests.get(url, timeout=SPRITE_TIMEOUT_SECONDS)
        res.raise_for_status()
    except requests.exceptions.RequestException as e:
        current_app.logger.error(f"fetch_sprite: request to {url} failed: {e}")
        raise
    return res.content


def make_silhouette(png_bytes):
    """Turn a sprite PNG into a silhouette PNG.

    Keeps the sprite's alpha channel. Every visible pixel becomes black,
    except near-white pixels (grayscale above SILHOUETTE_THRESHOLD), which
    stay white. Fully transparent pixels are stored as transparent white.
    """
    image = Image.open(io.BytesIO(png_bytes)).convert("RGBA")
    red, green, blue, alpha = image.split()

    # Treat fully transparent pixels as white before measuring brightness.
    transparent = alpha.point(lambda a: 255 if a == 0 else 0)
    white = Image.new("L", image.size, 255)
    rgb = Image.merge("RGB", (
        Image.composite(white, red, transparent),
        Image.composite(white, green, transparent),
        Image.composite(white, blue, transparent),
    ))

    mask = rgb.convert("L").point(lambda v: 255 if v > SILHOUETTE_THRESHOLD else 0)
    silhouette = Image.merge("RGBA", (mask, mask, mask, alpha))

    out = io.BytesIO()
    silhouette.save(out, format="PNG")
    return out.getvalue()


def fetch_pokemon(pokedex_number):
    """Build {"name", "original", "silhouette"} for one Pokémon (no cache).

    "original" and "silhouette" are base64-encoded PNGs, the same shape the
    old image API returned.
    """
    entry = load_pokedex().get(str(pokedex_number))
    if entry is None:
        raise KeyError(f"No Pokémon with Pokédex number {pokedex_number}")

    sprite = fetch_sprite(entry["sprite"])
    return {
        "name": entry["name"],
        "original": base64.b64encode(sprite).decode("ascii"),
        "silhouette": base64.b64encode(make_silhouette(sprite)).decode("ascii"),
    }


def get_pokemon(pokedex_number):
    """Cached lookup of a Pokemon's name/original/silhouette data."""
    if pokedex_number not in cache:
        pokemon = fetch_pokemon(pokedex_number)
        pokemon["name"] = pokemon["name"].upper()
        cache[pokedex_number] = pokemon
    return cache[pokedex_number]
