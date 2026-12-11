"""Generate a CubeForge cube markdown table, generation log, and stats CSV."""
from __future__ import annotations

from collections import Counter, defaultdict
import csv
import json
import os
from pathlib import Path
import random
from urllib.parse import quote
import requests

from .cube_definition import read_cube_definition
from .mechanics import (
    canonical_text,
    card_image_url_for_house,
    display_text,
    is_gigantic_card,
    is_house_scoped_image_url,
    load_linked_cards,
    normalized_title,
    requires_house_icon_overlay,
    resolve_card_image_path,
    sanitize_filename,
)
from .paths import (
    CARD_DATA_PATH,
    CARD_IMAGES_DIR,
    DEFAULT_CUBE_LIST,
    DEFAULT_CUBE_OUTPUT,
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


def _truthy_flag(value) -> bool:
    if isinstance(value, bool):
        return value
    return str(value or '').strip().casefold() in {'1', 'true', 'yes', 'y'}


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


def _candidate_houses(card: dict) -> list[str]:
    """Return a card's distinct metadata house options in their original order."""
    raw = card.get('houses') or card.get('house') or []
    if isinstance(raw, str):
        raw = [raw]
    if not isinstance(raw, (list, tuple)):
        return []
    return list(dict.fromkeys(
        str(house).strip() for house in raw if str(house).strip()
    ))


def _assign_copy_houses(
    title_counter: Counter,
    json_map: dict,
    seed: int | None,
) -> tuple[dict[str, list[str]], list[str], Counter]:
    """Assign each physical card copy to one house, balancing flexible copies.

    Houses represented by single-house cards define the pool's active houses. A
    multi-house card can be assigned only to an active house listed in its metadata;
    this prevents a set-based recipe from accidentally gaining a house just because a
    reused title has another printing in that house. If a recipe contains only flexible
    cards, the metadata union is used as the active-house fallback.
    """
    ordered_titles = list(title_counter)
    candidates_by_title: dict[str, list[str]] = {}
    houses_in_cube: list[str] = []
    house_load: Counter = Counter()

    for title in ordered_titles:
        card = json_map.get(title)
        if not card:
            continue
        candidates = _candidate_houses(card) or ['Unknown']
        candidates_by_title[title] = candidates
        if len(candidates) == 1 and candidates[0] != 'Unknown' and not card.get('token', False):
            house = candidates[0]
            if house not in houses_in_cube:
                houses_in_cube.append(house)

    if not houses_in_cube:
        for title in ordered_titles:
            card = json_map.get(title)
            if not card or card.get('token', False):
                continue
            for house in candidates_by_title.get(title, []):
                if house != 'Unknown' and house not in houses_in_cube:
                    houses_in_cube.append(house)

    active_houses = set(houses_in_cube)
    assignments: dict[str, list[str]] = {}
    flexible: list[tuple[int, str, int, list[str]]] = []

    for title_index, title in enumerate(ordered_titles):
        card = json_map.get(title)
        if not card:
            continue
        candidates = candidates_by_title.get(title, ['Unknown'])
        eligible = [house for house in candidates if house in active_houses]
        if not eligible:
            # This is only expected for unusual custom lists whose flexible cards do
            # not share a house with any fixed-house card. Preserve their metadata
            # options rather than silently assigning a nonexistent house.
            eligible = [house for house in candidates if house != 'Unknown'] or ['Unknown']
            for house in eligible:
                if house != 'Unknown' and house not in active_houses:
                    active_houses.add(house)
                    houses_in_cube.append(house)

        copies = title_counter[title]
        if len(eligible) == 1:
            assignments[title] = [eligible[0]] * copies
            if eligible[0] != 'Unknown' and not card.get('token', False):
                house_load[eligible[0]] += copies
        else:
            flexible.append((len(eligible), title, title_index, eligible))

    assignment_rng = random.Random(int(seed) if seed is not None else None)
    for _option_count, title, _title_index, eligible in sorted(
        flexible, key=lambda item: (item[0], item[2])
    ):
        card = json_map[title]
        assigned: list[str] = []
        for _copy_index in range(title_counter[title]):
            least_loaded = min(house_load[house] for house in eligible)
            balanced_options = [house for house in eligible if house_load[house] == least_loaded]
            house = assignment_rng.choice(balanced_options)
            assigned.append(house)
            if house != 'Unknown' and not card.get('token', False):
                house_load[house] += 1
        assignments[title] = assigned

    return assignments, houses_in_cube, house_load


def generate_cube(
    cards_txt: str | Path | None = DEFAULT_CUBE_LIST,
    cards_json: str | Path = CARD_DATA_PATH,
    output_md: str | Path = DEFAULT_CUBE_OUTPUT,
    log_file: str | Path = LOG_DIR / 'cube-generator.log',
    cards_dir: str | Path = CARD_IMAGES_DIR,
    stats_csv: str | Path | None = DEFAULT_CUBE_OUTPUT.with_suffix('.csv'),
    enable_enhancements: bool = True,
    linked_cards_path: str | Path | None = None,
    seed: int | None = None,
    skip_images: bool = True,
    manual_enhancements: bool | None = None,
) -> dict:
    """Build a cube markdown table, log, and optional CubeStats CSV.

    Returns a diagnostics dictionary describing the generated cube.
    """
    if cards_txt is None:
        raise FileNotFoundError(
            'No cube recipe is available. Add a matching entry in data/cube_presets.json '
            'and a recipe in data/cubes/<name>.txt.'
        )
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

    cards = json.loads(cards_json.read_text(encoding='utf-8'))
    if not isinstance(cards, list):
        raise ValueError(f'Expected a JSON array in {cards_json}.')
    definition = read_cube_definition(cards_txt, cards=cards)
    has_manual_entries = bool(definition['manual_enhancements'])
    if manual_enhancements is True and not has_manual_entries:
        raise ValueError(
            f'{cards_txt} has no manual enhancement assignments. Add "# @manual-enhancements" '
            'and per-copy annotations such as "Card Name | Enh.Draw=1".'
        )
    use_manual_enhancements = (
        has_manual_entries if manual_enhancements is None else bool(manual_enhancements)
    )

    # Map cardTitle -> card (preserve true first occurrence).
    json_map = {}
    for card in cards:
        title = card.get('cardTitle')
        if title and title not in json_map:
            json_map[title] = card

    normalized_index = defaultdict(list)
    for title in json_map:
        normalized_index[normalized_title(title)].append(title)

    def resolve_metadata_title(title: str, label: str) -> str:
        if title in json_map:
            return title
        matches = normalized_index.get(normalized_title(title), [])
        if len(matches) == 1:
            return matches[0]
        reason = 'is ambiguous in' if matches else 'is missing from'
        raise ValueError(f'{label} {display_text(title)!r} {reason} card metadata.')

    declared_support_pool = definition['gigantic_support_pool']
    gigantic_support_pool = [
        resolve_metadata_title(title, 'Gigantic support candidate')
        for title in declared_support_pool
    ]
    support_keys = {normalized_title(title) for title in gigantic_support_pool}

    title_counter = Counter()
    manual_by_title: dict[str, list[dict[str, int] | None]] = defaultdict(list)
    manual_support_by_title: dict[str, list[str | None]] = defaultdict(list)
    missing_titles = []
    support_cards_skipped = []
    for recipe_entry in definition['entries']:
        requested = recipe_entry['title']
        if normalized_title(requested) in support_keys:
            support_cards_skipped.append(display_text(requested))
            continue
        if requested in json_map:
            resolved_title = requested
        else:
            candidates = normalized_index.get(normalized_title(requested), [])
            if len(candidates) == 1:
                resolved_title = candidates[0]
            else:
                missing_titles.append(display_text(requested) + (' (ambiguous match)' if candidates else ''))
                continue

        support_title = recipe_entry.get('gigantic_support')
        resolved_support = None
        if support_title:
            if normalized_title(support_title) not in support_keys:
                raise ValueError(
                    f'GiganticSupport={display_text(support_title)!r} on {display_text(requested)!r} is not in this recipe\'s '
                    'declared Gigantic support pool.'
                )
            if not is_gigantic_card(json_map[resolved_title]):
                raise ValueError(
                    f'GiganticSupport can only be assigned to a Gigantic card; {display_text(requested)!r} is not one.'
                )
            resolved_support = resolve_metadata_title(support_title, 'Gigantic support assignment')

        title_counter[resolved_title] += 1
        manual_by_title[resolved_title].append(recipe_entry.get('enhancements'))
        manual_support_by_title[resolved_title].append(resolved_support)

    if definition['manual_gigantic_supports']:
        for title, copies in title_counter.items():
            if not is_gigantic_card(json_map[title]):
                continue
            assignments = manual_support_by_title.get(title, [])
            if len(assignments) != copies or any(not assignment for assignment in assignments):
                raise ValueError(
                    f'Manual Gigantic-support mode needs one GiganticSupport=Title assignment '
                    f'for every physical copy of {display_text(title)!r}.'
                )

    raw_linked_registry = load_linked_cards(linked_cards_path)

    def resolve_registry_title(title: str) -> str:
        if title in json_map:
            return title
        matches = normalized_index.get(normalized_title(title), [])
        return matches[0] if len(matches) == 1 else title

    linked_registry = {
        resolve_registry_title(trigger): [resolve_registry_title(companion) for companion in companions]
        for trigger, companions in raw_linked_registry.items()
    }
    copy_houses, houses_in_cube, assigned_house_counts = _assign_copy_houses(
        title_counter, json_map, seed,
    )

    # Finite source inventory: every non-token physical copy in the recipe contributes
    # exactly its metadata icon counts. Linked companions contribute one source copy per
    # trigger copy because those companions are added to the resulting deck package.
    enh_totals = Counter({key: 0 for key, _label in ENH_KEYS})
    enhancement_sources: list[dict] = []

    def add_enhancement_source(
        title: str,
        source_card: dict,
        copies: int,
        source_kind: str,
        linked_from: str = '',
    ) -> None:
        if not enable_enhancements or _truthy_flag(source_card.get('token', False)):
            return
        source_icons = {
            label: max(0, safe_int(get_field(source_card, key, 0)))
            for key, label in ENH_KEYS
        }
        source_icons = {label: count for label, count in source_icons.items() if count > 0}
        if not source_icons:
            return
        for label, count in source_icons.items():
            key = next(key for key, label_candidate in ENH_KEYS if label_candidate == label)
            enh_totals[key] += count * copies
        enhancement_sources.append({
            'title': title,
            'copies': copies,
            'kind': source_kind,
            'linked_from': linked_from,
            'icons_per_copy': source_icons,
        })

    if enable_enhancements:
        for title, copies in title_counter.items():
            source_card = json_map.get(title)
            if source_card is not None:
                add_enhancement_source(title, source_card, copies, 'recipe')
        for trigger, copies in title_counter.items():
            for companion in linked_registry.get(trigger, []):
                source_card = json_map.get(companion)
                if source_card is not None:
                    add_enhancement_source(companion, source_card, copies, 'linked', trigger)

    enhancement_inventory = Counter(enh_totals)
    log_lines = ['=== CUBE GENERATION LOG ===']
    if missing_titles:
        log_lines.append('Missing JSON entries for these titles:')
        for t in sorted(missing_titles):
            log_lines.append(f' - {display_text(t)}')
    else:
        log_lines.append('All titles found in JSON.')
    if support_cards_skipped:
        log_lines.append(
            'Skipped standalone Gigantic support-card entries (support cards are linked-only): '
            + ', '.join(display_text(title) for title in sorted(set(support_cards_skipped))) + '.'
        )

    pool = []
    missing_images = []

    for title, copies in title_counter.items():
        card = json_map.get(title)
        if not card:
            continue

        amber_val = safe_int(card.get('amber', 0), 0)
        is_token = _truthy_flag(card.get('token', False))
        is_gigantic = is_gigantic_card(card)
        card_type = str(card.get('cardType') or '')
        rarity = primary_rarity(card)

        # Resolve ordinary linked companions that exist in cards.json. Per-copy
        # Gigantic supports are assigned from this recipe's annotations below.
        raw_companions = linked_registry.get(title, [])
        base_linked_companions = [c for c in raw_companions if c in json_map]

        copy_stem = sanitize_filename(title)
        house_options = _candidate_houses(card)
        extra_info = card.get('extraCardInfo') if isinstance(card.get('extraCardInfo'), dict) else {}
        maverick_flag = (
            card.get('isMaverick')
            or card.get('is_maverick')
            or card.get('maverick')
            or card.get('extraCardInfo.isMaverick')
            or card.get('extraCardInfo.maverick')
            or extra_info.get('isMaverick')
            or extra_info.get('maverick')
        )
        maverick_text = str(maverick_flag or '').strip().casefold()
        maverick_house = (
            card.get('maverickHouse')
            or card.get('maverick_house')
            or card.get('extraCardInfo.maverickHouse')
            or extra_info.get('maverickHouse')
            or extra_info.get('maverick_house')
        )
        is_maverick = (
            _truthy_flag(maverick_flag)
            or maverick_text not in {'', '0', 'false', 'no', 'none', 'null'}
            or bool(str(maverick_house or '').strip())
        )
        generic_flag = (
            card.get('isGeneric')
            or card.get('is_generic')
            or card.get('generic')
            or card.get('extraCardInfo.isGeneric')
            or card.get('extraCardInfo.generic')
            or extra_info.get('isGeneric')
            or extra_info.get('generic')
        )
        is_generic = _truthy_flag(generic_flag) or len(house_options) != 1
        assigned_houses = copy_houses.get(title, ['Unknown'] * copies)
        for i, house in enumerate(assigned_houses):
            # Resolve art against the one house assigned to this physical copy.
            safe_name = sanitize_filename(title)
            img_name = f'{safe_name}.png'
            relative_img_path = f'{house}/{img_name}'
            image_house = house
            image_url_for_house = card_image_url_for_house(card.get('cardTitleUrl'), house)
            # A source URL under Keyteki's house-specific image directory may point
            # to a different printed face for every house. Shared-face cards retain
            # the cross-house fallback and receive their assigned-house badge.
            allow_shared_fallback = (
                not is_house_scoped_image_url(card.get('cardTitleUrl'))
                or requires_house_icon_overlay(card)
            )
            existing_img = resolve_card_image_path(
                cards_dir,
                house,
                title,
                candidate_houses=house_options,
                allow_candidate_houses=allow_shared_fallback,
            )
            if existing_img is not None:
                try:
                    relative_img_path = existing_img.relative_to(cards_dir).as_posix()
                    img_name = existing_img.name
                    image_house = Path(relative_img_path).parts[0] if Path(relative_img_path).parts else house
                except ValueError:
                    pass

            # Printed aember icons count toward the five-icon enhancement ceiling.
            max_enh = max(0, 5 - amber_val)
            enhancement_counts = {ek: 0 for ek, _ in ENH_KEYS}
            recipe_assignments = manual_by_title.get(title, [])
            if use_manual_enhancements and recipe_assignments:
                specified = recipe_assignments[i] if i < len(recipe_assignments) else None
                specified = specified or {}
                key_by_label = {label: key for key, label in ENH_KEYS}
                requested_counts = {
                    key_by_label[label]: int(count)
                    for label, count in specified.items()
                }
                if any(requested_counts.values()) and is_token:
                    raise ValueError(f'Manual enhancements cannot be assigned to token card {display_text(title)!r}.')
                requested_total = sum(requested_counts.values())
                if requested_total > max_enh:
                    raise ValueError(
                        f'Manual enhancements on {display_text(title)!r} copy {i + 1} total {requested_total}, '
                        f'exceeding the five-icon limit after {amber_val} printed aember.'
                    )
                if requested_counts.get('extraCardInfo.enhancementPower', 0) and card_type.casefold() != 'creature':
                    raise ValueError(f'Manual Power Counter pips can only be assigned to creatures ({display_text(title)!r}).')
                if enable_enhancements:
                    enhancement_counts.update(requested_counts)

            copy_linked_companions = list(base_linked_companions)
            support_assignments = manual_support_by_title.get(title, [])
            assigned_support = support_assignments[i] if i < len(support_assignments) else None
            if assigned_support:
                if any(normalized_title(existing) == normalized_title(assigned_support)
                       for existing in copy_linked_companions):
                    raise ValueError(
                        f'{display_text(assigned_support)!r} is assigned as both an ordinary linked companion '
                        f'and a Gigantic support for {display_text(title)!r}.'
                    )
                copy_linked_companions.append(assigned_support)

            entry = {
                'house': house,
                'house_options': list(house_options),
                'is_maverick': is_maverick,
                'is_generic': is_generic,
                'always_show_house_badge': requires_house_icon_overlay(card),
                'title': title,
                'card_type': card_type,
                'copy_id': f'{house}:{copy_stem}:{i + 1}',
                'img_name': img_name,
                'img_path': relative_img_path,
                'image_house': image_house,
                'is_token': 'Yes' if is_token else '',
                'is_gigantic': 'Yes' if is_gigantic else '',
                'rarity': rarity,
                'linked_cards': list(copy_linked_companions),
                'amber': amber_val,
                'max_enh': max_enh,
                'current_enh_total': sum(enhancement_counts.values()),
                'enh_counts': enhancement_counts,
                'img_url': image_url_for_house,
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
    if houses_in_cube:
        log_lines.append(
            'Assigned non-token copies by house: '
            + ', '.join(f'{house}={assigned_house_counts[house]}' for house in houses_in_cube)
        )
    log_lines.append('Finite enhancement icon inventory from metadata source cards:')
    if enhancement_sources:
        for source in enhancement_sources:
            icon_summary = ', '.join(
                f'{label}×{count}'
                for label, count in source['icons_per_copy'].items()
            )
            origin = f" (linked from {display_text(source['linked_from'])})" if source['linked_from'] else ''
            log_lines.append(
                f" - {display_text(source['title'])} ×{source['copies']}{origin}: {icon_summary}"
            )
    else:
        log_lines.append(' - none')
    enhancement_inventory = {ek: int(enhancement_inventory[ek]) for ek, _label in ENH_KEYS}
    for ek, label in ENH_KEYS:
        log_lines.append(f' - {label}: {enhancement_inventory[ek]} available for automatic mode')

    enh_assigned: dict[str, int] = {}
    if use_manual_enhancements:
        log_lines.append('Enhancement assignment mode: manual per-copy recipe assignments.')
        enh_totals = Counter({ek: 0 for ek, _label in ENH_KEYS})
        for card_copy in pool:
            for ek, _label in ENH_KEYS:
                enh_totals[ek] += int(card_copy['enh_counts'].get(ek, 0) or 0)
        enh_assigned = {ek: int(enh_totals[ek]) for ek, _label in ENH_KEYS}
        enh_unassigned = {ek: 0 for ek, _label in ENH_KEYS}
        for ek, label in ENH_KEYS:
            log_lines.append(f'Manually assigned {enh_assigned[ek]} of {label}.')
    else:
        log_lines.append('Enhancement assignment mode: seeded automatic distribution.')
        rng = random.Random(int(seed) if seed is not None else None)
        # Distribute exactly the finite available bonus icons where capacity permits.
        # Printed aember counts toward the five-icon ceiling; Power pips are creature-only.
        for ek, label in ENH_KEYS:
            to_assign = int(enhancement_inventory[ek]) if enable_enhancements else 0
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
        enh_totals = Counter({
            ek: int(enhancement_inventory[ek]) if enable_enhancements else 0
            for ek, _label in ENH_KEYS
        })
        enh_unassigned = {
            ek: max(0, int(enh_totals[ek]) - enh_assigned.get(ek, 0))
            for ek, _label in ENH_KEYS
        }

    # Optionally download missing card images
    if not skip_images:
        seen_downloaded = set()
        for p in pool:
            img_url = p.get('img_url')
            if not img_url:
                missing_images.append(display_text(p['title']))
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
                missing_images.append(display_text(p['title']))
                log_lines.append(f"Failed to download image for '{display_text(p['title'])}': {exc}")

    if missing_images:
        distinct = sorted(set(missing_images))
        log_lines.append(
            f"Images missing/unfetched for {len(distinct)} distinct cards (sample): {', '.join(display_text(title) for title in distinct[:20])}"
        )

    # Write cube.md (one row per physical copy)
    headers = (
        ['House', 'CardTitle', 'CopyId', 'Image Link', 'Is Token', 'Is Gigantic', 'Rarity', 'Linked Cards', 'Amber']
        + [label for _, label in ENH_KEYS]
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
            encoded_image_path = quote(markdown_image_path, safe='/._-')
            img_md = f"[{display_text(p['img_name'])}]({encoded_image_path})"
            row_vals = [
                p['house'],
                canonical_text(p['title']),
                canonical_text(p['copy_id']),
                img_md,
                p['is_token'],
                p['is_gigantic'],
                p['rarity'],
                '; '.join(canonical_text(title) for title in p['linked_cards']),
                p['amber'],
            ]
            for ek, _ in ENH_KEYS:
                row_vals.append(p['enh_counts'].get(ek, 0))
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
                'Enh.Damage', 'Enh.Discard', 'Enh.Power',
            ])
            for p in pool:
                writer.writerow([
                    p['house'],
                    canonical_text(p['title']),
                    canonical_text(p['copy_id']),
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
        'support_cards_skipped': sorted(set(support_cards_skipped)),
        'gigantic_support_pool': gigantic_support_pool,
        'manual_gigantic_supports': bool(definition['manual_gigantic_supports']),
        'manual_enhancements': use_manual_enhancements,
        'enh_totals': {key: int(value) for key, value in enh_totals.items()},
        'enhancement_inventory': enhancement_inventory,
        'enh_assigned': enh_assigned,
        'enh_unassigned': enh_unassigned,
        'enhancement_sources': enhancement_sources,
        'gigantic_count': gigantic_count,
        'linked_count': linked_count,
        'output_md': str(output_md),
        'log_file': str(log_file),
        'stats_csv': str(stats_csv_path) if stats_csv_path else None,
    }


def main():
    load_local_env()
    cards_dir = os.environ.get('CUBEFORGE_CARDS_DIR', str(CARD_IMAGES_DIR))
    cards_txt = os.environ.get('CUBEFORGE_CARD_LIST')
    if cards_txt is None and DEFAULT_CUBE_LIST is not None:
        cards_txt = str(DEFAULT_CUBE_LIST)
    cards_json = os.environ.get('CUBEFORGE_CARDS_JSON', str(CARD_DATA_PATH))
    output_md = os.environ.get('CUBEFORGE_CUBE_OUTPUT', str(DEFAULT_CUBE_OUTPUT))
    log_file = os.environ.get('CUBEFORGE_LOG_OUTPUT', str(LOG_DIR / 'cube-generator.log'))
    stats_csv = os.environ.get('CUBEFORGE_STATS_CSV', str(DEFAULT_CUBE_OUTPUT.with_suffix('.csv')))
    enable_enhancements = os.environ.get('CUBEFORGE_ENABLE_ENHANCEMENTS', '1') == '1'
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
