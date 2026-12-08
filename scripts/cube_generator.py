"""Generate a CubeForge cube markdown table, generation log, and stats CSV."""
from __future__ import annotations

from collections import Counter, defaultdict
import csv
import json
import os
from pathlib import Path
import random
import requests

from .mechanics import (
    HOUSE_ENHANCEMENT_KEY,
    load_linked_cards,
    normalized_title,
    resolve_card_image_path,
    sanitize_filename,
)
from .paths import (
    CARD_DATA_PATH,
    CARD_IMAGES_DIR,
    CUBE_LISTS,
    DEFAULT_CUBE_OUTPUT,
    GENERATED_CUBES_DIR,
    LOG_DIR,
    load_local_env,
)

# ----- Enhancement keys & friendly labels -----
ENH_KEYS = [
    ('extraCardInfo.enhancementAmber', 'Enh.Amber'),
    ('extraCardInfo.enhancementCapture', 'Enh.Capture'),
    ('extraCardInfo.enhancementDraw', 'Enh.Draw'),
    ('extraCardInfo.enhancementDamage', 'Enh.Damage'),
    ('extraCardInfo.enhancementDiscard', 'Enh.Discard'),
    ('extraCardInfo.enhancementPower', 'Enh.Power'),
]


def get_field(card, key, default=''):
    """Read flat/nested DoK fields, including aliases used for Power Counter pips."""
    aliases = {
        'extraCardInfo.enhancementPower': (
            'extraCardInfo.enhancementPowerCounter',
            'extraCardInfo.enhancementPowerCounters',
            'extraCardInfo.enhancementPowerCounterBonus',
            'enhancementPower',
            'enhancementPowerCounter',
            'enhancementPowerCounters',
            'enhancementPowerCounterBonus',
            'Enh.Power',
            'Enh.PowerCounter',
        ),
    }
    candidates = list(dict.fromkeys((key, *aliases.get(key, ()))))
    for candidate in candidates:
        if candidate in card and card[candidate] not in (None, ''):
            return card[candidate]

        if '.' in candidate:
            top, rest = candidate.split('.', 1)
            top_obj = card.get(top)
            if isinstance(top_obj, dict) and rest in top_obj and top_obj[rest] not in (None, ''):
                return top_obj[rest]
            if rest in card and card[rest] not in (None, ''):
                return card[rest]
            extra = card.get('extraCardInfo', {}) or {}
            if isinstance(extra, dict) and rest in extra and extra[rest] not in (None, ''):
                return extra[rest]
        else:
            extra = card.get('extraCardInfo', {}) or {}
            if isinstance(extra, dict) and candidate in extra and extra[candidate] not in (None, ''):
                return extra[candidate]

    return default


def safe_int(val, default=0):
    """Convert value to int safely."""
    if val is None or val == '':
        return default
    try:
        return int(val)
    except Exception:
        try:
            return int(float(val))
        except Exception:
            return default


def safe_float(val, default=0.0):
    """Convert value to float safely."""
    if val is None or val == '':
        return default
    try:
        return float(str(val).replace(',', '.'))
    except Exception:
        return default


def primary_rarity(card) -> str:
    """Return a clean card rarity label, highlighting Special / EvilTwin / Rare."""
    expansions = card.get('expansions') or []
    rarities = [e.get('rarity') for e in expansions if isinstance(e, dict) and e.get('rarity')]
    if not rarities:
        return str(card.get('rarity') or '')
    for preferred in ('Special', 'EvilTwin', 'Rare', 'Uncommon', 'Common', 'Token', 'Variant', 'FIXED'):
        if preferred in rarities:
            return preferred
    return rarities[0]


def _resolve_house_enhancement_count(spec, eligible_count: int) -> int:
    """Convert a rate (0 < x < 1) or integer count into an exact number of house enhancements."""
    if spec is None or spec == '' or spec == 0 or spec == '0':
        return 0
    val = float(spec)
    if val <= 0:
        return 0
    if val < 1.0:
        return max(1, int(round(eligible_count * val))) if eligible_count else 0
    return int(round(val))


