"""Shared KeyForge domain rules, houses, tokens, linked packages, and asset helpers."""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import unicodedata
from urllib.parse import quote, unquote, urlsplit, urlunsplit

# Selected filler tokens used by the deckbuilder. Ouboros is intentionally not mapped
# yet: it is present in the updated card database, but its filler token is still pending.
TOKEN_NAMES: dict[str, str] = {
    # Original 7 CotA/AoA houses
    'Brobnar': 'Warrior',
    'Dis': 'Snare',
    'Logos': 'Chronicler',
    'Mars': 'Rebel',
    'Sanctum': 'Defender',
    'Shadows': 'Prowler',
    'Untamed': 'Twilight Pixie',
    # Multi-set and set-based sample houses; not part of the 7-house base preset.
    'Saurian': 'Senator',
    'StarAlliance': 'Cadet',
    'Unfathomable': 'Cultist',
    'Ekwidon': 'Trader',
    'Geistoid': 'Minion',
    'Skyborn': 'Corsair',
    'Redemption': 'Sentinel',
    # Supported for optional/custom assignments; the shipped Aember Skies preset
    # resolves flexible cards within its seven active houses.
    'IronyxRebels': 'Minutemartian',
    'Elders': 'Researcher',
}

HOUSE_DISPLAY_NAMES: dict[str, str] = {
    'StarAlliance': 'Star Alliance',
    'IronyxRebels': 'Ironyx Rebels',
    'Ouboros': 'Ouboros',
    'Elders': 'Mars Elders',
}

# Actual filenames in the bundled house-icon pack are not always the API house key.
HOUSE_ICON_FILENAMES: dict[str, str] = {
    'StarAlliance': 'star-alliance.png',
    'IronyxRebels': 'rebels.png',
    'Ouboros': 'ouboros.png',
    'Keyraken': 'keyraken.png',
    'Elders': 'mars.png',
}

# Keyteki's houseless card faces do not carry a house icon. Match normalized
# titles/image slugs so their actual assigned house can be overlaid in the UI.
_HOUSE_BADGE_CARD_KEYS = frozenset({
    'buildyourchampion', 'diggingupthemonster', 'tomesgigantica',
    'akugyo', 'alienpuffer', 'anvilcrawler', 'beehemoth', 'blueaemberdrake',
    'colossipede', 'falcron', 'grinderswarm', 'grizzledwyvern',
    'hungryhippogriff', 'icarus20', 'impzilla', 'lancet', 'malifidragon',
    'naja', 'redaemberdrake', 'rorqual', 'screeyan', 'sentientcloud',
    'titanarpon', 'tyrannusaquilae', 'volax', 'yellowaemberdrake',
})

# Accent colors (RGB) for UI badges, placeholder cards, and charts.
HOUSE_COLORS: dict[str, tuple[int, int, int]] = {
    'Brobnar': (198, 56, 38),
    'Dis': (120, 44, 138),
    'Logos': (42, 125, 194),
    'Mars': (88, 168, 72),
    'Sanctum': (44, 108, 176),
    'Shadows': (72, 76, 86),
    'Untamed': (54, 128, 62),
    'Saurian': (186, 138, 36),
    'StarAlliance': (38, 154, 168),
    'Unfathomable': (32, 76, 122),
    'Ekwidon': (168, 92, 42),
    'Geistoid': (92, 118, 110),
    'Skyborn': (96, 146, 204),
    'Redemption': (164, 52, 74),
    'IronyxRebels': (138, 86, 52),
    'Elders': (112, 92, 148),
    'Ouboros': (126, 52, 150),
}

ENHANCEMENT_KEYS: tuple[str, ...] = (
    'Enh.Amber',
    'Enh.Capture',
    'Enh.Draw',
    'Enh.Damage',
    'Enh.Discard',
    'Enh.Power',  # Draconian Measures +1 Power Counter bonus icon
)
HOUSE_ENHANCEMENT_KEY = 'Enh.House'
DRACONIAN_MEASURES_EXPANSION = 'DRACONIAN_MEASURES'
# Contributor-editable source of truth for ordinary trigger-to-companion packages.
# Cube-specific Gigantic supports are declared and assigned in each cube recipe.
DATA_DIR = Path(__file__).resolve().parents[1] / 'data'
LINKED_CARDS_PATH = DATA_DIR / 'linked_cards.json'
_LINKED_CARDS_DATA = json.loads(LINKED_CARDS_PATH.read_text(encoding='utf-8'))
if not isinstance(_LINKED_CARDS_DATA, dict) or not all(
    isinstance(trigger, str)
    and isinstance(companions, list)
    and all(isinstance(companion, str) for companion in companions)
    for trigger, companions in _LINKED_CARDS_DATA.items()
):
    raise ValueError(f'Invalid linked-card mapping in {LINKED_CARDS_PATH}')
DEFAULT_LINKED_CARDS: dict[str, list[str]] = {
    trigger: list(companions)
    for trigger, companions in _LINKED_CARDS_DATA.items()
}

