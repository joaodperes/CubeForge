"""Generate a CubeForge cube markdown table, generation log, and stats CSV."""
from __future__ import annotations

from collections import Counter, defaultdict
import csv
import json
from math import floor, isfinite
import os
from pathlib import Path
import random
import secrets
from urllib.parse import quote
import requests

from .cube_definition import read_cube_definition
from .mechanics import (
    HOUSE_ENHANCEMENT_KEY,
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


def _resolve_house_enhancement_count(spec, eligible_count: int) -> int:
    """Convert a rate (0 < x < 1) or whole-number count into a target count."""
    if spec is None or spec == '' or spec == 0 or spec == '0':
        return 0
    value = float(str(spec).replace(',', '.'))
    if not isfinite(value) or value < 0:
        raise ValueError('House-enhancement rate must be a finite non-negative number or whole-number count.')
    if value == 0:
        return 0
    if value < 1.0:
        return max(1, int(floor(eligible_count * value + 0.5))) if eligible_count else 0
    if not value.is_integer():
        raise ValueError('House-enhancement counts of one or greater must be whole numbers.')
    return int(value)


def _assign_copy_houses(
    title_counter: Counter,
    json_map: dict,
    seed: int | None,
    house_assignments: dict[str, list[str | None]] | None = None,
    as_designed: bool = False,
) -> tuple[dict[str, list[str]], list[str], Counter]:
    """Assign exactly one eligible house to each physical card copy.

    Single-house cards define the active house set. Flexible cards are constrained to
    those active houses when possible, so a printing in an unrelated house cannot
    silently expand a curated recipe. Randomized mode balances copies with a seeded
    tie-break; as-designed mode honors per-copy ``House=...`` annotations and fills
    unannotated copies deterministically in metadata order.
    """
    ordered_titles = list(title_counter)
    house_assignments = house_assignments or {}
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
            if candidates[0] not in houses_in_cube:
                houses_in_cube.append(candidates[0])

    if as_designed:
        for title in ordered_titles:
            card = json_map.get(title)
            if not card or card.get('token', False):
                continue
            for house in house_assignments.get(title, []):
                if house and house not in houses_in_cube:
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
    eligible_by_title: dict[str, list[str]] = {}
    for title in ordered_titles:
        card = json_map.get(title)
        if not card:
            continue
        candidates = candidates_by_title.get(title, ['Unknown'])
        eligible = [house for house in candidates if house in active_houses]
        if not eligible:
            # For unusual custom lists with no shared house, preserve metadata choices.
            eligible = [house for house in candidates if house != 'Unknown'] or ['Unknown']
            for house in eligible:
                if house != 'Unknown' and house not in active_houses:
                    active_houses.add(house)
                    houses_in_cube.append(house)
        eligible_by_title[title] = eligible

    assignments: dict[str, list[str]] = {}
    assignment_rng = random.Random(int(seed) if seed is not None else None)

    if as_designed:
        for title in ordered_titles:
            card = json_map.get(title)
            if not card:
                continue
            eligible = eligible_by_title.get(title, ['Unknown'])
            explicit = house_assignments.get(title, [])
            assigned: list[str] = []
            for copy_index in range(title_counter[title]):
                house = explicit[copy_index] if copy_index < len(explicit) else None
                if house and house not in eligible:
                    raise ValueError(
                        f'House={house!r} on {title!r} is not eligible for this cube copy; '
                        f'eligible houses are {eligible}.'
                    )
                if not house:
                    least_loaded = min(house_load[option] for option in eligible)
                    house = next(option for option in eligible if house_load[option] == least_loaded)
                assigned.append(house)
                if house != 'Unknown' and not card.get('token', False):
                    house_load[house] += 1
            assignments[title] = assigned
    else:
        flexible: list[tuple[int, str, int, list[str]]] = []
        for title_index, title in enumerate(ordered_titles):
            card = json_map.get(title)
            if not card:
                continue
            eligible = eligible_by_title.get(title, ['Unknown'])
            copies = title_counter[title]
            if len(eligible) == 1:
                assignments[title] = [eligible[0]] * copies
                if eligible[0] != 'Unknown' and not card.get('token', False):
                    house_load[eligible[0]] += copies
            else:
                flexible.append((len(eligible), title, title_index, eligible))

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
    as_designed: bool = True,
    house_enhancement_rate: float | int | None = None,
    manual_enhancements: bool | None = None,
    manual_gigantic_supports: bool | None = None,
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
    effective_seed = int(seed) if seed is not None else secrets.randbits(32)
    definition = read_cube_definition(cards_txt, cards=cards)
    has_manual_entries = bool(definition['manual_enhancements'])
    if manual_enhancements is True and not has_manual_entries:
        raise ValueError(
            f'{cards_txt} has no manual enhancement assignments. Add "# @manual-enhancements" '
            'and per-copy annotations such as "Card Name | Enh.Draw=1".'
        )
    # ``manual_enhancements`` remains as a compatibility override for callers that
    # only want to choose the standard-icon mode. Studio and Lab use the unified
    # ``as_designed`` mode for every variable component.
    use_manual_enhancements = (
        bool(manual_enhancements)
        if manual_enhancements is not None
        else bool(as_designed and has_manual_entries)
    )
    has_manual_support_entries = bool(definition['manual_gigantic_supports'])
    use_manual_gigantic_supports = bool(as_designed and has_manual_support_entries)
    require_manual_support_assignments = bool(
        as_designed and definition.get('require_manual_gigantic_supports', False)
    )
    if manual_gigantic_supports is not None:
        use_manual_gigantic_supports = bool(manual_gigantic_supports and has_manual_support_entries)
        require_manual_support_assignments = bool(manual_gigantic_supports)
        if manual_gigantic_supports and not has_manual_support_entries:
            raise ValueError(
                f'{cards_txt} has no GiganticSupport=Title annotations to use as manual assignments.'
            )
    selected_house_enhancement_rate = (
        definition['house_enhancement_rate']
        if house_enhancement_rate is None else house_enhancement_rate
    )
    try:
        selected_house_enhancement_rate = float(
            str(selected_house_enhancement_rate).replace(',', '.')
        )
    except (TypeError, ValueError) as exc:
        raise ValueError('House-enhancement rate must be a non-negative number or count.') from exc
    if not isfinite(selected_house_enhancement_rate) or selected_house_enhancement_rate < 0:
        raise ValueError('House-enhancement rate must be finite and non-negative.')
    if selected_house_enhancement_rate >= 1 and not selected_house_enhancement_rate.is_integer():
        raise ValueError('House-enhancement counts of one or greater must be whole numbers.')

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
    manual_house_enhancement_by_title: dict[str, list[str | None]] = defaultdict(list)
    manual_house_by_title: dict[str, list[str | None]] = defaultdict(list)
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

        card = json_map[resolved_title]
        assigned_house = recipe_entry.get('house')
        resolved_house = None
        if assigned_house:
            house_options = _candidate_houses(card)
            resolved_house = next(
                (house for house in house_options if house.casefold() == assigned_house.casefold()),
                None,
            )
            if resolved_house is None:
                raise ValueError(
                    f'House={assigned_house!r} on {display_text(requested)!r} is not one of its metadata houses: '
                    f'{house_options}.'
                )

        support_title = recipe_entry.get('gigantic_support')
        resolved_support = None
        if support_title:
            if normalized_title(support_title) not in support_keys:
                raise ValueError(
                    f'GiganticSupport={display_text(support_title)!r} on {display_text(requested)!r} is not in this recipe\'s '
                    'declared Gigantic support pool.'
                )
            if not is_gigantic_card(card):
                raise ValueError(
                    f'GiganticSupport can only be assigned to a Gigantic card; {display_text(requested)!r} is not one.'
                )
            resolved_support = resolve_metadata_title(support_title, 'Gigantic support assignment')

        title_counter[resolved_title] += 1
        manual_by_title[resolved_title].append(recipe_entry.get('enhancements'))
        manual_house_enhancement_by_title[resolved_title].append(
            recipe_entry.get('house_enhancement')
        )
        manual_house_by_title[resolved_title].append(resolved_house)
        manual_support_by_title[resolved_title].append(resolved_support)

    if require_manual_support_assignments:
        for title, copies in title_counter.items():
            if not is_gigantic_card(json_map[title]):
                continue
            assignments = manual_support_by_title.get(title, [])
            if len(assignments) != copies or any(not assignment for assignment in assignments):
                raise ValueError(
                    f'As-designed Gigantic-support mode needs one GiganticSupport=Title assignment '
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
        title_counter,
        json_map,
        effective_seed,
        house_assignments=manual_house_by_title,
        as_designed=as_designed,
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
    support_rng = random.Random(effective_seed ^ 0xD1B54A32D192ED03)
    house_enhancement_rng = random.Random(effective_seed ^ 0x94D049BB133111EB)

    for title, copies in title_counter.items():
        card = json_map.get(title)
        if not card:
            continue

        amber_val = safe_int(card.get('amber', 0), 0)
        is_token = _truthy_flag(card.get('token', False))
        is_gigantic = is_gigantic_card(card)
        card_type = str(card.get('cardType') or '')
        rarity = primary_rarity(card)

        # Ordinary companions are global rules; Gigantic supports are selected from
        # this recipe's local pool below, under the same assignment mode as the other
        # variable cube components.
        raw_companions = linked_registry.get(title, [])
        base_linked_companions = [companion for companion in raw_companions if companion in json_map]

        copy_stem = sanitize_filename(title)
        house_options = _candidate_houses(card)
        assignment_houses = [house for house in house_options if house in houses_in_cube]
        if not assignment_houses:
            assignment_houses = [house for house in house_options if house != 'Unknown'] or ['Unknown']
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
            safe_name = sanitize_filename(title)
            allow_shared_fallback = (
                not is_house_scoped_image_url(card.get('cardTitleUrl'))
                or requires_house_icon_overlay(card)
            )
            image_variants = {}
            for variant_house in assignment_houses:
                variant_name = f'{safe_name}.png'
                variant_path = f'{variant_house}/{variant_name}'
                variant_image_house = variant_house
                variant_url = card_image_url_for_house(card.get('cardTitleUrl'), variant_house)
                variant_art = resolve_card_image_path(
                    cards_dir,
                    variant_house,
                    title,
                    candidate_houses=house_options,
                    allow_candidate_houses=allow_shared_fallback,
                )
                if variant_art is not None:
                    try:
                        variant_path = variant_art.relative_to(cards_dir).as_posix()
                        variant_name = variant_art.name
                        variant_image_house = (
                            Path(variant_path).parts[0] if Path(variant_path).parts else variant_house
                        )
                    except ValueError:
                        pass
                image_variants[variant_house] = {
                    'img_name': variant_name,
                    'img_path': variant_path,
                    'image_house': variant_image_house,
                    'img_url': variant_url,
                }

            selected_image = image_variants.get(house) or {
                'img_name': f'{safe_name}.png',
                'img_path': f'{house}/{safe_name}.png',
                'image_house': house,
                'img_url': card_image_url_for_house(card.get('cardTitleUrl'), house),
            }
            img_name = selected_image['img_name']
            relative_img_path = selected_image['img_path']
            image_house = selected_image['image_house']
            image_url_for_house = selected_image['img_url']

            # A printed aember and a House pip both consume one of the five bonus-icon slots.
            max_enh = max(0, 5 - amber_val)
            enhancement_counts = {ek: 0 for ek, _ in ENH_KEYS}
            recipe_assignments = manual_by_title.get(title, [])
            specified = recipe_assignments[i] if i < len(recipe_assignments) else None
            if use_manual_enhancements and specified:
                key_by_label = {label: key for key, label in ENH_KEYS}
                requested_counts = {
                    key_by_label[label]: int(count)
                    for label, count in specified.items()
                }
                if any(requested_counts.values()) and is_token:
                    raise ValueError(f'Manual enhancements cannot be assigned to token card {display_text(title)!r}.')
                if requested_counts.get('extraCardInfo.enhancementPower', 0) and card_type.casefold() != 'creature':
                    raise ValueError(f'Manual Power Counter pips can only be assigned to creatures ({display_text(title)!r}).')
                if enable_enhancements:
                    enhancement_counts.update(requested_counts)

            house_enhancement = ''
            house_enhancement_specs = manual_house_enhancement_by_title.get(title, [])
            specified_house_enhancement = (
                house_enhancement_specs[i] if i < len(house_enhancement_specs) else None
            )
            if as_designed and specified_house_enhancement:
                resolved_target = next(
                    (candidate for candidate in houses_in_cube
                     if candidate.casefold() == specified_house_enhancement.casefold()),
                    None,
                )
                if resolved_target is None:
                    raise ValueError(
                        f'Enh.House={specified_house_enhancement!r} on {display_text(title)!r} '
                        f'must target a house represented in this cube: {houses_in_cube}.'
                    )
                if resolved_target == house:
                    raise ValueError(
                        f'Enh.House on {display_text(title)!r} must name a different house from its assigned house.'
                    )
                if is_token:
                    raise ValueError(f'House enhancements cannot be assigned to token card {display_text(title)!r}.')
                if enable_enhancements:
                    house_enhancement = resolved_target

            assigned_icon_total = sum(enhancement_counts.values()) + bool(house_enhancement)
            if assigned_icon_total > max_enh:
                raise ValueError(
                    f'Manual enhancements on {display_text(title)!r} copy {i + 1} total '
                    f'{assigned_icon_total}, exceeding the five-icon limit after {amber_val} printed aember.'
                )

            copy_linked_companions = list(base_linked_companions)
            support_assignments = manual_support_by_title.get(title, [])
            assigned_support = support_assignments[i] if i < len(support_assignments) else None
            if use_manual_gigantic_supports and assigned_support:
                selected_support = assigned_support
            elif is_gigantic and gigantic_support_pool:
                available_supports = [
                    support for support in gigantic_support_pool
                    if all(normalized_title(existing) != normalized_title(support)
                           for existing in copy_linked_companions)
                ]
                selected_support = support_rng.choice(available_supports) if available_supports else None
            else:
                selected_support = None
            if selected_support:
                if any(normalized_title(existing) == normalized_title(selected_support)
                       for existing in copy_linked_companions):
                    if as_designed:
                        raise ValueError(
                            f'{display_text(selected_support)!r} is assigned as both an ordinary linked companion '
                            f'and a Gigantic support for {display_text(title)!r}.'
                        )
                else:
                    copy_linked_companions.append(selected_support)

            entry = {
                'house': house,
                'house_options': list(house_options),
                'assignment_houses': list(assignment_houses),
                'is_maverick': is_maverick,
                'is_generic': is_generic,
                'always_show_house_badge': requires_house_icon_overlay(card),
                'title': title,
                'card_type': card_type,
                'copy_id': f'{house}:{copy_stem}:{i + 1}',
                'copy_index': i + 1,
                'img_name': img_name,
                'img_path': relative_img_path,
                'image_house': image_house,
                'image_variants': image_variants,
                'is_token': 'Yes' if is_token else '',
                'is_gigantic': 'Yes' if is_gigantic else '',
                'rarity': rarity,
                'linked_cards': list(copy_linked_companions),
                'amber': amber_val,
                'max_enh': max_enh,
                'current_enh_total': assigned_icon_total,
                'enh_counts': enhancement_counts,
                'enh_house': house_enhancement,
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

    house_enhancement_target = 0
    house_enhancements_assigned = 0
    if as_designed:
        house_enhancements_assigned = sum(bool(card_copy['enh_house']) for card_copy in pool)
        house_enhancement_target = house_enhancements_assigned
    elif enable_enhancements and len(houses_in_cube) >= 2:
        house_enhancement_target = _resolve_house_enhancement_count(
            selected_house_enhancement_rate,
            sum(not card_copy['is_token'] for card_copy in pool),
        )
        for _ in range(house_enhancement_target):
            eligible = [
                index for index, card_copy in enumerate(pool)
                if not card_copy['is_token']
                and not card_copy['enh_house']
                and card_copy['current_enh_total'] < card_copy['max_enh']
                and any(house != card_copy['house'] for house in houses_in_cube)
            ]
            if not eligible:
                break
            index = house_enhancement_rng.choice(eligible)
            card_copy = pool[index]
            target_houses = [house for house in houses_in_cube if house != card_copy['house']]
            if not target_houses:
                continue
            card_copy['enh_house'] = house_enhancement_rng.choice(target_houses)
            card_copy['current_enh_total'] += 1
            house_enhancements_assigned += 1

    house_enhancements_unassigned = max(
        0, house_enhancement_target - house_enhancements_assigned,
    )
    log_lines.append(f'Built pool with {len(pool)} copies (one per card copy).')
    if houses_in_cube:
        log_lines.append(
            'Assigned non-token copies by house: '
            + ', '.join(f'{house}={assigned_house_counts[house]}' for house in houses_in_cube)
        )
    assignment_mode_label = 'as-designed' if as_designed else 'randomized'
    log_lines.append(f'Variable-component assignment mode: {assignment_mode_label} (seed={effective_seed}).')
    log_lines.append(
        f'House Enhancements assigned: {house_enhancements_assigned}/{house_enhancement_target} '
        f'(rate/count={selected_house_enhancement_rate:g}).'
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
        log_lines.append('Standard enhancement assignment mode: as-designed per-copy recipe assignments.')
        enh_totals = Counter({ek: 0 for ek, _label in ENH_KEYS})
        for card_copy in pool:
            for ek, _label in ENH_KEYS:
                enh_totals[ek] += int(card_copy['enh_counts'].get(ek, 0) or 0)
        enh_assigned = {ek: int(enh_totals[ek]) for ek, _label in ENH_KEYS}
        enh_unassigned = {ek: 0 for ek, _label in ENH_KEYS}
        for ek, label in ENH_KEYS:
            log_lines.append(f'Manually assigned {enh_assigned[ek]} of {label}.')
    else:
        log_lines.append('Standard enhancement assignment mode: seeded randomized distribution.')
        enhancement_rng = random.Random(effective_seed)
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
                idx = enhancement_rng.choice(eligible)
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
                'Enh.Damage', 'Enh.Discard', 'Enh.Power', HOUSE_ENHANCEMENT_KEY,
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
        'support_cards_skipped': sorted(set(support_cards_skipped)),
        'gigantic_support_pool': gigantic_support_pool,
        'manual_gigantic_supports': use_manual_gigantic_supports,
        'manual_enhancements': use_manual_enhancements,
        'as_designed': bool(as_designed),
        'seed': effective_seed,
        'houses_in_cube': list(houses_in_cube),
        'house_enhancement_rate': selected_house_enhancement_rate,
        'house_enhancement_target': house_enhancement_target,
        'house_enhancements_assigned': house_enhancements_assigned,
        'house_enhancements_unassigned': house_enhancements_unassigned,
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
    assignment_mode = os.environ.get('CUBEFORGE_ASSIGNMENT_MODE', 'as-designed').strip().casefold()
    if assignment_mode not in {'as-designed', 'randomized'}:
        raise SystemExit('CUBEFORGE_ASSIGNMENT_MODE must be "as-designed" or "randomized".')
    default_output = DEFAULT_CUBE_OUTPUT
    if assignment_mode == 'randomized':
        stem = default_output.stem
        if stem.endswith('-as-designed'):
            stem = stem[:-len('-as-designed')]
        default_output = default_output.with_name(f'{stem}-randomized{default_output.suffix}')
    output_md = os.environ.get('CUBEFORGE_CUBE_OUTPUT', str(default_output))
    log_file = os.environ.get('CUBEFORGE_LOG_OUTPUT', str(LOG_DIR / 'cube-generator.log'))
    stats_csv = os.environ.get('CUBEFORGE_STATS_CSV', str(Path(output_md).with_suffix('.csv')))
    enable_enhancements = os.environ.get('CUBEFORGE_ENABLE_ENHANCEMENTS', '1') == '1'
    linked_cards_path = os.environ.get('CUBEFORGE_LINKED_CARDS')
    seed_raw = os.environ.get('CUBEFORGE_SEED')
    seed = int(seed_raw) if seed_raw is not None and seed_raw != '' else None
    house_enhancement_rate = os.environ.get('CUBEFORGE_HOUSE_ENHANCEMENT_RATE')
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
            as_designed=assignment_mode == 'as-designed',
            house_enhancement_rate=house_enhancement_rate,
        )
    except (FileNotFoundError, ValueError) as exc:
        raise SystemExit(str(exc)) from exc

    print(
        f"Done — wrote {result['output_md']} and log to {result['log_file']}. "
        f"(SKIP_IMAGE_DOWNLOAD={'yes' if skip_images else 'no'})"
    )


if __name__ == '__main__':
    main()
