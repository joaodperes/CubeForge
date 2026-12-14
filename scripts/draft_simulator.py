"""CubeForge cube parser, enhancement/expansion-aware bot AI, and headless draft simulator."""
from __future__ import annotations

from collections import Counter, defaultdict
import json
import os
from pathlib import Path
import random
from urllib.parse import unquote
from uuid import uuid4

from .deckbuilding import auto_build_best_deck
from .mechanics import (
    ENHANCEMENT_KEYS,
    HOUSE_ENHANCEMENT_KEY,
    assign_random_gigantic_supports,
    canonical_text,
    card_deck_slots,
    display_text,
    is_gigantic_card,
    parse_linked_cards_field,
)
from .paths import (
    CARD_DATA_PATH,
    DEFAULT_CUBE_OUTPUT,
    GENERATED_BOT_PICKS_DIR,
    ensure_runtime_dirs,
    load_local_env,
)

load_local_env()

# Configuration
PACK_SIZE = 10
NUM_ROUNDS = 6
DEFAULT_NUM_PLAYERS = 3
CUBE_MD_PATH = Path(os.environ.get('CUBEFORGE_CUBE_PATH', str(DEFAULT_CUBE_OUTPUT)))
CARDS_JSON_PATH = Path(os.environ.get('CUBEFORGE_CARDS_JSON', str(CARD_DATA_PATH)))
_BOT_LOGS: list[list[dict]] = []

# Draft goals (used for evaluating picks)
TARGET_STATS = {
    'amberControl': 10.0,
    'expectedAmber': 18.0,
    'artifactControl': 1.0,
    'creatureControl': 12.0,
}

# The AERC goals describe a barely-functional deck, not a ceiling: past the goal a
# card's stats keep counting at this reduced floor so clearly strong decks (and
# clearly strong cards) are still valued for surplus output.
BEYOND_GOAL_RATE = 0.04

# A real drafter changes direction when a card is good enough. A candidate this
# much stronger than the best committed (in-house) option in the same pack gets
# full house weight instead of the off-house penalty, provided it still fits in
# the house's remaining deck slots.
HOUSE_PIVOT_RATIO = 1.5
HOUSE_PIVOT_WEIGHT = 1.0


def initialize_bot_logs(num_players: int):
    global _BOT_LOGS
    _BOT_LOGS = [[] for _ in range(num_players)]


def get_bot_logs() -> list[list[dict]]:
    if not _BOT_LOGS:
        raise RuntimeError('BOT_LOGS not initialized.')
    return _BOT_LOGS


def parse_float(val) -> float:
    if val is None:
        return 0.0
    try:
        if isinstance(val, (int, float)):
            return float(val)
        return float(str(val).replace(',', '.'))
    except Exception:
        return 0.0


def safe_int(val, default: int = 0) -> int:
    if val is None or val == '':
        return default
    try:
        if isinstance(val, int) and not isinstance(val, bool):
            return val
        return int(float(str(val).replace(',', '.')))
    except Exception:
        return default


def title_for(item) -> str:
    """Return the canonical card title used by draft data and stats lookups."""
    if isinstance(item, dict):
        title = item.get('CardTitle') or item.get('cardTitle') or ''
    else:
        title = item
    return canonical_text(title)


def _remove_card_instance(pack: list, chosen) -> None:
    """Remove the exact card object from pack (falling back to CopyId/equality)."""
    for idx, item in enumerate(pack):
        if item is chosen:
            pack.pop(idx)
            return
    if isinstance(chosen, dict) and chosen.get('CopyId'):
        cid = chosen['CopyId']
        for idx, item in enumerate(pack):
            if isinstance(item, dict) and item.get('CopyId') == cid:
                pack.pop(idx)
                return
    pack.remove(chosen)


