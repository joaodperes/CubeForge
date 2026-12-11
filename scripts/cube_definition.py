"""Helpers for reading human-editable cube recipes and metadata-driven inclusions."""
from __future__ import annotations

import json
from math import isfinite
from pathlib import Path
import re
from typing import Any

from .mechanics import ENHANCEMENT_KEYS, is_gigantic_card, normalized_title

INCLUDE_BIG_DIRECTIVE = "@include-big"
MANUAL_ENHANCEMENTS_DIRECTIVE = "@manual-enhancements"
MANUAL_ASSIGNMENTS_DIRECTIVE = "@manual-assignments"
GIGANTIC_SUPPORT_POOL_DIRECTIVE = "@gigantic-support-pool"
MANUAL_GIGANTIC_SUPPORTS_DIRECTIVE = "@manual-gigantic-supports"
HOUSE_ENHANCEMENT_RATE_DIRECTIVE = "@house-enhancement-rate"
HOUSE_ENHANCEMENT_RATE_DEFAULT = 0.05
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
) -> tuple[dict[str, int] | None, str | None, str | None, str | None]:
    """Parse pips, a House pip, an assigned house, and a Gigantic support title.

    Example::

        Flexible Card | House=Logos; Enh.Draw=1; Enh.House=Dis
        Gigantic Card | GiganticSupport=Support Card
    """
    enhancements: dict[str, int] = {}
    house_enhancement: str | None = None
    assigned_house: str | None = None
    gigantic_support: str | None = None
    parts = [part.strip() for part in re.split(r'[;,]', spec) if part.strip()]
    if not parts:
        raise ValueError(f'Cube list line {line_number}: an annotation cannot be empty.')

    for part in parts:
        if '=' not in part:
            raise ValueError(
                f'Cube list line {line_number}: expected Enhancement=Count, Enh.House=House, '
                f'House=House, or GiganticSupport=Title, got {part!r}.'
            )
        raw_key, raw_value = (piece.strip() for piece in part.split('=', 1))
        normalized_key = raw_key.casefold().replace('_', '').replace('-', '')

        if normalized_key in {'giganticsupport'}:
            if not raw_value:
                raise ValueError(f'Cube list line {line_number}: GiganticSupport needs a card title.')
            if gigantic_support is not None:
                raise ValueError(f'Cube list line {line_number}: GiganticSupport is listed more than once.')
            gigantic_support = raw_value
            continue

        if normalized_key in {'house', 'assignhouse'}:
            if not raw_value:
                raise ValueError(f'Cube list line {line_number}: House needs an assigned house name.')
            if assigned_house is not None:
                raise ValueError(f'Cube list line {line_number}: House is listed more than once.')
            assigned_house = raw_value
            continue

        if normalized_key in {'enh.house', 'houseenhancement'}:
            if not raw_value:
                raise ValueError(f'Cube list line {line_number}: Enh.House needs a target house name.')
            if house_enhancement is not None:
                raise ValueError(f'Cube list line {line_number}: Enh.House is listed more than once.')
            house_enhancement = raw_value
            continue

        key = raw_key if raw_key.startswith('Enh.') else f'Enh.{raw_key}'
        if key not in ENHANCEMENT_KEY_SET:
            allowed = ', '.join(ENHANCEMENT_KEYS)
            raise ValueError(
                f'Cube list line {line_number}: unknown annotation {raw_key!r}. '
                f'Use one of: {allowed}, Enh.House=House, House=House, or GiganticSupport=Title.'
            )
        if key in enhancements:
            raise ValueError(f'Cube list line {line_number}: {key} is listed more than once.')
        if not raw_value.isdecimal():
            raise ValueError(
                f'Cube list line {line_number}: enhancement counts must be non-negative whole numbers.'
            )
        enhancements[key] = int(raw_value)

    return enhancements or None, house_enhancement, assigned_house, gigantic_support


