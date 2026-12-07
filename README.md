# CubeForge — KeyForge Draft Cube

CubeForge is an unofficial KeyForge draft simulator with AI opponents, a graphical
draft interface and 36-card deckbuilder, per-copy randomized enhancements (including
House Enhancements), Gigantics, Special/Linked card packages, CubeStats balance
analytics, and headless multi-draft simulation.

## Rules

- Each player drafts **6 packs of 10 cards** (60 total picks).
- Build a **36-card deck** with **exactly 3 houses**, 12 card slots per house.
- To include a house, select at least **6 effective card slots** from that house (up to 12).
  - Standard card = **1 slot**
  - **Gigantic** creature = **2 slots** (expands into Top Half + Bottom Half)
  - **Special / Linked** trigger card = **1 + companion slots** (automatically adds its linked companions, e.g. The Four Horsemen, Timetraveller + Help from Future Self, Master of 1/2/3)
- Any remaining slots in a house (up to 12) are filled automatically with its designated filler token.
- Other KeyForge Alliance deckbuilding restrictions still apply.

### Houses & Filler Tokens

The **base `full` preset intentionally uses the standard seven houses** found in the
classic KeyForge set structure:

| Base House | Filler Token |
| --- | --- |
| Brobnar | Warrior |
| Dis | Snare |
| Logos | Chronicler |
| Mars | Rebel |
| Sanctum | Defender |
| Shadows | Prowler |
| Untamed | Twilight Pixie |

The **`expanded` preset is a separate 10-house multi-set variant**. It keeps those
seven and adds Saurian (Senator), Star Alliance (Cadet), and Unfathomable (Cultist).

Other house/token mappings are available for custom cubes, but are **not included in
either shipped preset**:

| Optional House | Filler Token |
| --- | --- |
| Ekwidon | Trader |
| Geistoid | Minion |
| Skyborn | Corsair |
| Redemption | Sentinel |
| Ironyx Rebels* | Minutemartian |
| Elders* | Researcher |

\* Ironyx Rebels and Elders are special-event houses, not part of the main or expanded
preset. Their mappings exist only for optional custom/event cubes.

> This is an experimental fan-made drafting variant, not official KeyForge rules.

## Quick Start

Requires Python 3.10+ with Tkinter available on your system.

```sh
pip install -r requirements.txt
python cubeforge.py
```

The launcher automatically prepares the selected cube, opens the graphical draft UI,
and configures bot opponents. Hover over any card to inspect its AERC stats,
enhancements, Gigantic status, or linked companions. At the end of the draft, export
all 60 picks (with per-copy enhancements) or open **Build 36-Card Deck**.

### Shipped Presets

```sh
# Classic 7-house CotA/AoA cube (580 draftable copies, up to 9 players)
python cubeforge.py --preset full --players 3

# Expanded 10-house multi-set cube (600 draftable copies, up to 10 players)
# Includes natural enhancements, House Enhancements, Gigantics & Linked packages
python cubeforge.py --preset expanded --players 4 --seed 42

# Three-card enhancement stress-test fixture (288 copies, up to 4 players)
python cubeforge.py --preset enhancement-test --players 3 --seed 42

# Repeatable draft without enhancements
python cubeforge.py --preset full --seed 42 --no-enhancements

# Generate & validate without opening the GUI
python cubeforge.py --preset expanded --prepare-only
```

### Custom Cubes & Optional Mechanics

Create a plain-text file with one card title per line (lines starting with `#` are
ignored; repeated names represent multiple copies):

```sh
python cubeforge.py \
  --preset custom \
  --card-list my_cube.txt \
  --house-enhancements 0.05 \
  --players 4 \
  --seed 42
```

- `--house-enhancements RATE_OR_COUNT`: assigns at most one House Enhancement icon to
  an eligible non-token card from a different house (e.g. `0.05` = 5% of pool, or `25`
  icons). House pips are assigned/rendered before standard icons and count toward the
  five-icon ceiling. Printed Æmber pips also use that ceiling; for example, a card with
  3 printed Æmber can receive at most 2 additional icons total.