def load_cube_md(md_path) -> list[dict]:
    """Parse a cube.md table produced by cube_generator.py.

    Returns per-copy dicts; header order is flexible and newer mechanics columns
    (Is Gigantic, Rarity, Linked Cards) remain optional for older cube tables.
    """
    if not os.path.exists(md_path):
        raise FileNotFoundError(md_path)

    with open(md_path, 'r', encoding='utf-8') as f:
        lines = [line.rstrip('\n') for line in f]

    headers: list[str] = []
    header_idx = None
    for i, line in enumerate(lines):
        if line.startswith('|') and '---' not in line:
            parts = [p.strip() for p in line.strip().split('|')[1:-1]]
            headers = parts
            header_idx = i
            break

    if not headers or header_idx is None:
        raise ValueError('Could not find header row in cube.md')

    cards: list[dict] = []
    for line in lines[header_idx + 2:]:
        if not line.startswith('|'):
            continue
        parts = [p.strip() for p in line.strip().split('|')[1:-1]]
        if len(parts) < len(headers):
            continue
        row = dict(zip(headers, parts))

        if row.get(headers[0], '').lower() in ('', '---'):
            continue

        img_link = row.get('Image Link', '') or row.get('Image', '') or ''
        if '(' in img_link and ')' in img_link:
            start = img_link.find('(') + 1
            end = img_link.find(')', start)
            img_path = img_link[start:end]
        else:
            img_path = img_link
        if img_path:
            img_path = unquote(img_path)
            local_image = Path(img_path)
            if not local_image.is_absolute():
                local_image = Path(md_path).resolve().parent / local_image
            if local_image.is_file():
                img_path = str(local_image.resolve())

        linked_raw = row.get('Linked Cards', row.get('LinkedCards', ''))

        cc = {
            'House': row.get('House', ''),
            'CardTitle': row.get('CardTitle', row.get('Card', '')),
            'CopyId': row.get('CopyId', f'legacy-{len(cards) + 1}'),
            'ImageLink': img_path,
            'IsToken': (row.get('Is Token', row.get('IsToken', '')).strip().lower() == 'yes'),
            'IsGigantic': (row.get('Is Gigantic', row.get('IsGigantic', '')).strip().lower() == 'yes'),
            'Rarity': row.get('Rarity', '').strip(),
            'LinkedCards': parse_linked_cards_field(linked_raw),
            'AmberControl': parse_float(row.get('AmberControl', row.get('extraCardInfo.amberControl', ''))),
            'ExpectedAmber': parse_float(row.get('ExpectedAmber', row.get('extraCardInfo.expectedAmber', ''))),
            'ArtifactControl': parse_float(row.get('ArtifactControl', row.get('extraCardInfo.artifactControl', ''))),
            'CreatureControl': parse_float(row.get('CreatureControl', row.get('extraCardInfo.creatureControl', ''))),
            'Efficiency': parse_float(row.get('Efficiency', row.get('extraCardInfo.efficiency', ''))),
            'Recursion': parse_float(row.get('Recursion', row.get('extraCardInfo.recursion', ''))),
            'Amber': safe_int(row.get('Amber', row.get('amber', 0)), 0),
            'Enh.Amber': safe_int(row.get('Enh.Amber', row.get('extraCardInfo.enhancementAmber', 0)), 0),
            'Enh.Capture': safe_int(row.get('Enh.Capture', row.get('extraCardInfo.enhancementCapture', 0)), 0),
            'Enh.Draw': safe_int(row.get('Enh.Draw', row.get('extraCardInfo.enhancementDraw', 0)), 0),
            'Enh.Damage': safe_int(row.get('Enh.Damage', row.get('extraCardInfo.enhancementDamage', 0)), 0),
            'Enh.Discard': safe_int(row.get('Enh.Discard', row.get('extraCardInfo.enhancementDiscard', 0)), 0),
            'Enh.Power': safe_int(
                row.get('Enh.Power', row.get('Enh.PowerCounter', row.get(
                    'extraCardInfo.enhancementPower',
                    row.get('extraCardInfo.enhancementPowerCounter', 0),
                ))),
                0,
            ),
            HOUSE_ENHANCEMENT_KEY: str(
                row.get(HOUSE_ENHANCEMENT_KEY, row.get('HouseEnhancement', '')) or ''
            ).strip(),
        }
        cards.append(cc)
    return cards


def build_card_pool(cards: list[dict]) -> tuple[list[dict], dict]:
    """Filter out tokens and return draftable card-copy dicts + compatibility dict."""
    pool = [c for c in cards if not c.get('IsToken')]
    return pool, {}