def generate_cube(
    cards_txt: str | Path = CUBE_LISTS['full'],
    cards_json: str | Path = CARD_DATA_PATH,
    output_md: str | Path = DEFAULT_CUBE_OUTPUT,
    log_file: str | Path = LOG_DIR / 'cube-generator.log',
    cards_dir: str | Path = CARD_IMAGES_DIR,
    stats_csv: str | Path | None = GENERATED_CUBES_DIR / 'classic-7-house-enhanced.csv',
    enable_enhancements: bool = True,
    house_enhancements: float | int = 0,
    linked_cards_path: str | Path | None = None,
    seed: int | None = None,
    skip_images: bool = True,
) -> dict:
    """Build a cube markdown table, log, and optional CubeStats CSV.

    Returns a diagnostics dictionary describing the generated cube.
    """
    cards_txt = Path(cards_txt)
    cards_json = Path(cards_json)
    output_md = Path(output_md)
    log_file = Path(log_file)
    cards_dir = Path(cards_dir)
    stats_csv_path = Path(stats_csv) if stats_csv else None

    if not cards_txt.is_file():
        raise FileNotFoundError(
            f'Missing cube definition: {cards_txt}. Use a list in data/cubes/ or pass a custom list path.'
        )
    if not cards_json.is_file():
        raise FileNotFoundError(
            f'Missing card metadata: {cards_json}. The bundled database is data/cards.json.'
        )

    output_md.parent.mkdir(parents=True, exist_ok=True)
    log_file.parent.mkdir(parents=True, exist_ok=True)
    if stats_csv_path is not None:
        stats_csv_path.parent.mkdir(parents=True, exist_ok=True)

    titles_list = [
        line.strip()
        for line in cards_txt.read_text(encoding='utf-8').splitlines()
        if line.strip() and not line.strip().startswith('#')
    ]
    requested_titles = Counter(titles_list)

    cards = json.loads(cards_json.read_text(encoding='utf-8'))

    # Map cardTitle -> card (preserve true first occurrence)
    json_map = {}
    for card in cards:
        title = card.get('cardTitle')
        if title and title not in json_map:
            json_map[title] = card

    normalized_index = defaultdict(list)
    for title in json_map:
        normalized_index[normalized_title(title)].append(title)

    title_counter = Counter()
    missing_titles = []
    for requested, copies in requested_titles.items():
        if requested in json_map:
            title_counter[requested] += copies
        else:
            candidates = normalized_index.get(normalized_title(requested), [])
            if len(candidates) == 1:
                title_counter[candidates[0]] += copies
            else:
                missing_titles.append(requested + (' (ambiguous match)' if candidates else ''))

    linked_registry = load_linked_cards(linked_cards_path)

    log_lines = ['=== CUBE GENERATION LOG ===']
    if missing_titles:
        log_lines.append('Missing JSON entries for these titles:')
        for t in sorted(missing_titles):
            log_lines.append(f' - {t}')
    else:
        log_lines.append('All titles found in JSON.')

    pool = []
    enh_totals = defaultdict(int)
    missing_images = []
    houses_in_cube = []

    for title, copies in title_counter.items():
        card = json_map.get(title)
        if not card:
            continue

        houses = card.get('houses') or card.get('house') or []
        if isinstance(houses, list) and houses:
            house = houses[0]
        elif isinstance(houses, str) and houses:
            house = houses
        else:
            house = 'Unknown'

        if house not in houses_in_cube and house != 'Unknown' and not card.get('token', False):
            houses_in_cube.append(house)

        # Prefer an existing image on disk (preserving compatibility with existing art),
        # otherwise use a cross-platform safe filename.
        existing_img = resolve_card_image_path(cards_dir, house, title)
        if existing_img is not None:
            try:
                relative_img_path = existing_img.relative_to(cards_dir).as_posix()
                img_name = existing_img.name
            except ValueError:
                safe_name = sanitize_filename(title)
                img_name = f'{safe_name}.png'
                relative_img_path = f'{house}/{img_name}'
        else:
            safe_name = sanitize_filename(title)
            img_name = f'{safe_name}.png'
            relative_img_path = f'{house}/{img_name}'

        amber_val = safe_int(card.get('amber', 0), 0)
        is_token = bool(card.get('token', False))
        is_gigantic = bool(card.get('big', False))
        card_type = str(card.get('cardType') or '')
        rarity = primary_rarity(card)

        # Resolve linked companions that exist in cards.json
        raw_companions = linked_registry.get(title, [])
        linked_companions = [c for c in raw_companions if c in json_map]

        for ek, _label in ENH_KEYS:
            raw = get_field(card, ek, 0)
            enh_count = safe_int(raw, 0)
            enh_totals[ek] += enh_count * copies if enable_enhancements else 0

        copy_stem = sanitize_filename(title)
        for i in range(copies):
            # Printed Æmber icons count toward the five-icon enhancement ceiling.
            max_enh = max(0, 5 - amber_val)
            entry = {
                'house': house,
                'title': title,
                'card_type': card_type,
                'copy_id': f'{house}:{copy_stem}:{i + 1}',
                'img_name': img_name,
                'img_path': relative_img_path,
                'is_token': 'Yes' if is_token else '',
                'is_gigantic': 'Yes' if is_gigantic else '',
                'rarity': rarity,
                'linked_cards': list(linked_companions),
                'amber': amber_val,
                'max_enh': max_enh,
                'current_enh_total': 0,
                'enh_counts': {ek: 0 for ek, _ in ENH_KEYS},
                'enh_house': '',
                'img_url': card.get('cardTitleUrl') or '',
                # AERC stats for CubeStats CSV export
                'amber_control': safe_float(get_field(card, 'extraCardInfo.amberControl', 0.0)),
                'expected_amber': safe_float(get_field(card, 'extraCardInfo.expectedAmber', 0.0)),
                'artifact_control': safe_float(get_field(card, 'extraCardInfo.artifactControl', 0.0)),
                'creature_control': safe_float(get_field(card, 'extraCardInfo.creatureControl', 0.0)),
                'efficiency': safe_float(get_field(card, 'extraCardInfo.efficiency', 0.0)),
                'recursion': safe_float(get_field(card, 'extraCardInfo.recursion', 0.0)),
            }
            pool.append(entry)

    log_lines.append(f'Built pool with {len(pool)} copies (one per card copy).')
    log_lines.append('Total enhancements read from JSON (units to assign):')
    for ek, _ in ENH_KEYS:
        log_lines.append(f' - {ek}: {enh_totals[ek]}')

    rng = random.Random(int(seed) if seed is not None else None)
    enh_assigned = {}

    # House Enhancements are assigned first. Each card can receive at most one,
    # and the pip consumes one of the card's remaining five-icon slots.
    non_token_count = sum(1 for p in pool if not p['is_token'])
    target_house_enh = (
        _resolve_house_enhancement_count(house_enhancements, non_token_count)
        if enable_enhancements and len(houses_in_cube) >= 2
        else 0
    )
    house_enh_assigned = 0
    for _ in range(target_house_enh):
        eligible = [
            idx for idx, p in enumerate(pool)
            if not p['is_token']
            and not p['enh_house']
            and p['current_enh_total'] < p['max_enh']
        ]
        if not eligible:
            log_lines.append(
                f'Could not assign remaining {target_house_enh - house_enh_assigned} house enhancements: no eligible cards left.'
            )
            break
        idx = rng.choice(eligible)
        other_houses = [h for h in houses_in_cube if h != pool[idx]['house']]
        if not other_houses:
            continue
        pool[idx]['enh_house'] = rng.choice(other_houses)
        pool[idx]['current_enh_total'] += 1
        house_enh_assigned += 1

    if target_house_enh > 0:
        log_lines.append(f'Assigned {house_enh_assigned}/{target_house_enh} house enhancements.')

    # Assign ordinary enhancement pips after reserving House Enhancement slots.
    # +1 Power Counter pips are only eligible on creatures (their play effect).
    for ek, label in ENH_KEYS:
        to_assign = int(enh_totals[ek])
        assigned = 0
        for _ in range(to_assign):
            eligible = [
                idx for idx, p in enumerate(pool)
                if not p['is_token']
                and p['current_enh_total'] < p['max_enh']
                and (label != 'Enh.Power' or p['card_type'].casefold() == 'creature')
            ]
            if not eligible:
                log_lines.append(
                    f'Could not assign remaining {to_assign - assigned} units of {ek}: no eligible cards left.'
                )
                break
            idx = rng.choice(eligible)
            pool[idx]['enh_counts'][ek] += 1
            pool[idx]['current_enh_total'] += 1
            assigned += 1
        enh_assigned[ek] = assigned
        log_lines.append(f'Assigned {assigned}/{to_assign} of {ek}.')

    # Optionally download missing card images
    if not skip_images:
        seen_downloaded = set()
        for p in pool:
            img_url = p.get('img_url')
            if not img_url:
                missing_images.append(p['title'])
                continue
            full_img_path = cards_dir / Path(p['img_path'])
            if full_img_path in seen_downloaded:
                continue
            if full_img_path.exists() and full_img_path.stat().st_size > 0:
                seen_downloaded.add(full_img_path)
                continue
            try:
                r = requests.get(img_url, stream=True, timeout=30)
                r.raise_for_status()
                full_img_path.parent.mkdir(parents=True, exist_ok=True)
                with open(full_img_path, 'wb') as fh:
                    for chunk in r.iter_content(8192):
                        fh.write(chunk)
                seen_downloaded.add(full_img_path)
            except Exception as exc:
                missing_images.append(p['title'])
                log_lines.append(f"Failed to download image for '{p['title']}': {exc}")

    if missing_images:
        distinct = sorted(set(missing_images))
        log_lines.append(
            f"Images missing/unfetched for {len(distinct)} distinct cards (sample): {', '.join(distinct[:20])}"
        )

    # Write cube.md (one row per physical copy)
    headers = (
        ['House', 'CardTitle', 'CopyId', 'Image Link', 'Is Token', 'Is Gigantic', 'Rarity', 'Linked Cards', 'Amber']
        + [label for _, label in ENH_KEYS]
        + [HOUSE_ENHANCEMENT_KEY]
    )

    with open(output_md, 'w', encoding='utf-8') as md:
        md.write('| ' + ' | '.join(headers) + ' |\n')
        md.write('| ' + ' | '.join(['---'] * len(headers)) + ' |\n')
        cube_output_dir = output_md.resolve().parent
        for p in pool:
            image_target = (cards_dir / p['img_path']).resolve()
            try:
                markdown_image_path = Path(os.path.relpath(image_target, start=cube_output_dir)).as_posix()
            except ValueError:
                # Windows cannot make a relative path across drives; keep the portable
                # card-root-relative path as a fallback for the parser/UI.
                markdown_image_path = p['img_path']
            img_md = f"[{p['img_name']}]({markdown_image_path})"
            row_vals = [
                p['house'],
                p['title'],
                p['copy_id'],
                img_md,
                p['is_token'],
                p['is_gigantic'],
                p['rarity'],
                '; '.join(p['linked_cards']),
                p['amber'],
            ]
            for ek, _ in ENH_KEYS:
                row_vals.append(p['enh_counts'].get(ek, 0))
            row_vals.append(p['enh_house'])
            safe_row = [str(v).replace('|', '\\|') for v in row_vals]
            md.write('| ' + ' | '.join(safe_row) + ' |\n')

    # Write optional CubeStats CSV (compatible with scripts/stats/cube_stats.py)
    if stats_csv_path is not None:
        with open(stats_csv_path, 'w', encoding='utf-8', newline='') as fh:
            writer = csv.writer(fh, delimiter=';')
            writer.writerow([
                'House', 'CardTitle', 'CopyId', 'IsToken', 'IsGigantic', 'Rarity',
                'AmberControl', 'ExpectedAmber', 'ArtifactControl',
                'CreatureControl', 'Efficiency', 'Recursion',
                'Amber', 'Enh.Amber', 'Enh.Capture', 'Enh.Draw',
                'Enh.Damage', 'Enh.Discard', 'Enh.Power', 'Enh.House',
            ])
            for p in pool:
                writer.writerow([
                    p['house'],
                    p['title'],
                    p['copy_id'],
                    p['is_token'],
                    p['is_gigantic'],
                    p['rarity'],
                    p['amber_control'],
                    p['expected_amber'],
                    p['artifact_control'],
                    p['creature_control'],
                    p['efficiency'],
                    p['recursion'],
                    p['amber'],
                    p['enh_counts']['extraCardInfo.enhancementAmber'],
                    p['enh_counts']['extraCardInfo.enhancementCapture'],
                    p['enh_counts']['extraCardInfo.enhancementDraw'],
                    p['enh_counts']['extraCardInfo.enhancementDamage'],
                    p['enh_counts']['extraCardInfo.enhancementDiscard'],
                    p['enh_counts']['extraCardInfo.enhancementPower'],
                    p['enh_house'],
                ])
        log_lines.append(f'Wrote CubeStats CSV to {stats_csv_path}.')

    gigantic_count = sum(1 for p in pool if p['is_gigantic'])
    linked_count = sum(1 for p in pool if p['linked_cards'])
    log_lines.append(
        f'Wrote {len(pool)} rows to {output_md} (gigantics={gigantic_count}, linked_triggers={linked_count}).'
    )
    log_lines.append('Cube generation complete.')
    log_file.write_text('\n'.join(log_lines) + '\n', encoding='utf-8')

    return {
        'pool': pool,
        'missing_titles': missing_titles,
        'missing_images': sorted(set(missing_images)),
        'enh_totals': dict(enh_totals),
        'enh_assigned': enh_assigned,
        'house_enh_assigned': house_enh_assigned,
        'gigantic_count': gigantic_count,
        'linked_count': linked_count,
        'output_md': str(output_md),
        'log_file': str(log_file),
        'stats_csv': str(stats_csv_path) if stats_csv_path else None,
    }


