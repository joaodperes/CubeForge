# CubeForge — KeyForge Draft Cube

CubeForge is an unofficial KeyForge drafting tool with two interfaces: the local Python/Tkinter
**CubeForge Studio** and a static, browser-based **CubeForge Lab**. It supports bot-assisted drafts,
a 36-card deckbuilder, per-copy enhancements, Gigantics, linked-card packages, and cube statistics.
The shipped recipes are `full`, `aember-skies`, and `draconian-measures`.

Ordinary generation, drafting, simulation, and reporting use the bundled `data/cards.json`; they do
not require a Decks of KeyForge API key. Start with the [Quick Start](#quick-start).

## Contents

- [Quick Start](#quick-start)
- [Features and shipped presets](#features-and-shipped-presets)
- [Draft and deckbuilding rules](#draft-and-deckbuilding-rules)
- [Cube recipes and linked packages](#cube-recipes-and-linked-packages)
- [Enhancements and Gigantic supports](#enhancements-and-gigantic-supports)
- [Using CubeForge Studio](#using-cubeforge-studio)
- [Command-line examples](#command-line-examples)
- [Using CubeForge Lab](#using-cubeforge-lab)
- [Development and project layout](#development-and-project-layout)
- [Roadmap and current scope](#roadmap-and-current-scope)
- [Credits, license, and intellectual property](#credits-license-and-intellectual-property)

## Quick Start

Python 3.10 or newer and Tkinter are required for the desktop app. Install the Python dependencies
from the repository root, then launch Studio:

```sh
python -m pip install -r requirements.txt
python cubeforge.py
```

Studio lets you choose a cube, generate it, start a draft, run simulations, create balance reports,
and manage card metadata or artwork. Click **View samples** in Studio to preview a Gigantic, a
linked package, and cards that provide bonus-icon inventory.

To build and run the browser edition locally, see [Using CubeForge Lab](#using-cubeforge-lab). The
DoK API key is needed only for the explicit metadata-refresh operation; card data is bundled for
normal use.

## Features and shipped presets

The shared preset catalog lives in `data/cube_presets.json`; a catalog entry is available only when
its matching `data/cubes/<name>.txt` recipe exists.

| CLI preset | Studio name | Contents |
| --- | --- | --- |
| `full` | Classic | Curated base cube using the standard seven houses. |
| `aember-skies` | Aember Skies | Rarity-weighted Aember Skies sample; 573 standalone draft picks. |
| `draconian-measures` | Draconian Measures | Rarity-weighted Draconian Measures sample; 527 standalone draft picks and seven Gigantic copies. |

`full` is the default Studio selection. Draconian Measures is the default Lab selection. The two
set-based recipes use three copies per Common, two per Uncommon, and one per Rare/Special; reprints
are deduplicated by title. Tokens and companion-only linked cards are not standalone picks. A
self-linked trigger remains draftable: the Draconian Measures recipe includes one Rare **Routine
Job**, and picking that physical copy adds two linked copies, for three Routine Jobs in the exported
deck.

Aember Skies includes three copies of each Shard in its recipe; Shards are standalone picks, not
linked packages. **Master of 1, Master of 2, and Master of 3** are separate cards, not a linked
package.

## Draft and deckbuilding rules

- A draft has six rounds of ten-card packs: **60 picks per player**. Bot seats pick automatically;
  pack direction alternates between rounds.
- A deck contains **36 card entries from exactly three houses**, with 12 entries per house.
- Each selected house must contribute **6–12 effective slots** before filler tokens are added:
  - A normal card uses one slot.
  - A Gigantic uses two slots and exports as top and bottom halves.
  - Every linked companion adds one slot to the trigger's assigned house.
- The configured filler token for each selected house fills its remaining slots up to 12. Tokens are
  not draft picks.
- A linked trigger brings its listed companion copies into the deck automatically. They are not
  independent picks when the recipe treats them as companions. Duplicate entries in the linked list
  are meaningful: for example, Routine Job links to two copies of itself.
- A card with multiple eligible houses is assigned to exactly one eligible house before the draft. A
  seed makes local generation's assignments reproducible; the static Lab fixes those assignments
  when the site is built.
- Ouboros cards can be drafted in Draconian Measures, but Ouboros has no configured filler token and
  therefore cannot currently be selected for deck export. Keyraken also has no configured
  filler-token mapping.

The validator enforces CubeForge's three-house and slot rules, supported-house/token mappings, and
the card-copy mechanics above. It is a fan-made drafting variant, **not** a full official KeyForge
Alliance legality or tournament-rules checker.

### Filler-token coverage

The `full` preset intentionally uses only the standard seven houses. The remaining mappings are
available for set and custom recipes; a configured mapping does not imply that the house is in the
`full` preset.

| House | Filler token | Used by `full` |
| --- | --- | :---: |
| Brobnar | Warrior | Yes |
| Dis | Snare | Yes |
| Logos | Chronicler | Yes |
| Mars | Rebel | Yes |
| Sanctum | Defender | Yes |
| Shadows | Prowler | Yes |
| Untamed | Twilight Pixie | Yes |
| Saurian | Senator | No |
| Star Alliance | Cadet | No |
| Unfathomable | Cultist | No |
| Ekwidon | Trader | No |
| Geistoid | Minion | No |
| Skyborn | Corsair | No |
| Redemption | Sentinel | No |
| Ironyx Rebels | Minutemartian | No |
| Mars Elders | Researcher | No |

House-to-token mappings are defined in `scripts/mechanics.py`. House icons are in `assets/houses/`;
token artwork, where bundled, is in `assets/cards/`. Elders remains an event/custom mapping. Ouboros
and Keyraken are intentionally absent from the configured token map.

## Cube recipes and linked packages

The source of truth for cube contents is the recipe directory, not a generated cube table:

- `data/cubes/full.txt` — curated classic seven-house cube.
- `data/cubes/aember-skies.txt` — rarity-weighted Aember Skies sample.
- `data/cubes/draconian-measures.txt` — rarity-weighted Draconian Measures sample with per-copy
  enhancement and Gigantic-support annotations.

Recipe syntax:

- One card title per physical copy; repeated lines are repeated copies.
- Lines beginning with `#` are comments or directives. `# @include-big` adds eligible
  metadata-marked Gigantics for the houses represented by the recipe.
- A recipe may annotate a particular copy, for example `Flexible Card | House=Logos; Enh.Draw=1; Enh.House=Dis`.
- `# @house-enhancement-rate: 0.05` sets the randomized House Enhancement rate (fraction below 1) or
  an exact whole-number count (1 or greater); `0` disables randomized House Enhancements.
- Generated Markdown tables and CSV files are outputs under `output/cubes/`; do not use them as
  source lists. `data/cards.json` is the bundled metadata database, not a second cube list.

`data/linked_cards.json` is the contributor-editable registry for ordinary trigger-to-companion
packages. Each key is a trigger title and its ordered array is the companion list. Links are
explicit: CubeForge does not infer ordinary packages from card text, metadata, or set co-occurrence.
Recipe authors should omit companion-only cards as standalone lines when the trigger is present.
Repeated companions are preserved, and a trigger may link extra copies of itself; do not deduplicate
those entries.

Gigantic supports are separate from ordinary linked packages. Their eligible pool and any per-copy
preset assignments belong in the cube recipe, so support cards remain cube-local rather than
becoming global linked rules. The Draconian Measures recipe declares a three-card support pool and
one preset support for each of its seven Gigantic copies.

## Enhancements and Gigantic supports

CubeForge recognizes six bonus-icon keys: `Enh.Amber`, `Enh.Capture`, `Enh.Draw`, `Enh.Damage`,
`Enh.Discard`, and Draconian Measures' `Enh.Power` (**+1 Power Counter**). Power Counter pips are
creature-only.

### Unified as-designed and randomized assignments

CubeForge uses one assignment mode for houses, standard enhancement pips, House Enhancements, and
Gigantic supports. **As-designed** mode honors recipe annotations where present; components without a
pinned choice use seeded defaults, subject to the standard-pip manual rule below. **Randomized** mode
ignores recipe placements and rerolls every available variable component from the seed. Studio and the
CLI default to as-designed; Lab bundles the as-designed pool and exposes one checkbox to switch to
randomized mode.

In randomized mode, the standard enhancement inventory is read from non-token recipe copies and their
ordinary linked companions. CubeForge redistributes only that finite inventory; it does not invent
bonus icons. Printed aember and assigned standard or House Enhancement pips share a **five-icon
ceiling**. Power Counter pips are assigned only to creatures. If no source card contributes a standard
icon, the draft simply has no bonus pips of that type.

Recipe annotations can freeze each variable component per physical copy:

```text
# @manual-enhancements
# @manual-gigantic-supports
# @gigantic-support-pool: Support Card
# @house-enhancement-rate: 0.05
Flexible Card | House=Logos; Enh.Amber=1; Enh.Draw=1; Enh.House=Dis
Flexible Card | Enh.Capture=2
Gigantic Card | GiganticSupport=Support Card
```

Repeated card-title lines are separate copies. Any `Enh.*=…` annotation activates manual standard-pip
placement in as-designed mode; `# @manual-enhancements` activates it even when no standard pips are
annotated. With manual placement, unannotated copies receive no standard bonus pips. `House=…` assigns
that copy to an eligible house; `Enh.House=…` targets a different house and contributes one House
Enhancement pip. Randomized mode ignores those placements and uses the recipe's House Enhancement rate
(default 5% of non-token copies; a whole number of 1 or more means an exact count). Each copy can receive
at most one House pip. Manual assignments that exceed the five-icon ceiling, assign pips to a token, or
assign `Enh.Power` to a non-creature are rejected during cube generation.

The Draconian Measures recipe freezes the finite seed-42 allocation by copy: **Enh.Amber 12,
Enh.Capture 29, Enh.Draw 3, Enh.Damage 14, Enh.Discard 19, and Enh.Power 45** (122 pips total). The
three linked *Open the Seal* copies contribute their source pips through *Thing from the Deep*; they
are not standalone picks.

### Gigantic-support presets and missing assignments

A recipe declares a cube-local candidate pool with repeated `# @gigantic-support-pool: Title`
directives. As-designed mode honors annotated `GiganticSupport=Title` choices. Add
`# @manual-gigantic-supports` to require an annotation for every physical Gigantic copy; otherwise,
missing choices fall back to a seeded sample **with replacement**. Randomized mode ignores pinned
choices and samples from the declared pool.

If a cube has **no preset per-copy support assignments**:

- A declared non-empty support pool is used to assign one random support to each Gigantic at draft
  start.
- If there is no support pool, no recipe-defined Gigantic support is added. The Gigantic remains
  draftable and still uses two deck slots / exports as top and bottom halves.
- If the recipe opts into manual Gigantic supports but omits an assignment for any physical
  Gigantic, cube generation stops with a clear validation error rather than starting with a partial
  preset.

As-designed mode honors explicit `House=…`, `Enh.*=…`, `Enh.House=…`, and Gigantic-support
annotations. Flexible-house copies without an explicit house are assigned deterministically; standard
enhancements and supports without a pinned choice use the seeded defaults. Randomized mode ignores all
recipe placements and rerolls houses, finite standard pips, House Enhancements, and available
Gigantic supports from the seed. Lab exposes the same unified choice as a single as-designed toggle.

The `Enh.House` field stores the target house in generated Markdown/CSV tables, saved decks, draft
exports, static site bundles, and CubeStats summaries. It is rendered as a house pip and contributes
one pip to draft scoring and the five-icon ceiling.

Card-face previews follow Keyteki's card renderer: one count-specific blue backing sits behind the
complete enhancement stack, and each bonus type uses its own tightly cropped pip art with its native
aspect ratio. On a 300-by-420 card, the backing starts at `(14, 59 + 30 × printed aember)`.
The 32px source pips are shown 28px wide, starting at `(20, 69 + 30 × printed aember)` with a
27.125px vertical pitch. Both interfaces scale that layout with the card. Studio uses high-quality
Lanczos resizing; Lab preserves the pip aspect ratio in CSS.

## Using CubeForge Studio

Launch `python cubeforge.py`, choose a preset and player count, select **As designed** or
**Randomized** for variable-component assignments, then use **Generate cube** or **Generate and play
draft**. As-designed mode honors recipe-authored assignments and uses seeded defaults for unspecified
components; randomized mode rerolls eligible houses, standard and House Enhancements, and Gigantic
supports together. An entered seed makes seeded defaults or randomized assignments, pack order, and
bot choices reproducible for the same recipe and metadata. Leave the seed blank for a fresh run.

- **View samples** previews the project's card-image and enhancement-overlay treatment.
- **Update card metadata** refreshes `data/cards.json` from Decks of KeyForge and requires
  `DOK_API_KEY`.
- **Fetch missing images** uses URLs already in `data/cards.json` and skips valid local files. The
  selected-cube action checks recipe titles; the all-cards action checks every metadata record. For
  Keyteki house-scoped URLs, each eligible house is checked independently so an existing face in
  one house cannot hide a missing or different face for another house.

Preset names and UI labels come from `data/cube_presets.json`. Add a catalog entry and a matching
`data/cubes/<name>.txt` recipe to add a preset; entries without recipe files are omitted. A one-off
custom list can be built from the CLI with `--preset custom --card-list path/to/list.txt`.

The bundled metadata is sufficient for ordinary use. To refresh it, copy `.env.example` to `.env`
and add your DoK key:

```text
DOK_API_KEY=your_decks_of_keyforge_api_key
```

`.env` is Git-ignored. If the key is absent, metadata refresh reports an error; generation,
drafting, simulations, and stats continue to use the bundled database.

## Command-line examples

```sh
# Open the desktop control center
python cubeforge.py

# Generate a reproducible classic cube without opening the draft UI
python cubeforge.py --preset full --seed 42 --prepare-only

# Generate Draconian Measures, simulate 10 four-player drafts, and write reports
python cubeforge.py --preset draconian-measures --players 4 --seed 42 --simulate 10 --stats --prepare-only

# Randomize houses, enhancements, House Enhancements, and Gigantic supports together
python cubeforge.py --preset draconian-measures --seed 42 --assignment-mode randomized --prepare-only

# Generate the other rarity-weighted set cube
python cubeforge.py --preset aember-skies --seed 42 --prepare-only

# Build a custom cube definition
python cubeforge.py --preset custom --card-list my-own-cube.txt --prepare-only

# Refresh card metadata (requires DOK_API_KEY in .env or the environment)
python cubeforge.py --refresh-cards --prepare-only

# Fetch only recipe-title art, or check every metadata record
python -m scripts.fetch_card_images --preset draconian-measures
python -m scripts.fetch_card_images --all

# Generate CubeStats from a generated cube table or semicolon-delimited CSV
python -m scripts.stats.cube_stats --cube output/cubes/draconian-measures-as-designed.md
```

Generated tables and reports go under `output/cubes/` and `output/reports/`. Desktop exports use
`output/decks/`, `output/drafts/`, and `output/bot-picks/`; runtime logs go under `logs/`. These
local outputs are Git-ignored.

## Using CubeForge Lab

CubeForge Lab is the browser-only edition for static hosting. Choose a preset, set the number of
players and an optional seed, then click **Start a draft**. Each seat drafts six 10-card packs. The
Deckbuilder tab appears after the draft; **Cube Contents** shows per-title counts and linked
companions, and **Info & Rules** contains the rule summary and token reference.

The Lab bundles one as-designed copy pool and offers a single **Use as-designed assignments**
toggle. Leave it checked to keep recipe-authored house, standard enhancement, House Enhancement, and
Gigantic-support placements where available; unassigned components use the default seeded allocation.
Uncheck it to reroll all available variable components together. Reusing a seed with the same preset
and mode reproduces house placement, standard and House Enhancements, Gigantic supports, pack order,
and bot picks. House Enhancements are shown as a house-logo pip and count toward the five-icon limit.

Drafts remain in the browser tab and are not uploaded by the app. Draft, deck, and bot-pick files
are created only when the user clicks a download button. The Lab does not include Studio's metadata
refresh, cube generation, or balance-report controls.

Build and serve the site locally:

```sh
python scripts/build_static_site.py --output output/site
python -m http.server 8000 --directory output/site
```

Then open `http://localhost:8000`. The builder packages the shipped presets, metadata needed by the
client, enhancement and house icons, and available local card art into a static output directory.

To deploy on GitHub Pages, set **Settings → Pages → Build and deployment → Source** to **GitHub
Actions**. `.github/workflows/pages.yml` builds and deploys on pushes to `main` when relevant source
paths change, or when run manually. The app does not transmit draft data. GitHub Pages may log
request metadata; see the [GitHub Pages privacy note](https://docs.github.com/en/github/working-with-github-pages/about-github-pages).

## Development and project layout

```text
assets/
  cards/<House>/*.png          Card and token artwork
  enhancements/*              Bonus-icon art and overlays
  houses/*.png                 House symbols
.env.example                   Optional local API-key template
LICENSE                        MIT license for CubeForge software
README.md                      Project guide
cubeforge.py                   Desktop launcher and CLI entry point
data/
  cards.json                   Bundled card metadata snapshot
  cube_presets.json            Shared preset catalog
  linked_cards.json            Explicit generic linked-package registry
  cubes/*.txt                  Editable recipes and per-copy annotations
scripts/
  app.py                       Studio control center
  build_static_site.py         Static Lab builder
  cube_definition.py           Recipe parsing and Gigantic inclusion
  cube_generator.py            Cube table, enhancement, and CSV generation
  cubeforge.py                 Shared CLI/workflow coordinator
  deckbuilding.py              Deck validation and export rules
  draft_simulator.py           Bot AI and headless draft simulation
  draft_ui.py                  Desktop draft window and deckbuilder
  fetch_card_images.py         Skip-existing artwork fetcher
  mechanics.py                 Houses, tokens, linked cards, shared helpers
  sample_cards.py              UI gallery examples
  stats/cube_stats.py          Charts and balance reports
  tests/test_cubeforge.py      Headless regression/integration suite
web/
  index.html, app.js, styles.css, favicon.svg   Static CubeForge Lab
output/                        Generated cubes, reports, and site (local)
logs/                          Local runtime logs
```

Before submitting a change, run the headless checks from the repository root:

```sh
python -m compileall -q cubeforge.py scripts
python -m unittest discover -s scripts/tests -v
node --check web/app.js
python scripts/build_static_site.py --output output/site
```

GitHub Actions also compiles the Python sources, checks the browser JavaScript, runs the headless
tests, and smoke-tests all three shipped presets (including a Draconian Measures simulation).

## Roadmap and current scope

- The base `full` cube remains the curated seven-house preset. Additional curated presets need
  verified metadata, house/icon/token coverage, and balance review.
- Gigantics are drafted as one pick, count as two deck slots, and expand to their top and bottom
  halves during deck export. Split-half drafting is not implemented.
- Linked packages are trigger-plus-companion rules. New packages should be explicitly mapped and
  checked against card metadata; Gigantic supports remain cube-specific recipe data.
- Bonus-icon inventory is finite and metadata-driven. Changes to icon types or source cards should
  be covered by capacity, export, desktop-rendering, and browser-bundle tests.
- CubeStats reports and headless simulations support balance checks. Human multiplayer drafting is
  not part of this implementation.

## Credits, license, and intellectual property

CubeForge software is released under the [MIT License](LICENSE). The license does not grant rights
to third-party card data, card text, artwork, KeyForge names, or trademarks. The count-specific
backings `assets/enhancements/base-1.png` through `base-5.png` and the six bonus pip images in that
directory are sourced from [keyteki/keyteki](https://github.com/keyteki/keyteki) and distributed
under AGPL-3.0; see the accompanying [notice](assets/enhancements/KEYTEKI-NOTICE.md) and license.
This separate asset notice does not change the license for CubeForge-authored software.

Card records and metadata are credited to [Decks of KeyForge](https://decksofkeyforge.com/),
including its public card API. Decks of KeyForge is an independent community resource and is not
affiliated with or endorsed by Ghost Galaxy. [Ghost Galaxy](https://keyforging.com/) owns KeyForge
and the related intellectual property; KeyForge names, card text, artwork, and marks remain the
property of Ghost Galaxy and/or their respective rights holders. CubeForge is an unofficial fan
project and is not affiliated with, sponsored by, or endorsed by Decks of KeyForge or Ghost Galaxy.
See [Ghost Galaxy's IP policy](https://keyforging.com/ip-policy/) for its fan-creation terms.
