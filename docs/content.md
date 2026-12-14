# Content and data

This guide covers everything contributors author as *data*: cube recipes, the preset catalog, draft
rulesets, linked-card packages, enhancement annotations, filler tokens, card metadata, and artwork.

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
- `# @house-enhancement-rate: 0.05` sets the randomized House Enhancement rate (fraction below 1)
  or an exact whole-number count (1 or greater); `0` disables randomized House Enhancements.
- Generated Markdown tables and CSV files are outputs under `output/cubes/`; do not use them as
  source lists. `data/cards.json` is the bundled metadata database, not a second cube list.

`data/linked_cards.json` is the contributor-editable registry for ordinary trigger-to-companion
packages. Each key is a trigger title and its ordered array is the companion list. Links are
explicit: CubeForge does not infer ordinary packages from card text, metadata, or set
co-occurrence. Recipe authors should omit companion-only cards as standalone lines when the trigger
is present. Repeated companions are preserved, and a trigger may link extra copies of itself; do not
deduplicate those entries.

Gigantic supports are separate from ordinary linked packages. Their eligible pool and any per-copy
preset assignments belong in the cube recipe, so support cards remain cube-local rather than
becoming global linked rules. The Draconian Measures recipe declares a three-card support pool and
one preset support for each of its seven Gigantic copies.

## Preset catalog

`data/cube_presets.json` is the shared catalog (CLI, Studio, and Lab read the same file):

```json
{
  "id": 1,
  "name": "full",
  "displayName": "Classic",
  "description": "…",
  "outputStem": "classic-7-house",
  "includeInLab": true,
  "defaultInStudio": true,
  "defaultInLab": false
}
```

- `name` is the filename stem under `data/cubes/` and the CLI/Lab preset key.
- A catalog entry without a matching `data/cubes/<name>.txt` recipe is omitted everywhere.
- `defaultInStudio` / `defaultInLab` pick the initial selection per interface.

| CLI preset | Studio name | Contents |
| --- | --- | --- |
| `full` | Classic | Curated base cube using the standard seven houses. |
| `aember-skies` | Aember Skies | Rarity-weighted Aember Skies sample; 573 standalone draft picks. |
| `draconian-measures` | Draconian Measures | Rarity-weighted Draconian Measures sample; 527 standalone draft picks and seven Gigantic copies. |

The two set-based recipes use three copies per Common, two per Uncommon, and one per Rare/Special;
reprints are deduplicated by title. Tokens and companion-only linked cards are not standalone picks.
A self-linked trigger remains draftable: the Draconian Measures recipe includes one Rare **Routine
Job**, and picking that physical copy adds two linked copies, for three Routine Jobs in the
exported deck.

Aember Skies includes three copies of each Shard in its recipe; Shards are standalone picks, not
linked packages. **Master of 1, Master of 2, and Master of 3** are separate cards, not a linked
package.

## Draft rulesets

`data/rulesets.json` is the draft-format catalog shared by the CLI, Studio, and Lab. Each entry
stores the four draft-shape values every interface applies:

```json
{
  "id": 1,
  "name": "classic",
  "displayName": "Classic (6 packs × 10)",
  "description": "…",
  "numPacks": 6,
  "packSize": 10,
  "maxPlayers": null,
  "fillPodWithTokens": true,
  "defaultInStudio": true,
  "defaultInLab": true
}
```

| Field | Meaning |
| --- | --- |
| `numPacks` | Packs (rounds) dealt to each player. Whole number ≥ 1. |
| `packSize` | Cards in each pack. Whole number ≥ 1. |
| `maxPlayers` | Seat cap. `null`/`""` (empty) means the cap is dictated by the cube size; otherwise a whole number ≥ 2 that can only lower the cube-size limit. |
| `fillPodWithTokens` | `true` fills exported decks to 36 cards with house filler tokens; `false` exports drafted slots only (18–36 cards). |

The catalog ships three entries: `classic` (the default), `quick`, and a built-in `custom`. The
`custom` entry is reserved: the Studio and Lab treat it as “let me type the numbers”, revealing
the pack inputs instead of applying stored values. Its stored shape fields still apply wherever
`custom` is selected outside those inputs (for example `--ruleset custom` on the CLI).