def read_cube_definition(
    recipe_path: str | Path,
    cards_json_path: str | Path | None = None,
    *,
    cards: list[dict] | None = None,
) -> dict:
    """Read a cube recipe, including as-designed assignments and cube-local choices.

    Per-copy annotations support ``House=Logos``, ``Enh.Draw=1``,
    ``Enh.House=Dis``, and ``GiganticSupport=Support Name`` in any order. Declare
    eligible Gigantic companions with one ``# @gigantic-support-pool: Title`` line
    per support card. ``# @manual-gigantic-supports`` requires a support annotation
    for every Gigantic copy when the cube is generated as designed. The randomized
    House-enhancement rate defaults to five percent and can be changed with
    ``# @house-enhancement-rate: 0.05`` (or disabled with ``0``).
    """
    path = Path(recipe_path)
    entries: list[dict] = []
    include_big = False
    manual_assignments = False
    manual_enhancements = False
    manual_house_assignments = False
    manual_house_enhancements = False
    manual_gigantic_supports = False
    require_manual_gigantic_supports = False
    gigantic_support_pool: list[str] = []
    support_keys: set[str] = set()
    house_enhancement_rate = HOUSE_ENHANCEMENT_RATE_DEFAULT

    for line_number, raw in enumerate(path.read_text(encoding='utf-8').splitlines(), start=1):
        line = raw.strip()
        if not line:
            continue
        if line.startswith('#'):
            raw_directive = line[1:].strip()
            directive = raw_directive.casefold()
            if directive == INCLUDE_BIG_DIRECTIVE:
                include_big = True
            elif directive in {MANUAL_ENHANCEMENTS_DIRECTIVE, MANUAL_ASSIGNMENTS_DIRECTIVE}:
                # Keep the historical alias while exposing the unified assignment flag.
                manual_assignments = True
                manual_enhancements = True
            elif directive == MANUAL_GIGANTIC_SUPPORTS_DIRECTIVE:
                manual_gigantic_supports = True
                require_manual_gigantic_supports = True
                manual_assignments = True
            elif directive.startswith(HOUSE_ENHANCEMENT_RATE_DIRECTIVE + ':'):
                raw_rate = raw_directive.split(':', 1)[1].strip()
                try:
                    house_enhancement_rate = float(raw_rate.replace(',', '.'))
                except ValueError as exc:
                    raise ValueError(
                        f'Cube list line {line_number}: house-enhancement rate must be a non-negative number.'
                    ) from exc
                if not isfinite(house_enhancement_rate) or house_enhancement_rate < 0:
                    raise ValueError(
                        f'Cube list line {line_number}: house-enhancement rate must be finite and non-negative.'
                    )
                if house_enhancement_rate >= 1 and not house_enhancement_rate.is_integer():
                    raise ValueError(
                        f'Cube list line {line_number}: house-enhancement counts of one or greater must be whole numbers.'
                    )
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
            enhancements, house_enhancement, assigned_house, gigantic_support = (
                _parse_recipe_annotations(spec, line_number)
            )
            if enhancements is not None:
                manual_enhancements = True
                manual_assignments = True
            if house_enhancement is not None:
                manual_house_enhancements = True
                manual_assignments = True
            if assigned_house is not None:
                manual_house_assignments = True
                manual_assignments = True
            if gigantic_support is not None:
                manual_gigantic_supports = True
                manual_assignments = True
        else:
            title = line
            enhancements = None
            house_enhancement = None
            assigned_house = None
            gigantic_support = None
        entries.append({
            'title': title,
            'enhancements': enhancements,
            'house_enhancement': house_enhancement,
            'house': assigned_house,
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
        'manual_assignments': manual_assignments,
        'manual_enhancements': manual_enhancements,
        'manual_house_assignments': manual_house_assignments,
        'manual_house_enhancements': manual_house_enhancements,
        'manual_gigantic_supports': manual_gigantic_supports,
        'require_manual_gigantic_supports': require_manual_gigantic_supports,
        'as_designed_available': manual_assignments,
        'gigantic_support_pool': gigantic_support_pool,
        'house_enhancement_rate': house_enhancement_rate,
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
            'house_enhancement': None,
            'house': None,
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
