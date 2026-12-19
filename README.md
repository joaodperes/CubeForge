# CubeForge — KeyForge Draft Cube

CubeForge is an unofficial KeyForge drafting tool with two interfaces: the local Python/Tkinter
**CubeForge Studio** and a static, browser-based **CubeForge Lab**. It supports bot-assisted drafts,
a 36-card deckbuilder, per-copy enhancements, Gigantics, linked-card packages, customizable draft
rulesets, and cube statistics. The shipped cube recipes are `full`, `aember-skies`, and
`draconian-measures`.

Ordinary generation, drafting, simulation, and reporting use the bundled `data/cards.json`; they do
not require a Decks of KeyForge API key. Start with the [Quick Start](#quick-start).

## Contents

- [CubeForge — KeyForge Draft Cube](#cubeforge--keyforge-draft-cube)
  - [Contents](#contents)
  - [Quick Start](#quick-start)
  - [Documentation](#documentation)
  - [Features and shipped presets](#features-and-shipped-presets)
  - [Draft rulesets](#draft-rulesets)
  - [Contributing](#contributing)
  - [Feature wishlist](#feature-wishlist)
  - [Roadmap and current scope](#roadmap-and-current-scope)
  - [Credits, license, and intellectual property](#credits-license-and-intellectual-property)

## Quick Start

Python 3.10 or newer and Tkinter are required for the desktop app. Install the Python dependencies
from the repository root, then launch Studio:

```sh
python -m pip install -r requirements.txt
python cubeforge.py
```

Studio lets you choose a cube, a draft ruleset, pack sizes, and player count, then generate a cube,
start a draft, run simulations, create balance reports, and manage card metadata or artwork.

To build and run the browser edition locally:

```sh
python scripts/build_static_site.py --output output/site
python -m http.server 8000 --directory output/site
```

The DoK API key is needed only for the explicit metadata-refresh operation; card data is bundled for
normal use.

## Documentation

Detailed documentation lives in the [`docs/`](docs/) folder, split by component:

| Document | Covers |
| --- | --- |
| [docs/draft-scripts.md](docs/draft-scripts.md) | Draft and deckbuilding rules, the shared draft scripts, CLI examples, simulations, and stats. |
| [docs/studio.md](docs/studio.md) | The desktop CubeForge Studio control center. |
| [docs/lab.md](docs/lab.md) | The browser CubeForge Lab: draft rulesets, customization page, building, and deployment. |
| [docs/content.md](docs/content.md) | Cube recipes, presets, linked packages, enhancements, tokens, rulesets, and card data. |

Contribution guides:

| Guide | Covers |
| --- | --- |
| [docs/contributing.md](docs/contributing.md) | Development setup, checks, and the pull-request workflow for code contributions. |
| [docs/adding-a-cube.md](docs/adding-a-cube.md) | How to add a new cube via pull request. |
| [docs/adding-a-ruleset.md](docs/adding-a-ruleset.md) | How to add a draft ruleset (rule preset) via pull request. |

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
are deduplicated by title. Tokens and companion-only linked cards are not standalone picks.

Linked packages are explicit: each trigger maps to its ordered companion list in
`data/linked_cards.json`, and CubeForge does not infer ordinary packages from card text, metadata,
or set co-occurrence.

## Draft rulesets

Pack sizes and quantities are customizable through **draft rulesets** stored in
`data/rulesets.json`. Each ruleset records:

- **Number of packs** dealt to each player (rounds).
- **Cards per pack** (pack size).
- **Maximum players** — may be left empty so the seat cap is dictated by the cube size.
- **Fill pod with tokens** — whether exported decks are filled to 36 cards with house filler
  tokens (yes/no).

The shipped `classic` ruleset (6 packs × 10 cards, 60 picks per player, token filler on) is the
default everywhere; `quick` (4 packs × 7) demonstrates a faster format. The CLI accepts
`--ruleset` plus `--pack-size` / `--num-packs` overrides, Studio exposes the same controls in its
setup panel, and the Lab adds a ruleset selector with pack inputs to the Draft tab. See
[docs/adding-a-ruleset.md](docs/adding-a-ruleset.md) to contribute a new ruleset.

## Contributing

Contributions are welcome — cubes, rulesets, content, documentation, and code. Start with:

- [docs/contributing.md](docs/contributing.md) — setup, the headless checks, and PR workflow.
- [docs/adding-a-cube.md](docs/adding-a-cube.md) — add a new cube via PR.
- [docs/adding-a-ruleset.md](docs/adding-a-ruleset.md) — add a rule preset via PR.

Before submitting a change, run the headless checks from the repository root:

```sh
python -m compileall -q cubeforge.py scripts
python -m unittest discover -s scripts/tests -v
node --check web/app.js
python scripts/build_static_site.py --output output/site
```

## Multiplayer Lab rooms

The browser Lab's **Multiplayer Lab draft** starts local-first: open a room from the Lobby tab, give
it a name and optional password, then open the same page in another tab or window and join through
**Lobby → Browse rooms**. Each player supplies a display name that is stored in this browser's local
storage; room metadata (seats, host, password, and draft configuration) is also local. The host
adjusts seats in the lobby — each seat can be **off**, **AI**, or **human** — and starts the draft
once every seat is filled. AI seats pick automatically; human seats wait for their turn, so the host
tab coordinates the table while each player's tab renders the active pack.

For a second device, the optional Firebase relay in `docs/multiplayer-cloud.md` mirrors the same
room document and draft messages to a free Realtime Database project. The host tab remains the
authority for seats and picks; the relay only carries state. See
[docs/lab.md](docs/lab.md#multiplayer-rooms) for the full behavior and both scopes.

## Feature wishlist

The items below show where CubeForge is headed. They express intent, **not a commitment** — nothing
here is scheduled or guaranteed:

- **Shareable Lab draft links** — encode seed + ruleset + preset in the URL.
- Additional curated cube presets with balance review.
- Solve missing filler token for Keyraken and Ouboros houses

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
  implemented for same-browser rooms, with an optional Firebase relay for cross-device play; the
  relay requires a user-owned free Firebase project and its security rules.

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