def load_card_stats_from_json(json_path) -> tuple[dict, dict]:
    with open(json_path, 'r', encoding='utf-8') as f:
        data = json.load(f)

    stats = {}
    house_map = {}

    for entry in data:
        title = entry.get('cardTitle')
        if not title:
            continue

        house_list = entry.get('houses', []) or entry.get('house', [])
        house = (
            house_list[0]
            if isinstance(house_list, list) and house_list
            else (house_list if isinstance(house_list, str) else None)
        )

        def gf(key, default=0):
            if key in entry and entry[key] not in (None, ''):
                return entry[key]
            extra = entry.get('extraCardInfo', {}) or {}
            if key in extra:
                return extra[key]
            dotted = f'extraCardInfo.{key}'
            if dotted in entry:
                return entry[dotted]
            return default

        traits = entry.get('extraCardInfo.traits', entry.get('traits', [])) or []
        synergies = entry.get('extraCardInfo.synergies', entry.get('synergies', [])) or []

        stats[title] = {
            'amberControl': parse_float(gf('amberControl', 0.0)),
            'expectedAmber': parse_float(gf('expectedAmber', 0.0)),
            'artifactControl': parse_float(gf('artifactControl', 0.0)),
            'creatureControl': parse_float(gf('creatureControl', 0.0)),
            'efficiency': parse_float(gf('efficiency', 0.0)),
            'recursion': parse_float(gf('recursion', 0.0)),
            'aercScore': parse_float(gf('aercScore', 0.0)),
            'cardType': entry.get('cardType', ''),
            'power': safe_int(entry.get('power', 0), 0),
            'armor': safe_int(entry.get('armor', 0), 0),
            'amber': safe_int(entry.get('amber', 0), 0),
            'cardText': entry.get('cardText', '') or '',
            'big': bool(entry.get('big', False)),
            'traits': traits,
            'synergies': synergies,
            'comboWith': entry.get('comboWith', []),
            'house': house,
        }
        ascii_title = display_text(title)
        if ascii_title != title:
            stats[ascii_title] = stats[title]

        if house:
            house_map[title] = house
            if ascii_title != title:
                house_map[ascii_title] = house

    return stats, house_map


def enhancement_score(
    candidate,
    current_stats: dict | None = None,
    top_houses: list[str] | None = None,
) -> float:
    """Marginal value of the finite bonus icons assigned to this card copy.

    These are heuristic weights for drafting, not official AERC values.
    Printed amber is already reflected in the normal card statistics.
    """
    if not isinstance(candidate, dict):
        return 0.0
    current_stats = current_stats or {}
    want_amber = current_stats.get('amberControl', 0.0) < TARGET_STATS['amberControl']
    want_control = current_stats.get('creatureControl', 0.0) < TARGET_STATS['creatureControl']
    weights = {
        'Enh.Amber': 0.90,
        'Enh.Capture': 0.48 if want_amber else 0.30,
        'Enh.Draw': 0.65,
        'Enh.Damage': 0.50 if want_control else 0.32,
        'Enh.Discard': 0.55,
        'Enh.Power': 0.50 if want_control else 0.34,
    }
    score = sum(
        weights[key] * max(0, safe_int(candidate.get(key, 0)))
        for key in weights
    )
    house_enhancement = str(candidate.get(HOUSE_ENHANCEMENT_KEY) or '').strip()
    if house_enhancement:
        score += 1.15 if house_enhancement in (top_houses or []) else 0.45
    return score


def _apply_house_weight(raw_score: float, house_weight: float) -> float:
    """Apply house commitment weight monotonically for both positive and negative scores.

    Prevents the sign-inversion bug where multiplying a negative raw score by a
    low off-house penalty (< 1) made a bad 4th-house card outrank a bad in-house card.
    """
    tie_bias = (house_weight - 1.0) * 0.05
    if raw_score >= 0.0:
        return raw_score * house_weight + tie_bias
    return raw_score / max(house_weight, 0.1) + tie_bias


def _synergy_matches(condition: str, card_house: str, related_houses: set[str]) -> bool:
    if not related_houses:
        return False
    if condition == 'house':
        return card_house in related_houses
    if condition == 'outOfHouse':
        return any(other != card_house for other in related_houses)
    return True


