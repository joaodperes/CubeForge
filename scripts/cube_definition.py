"""Helpers for reading human-editable cube recipes and metadata-driven inclusions."""
from __future__ import annotations

import json
from pathlib import Path
import re
from typing import Any

from .mechanics import ENHANCEMENT_KEYS, is_gigantic_card, normalized_title

INCLUDE_BIG_DIRECTIVE = "@include-big"
MANUAL_ENHANCEMENTS_DIRECTIVE = "@manual-enhancements"
GIGANTIC_SUPPORT_POOL_DIRECTIVE = "@gigantic-support-pool"
MANUAL_GIGANTIC_SUPPORTS_DIRECTIVE = "@manual-gigantic-supports"
ENHANCEMENT_KEY_SET = frozenset(ENHANCEMENT_KEYS)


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


def _parse_recipe_annotations(
    spec: str,
    line_number: int,
) -> tuple[dict[str, int] | None, str | None]:
    """Parse enhancement pips and an optional per-copy Gigantic support title."""
    enhancements: dict[str, int] = {}
    gigantic_support: str | None = None
    parts = [part.strip() for part in re.split(r'[;,]', spec) if part.strip()]
    if not parts:
        raise ValueError(f'Cube list line {line_number}: an annotation cannot be empty.')
    for part in parts:
        if '=' not in part:
            raise ValueError(
                f'Cube list line {line_number}: expected Enhancement=Count or '
                f'GiganticSupport=Title, got {part!r}.'
            )
        raw_key, raw_value = (piece.strip() for piece in part.split('=', 1))
        if raw_key.casefold() == 'giganticsupport':
            if not raw_value:
                raise ValueError(f'Cube list line {line_number}: GiganticSupport needs a card title.')
            if gigantic_support is not None:
                raise ValueError(f'Cube list line {line_number}: GiganticSupport is listed more than once.')
            gigantic_support = raw_value
            continue

        key = raw_key if raw_key.startswith('Enh.') else f'Enh.{raw_key}'
        if key not in ENHANCEMENT_KEY_SET:
            allowed = ', '.join(ENHANCEMENT_KEYS)
            raise ValueError(
                f'Cube list line {line_number}: unknown annotation {raw_key!r}. '
                f'Use one of: {allowed}, or GiganticSupport=Title.'
            )
        if key in enhancements:
            raise ValueError(f'Cube list line {line_number}: {key} is listed more than once.')
        if not raw_value.isdecimal():
            raise ValueError(
                f'Cube list line {line_number}: enhancement counts must be non-negative whole numbers.'
            )
        enhancements[key] = int(raw_value)
    return (enhancements or None), gigantic_support


def read_cube_definition(
    recipe_path: str | Path,
    cards_json_path: str | Path | None = None,
    *,
    cards: list[dict] | None = None,
) -> dict:
    """Read a cube recipe, including manual enhancements and cube-local support choices.

    Per-copy annotations use ``Card Name | Enh.Draw=1; GiganticSupport=Support Name``.
    Declare eligible companions with one ``# @gigantic-support-pool: Title`` line per
    support card. ``# @manual-gigantic-supports`` makes the per-copy choices the preset;
    draft UIs may instead reroll from the declared pool. Support candidates are metadata,
    not standalone draft picks.
    """
    path = Path(recipe_path)
    entries: list[dict] = []
    include_big = False
    manual_enhancements = False
    manual_gigantic_supports = False
    gigantic_support_pool: list[str] = []
    support_keys: set[str] = set()

    for line_number, raw in enumerate(path.read_text(encoding='utf-8').splitlines(), start=1):
        line = raw.strip()
        if not line:
            continue
        if line.startswith('#'):
            raw_directive = line[1:].strip()
            directive = raw_directive.casefold()
            if directive == INCLUDE_BIG_DIRECTIVE:
                include_big = True
            elif directive in {MANUAL_ENHANCEMENTS_DIRECTIVE, '@manual-assignments'}:
                manual_enhancements = True
            elif directive == MANUAL_GIGANTIC_SUPPORTS_DIRECTIVE:
                manual_gigantic_supports = True
            elif directive.startswith(GIGANTIC_SUPPORT_POOL_DIRECTIVE + ':'):
                support_title = raw_directive.split(':', 1)[1].strip()
                if not support_title:
                    raise ValueError(
                        f'Cube list line {line_number}: {GIGANTIC_SUPPORT_POOL_DIRECTIVE} needs a title.'
                    )
                support_key = normalized_title(support_title)
                if support_key in support_keys:
                    raise ValueError(
                        f'Cube list line {line_number}: Gigantic support {support_title!r} is listed more than once.'
                    )
                support_keys.add(support_key)
                gigantic_support_pool.append(support_title)
            continue

        if '|' in line:
            title, spec = (piece.strip() for piece in line.split('|', 1))
            if not title:
                raise ValueError(f'Cube list line {line_number}: card title is missing before "|".')
            enhancements, gigantic_support = _parse_recipe_annotations(spec, line_number)
            if enhancements is not None:
                manual_enhancements = True
            if gigantic_support is not None:
                manual_gigantic_supports = True
        else:
            title = line
            enhancements = None
            gigantic_support = None
        entries.append({
            'title': title,
            'enhancements': enhancements,
            'gigantic_support': gigantic_support,
            'line': line_number,
        })

    if manual_gigantic_supports and not gigantic_support_pool:
        raise ValueError(
            f'{path} has manual Gigantic support assignments but no declared support pool. '
            f'Add one or more "# {GIGANTIC_SUPPORT_POOL_DIRECTIVE}: Card Name" lines.'
        )

    if include_big:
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
        entries.extend(_expand_big_entries(entries, cards))

    return {
        'entries': entries,
        'manual_enhancements': manual_enhancements,
        'manual_gigantic_supports': manual_gigantic_supports,
        'gigantic_support_pool': gigantic_support_pool,
        'includes_big': include_big,
    }


def _expand_big_entries(entries: list[dict], cards: list[dict]) -> list[dict]:
    """Find eligible metadata-marked Gigantics for an ``@include-big`` recipe."""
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

    titles = [entry['title'] for entry in entries]
    active_houses: set[str] = set()
    for title in titles:
        record = resolve(title)
        if record is None or _truthy(record.get('token', False)):
            continue
        houses = _record_houses(record)
        # Fixed-house cards define the pool. Flexible-house options alone do not
        # silently introduce new houses into a curated preset.
        if len(houses) == 1:
            active_houses.add(houses[0])

    if not active_houses:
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
        if not houses or (active_houses and not active_houses.intersection(houses)):
            continue
        additions.append((houses[0].casefold(), title.casefold(), title))
        already_present.add(normalized_title(title))

    return [
        {
            'title': title,
            'enhancements': None,
            'gigantic_support': None,
            'line': None,
        }
        for _house, _sort_title, title in sorted(additions)
    ]


def read_cube_titles(
    recipe_path: str | Path,
    cards_json_path: str | Path | None = None,
    *,
    cards: list[dict] | None = None,
) -> list[str]:
    """Read recipe titles and expand ``# @include-big`` from ``big: true`` metadata."""
    definition = read_cube_definition(recipe_path, cards_json_path, cards=cards)
    return [entry['title'] for entry in definition['entries']]
