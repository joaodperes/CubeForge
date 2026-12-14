# CubeForge Studio

CubeForge Studio is the local Python/Tkinter control center: build cubes, open drafts, run
simulations, create balance reports, and manage card metadata or artwork from one window.

## Launch

Python 3.10 or newer and Tkinter are required. From the repository root:

```sh
python -m pip install -r requirements.txt
python cubeforge.py
```

`python cubeforge.py --ui` opens the same window explicitly; every feature is also available from
the CLI (see [draft-scripts.md](draft-scripts.md)).

## Draft and cube setup

The setup panel controls one run:

- **Cube list** — the preset chosen from `data/cube_presets.json` (only entries with a matching
  `data/cubes/<name>.txt` recipe are offered). `full` (Classic) is the default selection.
- **Draft ruleset** — a stored ruleset from `data/rulesets.json` that provides defaults for cards
  per pack, packs per player, the seat cap, and whether exported decks are filled with house
  tokens. `classic` (6 packs × 10 cards) is the default; see
  [adding-a-ruleset.md](adding-a-ruleset.md).
- **Cards per pack / Packs per player / Deck export** — shown only when **Custom** is the selected
  ruleset; stored rulesets apply their values silently. Custom keeps whatever shape the previously
  selected ruleset set, then lets you edit it for this run. An empty ruleset seat cap means the
  cube size dictates the maximum number of players.
- **Players** — seats including the human. The spinbox ceiling follows the ruleset's seat cap when
  one is stored (otherwise the classic 10-seat UI ceiling); the cube size always applies as the
  physical limit and is enforced when the run starts.
- **Seed (optional)** — makes seeded defaults, randomized assignments, pack order, and bot choices
  reproducible for the same recipe and metadata. Leave blank for a fresh run.
- **Variable-component assignments** — **As designed** honors recipe-authored `House=…`, `Enh.*=…`,
  `Enh.House=…`, and `GiganticSupport=…` annotations (unassigned components use their normal seeded
  defaults); **Randomized** rerolls all variable components from the seed. The House Enhancement
  rate is set in the recipe.

## Actions

- **Generate cube** — writes the cube table, CSV, and log under `output/` and `logs/`.
- **Generate and play draft** — generates the cube, then opens the draft window with the chosen
  ruleset, pack structure, seed, and player count.
- **Generate stats report** — CubeStats balance charts and Markdown/JSON reports under
  `output/reports/`.
- **Simulate bot drafts** — runs N headless all-bot drafts and reports legality/balance metrics.
- **View samples: oversized, linked, enhancement sources** — previews the project's card-image and
  enhancement-overlay treatment.

## Card data and artwork

The bundled metadata in `data/cards.json` is sufficient for ordinary use, so generation, drafting,
simulations, and stats are offline and need no API key.

- **Update card metadata** refreshes `data/cards.json` from Decks of KeyForge and requires
  `DOK_API_KEY`. Copy `.env.example` to `.env` and add:

  ```text
  DOK_API_KEY=your_decks_of_keyforge_api_key
  ```

  `.env` is Git-ignored. If the key is absent, metadata refresh reports an error; everything else
  continues to use the bundled database.
- **Fetch missing images for this cube / Fetch every missing card image** use URLs already in
  `data/cards.json` and skip valid local files. For Keyteki house-scoped URLs, each eligible house
  is checked independently so an existing face in one house cannot hide a missing or different face
  for another house.
- **Create local .env config** copies the template for you.

## Draft window

The draft window shows one pack at a time; pick a card and the bot seats pick automatically. The
window follows the pack structure of the active ruleset (packs per player × cards per pack), and
the pick counter shows progress toward that total. When the draft finishes you can:

- **Export JSON** — save every seat's picks to `output/decks`/`output/drafts`.
- **Build 36-Card Deck** — compare house pools and select exactly three houses (6–12 effective
  slots each) for a validated export. Tokens fill each house to 12 unless the ruleset turned the
  filler off.
- **Auto-build Legal Deck from My Picks** — one-click legal deck from your pool.
- **Restart Draft** — relaunch with the same environment (ruleset, pack structure, seed).

Bot pick logs are written to `output/bot-picks/`.

## Where things live

Preset names and UI labels come from `data/cube_presets.json`; ruleset labels come from
`data/rulesets.json`. Add a catalog entry plus a matching `data/cubes/<name>.txt` recipe to add a
preset (see [adding-a-cube.md](adding-a-cube.md)), or a ruleset entry to add a format (see
[adding-a-ruleset.md](adding-a-ruleset.md)). A one-off custom list can be built from the CLI with
`--preset custom --card-list path/to/list.txt`.