def bot_pick(pack, picked_cards, stats, house_map, bot_index: int):
    """Choose a card by AERC value, unique enhancements, two-way synergies, mechanics, and house needs."""
    if not pack:
        raise ValueError('Cannot pick from an empty pack')

    house_counts: dict[str, int] = {}
    house_slot_counts: dict[str, int] = {}
    picked_trait_houses: dict[str, set[str]] = {}
    picked_synergy_rules: list[tuple[str, str, str, float]] = []
    picked_titles: set[str] = set()

    for picked in picked_cards:
        title = title_for(picked)
        picked_titles.add(title)
        house = (picked.get('House') if isinstance(picked, dict) else None) or house_map.get(title)
        slots = card_deck_slots(picked) if isinstance(picked, dict) else 1
        if house:
            house_counts[house] = house_counts.get(house, 0) + 1
            house_slot_counts[house] = house_slot_counts.get(house, 0) + slots
        prof = stats.get(title, {})
        for item in prof.get('traits', []):
            trait = item.get('trait') if isinstance(item, dict) else item
            if trait and house:
                picked_trait_houses.setdefault(trait, set()).add(house)
        for item in prof.get('synergies', []):
            if isinstance(item, dict) and item.get('trait') and house:
                picked_synergy_rules.append((
                    house,
                    item['trait'],
                    item.get('house', 'anyHouse'),
                    parse_float(item.get('rating', 0.0)),
                ))

    # Estimate final-deck contributions: ignore slots beyond the first 12 per top house.
    current_stats = {key: 0.0 for key in TARGET_STATS}
    used_slots: dict[str, int] = {}
    top_houses = sorted(house_slot_counts, key=house_slot_counts.get, reverse=True)[:3]
    for picked in picked_cards:
        title = title_for(picked)
        house = (picked.get('House') if isinstance(picked, dict) else None) or house_map.get(title)
        if house not in top_houses or used_slots.get(house, 0) >= 12:
            continue
        used_slots[house] = used_slots.get(house, 0) + (card_deck_slots(picked) if isinstance(picked, dict) else 1)
        for key in TARGET_STATS:
            current_stats[key] += parse_float(stats.get(title, {}).get(key, 0.0))

    picks_so_far = len(picked_cards)
    # Smoothly ramp commitment from Pack 1 exploration (0.65) to late-draft lock-in (0.25)
    if picks_so_far < 8:
        fourth_house_weight = 0.65
    elif picks_so_far < 16:
        fourth_house_weight = 0.42
    else:
        fourth_house_weight = 0.25

    candidates = []
    for candidate in pack:
        title = title_for(candidate)
        profile = stats.get(title, {})
        house = (candidate.get('House') if isinstance(candidate, dict) else None) or house_map.get(title)
        if not profile or not house:
            candidates.append({
                'candidate': candidate,
                'raw': float('-inf'),
                'weight': 1.0,
                'fits': True,
                'details': {},
            })
            continue

        # 1) Two-way synergy evaluation (scaled by 0.30 so it complements rather than swamps AERC)
        synergy_raw = 0.0
        for item in profile.get('synergies', []):
            if not isinstance(item, dict):
                continue
            trait = item.get('trait')
            if not trait:
                continue
            related_houses = picked_trait_houses.get(trait, set())
            if _synergy_matches(item.get('house', 'anyHouse'), house, related_houses):
                synergy_raw += parse_float(item.get('rating', 0.0))

        cand_traits = {
            (t.get('trait') if isinstance(t, dict) else t)
            for t in profile.get('traits', [])
            if (t.get('trait') if isinstance(t, dict) else t)
        }
        if cand_traits:
            for p_house, p_trait, p_cond, p_rating in picked_synergy_rules:
                if p_trait in cand_traits and _synergy_matches(p_cond, p_house, {house}):
                    synergy_raw += 0.5 * p_rating
        synergy = 0.30 * synergy_raw

        # 2) Explicit combos (if present in custom datasets)
        combos = 0.0
        for item in profile.get('comboWith', []):
            combo_title = item.get('cardTitle', item.get('title', '')) if isinstance(item, dict) else item
            if combo_title in picked_titles:
                combos += 2.0
        for selected in picked_cards:
            selected_title = title_for(selected)
            for item in stats.get(selected_title, {}).get('comboWith', []):
                combo_title = item.get('cardTitle', item.get('title', '')) if isinstance(item, dict) else item
                if combo_title == title:
                    combos += 1.0

        # 3) House commitment weight (using effective deck slots, including Gigantics/linked)
        slot_count = house_slot_counts.get(house, 0)
        cand_slots = card_deck_slots(candidate) if isinstance(candidate, dict) else 1
        house_enhancement = (
            str(candidate.get(HOUSE_ENHANCEMENT_KEY) or '').strip()
            if isinstance(candidate, dict) else ''
        )

        if slot_count >= 12:
            house_weight = 0.30
        elif house in top_houses:
            # Boost commitment smoothly as a house approaches 12 slots, penalize slight overflow
            if slot_count + cand_slots > 12:
                house_weight = 0.65
            else:
                house_weight = 1.0 + min(slot_count, 11) * 0.045
        elif len(top_houses) >= 3:
            house_weight = fourth_house_weight
            if house_enhancement and house_enhancement in top_houses:
                house_weight = min(0.80, house_weight + 0.20)
        else:
            house_weight = 1.0

        # 4) AERC shortfall against the reference goals, plus a beyond-goal floor
        # so surplus stats keep counting once the deck is "good enough" on paper.
        stat_value = 0.0
        for key, goal in TARGET_STATS.items():
            value = parse_float(profile.get(key, 0.0))
            shortfall = max(0.0, goal - current_stats[key])
            stat_value += 0.1 * shortfall * value + BEYOND_GOAL_RATE * value
        stat_value += 0.10 * parse_float(profile.get('efficiency', 0.0))
        stat_value += 0.08 * parse_float(profile.get('recursion', 0.0))

        # 5) Finite standard bonus icons assigned from source-card inventory
        enhancements = enhancement_score(candidate, current_stats, top_houses)

        # 6) Special mechanics: Gigantics & Linked packages
        mechanics_bonus = 0.0
        if isinstance(candidate, dict) and is_gigantic_card(candidate):
            mechanics_bonus += 1.6 if slot_count + 2 <= 12 else -0.8
        linked_list = (
            parse_linked_cards_field(candidate.get('LinkedCards', candidate.get('linked_cards')))
            if isinstance(candidate, dict)
            else []
        )
        if linked_list:
            comp_value = 0.0
            for comp in linked_list:
                cprof = stats.get(comp, {})
                comp_value += (
                    parse_float(cprof.get('expectedAmber', 0.0))
                    + parse_float(cprof.get('amberControl', 0.0))
                    + parse_float(cprof.get('creatureControl', 0.0))
                ) * 0.25 + 0.35
            mechanics_bonus += comp_value if slot_count + cand_slots <= 12 else -0.5

        raw_score = stat_value + synergy + combos + enhancements + mechanics_bonus
        candidates.append({
            'candidate': candidate,
            'raw': raw_score,
            'weight': house_weight,
            'fits': slot_count + cand_slots <= 12,
            'details': {
                'base': round(stat_value, 3),
                'synergies': round(synergy, 3),
                'combos': round(combos, 3),
                'enhancements': round(enhancements, 3),
                'mechanics': round(mechanics_bonus, 3),
                'house_weight': round(house_weight, 3),
                'pivot': False,
            },
        })

    # House pivot: a card clearly stronger than the best committed option in this
    # pack earns full weight even outside the current houses, as a human drafter
    # would switch direction for a genuinely great card (deck slots permitting).
    committed_best_raw = max(
        (row['raw'] for row in candidates if row['weight'] >= 1.0 and row['raw'] > 0),
        default=None,
    )
    ranked = []
    for row in candidates:
        weight = row['weight']
        if (
            committed_best_raw is not None
            and row['raw'] > 0
            and weight < 1.0
            and row['fits']
            and row['raw'] >= HOUSE_PIVOT_RATIO * committed_best_raw
        ):
            weight = HOUSE_PIVOT_WEIGHT
            row['details']['pivot'] = True
        row['details']['house_weight'] = round(weight, 3)
        ranked.append((_apply_house_weight(row['raw'], weight), row['candidate'], row['details']))

    best_score, chosen, details = max(ranked, key=lambda row: row[0])
    if best_score == float('-inf'):
        chosen = random.choice(pack)
        best_score, details = None, {}

    get_bot_logs()[bot_index].append({
        'pick_num': len(picked_cards) + 1,
        'pack': [title_for(card) for card in pack],
        'picked_cards': [title_for(card) for card in picked_cards],
        'chosen_card': title_for(chosen),
        'copy_id': chosen.get('CopyId') if isinstance(chosen, dict) else None,
        'score': round(best_score, 4) if isinstance(best_score, (int, float)) else best_score,
        'score_breakdown': details,
        'house_counts': house_counts,
        'house_slot_counts': house_slot_counts,
        'current_stats': current_stats,
    })
    return chosen