_ILLEGAL_FILENAME_CHARS = re.compile(r'[<>:"/\\|?*]')


def house_display_name(house: str) -> str:
    return HOUSE_DISPLAY_NAMES.get(house, house)


def canonical_text(value) -> str:
    """Return a title exactly as stored; never use display substitutions for keys."""
    return '' if value is None else str(value)


def display_text(value) -> str:
    """Render the ``Æ`` ligature as ``ae`` for visible text only."""
    return canonical_text(value).replace('\u00c6', 'ae').replace('\u00e6', 'ae')


def normalized_title(title: str) -> str:
    """Normalize punctuation, ligatures, accents, and case for title matching."""
    ascii_title = str(title or '').replace('\u00c6', 'ae').replace('\u00e6', 'ae')
    return ''.join(
        ch for ch in unicodedata.normalize('NFKD', ascii_title).casefold()
        if ch.isalnum()
    )


def sanitize_filename(title: str) -> str:
    """Return a cross-platform safe filename stem without transliterating card keys."""
    cleaned = canonical_text(title).replace(' ', '_').replace("'", '')
    cleaned = _ILLEGAL_FILENAME_CHARS.sub('', cleaned)
    cleaned = re.sub(r'_+', '_', cleaned).strip('._')
    return cleaned or 'card'


def is_house_scoped_image_url(image_url: str | None) -> bool:
    """Whether a card image URL has a Keyteki per-house directory component."""
    path = unquote(urlsplit(str(image_url or '').strip()).path)
    return any(part.casefold() == 'card-images-houses' for part in path.split('/'))


def card_image_url_for_house(image_url: str | None, house: str | None) -> str:
    """Select Keyteki's per-house card-face URL without changing its card slug.

    Keyteki stores house-specific printings below
    ``card-images-houses/<house>/<card-slug>.png``. Only the house directory is
    replaced; the source slug (which can intentionally differ from the canonical
    card title, including Æmber card names) and any query/fragment are preserved.
    URLs outside that structure remain unchanged.
    """
    url = str(image_url or '').strip()
    if not url or not house:
        return url
    parsed = urlsplit(url)
    if parsed.scheme not in {'http', 'https'} or not parsed.netloc:
        return url

    house_slug = ''.join(char.casefold() for char in str(house) if char.isalnum())
    if not house_slug:
        return url
    parts = parsed.path.split('/')
    for index, part in enumerate(parts[:-1]):
        if unquote(part).casefold() == 'card-images-houses':
            parts[index + 1] = quote(house_slug, safe='-')
            return urlunsplit((parsed.scheme, parsed.netloc, '/'.join(parts), parsed.query, parsed.fragment))
    return url


def requires_house_icon_overlay(card: dict | str) -> bool:
    """Whether this houseless card face needs its assigned house icon overlaid.

    The Keyteki image service includes source-house URLs for some houseless cards,
    so neither the URL's house directory nor the metadata's first house proves that
    the face itself has a printed house mark. Check the source title and image slug.
    """
    if isinstance(card, dict):
        candidates = [
            card.get('cardTitle'), card.get('CardTitle'), card.get('title'),
        ]
        image_urls = [
            card.get('cardTitleUrl'), card.get('imageUrl'), card.get('image_url'),
            card.get('img_url'),
        ]
        expansions = card.get('expansions') or []
        if isinstance(expansions, list):
            for expansion in expansions:
                if not isinstance(expansion, dict):
                    continue
                candidates.append(expansion.get('cardTitle'))
                image_urls.append(expansion.get('cardTitleUrl'))
                variant = expansion.get('card')
                if isinstance(variant, dict):
                    candidates.extend((variant.get('cardTitle'), variant.get('title')))
                    image_urls.extend((variant.get('cardTitleUrl'), variant.get('imageUrl')))
    else:
        candidates = [card]
        image_urls = []

    keys = {normalized_title(value) for value in candidates if value}
    for image_url in image_urls:
        if not image_url:
            continue
        path = unquote(urlsplit(str(image_url)).path)
        stem = Path(path).stem
        if stem:
            keys.add(normalized_title(stem))
    return bool(keys.intersection(_HOUSE_BADGE_CARD_KEYS))


def load_linked_cards(custom_path: str | Path | None = None) -> dict[str, list[str]]:
    """Load the linked-card package registry, optionally merging a custom JSON mapping."""
    registry = {k: list(v) for k, v in DEFAULT_LINKED_CARDS.items()}
    if not custom_path:
        return registry
    path = Path(custom_path)
    if not path.is_file():
        raise FileNotFoundError(f'Linked cards file not found: {path}')
    raw = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(raw, dict):
        raise ValueError('Linked cards JSON must map trigger card titles to lists of companion titles.')
    for trigger, companions in raw.items():
        if not isinstance(trigger, str) or not isinstance(companions, list) or not all(isinstance(c, str) for c in companions):
            raise ValueError(f'Invalid linked card entry for {trigger!r}')
        registry[trigger] = list(companions)
    return registry


