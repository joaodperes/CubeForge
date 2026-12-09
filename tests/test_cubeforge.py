"""Headless regression & integration tests for unified CubeForge."""
from __future__ import annotations

import json
import os
from collections import Counter
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

from scripts.build_static_site import PRESETS as STATIC_SITE_PRESETS, build_site
from scripts.cube_generator import generate_cube
from scripts.deckbuilding import auto_build_best_deck, build_deck, count_house_slots, export_card
from scripts.draft_simulator import (
    _apply_house_weight,
    bot_pick,
    build_card_pool,
    enhancement_score,
    get_bot_logs,
    initialize_bot_logs,
    load_card_stats_from_json,
    load_cube_md,
    run_draft,
    simulate_drafts,
)
from scripts.fetch_card_images import fetch_card_images
from scripts.draft_ui import (
    calculate_window_size,
    format_card_inspector_text,
    overlay_enhancements_and_badges,
    render_card_placeholder,
    render_enhanced_amber_icon,
    render_house_badge,
)
from scripts.mechanics import (
    DEFAULT_LINKED_CARDS,
    ENHANCEMENT_KEYS,
    HOUSE_ENHANCEMENT_KEY,
    TOKEN_NAMES,
    card_deck_slots,
    normalized_title,
    resolve_card_image_path,
    resolve_house_icon_path,
    sanitize_filename,
)
from scripts.paths import CUBE_LISTS, GENERATED_BOT_PICKS_DIR, GENERATED_DECKS_DIR
from scripts.sample_cards import build_sample_previews
from scripts.stats.cube_stats import generate_cube_stats_report

ROOT = Path(__file__).resolve().parents[1]


