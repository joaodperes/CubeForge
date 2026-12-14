# Draft scripts

The shared draft scripts implement CubeForge's draft format, bot AI, deck validation, and headless
reporting. Both the desktop **Studio** (see [studio.md](studio.md)) and the CLI drive the same
functions, and the browser **Lab** (see [lab.md](lab.md)) mirrors the same rules in JavaScript.

## Draft and deckbuilding rules

- A draft deals each player a number of packs of a given size. The classic ruleset uses **six
  rounds of ten-card packs: 60 picks per player**; other rulesets in `data/rulesets.json` change
  the pack size and pack count (see [content.md](content.md#draft-rulesets)). Bot seats pick
  automatically; pack direction alternates between rounds.
- Bot seats (`bot_pick`) score each card by AERC-derived stats, two-way synergies from
  `cards.json`, finite bonus icons, and Gigantic/linked mechanics, weighted by house commitment in
  deck slots. The AERC goals are a reference for a barely-functional deck, not a ceiling: stats
  keep counting past them (`BEYOND_GOAL_RATE`), and a card clearly stronger than the best
  committed option in the same pack earns a **house pivot** (`HOUSE_PIVOT_RATIO`) so bots change
  direction mid-draft like a human drafter. The Lab's browser bots mirror this scoring in
  `web/app.js`.
- A deck contains **36 card entries from exactly three houses**, with 12 entries per house — or,
  when the ruleset turns token filler off, the drafted slots only (18–36 cards, still three houses).
- Each selected house must contribute **6–12 effective slots** before filler tokens are added:
  - A normal card uses one slot.
  - A Gigantic uses two slots and exports as top and bottom halves.
  - Every linked companion adds one slot to the trigger's assigned house.
- The configured filler token for each selected house fills its remaining slots up to 12 (when the
  ruleset's *fill pod with tokens* option is on). Tokens are not draft picks.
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
| --- | --- | --- |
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

## The scripts

| Module | Responsibility |
| --- | --- |
| `scripts/draft_simulator.py` | Cube-table parsing, bot AI (`bot_pick`), and the headless `run_draft` / `simulate_drafts` entry points. Pack size and pack count are parameters (`pack_size`, `num_rounds`) defaulting to the classic 6 × 10 shape. |
| `scripts/deckbuilding.py` | `build_deck` / `auto_build_best_deck`: three-house validation, Gigantic and linked expansion, and the ruleset's `fill_pod_with_tokens` choice. |
| `scripts/cubeforge.py` | CLI coordinator: `prepare_cube`, argument parsing, and launching the draft window. |
| `scripts/draft_ui.py` | Desktop draft window and deckbuilder (see [studio.md](studio.md)). |
| `scripts/mechanics.py` | Houses, tokens, linked cards, image-path helpers, and shared utilities. |
| `scripts/cube_definition.py` | Recipe parsing and Gigantic inclusion. |
| `scripts/cube_generator.py` | Cube table, enhancement, and CSV generation. |
| `scripts/stats/cube_stats.py` | Charts and balance reports. |
| `scripts/tests/test_cubeforge.py` | Headless regression/integration suite. |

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

# Draft with a stored ruleset (pack size, pack count, seat cap, token filler)
python cubeforge.py --preset full --ruleset quick --prepare-only

# Override a ruleset for a single run: five-card packs, four packs, no token filler
python cubeforge.py --preset full --pack-size 5 --num-packs 4 --no-fill-pod-with-tokens --prepare-only

# Refresh card metadata (requires DOK_API_KEY in .env or the environment)
python cubeforge.py --refresh-cards --prepare-only

# Fetch only recipe-title art, or check every metadata record
python -m scripts.fetch_card_images --preset draconian-measures
python -m scripts.fetch_card_images --all

# Generate CubeStats from a generated cube table or semicolon-delimited CSV
python -m scripts.stats.cube_stats --cube output/cubes/draconian-measures-as-designed.md
```

### Ruleset-related CLI flags

| Flag | Meaning |
| --- | --- |
| `--ruleset NAME` | Select a stored ruleset from `data/rulesets.json` (default: `classic`). |
| `--pack-size N` | Cards per pack; overrides the selected ruleset for this run. |
| `--num-packs N` | Packs (rounds) per player; overrides the selected ruleset for this run. |
| `--fill-pod-with-tokens` / `--no-fill-pod-with-tokens` | Force token filler on/off for this run; otherwise the ruleset decides. |

The seat cap follows the ruleset's `maxPlayers` when set, and is otherwise dictated by the cube
size (`draftable copies ÷ picks per player`). `prepare_cube` enforces the cap before a draft or
simulation starts.

## Outputs and environment

Generated tables and reports go under `output/cubes/` and `output/reports/`. Desktop exports use
`output/decks/`, `output/drafts/`, and `output/bot-picks/`; runtime logs go under `logs/`. These
local outputs are Git-ignored.

Useful environment variables (normally set for you by the CLI or Studio):

| Variable | Purpose |
| --- | --- |
| `CUBEFORGE_CUBE_PATH` | Generated cube table to draft from. |
| `CUBEFORGE_CARDS_JSON` | Card metadata JSON (default: bundled `data/cards.json`). |
| `CUBEFORGE_NUM_PLAYERS` | Seats for the draft window. |
| `CUBEFORGE_PACK_SIZE`, `CUBEFORGE_NUM_PACKS` | Draft shape (default: ruleset values). |
| `CUBEFORGE_FILL_POD_WITH_TOKENS` | `1`/`0` token-filler choice. |
| `CUBEFORGE_MAX_PLAYERS` | Seat cap derived from the ruleset and cube size. |
| `CUBEFORGE_SEED` | Reproducibility seed for the draft itself. |
| `DOK_API_KEY` | Only for the explicit metadata-refresh operation. |

## Headless checks

Before submitting a change, run from the repository root:

```sh
python -m compileall -q cubeforge.py scripts
python -m unittest discover -s scripts/tests -v
node --check web/app.js
python scripts/build_static_site.py --output output/site
```

GitHub Actions runs the same checks plus smoke runs of all three shipped presets (including a
Draconian Measures simulation). See [contributing.md](contributing.md) for the full PR workflow.
