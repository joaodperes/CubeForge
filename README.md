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
  one deck slot. The seven ship packages are global cube rules, not Æmber Skies-only
  behavior. The original Mass Mutation Gigantics—Deusillus, Niffle Kong, and
  Ultra Gravitron—also bring *It’s Coming...*.
- Multi-house, Skybeast, and Anomaly physical copies are assigned to exactly one eligible
  house before drafting. Seeded generation makes the assignment reproducible and balances
  the pool where the recipe permits; a single copy is never duplicated across houses.
- Shard frequency was increased to 3x the standard, but are not a linked package.
- Other Alliance deckbuilding restrictions still apply. This is a fan-made draft
  variant, not official KeyForge rules.

## Houses and Filler-Token Cards

The base cube intentionally uses the **standard seven houses**. The user-facing
**Experimental** cube (CLI key `expanded`) is a separate multi-set variant; it does not
redefine the main seven-house set. Token art below is embedded from files in
`assets/cards/`, as in the original project README.

| Use in CubeForge | House | Filler token | Token card image |
| --- | --- | --- | --- |
| Base `full` cube | <img alt="Brobnar" src="assets/houses/brobnar.png" width="30"> Brobnar | Warrior | <img alt="Warrior" src="assets/cards/Brobnar/Warrior.png" width="78"> |
| Base `full` cube | <img alt="Dis" src="assets/houses/dis.png" width="30"> Dis | Snare | <img alt="Snare" src="assets/cards/Dis/Snare.png" width="78"> |
| Base `full` cube | <img alt="Logos" src="assets/houses/logos.png" width="30"> Logos | Chronicler | <img alt="Chronicler" src="assets/cards/Logos/Chronicler.png" width="78"> |
| Base `full` cube | <img alt="Mars" src="assets/houses/mars.png" width="30"> Mars | Rebel | <img alt="Rebel" src="assets/cards/Mars/Rebel.png" width="78"> |
| Base `full` cube | <img alt="Sanctum" src="assets/houses/sanctum.png" width="30"> Sanctum | Defender | <img alt="Defender" src="assets/cards/Sanctum/Defender.png" width="78"> |
| Base `full` cube | <img alt="Shadows" src="assets/houses/shadows.png" width="30"> Shadows | Prowler | <img alt="Prowler" src="assets/cards/Shadows/Prowler.png" width="78"> |
| Base `full` cube | <img alt="Untamed" src="assets/houses/untamed.png" width="30"> Untamed | Twilight Pixie | <img alt="Twilight Pixie" src="assets/cards/Untamed/Twilight_Pixie.png" width="78"> |
| Experimental cube | <img alt="Saurian" src="assets/houses/saurian.png" width="30"> Saurian | Senator | <img alt="Senator" src="assets/cards/Saurian/Senator.png" width="78"> |
| Experimental cube | <img alt="Star Alliance" src="assets/houses/star-alliance.png" width="30"> Star Alliance | Cadet | <img alt="Cadet" src="assets/cards/StarAlliance/Cadet.png" width="78"> |
| Experimental cube | <img alt="Unfathomable" src="assets/houses/unfathomable.png" width="30"> Unfathomable | Cultist | <img alt="Cultist" src="assets/cards/Unfathomable/Cultist.png" width="78"> |
| `aember-skies` sample | <img alt="Ekwidon" src="assets/houses/ekwidon.png" width="30"> Ekwidon | Trader | <img alt="Trader" src="assets/cards/Ekwidon/Trader.png" width="78"> |
| `aember-skies` sample | <img alt="Geistoid" src="assets/houses/geistoid.png" width="30"> Geistoid | Minion | <img alt="Minion" src="assets/cards/Geistoid/Minion.png" width="78"> |
| `aember-skies` sample | <img alt="Skyborn" src="assets/houses/skyborn.png" width="30"> Skyborn | Corsair | <img alt="Corsair" src="assets/cards/Skyborn/Corsair.png" width="78"> |
| Optional custom cube | <img alt="Redemption" src="assets/houses/redemption.png" width="30"> Redemption | Sentinel | <img alt="Sentinel" src="assets/cards/Redemption/Sentinel.png" width="78"> |
| Æmber Skies metadata option / custom pool | <img alt="Ironyx Rebels" src="assets/houses/rebels.png" width="30"> Ironyx Rebels | Minutemartian | <img alt="Minutemartian" src="assets/cards/IronyxRebels/Minutemartian.png" width="78"> |
| Special-event only | <img alt="Mars Elders" src="assets/houses/mars.png" width="30"> Mars Elders | Researcher | <img alt="Researcher" src="assets/cards/Mars/Researcher.png" width="78"> |
| TBD | <img alt="Keyraken" src="assets/houses/Keyraken.png" width="30"> Keyraken | TBD | - |
| TBD | <img alt="Ouboros" src="assets/houses/Ouboros.png" width="30"> Ouboros | TBD | - |

