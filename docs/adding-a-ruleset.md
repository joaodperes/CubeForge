# How to add a draft ruleset via PR

Draft rulesets (rule presets) describe **how** a draft is shaped, independent of which cube is
played. They are stored in `data/rulesets.json` and consumed by the CLI, the desktop Studio, and
the browser Lab from the same file.

## Field reference

Each entry in the `data/rulesets.json` list:

```json
{
  "id": 4,
  "name": "grand",
  "displayName": "Grand (8 packs × 10)",
  "description": "Eight ten-card packs per player for 80 picks; the cube size still dictates the seat cap.",
  "numPacks": 8,
  "packSize": 10,
  "maxPlayers": null,
  "fillPodWithTokens": true,
  "defaultInStudio": false,
  "defaultInLab": false
}
```

The shipped ids `1` (`classic`), `2` (`quick`), and `3` (`custom`) are taken — pick a free id.
The name `custom` is reserved by the Studio and Lab: selecting it reveals the pack inputs
instead of applying stored values.

| Field | Required | Rules |
| --- | --- | --- |
| `id` | yes | Integer, unique across the catalog. |
| `name` | yes | Unique, filesystem-safe key; used by `--ruleset`, Studio, and the Lab. |
| `displayName` | yes | Unique label shown in the UIs. |
| `numPacks` | yes | Packs (rounds) per player; whole number ≥ 1. |
| `packSize` | yes | Cards per pack; whole number ≥ 1. |
| `maxPlayers` | no | Seat cap. Leave **empty** (`null` or `""`) so the cap is dictated by the cube size (`draftable copies ÷ (numPacks × packSize)`). Otherwise a whole number ≥ 2 — it can only lower the cube-size limit, never raise it. |
| `fillPodWithTokens` | no (default `true`) | `true`: exported decks are filled to 36 cards with house filler tokens. `false`: decks export drafted slots only (18–36 cards). |
| `description` | no | One-line explanation shown next to the selector. |
| `defaultInStudio` / `defaultInLab` | no (default `false`) | Marks the initial selection for that interface. Ship at most one default per interface. |

Validation lives in `scripts/rulesets.py` (`load_rulesets`): unique ids/names/display names, integer
ranges, boolean filler flag, and the empty-`maxPlayers` convention. Invalid catalogs fail fast at
import time, so a malformed PR breaks the checks rather than a user's draft.

## Designing a ruleset

- **Picks per player = `numPacks × packSize`** must leave enough cards for a legal deck: three
  houses × 6 minimum effective slots = 18 picks at the low end, while the seat cap
  (`pool ÷ picks per player`) shrinks automatically for larger shapes. The classic shape is 6 × 10
  = 60 picks; `quick` is 4 × 7 = 28.
- Keep `fillPodWithTokens: true` unless the format intends partial decks — the deckbuilder and
  auto-builder validate 6–12 slots per house either way.
- Seat caps are for formats that limit table size regardless of cube size; most cubes are better
  served by the empty (cube-dictated) default.

## Where a ruleset surfaces

- **CLI**: `python cubeforge.py --ruleset <name>` (plus `--pack-size` / `--num-packs` /
  `--fill-pod-with-tokens` / `--no-fill-pod-with-tokens` one-run overrides). See
  [draft-scripts.md](draft-scripts.md#ruleset-related-cli-flags).
- **Studio**: the *Draft ruleset* selector fills the pack inputs and seat ceiling; all four values
  remain editable for a single run. See [studio.md](studio.md#draft-and-cube-setup).
- **Lab**: the *Draft ruleset* select plus pack inputs on the Draft tab; the built site bundles the
  catalog as `data/rulesets.json`. See [lab.md](lab.md#using-the-lab).

## Step-by-step

1. Branch from `main`: `git checkout -b add-<name>-ruleset`.
2. Append your entry to `data/rulesets.json` with a fresh unique `id`.
3. Validate locally:

   ```sh
   python -c "from scripts.rulesets import load_rulesets; print([r['name'] for r in load_rulesets()])"
   python cubeforge.py --preset full --ruleset <name> --prepare-only
   python -m unittest discover -s scripts/tests -v
   node --check web/app.js
   python scripts/build_static_site.py --output output/site
   ```

4. Optionally add a regression test in `scripts/tests/test_cubeforge.py` (catalog validation, a
   custom-shape `run_draft`, or token-filler-off `build_deck` are good patterns).
5. Open a PR describing the format, its intended table size, and the seeds you tried. Update
   [content.md](content.md#draft-rulesets) if you introduce a new convention.

Related: [adding-a-cube.md](adding-a-cube.md) for cubes, [contributing.md](contributing.md) for the
general PR workflow.
