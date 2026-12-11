"""Central paths and local .env configuration for CubeForge."""
from __future__ import annotations

import json
import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
ASSETS_DIR = PROJECT_ROOT / 'assets'
CARD_IMAGES_DIR = ASSETS_DIR / 'cards'
HOUSE_ICONS_DIR = ASSETS_DIR / 'houses'
ENHANCEMENT_ICONS_DIR = ASSETS_DIR / 'enhancements'

DATA_DIR = PROJECT_ROOT / 'data'
CARD_DATA_PATH = DATA_DIR / 'cards.json'
CUBE_DEFINITIONS_DIR = DATA_DIR / 'cubes'
CUBE_PRESETS_PATH = DATA_DIR / 'cube_presets.json'


def load_cube_presets(
    manifest_path: str | Path = CUBE_PRESETS_PATH,
    definitions_dir: str | Path = CUBE_DEFINITIONS_DIR,
) -> list[dict]:
    """Load the shared cube catalog, omitting entries without a matching recipe file.

    Each ``name`` is the filename stem under ``data/cubes`` and remains the CLI/Lab
    preset key. UI labels, output stems, ordering, and Lab visibility live alongside
    that name in the catalog instead of being repeated in each interface.
    """
    manifest = Path(manifest_path)
    cube_dir = Path(definitions_dir)
    raw = json.loads(manifest.read_text(encoding='utf-8'))
    if not isinstance(raw, list):
        raise ValueError(f'Cube preset catalog must be a JSON list: {manifest}')

    available: list[dict] = []
    seen_ids: set[int] = set()
    seen_names: set[str] = set()
    seen_labels: set[str] = set()
    for index, entry in enumerate(raw):
        if not isinstance(entry, dict):
            raise ValueError(f'Cube preset entry {index + 1} must be an object.')
        name = str(entry.get('name') or '').strip()
        display_name = str(entry.get('displayName') or '').strip()
        try:
            preset_id = int(entry.get('id'))
        except (TypeError, ValueError) as exc:
            raise ValueError(f'Cube preset entry {index + 1} needs an integer id.') from exc
        if not name or Path(name).name != name or name in {'.', '..'}:
            raise ValueError(f'Cube preset entry {index + 1} has an invalid recipe name: {name!r}.')
        if not display_name:
            raise ValueError(f'Cube preset {name!r} needs a displayName.')
        if preset_id in seen_ids or name in seen_names or display_name in seen_labels:
            raise ValueError(f'Cube preset ids, names, and display names must be unique: {name!r}.')
        seen_ids.add(preset_id)
        seen_names.add(name)
        seen_labels.add(display_name)

        if not (cube_dir / f'{name}.txt').is_file():
            continue
        normalized = dict(entry)
        normalized['id'] = preset_id
        normalized['name'] = name
        normalized['displayName'] = display_name
        normalized.setdefault('description', '')
        normalized.setdefault('outputStem', name)
        normalized.setdefault('includeInLab', True)
        normalized.setdefault('defaultInStudio', False)
        normalized.setdefault('defaultInLab', False)
        available.append(normalized)

    return sorted(available, key=lambda preset: preset['id'])


CUBE_PRESETS = load_cube_presets()
CUBE_LISTS = {
    preset['name']: CUBE_DEFINITIONS_DIR / f"{preset['name']}.txt"
    for preset in CUBE_PRESETS
}
PRESET_OUTPUT_STEMS = {
    preset['name']: preset['outputStem']
    for preset in CUBE_PRESETS
}
DEFAULT_STUDIO_PRESET = next(
    (preset['name'] for preset in CUBE_PRESETS if preset['defaultInStudio']),
    CUBE_PRESETS[0]['name'] if CUBE_PRESETS else None,
)
OUTPUT_DIR = PROJECT_ROOT / 'output'
GENERATED_CUBES_DIR = OUTPUT_DIR / 'cubes'
GENERATED_REPORTS_DIR = OUTPUT_DIR / 'reports'
GENERATED_DRAFTS_DIR = OUTPUT_DIR / 'drafts'
GENERATED_DECKS_DIR = OUTPUT_DIR / 'decks'
GENERATED_BOT_PICKS_DIR = OUTPUT_DIR / 'bot-picks'
LOG_DIR = Path(os.environ.get('CUBEFORGE_LOG_DIR', str(PROJECT_ROOT / 'logs'))).expanduser()
LOCAL_ENV_PATH = PROJECT_ROOT / '.env'

DEFAULT_CUBE_LIST = CUBE_LISTS.get(DEFAULT_STUDIO_PRESET or '')
DEFAULT_CUBE_OUTPUT = GENERATED_CUBES_DIR / (
    f"{PRESET_OUTPUT_STEMS[DEFAULT_STUDIO_PRESET]}-as-designed.md"
    if DEFAULT_STUDIO_PRESET in PRESET_OUTPUT_STEMS else 'cube-as-designed.md'
)


def load_local_env(path: str | Path = LOCAL_ENV_PATH) -> None:
    """Load KEY=VALUE entries from .env without overriding environment variables.

    This intentionally implements only the small dotenv subset CubeForge needs, so
    a third-party parser is not required. Use the process environment to override
    any value from the local file.
    """
    env_path = Path(path)
    if not env_path.is_file():
        return

    for raw_line in env_path.read_text(encoding='utf-8').splitlines():
        line = raw_line.strip()
        if not line or line.startswith('#'):
            continue
        if line.startswith('export '):
            line = line[7:].lstrip()
        if '=' not in line:
            continue
        key, value = line.split('=', 1)
        key = key.strip()
        value = value.strip()
        if not key or key in os.environ:
            continue
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ('"', "'"):
            value = value[1:-1]
        elif ' #' in value:
            value = value.split(' #', 1)[0].rstrip()
        os.environ[key] = value


def ensure_runtime_dirs() -> None:
    """Create user-writable output and log directories on demand."""
    for folder in (
        GENERATED_CUBES_DIR,
        GENERATED_REPORTS_DIR,
        GENERATED_DRAFTS_DIR,
        GENERATED_DECKS_DIR,
        GENERATED_BOT_PICKS_DIR,
        LOG_DIR,
    ):
        folder.mkdir(parents=True, exist_ok=True)