## Cube Development: One Source of Truth

Editable cube recipes live in `data/cubes/`; each file is one card copy per line (optionally
with a manual enhancement annotation), repeated titles mean repeated copies, and lines
beginning with `#` are comments:

| CLI preset | Definition file | Purpose |
| --- | --- | --- |
| `full` | `data/cubes/classic-7-house.txt` | Base classic seven-house cube |
| `expanded` (shown as **Experimental**) | `data/cubes/expanded-10-house.txt` | Separate 10-house multi-set cube |
| `old-school` | `data/cubes/old-school.txt` | CotA + AoA, with rarity-based copy counts |
| `aember-skies` | `data/cubes/aember-skies.txt` | Aember Skies, with rarity-based copy counts |
| `enhancement-test` | `data/cubes/enhancement-test.txt` | Regression/stress-test fixture, not a normal play list |

The two set-based sample recipes use **3 copies per Common, 2 per Uncommon, and 1 per other rarity**. Old School deduplicates card titles across CotA and AoA; a reprint in both sets is included only once. Both sample lists omit genuine linked companions as standalone picks; the trigger carries the companion package into deckbuilding. **Master of 1, Master of 2, and Master of 3 are separate standalone cards**, not a linked package. Gigantic support cards are never independent draft picks; only explicit, same-set mappings in `data/linked_cards.json` are added.

`data/linked_cards.json` is the contributor-editable registry for linked packages: each
object key is a trigger title and its array lists companion titles in deck-list order.
When a recipe includes a trigger, omit its companions as standalone lines. Add or change
a package there (rather than in Python); the generator, desktop builder, and Browser Lab
load the same registry. `data/gigantic_support_cards.json` marks support cards that are
linked-only. A support mapping is never guessed: a configured Gigantic may have at most
one support companion, and the generator verifies that both cards share a set before
including it.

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

There is **no second `cards.txt` source list**. `data/cards.json` is the metadata database,
not a cube recipe. Generated `cube.md` tables and CSV files are build outputs; CubeForge
writes them under `output/cubes/` and does not treat them as source lists. For example,
`output/cubes/classic-7-house-enhanced.md` is generated from the classic definition and
`data/cards.json`; do not edit it by hand. Runtime logs go under `logs/` and are ignored
by Git.

The main `full` definition stays at seven houses because that is the intended base
cube. The **Experimental** (`expanded`) list is a separate optional preset. The
`enhancement-test` definition is kept only for tests and feature checks. Custom lists
can be supplied with `--preset custom`.

## Enhancements and Card Mechanics

- **Standard enhancements:** Æmber, Capture, Draw, Damage, Discard, and the Draconian
  Measures **+1 Power Counter** icon. Power Counter pips are only assigned to creatures.
