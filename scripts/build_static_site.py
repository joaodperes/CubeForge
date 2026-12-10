"""Build the browser-only CubeForge draft/deckbuilder for static hosting.

The canonical cube lists and bundled metadata remain under data/. This script turns
those inputs into compact, deterministic JSON bundles and copies just the images used
by the shipped web presets into the output site directory.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import sys
import tempfile
from urllib.parse import quote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.cube_generator import ENH_KEYS, generate_cube
from scripts.paths import (
    CARD_DATA_PATH,
    CARD_IMAGES_DIR,
    CUBE_LISTS,
    ENHANCEMENT_ICONS_DIR,
    HOUSE_ICONS_DIR,
)


PRESETS = ('full', 'expanded', 'old-school', 'aember-skies')


def _safe_image_url(value: str) -> str:
    """Retain only HTTPS fallback art URLs from the bundled metadata."""
    if not value:
        return ''
    parsed = urlsplit(value)
    return value if parsed.scheme == 'https' and parsed.netloc else ''


def _bundle_card(pool_row: dict, site_root: Path, copied_images: set[str]) -> dict:
    relative_image = ''
    source_image = CARD_IMAGES_DIR / pool_row['img_path']
    if source_image.is_file():
        relative_path = Path(pool_row['img_path'])
        destination = site_root / 'assets' / 'cards' / relative_path
        destination.parent.mkdir(parents=True, exist_ok=True)
        if relative_path.as_posix() not in copied_images:
            shutil.copy2(source_image, destination)
            copied_images.add(relative_path.as_posix())
        relative_image = 'assets/cards/' + '/'.join(quote(part) for part in relative_path.parts)

    enhancements = {
        label: int(pool_row['enh_counts'].get(key, 0) or 0)
        for key, label in ENH_KEYS
    }
    return {
        'copyId': pool_row['copy_id'],
        'title': pool_row['title'],
        'house': pool_row['house'],
        'houseOptions': list(pool_row.get('house_options') or []),
        'isGeneric': bool(pool_row.get('is_generic', False)),
        'isMaverick': bool(pool_row.get('is_maverick', False)),
        'cardType': pool_row['card_type'],
        'image': relative_image,
        'imageUrl': '' if relative_image else _safe_image_url(pool_row.get('img_url', '')),
        'isToken': pool_row['is_token'] == 'Yes',
        'isGigantic': pool_row['is_gigantic'] == 'Yes',
        'rarity': pool_row['rarity'],
        'linkedCards': list(pool_row['linked_cards']),
        'amber': int(pool_row['amber'] or 0),
        'enhancements': enhancements,
        'stats': {
            'amberControl': pool_row['amber_control'],
            'expectedAmber': pool_row['expected_amber'],
            'artifactControl': pool_row['artifact_control'],
            'creatureControl': pool_row['creature_control'],
            'efficiency': pool_row['efficiency'],
            'recursion': pool_row['recursion'],
        },
    }


def build_site(output_dir: str | Path) -> Path:
    """Create a ready-to-publish static site and return its directory."""
    site_root = Path(output_dir).expanduser().resolve()
    if site_root == ROOT or ROOT not in site_root.parents:
        raise ValueError(f'Output must be a child directory of the repository, not {site_root}')
    if site_root.exists():
        shutil.rmtree(site_root)
    site_root.mkdir(parents=True)

    web_root = ROOT / 'web'
    for filename in ('index.html', 'app.js', 'styles.css'):
        shutil.copy2(web_root / filename, site_root / filename)

    for name, source in (
        ('houses', HOUSE_ICONS_DIR),
        ('enhancements', ENHANCEMENT_ICONS_DIR),
    ):
        destination = site_root / 'assets' / name
        if source.is_dir():
            shutil.copytree(source, destination)

    data_root = site_root / 'data'
    data_root.mkdir(parents=True, exist_ok=True)
    copied_images: set[str] = set()

    for preset in PRESETS:
        with tempfile.TemporaryDirectory(prefix='cubeforge-static-') as temp_dir:
            temp_root = Path(temp_dir)
            diagnostics = generate_cube(
                cards_txt=CUBE_LISTS[preset],
                cards_json=CARD_DATA_PATH,
                output_md=temp_root / f'{preset}.md',
                log_file=temp_root / f'{preset}.log',
                cards_dir=CARD_IMAGES_DIR,
                stats_csv=None,
                enable_enhancements=True,
                seed=42,
                skip_images=True,
            )
        records = [
            _bundle_card(row, site_root, copied_images)
            for row in diagnostics['pool']
        ]
        (data_root / f'{preset}.json').write_text(
            json.dumps(
                {
                    'preset': preset,
                    'seed': 42,
                    'enhancementInventory': {
                        label: int(diagnostics['enh_totals'].get(key, 0))
                        for key, label in ENH_KEYS
                    },
                    'cards': records,
                },
                ensure_ascii=False,
                separators=(',', ':'),
            ),
            encoding='utf-8',
        )
        if diagnostics['missing_titles']:
            raise RuntimeError(
                f'{preset} static bundle has unknown cards: {diagnostics["missing_titles"][:10]}'
            )

    print(f'Built static CubeForge site: {site_root}')
    print(f'Bundled {len(copied_images)} local card images; no user draft output is created.')
    return site_root


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        '--output',
        type=Path,
        default=ROOT / 'output' / 'site',
        help='destination directory (must be inside the repository; replaced on rebuild)',
    )
    args = parser.parse_args()
    build_site(args.output)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
