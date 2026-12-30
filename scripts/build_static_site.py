"""Build the browser-only CubeForge draft/deckbuilder for static hosting.

The canonical cube lists and bundled metadata remain under data/. This script turns
those inputs into compact, deterministic JSON bundles and copies just the images used
by the shipped web presets into the output site directory.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
import shutil
import sys
import tempfile
from urllib.parse import quote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.cube_generator import ENH_KEYS, generate_cube
from scripts.mechanics import (
    DEFAULT_LINKED_CARDS,
    HOUSE_ICON_FILENAMES,
    TOKEN_NAMES,
    canonical_text,
    card_image_url_for_house,
    house_display_name,
    is_house_scoped_image_url,
    normalized_title,
    requires_house_icon_overlay,
    resolve_card_image_path,
)
from scripts.paths import (
    CARD_DATA_PATH,
    CARD_IMAGES_DIR,
    CUBE_LISTS,
    CUBE_PRESETS,
    ENHANCEMENT_ICONS_DIR,
    HOUSE_ICONS_DIR,
)
from scripts.rulesets import load_rulesets


# The catalog is the only preset list; paths.py has already removed entries whose
# matching data/cubes/<name>.txt recipe is missing.
PRESETS = tuple(
    preset['name'] for preset in CUBE_PRESETS if preset.get('includeInLab', True)
)


def _safe_image_url(value: str) -> str:
    """Retain only HTTPS fallback art URLs from the bundled metadata."""
    if not value:
        return ''
    parsed = urlsplit(value)
    return value if parsed.scheme == 'https' and parsed.netloc else ''


def _meta_list(card: dict, key: str) -> list:
    """Read a list field from a cards.json record (dotted, flat, or nested)."""
    for source in (
        card.get(f'extraCardInfo.{key}'),
        card.get(key),
        (card.get('extraCardInfo') or {}).get(key),
    ):
        if isinstance(source, list):
            return source
    return []


def _meta_synergies(card: dict) -> tuple[list[str], list[dict]]:
    """Compact traits + synergy rules for browser-side bot drafting."""
    traits = []
    for item in _meta_list(card, 'traits'):
        name = item.get('trait') if isinstance(item, dict) else item
        if name:
            traits.append(str(name))
    synergies = []
    for item in _meta_list(card, 'synergies'):
        if not isinstance(item, dict) or not item.get('trait'):
            continue
        try:
            rating = float(item.get('rating') or 0.0)
        except (TypeError, ValueError):
            rating = 0.0
        synergies.append({
            'trait': str(item['trait']),
            'house': str(item.get('house') or 'anyHouse'),
            'rating': rating,
        })
    return traits, synergies


def _meta_stats(card: dict) -> dict:
    """AERC-style stats for a non-draftable companion card."""
    stats = {}
    for key in ('amberControl', 'expectedAmber', 'artifactControl', 'creatureControl', 'efficiency', 'recursion'):
        value = None
        for source in (card.get(key), (card.get('extraCardInfo') or {}).get(key), card.get(f'extraCardInfo.{key}')):
            if source not in (None, ''):
                value = source
                break
        try:
            stats[key] = float(value) if value not in (None, '') else 0.0
        except (TypeError, ValueError):
            stats[key] = 0.0
    return stats


def _bundle_card(
    pool_row: dict,
    site_root: Path,
    copied_images: set[str],
    card_meta: dict | None = None,
) -> dict:
    def bundle_image(image_path: str) -> str:
        if not image_path:
            return ''
        relative_path = Path(image_path)
        source_image = CARD_IMAGES_DIR / relative_path
        if not source_image.is_file():
            return ''
        destination = site_root / 'assets' / 'cards' / relative_path
        destination.parent.mkdir(parents=True, exist_ok=True)
        if relative_path.as_posix() not in copied_images:
            shutil.copy2(source_image, destination)
            copied_images.add(relative_path.as_posix())
        return 'assets/cards/' + '/'.join(quote(part) for part in relative_path.parts)

    relative_image = bundle_image(pool_row.get('img_path', ''))
    image_variants = {}
    for house, variant in (pool_row.get('image_variants') or {}).items():
        variant_image = bundle_image(variant.get('img_path', ''))
        image_variants[house] = {
            'image': variant_image,
            'imageUrl': '' if variant_image else _safe_image_url(variant.get('img_url', '')),
            'imageHouse': variant.get('image_house') or house,
        }

    enhancements = {
        label: int(pool_row['enh_counts'].get(key, 0) or 0)
        for key, label in ENH_KEYS
    }
    traits, synergies = _meta_synergies(card_meta or {})
    return {
        'copyId': pool_row['copy_id'],
        'copyIndex': int(pool_row.get('copy_index', 1)),
        'title': canonical_text(pool_row['title']),
        'house': pool_row['house'],
        'imageHouse': pool_row.get('image_house') or pool_row['house'],
        'houseOptions': list(pool_row.get('house_options') or []),
        'assignmentHouses': list(pool_row.get('assignment_houses') or pool_row.get('house_options') or []),
        'imageVariants': image_variants,
        'isGeneric': bool(pool_row.get('is_generic', False)),
        'isMaverick': bool(pool_row.get('is_maverick', False)),
        'alwaysShowHouseBadge': bool(pool_row.get('always_show_house_badge', False)),
        'cardType': pool_row['card_type'],
        'image': relative_image,
        'imageUrl': '' if relative_image else _safe_image_url(pool_row.get('img_url', '')),
        'isToken': pool_row['is_token'] == 'Yes',
        'isGigantic': pool_row['is_gigantic'] == 'Yes',
        'rarity': pool_row['rarity'],
        'linkedCards': [canonical_text(title) for title in pool_row['linked_cards']],
        'amber': int(pool_row['amber'] or 0),
        'enhancements': enhancements,
        'houseEnhancement': canonical_text(pool_row.get('enh_house') or ''),
        'stats': {
            'amberControl': pool_row['amber_control'],
            'expectedAmber': pool_row['expected_amber'],
            'artifactControl': pool_row['artifact_control'],
            'creatureControl': pool_row['creature_control'],
            'efficiency': pool_row['efficiency'],
            'recursion': pool_row['recursion'],
        },
        'traits': traits,
        'synergies': synergies,
    }


def _bundle_linked_card(
    title: str,
    cards_by_title: dict[str, dict],
    site_root: Path,
    copied_images: set[str],
) -> dict:
    """Copy local art and preview metadata for a linked, non-draftable card."""
    card = cards_by_title.get(normalized_title(title), {})
    raw_houses = card.get('houses') or card.get('house') or []
    if isinstance(raw_houses, str):
        raw_houses = [raw_houses]
    houses = list(dict.fromkeys(
        str(house).strip() for house in raw_houses if str(house).strip()
    )) if isinstance(raw_houses, (list, tuple)) else []
    image_house = houses[0] if houses else ''
    image_path = ''
    source_url = str(
        card.get('cardTitleUrl') or card.get('imageUrl') or card.get('image_url') or ''
    )
    image_url = card_image_url_for_house(source_url, image_house)
    if card:
        source_image = resolve_card_image_path(
            CARD_IMAGES_DIR,
            image_house,
            title,
            candidate_houses=houses,
            allow_candidate_houses=(
                not is_house_scoped_image_url(source_url)
                or requires_house_icon_overlay(card)
            ),
        )
        if source_image is not None:
            try:
                relative_path = source_image.relative_to(CARD_IMAGES_DIR)
                destination = site_root / 'assets' / 'cards' / relative_path
                destination.parent.mkdir(parents=True, exist_ok=True)
                if relative_path.as_posix() not in copied_images:
                    shutil.copy2(source_image, destination)
                    copied_images.add(relative_path.as_posix())
                image_path = 'assets/cards/' + '/'.join(quote(part) for part in relative_path.parts)
                image_house = relative_path.parts[0] if relative_path.parts else image_house
            except ValueError:
                pass
    return {
        'title': canonical_text(card.get('cardTitle') or title),
        'house': image_house,
        'imageHouse': image_house,
        'houseOptions': houses,
        'cardType': str(card.get('cardType') or ''),
        'image': image_path,
        'imageUrl': _safe_image_url(image_url),
        'amber': int(card.get('amber') or 0),
        'isGigantic': False,
        'alwaysShowHouseBadge': requires_house_icon_overlay(card),
        'linkedCards': [],
        'enhancements': {label: 0 for _key, label in ENH_KEYS},
        'stats': _meta_stats(card),
    }


def _bundle_linked_packages(
    cards_by_title: dict[str, dict],
    site_root: Path,
    copied_images: set[str],
) -> list[dict]:
    """Build the Info-page package catalog from the canonical linked-card registry."""
    packages = []
    for trigger, companion_titles in DEFAULT_LINKED_CARDS.items():
        trigger_card = _bundle_linked_card(trigger, cards_by_title, site_root, copied_images)
        trigger_card['linkedCards'] = list(companion_titles)
        packages.append({
            'trigger': trigger_card,
            'companions': [
                _bundle_linked_card(title, cards_by_title, site_root, copied_images)
                for title in companion_titles
            ],
        })
    return packages


def _house_icon_asset(house: str) -> str:
    filename = HOUSE_ICON_FILENAMES.get(house, f'{house.casefold()}.png')
    if not (HOUSE_ICONS_DIR / filename).is_file():
        return ''
    return 'assets/houses/' + quote(filename)


def _bundle_filler_tokens(
    cards_by_title: dict[str, dict],
    site_root: Path,
    copied_images: set[str],
) -> list[dict]:
    """Build filler-token reference data from mechanics.TOKEN_NAMES and card metadata."""
    return [
        {
            'house': house,
            'houseName': house_display_name(house),
            'houseIcon': _house_icon_asset(house),
            'token': _bundle_linked_card(title, cards_by_title, site_root, copied_images),
        }
        for house, title in TOKEN_NAMES.items()
    ]


_CACHE_BUST_ASSETS = ('app.js', 'realtime.js', 'realtime-config.js', 'styles.css', 'favicon.svg')
_ASSET_REF_RE = re.compile(
    r'(src|href)="\./(app\.js|realtime\.js|realtime-config\.js|styles\.css|favicon\.svg)"'
)


def _bump_asset_cache(site_root: Path) -> None:
    """Append a content hash to local asset references so browsers never serve
    a stale app.js / styles.css after a rebuild (a common cause of "my change
    did not appear" bugs when serving the static site)."""
    index_path = site_root / 'index.html'
    if not index_path.is_file():
        return
    html = index_path.read_text(encoding='utf-8')

    hashes: dict[str, str] = {}
    for name in _CACHE_BUST_ASSETS:
        asset = site_root / name
        if not asset.is_file():
            continue
        digest = hashlib.sha256(asset.read_bytes()).hexdigest()[:10]
        hashes[name] = digest

    def _replace(match: re.Match) -> str:
        attr, name = match.group(1), match.group(2)
        version = hashes.get(name)
        if not version:
            return match.group(0)
        return f'{attr}="./{name}?v={version}"'

    index_path.write_text(_ASSET_REF_RE.sub(_replace, html), encoding='utf-8')


def build_site(output_dir: str | Path) -> Path:
    """Create a ready-to-publish static site and return its directory."""
    site_root = Path(output_dir).expanduser().resolve()
    if site_root == ROOT or ROOT not in site_root.parents:
        raise ValueError(f'Output must be a child directory of the repository, not {site_root}')
    if site_root.exists():
        shutil.rmtree(site_root)
    site_root.mkdir(parents=True)

    web_root = ROOT / 'web'
    for filename in ('index.html', 'app.js', 'styles.css', 'realtime-config.js', 'realtime.js', 'favicon.svg'):
        shutil.copy2(web_root / filename, site_root / filename)

    # Cache-bust local asset references so a rebuilt site always loads fresh JS/CSS.
    _bump_asset_cache(site_root)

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
    card_records = json.loads(CARD_DATA_PATH.read_text(encoding='utf-8'))
    cards_by_title: dict[str, dict] = {}
    for card in card_records:
        if isinstance(card, dict) and card.get('cardTitle'):
            cards_by_title.setdefault(normalized_title(card['cardTitle']), card)

    site_presets = [
        preset for preset in CUBE_PRESETS
        if preset['name'] in PRESETS
        and preset['name'] in CUBE_LISTS
        and CUBE_LISTS[preset['name']].is_file()
    ]
    if not site_presets:
        raise ValueError('No CubeForge Lab presets have matching data/cubes/<name>.txt recipes.')
    (data_root / 'presets.json').write_text(
        json.dumps(site_presets, ensure_ascii=False, separators=(',', ':')),
        encoding='utf-8',
    )
    rulesets = load_rulesets()
    (data_root / 'rulesets.json').write_text(
        json.dumps(rulesets, ensure_ascii=False, separators=(',', ':')),
        encoding='utf-8',
    )
    linked_packages = _bundle_linked_packages(cards_by_title, site_root, copied_images)
    (data_root / 'linked-packages.json').write_text(
        json.dumps(linked_packages, ensure_ascii=False, separators=(',', ':')),
        encoding='utf-8',
    )
    filler_tokens = _bundle_filler_tokens(cards_by_title, site_root, copied_images)
    (data_root / 'filler-tokens.json').write_text(
        json.dumps(filler_tokens, ensure_ascii=False, separators=(',', ':')),
        encoding='utf-8',
    )

    for preset_entry in site_presets:
        preset = preset_entry['name']
        recipe = CUBE_LISTS[preset]
        with tempfile.TemporaryDirectory(prefix='cubeforge-static-') as temp_dir:
            temp_root = Path(temp_dir)
            # Keep the as-designed copy in the static bundle. The browser assigns
            # houses, standard/House enhancements, and random Gigantic supports at
            # draft start from the user's seed, so rebuilds are not needed to reroll.
            diagnostics = generate_cube(
                cards_txt=recipe,
                cards_json=CARD_DATA_PATH,
                output_md=temp_root / f'{preset}-as-designed.md',
                log_file=temp_root / f'{preset}-as-designed.log',
                cards_dir=CARD_IMAGES_DIR,
                stats_csv=None,
                enable_enhancements=True,
                seed=42,
                skip_images=True,
                as_designed=True,
            )

        records = [
            _bundle_card(
                row,
                site_root,
                copied_images,
                card_meta=cards_by_title.get(normalized_title(row['title']), {}),
            )
            for row in diagnostics['pool']
        ]
        gigantic_support_pool = [
            canonical_text(title) for title in diagnostics['gigantic_support_pool']
        ]
        linked_titles = sorted({
            companion
            for row in diagnostics['pool']
            for companion in row.get('linked_cards', [])
        } | set(diagnostics['gigantic_support_pool']))
        linked_details = {
            canonical_text(title): _bundle_linked_card(title, cards_by_title, site_root, copied_images)
            for title in linked_titles
        }
        bundle = {
            'preset': preset,
            'asDesignedAvailable': True,
            'asDesignedSource': recipe.name,
            'assignmentMode': 'runtime',
            'housesInCube': diagnostics['houses_in_cube'],
            'houseEnhancementRate': diagnostics['house_enhancement_rate'],
            'enhancementInventory': {
                label: int(diagnostics['enhancement_inventory'].get(key, 0))
                for key, label in ENH_KEYS
            },
            'giganticSupportPool': gigantic_support_pool,
            'linkedCardDetails': linked_details,
            'cards': records,
        }
        (data_root / f'{preset}.json').write_text(
            json.dumps(bundle, ensure_ascii=False, separators=(',', ':')),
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
