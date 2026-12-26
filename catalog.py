"""Load the JSON catalogue, or optionally import and use a SQLite copy."""

import json
import sqlite3
from contextlib import closing
from pathlib import Path
from urllib.parse import urlparse

from recommender import ENERGY, GENRES, LANGUAGES

ROOT = Path(__file__).resolve().parent
DATABASE = ROOT / "instance" / "songs.sqlite3"


def load_songs(source="json"):
    if source == "json":
        songs = json.loads((ROOT / "data/songs.json").read_text(encoding="utf-8"))
    elif source == "sqlite":
        if not DATABASE.exists():
            raise ValueError("Run python catalog.py before selecting SQLite.")
        with closing(sqlite3.connect(DATABASE)) as db:
            db.row_factory = sqlite3.Row
            songs = [dict(row) for row in db.execute("SELECT * FROM songs ORDER BY id")]
        for song in songs:
            song["moods"] = json.loads(song["moods"])
    else:
        raise ValueError("MOODIFY_SOURCE must be json or sqlite.")

    if not isinstance(songs, list) or not songs:
        raise ValueError("The catalogue must be a non-empty list.")
    ids = set()
    for song in songs:
        link = urlparse(song["link"])
        if not (
            type(song["id"]) is int and song["id"] > 0 and song["id"] not in ids
            and song["title"].strip() and song["artist"].strip()
            and song["genre"] in GENRES
            and song["language"] in (*LANGUAGES, "Instrumental")
            and isinstance(song["moods"], list) and song["moods"]
            and all(mood in ENERGY for mood in song["moods"])
            and type(song["energy"]) is int and 1 <= song["energy"] <= 10
            and link.scheme == "https" and link.netloc in ("open.spotify.com", "www.youtube.com")
            and (ROOT / "static" / song["artwork"]).is_file()
        ):
            raise ValueError(f"Invalid song or missing artwork for {song['title']}")
        ids.add(song["id"])
    return songs


def import_catalog():
    songs = load_songs()
    DATABASE.parent.mkdir(exist_ok=True)
    with closing(sqlite3.connect(DATABASE)) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS songs (
            id INTEGER PRIMARY KEY, title TEXT, artist TEXT, genre TEXT,
            language TEXT, moods TEXT, energy INTEGER, link TEXT, artwork TEXT
        )""")
        # Only replace the catalogue. User data lives separately in the browser.
        db.execute("DELETE FROM songs")
        for song in songs:
            db.execute("""INSERT INTO songs VALUES (
                :id, :title, :artist, :genre, :language, :moods, :energy, :link, :artwork
            )""", {**song, "moods": json.dumps(song["moods"])})
    print(f"Imported {len(songs)} songs into {DATABASE}")


if __name__ == "__main__":
    import_catalog()
