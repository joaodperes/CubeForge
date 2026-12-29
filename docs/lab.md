# CubeForge Lab

CubeForge Lab is the browser-only edition for static hosting: pick a cube preset and a draft
ruleset, set an optional seed, then create a room from the Draft tab. The Lab bundles one
as-designed copy pool per preset and keeps all draft picks in memory.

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

## Multiplayer rooms

The Lab's multiplayer draft is local-first: there is no account system, and the default build
stores no room data on a server. Creating a room writes the room (name, optional password, host,
seats, and draft configuration) to this browser's `localStorage`; a `BroadcastChannel` relays live
changes between open tabs. To play with another person, open the same built site in a second tab or
window on the same browser, choose **Lobby → Browse rooms**, and join. The room code is shown for
reference and copying, but joining is done through the room list rather than a remote invite link.

The optional Firebase relay described in [multiplayer-cloud.md](multiplayer-cloud.md) changes
that boundary: room metadata and draft messages are mirrored to a free Realtime Database project,
so a player on another device can enter the room code and request a seat. The relay is off unless
`web/realtime-config.js` is explicitly enabled.

- **Display name** — the first time you create or join a room, the Lab asks for a display name. It
  is saved in localStorage and reused on later visits; there is no account or server-side identity.
- **Room name and password** — both are optional. A password gates joining through the lobby; it is
  stored with the room metadata (hashed when the optional cloud relay is enabled).
- **Seats** — the host seat is human and stays human. The host can add or remove seats up to the
  cap derived from the cube (`draftable copies ÷ picks per player`) and the selected ruleset's
  stored `maxPlayers` cap. Each seat is set to **off**, **AI**, or **human**. Off seats are excluded
  from the draft; AI seats pick automatically; human seats wait for the player in that seat.
- **Starting** — the host starts the draft only when every seat is human or AI and at least two
  seats are configured. The start button is disabled while any seat is off, while the room is not
  the host's, or while a non-lobby room is already drafting.
- **Turns** — seats pick in snake order; pack direction alternates each round. The host tab
  coordinates bot picks and validates human picks. A human seat's tab renders that seat's pack and
  sends the chosen card to the host; other tabs receive the pick event and update in place. A lone
  host can still hot-seat any empty human seat in the same tab; once another player has joined,
  each human seat is controlled by the tab that owns it.

Rooms are scoped to one browser profile in the default build. A tab that closes simply stops
participating; the host tab must remain open while a draft is running because it coordinates bot
picks and validates human picks. Room metadata persists in localStorage, but draft picks do not:
they stay in memory and are never written to storage or uploaded. Removing a room (leaving as the
last host) deletes its local metadata; leaving a lobby room transfers hosting to another human
seat when one exists.

### Optional cloud relay

`docs/multiplayer-cloud.md` describes an opt-in Firebase Realtime Database relay that lets a
second device join the same room. When `web/realtime-config.js` is disabled (the default), the
Lab is fully offline and same-browser only. When enabled, room metadata and draft messages are
written to Firebase under a free Spark project; the host tab still owns seats, pack order, and
bot picks. The relay does not upload the card bundle, and draft picks remain transient messages
rather than permanent files. Enabling it changes the privacy model from "this browser only" to
"this browser plus the configured Firebase project", so review the rules and `docs/multiplayer-cloud.md`
before turning it on for a public deployment.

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

Drafts remain in the browser tab and are not uploaded by the app in local mode. Display names and
room metadata are stored in this browser's localStorage; draft picks, bot logs, and deck selections
stay in memory and are never written to storage. With the optional cloud relay enabled, room
metadata and draft messages are also written to the configured Firebase project; see the privacy
notes in `docs/multiplayer-cloud.md`. Draft, deck, and bot-pick files are created only when the
user clicks a download button. The Lab does not include Studio's metadata refresh, cube generation, or
balance-report controls. The app does not transmit draft data; GitHub Pages may log request
metadata — see the [GitHub Pages privacy note](https://docs.github.com/en/github/working-with-github-pages/about-github-pages).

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
| Where drafts live | Picks in memory; room metadata in localStorage (optionally Firebase) | Files under `output/` |
