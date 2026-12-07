"""Headless regression & integration tests for unified CubeForge."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from PIL import Image

from cube_generator import generate_cube
from deckbuilding import auto_build_best_deck, build_deck, count_house_slots, export_card
from draft_simulator import (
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
from draft_ui import (
    format_card_inspector_text,
    overlay_enhancements_and_badges,
    render_card_placeholder,
    render_house_badge,
)
from mechanics import (
    DEFAULT_LINKED_CARDS,
    ENHANCEMENT_KEYS,
    HOUSE_ENHANCEMENT_KEY,
    TOKEN_NAMES,
    card_deck_slots,
    resolve_card_image_path,
    resolve_house_icon_path,
    sanitize_filename,
)
from stats.cube_stats import generate_cube_stats_report

ROOT = Path(__file__).resolve().parents[1]


class DraftAndMechanicsTests(unittest.TestCase):
    def setUp(self):
        initialize_bot_logs(2)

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
        self.assertIsNotNone(resolve_card_image_path(ROOT / 'cards', 'Brobnar', 'Warrior'))
        self.assertIsNotNone(resolve_house_icon_path(ROOT / 'houses', 'Logos'))
        self.assertIsNotNone(resolve_house_icon_path(ROOT / 'houses', 'brobnar'))

    def test_ui_headless_rendering_helpers(self):
        placeholder = render_card_placeholder(
            'Saurian', 'Deusillus',
            profile={'cardType': 'Creature', 'amber': 0, 'power': 20, 'cardText': 'Play: Capture all amber.'},
        )
        self.assertEqual(placeholder.size, (165, 231))
        badge = render_house_badge('Saurian', size=16, houses_dir=ROOT / 'houses')
        self.assertEqual(badge.size, (16, 16))
        card_data = {
            'House': 'Saurian', 'CardTitle': 'Deusillus', 'Amber': 0,
            'Enh.Amber': 1, 'Enh.Draw': 1, 'Enh.Power': 1, HOUSE_ENHANCEMENT_KEY: 'Logos',
            'IsGigantic': True, 'LinkedCards': ['Platopelta'],
        }
        cache = {}
        overlaid = overlay_enhancements_and_badges(
            placeholder, card_data, icon_size=14,
            icons_dir=ROOT / 'icons', houses_dir=ROOT / 'houses', icon_cache=cache,
        )
        self.assertEqual(overlaid.size, (165, 231))
        self.assertGreater(len(cache), 0)
        cache_keys = list(cache)
        self.assertEqual(cache_keys[0], ('house', 'Logos', 14))
        self.assertIn(('icon', 'power.png', 14), cache)
        text = format_card_inspector_text(card_data, {'cardType': 'Creature', 'expectedAmber': 2.0})
        self.assertIn('GIGANTIC', text)
        self.assertIn('House:Logos', text)
        self.assertIn('Power×1', text)
        self.assertIn('Linked package', text)

    def test_expanded_preset_generation_simulation_and_cubestats_report(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            cube_md = base / 'expanded.md'
            log_file = base / 'expanded.log'
            csv_file = base / 'expanded.csv'
            stats_dir = base / 'stats_out'

            diag = generate_cube(
                cards_txt=ROOT / 'presets' / 'expanded.txt',
                cards_json=ROOT / 'cards' / 'cards.json',
                output_md=cube_md,
                log_file=log_file,
                cards_dir=ROOT / 'cards',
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
            self.assertEqual(len(pool), 600)
            stats_data, house_map = load_card_stats_from_json(ROOT / 'cards' / 'cards.json')

            # Verify run_draft does NOT mutate caller's pool
            pool_len_before = len(pool)
            sim = simulate_drafts(pool, stats=stats_data, house_map=house_map, num_players=4, num_drafts=2, base_seed=42)
            self.assertEqual(len(pool), pool_len_before)
            self.assertEqual(sim['total_seats'], 8)
            self.assertEqual(sim['legal_decks'], 8)

            report = generate_cube_stats_report(
                out_dir=stats_dir,
                cube_md=cube_md,
                cards_json=ROOT / 'cards' / 'cards.json',
                simulation_results=sim,
            )
            self.assertTrue(Path(report['markdown_report']).is_file())
            self.assertTrue(Path(report['json_report']).is_file())
            self.assertGreaterEqual(len(report['charts']), 10)
            for chart in report['charts']:
                self.assertTrue(Path(chart).is_file())


if __name__ == '__main__':
    unittest.main()