def parse_linked_cards_field(value) -> list[str]:
    """Parse linked cards whether stored as a list or a semicolon-separated markdown string."""
    if not value:
        return []
    if isinstance(value, list):
        return [str(v).strip() for v in value if str(v).strip()]
    return [part.strip() for part in str(value).split(';') if part.strip()]


def assign_random_gigantic_supports(
    cards: list[dict],
    support_pool: list[str] | tuple[str, ...],
    rng,
) -> list[dict]:
    """Copy ``cards`` and assign one set support per Gigantic copy, with replacement.

    Existing non-support companions are preserved. Any support already present on a
    Gigantic copy is replaced by the randomly selected title. The input pool is never
    mutated; callers can disable this helper entirely for explicit/manual mappings.
    """
    supports = [str(title).strip() for title in support_pool if str(title).strip()]
    if not supports:
        return list(cards)
    support_keys = {normalized_title(title) for title in supports}
    result: list[dict] = []
    for card in cards:
        if not isinstance(card, dict) or not is_gigantic_card(card):
            result.append(card)
            continue
        link_key = 'LinkedCards' if 'LinkedCards' in card or 'linked_cards' not in card else 'linked_cards'
        existing = parse_linked_cards_field(card.get('LinkedCards', card.get('linked_cards')))
        preserved = [title for title in existing if normalized_title(title) not in support_keys]
        assigned = dict(card)
        assigned[link_key] = [*preserved, rng.choice(supports)]
        result.append(assigned)
    return result


def is_gigantic_card(card: dict) -> bool:
    """Return the metadata's oversized-card flag without filtering by card type."""
    if not isinstance(card, dict):
        return False
    # ``big`` is the source-of-truth metadata field. The other spellings support
    # generated cube rows and older/custom inputs. Never infer from ``cardType``.
    for key in ('big', 'IsGigantic', 'is_gigantic'):
        if key not in card or card[key] in (None, ''):
            continue
        raw = card[key]
        if isinstance(raw, bool):
            return raw
        if isinstance(raw, (int, float)):
            return raw != 0
        return str(raw).strip().casefold() in ('yes', 'true', '1', 'y')
    return False


def card_deck_slots(card: dict) -> int:
    """Number of 36-card deck slots occupied by selecting this drafted card copy.

    - Normal card: 1 slot
    - Gigantic creature: 2 slots (top half + bottom half)
    - Card with linked companions: base slots + number of linked companions
    """
    if not isinstance(card, dict):
        return 1
    base = 2 if is_gigantic_card(card) else 1
    linked = parse_linked_cards_field(card.get('LinkedCards', card.get('linked_cards')))
    return base + len(linked)


def _case_insensitive_lookup(directory: Path, filename: str) -> Path | None:
    if not directory.is_dir():
        return None
    exact = directory / filename
    if exact.is_file():
        return exact
    target = filename.casefold()
    try:
        for entry in directory.iterdir():
            if entry.is_file() and entry.name.casefold() == target:
                return entry
    except OSError:
        return None
    return None


def resolve_card_image_path(
    cards_dir: str | Path,
    house: str,
    title: str,
    image_link: str | None = None,
    candidate_houses: list[str] | tuple[str, ...] | None = None,
    allow_candidate_houses: bool = True,
) -> Path | None:
    """Find local art, optionally reusing a shared face from another house folder.

    ``candidate_houses`` retains the legacy fallback for shared/multi-house faces.
    Callers that know the source URL has per-house printings should set
    ``allow_candidate_houses=False``: borrowing (for example) Ironyx Rebels Shark
    Bait for a Mars copy silently shows the wrong printed face. An explicit
    ``image_link`` remains first so generated cube rows keep their resolved asset.
    """
    base = Path(cards_dir)
    candidates: list[Path] = []
    if image_link:
        candidates.append(base / image_link)
    raw_space = title.replace(' ', '_')
    san = sanitize_filename(title)
    house_candidates = ([house] if house else [])
    if allow_candidate_houses:
        house_candidates.extend(candidate_houses or [])
    houses = list(dict.fromkeys(house_candidates))
    for stem in dict.fromkeys([raw_space, san, title.replace("'", '').replace(' ', '_')]):
        for house_name in houses:
            if house_name:
                candidates.append(base / house_name / f'{stem}.png')

    for candidate in candidates:
        if candidate.is_file():
            return candidate
        matched = _case_insensitive_lookup(candidate.parent, candidate.name)
        if matched is not None:
            return matched
    return None


def resolve_house_icon_path(houses_dir: str | Path, house: str) -> Path | None:
    """Resolve a bundled house icon by house name, including known filename aliases."""
    if not house:
        return None
    directory = Path(houses_dir)
    candidates = []
    if house in HOUSE_ICON_FILENAMES:
        candidates.append(HOUSE_ICON_FILENAMES[house])
    candidates.extend((f'{house.lower()}.png', f'{house}.png', f'{house.replace(" ", "").lower()}.png'))
    for filename in dict.fromkeys(candidates):
        matched = _case_insensitive_lookup(directory, filename)
        if matched is not None:
            return matched
    return None