- Standard enhancement icons include Æmber, Capture, Draw, Damage, Discard, and the
  Draconian Measures **+1 Power Counter** icon. Power Counter pips are assigned only to
  creatures. The bundled `cards/cards.json` predates Draconian Measures; refresh or
  supply updated metadata to generate those pips from real card data.
- `--linked-cards path/to/linked.json`: extends or overrides the built-in Special/Linked
  card package registry (`mechanics.DEFAULT_LINKED_CARDS`).
- `--download-images`: fetches missing card artwork from DoK URLs (bundled artwork is
  reused offline by default, and missing artwork renders house-themed card placeholders).

## CubeStats & Automated Bot Simulation

CubeStats (merged from the `CubeStats` branch and expanded) generates per-house AERC
charts, enhancement distribution charts, card-type/Æmber curves, and Markdown/JSON
balance reports:

```sh
# Generate CubeStats charts and balance report for the classic cube
python cubeforge.py --preset full --seed 42 --prepare-only --stats

# Run 10 headless all-bot drafts and generate full balance + simulation charts
python cubeforge.py --preset expanded --seed 42 --players 4 --simulate 10 --prepare-only

# Or run CubeStats directly against any cube.md or legacy cube_stats.csv
python stats/cube_stats.py --cube cards/generated/expanded-enhanced.md --out-dir stats/generated/custom
```

Outputs are written to `cards/generated/` and `stats/generated/` (both Git-ignored).

## Refresh Card Metadata

`cards/cards.json` is bundled for offline use. To update from the Decks of KeyForge
public API, set `DOK_API_KEY` in your environment:

```sh
# macOS / Linux:
export DOK_API_KEY="your-api-key"
python cubeforge.py --refresh-cards --prepare-only

# PowerShell:
$env:DOK_API_KEY = "your-api-key"
python cubeforge.py --refresh-cards --prepare-only
```

Use `--card-data path/to/cards.json` to test an alternate metadata file without
overwriting the checked-in database.

## Draft AI

Bots evaluate candidate card copies using:

- AERC shortfall goals (`TARGET_STATS`) plus Efficiency & Recursion
- Two-way trait/synergy matching (`house`, `outOfHouse`, `anyHouse`)
- Per-copy enhancement symbols (`Enh.Amber`, `Enh.Capture`, `Enh.Draw`, `Enh.Damage`, `Enh.Discard`, `Enh.Power`) and cross-house `Enh.House` flexibility
- Gigantic (2-slot) and Linked-package value & slot budgets
- Smooth three-house commitment ramping from Pack 1 exploration to late-draft lock-in

## Project Structure

- `cubeforge.py` — Unified CLI launcher for generation, stats, simulation, and GUI play
- `mechanics.py` — Shared houses, filler tokens, linked packages, slot math, and cross-platform asset resolution
- `cube_generator.py` — Seeded cube builder (enhancements, House Enhancements, Gigantics, Linked cards, CubeStats CSV)
- `draft_simulator.py` — Cube parser, bot AI, draft engine, and headless multi-draft simulator
- `deckbuilding.py` — 36-card deck validator, Gigantic two-half & linked expansion, and auto-deckbuilder
- `draft_ui.py` — Tkinter draft interface, hover card inspector, cached icon/badge overlays, and deckbuilder dialog
- `stats/cube_stats.py` — Headless CubeStats charts and Markdown/JSON balance reports
- `presets/` — Shipped cube lists (`full.txt`, `expanded.txt`, `enhancement-test.txt`)
- `tests/test_cubeforge.py` — Headless unit and integration regression suite

## Development

```sh
python -m py_compile mechanics.py cubeforge.py cube_generator.py draft_simulator.py draft_ui.py deckbuilding.py stats/cube_stats.py
python -m unittest discover -s tests -v
```
