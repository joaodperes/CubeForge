"""Shared KeyForge domain rules, houses, tokens, linked packages, and asset helpers."""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import unicodedata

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
DRACONIAN_MEASURES_EXPANSION = 'DRACONIAN_MEASURES'
# Contributor-editable source of truth for all global linked packages and the
# support cards that must never be independent draft picks.
DATA_DIR = Path(__file__).resolve().parents[1] / 'data'
LINKED_CARDS_PATH = DATA_DIR / 'linked_cards.json'
GIGANTIC_SUPPORT_CARDS_PATH = DATA_DIR / 'gigantic_support_cards.json'
_GIGANTIC_SUPPORT_CARD_DATA = json.loads(GIGANTIC_SUPPORT_CARDS_PATH.read_text(encoding='utf-8'))
if not isinstance(_GIGANTIC_SUPPORT_CARD_DATA, list) or not all(
    isinstance(title, str) and title.strip() for title in _GIGANTIC_SUPPORT_CARD_DATA
):
    raise ValueError(f'Invalid gigantic support-card list in {GIGANTIC_SUPPORT_CARDS_PATH}')
DEFAULT_GIGANTIC_SUPPORT_CARDS: frozenset[str] = frozenset(
    title.strip() for title in _GIGANTIC_SUPPORT_CARD_DATA
)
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


def normalized_title(title: str) -> str:
    """Normalize punctuation, accents, and case for unambiguous title matching."""
    return ''.join(
        ch for ch in unicodedata.normalize('NFKD', title).casefold()
        if ch.isalnum()
    )


def sanitize_filename(title: str) -> str:
    """Return a cross-platform safe stem for a card title (safe on Windows/macOS/Linux)."""
    cleaned = title.replace(' ', '_').replace("'", '')
    cleaned = _ILLEGAL_FILENAME_CHARS.sub('', cleaned)
    cleaned = re.sub(r'_+', '_', cleaned).strip('._')
    return cleaned or 'card'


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


def is_gigantic_support_card(title: str) -> bool:
    """Whether ``title`` is reserved as a linked Gigantic support card."""
    normalized = normalized_title(str(title or ''))
    return any(normalized_title(support) == normalized for support in DEFAULT_GIGANTIC_SUPPORT_CARDS)


def _expansion_names(record: dict) -> set[str]:
    """Return known set identifiers for a metadata record."""
    raw = record.get('expansions') or []
    if isinstance(raw, dict):
        raw = [raw]
    names = set()
    if isinstance(raw, list):
        for printing in raw:
            if isinstance(printing, dict):
                name = printing.get('expansion') or printing.get('set') or printing.get('setName')
                if name:
                    names.add(str(name).strip().casefold())
    for key in ('expansion', 'set', 'setName'):
        value = record.get(key)
        if isinstance(value, str) and value.strip():
            names.add(value.strip().casefold())
    return names


