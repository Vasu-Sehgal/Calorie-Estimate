# Calorie Estimate (Plate Log)

A small self-hosted web app for two people to log home-cooked meals and calories.
Plate the meal, weigh it, take a photo, add a few words, and Claude estimates the
nutrition (kcal, protein, carbs, fat, fibre, sugar, sodium). You can edit every
number before saving. Daily totals are tracked per person against their goals.

It runs in one small Docker container (about 100 MB of RAM, no GPU) and is meant
to be reached only over your Tailscale network.

## How it works

- **+ Plate**: photo + weight + short description, then **Estimate**. The model
  splits the weight across the items it sees and adds the hidden oil, sugar and
  salt from your **house presets**. Tick "also log for …" to log the same dish for
  the other person at their plate weight (scaled, no second API call).
- **Pots**: for a big pot (dal, rajma, curry), enter what went in once and the
  cooked weight of the pot. Each plate from it is then worked out from its share
  of the weight, with no photo or API call needed. Mix several pots on one plate.
- **Presets**: how your kitchen cooks: spoon and bowl sizes, oil per tadka or
  gravy, deep-fry absorption, sugar in tea, milk fat %, salt per pot, raw to
  cooked ratios, roti and paratha weights, and so on. Edit them to match your
  kitchen; "See what's sent" shows exactly what goes to the model.
- **People**: names and daily kcal and protein goals.

## Privacy

Each estimate sends only: the photo, the weight, your description, the meal type
(breakfast, lunch…) and the presets text. No names, dates, goals or history.
The photo is re-encoded on the server first, which drops the camera's EXIF data
(including GPS location). Everything else stays in `./data` on your server.

## Setup

1. Get an API key at <https://platform.claude.com/settings/keys> (set a monthly
   spend limit there too).
2. On the homelab:

   ```sh
   git clone <your forgejo or github url> calorie-estimate
   cd calorie-estimate
   cp .env.example .env
   # edit .env: ANTHROPIC_API_KEY, PEOPLE, TAILSCALE_IP (from `tailscale ip -4`),
   # and PUID/PGID (from `id -u` and `id -g`)
   mkdir -p data
   docker compose up -d --build
   ```

3. Open `http://<tailscale-ip>:8000` on your phones. The port is bound to the
   Tailscale IP only, so it is not exposed on your LAN or the internet.

### HTTPS and "Add to Home Screen" (optional)

The camera works over plain HTTP because it uses the browser's file picker. For a
nicer URL and an installable app, let Tailscale terminate HTTPS:

```sh
# keep TAILSCALE_IP=127.0.0.1 in .env, then:
tailscale serve --bg 8000
```

The app is then at `https://<machine-name>.<tailnet>.ts.net`. This is also the
more robust option: binding Docker to the Tailscale IP fails if the container
starts before Tailscale after a reboot, while `127.0.0.1` plus `tailscale serve`
always works.

### Deploying from Forgejo

1. In Forgejo: **New migration → GitHub**, paste the repo URL and a GitHub token
   with read access to the private repo, and tick **This repository will be a
   mirror**. Forgejo then pulls changes on a schedule.
2. On the server, update with:

   ```sh
   git pull && docker compose up -d --build
   ```

   Or run that from a Forgejo Actions runner on the same host when `main` changes.

### Backups

Everything lives in `./data` (`tracker.db` and `photos/`). Back that folder up.

## Configuration

| Variable | Default | |
|---|---|---|
| `ANTHROPIC_API_KEY` | (required) | Your API key |
| `PEOPLE` | `Me,Partner` | Names used on first start only |
| `TAILSCALE_IP` / `PORT` | `127.0.0.1` / `8000` | Where the port is published |
| `CLAUDE_MODEL` | `claude-opus-5-5` | `claude-sonnet-5-5` costs about half |
| `CLAUDE_EFFORT` | `medium` | `low`, `medium` or `high` |
| `CLAUDE_FALLBACK` | `1` | Retry on a fallback model if a request is declined |
| `MAX_IMAGE_EDGE` | `1280` | Photo is downscaled to this before upload |
| `ESTIMATOR_MOCK` | `0` | `1` = fake estimates, no API calls |

### Cost

Roughly 3 to 4 thousand input tokens and 1 to 3 thousand output tokens per plate.
On Claude Opus 5.5 ($4 / $20 per million tokens) that is about 3 to 7 cents a
plate, so about $5 to $8 a month for two people eating three meals a day. Pots
and "also log for" don't cost anything extra. Sonnet 5.5 is about half that.

## Accuracy tips

- Weigh the food, not the plate: set the empty plate weight in Presets and tick
  "weight includes the plate", or tare the scale first.
- Name what the camera can't see: "with ghee", "fried", "no sugar", "cream".
- Use Pots for curries and dals: an ingredient list beats a photo of a bowl.
- Expect about ±15 to 25% on mixed dishes. Consistent logging matters more.

## Development

```sh
pip install -r requirements.txt pytest httpx
pytest -q
DATA_DIR=./data ESTIMATOR_MOCK=1 uvicorn app.main:app --reload
```
