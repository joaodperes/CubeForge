"""Pure KeyForge CubeForge deckbuilding, expansion mechanics, and card export helpers."""
from __future__ import annotations

from .mechanics import (
    ENHANCEMENT_KEYS,
    HOUSE_ENHANCEMENT_KEY,
    TOKEN_NAMES,
    canonical_text,
    display_text,
    card_deck_slots,
    is_gigantic_card,
    parse_linked_cards_field,
)


def export_card(card, index: int) -> dict:
    """Preserve the card's unique randomized enhancements and mechanics in saved drafts."""
    if not isinstance(card, dict):
        return {'id': index + 1, 'card': canonical_text(card), 'enhancements': {}}
    payload = {
        'id': index + 1,
        'card': canonical_text(card.get('CardTitle', '')),
        'copy_id': card.get('CopyId', f'legacy-{index + 1}'),
        'house': card.get('House', ''),
        'amber': card.get('Amber', 0),
        'enhancements': {key: card.get(key, 0) for key in ENHANCEMENT_KEYS},
    }
    house_enhancement = str(card.get(HOUSE_ENHANCEMENT_KEY) or '').strip()
    if house_enhancement:
        payload['house_enhancement'] = house_enhancement
    if is_gigantic_card(card):
        payload['is_gigantic'] = True
    rarity = (card.get('Rarity') or '').strip()
    if rarity:
        payload['rarity'] = rarity
    linked = parse_linked_cards_field(card.get('LinkedCards', card.get('linked_cards')))
    if linked:
        payload['linked_cards'] = [canonical_text(title) for title in linked]
    return payload


def count_house_slots(cards: list[dict]) -> int:
    """Count total 36-card deck slots occupied by a list of selected cards in one house."""
    return sum(card_deck_slots(card) for card in cards)


def build_deck(chosen: dict[str, list[dict]], fill_pod_with_tokens: bool = True) -> dict:
    """Build a legal CubeForge deck from {house: [selected copies]}.

    Rules enforced:
    - Exactly 3 houses, each supported in TOKEN_NAMES.
    - Each house must contribute 6–12 effective card slots (normal = 1,
      Gigantic = 2 halves, Linked trigger = 1 + companion count).
    - Gigantic creatures expand into Top Half + Bottom Half (2 physical cards).
    - Linked trigger cards expand their companion cards into the house.
    - When ``fill_pod_with_tokens`` is true (the default and the Classic
      ruleset behavior), remaining slots up to 12 per house are filled with that
      house's filler token and the deck contains exactly 36 cards. When false,
      the deck exports drafted slots only (18–36 cards) and no tokens are added.
    """
    if len(chosen) != 3:
        raise ValueError('A deck must contain exactly three houses')

    deck: list[dict] = []
    seen_copy_ids: set[str] = set()
    token_counts: dict[str, int] = {}
    gigantic_count = 0
    linked_added = 0
    slots_total = 0

    for house, cards in chosen.items():
        if house not in TOKEN_NAMES:
            raise ValueError(f'Unknown or unsupported token house: {house}')

        house_entries: list[dict] = []
        linked_companions_in_house: set[str] = set()
        selected_titles_in_house: set[str] = set()

        for card in cards:
            if not isinstance(card, dict):
                raise ValueError('Each selected card must include its house and copy information')
            if card.get('House') != house:
                raise ValueError(f"Card {display_text(card.get('CardTitle'))} does not belong to {house}")
            identity = card.get('CopyId')
            if not identity:
                raise ValueError('Selected card is missing CopyId')
            if identity in seen_copy_ids:
                raise ValueError(f'Card copy selected more than once: {identity}')
            seen_copy_ids.add(identity)

            title = card.get('CardTitle', '')
            if title in linked_companions_in_house:
                raise ValueError(
                    f"Linked companion '{display_text(title)}' is already included automatically by its trigger card"
                )
            selected_titles_in_house.add(title)

            if is_gigantic_card(card):
                gigantic_count += 1
                base = export_card(card, len(deck) + len(house_entries))
                top_half = {
                    **base,
                    'card': f'{canonical_text(title)} (Top Half)',
                    'gigantic_title': canonical_text(title),
                    'is_gigantic': True,
                    'is_gigantic_half': True,
                    'half': 'top',
                }
                bottom_half = {
                    'id': len(deck) + len(house_entries) + 2,
                    'card': f'{canonical_text(title)} (Bottom Half)',
                    'gigantic_title': canonical_text(title),
                    'copy_id': f'{identity}:bottom',
                    'house': house,
                    'amber': 0,
                    'enhancements': {},
                    'is_gigantic': True,
                    'is_gigantic_half': True,
                    'half': 'bottom',
                }
                house_entries.append(top_half)
                house_entries.append(bottom_half)
            else:
                house_entries.append(export_card(card, len(deck) + len(house_entries)))

            for comp_idx, companion_title in enumerate(
                parse_linked_cards_field(card.get('LinkedCards', card.get('linked_cards')))
            ):
                # A trigger may explicitly link extra copies of itself (for example,
                # Routine Job). Those are additional deck entries, not manual duplicates.
                is_self_link = companion_title == title
                if not is_self_link and companion_title in selected_titles_in_house:
                    raise ValueError(
                        f"Linked companion '{display_text(companion_title)}' was also selected manually in {house}"
                    )
                if not is_self_link:
                    linked_companions_in_house.add(companion_title)
                linked_added += 1
                house_entries.append({
                    'id': len(deck) + len(house_entries) + 1,
                    'card': canonical_text(companion_title),
                    'house': house,
                    'copy_id': f'linked:{identity}:{comp_idx + 1}',
                    'amber': 0,
                    'enhancements': {},
                    'is_linked': True,
                    'linked_from': identity,
                })

        slot_count = len(house_entries)
        if not 6 <= slot_count <= 12:
            raise ValueError(
                f'{house} must contribute 6–12 card slots (including Gigantics/linked), got {slot_count}'
            )
        slots_total += slot_count

        for entry in house_entries:
            entry['id'] = len(deck) + 1
            deck.append(entry)

        tokens = (12 - slot_count) if fill_pod_with_tokens else 0
        token_counts[house] = tokens
        for i in range(tokens):
            deck.append({
                'id': len(deck) + 1,
                'card': TOKEN_NAMES[house],
                'house': house,
                'copy_id': f'token:{house}:{i + 1}',
                'amber': 0,
                'enhancements': {},
                'is_token': True,
            })

    expected = slots_total + sum(token_counts.values())
    if fill_pod_with_tokens and len(deck) != 36:
        raise ValueError(f'Internal deck error: expected 36 cards, got {len(deck)}')
    if len(deck) != expected:
        raise ValueError(
            f'Internal deck error: expected {expected} cards ({slots_total} drafted slots'
            f'{" plus filler tokens" if fill_pod_with_tokens else ""}), got {len(deck)}'
        )

    return {
        'houses': list(chosen),
        'cards': deck,
        'tokens_per_house': token_counts,
        'gigantic_count': gigantic_count,
        'linked_cards_added': linked_added,
        'fill_pod_with_tokens': bool(fill_pod_with_tokens),
    }


