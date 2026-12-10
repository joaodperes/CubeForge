# CubeForge — KeyForge Draft Cube

CubeForge is an unofficial KeyForge drafting tool with bot opponents, a graphical
36-card deckbuilder, per-copy enhancements, Gigantics, linked-card packages, and
CubeStats analysis. **Start with `python cubeforge.py`** to open CubeForge Studio;
normal use does not require a terminal or an API key after installation.

## Quick Start

Python 3.10+ and Tkinter are required. From the project root:

```sh
python -m pip install -r requirements.txt
python cubeforge.py
```

CubeForge Studio lets you choose a cube, generate it, start a draft, make balance
reports, run bot simulations, update metadata, and fetch missing card art. Click **View
sample cards** to preview Deusillus (Gigantic), Horseman of Pestilence (linked), and
source cards that contribute real bonus-icon inventory to the cube generator.
The draft window is opened from Studio. The command-line options remain available for
contributors and automation.

## Credits and Intellectual-Property Notice

Card records and metadata are credited to [Decks of KeyForge](https://decksofkeyforge.com/)
(DoK), including its public card API. DoK is an independent community resource and is not
affiliated with or endorsed by Ghost Galaxy. [Ghost Galaxy](https://keyforging.com/) owns
KeyForge and the KeyForge intellectual property; KeyForge and the KeyForge logo are
registered trademarks of Ghost Galaxy, Inc. All KeyForge names, card text, artwork, and
related IP remain the property of Ghost Galaxy and/or their respective rights holders.
All rights reserved. CubeForge is an unofficial fan-made project and is not affiliated
with, sponsored by, or endorsed by Decks of KeyForge or Ghost Galaxy. See
[Ghost Galaxy’s IP policy](https://keyforging.com/ip-policy/) for its fan-creation terms.

## Drafting Rules

- Each player drafts **6 packs of 10 cards** (60 picks).
- A deck has **36 cards from exactly 3 houses**, with 12 slots per house.
- Each chosen house must contribute **6–12 effective slots**:
  - Standard card: **1 slot**
  - Gigantic creature: **2 slots** (exported as top and bottom halves)
  - Linked trigger: **1 slot plus its companions**, which are added automatically
- The house's filler token completes any remaining slots up to 12.
- A linked trigger brings its full companion package automatically; companions are not
  separate picks where the recipe includes the trigger, and each linked card counts as
  one deck slot. The seven ship packages are generic linked-card rules, not aember
  Skies-only behavior. Gigantic supports are assigned separately in each cube recipe.
- Each Draconian Measures Gigantic copy has a preset support assignment in
  `data/cubes/draconian-measures.txt`. Keep the preset assignments by default, or uncheck
  the support option to choose a support at random, with replacement, from that recipe's
  three-card pool at draft start. The draft seed makes random assignments reproducible.
  Gigantic supports are cube-specific recipe data, not generic linked packages.
- Ouboros cards are draftable, but Ouboros is not yet available in deck export because
  the project has no configured Ouboros filler-token card.
- Multi-house, Skybeast, and Anomaly physical copies are assigned to exactly one eligible
  house before drafting. Seeded generation makes the assignment reproducible and balances
  the pool where the recipe permits; a single copy is never duplicated across houses.
- Shard frequency was increased to 3x the standard, but are not a linked package.
- Other Alliance deckbuilding restrictions still apply. This is a fan-made draft
  variant, not official KeyForge rules.

## Houses and Filler-Token Cards

The `full` preset intentionally uses the **standard seven houses**. Set-based recipes
are separate drafts and do not redefine that base cube. The reference lists configured
house-to-token mappings; token art is read from `assets/cards/`.

| House | Filler token | Token card image |
| --- | --- | --- |
| <img alt="Brobnar" src="assets/houses/brobnar.png" width="30"> Brobnar | Warrior | <img alt="Warrior" src="assets/cards/Brobnar/Warrior.png" width="78"> |
| <img alt="Dis" src="assets/houses/dis.png" width="30"> Dis | Snare | <img alt="Snare" src="assets/cards/Dis/Snare.png" width="78"> |
| <img alt="Logos" src="assets/houses/logos.png" width="30"> Logos | Chronicler | <img alt="Chronicler" src="assets/cards/Logos/Chronicler.png" width="78"> |
| <img alt="Mars" src="assets/houses/mars.png" width="30"> Mars | Rebel | <img alt="Rebel" src="assets/cards/Mars/Rebel.png" width="78"> |
| <img alt="Sanctum" src="assets/houses/sanctum.png" width="30"> Sanctum | Defender | <img alt="Defender" src="assets/cards/Sanctum/Defender.png" width="78"> |
| <img alt="Shadows" src="assets/houses/shadows.png" width="30"> Shadows | Prowler | <img alt="Prowler" src="assets/cards/Shadows/Prowler.png" width="78"> |
| <img alt="Untamed" src="assets/houses/untamed.png" width="30"> Untamed | Twilight Pixie | <img alt="Twilight Pixie" src="assets/cards/Untamed/Twilight_Pixie.png" width="78"> |
| <img alt="Saurian" src="assets/houses/saurian.png" width="30"> Saurian | Senator | <img alt="Senator" src="assets/cards/Saurian/Senator.png" width="78"> |
| <img alt="Star Alliance" src="assets/houses/star-alliance.png" width="30"> Star Alliance | Cadet | <img alt="Cadet" src="assets/cards/StarAlliance/Cadet.png" width="78"> |
| <img alt="Unfathomable" src="assets/houses/unfathomable.png" width="30"> Unfathomable | Cultist | <img alt="Cultist" src="assets/cards/Unfathomable/Cultist.png" width="78"> |
| <img alt="Ekwidon" src="assets/houses/ekwidon.png" width="30"> Ekwidon | Trader | <img alt="Trader" src="assets/cards/Ekwidon/Trader.png" width="78"> |
| <img alt="Geistoid" src="assets/houses/geistoid.png" width="30"> Geistoid | Minion | <img alt="Minion" src="assets/cards/Geistoid/Minion.png" width="78"> |
| <img alt="Skyborn" src="assets/houses/skyborn.png" width="30"> Skyborn | Corsair | <img alt="Corsair" src="assets/cards/Skyborn/Corsair.png" width="78"> |
| <img alt="Redemption" src="assets/houses/redemption.png" width="30"> Redemption | Sentinel | <img alt="Sentinel" src="assets/cards/Redemption/Sentinel.png" width="78"> |
| <img alt="Ironyx Rebels" src="assets/houses/rebels.png" width="30"> Ironyx Rebels | Minutemartian | <img alt="Minutemartian" src="assets/cards/IronyxRebels/Minutemartian.png" width="78"> |
| <img alt="Mars Elders" src="assets/houses/mars.png" width="30"> Mars Elders | Researcher | <img alt="Researcher" src="assets/cards/Mars/Researcher.png" width="78"> |
| <img alt="Keyraken" src="assets/houses/Keyraken.png" width="30"> Keyraken | TBD | - |
| <img alt="Ouboros" src="assets/houses/Ouboros.png" width="30"> Ouboros | Not configured | - |

## Cube Development: One Source of Truth

Editable cube recipes live in `data/cubes/`; each file is one card copy per line. Repeated
titles mean repeated copies, and lines beginning with `#` are comments/directives. A line
may carry per-copy enhancement and Gigantic-support annotations:

| CLI preset | Definition file | Purpose |
| --- | --- | --- |
| `full` | `data/cubes/full.txt` | Base classic seven-house cube |
| `aember-skies` | `data/cubes/aember-skies.txt` | aember Skies, with rarity-based copy counts |
| `draconian-measures` | `data/cubes/draconian-measures.txt` | Draconian Measures, rarity-weighted with seed-42 per-copy enhancements and Gigantic supports |

The two set-draft recipes use **3 copies per Common, 2 per Uncommon, and 1 per Rare/Special**; titles are deduplicated across reprints, and tokens plus linked companions are omitted as standalone picks. aember Skies also boosts each included Shard to three copies; those Shards remain standalone picks. **Master of 1, Master of 2, and Master of 3 are separate standalone cards**, not a linked package. Draconian Measures has 527 standalone draft picks and seven Gigantic copies. Each Gigantic's preset support is written on its recipe line; unchecking the preset-support option rerolls from the recipe's support pool at draft start.

`data/linked_cards.json` is the contributor-editable registry for generic linked
packages: each object key is a trigger title and its array lists companion titles in
deck-list order. When a recipe includes a trigger, omit its companions as standalone
lines. Ordinary packages require an explicit mapping in this file; CubeForge does not
infer them from card text, metadata, or set co-occurrence. The generator, Studio,
CubeForge Lab, and Info page read the same registry. Gigantic-support candidates and
per-copy assignments are instead declared in the corresponding cube recipe, keeping
set-specific links out of the generic registry.

For manual per-copy assignments, annotate recipe lines. Repeated card-title lines are
separate copies and may have different enhancements and supports:

```text
# @gigantic-support-pool: Build Your Champion
# @gigantic-support-pool: Digging Up the Monster
# @gigantic-support-pool: Tomes Gigantica
# @manual-gigantic-supports
Gigantor | GiganticSupport=Build Your Champion
Monster Zero | Enh.Capture=1; GiganticSupport=Digging Up the Monster
```

The support-pool directives list eligible, non-standalone companions for this cube.
`@manual-gigantic-supports` requires one `GiganticSupport=Title` assignment for every
physical Gigantic copy. Keep that option checked to use the recipe's exact assignments;
uncheck it to draw a replacement support from the same pool at draft start. A draft seed
makes the reroll reproducible.

For a manually designed enhancement list, annotate each physical copy on its recipe
line. Repeated card-title lines are separate copies and may have different assignments:

```text
# @manual-enhancements
Card A | Enh.Amber=1, Enh.Draw=1
Card A | Enh.Capture=2
Card B
```

Valid keys are `Enh.Amber`, `Enh.Capture`, `Enh.Draw`, `Enh.Damage`, `Enh.Discard`,
and `Enh.Power`. Unannotated copies receive no bonus pips in manual mode. The normal
five-icon limit applies, and Power Counter pips are creature-only. Studio’s manual-mode
checkbox uses these recipe annotations instead of redistributing the finite inventory.

The Draconian Measures recipe freezes the finite inventory with a seed-42 allocation on
each physical copy: **Enh.Amber 12, Enh.Capture 29, Enh.Draw 3, Enh.Damage 14,
Enh.Discard 19, and Enh.Power 45**. The three linked *Open the Seal* copies contribute
their source pips through *Thing from the Deep*; they are not standalone draft picks.

There is **no second `cards.txt` source list**. `data/cards.json` is the metadata database,
not a cube recipe. Generated `cube.md` tables and CSV files are build outputs; CubeForge
writes them under `output/cubes/` and does not treat them as source lists. For example,
`output/cubes/classic-7-house-enhanced.md` is generated from the classic definition and
`data/cards.json`; do not edit it by hand. Runtime logs go under `logs/` and are ignored
by Git.

The main `full` definition stays at seven houses because that is the intended base
cube. `aember-skies` and `draconian-measures` are the available rarity-weighted set drafts.
Custom lists can be supplied with `--preset custom`.

## Enhancements and Card Mechanics

- **Standard enhancements:** aember, Capture, Draw, Damage, Discard, and the Draconian
  Measures **+1 Power Counter** icon. Power Counter pips are only assigned to creatures.
- **Finite bonus-icon inventory:** aember, Capture, Draw, Damage, Discard, and the
  Draconian Measures **+1 Power Counter** icon are sourced from metadata on non-token
  recipe cards and their linked companions. The generator redistributes only those
  available counts across eligible cube copies; it does not invent extra icons. Power
  Counter pips are assigned only to creatures.
- **Five-icon ceiling:** printed aember icons plus assigned bonus icons must not exceed
  five. Thus a card with three printed aember icons can receive at most two additional
  icons total. Icons left over when no eligible capacity remains are reported in the
  generation diagnostics.
- Bonus pips use project artwork in `assets/enhancements/`. The enhanced aember pip
  keeps the exact silhouette of `amber.png`, with an electric-blue fill and lightning
  effect clipped inside that shape. Other non-aember bonus pips use the blue-white accent
  beside the icon; regular printed icons remain part of the card art.
- In automatic enhancement mode, a draft seed makes bonus-icon placement reproducible.
  Manual mode instead reads the exact per-copy icons written in the cube recipe.
- Gigantic support rerolls use the recipe's cube-local candidate pool, with replacement;
  preset mode keeps the exact per-copy support assignments written in the recipe.
- House icons are loaded from `assets/houses/`; missing house-icon art uses a small
  text-free geometric fallback.

**Image fetching:** CubeForge Studio can fetch missing art for the selected cube or for
all card records. It uses image URLs already present in `data/cards.json`, skips valid
files already in `assets/cards/`, and does not require a DoK API key. From a terminal:

```sh
# Fetch only art needed by Draconian Measures
python -m scripts.fetch_card_images --preset draconian-measures

# Or check every card record in data/cards.json (may download many files)
python -m scripts.fetch_card_images --all
```

## Using CubeForge Studio

Launch `python cubeforge.py`, choose a preset and player count, then use **Generate cube**
or **Generate and play draft**. An entered seed makes house assignment, automatic
enhancement placement, Draconian Measures support choices, pack order, and bot choices
repeatable for the same recipe and metadata. Leave the seed blank for a fresh run. The
**Use manual per-card enhancement assignments** checkbox applies the `Enh.*` values
authored on each cube-list line instead of redistributing the source-card inventory; a
selected list must include manual annotations or the `# @manual-enhancements` directive.
The separate **Use the preset Gigantic-support assignments from the cube recipe** setting
keeps each Gigantic's annotated support; uncheck it to choose a random support from the
recipe pool at draft time.

Cube recipes and preset names are managed from one catalog. Edit `data/cubes/*.txt` to
change the cards; repeated lines mean repeated copies. Add or rename a preset in
`data/cube_presets.json`: its `name` points directly to `data/cubes/<name>.txt`, and its
`displayName`, description, output stem, default selection, and Lab visibility are read by
Studio, the CLI, and the static-site builder. Entries without a matching `.txt` recipe are
omitted from the available preset lists. The CubeForge Lab dropdown is generated from that
same catalog at build time; there is no second preset-label map to keep in sync. A one-off
custom recipe can be built from the CLI with `--preset custom --card-list path/to/list.txt`.

`data/cards.json` is bundled with the project and is the default source for generation,
drafting, and stats. **A key is not needed for ordinary use.** The DoK key is only used
if you explicitly choose **Update card metadata** in Studio or run the refresh command.

To configure that optional operation, copy `.env.example` to `.env` and add your key:

```text
DOK_API_KEY=your_decks_of_keyforge_api_key
```

The `.env` file is ignored by Git. If the key is absent, the metadata refresh action
shows an error instead of silently proceeding; all other app functions continue using
the bundled database.

You can use the same maintenance operations from the CLI:

```sh
python cubeforge.py --refresh-cards --prepare-only
python -m scripts.fetch_card_images --preset full
```

## Command-Line Examples

```sh
# Open the all-in-one desktop control center
python cubeforge.py

# Generate a reproducible classic cube without opening the draft UI
python cubeforge.py --preset full --seed 42 --prepare-only

# Generate Draconian Measures, run 10 bot drafts, and write reports
python cubeforge.py --preset draconian-measures --players 4 --seed 42 --simulate 10 --prepare-only

# Randomize Gigantic supports from the cube recipe instead of using its preset assignments
python cubeforge.py --preset draconian-measures --seed 42 --random-gigantic-supports --prepare-only

# Generate the other rarity-weighted set draft
python cubeforge.py --preset aember-skies --seed 42 --prepare-only

# Generate house/enhancement charts without simulation
python cubeforge.py --preset full --stats --prepare-only

# Build a custom cube definition
python cubeforge.py --preset custom --card-list my-own-cube.txt --prepare-only

# Generate stats directly from a previously built cube table or semicolon CSV
python -m scripts.stats.cube_stats --cube output/cubes/draconian-measures-enhanced.md
```

Generated cubes and reports go under `output/cubes/` and `output/reports/`. Desktop
exports are separated into `output/decks/`, `output/drafts/`, and `output/bot-picks/`;
runtime logs stay under `logs/`. These local outputs are Git-ignored.

## Using CubeForge Lab (GitHub Pages)

CubeForge Lab is the browser-only edition for static hosting. Choose an available cube
preset from the shared catalog, set the number of players and optional seed, then click
**Start a draft**. A reused seed reproduces per-run enhancement placement, Draconian
Measures support assignments, pack order, and bot choices for the same published pool;
flexible-house assignments are fixed when the static site is built. The Deckbuilder tab
appears after the draft is complete. **Cube Contents** shows the selected preset’s cards
grouped by house, with per-title copy counts, linked companions, and hover image previews.
**Info & Rules** contains the drafting guide and house-token card previews. Draft results
are not stored, but you may download them at the end.

If a recipe contains `# @manual-enhancements` or inline `Enh.*` assignments, the Lab
bundle includes a **Use preset assignments** checkbox. It starts checked, so the draft
uses the authored placements; uncheck it for normal seed-based per-run enhancement
assignment. Recipes with `# @manual-gigantic-supports` also expose a **Use preset
assignments** support checkbox. Checked keeps each Gigantic's recipe annotation; uncheck
to randomly select one support per physical Gigantic, with replacement, from that recipe's
pool. Ouboros remains draftable, but cannot be selected for deck export until its filler
token is configured. The Lab does not include the Studio control center, metadata refresh,
cube generation, or stats tools; the local Python/Tkinter app remains the full-featured
version.

The browser app is built from the canonical `data/cubes/*.txt` definitions and bundled
`data/cards.json`. The build writes compact preset data plus the local images needed for
draftable cards, linked-card previews, and the house-token reference into a static output directory:

```sh
python scripts/build_static_site.py --output output/site
python -m http.server 8000 --directory output/site
```

Open `http://localhost:8000` to try it. On GitHub, set **Settings → Pages → Build and
deployment → Source** to **GitHub Actions**. After this branch is merged to `main`, the
Pages workflow builds and deploys the static app when its source files change. The
browser app keeps picks in tab memory and only creates a file after a download button is
clicked; it never automatically stores draft, deck, or bot-pick outputs. GitHub Pages
still logs visitor IP addresses for security ([Pages privacy note](https://docs.github.com/en/github/working-with-github-pages/about-github-pages)), but this app does not transmit draft data. GitHub Pages is free for public repositories, has a 1 GB published-site ceiling and a soft 100 GB/month bandwidth limit, so keep image growth and traffic in mind ([Pages limits](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits)). The build fixes flexible-house assignments; a player’s draft seed controls per-run enhancements, pack shuffling, and bot picks.

## Project Layout

```text
assets/
  cards/<House>/*.png          Card and token images
  enhancements/*.png           Standard enhancement icon art
  houses/*.png                 House symbols used in UI and README
.env.example                   Optional local API-key template (copy to .env)
data/
  cards.json                   Bundled current card metadata
  cube_presets.json             Single catalog for recipe files, labels, and preset options
  linked_cards.json             Contributor-editable generic linked packages
  cubes/*.txt                  Cube recipes with per-copy annotations and support pools
scripts/
  app.py                       CubeForge Studio home/control center
  sample_cards.py              Rendered mechanic examples used by the UI gallery
  cubeforge.py                 Shared workflows and CLI coordinator
  cube_generator.py            Cube table, enhancements, and CSV generator
  cube_definition.py           Recipe parsing and Gigantic inclusion rules
  build_static_site.py         Prebuild the browser-only static app
  fetch_card_images.py         Skip-existing image download utility
  draft_simulator.py           Bot AI and headless draft simulation
  draft_ui.py                  Draft window and 36-card deckbuilder
  deckbuilding.py              Deck validation/export rules
  mechanics.py                 Houses, tokens, linked cards, shared rules
  stats/cube_stats.py          Charts and balance reports
  tests/test_cubeforge.py      Headless regression and integration tests
web/
  index.html, app.js, styles.css, favicon.svg Static CubeForge Lab UI and favicon
logs/                          Local runtime logs; ignored
output/
  cubes/ reports/               Generated cube tables and balance reports; ignored
  drafts/ decks/ bot-picks/     Desktop exports kept in separate subfolders
```

## Roadmap & Expansion Coverage

The integration roadmap keeps game rules, card metadata, images, presets, and reports in
step as the cube grows:

- **Additional houses and set drafts:** `full` remains the curated seven-house base;
  `aember-skies` and `draconian-measures` are rarity-weighted set drafts. Future curated
  presets can add houses once card coverage, house icons, filler-token mappings, and
  balance data are verified. Some aember Skies records list Ironyx Rebels as a flexible
  metadata option; the shipped sample resolves copies within its seven active houses.
  Its filler-token mapping remains available for custom pools. Elders remains event-only.
  Ouboros is draftable in Draconian Measures but remains unavailable in deck export until
  an Ouboros filler token is configured.
- **Bonus-icon distribution:** the generator allocates only the finite standard-icon
  counts carried by recipe cards and linked companions, with a five-icon ceiling and
  creature-only Power Counter pips. New source metadata or icon types should be tested
  against capacity, export, and browser-bundle behavior.
- **Gigantics:** drafted as one card entry and charged two deck slots; the deck export
  expands that pick into its Top and Bottom halves. Split-half drafting is not part of
  the current workflow. Cube recipes carry per-copy preset support assignments and the
  candidate pool for reproducible draft-time rerolls.
- **Linked cards:** supported as a trigger plus its companion package. Companions are
  added automatically during deckbuilding and count toward that house's 12-card limit.
  Additional linked packages should be verified against metadata before being added.
- **Balance reports:** CubeStats emits composition, house, enhancement, and simulation
  reports. Future presets should be evaluated with those reports before being promoted
  as recommended formats.
- **Headless simulation:** the CLI can run seeded bot drafts without opening Tkinter and
  feed legality results into balance reports. Future work can expand batch scenarios
  and comparative preset summaries without changing the desktop workflow.
- **Human multiplayer drafting:** remains on the roadmap, deferred until the CubeForge Lab
  and Studio are feature-complete. Multiplayer is not part of this implementation.

## Project Technical Development

The Python CLI, Studio, simulator, deck validator, and static-site builder share recipe
parsing, card metadata, linked-package rules, and enhancement generation under `scripts/`.
The CubeForge Lab is a static client: `scripts/build_static_site.py` bundles the selected
preset data and local images, while `web/app.js` handles seeded drafting, previews, and
deckbuilding. Keep recipes and JSON registries as the source of truth; generated Markdown,
CSV, reports, and site bundles are outputs under `output/`.

Run the headless checks from the repository root before submitting a change:

```sh
python -m compileall -q cubeforge.py scripts
python -m unittest discover -s scripts/tests -v
node --check web/app.js
python scripts/build_static_site.py --output output/site
```

GitHub Actions runs the Python tests and smoke-checks all three playable cube presets plus
the enhancement fixture.
