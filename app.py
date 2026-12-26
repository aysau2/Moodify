"""Moodify's web page and recommendation endpoint."""

import os
from datetime import date

from flask import Flask, jsonify, render_template, request

from catalog import load_songs
from recommender import ENERGY, GENRES, LANGUAGES, LIMIT, recommend

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 4096
songs = load_songs(os.getenv("MOODIFY_SOURCE", "json"))
song_ids = {song["id"] for song in songs}


def daily_song(day):
    # Rotate through the catalogue once per cycle, starting on launch day.
    offset = (day - date(2026, 12, 26)).days
    return songs[offset % len(songs)]


@app.get("/")
def home():
    return render_template(
        "index.html", songs=songs, daily=daily_song(date.today()),
        moods=ENERGY, genres=GENRES, languages=LANGUAGES,
    )


@app.post("/api/recommendations")
def recommendations():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error="Send a JSON object with a mood."), 400

    mood = data.get("mood")
    genre = data.get("genre", "Any")
    language = data.get("language", "Any")
    previous = data.get("previous")
    if not isinstance(mood, str) or mood not in ENERGY:
        return jsonify(error="Choose one of the eight moods."), 400
    if genre not in ("Any", *GENRES) or language not in ("Any", *LANGUAGES):
        return jsonify(error="Choose a valid genre and language."), 400
    if previous is not None and (
        not isinstance(previous, list) or len(previous) > LIMIT
        or any(type(item) is not int or item not in song_ids for item in previous)
    ):
        return jsonify(error="Invalid shuffle selection. Refresh the page."), 400

    ids, total = recommend(songs, mood, genre, language, previous)
    return jsonify(ids=ids, total=total)


@app.errorhandler(413)
def too_large(_error):
    return jsonify(error="Request too large."), 413


if __name__ == "__main__":
    app.run(port=5050)
