# Contributing to CubeForge

Thanks for helping improve CubeForge. This guide covers **code** contributions; cubes, rulesets, and
content have their own walkthroughs:

- [adding-a-cube.md](adding-a-cube.md) — add a new cube via PR.
- [adding-a-ruleset.md](adding-a-ruleset.md) — add a draft ruleset (rule preset) via PR.
- [content.md](content.md) — linked packages, tokens, metadata, and artwork.

## Development setup

Python 3.10+ (3.11 in CI) and Tkinter are required for the desktop app. Node.js is only needed for
the browser-JavaScript syntax check.

```sh
git clone https://github.com/joaodperes/CubeForge.git
cd CubeForge
python -m pip install -r requirements.txt
```

Optional: copy `.env.example` to `.env` and add `DOK_API_KEY` if you intend to refresh card
metadata. Ordinary development never needs it.

## Project layout

```text
assets/
  cards/<House>/*.png          Card and token artwork
  enhancements/*               Bonus-icon art and overlays
  houses/*.png                 House symbols
data/
  cards.json                   Bundled card metadata snapshot
  cube_presets.json            Shared preset catalog
  rulesets.json                Shared draft ruleset catalog
  linked_cards.json            Explicit generic linked-package registry
  cubes/*.txt                  Editable recipes and per-copy annotations
docs/                          Component docs and contribution guides
scripts/
  app.py                       Studio control center
  build_static_site.py         Static Lab builder
  cube_definition.py           Recipe parsing and Gigantic inclusion
  cube_generator.py            Cube table, enhancement, and CSV generation
  cubeforge.py                 Shared CLI/workflow coordinator
  deckbuilding.py              Deck validation and export rules
  draft_simulator.py           Bot AI and headless draft simulation
  draft_ui.py                  Desktop draft window and deckbuilder
  rulesets.py                  Draft ruleset catalog loader
  mechanics.py                 Houses, tokens, linked cards, shared helpers
  stats/cube_stats.py          Charts and balance reports
  tests/test_cubeforge.py      Headless regression/integration suite
web/
  index.html, app.js, styles.css, favicon.svg   Static CubeForge Lab
```

## Checks every change must pass

From the repository root:

```sh
python -m compileall -q cubeforge.py scripts
python -m unittest discover -s scripts/tests -v
node --check web/app.js
python scripts/build_static_site.py --output output/site
```

GitHub Actions (`.github/workflows/checks.yml`) runs the same four steps on every push and pull
request, plus smoke runs of all three shipped presets (including a Draconian Measures simulation).
`.github/workflows/pages.yml` builds and deploys the Lab to GitHub Pages from `main`.

## Pull-request workflow

1. Fork and create a branch from `main` (for example `git checkout -b my-feature`).
2. Make your change with tests where the behavior is testable headlessly — new ruleset validation,
   pack-shape changes, deckbuilding rules, and static-site bundling all have patterns in
   `scripts/tests/test_cubeforge.py`.
3. Run the four checks above locally.
4. Open a PR against `main` describing **what** changed and **why**. For data contributions, name
   the preset or ruleset affected and how you validated it (generation run, simulation, draft).
5. Keep PRs focused: one cube, one ruleset, or one behavioral change per PR when possible.

## Conventions

- Pure Python for scripts; no new runtime dependencies without discussion (see `requirements.txt`).
- The Lab is static and offline by default: no network calls at draft time. Display names and room
  metadata live in localStorage; draft picks, bot logs, and deck selections stay in memory until the
  user downloads a file. The optional Firebase relay (`docs/multiplayer-cloud.md`) is the only
  exception; keep it disabled unless a deployment explicitly opts in.
- UI labels and catalogs live in data files (`data/cube_presets.json`, `data/rulesets.json`) rather
  than being hard-coded per interface.
- Reproducibility matters: seeded behavior must stay reproducible for the same seed, preset, and
  assignment mode.
- Documentation lives in `docs/`; update it in the same PR as the behavior it describes.

## Reporting bugs and proposing features

Use the [issue tracker](https://github.com/joaodperes/CubeForge/issues). Include the preset,
ruleset, seed (if any), and interface (Studio/CLI/Lab) — drafts are not stored anywhere, so a
reproducible seed is the fastest way to diagnose a problem.