def auto_build_best_deck(
    drafted_cards: list[dict],
    stats: dict | None = None,
    fill_pod_with_tokens: bool = True,
) -> dict | None:
    """Automatically assemble a legal deck from a player's drafted pool.

    Picks the top 3 eligible houses (with >= 6 effective slots) and greedily fills
    up to 12 slots per house prioritizing higher AERC + enhancement value, then
    applies the ruleset's token-filler choice. Returns None if fewer than 3
    houses have >= 6 slots.
    """
    stats = stats or {}
    drafted_by_house: dict[str, list[dict]] = {}
    for card in drafted_cards:
        if not isinstance(card, dict):
            continue
        house = card.get('House')
        if house and house in TOKEN_NAMES:
            drafted_by_house.setdefault(house, []).append(card)
    by_house: dict[str, list[dict]] = {}
    for house, cards in drafted_by_house.items():
        linked_titles = {
            companion
            for card in cards
            for companion in parse_linked_cards_field(
                card.get('LinkedCards', card.get('linked_cards'))
            )
            if companion != card.get('CardTitle', '')
        }
        by_house[house] = [
            card for card in cards
            if card.get('CardTitle', '') not in linked_titles
        ]

    def card_rank(c: dict) -> float:
        title = c.get('CardTitle', '')
        prof = stats.get(title, {})
        base = (
            float(prof.get('expectedAmber', 0.0))
            + float(prof.get('amberControl', 0.0))
            + float(prof.get('creatureControl', 0.0))
            + 0.5 * float(prof.get('artifactControl', 0.0))
            + 0.5 * float(prof.get('efficiency', 0.0))
            + 0.4 * float(prof.get('recursion', 0.0))
        )
        enhancement_pips = sum(int(c.get(k, 0) or 0) for k in ENHANCEMENT_KEYS)
        enhancement_pips += bool(str(c.get(HOUSE_ENHANCEMENT_KEY) or '').strip())
        enh = enhancement_pips * 0.7
        if is_gigantic_card(c):
            base += 2.5
        return base + enh

    # Select best valid subset of <= 12 slots per house
    eligible_subsets: list[tuple[int, float, str, list[dict]]] = []
    for house, cards in by_house.items():
        ranked = sorted(cards, key=card_rank, reverse=True)
        selected: list[dict] = []
        used_slots = 0
        reserved_linked: set[str] = set()
        selected_titles: set[str] = set()
        for card in ranked:
            title = card.get('CardTitle', '')
            if title in reserved_linked:
                continue
            companions = [
                companion
                for companion in parse_linked_cards_field(
                    card.get('LinkedCards', card.get('linked_cards'))
                )
                if companion != title
            ]
            if any(comp in selected_titles or comp in reserved_linked for comp in companions):
                continue
            slots = card_deck_slots(card)
            if used_slots + slots <= 12:
                selected.append(card)
                used_slots += slots
                selected_titles.add(title)
                reserved_linked.update(companions)
        if used_slots >= 6:
            total_val = sum(card_rank(c) for c in selected)
            eligible_subsets.append((used_slots, total_val, house, selected))

    if len(eligible_subsets) < 3:
        return None

    # Prefer houses with closer to 12 real slots, breaking ties by total card value
    eligible_subsets.sort(key=lambda item: (item[0], item[1]), reverse=True)
    chosen = {house: cards for _, _, house, cards in eligible_subsets[:3]}
    return build_deck(chosen, fill_pod_with_tokens=fill_pod_with_tokens)
