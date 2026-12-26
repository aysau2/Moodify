"""Pure recommendation rules, independent of Flask and the data source."""

import random

# Energy ranges from 1 (quiet) to 10 (intense).
ENERGY = {
    "Happy": 8, "Sad": 3, "Romantic": 5, "Energetic": 10,
    "Calm": 2, "Nostalgic": 5, "Angry": 9, "Melancholic": 3,
}
GENRES = ("Pop", "Indie", "Bollywood", "Classical", "R&B", "Rock", "Jazz", "Lo-fi")
LANGUAGES = ("Hindi", "English", "Korean", "Spanish")
LIMIT = 6


def recommend(songs, mood, genre="Any", language="Any", previous=None):
    """Rank exact matches. A shuffle favours tracks outside the last batch."""
    matches = [
        song for song in songs
        if mood in song["moods"]
        and (genre == "Any" or song["genre"] == genre)
        and (language == "Any" or song["language"] == language)
    ]

    def distance(song):
        return abs(song["energy"] - ENERGY[mood])

    if previous is None:
        matches.sort(key=distance)
    else:
        # Keep fresh songs first and vary the order among similar energy levels.
        random.shuffle(matches)
        matches.sort(key=lambda song: (song["id"] in previous, distance(song) // 3))
        if len(matches) > 1 and [s["id"] for s in matches[:LIMIT]] == previous:
            matches[0], matches[1] = matches[1], matches[0]

    return [song["id"] for song in matches[:LIMIT]], len(matches)