Validation lives in `scripts/rulesets.py`: ids, names, and display names must be unique, and the
four shape fields are type-checked. See [adding-a-ruleset.md](adding-a-ruleset.md) for the PR
workflow.

## Enhancements and Gigantic supports

CubeForge recognizes six bonus-icon keys: `Enh.Amber`, `Enh.Capture`, `Enh.Draw`, `Enh.Damage`,
`Enh.Discard`, and Draconian Measures' `Enh.Power` (**+1 Power Counter**). Power Counter pips are
creature-only.

### Unified as-designed and randomized assignments

CubeForge uses one assignment mode for houses, standard enhancement pips, House Enhancements, and
Gigantic supports. **As-designed** mode honors recipe annotations where present; components without
a pinned choice use seeded defaults, subject to the standard-pip manual rule below. **Randomized**
mode ignores recipe placements and rerolls every available variable component from the seed. Studio
and the CLI default to as-designed; Lab bundles the as-designed pool and exposes one checkbox to
switch to randomized mode.

In randomized mode, the standard enhancement inventory is read from non-token recipe copies and
their ordinary linked companions. CubeForge redistributes only that finite inventory; it does not
invent bonus icons. Printed aember and assigned standard or House Enhancement pips share a
**five-icon ceiling**. Power Counter pips are assigned only to creatures. If no source card
contributes a standard icon, the draft simply has no bonus pips of that type.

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

Repeated card-title lines are separate copies. Any `Enh.*=…` annotation activates manual
standard-pip placement in as-designed mode; `# @manual-enhancements` activates it even when no
standard pips are annotated. With manual placement, unannotated copies receive no standard bonus
pips. `House=…` assigns that copy to an eligible house; `Enh.House=…` targets a different house and
contributes one House Enhancement pip. Randomized mode ignores those placements and uses the
recipe's House Enhancement rate (default 5% of non-token copies; a whole number of 1 or more means
an exact count). Each copy can receive at most one House pip. Manual assignments that exceed the
five-icon ceiling, assign pips to a token, or assign `Enh.Power` to a non-creature are rejected
during cube generation.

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

The `Enh.House` field stores the target house in generated Markdown/CSV tables, saved decks, draft
exports, static site bundles, and CubeStats summaries. It is rendered as a house pip and contributes
one pip to draft scoring and the five-icon ceiling.

### Card-face previews

Card-face previews follow Keyteki's card renderer: one count-specific blue backing sits behind the
complete enhancement stack, and each bonus type uses its own tightly cropped pip art with its native
aspect ratio. On a 300-by-420 card, the backing starts at `(14, 59 + 30 × printed aember)`. The
32px source pips are shown 28px wide, starting at `(20, 69 + 30 × printed aember)` with a 27.125px
vertical pitch. Both interfaces scale that layout with the card. Studio uses high-quality Lanczos
resizing; Lab preserves the pip aspect ratio in CSS.

## Filler tokens

The configured filler token for each selected house fills its remaining deck slots up to 12 (when
the ruleset's `fillPodWithTokens` option is on). Tokens are not draft picks. Coverage per house is
listed in [draft-scripts.md](draft-scripts.md#filler-token-coverage); mappings live in
`scripts/mechanics.py`, house icons in `assets/houses/`, and token artwork, where bundled, in
`assets/cards/`.

## Card metadata and artwork

- `data/cards.json` is the bundled metadata snapshot (titles, houses, stats, image URLs). Ordinary
  use is offline; refreshing it from Decks of KeyForge needs `DOK_API_KEY` (see
  [studio.md](studio.md#card-data-and-artwork)).
- Card art lives under `assets/cards/<House>/*.png`. The fetcher
  (`python -m scripts.fetch_card_images`) skips existing files and checks each eligible house
  independently for house-scoped URLs.
- House icons are in `assets/houses/`; enhancement pips and count-specific backings are in
  `assets/enhancements/` (sourced from keyteki/keyteki, AGPL-3.0 — see the asset notice).

## Related guides

- [adding-a-cube.md](adding-a-cube.md) — ship a new cube via PR.
- [adding-a-ruleset.md](adding-a-ruleset.md) — ship a new draft ruleset via PR.
- [draft-scripts.md](draft-scripts.md) — how the scripts consume this data.
- [contributing.md](contributing.md) — checks every data change must pass.