class DraftAndMechanicsTests(unittest.TestCase):
    def setUp(self):
        initialize_bot_logs(2)

    def test_shipped_presets_keep_base_seven_and_separate_expanded_houses(self):
        records = json.loads((ROOT / 'data' / 'cards.json').read_text(encoding='utf-8'))
        by_title = {}
        for record in records:
            title = record.get('cardTitle')
            if title:
                by_title.setdefault(normalized_title(title), record)

        def houses_for(preset):
            titles = [
                line.strip()
                for line in CUBE_LISTS[preset].read_text(encoding='utf-8').splitlines()
                if line.strip() and not line.lstrip().startswith('#')
            ]
            houses = set()
            for title in titles:
                record = by_title.get(normalized_title(title))
                if record:
                    record_houses = record.get('houses') or []
                    if isinstance(record_houses, list) and record_houses:
                        houses.add(record_houses[0])
                    elif isinstance(record_houses, str) and record_houses:
                        houses.add(record_houses)
            return houses

        base_houses = {'Brobnar', 'Dis', 'Logos', 'Mars', 'Sanctum', 'Shadows', 'Untamed'}
        expanded_houses = base_houses | {'Saurian', 'StarAlliance', 'Unfathomable'}
        self.assertEqual(houses_for('full'), base_houses)
        self.assertEqual(houses_for('expanded'), expanded_houses)
        for event_house in ('IronyxRebels', 'Elders', 'Ouboros'):
            self.assertNotIn(event_house, base_houses | expanded_houses)

    def test_set_based_sample_cubes_follow_rarity_dedupe_reprints_and_package_links(self):
        records = json.loads((ROOT / 'data' / 'cards.json').read_text(encoding='utf-8'))
        selected_sets = {
            'old-school': {'CALL_OF_THE_ARCHONS', 'AGE_OF_ASCENSION'},
            'aember-skies': {'AEMBER_SKIES'},
        }
        copies_by_rarity = {'Common': 3, 'Uncommon': 2}

        for preset, expansion_names in selected_sets.items():
            rarity_by_title = {}
            for record in records:
                title = record.get('cardTitle')
                if not title:
                    continue
                for printing in record.get('expansions') or []:
                    if printing.get('expansion') not in expansion_names:
                        continue
                    rarity = printing.get('rarity')
                    if title in rarity_by_title:
                        self.assertEqual(rarity_by_title[title], rarity, f'Rarity mismatch for {title}')
                    else:
                        rarity_by_title[title] = rarity
            linked_companions = {
                companion
                for trigger, companions in DEFAULT_LINKED_CARDS.items()
                if trigger in rarity_by_title
                for companion in companions
                if companion in rarity_by_title
            }
            expected = Counter({
                title: copies_by_rarity.get(rarity, 1)
                for title, rarity in rarity_by_title.items()
                if title not in linked_companions
            })
            for title in expected:
                if title.startswith('Shard of '):
                    expected[title] = 3
            actual = Counter(
                line.strip()
                for line in CUBE_LISTS[preset].read_text(encoding='utf-8').splitlines()
                if line.strip() and not line.lstrip().startswith('#')
            )
            with self.subTest(preset=preset):
                self.assertEqual(actual, expected)
                self.assertEqual(sum(actual.values()), {'old-school': 1141, 'aember-skies': 577}[preset])
                self.assertTrue(all(actual[title] == 3 for title in actual if title.startswith('Shard of ')))

    def test_global_ship_packages_and_documented_gigantic_support(self):
        expected_packages = {
            'Eruption': ['Armored Spikes', 'Bigger Guns for Everyone'],
            'Helichopper': ['Banshee Suit', 'Ethereal Adaptor'],
            'Saucer 149': ['Gamma Blaster', 'Stealth Modifications'],
            'Talon of Invidius': ['Pendra’s Box', 'Tomb of Agony'],
            'Nautilus': ['Holo-Camo', 'Reallocation Accessory', 'Void Shields'],
            'Nantucket': ['Efficient Æmber Burner', 'Lateral Thrusters', 'Torpefying Harpoon'],
            'Æmberwind': ['Requisition Writ', 'Suggestion Box'],
        }
        for trigger, companions in expected_packages.items():
            self.assertEqual(DEFAULT_LINKED_CARDS[trigger], companions)
        for gigantic in ('Deusillus', 'Niffle Kong', 'Ultra Gravitron'):
            self.assertEqual(DEFAULT_LINKED_CARDS[gigantic], ['It’s Coming...'])

        records = json.loads((ROOT / 'data' / 'cards.json').read_text(encoding='utf-8'))
        by_title = {record.get('cardTitle'): record for record in records if record.get('cardTitle')}
        self.assertEqual(by_title['Æmberwind']['cardTitle'], 'Æmberwind')
        self.assertEqual(by_title['Efficient Æmber Burner']['cardTitle'], 'Efficient Æmber Burner')
        self.assertEqual(by_title['Pendra’s Box']['cardTitle'], 'Pendra’s Box')
        self.assertEqual(by_title['It’s Coming...']['cardTitle'], 'It’s Coming...')
        self.assertEqual(len(by_title['Tomes Gigantica']['houses']), 13)
        self.assertFalse(by_title['Tomes Gigantica']['big'])
        self.assertTrue(by_title['The Golden Queen']['big'])
        self.assertNotIn('Tomes Gigantica', DEFAULT_LINKED_CARDS)

    def test_flexible_house_copies_are_assigned_once_reproducibly_and_balanced(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            recipe = base / 'cube.txt'
            metadata = base / 'cards.json'
            recipe.write_text(
                'Brobnar Base\n'
                + 'Dis Base\n' * 3
                + 'Flexible Card\n' * 4,
                encoding='utf-8',
            )
            metadata.write_text(json.dumps([
                {'cardTitle': 'Brobnar Base', 'houses': ['Brobnar'], 'token': False},
                {'cardTitle': 'Dis Base', 'houses': ['Dis'], 'token': False},
                {'cardTitle': 'Flexible Card', 'houses': ['Brobnar', 'Dis'], 'token': False},
            ]), encoding='utf-8')

            def generate(suffix):
                return generate_cube(
                    cards_txt=recipe,
                    cards_json=metadata,
                    output_md=base / f'{suffix}.md',
                    log_file=base / f'{suffix}.log',
                    stats_csv=None,
                    seed=4242,
                    skip_images=True,
                )['pool']

            first = generate('first')
            second = generate('second')
            flexible_first = [row for row in first if row['title'] == 'Flexible Card']
            flexible_second = [row for row in second if row['title'] == 'Flexible Card']
            self.assertEqual(
                [(row['copy_id'], row['house']) for row in flexible_first],
                [(row['copy_id'], row['house']) for row in flexible_second],
            )
            self.assertEqual(len({row['copy_id'] for row in flexible_first}), 4)
            self.assertTrue(all(row['house'] in {'Brobnar', 'Dis'} for row in flexible_first))
            self.assertEqual(Counter(row['house'] for row in first), {'Brobnar': 4, 'Dis': 4})

    def test_enhancements_make_identical_card_copies_distinct(self):
        plain = {'House': 'Dis', 'CardTitle': 'Vapor Imp', 'CopyId': '1'}
        enhanced = {**plain, 'CopyId': '2', 'Enh.Amber': 2, 'Enh.Draw': 1}
        self.assertGreater(enhancement_score(enhanced), enhancement_score(plain))
        stats = {
            'Vapor Imp': {
                'amberControl': 0, 'expectedAmber': 0,
                'creatureControl': 0, 'artifactControl': 0,
                'efficiency': 0, 'recursion': 0, 'traits': [], 'synergies': [],
            }
        }
        chosen = bot_pick([plain, enhanced], [], stats, {'Vapor Imp': 'Dis'}, 1)
        self.assertEqual(chosen['CopyId'], '2')
        self.assertEqual(get_bot_logs()[1][-1]['copy_id'], '2')

    def test_house_enhancement_scoring_rewards_top_house_overlap(self):
        plain = {'House': 'Dis', 'CardTitle': 'Vapor Imp', 'CopyId': '1'}
        with_logos = {**plain, 'CopyId': '2', HOUSE_ENHANCEMENT_KEY: 'Logos'}
        with_mars = {**plain, 'CopyId': '3', HOUSE_ENHANCEMENT_KEY: 'Mars'}
        self.assertGreater(
            enhancement_score(with_logos, top_houses=['Dis', 'Logos', 'Brobnar']),
            enhancement_score(with_mars, top_houses=['Dis', 'Logos', 'Brobnar']),
        )
        self.assertGreater(
            enhancement_score(with_mars, top_houses=['Dis', 'Logos', 'Brobnar']),
            enhancement_score(plain, top_houses=['Dis', 'Logos', 'Brobnar']),
        )

    def test_negative_score_house_weight_no_sign_inversion(self):
        # Regression test: a negative raw score in a 4th house (low weight 0.25)
        # must NEVER outrank an equally negative card in a primary house (weight 1.3).
        in_house = _apply_house_weight(-2.0, 1.3)
        off_house = _apply_house_weight(-2.0, 0.25)
        self.assertGreater(in_house, off_house)
        self.assertGreater(_apply_house_weight(0.0, 1.3), _apply_house_weight(0.0, 0.25))
        self.assertGreater(_apply_house_weight(3.0, 1.3), _apply_house_weight(3.0, 0.25))

    def test_parser_keeps_copy_ids_mechanics_and_excludes_tokens(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'cube.md'
            path.write_text(
                '| House | CardTitle | CopyId | Image Link | Is Token | Is Gigantic | Rarity | Linked Cards | Amber | Enh.Amber | Enh.House |\n'
                '| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |\n'
                '| Saurian | Deusillus | c-1 | [card](Saurian/Deusillus.png) | | Yes | Special | | 0 | 2 | Logos |\n'
                '| Sanctum | Horseman of Pestilence | c-2 | [card](Sanctum/H.png) | | | Rare | Horseman of Famine; Horseman of War; Horseman of Death | 0 | 0 | |\n'
                '| Dis | Snare | t-1 | [token](Dis/Snare.png) | Yes | | Token | | 0 | 0 | |\n',
                encoding='utf-8',
            )
            cards = load_cube_md(path)
            pool, _ = build_card_pool(cards)
            self.assertEqual(len(pool), 2)
            self.assertEqual(pool[0]['CopyId'], 'c-1')
            self.assertTrue(pool[0]['IsGigantic'])
            self.assertEqual(pool[0]['Enh.House'], 'Logos')
            self.assertEqual(card_deck_slots(pool[0]), 2)
            self.assertEqual(len(pool[1]['LinkedCards']), 3)
            self.assertEqual(card_deck_slots(pool[1]), 4)

    def test_power_counter_enhancement_parser_scoring_and_export(self):
        self.assertIn('Enh.Power', ENHANCEMENT_KEYS)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'cube.md'
            path.write_text(
                '| House | CardTitle | CopyId | Image Link | Is Token | Is Gigantic | Rarity | Linked Cards | Amber | Enh.Power | Enh.House |\n'
                '| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |\n'
                '| Dis | Counter Creature | c-1 | [card](Dis/Counter.png) | | | Rare | | 0 | 1 | |\n',
                encoding='utf-8',
            )
            cards = load_cube_md(path)
            pool, _ = build_card_pool(cards)
            self.assertEqual(pool[0]['Enh.Power'], 1)
            self.assertGreater(enhancement_score(pool[0]), enhancement_score({**pool[0], 'Enh.Power': 0}))
            exported = export_card(pool[0], 0)
            self.assertEqual(exported['enhancements']['Enh.Power'], 1)

    def test_generator_prioritizes_house_pip_and_enforces_five_icon_cap(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            title_list = base / 'titles.txt'
            metadata = base / 'data.json'
            cube = base / 'out.md'
            title_list.write_text('Virtuous Works\nPower Creature\nDraw Creature\n', encoding='utf-8')
            metadata.write_text(
                json.dumps([
                    {
                        'cardTitle': 'Virtuous Works', 'houses': ['Sanctum'],
                        'cardType': 'Action', 'amber': 3, 'token': False,
                    },
                    {
                        'cardTitle': 'Power Creature', 'houses': ['Dis'],
                        'cardType': 'Creature', 'amber': 4, 'token': False,
                        'extraCardInfo': {'enhancementPower': 1},
                    },
                    {
                        'cardTitle': 'Draw Creature', 'houses': ['Logos'],
                        'cardType': 'Creature', 'amber': 4, 'token': False,
                        'extraCardInfo': {'enhancementDraw': 2},
                    },
                ]),
                encoding='utf-8',
            )
            diag = generate_cube(
                cards_txt=title_list, cards_json=metadata, output_md=cube,
                log_file=base / 'out.log', enable_enhancements=True,
                house_enhancements=3, seed=7, skip_images=True,
            )
            rows = [card for card in load_cube_md(cube) if not card['IsToken']]
            self.assertEqual(diag['house_enh_assigned'], 3)
            # House pips are reserved first. The 3-Æ Virtuous Works has room for
            # just one additional pip after its House icon, so its total remains 5.
            self.assertEqual(diag['enh_assigned']['extraCardInfo.enhancementDraw'], 1)
            # Both creatures have 4 printed Æmber + a House pip, leaving no room for Power.
            self.assertEqual(diag['enh_assigned']['extraCardInfo.enhancementPower'], 0)
            self.assertEqual(sum(bool(card['Enh.House']) for card in rows), 3)
            virtuous = next(card for card in rows if card['CardTitle'] == 'Virtuous Works')
            self.assertEqual(virtuous['Amber'] + sum(virtuous.get(key, 0) for key in ENHANCEMENT_KEYS)
                             + bool(virtuous['Enh.House']), 5)
            for card in rows:
                self.assertLessEqual(
                    card['Amber'] + sum(card.get(key, 0) for key in ENHANCEMENT_KEYS)
                    + bool(card['Enh.House']),
                    5,
                )
                self.assertLessEqual(bool(card['Enh.House']), 1)

    def test_power_counter_pips_are_assigned_only_to_creatures(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            title_list = base / 'titles.txt'
            metadata = base / 'data.json'
            cube = base / 'out.md'
            title_list.write_text('Power Source\nAction Card\n', encoding='utf-8')
            metadata.write_text(
                json.dumps([
                    {
                        'cardTitle': 'Power Source', 'houses': ['Saurian'],
                        'cardType': 'Creature', 'amber': 0, 'token': False,
                        'extraCardInfo': {'enhancementPower': 2},
                    },
                    {
                        'cardTitle': 'Action Card', 'houses': ['Dis'],
                        'cardType': 'Action', 'amber': 0, 'token': False,
                    },
                ]),
                encoding='utf-8',
            )
            diag = generate_cube(
                cards_txt=title_list, cards_json=metadata, output_md=cube,
                log_file=base / 'out.log', enable_enhancements=True,
                house_enhancements=0, seed=9, skip_images=True,
            )
            rows = [card for card in load_cube_md(cube) if not card['IsToken']]
            by_title = {card['CardTitle']: card for card in rows}
            self.assertEqual(diag['enh_assigned']['extraCardInfo.enhancementPower'], 2)
            self.assertEqual(by_title['Power Source']['Enh.Power'], 2)
            self.assertEqual(by_title['Action Card']['Enh.Power'], 0)

    def test_generator_normalizes_titles_seeded_and_assigns_house_enhancements(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            title_list = base / 'titles.txt'
            metadata = base / 'data.json'
            cube = base / 'out.md'
            log = base / 'out.log'
            csv_out = base / 'stats.csv'
            title_list.write_text(
                "Po's Pixies\nPo's Pixies\nDeusillus\nHorseman of Pestilence\nSnare\n",
                encoding='utf-8',
            )
            metadata.write_text(
                json.dumps([
                    {
                        'cardTitle': 'Pos Pixies', 'houses': ['Untamed'],
                        'amber': 0, 'token': False,
                        'extraCardInfo.enhancementDraw': 2,
                    },
                    {
                        'cardTitle': 'Deusillus', 'houses': ['Saurian'],
                        'amber': 0, 'token': False, 'big': True,
                    },
                    {
                        'cardTitle': 'Horseman of Pestilence', 'houses': ['Sanctum'],
                        'amber': 0, 'token': False,
                    },
                    {'cardTitle': 'Horseman of Famine', 'houses': ['Sanctum'], 'amber': 0, 'token': False},
                    {'cardTitle': 'Horseman of War', 'houses': ['Sanctum'], 'amber': 0, 'token': False},
                    {'cardTitle': 'Horseman of Death', 'houses': ['Sanctum'], 'amber': 0, 'token': False},
                    {
                        'cardTitle': 'Snare', 'houses': ['Dis'],
                        'amber': 0, 'token': True,
                    },
                ]),
                encoding='utf-8',
            )
            diag1 = generate_cube(
                cards_txt=title_list, cards_json=metadata, output_md=cube,
                log_file=log, stats_csv=csv_out, enable_enhancements=True,
                house_enhancements=2, seed=1234, skip_images=True,
            )
            first = cube.read_text(encoding='utf-8')
            generate_cube(
                cards_txt=title_list, cards_json=metadata, output_md=cube,
                log_file=log, stats_csv=csv_out, enable_enhancements=True,
                house_enhancements=2, seed=1234, skip_images=True,
            )
            self.assertEqual(first, cube.read_text(encoding='utf-8'))
            self.assertTrue(csv_out.is_file())
            self.assertIn('Enh.Power', csv_out.read_text(encoding='utf-8').splitlines()[0].split(';'))
            self.assertEqual(diag1['gigantic_count'], 1)
            self.assertEqual(diag1['linked_count'], 1)
            self.assertEqual(diag1['house_enh_assigned'], 2)

            all_rows = load_cube_md(cube)
            deusillus = next(card for card in all_rows if card['CardTitle'] == 'Deusillus')
            self.assertEqual(
                (cube.parent / deusillus['ImageLink']).resolve(),
                (ROOT / 'assets' / 'cards' / 'Saurian' / 'Deusillus.png').resolve(),
            )
            tokens = [c for c in all_rows if c['IsToken']]
            self.assertEqual(len(tokens), 1)
            self.assertEqual(tokens[0]['Enh.House'], '')
            self.assertEqual(tokens[0]['Enh.Draw'], 0)

            pool, _ = build_card_pool(all_rows)
            self.assertEqual(len(pool), 4)
            self.assertEqual(sum(c['Enh.Draw'] for c in pool), 4)
            house_enhs = [c for c in pool if c['Enh.House']]
            self.assertEqual(len(house_enhs), 2)
            for c in house_enhs:
                self.assertNotEqual(c['Enh.House'], c['House'])

    def test_build_deck_preserves_enhancements_and_adds_tokens_for_expanded_houses(self):
        chosen = {}
        for house in ('Saurian', 'StarAlliance', 'Unfathomable'):
            chosen[house] = [
                {
                    'House': house, 'CardTitle': 'Sample', 'CopyId': f'{house}-{i}',
                    'Enh.Draw': 1 if i == 0 else 0,
                    HOUSE_ENHANCEMENT_KEY: 'Logos' if i == 1 else '',
                }
                for i in range(6)
            ]
        result = build_deck(chosen)
        self.assertEqual(len(result['cards']), 36)
        self.assertEqual(sum(card.get('is_token', False) for card in result['cards']), 18)
        self.assertEqual(result['tokens_per_house'], {house: 6 for house in chosen})
        self.assertEqual(result['cards'][0]['enhancements']['Enh.Draw'], 1)
        self.assertEqual(result['cards'][1]['house_enhancement'], 'Logos')

    def test_build_deck_expands_gigantics_to_two_halves_and_enforces_12_slots(self):
        chosen = {
            'Saurian': [
                {'House': 'Saurian', 'CardTitle': 'Deusillus', 'CopyId': 'sau-big', 'IsGigantic': True},
                *[{'House': 'Saurian', 'CardTitle': f'Card {i}', 'CopyId': f'sau-{i}'} for i in range(5)],
            ],
            'Logos': [{'House': 'Logos', 'CardTitle': f'Log {i}', 'CopyId': f'log-{i}'} for i in range(6)],
            'Brobnar': [{'House': 'Brobnar', 'CardTitle': f'Bro {i}', 'CopyId': f'bro-{i}'} for i in range(6)],
        }
        # Saurian has 1 gigantic (2 slots) + 5 regular = 7 slots -> 5 tokens
        result = build_deck(chosen)
        self.assertEqual(len(result['cards']), 36)
        self.assertEqual(result['gigantic_count'], 1)
        self.assertEqual(result['tokens_per_house']['Saurian'], 5)
        halves = [c for c in result['cards'] if c.get('is_gigantic_half')]
        self.assertEqual(len(halves), 2)
        self.assertEqual({h['half'] for h in halves}, {'top', 'bottom'})

        # Adding 6 more regular cards (11 + 2 = 13 > 12) must fail
        chosen['Saurian'].extend(
            [{'House': 'Saurian', 'CardTitle': f'Extra {i}', 'CopyId': f'sau-ex-{i}'} for i in range(6)]
        )
        with self.assertRaises(ValueError):
            build_deck(chosen)

    def test_build_deck_expands_linked_packages_and_rejects_manual_duplicates(self):
        horsemen_trigger = {
            'House': 'Sanctum',
            'CardTitle': 'Horseman of Pestilence',
            'CopyId': 'san-h1',
            'LinkedCards': DEFAULT_LINKED_CARDS['Horseman of Pestilence'],
        }
        chosen = {
            'Sanctum': [
                horsemen_trigger,
                {'House': 'Sanctum', 'CardTitle': 'Sequis', 'CopyId': 'san-2'},
                {'House': 'Sanctum', 'CardTitle': 'Bulwark', 'CopyId': 'san-3'},
            ],
            'Logos': [{'House': 'Logos', 'CardTitle': f'Log {i}', 'CopyId': f'log-{i}'} for i in range(6)],
            'Dis': [{'House': 'Dis', 'CardTitle': f'Dis {i}', 'CopyId': f'dis-{i}'} for i in range(6)],
        }
        # Sanctum: 1 trigger + 3 linked + 2 regular = 6 slots -> legal, 6 Defender tokens!
        result = build_deck(chosen)
        self.assertEqual(len(result['cards']), 36)
        self.assertEqual(result['linked_cards_added'], 3)
        self.assertEqual(result['tokens_per_house']['Sanctum'], 6)

        # Manually selecting one of the linked companions must be rejected
        chosen['Sanctum'].append(
            {'House': 'Sanctum', 'CardTitle': 'Horseman of War', 'CopyId': 'san-dup'}
        )
        with self.assertRaises(ValueError):
            build_deck(chosen)

    def test_deck_rejects_wrong_house_or_duplicate_copy(self):
        chosen = {
            house: [{'House': house, 'CardTitle': 'Sample', 'CopyId': f'{house}-{i}'} for i in range(6)]
            for house in ('Dis', 'Logos', 'Brobnar')
        }
        chosen['Dis'][0]['House'] = 'Logos'
        with self.assertRaises(ValueError):
            build_deck(chosen)
        chosen['Dis'][0]['House'] = 'Dis'
        chosen['Dis'][1]['CopyId'] = chosen['Dis'][0]['CopyId']
        with self.assertRaises(ValueError):
            build_deck(chosen)

    def test_safe_filenames_and_case_insensitive_asset_resolution(self):
        self.assertEqual(sanitize_filename('Hunter or Hunted?'), 'Hunter_or_Hunted')
        self.assertEqual(sanitize_filename('PYR*0'), 'PYR0')
        self.assertEqual(sanitize_filename('"Borrow"'), 'Borrow')
        # Verify real repo assets resolve cleanly on case-sensitive filesystems
        self.assertIsNotNone(resolve_card_image_path(ROOT / 'assets' / 'cards', 'Brobnar', 'Warrior'))
        self.assertIsNotNone(resolve_house_icon_path(ROOT / 'assets' / 'houses', 'Logos'))
        self.assertIsNotNone(resolve_house_icon_path(ROOT / 'assets' / 'houses', 'brobnar'))

    def test_image_fetcher_skips_a_valid_existing_file(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            metadata = root / 'cards.json'
            image_path = root / 'assets' / 'Dis' / 'Stay_Put.png'
            image_path.parent.mkdir(parents=True)
            Image.new('RGB', (4, 4), 'navy').save(image_path)
            metadata.write_text(json.dumps([{
                'cardTitle': 'Stay Put',
                'houses': ['Dis'],
                'cardTitleUrl': 'https://example.invalid/stay-put.png',
            }]), encoding='utf-8')
            with patch('scripts.fetch_card_images.requests.get') as get:
                report = fetch_card_images(metadata, root / 'assets', titles=['Stay Put'])
                get.assert_not_called()
            self.assertEqual(report['considered'], 1)
            self.assertEqual(report['skipped_existing'], 1)
            self.assertEqual(report['downloaded'], 0)
            self.assertEqual(report['failed'], 0)

    def test_ui_headless_rendering_helpers(self):
        placeholder = render_card_placeholder(
            'Saurian', 'Deusillus',
            profile={'cardType': 'Creature', 'amber': 0, 'power': 20, 'cardText': 'Play: Capture all amber.'},
        )
        self.assertEqual(placeholder.size, (165, 231))
        badge = render_house_badge('Saurian', size=16, houses_dir=ROOT / 'assets' / 'houses')
        self.assertEqual(badge.size, (16, 16))
        amber_path = ROOT / 'assets' / 'enhancements' / 'amber.png'
        regular_amber = Image.open(amber_path).convert('RGBA').resize((28, 28))
        electric_amber = render_enhanced_amber_icon(regular_amber)
        self.assertEqual(
            electric_amber.getchannel('A').tobytes(),
            regular_amber.getchannel('A').tobytes(),
            'enhanced amber must keep the exact bundled icon silhouette',
        )
        self.assertNotEqual(electric_amber.tobytes(), regular_amber.tobytes())
        card_data = {
            'House': 'Saurian', 'CardTitle': 'Deusillus', 'Amber': 0,
            'Enh.Amber': 1, 'Enh.Draw': 1, 'Enh.Power': 1, HOUSE_ENHANCEMENT_KEY: 'Logos',
            'IsGigantic': True, 'LinkedCards': ['Platopelta'],
        }
        cache = {}
        overlaid = overlay_enhancements_and_badges(
            placeholder, card_data, icon_size=14,
            icons_dir=ROOT / 'assets' / 'enhancements', houses_dir=ROOT / 'assets' / 'houses', icon_cache=cache,
        )
        self.assertEqual(overlaid.size, (165, 231))
        self.assertEqual(overlaid.getchannel('A').tobytes(), placeholder.getchannel('A').tobytes())
        self.assertGreater(len(cache), 0)
        # The House Enhancement keeps its flare to the left; the enhanced amber
        # itself is lightning-treated inside the regular amber silhouette.
        marker_region = (2, 44, 11, 62)
        self.assertNotEqual(
            overlaid.crop(marker_region).tobytes(),
            placeholder.crop(marker_region).tobytes(),
        )
        cache_keys = list(cache)
        self.assertEqual(cache_keys[0], ('house', 'Logos', 14))
        self.assertIn(('icon', 'power.png', 14), cache)
        text = format_card_inspector_text(card_data, {'cardType': 'Creature', 'expectedAmber': 2.0})
        self.assertIn('GIGANTIC', text)
        self.assertIn('House:Logos', text)
        self.assertIn('Power×1', text)
        self.assertIn('Linked package', text)

    def test_deck_and_bot_pick_exports_have_separate_output_folders(self):
        self.assertEqual(GENERATED_DECKS_DIR, ROOT / 'output' / 'decks')
        self.assertEqual(GENERATED_BOT_PICKS_DIR, ROOT / 'output' / 'bot-picks')
        self.assertNotEqual(GENERATED_DECKS_DIR, GENERATED_BOT_PICKS_DIR)

    def test_static_browser_mode_keeps_results_in_memory_until_download(self):
        app_js = (ROOT / 'web' / 'app.js').read_text(encoding='utf-8')
        self.assertNotIn('localStorage', app_js)
        self.assertNotIn('sessionStorage', app_js)
        self.assertNotIn('indexedDB', app_js)
        self.assertIn('URL.createObjectURL(blob)', app_js)
        self.assertIn("elements.downloadDeck.addEventListener('click', exportDeck)", app_js)
        self.assertIn('activeHouses.length > 3', app_js)
        self.assertIn('showPreview(card, event)', app_js)

    def test_browser_site_bundles_sample_presets_and_enhancement_icons(self):
        self.assertEqual(STATIC_SITE_PRESETS, ('full', 'expanded', 'old-school', 'aember-skies'))
        output_root = ROOT / 'output'
        output_root.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='cubeforge-site-test-', dir=output_root) as temp_dir:
            site = build_site(Path(temp_dir) / 'site')
            for preset in STATIC_SITE_PRESETS:
                bundle = json.loads((site / 'data' / f'{preset}.json').read_text(encoding='utf-8'))
                self.assertEqual(bundle['preset'], preset)
                self.assertTrue(bundle['cards'])
            index_html = (site / 'index.html').read_text(encoding='utf-8')
            self.assertIn('data-tab="info-view"', index_html)
            self.assertIn('id="info-view"', index_html)
            for guide_topic in (
                'Six rounds, sixty picks', 'House filler tokens',
                'One copy, one house', 'Draft the trigger; its companions come with it',
                'Three copies of each; no Shard links', 'Old School', 'Æmber Skies',
                'House tokens fill each selected house to twelve',
            ):
                self.assertIn(guide_topic, index_html)
            expanded = json.loads((site / 'data' / 'expanded.json').read_text(encoding='utf-8'))
            expanded_titles = {card['title'] for card in expanded['cards']}
            self.assertNotIn('It’s Coming...', expanded_titles)
            self.assertEqual(sum(not card['isToken'] for card in expanded['cards']), 599)
            self.assertEqual(sum(card['isToken'] for card in expanded['cards']), 10)
            expanded_house_counts = Counter(
                card['house'] for card in expanded['cards'] if not card['isToken']
            )
            self.assertEqual(set(expanded_house_counts), {
                'Brobnar', 'Dis', 'Logos', 'Mars', 'Sanctum', 'Shadows', 'Untamed',
                'Saurian', 'StarAlliance', 'Unfathomable',
            })
            self.assertEqual(sorted(expanded_house_counts.values()), [59] + [60] * 9)
            for gigantic in ('Deusillus', 'Niffle Kong', 'Ultra Gravitron'):
                giant_copy = next(card for card in expanded['cards'] if card['title'] == gigantic)
                self.assertEqual(giant_copy['linkedCards'], ['It’s Coming...'])
            self.assertTrue(any(
                card.get('houseEnhancement')
                or any(int(count) > 0 for count in (card.get('enhancements') or {}).values())
                for card in expanded['cards']
            ))
            tomes = next(card for card in expanded['cards'] if card['title'] == 'Tomes Gigantica')
            self.assertTrue(tomes['house'])
            self.assertIsNotNone(resolve_house_icon_path(site / 'assets' / 'houses', tomes['house']))
            old_school = json.loads((site / 'data' / 'old-school.json').read_text(encoding='utf-8'))['cards']
            old_titles = {card['title'] for card in old_school}
            old_counts = Counter(card['title'] for card in old_school if not card['isToken'])
            self.assertTrue(all(
                old_counts[title] == 3 for title in old_titles if title.startswith('Shard of ')
            ))
            self.assertEqual(sum(not card['isToken'] for card in old_school), 1141)
            self.assertEqual(sum(card['isToken'] for card in old_school), 0)
            self.assertEqual({card['house'] for card in old_school if not card['isToken']}, {
                'Brobnar', 'Dis', 'Logos', 'Mars', 'Sanctum', 'Shadows', 'Untamed',
            })
            horsemen = next(card for card in old_school if card['title'] == 'Horseman of Pestilence')
            self.assertEqual(horsemen['linkedCards'], [
                'Horseman of Famine', 'Horseman of War', 'Horseman of Death',
            ])
            self.assertTrue(old_titles.isdisjoint({
                'Horseman of Famine', 'Horseman of War', 'Horseman of Death',
                'Help from Future Self', 'Ortannus Binding',
            }))
            self.assertTrue({'Master of 1', 'Master of 2', 'Master of 3'}.issubset(old_titles))
            self.assertEqual(DEFAULT_LINKED_CARDS.get('Master of 1'), None)
            for title in ('Master of 1', 'Master of 2', 'Master of 3'):
                master = next(card for card in old_school if card['title'] == title)
                self.assertEqual(master['linkedCards'], [], title)
            aember_skies = json.loads((site / 'data' / 'aember-skies.json').read_text(encoding='utf-8'))['cards']
            aember_titles = {card['title'] for card in aember_skies}
            aember_counts = Counter(card['title'] for card in aember_skies if not card['isToken'])
            linked_triggers = {card['title']: card['linkedCards'] for card in aember_skies if card['linkedCards']}
            self.assertEqual(linked_triggers['Timetraveller'], ['Help from Future Self'])
            self.assertEqual(linked_triggers['Shadys'], ['Purse-a-phone'])
            self.assertTrue(aember_titles.isdisjoint({'Help from Future Self', 'Purse-a-phone'}))
            ship_packages = {
                'Eruption': ['Armored Spikes', 'Bigger Guns for Everyone'],
                'Helichopper': ['Banshee Suit', 'Ethereal Adaptor'],
                'Saucer 149': ['Gamma Blaster', 'Stealth Modifications'],
                'Talon of Invidius': ['Pendra’s Box', 'Tomb of Agony'],
                'Nautilus': ['Holo-Camo', 'Reallocation Accessory', 'Void Shields'],
                'Nantucket': ['Efficient Æmber Burner', 'Lateral Thrusters', 'Torpefying Harpoon'],
                'Æmberwind': ['Requisition Writ', 'Suggestion Box'],
            }
            for trigger, companions in ship_packages.items():
                self.assertEqual(linked_triggers[trigger], companions)
                self.assertTrue(set(companions).isdisjoint(aember_titles))
            self.assertEqual(sum(not card['isToken'] for card in aember_skies), 577)
            self.assertEqual(sum(card['isToken'] for card in aember_skies), 0)
            self.assertEqual({card['house'] for card in aember_skies if not card['isToken']}, {
                'Brobnar', 'Dis', 'Ekwidon', 'Geistoid', 'Logos', 'Mars', 'Skyborn',
            })
            self.assertEqual(sorted(
                aember_counts[title] for title in aember_counts if title.startswith('Shard of ')
            ), [3] * 7)
            for icon in ('amber.png', 'capture.png', 'draw.png', 'damage.png', 'discard.png', 'power.png'):
                self.assertTrue((site / 'assets' / 'enhancements' / icon).is_file())
            app_js = (ROOT / 'web' / 'app.js').read_text(encoding='utf-8')
            self.assertIn('./assets/enhancements/', app_js)
            self.assertIn('card-enhancement-stack', app_js)
            self.assertIn('card-house-badge', app_js)
            self.assertIn("houseIcon.src = houseIconPath(card.house);", app_js)
            self.assertIn('./assets/houses/', app_js)
            for token_mapping in (
                "Ekwidon: 'Trader'", "Geistoid: 'Minion'", "Skyborn: 'Corsair'",
                "IronyxRebels: 'Minutemartian'",
            ):
                self.assertIn(token_mapping, app_js)
            self.assertIn("IronyxRebels: 'rebels.png'", app_js)
            self.assertIn('function displayText(value)', app_js)
            self.assertNotIn('Standard copy', app_js)
            self.assertIn('preview-linked-list', (ROOT / 'web' / 'index.html').read_text(encoding='utf-8'))
            styles = (ROOT / 'web' / 'styles.css').read_text(encoding='utf-8')
            self.assertIn('.card-house-badge {', styles)
            self.assertIn('grid-template-columns: repeat(5, minmax(0, 1fr))', styles)

    def test_draft_window_size_adapts_to_screen(self):
        self.assertEqual(calculate_window_size(1920, 1080), (1400, 820))
        self.assertEqual(calculate_window_size(1024, 768), (984, 688))
        self.assertEqual(calculate_window_size(800, 600), (760, 520))

    def test_sample_card_gallery_includes_gigantic_linked_power_and_house_examples(self):
        samples = build_sample_previews(card_size=(165, 231))
        captions = [caption for caption, _image in samples]
        self.assertEqual(len(samples), 4)
        self.assertIn('Gigantic', captions[0])
        self.assertIn('Linked', captions[1])
        self.assertIn('Power Counter', captions[2])
        self.assertIn('Skyborn House Enhancement', captions[3])
        self.assertTrue(all(image.size == (165, 231) for _caption, image in samples))

    def test_metadata_refresh_requires_key_and_has_clear_error(self):
        env = os.environ.copy()
        env['DOK_API_KEY'] = ''
        result = subprocess.run(
            [sys.executable, str(ROOT / 'cubeforge.py'), '--refresh-cards', '--prepare-only'],
            cwd=ROOT,
            env=env,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn('DOK_API_KEY is missing', result.stderr)
        self.assertNotIn('Traceback', result.stderr)

    def test_expanded_preset_generation_simulation_and_cubestats_report(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            cube_md = base / 'expanded.md'
            log_file = base / 'expanded.log'
            csv_file = base / 'expanded.csv'
            stats_dir = base / 'stats_out'

            diag = generate_cube(
                cards_txt=ROOT / 'data' / 'cubes' / 'expanded-10-house.txt',
                cards_json=ROOT / 'data' / 'cards.json',
                output_md=cube_md,
                log_file=log_file,
                cards_dir=ROOT / 'assets' / 'cards',
                stats_csv=csv_file,
                enable_enhancements=True,
                house_enhancements=0.05,
                seed=42,
                skip_images=True,
            )
            self.assertEqual(diag['missing_titles'], [])
            self.assertGreater(diag['gigantic_count'], 0)
            self.assertGreater(diag['linked_count'], 0)
            self.assertGreater(diag['house_enh_assigned'], 0)

            pool, _ = build_card_pool(load_cube_md(cube_md))
            self.assertEqual(len(pool), 599)
            stats_data, house_map = load_card_stats_from_json(ROOT / 'data' / 'cards.json')

            # Verify run_draft does NOT mutate caller's pool
            pool_len_before = len(pool)
            sim = simulate_drafts(pool, stats=stats_data, house_map=house_map, num_players=4, num_drafts=2, base_seed=42)
            self.assertEqual(len(pool), pool_len_before)
            self.assertEqual(sim['total_seats'], 8)
            self.assertEqual(sim['legal_decks'], 8)

            report = generate_cube_stats_report(
                out_dir=stats_dir,
                cube_md=cube_md,
                cards_json=ROOT / 'data' / 'cards.json',
                simulation_results=sim,
            )
            self.assertTrue(Path(report['markdown_report']).is_file())
            self.assertTrue(Path(report['json_report']).is_file())
            self.assertGreaterEqual(len(report['charts']), 10)
            for chart in report['charts']:
                self.assertTrue(Path(chart).is_file())


if __name__ == '__main__':
    unittest.main()