def run_draft(
    card_pool: list[dict],
    house_map: dict,
    stats: dict,
    num_players: int,
    all_bots: bool = False,
    seed: int | None = None,
    gigantic_support_pool: list[str] | tuple[str, ...] | None = None,
    pack_size: int | None = None,
    num_rounds: int | None = None,
) -> list[list[dict]]:
    """Run a complete draft without mutating the caller's card_pool.

    ``pack_size`` (cards per pack) and ``num_rounds`` (packs per player) default
    to the classic 6 × 10 shape; pass a ruleset's values to customize them.
    """
    pack_size = PACK_SIZE if pack_size is None else int(pack_size)
    num_rounds = NUM_ROUNDS if num_rounds is None else int(num_rounds)
    if pack_size < 1 or num_rounds < 1:
        raise ValueError(
            f'Pack size and number of packs must be at least 1, got {pack_size} and {num_rounds}.'
        )
    if not _BOT_LOGS or len(_BOT_LOGS) != num_players:
        initialize_bot_logs(num_players)
    total_packs = num_players * num_rounds
    if len(card_pool) < total_packs * pack_size:
        raise ValueError(
            f'Not enough cards to run full draft: need {total_packs * pack_size}, have {len(card_pool)}.'
        )

    rng = random.Random(seed) if seed is not None else random
    pool_copy = list(card_pool)
    if gigantic_support_pool:
        support_rng = (
            random.Random(int(seed) ^ 0x9E3779B9)
            if seed is not None else random
        )
        pool_copy = assign_random_gigantic_supports(pool_copy, gigantic_support_pool, support_rng)
    rng.shuffle(pool_copy)
    packs = [[pool_copy.pop() for _ in range(pack_size)] for _ in range(total_packs)]
    players: list[list[dict]] = [[] for _ in range(num_players)]

    for round_index in range(num_rounds):
        round_packs = [packs[round_index * num_players + i] for i in range(num_players)]
        direction = 1 if round_index % 2 == 0 else -1

        for pick_num in range(pack_size):
            for i in range(num_players):
                current_index = (i + pick_num * direction) % num_players
                pack = round_packs[current_index]

                if i == 0 and not all_bots:
                    pick = rng.choice(pack)
                    _remove_card_instance(pack, pick)
                    players[i].append(pick)
                else:
                    pick = bot_pick(pack, players[i], stats, house_map, i)
                    _remove_card_instance(pack, pick)
                    players[i].append(pick)
    return players


