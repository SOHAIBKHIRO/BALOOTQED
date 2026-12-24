# Baloot Live

[![tests](https://github.com/SOHAIBKHIRO/BALOOTQED/actions/workflows/tests.yml/badge.svg)](https://github.com/SOHAIBKHIRO/BALOOTQED/actions/workflows/tests.yml)

A phone scoreboard for Baloot, the popular Saudi card game, with a live score bar for OBS streams. The referee keeps score on a phone, and viewers see the bid and the points almost instantly, on horizontal streams or vertical TikTok lives.

**Live site:** https://baloot-live.onrender.com (Arabic interface)

![Stream score bar](docs/overlay.png)

## Screenshots

### Referee's phone

| Scoring | Winner card | Stream settings |
|:---:|:---:|:---:|
| <img src="docs/score.png" width="250" alt="Scoring screen"> | <img src="docs/winner.png" width="250" alt="Winner card on the referee's phone"> | <img src="docs/obs.png" width="250" alt="Stream layout options and bar preview"> |

### Horizontal stream (1920×1080)

![Winner card on a horizontal stream](docs/stream-winner.png)

### Vertical stream (1080×1920, TikTok)

| Score bar | Winner card | Settings |
|:---:|:---:|:---:|
| <img src="docs/tall.png" width="250" alt="Score bar on a vertical stream"> | <img src="docs/tall-winner.png" width="250" alt="Winner card on a vertical stream"> | <img src="docs/obs-tall.png" width="250" alt="Vertical layout preview"> |

## Features

- **Fast scoring:** pick the bid (Sun, Hokm or Ashkal), the suit and the buying team, then enter the points.
- **No account needed:** open the site and start scoring. The game is saved in the browser.
- **OBS overlay:** each account gets a private link with a transparent background. Size and position are adjustable, with a preview on the site.
- **Horizontal and vertical:** the same link works at 1920×1080 and 1080×1920, and each layout keeps its own size and position.
- **Team names:** tap a name to change it, and the stream updates too.
- **Separate undo:** one button for the bid and one for the rounds. Any round can be edited or deleted.
- **Winner card:** a trophy with the winner's name appears on the phone and on stream at 152 points. On stream it closes by itself after five seconds. If both teams pass 152, the higher score wins.
- **Safe on weak connections:** a score that is sent twice after a dropped connection is counted once.

## Tech stack

Python, Flask, PostgreSQL or SQLite, and plain JavaScript and CSS with no front-end framework. All brand colors live in a single file, `theme.css`, shared by the site, the stream bar and the winner card.

## Using it on a stream

1. Open the site and create an account from the **البث المباشر** (Live Stream) tab. Your current game moves with you.
2. Copy the OBS link and add it as a **Browser** source at 1920×1080, or 1080×1920 for a vertical stream.
3. Place the source above the camera.
4. Sign in with the same account on the referee's phone and start scoring.

## Running locally

Requires Python 3.12 or later. On Windows, run `run.bat`. On any system:

```bash
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

The site opens at `http://localhost:8090`, and data is stored in a local SQLite file.

## Project structure

```text
app.py                 entry point
baloot/
  game.py              scoring rules, no I/O
  web.py               Flask app: accounts, guests, API
  store.py             storage: PostgreSQL or SQLite
  cli.py               server start and admin commands
  static/              referee screen, OBS overlay, winner card
    theme.css          brand colors in one place
tests/                 pytest suite
docs/                  README screenshots
render.yaml            Render deployment
run.bat                one-click start on Windows
```

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest
```

GitHub Actions runs the suite on both SQLite and PostgreSQL on every push.

## Security and privacy

- Passwords are hashed with scrypt. The site never asks for an email or phone number.
- Sign-in attempts are rate limited, and guest games stay in the visitor's browser.
- OBS links are view only and cannot change the score.

## Credits

The interface uses the [Thmanyah](https://ask.thmanyah.com/hc/en-001/articles/45993930027281-Thmanyah-Font-for-Everyone) typeface, which belongs to Thmanyah and has its own license. The font files are not included, so a local copy falls back to a system font.
