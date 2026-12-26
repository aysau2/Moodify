# Moodify

Moodify recommends up to six songs for a mood. The app includes a rotating daily pick, eight mood illustrations, optional genre and language filters, shuffle, search, favourites and a history of past mixes. It runs locally with Flask, HTML, CSS and vanilla JavaScript. No API keys or accounts are needed.

## Run the app

If the server is already running, open [Moodify](http://127.0.0.1:5050/). In the prepared Windows workspace, double-click `start.cmd` to start it again after stopping it. Leave that terminal open while using the app. Press Ctrl+C there to stop it. Only one server can use port 5050 at a time.

For a fresh copy, extract the ZIP, install Python 3.10 or newer with pip, and open a terminal in the folder containing `app.py`. Python 3.12 was used for testing.

### Windows PowerShell

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

If your Python installation provides `python` in place of `py`, use `python -m venv .venv` for the first line.

### macOS or Linux

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python app.py
```

Open [http://127.0.0.1:5050/](http://127.0.0.1:5050/) in your browser. Flask renders the HTML, so opening the template directly will not work. The bundled catalogue, fonts and images work offline once Flask is installed. Listening opens a new tab on Spotify or YouTube and needs internet access. Playback availability depends on the provider and region.

## How the app is built

### 1. Start with the song catalogue

[The JSON file](data/songs.json) has 71 songs. Each entry has a stable numeric ID, title, artist, genre, language, mood tags, energy from 1 to 10, direct listening URL and artwork path relative to `static/`. Tags and energy are hand-assigned examples. Instrumentals are available under **Any language**.

[The loader](catalog.py) validates the catalogue at startup. To add a song, copy an entry, assign an unused ID, edit its fields and add the artwork file. Restart the server to load the change. Keep existing IDs stable because the browser uses them to restore songs.

### 2. Filter and rank

[The recommendation rules](recommender.py) work independently of Flask.

1. Keep only songs tagged with the selected mood.
2. Require an exact match for each specified genre and language. **All genres** and **Any language** skip the corresponding check.
3. Sort by the absolute difference between a song's energy and the mood target. A smaller difference ranks higher. Ties keep catalogue order.
4. Return at most six IDs and the total number of matches. If none match, the interface offers to reset genre and language while retaining the mood.

| Mood | Target energy |
| --- | ---: |
| Happy | 8 |
| Sad | 3 |
| Romantic | 5 |
| Energetic | 10 |
| Calm | 2 |
| Nostalgic | 5 |
| Angry | 9 |
| Melancholic | 3 |

For **Calm**, an energy of 3 has distance 1. A song with energy 6 has distance 4, so the quieter song appears first.

**Shuffle** sends the previous IDs. The server puts unseen songs first, groups energy distances into bands of three and randomizes the order within each band. With few matches, songs may repeat. If all matches fit on screen, shuffle changes their order. The control is disabled below two matches.

### 3. Connect Flask to the interface

[The Flask app](app.py) renders [the page](templates/index.html) at `GET /`. The daily song uses the server's calendar date to rotate through the catalogue. Reloading on the same day keeps the same pick.

The browser sends JSON to `POST /api/recommendations`. A request can look like this.

```json
{"mood":"Romantic","genre":"Bollywood","language":"Hindi"}
```

The response contains `ids` and `total`. Add the last result's `ids` as `previous` to shuffle. Unknown filters and invalid IDs produce a 400 response. Requests larger than 4 KiB produce a 413 response. The browser offers a retry if loading fails.

### 4. Make the page interactive

[The JavaScript](static/app.js) updates the recommendations immediately on selection. It cancels older requests during fast changes. Type a title or artist in the search box to search the whole catalogue. Press / to focus search and Escape to exit it.

- Select a cover or **Listen now** to open the listening link.
- Select a heart to save or remove a favourite.
- Open **History** to restore a mix in its original order, including shuffled results. The last 30 successful user selections are retained. The initial Happy preview and empty results are skipped.
- **Clear history** asks for confirmation and keeps favourites.

Favourites and history use browser local storage for the current address. They stay on this device and browser profile. Changing the host or port changes the storage area. If storage is blocked, changes last for the current visit.

### 5. Adapt the design

[The stylesheet](static/style.css) uses responsive grids, native select controls, keyboard focus outlines, reduced-motion preferences and a locally bundled font. Song cards change from six to three to two columns. The eight mood cards wrap into two rows on smaller screens. [Artwork notes](ARTWORK.md) include image credits and the prompts for the original illustrations.

## Optional SQLite catalogue

JSON is the default. Stop the running server, then run these commands in PowerShell.

```powershell
.\.venv\Scripts\python.exe catalog.py
$env:MOODIFY_SOURCE = "sqlite"
.\.venv\Scripts\python.exe app.py
```

For macOS or Linux use the following commands.

```sh
.venv/bin/python catalog.py
MOODIFY_SOURCE=sqlite .venv/bin/python app.py
```

The importer creates `instance/songs.sqlite3`. Re-running it replaces the songs table contents with the current JSON catalogue. Run it again after editing JSON if you are using SQLite. To return to JSON, start the server with `MOODIFY_SOURCE` set to `json`. Both sources use the same ranking function. Switching catalogue storage leaves browser data alone.

## Tests

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

On macOS or Linux replace the executable with `.venv/bin/python`. The tests cover all 360 filter combinations, ranking, shuffle, catalogue integrity, validation, daily rotation, unique HTML IDs and SQLite import. They use a temporary database and require no network access. The listening links were checked against provider metadata during development. The tests check URL structure without contacting streaming services.

## Future extensions

- Replace the ranking step in `recommend()` with cosine similarity over encoded genres, moods and energy or a learned scoring function. Keep the same IDs in the response.
- Add a text input and a sentiment classifier that suggests a mood. Let the listener adjust it before filtering.
- Introduce authentication and per-user history tables for cross-device favourites and personalization. The existing history tracks recommendations, so actual listening feedback would need a separate event.
- Add a server-side Spotify metadata adapter behind the catalogue loader. Keep credentials outside the repository and retain JSON as a fallback.

The included Flask server is for local development. The ZIP excludes the Python environment, temporary files and any generated SQLite database.