- **Finite bonus-icon inventory:** Æmber, Capture, Draw, Damage, Discard, and the
  Draconian Measures **+1 Power Counter** icon are sourced from metadata on non-token
  recipe cards and their linked companions. The generator redistributes only those
  available counts across eligible cube copies; it does not invent extra icons. Power
  Counter pips are assigned only to creatures.
- **Five-icon ceiling:** printed Æmber icons plus assigned bonus icons must not exceed
  five. Thus a card with three printed Æmber icons can receive at most two additional
  icons total. Icons left over when no eligible capacity remains are reported in the
  generation diagnostics.
- Bonus pips use project artwork in `assets/enhancements/`. The enhanced Æmber pip
  keeps the exact silhouette of `amber.png`, with an electric-blue fill and lightning
  effect clipped inside that shape. Other non-Æmber bonus pips use the blue-white accent
  beside the icon; regular printed icons remain part of the card art.
- In automatic mode, a draft seed makes bonus-icon placement reproducible. Manual mode
  instead reads the exact per-copy icons written in the cube recipe.
- House icons are loaded from `assets/houses/`; missing house-icon art uses a small
  text-free geometric fallback.

**Image fetching:** CubeForge Studio can fetch missing art for the selected cube or for
all card records. It uses image URLs already present in `data/cards.json`, skips valid
files already in `assets/cards/`, and does not require a DoK API key. From a terminal:

```sh
# Fetch only art needed by the expanded preset
python -m scripts.fetch_card_images --preset expanded

# Or check every card record in data/cards.json (may download many files)
python -m scripts.fetch_card_images --all
```

## Using CubeForge Studio

Launch `python cubeforge.py`, choose a preset and player count, then use **Generate cube**
or **Generate and play draft**. An entered seed makes house assignment, automatic
enhancement placement, pack order, and bot choices repeatable for the same recipe and
metadata. Leave the seed blank for a fresh run. The **Use manual per-card enhancement
assignments** checkbox applies the `Enh.*` values authored on each cube-list line instead
of redistributing the source-card inventory; a selected list must include manual
annotations or the `# @manual-enhancements` directive.

Cube contents and display names are changed in different places. Edit `data/cubes/*.txt`
to change the cards; repeated lines mean repeated copies. In `scripts/paths.py`, update
`CUBE_LISTS` to point a preset key at another recipe and `PRESET_OUTPUT_STEMS` to rename
generated output files. To change the preset label shown in Studio, edit
`PRESET_LABELS` in `scripts/app.py`; for the Browser Lab, also update the option label in
`web/index.html` and its `PRESET_LABELS` map in `web/app.js`. A one-off custom recipe can
be built from the CLI with `--preset custom --card-list path/to/list.txt`.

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

# Generate the expanded cube, run 10 bot drafts, and write reports
python cubeforge.py --preset expanded --players 4 --seed 42 --simulate 10 --prepare-only

# Generate either rarity-weighted set sample
python cubeforge.py --preset old-school --seed 42 --prepare-only
python cubeforge.py --preset aember-skies --seed 42 --prepare-only

# Generate house/enhancement charts without simulation
python cubeforge.py --preset full --stats --prepare-only

# Build a custom cube definition
python cubeforge.py --preset custom --card-list my-own-cube.txt --prepare-only

