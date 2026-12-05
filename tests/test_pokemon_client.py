import base64
import io

import pytest
from PIL import Image

from pokemon import pokemon_client


def png_bytes(pixels, size):
    image = Image.new("RGBA", size)
    image.putdata(pixels)
    out = io.BytesIO()
    image.save(out, format="PNG")
    return out.getvalue()


def silhouette_pixels(png):
    image = Image.open(io.BytesIO(png)).convert("RGBA")
    return [image.getpixel((x, y)) for y in range(image.height) for x in range(image.width)]


def test_silhouette_blacks_out_visible_pixels_and_keeps_alpha():
    sprite = png_bytes([(200, 30, 30, 255), (10, 200, 10, 128), (0, 0, 0, 0)], (3, 1))

    assert silhouette_pixels(pokemon_client.make_silhouette(sprite)) == [
        (0, 0, 0, 255),        # opaque colour -> black
        (0, 0, 0, 128),        # semi-transparent keeps its alpha
        (255, 255, 255, 0),    # transparent stays transparent (stored as white)
    ]


def test_silhouette_keeps_near_white_pixels_white():
    sprite = png_bytes([(250, 250, 250, 255), (240, 240, 240, 255)], (2, 1))

    assert silhouette_pixels(pokemon_client.make_silhouette(sprite)) == [
        (255, 255, 255, 255),  # brighter than the threshold
        (0, 0, 0, 255),        # exactly at the threshold -> black
    ]


def test_pokedex_has_every_number_from_1_to_898():
    pokedex = pokemon_client.load_pokedex()

    assert sorted(map(int, pokedex)) == list(range(1, 899))
    assert pokedex["279"] == {"name": "Pelipper", "sprite": "pelipper.png"}


def test_fetch_pokemon_builds_name_original_and_silhouette(monkeypatch, app_context):
    sprite = png_bytes([(200, 30, 30, 255)], (1, 1))
    requested = []
    monkeypatch.setattr(pokemon_client, "fetch_sprite", lambda f: requested.append(f) or sprite)

    pokemon = pokemon_client.fetch_pokemon(25)

    assert requested == ["pikachu.png"]
    assert pokemon["name"] == "Pikachu"
    assert base64.b64decode(pokemon["original"]) == sprite
    assert silhouette_pixels(base64.b64decode(pokemon["silhouette"])) == [(0, 0, 0, 255)]


def test_fetch_pokemon_rejects_unknown_numbers(app_context):
    with pytest.raises(KeyError):
        pokemon_client.fetch_pokemon(9999)