def simulate_drafts(
    card_pool: list[dict],
    stats: dict,
    house_map: dict,
    num_players: int = 4,
    num_drafts: int = 10,
    base_seed: int = 42,
    gigantic_support_pool: list[str] | tuple[str, ...] | None = None,
    pack_size: int | None = None,
    num_rounds: int | None = None,
) -> dict:
    """Run multiple headless all-bot drafts and evaluate deck legality & balance metrics.

    ``pack_size`` and ``num_rounds`` follow the active draft ruleset; they default
    to the classic 6 × 10 shape.
    """
    house_pool_counts = Counter(c.get('House', 'Unknown') for c in card_pool)
    house_deck_appearances = Counter()
    house_pick_counts = Counter()
    card_deck_counts = Counter()
    aerc_totals = defaultdict(float)
    total_seats = 0
    legal_decks = 0
    total_tokens_used = 0
    total_enh_pips_in_decks = 0
    total_gigantics_in_decks = 0
    total_linked_in_decks = 0

    for d in range(num_drafts):
        initialize_bot_logs(num_players)
        players = run_draft(
            card_pool,
            house_map,
            stats,
            num_players=num_players,
            all_bots=True,
            seed=base_seed + d,
            gigantic_support_pool=gigantic_support_pool,
            pack_size=pack_size,
            num_rounds=num_rounds,
        )
        for picks in players:
            total_seats += 1
            for card in picks:
                house_pick_counts[card.get('House', 'Unknown')] += 1
            deck = auto_build_best_deck(picks, stats=stats)
            if deck is None:
                continue
            legal_decks += 1
            total_tokens_used += sum(deck['tokens_per_house'].values())
            total_gigantics_in_decks += deck.get('gigantic_count', 0)
            total_linked_in_decks += deck.get('linked_cards_added', 0)
            for h in deck['houses']:
                house_deck_appearances[h] += 1
            for entry in deck['cards']:
                if entry.get('is_token'):
                    continue
                if entry.get('half') == 'bottom':
                    continue
                title = entry.get('gigantic_title') or entry.get('card', '')
                card_deck_counts[title] += 1
                prof = stats.get(title, {})
                for key in ('amberControl', 'expectedAmber', 'artifactControl', 'creatureControl', 'efficiency', 'recursion'):
                    aerc_totals[key] += parse_float(prof.get(key, 0.0))
                total_enh_pips_in_decks += sum(entry.get('enhancements', {}).values())
                total_enh_pips_in_decks += bool(
                    str(entry.get('house_enhancement') or entry.get(HOUSE_ENHANCEMENT_KEY) or '').strip()
                )

    avg_aerc = {
        key: round(aerc_totals[key] / legal_decks, 2) if legal_decks else 0.0
        for key in ('amberControl', 'expectedAmber', 'artifactControl', 'creatureControl', 'efficiency', 'recursion')
    }

    house_summary = {}
    total_pool = max(1, len(card_pool))
    for house in sorted(house_pool_counts):
        pool_share = house_pool_counts[house] / total_pool
        deck_rate = house_deck_appearances[house] / max(1, legal_decks)
        house_summary[house] = {
            'pool_copies': house_pool_counts[house],
            'pool_share_pct': round(pool_share * 100, 1),
            'total_picks': house_pick_counts[house],
            'deck_appearances': house_deck_appearances[house],
            'deck_inclusion_pct': round(deck_rate * 100, 1),
        }

    return {
        'num_drafts': num_drafts,
        'num_players': num_players,
        'total_seats': total_seats,
        'legal_decks': legal_decks,
        'legal_deck_rate_pct': round((legal_decks / max(1, total_seats)) * 100, 1),
        'avg_tokens_per_deck': round(total_tokens_used / max(1, legal_decks), 2),
        'avg_enh_pips_per_deck': round(total_enh_pips_in_decks / max(1, legal_decks), 2),
        'total_gigantics_in_decks': total_gigantics_in_decks,
        'total_linked_in_decks': total_linked_in_decks,
        'avg_deck_aerc': avg_aerc,
        'target_stats': dict(TARGET_STATS),
        'house_summary': house_summary,
        'top_drafted_cards': card_deck_counts.most_common(15),
    }


