"""Helpers for reading human-editable cube recipes and metadata-driven inclusions."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .mechanics import is_gigantic_card, normalized_title

INCLUDE_BIG_DIRECTIVE = "@include-big"


def _as_list(value: Any) -> list[Any]:
    if isinstance(value, list):
        return value
    if isinstance(value, str) and value.strip():
        return [value]
    return []


def _record_houses(record: dict) -> list[str]:
    raw = record.get('houses') or record.get('house')
    return list(dict.fromkeys(
        str(house).strip() for house in _as_list(raw) if str(house).strip()
    ))


def _truthy(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    return str(value or '').strip().casefold() in {'1', 'true', 'yes', 'y'}


def read_cube_titles(
    recipe_path: str | Path,
    cards_json_path: str | Path | None = None,
    *,
    cards: list[dict] | None = None,
) -> list[str]:
    """Read recipe titles and expand ``# @include-big`` from ``big: true`` metadata.

    The directive adds any metadata-marked oversized card whose house is already
    represented by a fixed-house card in the recipe. This keeps a curated cube's
    house roster intact while avoiding a hard-coded title or card-type list. Existing
    recipe entries are never duplicated, and card type is deliberately not inspected.

    ``cards`` can be supplied by callers that already loaded the metadata; otherwise
    ``cards_json_path`` is required when the directive is present.
    """
    path = Path(recipe_path)
    raw_lines = path.read_text(encoding='utf-8').splitlines()
    titles: list[str] = []
    include_big = False
    for raw in raw_lines:
        line = raw.strip()
        if not line:
            continue
        if line.startswith('#'):
            if line[1:].strip().casefold() == INCLUDE_BIG_DIRECTIVE:
                include_big = True
            continue
        titles.append(line)

    if not include_big:
        return titles

    if cards is None:
        if cards_json_path is None:
            raise ValueError(
                f'{path} uses {INCLUDE_BIG_DIRECTIVE}; provide cards_json_path or loaded cards.'
            )
        metadata_path = Path(cards_json_path)
        if not metadata_path.is_file():
            raise FileNotFoundError(f'Card metadata not found: {metadata_path}')
        cards = json.loads(metadata_path.read_text(encoding='utf-8'))
    if not isinstance(cards, list):
        raise ValueError('Card metadata must be a JSON array when expanding big cards.')

    first_by_title: dict[str, dict] = {}
    normalized_index: dict[str, list[dict]] = {}
    for record in cards:
        if not isinstance(record, dict):
            continue
        title = str(record.get('cardTitle') or '').strip()
        if not title:
            continue
        first_by_title.setdefault(title, record)
        normalized_index.setdefault(normalized_title(title), []).append(record)

    def resolve(title: str) -> dict | None:
        record = first_by_title.get(title)
        if record is not None:
            return record
        matches = normalized_index.get(normalized_title(title), [])
        return matches[0] if len(matches) == 1 else None

    active_houses: set[str] = set()
    for title in titles:
        record = resolve(title)
        if record is None or _truthy(record.get('token', False)):
            continue
        houses = _record_houses(record)
        # Multi-house cards are assignment options, not proof that every listed
        # house belongs to the recipe. Fixed-house cards define its active houses.
        if len(houses) == 1:
            active_houses.add(houses[0])

    if not active_houses:
        # A custom list containing only flexible cards has no fixed-house anchor;
        # in that case use its explicit house options as the scope.
        for title in titles:
            record = resolve(title)
            if record is not None and not _truthy(record.get('token', False)):
                active_houses.update(_record_houses(record))

    already_present = {normalized_title(title) for title in titles}
    additions: list[tuple[str, str, str]] = []
    for record in cards:
        if not isinstance(record, dict) or not is_gigantic_card(record):
            continue
        if _truthy(record.get('token', False)):
            continue
        title = str(record.get('cardTitle') or '').strip()
        if not title or normalized_title(title) in already_present:
            continue
        houses = _record_houses(record)
        if not active_houses or not active_houses.intersection(houses):
            continue
        # Do not silently add malformed metadata records with no house.
        if not houses:
            continue
        additions.append((houses[0].casefold(), title.casefold(), title))
        already_present.add(normalized_title(title))

    titles.extend(title for _house, _sort_title, title in sorted(additions))
    return titles
