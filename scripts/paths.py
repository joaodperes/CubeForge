"""Central paths and local .env configuration for CubeForge."""
from __future__ import annotations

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
CUBE_LISTS = {
    'full': CUBE_DEFINITIONS_DIR / 'classic-7-house.txt',
    'expanded': CUBE_DEFINITIONS_DIR / 'expanded-10-house.txt',
    'old-school': CUBE_DEFINITIONS_DIR / 'old-school.txt',
    'aember-skies': CUBE_DEFINITIONS_DIR / 'aember-skies.txt',
    'enhancement-test': CUBE_DEFINITIONS_DIR / 'enhancement-test.txt',
}
PRESET_OUTPUT_STEMS = {
    'full': 'classic-7-house',
    'expanded': 'expanded-10-house',
    'old-school': 'old-school',
    'aember-skies': 'aember-skies',
    'enhancement-test': 'enhancement-test',
}

OUTPUT_DIR = PROJECT_ROOT / 'output'
GENERATED_CUBES_DIR = OUTPUT_DIR / 'cubes'
GENERATED_REPORTS_DIR = OUTPUT_DIR / 'reports'
GENERATED_DRAFTS_DIR = OUTPUT_DIR / 'drafts'
GENERATED_DECKS_DIR = OUTPUT_DIR / 'decks'
GENERATED_BOT_PICKS_DIR = OUTPUT_DIR / 'bot-picks'
LOG_DIR = Path(os.environ.get('CUBEFORGE_LOG_DIR', str(PROJECT_ROOT / 'logs'))).expanduser()
LOCAL_ENV_PATH = PROJECT_ROOT / '.env'

DEFAULT_CUBE_OUTPUT = GENERATED_CUBES_DIR / 'classic-7-house-enhanced.md'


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
