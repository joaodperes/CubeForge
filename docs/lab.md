# CubeForge Lab

CubeForge Lab is the browser-only edition for static hosting: pick a cube preset and a draft
ruleset, set the number of players and an optional seed, then click **Start a draft**. The Lab
bundles one as-designed copy pool per preset and keeps all draft state in memory.

## Using the Lab

- **Cube preset** — choose among the bundled presets (`full`, `aember-skies`,
  `draconian-measures`; Draconian Measures is the default).
- **Draft ruleset** — select a stored ruleset from `data/rulesets.json` (bundled as
  `data/rulesets.json` in the built site). A stored ruleset fills in the pack inputs silently;
  choosing **Custom** reveals the cards-per-pack, packs-per-player, and token-filler inputs so you
  can shape one draft without editing data.
- **Cards per pack / Packs per player** — editable pack structure; together they decide how many
  picks each seat receives (the classic ruleset deals 6 × 10 = 60).
- **Players, including you** — seat count, capped by the ruleset's seat cap (when stored) and by
  the cube size (`draftable copies ÷ picks per player`).
- **Draft seed (optional)** — reuse a seed with the same preset, ruleset, and assignment mode to
  reproduce house placement, standard and House Enhancements, Gigantic supports, pack order, and
  bot picks.
- **Variable components** — a single **Use as-designed assignments** toggle. Leave it checked to
  keep recipe-authored house, standard enhancement, House Enhancement, and Gigantic-support
  placements where available; uncheck it to reroll all available variable components together.

Each seat receives the number of packs the ruleset defines; bot seats pick automatically and pack
direction alternates between rounds. Lab bots mirror the Studio's drafting brain: AERC goals act
as a reference for a barely-functional deck rather than a ceiling (stats keep counting past them),
house commitment ramps with deck slots, `cards.json` synergies influence picks, and a card clearly
stronger than the best committed option in the same pack earns a **house pivot** — bots can change
direction mid-draft the way a human drafter would. The Deckbuilder tab appears after the draft;
**Cube Contents** shows per-title counts and linked companions; **Info & Rules** contains the rule
summary and token reference; **Customization** explains how to contribute (see below).

### Deck export and token filler

**Cube Contents → Deckbuilder** validates three houses with 6–12 effective slots each. The
*Fill decks with tokens* control (from the ruleset, adjustable before the draft starts) decides
whether the export fills each house up to twelve with its filler token — a legal 36-card deck — or
exports the drafted slots only (18–36 cards, no tokens).

### Privacy

Drafts remain in the browser tab and are not uploaded by the app. Draft, deck, and bot-pick files
are created only when the user clicks a download button. The Lab does not include Studio's
metadata refresh, cube generation, or balance-report controls. The app does not transmit draft
data; GitHub Pages may log request metadata — see the
[GitHub Pages privacy note](https://docs.github.com/en/github/working-with-github-pages/about-github-pages).

## The Customization page

The **Customization** tab explains how to contribute to the repository, split by contribution type:

- **Rule presets** — add or edit draft rulesets in `data/rulesets.json`
  ([adding-a-ruleset.md](adding-a-ruleset.md)).
- **Cubes** — add a recipe plus catalog entry
  ([adding-a-cube.md](adding-a-cube.md)).
- **Code base** — Studio, Lab, and draft-script contributions
  ([contributing.md](contributing.md)).
- **Content & media** — linked packages, filler tokens, metadata, and artwork
  ([content.md](content.md)).
- **Documentation** — improve the `docs/` folder itself.

The page links to each guide on GitHub so it works from any hosted build of the site.

## Build and serve locally

```sh
python scripts/build_static_site.py --output output/site
python -m http.server 8000 --directory output/site
```

Then open `http://localhost:8000`. The builder packages the shipped presets, the ruleset catalog,
metadata needed by the client, enhancement and house icons, and available local card art into a
static output directory. Faces that lack a printed house mark (or come from another house) get a
keyteki-style house corner — a house-colored triangle at the top-left with the sigil over it,
matching keyteki's `maverick-<house>` piece (never a full-card border); when per-house art
exists, the native face is used with no overlay at all.

## Deploy on GitHub Pages

Set **Settings → Pages → Build and deployment → Source** to **GitHub Actions**.
`.github/workflows/pages.yml` builds and deploys on pushes to `main` when relevant source paths
change, or when run manually.

## Lab vs. Studio

| | Lab (browser) | Studio (desktop) |
| --- | --- | --- |
| Draft shape | Bundled rulesets + editable pack inputs | Ruleset + editable pack inputs |
| Cube generation | Pre-built at site build time | On demand, with logs and CSV |
| Metadata refresh / image fetch | No | Yes (needs `DOK_API_KEY` for refresh) |
| Stats & simulations | No | Yes |
| Where drafts live | Memory, until you download | Files under `output/` |
