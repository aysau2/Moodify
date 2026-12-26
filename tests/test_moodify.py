"""Run with python -m unittest discover -s tests -v."""

import itertools
import re
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

import catalog
from app import app, daily_song, songs
from recommender import ENERGY, GENRES, LANGUAGES, LIMIT, recommend


class MoodifyTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_home_has_unique_control_ids(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        ids = re.findall(r'\sid="([^"]+)"', html)
        self.assertEqual(len(ids), len(set(ids)))
        self.assertIn('button id="shuffle"', html)
        for mood in ENERGY:
            self.assertIn(f'data-mood="{mood}"', html)

    def test_catalogue(self):
        self.assertEqual(len({s["link"] for s in songs}), len(songs))
        self.assertEqual({s["genre"] for s in songs}, set(GENRES))
        self.assertTrue(set(LANGUAGES) <= {s["language"] for s in songs})
        for song in songs:
            self.assertRegex(song["link"], r"^https://(www\.youtube\.com/watch\?v=[\w-]{11}|open\.spotify\.com/track/\w{22})$")
            self.assertGreater((catalog.ROOT / "static" / song["artwork"]).stat().st_size, 1000)
        for mood in ENERGY:
            self.assertEqual(len(recommend(songs, mood)[0]), LIMIT)

    def test_all_filters_and_ranking(self):
        choices = itertools.product(ENERGY, ("Any", *GENRES), ("Any", *LANGUAGES))
        for mood, genre, language in choices:
            with self.subTest(mood=mood, genre=genre, language=language):
                ids, total = recommend(songs, mood, genre, language)
                expected = {
                    s["id"]: abs(ENERGY[mood] - s["energy"]) for s in songs
                    if mood in s["moods"] and genre in ("Any", s["genre"])
                    and language in ("Any", s["language"])
                }
                self.assertEqual(total, len(expected))
                self.assertEqual(len(ids), len(set(ids)))
                self.assertEqual([expected[i] for i in ids], sorted(expected.values())[:LIMIT])

    def test_shuffle_uses_fresh_songs_first(self):
        for mood in ENERGY:
            before, total = recommend(songs, mood)
            after, _ = recommend(songs, mood, previous=before)
            self.assertNotEqual(before, after)
            self.assertEqual(len(set(after) - set(before)), min(total - LIMIT, LIMIT))
            self.assertEqual(len(set(after)), LIMIT)

    def test_small_pool_shuffle(self):
        pool = [s for s in songs if "Happy" in s["moods"]][:2]
        ids = [s["id"] for s in pool]
        self.assertEqual(recommend(pool, "Happy", previous=ids)[0], ids[::-1])

    def test_endpoint(self):
        selection = {"mood": "Romantic", "language": "Hindi", "genre": "Bollywood"}
        result = self.client.post("/api/recommendations", json=selection)
        self.assertEqual(result.status_code, 200)
        self.assertTrue(result.json["ids"])
        self.assertEqual(result.json["ids"], recommend(songs, **selection)[0])
        selection["language"] = "Korean"
        result = self.client.post("/api/recommendations", json=selection)
        self.assertEqual(result.json, {"total": 0, "ids": []})

    def test_invalid_input(self):
        endpoint = "/api/recommendations"
        for body in [[], {}, {"mood": []}, {"mood": "Impossible"},
                     {"mood": "Happy", "language": "invalid"},
                     {"mood": "Calm", "genre": 0},
                     {"mood": "Calm", "previous": [True]},
                     {"mood": "Calm", "previous": [999999]},
                     {"mood": "Calm", "previous": "wrong"}]:
            response = self.client.post(endpoint, json=body)
            self.assertEqual(response.status_code, 400)
            self.assertIn("error", response.json)
        self.assertEqual(self.client.post(endpoint, data="{", content_type="application/json").status_code, 400)
        self.assertEqual(self.client.post(endpoint, json={"mood": "x"*5000}).status_code, 413)

    def test_daily_rotation(self):
        today = date.today()
        self.assertEqual(daily_song(today), daily_song(today))
        cycle = {daily_song(today + timedelta(days=i))["id"] for i in range(len(songs))}
        self.assertEqual(len(cycle), len(songs))

    def test_sqlite_round_trip(self):
        with tempfile.TemporaryDirectory() as temp:
            with patch.object(catalog, "DATABASE", Path(temp) / "test.db"):
                catalog.import_catalog()
                self.assertEqual(catalog.load_songs("sqlite"), catalog.load_songs())
