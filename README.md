# DnD Board

A small web-based shared battle map. The FastAPI backend owns realtime room state and token locks; the React/Vite frontend renders the board, sidebar, fog, and tokens.

![DnD Board demo](docs/assets/demo.gif)

## Local Dev

Install dependencies:

```sh
poetry install --with dev
npm install
```

For local FLUX/image generation utilities, install the heavier optional group:

```sh
poetry install --with dev,imagegen
```

Start the backend:

```sh
npm run server
```

Start the frontend in another terminal:

```sh
npm run dev -- --host 127.0.0.1
```

Open board tabs:

```text
http://127.0.0.1:5173/test-campaign/player=dm
http://127.0.0.1:5173/test-campaign/player=Marina
http://127.0.0.1:5173/test-campaign/player=Edward
```

Open sheet tabs:

```text
http://127.0.0.1:5173/test-campaign/player=dm/sheet
http://127.0.0.1:5173/test-campaign/player=Marina/sheet
http://127.0.0.1:5173/test-campaign/player=Edward/sheet
```

`player=dm` opens DM controls. Player names come from the party config.
Add `/sheet` to a board URL to open that player's character sheet tab.

Useful checks:

```sh
poetry run pytest
npm run check
```

## Campaign Setup

Each campaign lives under `campaigns/<campaign-id>/`. The URL value `campaign=<campaign-id>` selects that campaign's boards, party config, and local save file.

```text
campaigns/
  test-campaign/
    campaign.json
    boards/
    party/
      party.json
    saves/
```

`campaign.json`:

```json
{
  "id": "test-campaign",
  "name": "Test Campaign"
}
```

Board images go in:

```text
campaigns/test-campaign/boards/
```

Supported image formats include PNG, JPG/JPEG, WebP, and GIF. Board images use their native aspect ratio.

To create another campaign, copy the same folder shape under a new folder name and open that campaign in the URL:

```text
http://127.0.0.1:5173/my-campaign/player=dm
```

Runtime saves are written to:

```text
campaigns/test-campaign/saves/
```

Save files are local runtime state and should stay ignored by git. The first session starts from the authored party template. Later sessions resume the saved party. See [migration and rollback](docs/decisions/002-campaign-state.md) before upgrading. Use a trusted table because player keys still come from the URL.

On the sheet page, open **Campaign history** for persistent outcomes. As DM, expand a character and select **History & HP** to correct current HP. Finish pending prompts before leaving the game so the server can save the latest checkpoint.

## Party Characters

Party character images go in:

```text
campaigns/test-campaign/party/
```

Party members are configured in:

```text
campaigns/test-campaign/party/party.json
```

Example:

```json
{
  "members": [
    { "id": "player-1", "name": "Marina", "image": "ex1.png" },
    { "id": "player-2", "name": "Edward", "image": "ex2.png" }
  ]
}
```

Use the configured names in player URLs:

```text
http://127.0.0.1:5173/test-campaign/player=Marina
```

## Shared Assets

Non-party images are shared across campaigns. This can include monsters, NPCs, beasts, objects, items, props, or anything else the DM wants to place on the board.

```text
shared/
  assets/
```

Add shared images to:

```text
shared/assets/
```

The DM can search shared assets in the sidebar and click **Add**. Added assets appear on the board and sync to player windows. The DM can resize or delete shared asset tokens.

## DM Controls

DM URL:

```text
http://127.0.0.1:5173/test-campaign/player=dm
```

The DM can:

- choose a board
- add shared assets
- resize tokens
- delete shared asset tokens
- clear the scene
- enable fog of war and reveal areas
- reload the last automatic campaign checkpoint

## Monster Image Generation

Install image generation dependencies first:

```sh
poetry install --with imagegen
```

Generate one monster image with the BFL API:

```sh
poetry run python scripts/assets/generate_flux_monster_test.py --monster "Goblin"
```

Generate a batch from `scripts/assets/data/dndbeyond_monster_names.json`:

```sh
poetry run python scripts/assets/generate_flux_monsters_batch.py --start 0 --limit 50
```

The script skips existing files in `shared/assets/`. Keep generation logs in the ignored `.asset-generation/` directory because the server exposes all of `shared/`. Failures go to `flux_failures.json` and moderated requests go to

```text
.asset-generation/request-moderated.json
```

Timed-out tasks are written to:

```text
.asset-generation/flux_pending.jsonl
```

Debug polling:

```sh
poetry run python scripts/assets/generate_flux_monsters_batch.py --debug-polls --debug-every 10 --timeout 60
```

## Static Assets And Git LFS

Image assets are served as normal static files by the app. Large image libraries should use Git LFS.

Track common asset formats:

```sh
git lfs track "*.png" "*.jpg" "*.jpeg" "*.webp" "*.avif" "*.gif" "*.bmp" "*.tif" "*.tiff" "*.heic" "*.heif" "*.svg" "*.blend"
```

When ready to commit image assets:

```sh
git add .gitattributes
git add shared/assets src/assets/backgrounds docs/assets
git lfs status
```

## Production Shape

Build the frontend:

```sh
npm run build
```

Run the production-style Python server:

```sh
npm start
```

When `dist/` exists, FastAPI serves the built frontend and static assets from one Python web service.

## Render

This repo includes `render.yaml` for a Render web service.

Render build command:

```sh
poetry install --only main --no-root && npm ci && npm run build
```

Render start command:

```sh
poetry run uvicorn dnd_board.server:app --host 0.0.0.0 --port $PORT
```

Render environment variables:

```text
PYTHON_VERSION=3.11.15
NODE_VERSION=22
POETRY_VERSION=2.3.4
```

`--only main` keeps Render from installing local-only test and image-generation dependencies such as Torch and Diffusers.

## Design

See [DESIGN.md](DESIGN.md) for the character sheet and rules-model design philosophy.

## Development tools

- `npm run test:local` runs the [CI checks](.github/workflows/ci.yml) locally in two parallel jobs. The backend runs the signed audit and The Hollow Keep, then runs the full pytest suite with six workers. Set `DND_TEST_WORKERS` to adjust the count. Use `DND_TEST_WORKERS=0 npm run test:local` for sequential pytest execution as in CI. The frontend builds the app and runs the Chromium suite. Both jobs must pass. Use the installed Poetry and npm dependencies and install Chromium once with `npx playwright install chromium`. Each push to `dev` also runs the checks in a clean Linux environment. Continue work while CI runs and check earlier results regularly. CI must pass before merging into `main`.
- `npm run dashboard` serves the [rules ledger](http://127.0.0.1:4178/) locally. Restart it after catalog changes. Expand Durable for the first checklist.
- `npm run dev:sandbox` resets **only the disposable test-campaign-sandbox** and launches the app on ports 8000 and 5173. It includes three party members and three targetable NPCs (Skirmisher, Sentry and Raider) with trading closed. Player 4 stays available for character creation. Matt Lemire's launcher and seed scripts come from GitHub PR #7. Keep real characters outside that directory.
- `npm run test:e2e` starts a separate backend with temporary campaign copies. Install Chromium once with `npx playwright install chromium`.

Read the [vision](docs/VISION.md), [roadmap](docs/ROADMAP.md), [decisions](docs/decisions/) and [batch workflow](coverage/README.md) before adding a new content family.
