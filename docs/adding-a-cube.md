# How to add a new cube via PR

This walkthrough ships a new CubeForge cube from an idea to a merged pull request. It mirrors the
existing presets (`full`, `aember-skies`, `draconian-measures`).

## What a cube consists of

1. **A recipe** — `data/cubes/<name>.txt`, one card title per physical copy.
2. **A catalog entry** — an object in `data/cube_presets.json` whose `name` matches the recipe
   filename stem.
3. **Supporting content** (as needed) — linked packages in `data/linked_cards.json`, Gigantic
   support declarations inside the recipe, and fetched artwork.

The cube becomes available everywhere (CLI, Studio, Lab) only when both the recipe and the catalog
entry exist; entries without recipes are silently omitted, and recipes without entries are invisible
to the UI.

## Step 1 — Draft the recipe

Create `data/cubes/my-cube.txt`:

```text
# My Cube — a rarity-weighted sample across seven houses
# @house-enhancement-rate: 0.05
Some Card Title
Some Card Title
Some Other Card | House=Logos; Enh.Draw=1
Gigantic Creature | GiganticSupport=Support Card
# @gigantic-support-pool: Support Card
```

Rules of thumb:

- One line per physical copy; repeat a title for multiple copies.
- `#` lines are comments or directives (`# @include-big`, `# @gigantic-support-pool: …`,
  `# @house-enhancement-rate: …`, `# @manual-enhancements`, `# @manual-gigantic-supports`).
- Per-copy annotations use `Title | House=…; Enh.*=…; Enh.House=…; GiganticSupport=…`.
- Omit companion-only cards as standalone lines when their trigger is present — linked companions
  are added automatically during deckbuilding.
- Verify every title against `data/cards.json`; unknown titles land in the generation log as
  unresolved.

See [content.md](content.md#cube-recipes-and-linked-packages) for the full syntax reference.

## Step 2 — Add the catalog entry

Append to `data/cube_presets.json` (ids, names, and display names must be unique):

```json
{
  "id": 4,
  "name": "my-cube",
  "displayName": "My Cube",
  "description": "One-line description shown in Studio and the Lab.",
  "outputStem": "my-cube",
  "includeInLab": true,
  "defaultInStudio": false,
  "defaultInLab": false
}
```

- `name` must equal the recipe filename stem (`my-cube.txt` → `my-cube`).
- Leave `defaultInStudio` / `defaultInLab` `false` unless you intend to change the initial
  selection of an interface.
- Set `includeInLab: false` if the cube is not ready for the static site.

## Step 3 — Check coverage

- **Metadata**: every title resolves in `data/cards.json` (refresh from Decks of KeyForge first if
  your set is new — see [studio.md](studio.md#card-data-and-artwork)).
- **Houses and tokens**: each house in the recipe has a filler-token mapping in
  `scripts/mechanics.py` (`TOKEN_NAMES`); otherwise deck export refuses that house.
- **Linked packages**: ordinary trigger→companion mappings go in `data/linked_cards.json` — links
  are never inferred. Gigantic support pools stay in the recipe.
- **Artwork**: `python -m scripts.fetch_card_images --preset my-cube` fetches missing local art
  from the URLs in `data/cards.json`.

## Step 4 — Generate and simulate

```sh
python cubeforge.py --preset my-cube --seed 42 --prepare-only --stats
python cubeforge.py --preset my-cube --players 4 --seed 42 --simulate 10 --prepare-only
```

Check the generated table (`output/cubes/`), the CubeStats report (`output/reports/`), and the
simulation's legal-deck rate. For a quick sanity draft:

```sh
python cubeforge.py --preset my-cube --seed 42
```

## Step 5 — Run the checks

```sh
python -m compileall -q cubeforge.py scripts
python -m unittest discover -s scripts/tests -v
node --check web/app.js
python scripts/build_static_site.py --output output/site
```

If you touched test-covered behavior, extend `scripts/tests/test_cubeforge.py` (for example, assert
your preset appears in the catalog and bundles into the static site).

## Step 6 — Open the PR

1. Branch from `main`: `git checkout -b add-my-cube`.
2. Commit the recipe, the catalog entry, `data/linked_cards.json` changes (if any), and tests.
3. Open a pull request describing the cube's source set, house distribution, copy counts
   (Common/Uncommon/Rare), and the seeds you validated.
4. CI (`.github/workflows/checks.yml`) re-runs the checks and smoke-tests the shipped presets.

Related: [adding-a-ruleset.md](adding-a-ruleset.md) for draft formats, and
[contributing.md](contributing.md) for the general workflow.