def display_drafts(players, house_map):
    for i, picks in enumerate(players):
        print(f'=== Player {i + 1} Picks ===')
        house_counts: dict[str, int] = {}
        for card in picks:
            title = title_for(card)
            house = (card.get('House') if isinstance(card, dict) else None) or house_map.get(title, 'Unknown')
            house_counts[house] = house_counts.get(house, 0) + 1
            tags = []
            if isinstance(card, dict):
                for key in ENHANCEMENT_KEYS:
                    if safe_int(card.get(key, 0)) > 0:
                        tags.append(f'{key[4:]}:{card[key]}')
                if is_gigantic_card(card):
                    tags.append('GIGANTIC')
                if card.get('LinkedCards'):
                    tags.append(f"+{len(card['LinkedCards'])} linked")
            suffix = f" ({', '.join(tags)})" if tags else ''
            print(f'[{house}] {title}{suffix}')
        print(f'Houses used: {house_counts}')


if __name__ == '__main__':
    try:
        cards = load_cube_md(CUBE_MD_PATH)
        card_pool, _ = build_card_pool(cards)
        stats, house_map = load_card_stats_from_json(CARDS_JSON_PATH)

        num_players_raw = input(f'Enter number of players (default {DEFAULT_NUM_PLAYERS}): ').strip()
        num_players = int(num_players_raw) if num_players_raw else DEFAULT_NUM_PLAYERS

        initialize_bot_logs(num_players)
        players = run_draft(card_pool, house_map, stats, num_players)
        display_drafts(players, house_map)

        ensure_runtime_dirs()
        with open(
            GENERATED_BOT_PICKS_DIR / f'bot_picks_{uuid4().hex[:8]}.json',
            'w',
            encoding='utf-8',
        ) as f:
            json.dump(_BOT_LOGS, f, indent=2, ensure_ascii=False)

    except Exception as e:
        print(f'Error: {e}')
