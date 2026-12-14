"""Draft ruleset catalog: pack sizes, pack quantities, seat caps, and token filler.

A ruleset is a stored, contributor-editable draft format. Each entry defaults the
four draft-shape values used by every interface:

- ``numPacks`` — packs (rounds) dealt to each player.
- ``packSize`` — cards in each pack.
- ``maxPlayers`` — seat cap; empty/``null`` means the cap is dictated by cube size.
- ``fillPodWithTokens`` — whether exported decks are filled to 36 cards with the
  selected houses' filler tokens.

The catalog lives in ``data/rulesets.json``. UI labels, ordering, and the
Studio/Lab defaults live alongside the ruleset name, mirroring the cube preset
catalog in ``paths.load_cube_presets``.
"""
from __future__ import annotations

import json
from pathlib import Path

from .paths import DATA_DIR

RULESETS_PATH = DATA_DIR / 'rulesets.json'


def _empty_to_none(value):
    """Treat ``null``, ``''``, and whitespace as 'dictated by cube size'."""
    if value is None:
        return None
    if isinstance(value, str) and not value.strip():
        return None
    return value


def _require_int(entry_label: str, field: str, value, minimum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or int(value) != value:
        raise ValueError(f'Ruleset {entry_label}: {field} must be a whole number, got {value!r}.')
    value = int(value)
    if value < minimum:
        raise ValueError(f'Ruleset {entry_label}: {field} must be at least {minimum}, got {value}.')
    return value


def load_rulesets(
    manifest_path: str | Path = RULESETS_PATH,
) -> list[dict]:
    """Load and validate the draft ruleset catalog.

    Each ``name`` is the stable key used by the CLI (``--ruleset``), Studio, and
    Lab. ``maxPlayers`` may be ``null``/``''`` so the seat cap follows the cube
    size instead of a fixed number.
    """
    manifest = Path(manifest_path)
    raw = json.loads(manifest.read_text(encoding='utf-8'))
    if not isinstance(raw, list):
        raise ValueError(f'Draft ruleset catalog must be a JSON list: {manifest}')

    available: list[dict] = []
    seen_ids: set[int] = set()
    seen_names: set[str] = set()
    seen_labels: set[str] = set()
    for index, entry in enumerate(raw):
        if not isinstance(entry, dict):
            raise ValueError(f'Draft ruleset entry {index + 1} must be an object.')
        name = str(entry.get('name') or '').strip()
        display_name = str(entry.get('displayName') or '').strip()
        label = display_name or name or f'entry {index + 1}'
        try:
            ruleset_id = int(entry.get('id'))
        except (TypeError, ValueError) as exc:
            raise ValueError(f'Draft ruleset entry {index + 1} needs an integer id.') from exc
        if not name or Path(name).name != name or name in {'.', '..'}:
            raise ValueError(f'Draft ruleset entry {index + 1} has an invalid name: {name!r}.')
        if not display_name:
            raise ValueError(f'Draft ruleset {name!r} needs a displayName.')
        if ruleset_id in seen_ids or name in seen_names or display_name in seen_labels:
            raise ValueError(f'Draft ruleset ids, names, and display names must be unique: {name!r}.')
        if 'numPacks' not in entry or 'packSize' not in entry:
            raise ValueError(f'Draft ruleset {name!r} needs numPacks and packSize.')
        seen_ids.add(ruleset_id)
        seen_names.add(name)
        seen_labels.add(display_name)

        max_players_raw = _empty_to_none(entry.get('maxPlayers'))
        if max_players_raw is None:
            max_players = None
        else:
            max_players = _require_int(label, 'maxPlayers', max_players_raw, minimum=2)

        fill_raw = entry.get('fillPodWithTokens', True)
        if not isinstance(fill_raw, bool):
            raise ValueError(f'Draft ruleset {label}: fillPodWithTokens must be true or false.')

        normalized = dict(entry)
        normalized['id'] = ruleset_id
        normalized['name'] = name
        normalized['displayName'] = display_name
        normalized.setdefault('description', '')
        normalized['numPacks'] = _require_int(label, 'numPacks', entry['numPacks'], minimum=1)
        normalized['packSize'] = _require_int(label, 'packSize', entry['packSize'], minimum=1)
        normalized['maxPlayers'] = max_players
        normalized['fillPodWithTokens'] = fill_raw
        normalized.setdefault('defaultInStudio', False)
        normalized.setdefault('defaultInLab', False)
        available.append(normalized)

    if not available:
        raise ValueError(f'Draft ruleset catalog is empty: {manifest}')
    return available


RULESETS = load_rulesets()
RULESET_BY_NAME = {ruleset['name']: ruleset for ruleset in RULESETS}
DEFAULT_RULESET_NAME = next(
    (ruleset['name'] for ruleset in RULESETS if ruleset['defaultInLab'] or ruleset['defaultInStudio']),
    RULESETS[0]['name'],
)


def resolve_ruleset(ruleset: str | dict | None = None) -> dict:
    """Return a normalized ruleset dict for a name, a dict, or ``None`` (default)."""
    if ruleset is None:
        ruleset = DEFAULT_RULESET_NAME
    if isinstance(ruleset, dict):
        name = str(ruleset.get('name') or '').strip() or 'custom'
        label = str(ruleset.get('displayName') or name)
        pack_size = _require_int(label, 'packSize', ruleset.get('packSize'), minimum=1)
        num_packs = _require_int(label, 'numPacks', ruleset.get('numPacks'), minimum=1)
        max_players_raw = _empty_to_none(ruleset.get('maxPlayers'))
        max_players = (
            None if max_players_raw is None
            else _require_int(label, 'maxPlayers', max_players_raw, minimum=2)
        )
        fill_raw = ruleset.get('fillPodWithTokens', True)
        if not isinstance(fill_raw, bool):
            raise ValueError(f'Draft ruleset {label}: fillPodWithTokens must be true or false.')
        return {
            'id': int(ruleset.get('id') or 0),
            'name': name,
            'displayName': label,
            'description': str(ruleset.get('description') or ''),
            'numPacks': num_packs,
            'packSize': pack_size,
            'maxPlayers': max_players,
            'fillPodWithTokens': fill_raw,
            'defaultInStudio': bool(ruleset.get('defaultInStudio', False)),
            'defaultInLab': bool(ruleset.get('defaultInLab', False)),
        }
    key = str(ruleset).strip()
    if key not in RULESET_BY_NAME:
        available = ', '.join(RULESET_BY_NAME)
        raise ValueError(f'Unknown ruleset: {key}. Available rulesets: {available}.')
    return dict(RULESET_BY_NAME[key])


def picks_per_player(ruleset: str | dict | None = None) -> int:
    """Total picks each seat receives under a ruleset (packs × pack size)."""
    resolved = resolve_ruleset(ruleset)
    return resolved['numPacks'] * resolved['packSize']


def effective_max_players(
    ruleset: str | dict | None,
    pool_size: int,
    pack_size: int | None = None,
    num_packs: int | None = None,
) -> int:
    """Seat cap for a draftable pool: cube size, tightened by the ruleset cap.

    With an empty/``null`` ``maxPlayers`` the cap is dictated purely by the cube
    size (``pool ÷ picks-per-player``); a stored cap can only lower it further.
    ``pack_size``/``num_packs`` override the ruleset's shape for one run, matching
    the CLI's ``--pack-size``/``--num-packs`` overrides.
    """
    resolved = resolve_ruleset(ruleset)
    size = resolved['packSize'] if pack_size is None else int(pack_size)
    packs = resolved['numPacks'] if num_packs is None else int(num_packs)
    cube_max = int(pool_size) // (size * packs)
    cap = resolved['maxPlayers']
    return cube_max if cap is None else min(cube_max, cap)