def validate_gigantic_support_links(
    cards: list[dict],
    linked_registry: dict[str, list[str]],
    support_cards: set[str] | frozenset[str] | None = None,
    active_triggers: set[str] | None = None,
) -> None:
    """Reject unsupported Gigantic support links before they enter a draft pool.

    A support-card companion is permitted only when the trigger is metadata-marked
    gigantic, the trigger has no more than one support companion, and the two cards
    have at least one printing in the same set. This validates explicit registry
    entries; it never creates a card-to-support mapping.
    """
    support_titles = support_cards or DEFAULT_GIGANTIC_SUPPORT_CARDS
    support_keys = {normalized_title(title) for title in support_titles}
    records_by_title: dict[str, dict] = {}
    for card in cards:
        if isinstance(card, dict) and card.get('cardTitle'):
            records_by_title.setdefault(normalized_title(str(card['cardTitle'])), card)

    active_keys = {normalized_title(title) for title in active_triggers} if active_triggers is not None else None
    for trigger, companions in linked_registry.items():
        if active_keys is not None and normalized_title(trigger) not in active_keys:
            continue
        support_links = [companion for companion in companions if normalized_title(companion) in support_keys]
        if not support_links:
            continue
        if len(support_links) > 1:
            raise ValueError(
                f'Gigantic {trigger!r} can link to at most one support card; found {support_links!r}.'
            )
        trigger_record = records_by_title.get(normalized_title(trigger))
        if trigger_record is None:
            raise ValueError(f'Cannot validate Gigantic support link for unknown trigger {trigger!r}.')
        if not is_gigantic_card(trigger_record):
            raise ValueError(f'Support card {support_links[0]!r} can only link from a Gigantic; {trigger!r} is not one.')
        support_record = records_by_title.get(normalized_title(support_links[0]))
        if support_record is None:
            # Minimal custom metadata fixtures may omit the support card entirely; the
            # generator will then omit that unavailable companion rather than infer it.
            continue
        shared_sets = _expansion_names(trigger_record) & _expansion_names(support_record)
        if not shared_sets:
            raise ValueError(
                f'Gigantic support link {trigger!r} → {support_links[0]!r} is not verified: '
                'the cards have no confirmed set in common.'
            )


def parse_linked_cards_field(value) -> list[str]:
    """Parse linked cards whether stored as a list or a semicolon-separated markdown string."""
    if not value:
        return []
    if isinstance(value, list):
        return [str(v).strip() for v in value if str(v).strip()]
    return [part.strip() for part in str(value).split(';') if part.strip()]


def gigantic_support_pool_for_expansion(cards: list[dict], expansion: str) -> list[str]:
    """Return linked-only Gigantic support titles printed in ``expansion``.

    The support-card registry identifies which titles are companion-only; expansion
    metadata, not shared-house membership, determines which supports belong to a
    particular set. Results follow set card-number order for stable seeded choices.
    """
    expansion_key = str(expansion or '').strip().casefold()
    support_keys = {normalized_title(title) for title in DEFAULT_GIGANTIC_SUPPORT_CARDS}
    numbered_titles: dict[str, tuple[int, str]] = {}
    for record in cards:
        if not isinstance(record, dict):
            continue
        title = str(record.get('cardTitle') or '').strip()
        if not title or normalized_title(title) not in support_keys:
            continue
        printings = record.get('expansions') or []
        if isinstance(printings, dict):
            printings = [printings]
        matching_numbers = []
        if isinstance(printings, list):
            for printing in printings:
                if not isinstance(printing, dict):
                    continue
                printed_set = str(
                    printing.get('expansion') or printing.get('set') or printing.get('setName') or ''
                ).strip().casefold()
                if printed_set != expansion_key:
                    continue
                raw_number = str(printing.get('cardNumber') or '')
                digits = ''.join(char for char in raw_number if char.isdigit())
                matching_numbers.append(int(digits) if digits else 10**9)
        if not matching_numbers and expansion_key not in _expansion_names(record):
            continue
        card_number = min(matching_numbers) if matching_numbers else 10**9
        key = normalized_title(title)
        candidate = (card_number, title)
        if key not in numbered_titles or candidate < numbered_titles[key]:
            numbered_titles[key] = candidate
    return [title for _number, title in sorted(numbered_titles.values(), key=lambda item: (item[0], item[1].casefold()))]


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
) -> Path | None:
    """Find local card art, falling back to another metadata-eligible house folder.

    Flexible-house cards often have one shared image file stored beneath only one
    house directory. Prefer art in the assigned house, then try the card's other
    eligible metadata houses rather than rendering a missing-image placeholder.
    """
    base = Path(cards_dir)
    candidates: list[Path] = []
    if image_link:
        candidates.append(base / image_link)
    raw_space = title.replace(' ', '_')
    san = sanitize_filename(title)
    house_candidates = ([house] if house else []) + list(candidate_houses or [])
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