def main():
    load_local_env()
    cards_dir = os.environ.get('CUBEFORGE_CARDS_DIR', str(CARD_IMAGES_DIR))
    cards_txt = os.environ.get('CUBEFORGE_CARD_LIST', str(CUBE_LISTS['full']))
    cards_json = os.environ.get('CUBEFORGE_CARDS_JSON', str(CARD_DATA_PATH))
    output_md = os.environ.get('CUBEFORGE_CUBE_OUTPUT', str(DEFAULT_CUBE_OUTPUT))
    log_file = os.environ.get('CUBEFORGE_LOG_OUTPUT', str(LOG_DIR / 'cube-generator.log'))
    stats_csv = os.environ.get('CUBEFORGE_STATS_CSV', str(GENERATED_CUBES_DIR / 'classic-7-house-enhanced.csv'))
    enable_enhancements = os.environ.get('CUBEFORGE_ENABLE_ENHANCEMENTS', '1') == '1'
    house_enhancements = os.environ.get('CUBEFORGE_HOUSE_ENHANCEMENTS', '0')
    linked_cards_path = os.environ.get('CUBEFORGE_LINKED_CARDS')
    seed_raw = os.environ.get('CUBEFORGE_SEED')
    seed = int(seed_raw) if seed_raw is not None and seed_raw != '' else None
    skip_images = os.environ.get('SKIP_IMAGE_DOWNLOAD') == '1'

    try:
        result = generate_cube(
            cards_txt=cards_txt,
            cards_json=cards_json,
            output_md=output_md,
            log_file=log_file,
            cards_dir=cards_dir,
            stats_csv=stats_csv,
            enable_enhancements=enable_enhancements,
            house_enhancements=house_enhancements,
            linked_cards_path=linked_cards_path,
            seed=seed,
            skip_images=skip_images,
        )
    except FileNotFoundError as exc:
        raise SystemExit(str(exc)) from exc

    print(
        f"Done — wrote {result['output_md']} and log to {result['log_file']}. "
        f"(SKIP_IMAGE_DOWNLOAD={'yes' if skip_images else 'no'})"
    )


if __name__ == '__main__':
    main()