# Generate stats directly from a previously built cube table or semicolon CSV
python -m scripts.stats.cube_stats --cube output/cubes/expanded-10-house-enhanced.md
```

Generated cubes and reports go under `output/cubes/` and `output/reports/`. Desktop
exports are separated into `output/decks/`, `output/drafts/`, and `output/bot-picks/`;
runtime logs stay under `logs/`. These local outputs are Git-ignored.

## Using CubeForge Lab (GitHub Pages)

CubeForge Lab is the browser-only edition for static hosting. Choose one of the `full`,
`expanded` (shown as **Experimental**), `old-school`, or `aember-skies` presets, set the
number of players and optional seed, then click **Start a draft**. A reused seed
reproduces per-run enhancement placement, pack order, and bot choices for the same
published pool; flexible-house assignments are fixed when the static site is built. The
Deckbuilder tab appears after the draft is complete. **Cube Contents** shows the selected
preset’s cards grouped by house, with per-title copy counts, linked companions, and hover
image previews. **Info & Rules** contains the drafting guide and house-token card previews.
Draft results stay in the current tab unless you explicitly download them.

If a recipe contains `# @manual-enhancements` or inline `Enh.*` assignments, the Lab
bundle includes a **Use manual assignments** checkbox. It starts checked, so the draft
uses the authored placements; uncheck it for normal seed-based per-run enhancement
assignment. Presets without manual assignments do not show the checkbox. The Lab does
not include the Studio control center, metadata refresh, cube generation, or stats tools;
the local Python/Tkinter app remains the full-featured version.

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
  linked_cards.json             Contributor-editable trigger-to-companion packages
  gigantic_support_cards.json   Support-card titles that are companion-only
  cubes/*.txt                  Cube recipes and regression fixtures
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
web/
  index.html, app.js, styles.css, favicon.svg Static Browser Lab UI and favicon
logs/                          Local runtime logs; ignored
output/
  cubes/ reports/               Generated cube tables and balance reports; ignored
  drafts/ decks/ bot-picks/     Desktop exports kept in separate subfolders
tests/                          Headless regression and integration tests
```

## Roadmap & Expansion Coverage

The integration roadmap keeps game rules, card metadata, images, presets, and reports in
step as the cube grows:

- **Additional houses and multi-set presets:** the `full` and `expanded` (Experimental)
  cubes remain the curated seven- and ten-house drafts; `old-school` and `aember-skies` are set-based
  sample recipes using rarity-weighted copies. Future curated presets can add houses
  once card coverage, house icons, filler-token mappings, and balance data are verified.
  Some Æmber Skies records list Ironyx Rebels as a flexible metadata option; the shipped
  sample resolves copies within its seven active houses. Its filler-token mapping remains
  available for custom pools. Elders remains event-only, and Ouboros needs a confirmed
  filler-token mapping before deckbuilding support.
- **Bonus-icon distribution:** the generator allocates only the finite standard-icon
  counts carried by recipe cards and linked companions, with a five-icon ceiling and
  creature-only Power Counter pips. New source metadata or icon types should be tested
  against capacity, export, and browser-bundle behavior.
- **Gigantics:** drafted as one card entry and charged two deck slots; the deck export
  expands that pick into its Top and Bottom halves. Split-half drafting is not part of
  the current workflow; support cards are handled only through explicit linked packages.
- **Linked cards:** supported as a trigger plus its companion package. Companions are
  added automatically during deckbuilding and count toward that house's 12-card limit.
  Additional linked packages should be verified against metadata before being added.
- **Balance reports:** CubeStats emits composition, house, enhancement, and simulation
  reports. Future presets should be evaluated with those reports before being promoted
  as recommended formats.
- **Headless simulation:** the CLI can run seeded bot drafts without opening Tkinter and
  feed legality results into balance reports. Future work can expand batch scenarios
  and comparative preset summaries without changing the desktop workflow.

## Project Technical Development

The Python CLI, Studio, simulator, deck validator, and static-site builder share recipe
parsing, card metadata, linked-package rules, and enhancement generation under `scripts/`.
The Browser Lab is a static client: `scripts/build_static_site.py` bundles the selected
preset data and local images, while `web/app.js` handles seeded drafting, previews, and
deckbuilding. Keep recipes and JSON registries as the source of truth; generated Markdown,
CSV, reports, and site bundles are outputs under `output/`.

Run the headless checks from the repository root before submitting a change:

```sh
python -m py_compile cubeforge.py scripts/*.py scripts/stats/*.py
python -m unittest discover -s tests -v
node --check web/app.js
python scripts/build_static_site.py --output output/site
```

GitHub Actions runs the Python tests and smoke-checks all four playable cube presets plus
the enhancement fixture.
