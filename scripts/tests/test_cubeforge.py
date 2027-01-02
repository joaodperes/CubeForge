"""Headless regression & integration tests for unified CubeForge."""
from __future__ import annotations

import json
import os
import random
from collections import Counter
from io import BytesIO
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import unquote

from PIL import Image

from scripts.build_static_site import PRESETS as STATIC_SITE_PRESETS, _bundle_card, build_site
from scripts.cube_definition import read_cube_definition, read_cube_titles
from scripts.cube_generator import generate_cube, main as cube_generator_main
from scripts.cubeforge import prepare_cube
from scripts.deckbuilding import auto_build_best_deck, build_deck, count_house_slots, export_card
from scripts.draft_simulator import (
    _apply_house_weight,
    BEYOND_GOAL_RATE,
    HOUSE_PIVOT_RATIO,
    HOUSE_PIVOT_WEIGHT,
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
    overlay_house_corner,
    render_card_placeholder,
)
from scripts.mechanics import (
    DEFAULT_LINKED_CARDS,
    DRACONIAN_MEASURES_EXPANSION,
    ENHANCEMENT_KEYS,
    HOUSE_ENHANCEMENT_KEY,
    TOKEN_NAMES,
    assign_random_gigantic_supports,
    LINKED_CARDS_PATH,
    canonical_text,
    card_image_url_for_house,
    display_text,
    is_gigantic_card,
    is_house_scoped_image_url,
    card_deck_slots,
    normalized_title,
    requires_house_icon_overlay,
    resolve_card_image_path,
    resolve_house_icon_path,
    sanitize_filename,
)
from scripts.paths import (
    CUBE_LISTS,
    CUBE_PRESETS,
    GENERATED_BOT_PICKS_DIR,
    GENERATED_DECKS_DIR,
    load_cube_presets,
)
from scripts.rulesets import (
    DEFAULT_RULESET_NAME,
    RULESETS,
    effective_max_players,
    load_rulesets,
    picks_per_player,
    resolve_ruleset,
)
from scripts.sample_cards import build_sample_previews
from scripts.stats.cube_stats import generate_cube_stats_report

ROOT = Path(__file__).resolve().parents[2]


class DraftAndMechanicsTests(unittest.TestCase):
    def setUp(self):
        initialize_bot_logs(2)

    def test_preset_catalog_is_canonical_and_omits_missing_recipe_files(self):
        self.assertEqual(
            [preset['name'] for preset in CUBE_PRESETS],
            ['full', 'aember-skies', 'draconian-measures'],
        )
        for preset in CUBE_PRESETS:
            self.assertEqual(CUBE_LISTS[preset['name']].name, f"{preset['name']}.txt")
        self.assertNotIn('expanded', CUBE_LISTS)
        self.assertNotIn('old-school', CUBE_LISTS)
        self.assertNotIn('enhancement-test', CUBE_LISTS)
        self.assertFalse((ROOT / 'data' / 'cubes' / 'enhancement-test.txt').exists())

        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            (base / 'present.txt').write_text('Test Card\n', encoding='utf-8')
            manifest = base / 'catalog.json'
            manifest.write_text(json.dumps([
                {'id': 1, 'name': 'present', 'displayName': 'Present'},
                {'id': 2, 'name': 'missing', 'displayName': 'Missing'},
            ]), encoding='utf-8')
            available = load_cube_presets(manifest, base)
        self.assertEqual([preset['name'] for preset in available], ['present'])

    def test_shipped_presets_keep_full_base_and_draconian_measures_houses(self):
        records = json.loads((ROOT / 'data' / 'cards.json').read_text(encoding='utf-8'))
        by_title = {}
        for record in records:
            title = record.get('cardTitle')
            if title:
                by_title.setdefault(normalized_title(title), record)

        def houses_for(preset):
            titles = read_cube_titles(CUBE_LISTS[preset], ROOT / 'data' / 'cards.json')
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
        self.assertEqual(houses_for('full'), base_houses)
        draconian_houses = houses_for('draconian-measures')
        self.assertTrue({
            'Ekwidon', 'Geistoid', 'Mars', 'Ouboros', 'Shadows', 'Skyborn', 'Unfathomable',
        }.issubset(draconian_houses))
        self.assertNotIn('Ouboros', TOKEN_NAMES)

    def test_set_based_sample_cubes_follow_rarity_dedupe_reprints_and_package_links(self):
        records = json.loads((ROOT / 'data' / 'cards.json').read_text(encoding='utf-8'))
        selected_sets = {
            'aember-skies': {'AEMBER_SKIES'},
            'draconian-measures': {DRACONIAN_MEASURES_EXPANSION},
        }
        copies_by_rarity = {'Common': 3, 'Uncommon': 2}
        definitions = {
            preset: read_cube_definition(CUBE_LISTS[preset], cards=records)
            for preset in selected_sets
        }
        expected_total = {'aember-skies': 573, 'draconian-measures': 527}

        for preset, expansion_names in selected_sets.items():
            support_keys = {
                normalized_title(title) for title in definitions[preset]['gigantic_support_pool']
            }
            rarity_by_title = {}
            token_by_title = {}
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
                        token_by_title[title] = bool(record.get('token', False))
            set_keys = {normalized_title(title) for title in rarity_by_title}
            linked_companion_keys = {
                normalized_title(companion)
                for trigger, companions in DEFAULT_LINKED_CARDS.items()
                if normalized_title(trigger) in set_keys
                for companion in companions
                if normalized_title(companion) in set_keys
                and normalized_title(companion) != normalized_title(trigger)
            }
            expected = Counter({
                normalized_title(title): copies_by_rarity.get(rarity, 1)
                for title, rarity in rarity_by_title.items()
                if not token_by_title[title]
                and normalized_title(title) not in linked_companion_keys
                and normalized_title(title) not in support_keys
            })
            for title in expected:
                if title.startswith(normalized_title('Shard of ')):
                    expected[title] = 3
            actual = Counter(
                normalized_title(entry['title']) for entry in definitions[preset]['entries']
            )
            with self.subTest(preset=preset):
                self.assertEqual(actual, expected)
                self.assertEqual(sum(actual.values()), expected_total[preset])
                self.assertTrue(all(actual[title] == 3 for title in actual if title.startswith('Shard of ')))

    def test_global_linked_packages_preserve_counts_and_new_companions(self):
        expected_packages = {
            "Flint's Map": ["Flint's Legend", "Flint's Stash", 'Treasure Island'],
            'Titan Sentry': ['Empyrean Charge'],
            'Eruption': ['Armored Spikes', 'Bigger Guns for Everyone'],
            'Helichopper': ['Banshee Suit', 'Ethereal Adaptor'],
            'Saucer 149': ['Gamma Blaster', 'Stealth Modifications'],
            'Talon of Invidius': ['Pendra’s Box', 'Tomb of Agony'],
            'Nautilus': ['Holo-Camo', 'Reallocation Accessory', 'Void Shields'],
            'Nantucket': ['Efficient Æmber Burner', 'Lateral Thrusters', 'Torpefying Harpoon'],
            'Æmberwind': ['Requisition Writ', 'Suggestion Box'],
            'Ortannu the Chained': ['Ortannus Binding'] * 2,
            'Omnipus': ['Tentaclid'] * 4,
            'Thing from the Deep': ['Open the Seal'] * 3,
            'Routine Job': ['Routine Job', 'Routine Job'],
            'Dreamcall': ['Dreamcall', 'Dreamcall'],
            'Groundbreaking Discovery': [
                'Reckless Experimentation', 'Rooftop Laboratory', 'Dr. Verokter',
            ],
        }
        self.assertTrue(LINKED_CARDS_PATH.is_file())
        self.assertEqual(
            json.loads(LINKED_CARDS_PATH.read_text(encoding='utf-8')),
            DEFAULT_LINKED_CARDS,
        )
        for trigger, companions in expected_packages.items():
            self.assertEqual(DEFAULT_LINKED_CARDS[trigger], companions)
        for gigantic in ('Deusillus', 'Niffle Kong', 'Ultra Gravitron'):
            self.assertNotIn(gigantic, DEFAULT_LINKED_CARDS)
        self.assertNotIn('It’s Coming...', [name for links in DEFAULT_LINKED_CARDS.values() for name in links])

        records = json.loads((ROOT / 'data' / 'cards.json').read_text(encoding='utf-8'))
        by_title = {record.get('cardTitle'): record for record in records if record.get('cardTitle')}
        aem = chr(0x00c6)
        self.assertEqual(by_title[aem + 'mberwind']['cardTitle'], aem + 'mberwind')
        self.assertEqual(by_title['Efficient ' + aem + 'mber Burner']['cardTitle'], 'Efficient ' + aem + 'mber Burner')
        self.assertEqual(display_text(aem + 'mberwind'), 'aemberwind')
        self.assertEqual(canonical_text(aem + 'mberwind'), aem + 'mberwind')
        self.assertEqual(sanitize_filename(aem + 'mberwind'), aem + 'mberwind')
        self.assertEqual(normalized_title(aem + 'mberwind'), normalized_title('aemberwind'))
        exported = export_card({
            'CardTitle': aem + 'mberwind',
            'LinkedCards': [aem + 'mberwind'],
        }, 0)
        self.assertEqual(exported['card'], aem + 'mberwind')
        self.assertEqual(exported['linked_cards'], [aem + 'mberwind'])
        self.assertEqual(by_title['Pendra’s Box']['cardTitle'], 'Pendra’s Box')
        self.assertEqual(by_title['It’s Coming...']['cardTitle'], 'It’s Coming...')
        self.assertIn('Dr. Verokter', by_title)
        self.assertEqual(len(by_title['Tomes Gigantica']['houses']), 13)
        self.assertFalse(by_title['Tomes Gigantica']['big'])
        self.assertTrue(by_title['The Golden Queen']['big'])
        self.assertNotIn('Tomes Gigantica', DEFAULT_LINKED_CARDS)

    def test_self_linked_trigger_adds_exactly_its_declared_extra_copies(self):
        trigger = {
            'House': 'Dis', 'CardTitle': 'Self-Link Trigger', 'CopyId': 'trigger-1',
            'LinkedCards': ['Self-Link Trigger', 'Self-Link Trigger'],
        }
        chosen = {
            'Dis': [trigger] + [
                {'House': 'Dis', 'CardTitle': f'Dis Filler {index}', 'CopyId': f'dis-{index}'}
                for index in range(5)
            ],
            'Logos': [
                {'House': 'Logos', 'CardTitle': f'Logos Filler {index}', 'CopyId': f'logos-{index}'}
                for index in range(6)
            ],
            'Brobnar': [
                {'House': 'Brobnar', 'CardTitle': f'Brobnar Filler {index}', 'CopyId': f'brobnar-{index}'}
                for index in range(6)
            ],
        }
        deck = build_deck(chosen)
        linked = [
            card for card in deck['cards']
            if card.get('is_linked') and card['card'] == 'Self-Link Trigger'
        ]
        self.assertEqual(deck['linked_cards_added'], 2)
        self.assertEqual(len(linked), 2)
        self.assertEqual({card['house'] for card in linked}, {'Dis'})
        self.assertEqual(deck['tokens_per_house']['Dis'], 4)
        self.assertEqual(len(deck['cards']), 36)

    def test_routine_job_self_link_adds_two_extra_copies_in_deck_export(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            recipe = base / 'routine-job.txt'
            metadata = base / 'cards.json'
            titles = ['Routine Job'] + [f'Shadows Card {index}' for index in range(1, 4)]
            titles += [f'Dis Card {index}' for index in range(1, 7)]
            titles += [f'Logos Card {index}' for index in range(1, 7)]
            recipe.write_text('\n'.join(titles) + '\n', encoding='utf-8')
            records = []
            for title in titles[:4]:
                records.append({
                    'cardTitle': title,
                    'houses': ['Shadows'],
                    'cardType': 'Action' if title == 'Routine Job' else 'Creature',
                    'amber': 0,
                    'token': False,
                })
            for title in titles[4:10]:
                records.append({
                    'cardTitle': title,
                    'houses': ['Dis'],
                    'cardType': 'Creature',
                    'amber': 0,
                    'token': False,
                })
            for title in titles[10:]:
                records.append({
                    'cardTitle': title,
                    'houses': ['Logos'],
                    'cardType': 'Creature',
                    'amber': 0,
                    'token': False,
                })
            metadata.write_text(json.dumps(records), encoding='utf-8')
            cube = base / 'cube.md'
            diagnostics = generate_cube(
                cards_txt=recipe,
                cards_json=metadata,
                output_md=cube,
                log_file=base / 'cube.log',
                cards_dir=base / 'assets' / 'cards',
                stats_csv=None,
                seed=42,
                skip_images=True,
            )
            pool, _ = build_card_pool(load_cube_md(cube))
            routine_job = next(card for card in pool if card['CardTitle'] == 'Routine Job')
            self.assertEqual(routine_job['LinkedCards'], ['Routine Job', 'Routine Job'])
            self.assertEqual(card_deck_slots(routine_job), 3)
            self.assertEqual(diagnostics['linked_count'], 1)

            deck = auto_build_best_deck(pool, stats={})
            self.assertIsNotNone(deck)
            routine_entries = [card for card in deck['cards'] if card['card'] == 'Routine Job']
            self.assertEqual(len(routine_entries), 3)
            self.assertEqual(sum(bool(card.get('is_linked')) for card in routine_entries), 2)
            self.assertEqual(deck['linked_cards_added'], 2)

    def test_display_fallback_preserves_canonical_card_and_image_keys(self):
        records = json.loads((ROOT / 'data' / 'cards.json').read_text(encoding='utf-8'))
        aem = chr(0x00c6)
        card = next(record for record in records if record.get('cardTitle') == aem + 'mberwind')
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            recipe = base / 'cube.txt'
            cube = base / 'cube.md'
            csv_out = base / 'cube.csv'
            log = base / 'cube.log'
            metadata = base / 'cards.json'
            recipe.write_text('aemberwind\n', encoding='utf-8')
            metadata.write_text(json.dumps([card]), encoding='utf-8')
            generate_cube(
                cards_txt=recipe,
                cards_json=metadata,
                output_md=cube,
                log_file=log,
                stats_csv=csv_out,
                cards_dir=ROOT / 'assets' / 'cards',
                skip_images=True,
                seed=42,
            )
            cube_text = cube.read_text(encoding='utf-8')
            csv_text = csv_out.read_text(encoding='utf-8')
            self.assertIn(aem + 'mberwind', cube_text)
            self.assertIn(aem + 'mberwind', csv_text)
            self.assertIn('[aemberwind.png]', cube_text)
            self.assertIn('Ekwidon:' + aem + 'mberwind:1', cube_text)
            self.assertIn('%C3%86mberwind.png', cube_text)
            parsed = load_cube_md(cube)[0]
            self.assertEqual(parsed['CardTitle'], aem + 'mberwind')
            expected_art = ROOT / 'assets' / 'cards' / 'Ekwidon' / (aem + 'mberwind.png')
            self.assertEqual(Path(parsed['ImageLink']).resolve(), expected_art.resolve())
            self.assertEqual(
                resolve_card_image_path(
                    ROOT / 'assets' / 'cards', parsed['House'], parsed['CardTitle'], parsed['ImageLink'],
                ),
                expected_art,
            )

    def test_recipe_auto_includes_big_metadata_without_card_type_or_house_expansion(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            recipe = base / 'cube.txt'
            metadata = base / 'cards.json'
            cube = base / 'cube.md'
            recipe.write_text(
                '# @include-big\n'
                'Dis Base\n'
                'Logos Base\n'
                'Listed Big Upgrade\n',
                encoding='utf-8',
            )
            records = [
                {'cardTitle': 'Dis Base', 'houses': ['Dis'], 'cardType': 'Creature', 'big': False},
                {'cardTitle': 'Logos Base', 'houses': ['Logos'], 'cardType': 'Artifact', 'big': False},
                {'cardTitle': 'Oversized Action', 'houses': ['Dis'], 'cardType': 'Action', 'big': True},
                {'cardTitle': 'Listed Big Upgrade', 'houses': ['Logos'], 'cardType': 'Upgrade', 'big': True},
                {'cardTitle': 'Outside Oversized Card', 'houses': ['Ekwidon'], 'cardType': 'Action', 'big': True},
            ]
            metadata.write_text(json.dumps(records), encoding='utf-8')

            titles = read_cube_titles(recipe, metadata)
            self.assertIn('Oversized Action', titles)
            self.assertEqual(Counter(titles)['Listed Big Upgrade'], 1)
            self.assertNotIn('Outside Oversized Card', titles)

            diag = generate_cube(
                cards_txt=recipe,
                cards_json=metadata,
                output_md=cube,
                log_file=base / 'cube.log',
                stats_csv=None,
                seed=42,
                skip_images=True,
            )
            pool, _ = build_card_pool(load_cube_md(cube))
            action_copy = next(row for row in diag['pool'] if row['title'] == 'Oversized Action')
            action = next(card for card in pool if card['CardTitle'] == 'Oversized Action')
            self.assertEqual(action_copy['card_type'], 'Action')
            self.assertEqual(action_copy['is_gigantic'], 'Yes')
            self.assertTrue(action['IsGigantic'])
            self.assertEqual(card_deck_slots(action), 2)
            self.assertEqual(action['LinkedCards'], [])
            self.assertFalse(diag['manual_enhancements'])
            self.assertEqual(diag['gigantic_support_pool'], [])
            self.assertEqual(diag['gigantic_count'], 2)
            self.assertEqual({card['House'] for card in pool}, {'Dis', 'Logos'})

    def test_requested_gigantics_are_metadata_marked_and_cube_recipe_supports_are_manual(self):
        records = json.loads((ROOT / 'data' / 'cards.json').read_text(encoding='utf-8'))
        by_title = {
            normalized_title(record.get('cardTitle', '')): record
            for record in records if record.get('cardTitle')
        }
        requested_gigantics = (
            'Tormax', 'Wretched Anathema', 'The Golden Queen', 'Gigantor',
            'Horizon Saber', 'Ultra Gravitron', 'Monster Zero', 'Kulsha',
            'Ascendant Hester', 'Sirs Colossus', 'Bawretchadontius', 'Deusillus',
            'Boosted B4-RRY', 'Dodger’s 10', 'Zomok', 'Cadet Allison', 'J43G3R V',
            'Hydrogan', 'Niffle Kong', 'Titanic Bumblebird',
        )
        for title in requested_gigantics:
            record = by_title.get(normalized_title(title))
            self.assertIsNotNone(record, title)
            self.assertTrue(is_gigantic_card(record), title)

        self.assertFalse((ROOT / 'data' / 'gigantic_support_cards.json').exists())
        for gigantic in ('Deusillus', 'Niffle Kong', 'Ultra Gravitron'):
            self.assertNotIn(gigantic, DEFAULT_LINKED_CARDS)

        recipe_path = ROOT / 'data' / 'cubes' / 'draconian-measures.txt'
        definition = read_cube_definition(recipe_path, cards=records)
        support_pool = [
            'Build Your Champion', 'Digging Up the Monster', 'Tomes Gigantica',
        ]
        self.assertEqual(definition['gigantic_support_pool'], support_pool)
        generic_linked_titles = {
            normalized_title(title)
            for trigger, companions in DEFAULT_LINKED_CARDS.items()
            for title in (trigger, *companions)
        }
        self.assertTrue({normalized_title(title) for title in support_pool}.isdisjoint(generic_linked_titles))
        self.assertTrue(definition['manual_gigantic_supports'])
        expected_assignments = {
            'The Golden Queen': 'Tomes Gigantica',
            'Gigantor': 'Build Your Champion',
            'Monster Zero': 'Build Your Champion',
            'Kulsha': 'Tomes Gigantica',
            'Boosted B4-RRY': 'Digging Up the Monster',
            'Zomok': 'Build Your Champion',
            'Hydrogan': 'Build Your Champion',
        }
        actual_assignments = {
            entry['title']: entry['gigantic_support']
            for entry in definition['entries'] if entry['gigantic_support']
        }
        self.assertEqual(actual_assignments, expected_assignments)
        self.assertTrue(set(support_pool).isdisjoint(entry['title'] for entry in definition['entries']))

        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            diagnostics = generate_cube(
                cards_txt=recipe_path,
                cards_json=ROOT / 'data' / 'cards.json',
                output_md=base / 'cube.md',
                log_file=base / 'cube.log',
                stats_csv=None,
                seed=42,
                skip_images=True,
            )
            self.assertEqual(diagnostics['gigantic_support_pool'], support_pool)
            self.assertTrue(diagnostics['manual_gigantic_supports'])
            self.assertEqual(diagnostics['gigantic_count'], 7)
            giant_rows = [row for row in diagnostics['pool'] if row['is_gigantic'] == 'Yes']
            self.assertEqual({row['title']: row['linked_cards'] for row in giant_rows}, {
                title: [support] for title, support in expected_assignments.items()
            })
            parsed_pool, _ = build_card_pool(load_cube_md(base / 'cube.md'))
            parsed_gigantics = [row for row in parsed_pool if row['IsGigantic']]
            self.assertEqual(len(parsed_gigantics), 7)
            self.assertTrue(all(len(row['LinkedCards']) == 1 for row in parsed_gigantics))
            self.assertTrue(all(
                row['CardTitle'] not in support_pool for row in parsed_pool
            ))

    def test_gigantic_supports_are_recipe_scoped_seeded_and_replaced_per_copy(self):
        support_pool = ['Build Your Champion', 'Digging Up the Monster', 'Tomes Gigantica']
        physical_copies = [
            {
                'CardTitle': f'DM Gigantic {index + 1}',
                'CopyId': f'dm-big-{index + 1}',
                'IsGigantic': True,
                'LinkedCards': ['Existing non-support companion', support_pool[0]],
            }
            for index in range(7)
        ] + [{'CardTitle': 'Regular card', 'CopyId': 'regular-1', 'IsGigantic': False}]
        first = assign_random_gigantic_supports(physical_copies, support_pool, random.Random(42))
        second = assign_random_gigantic_supports(physical_copies, support_pool, random.Random(42))
        first_assignments = [row['LinkedCards'][-1] for row in first if row.get('IsGigantic')]
        second_assignments = [row['LinkedCards'][-1] for row in second if row.get('IsGigantic')]
        self.assertEqual(first_assignments, second_assignments)
        self.assertEqual(len(first_assignments), 7)
        self.assertLess(len(set(first_assignments)), 7, 'support choices are made with replacement')
        self.assertTrue(set(first_assignments).issubset(support_pool))
        self.assertTrue(all(
            row['LinkedCards'][0] == 'Existing non-support companion'
            and len(row['LinkedCards']) == 2
            for row in first if row.get('IsGigantic')
        ))
        self.assertEqual(
            physical_copies[0]['LinkedCards'],
            ['Existing non-support companion', support_pool[0]],
        )

        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            recipe = base / 'invalid-support.txt'
            recipe.write_text(
                '# @gigantic-support-pool: Support A\n'
                '# @manual-gigantic-supports\n'
                'Big One | GiganticSupport=Support B\n',
                encoding='utf-8',
            )
            metadata = base / 'cards.json'
            metadata.write_text(json.dumps([
                {'cardTitle': 'Big One', 'houses': ['Dis'], 'cardType': 'Creature', 'big': True},
                {'cardTitle': 'Support A', 'houses': ['Dis'], 'cardType': 'Action'},
                {'cardTitle': 'Support B', 'houses': ['Dis'], 'cardType': 'Action'},
            ]), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'not in this recipe'):
                generate_cube(
                    cards_txt=recipe,
                    cards_json=metadata,
                    output_md=base / 'bad.md',
                    log_file=base / 'bad.log',
                    stats_csv=None,
                    skip_images=True,
                )

    def test_manual_recipe_assignments_are_per_copy_and_disable_auto_distribution(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            recipe = base / 'manual-cube.txt'
            metadata = base / 'cards.json'
            recipe.write_text(
                '# @manual-enhancements\n'
                'Brobnar Base | Enh.Amber=1, Enh.Draw=1\n'
                'Brobnar Base | Enh.Capture=2\n'
                'Dis Creature\n',
                encoding='utf-8',
            )
            cards = [
                {
                    'cardTitle': 'Brobnar Base', 'houses': ['Brobnar'],
                    'cardType': 'Creature', 'amber': 0,
                    'extraCardInfo': {'enhancementDamage': 2},
                },
                {'cardTitle': 'Dis Creature', 'houses': ['Dis'], 'cardType': 'Creature', 'amber': 0},
            ]
            metadata.write_text(json.dumps(cards), encoding='utf-8')
            definition = read_cube_definition(recipe, cards=cards)
            self.assertTrue(definition['manual_enhancements'])
            self.assertEqual(definition['entries'][0]['enhancements'], {'Enh.Amber': 1, 'Enh.Draw': 1})

            manual = generate_cube(
                cards_txt=recipe,
                cards_json=metadata,
                output_md=base / 'manual.md',
                log_file=base / 'manual.log',
                stats_csv=None,
                seed=19,
                skip_images=True,
            )
            copies = [row for row in manual['pool'] if row['title'] == 'Brobnar Base']
            self.assertEqual(manual['manual_enhancements'], True)
            self.assertEqual(copies[0]['enh_counts']['extraCardInfo.enhancementAmber'], 1)
            self.assertEqual(copies[0]['enh_counts']['extraCardInfo.enhancementDraw'], 1)
            self.assertEqual(copies[1]['enh_counts']['extraCardInfo.enhancementCapture'], 2)
            self.assertEqual(copies[1]['current_enh_total'], 2)
            self.assertEqual(manual['enh_totals']['extraCardInfo.enhancementDamage'], 0)
            self.assertEqual(manual['enhancement_inventory']['extraCardInfo.enhancementDamage'], 4)
            self.assertEqual(manual['enh_assigned']['extraCardInfo.enhancementDamage'], 0)

            automatic = generate_cube(
                cards_txt=recipe,
                cards_json=metadata,
                output_md=base / 'automatic.md',
                log_file=base / 'automatic.log',
                stats_csv=None,
                seed=19,
                skip_images=True,
                manual_enhancements=False,
            )
            self.assertFalse(automatic['manual_enhancements'])
            self.assertEqual(automatic['enh_assigned'], automatic['enhancement_inventory'])
            self.assertEqual(automatic['enh_assigned']['extraCardInfo.enhancementDamage'], 4)

            recipe.write_text('Brobnar Base\n', encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'no manual enhancement assignments'):
                generate_cube(
                    cards_txt=recipe,
                    cards_json=metadata,
                    output_md=base / 'invalid.md',
                    log_file=base / 'invalid.log',
                    stats_csv=None,
                    manual_enhancements=True,
                )

    def test_variable_assignments_share_as_designed_and_seeded_random_modes(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            recipe = base / 'variable-recipe.txt'
            metadata = base / 'cards.json'
            recipe.write_text(
                '# @house-enhancement-rate: 0.5\n'
                '# @gigantic-support-pool: Support A\n'
                '# @gigantic-support-pool: Support B\n'
                'Alpha Anchor\n'
                'Beta Anchor\n'
                'Flexible Card | House=HouseBeta; Enh.Draw=1; Enh.House=HouseAlpha\n'
                'Flexible Card\n'
                'Big Unit | GiganticSupport=Support A\n'
                'Big Unit\n',
                encoding='utf-8',
            )
            records = [
                {
                    'cardTitle': 'Alpha Anchor', 'houses': ['HouseAlpha'], 'cardType': 'Creature',
                    'amber': 4, 'extraCardInfo': {'enhancementAmber': 2},
                },
                {'cardTitle': 'Beta Anchor', 'houses': ['HouseBeta'], 'cardType': 'Creature', 'amber': 0},
                {'cardTitle': 'Flexible Card', 'houses': ['HouseAlpha', 'HouseBeta'], 'cardType': 'Action', 'amber': 0},
                {'cardTitle': 'Big Unit', 'houses': ['HouseAlpha'], 'cardType': 'Creature', 'big': True, 'amber': 0},
                {'cardTitle': 'Support A', 'houses': ['HouseBeta'], 'cardType': 'Action'},
                {'cardTitle': 'Support B', 'houses': ['HouseAlpha'], 'cardType': 'Action'},
            ]
            metadata.write_text(json.dumps(records), encoding='utf-8')
            definition = read_cube_definition(recipe, cards=records)
            self.assertTrue(definition['manual_assignments'])
            self.assertTrue(definition['manual_house_assignments'])
            self.assertTrue(definition['manual_house_enhancements'])
            self.assertTrue(definition['manual_gigantic_supports'])
            self.assertFalse(definition['require_manual_gigantic_supports'])
            self.assertEqual(definition['entries'][2]['house'], 'HouseBeta')
            self.assertEqual(definition['entries'][2]['house_enhancement'], 'HouseAlpha')

            as_designed = generate_cube(
                cards_txt=recipe, cards_json=metadata,
                output_md=base / 'as-designed.md', log_file=base / 'as-designed.log',
                stats_csv=base / 'as-designed.csv', seed=31, skip_images=True, as_designed=True,
            )
            flexible_copies = [row for row in as_designed['pool'] if row['title'] == 'Flexible Card']
            self.assertEqual([row['house'] for row in flexible_copies], ['HouseBeta', 'HouseAlpha'])
            self.assertEqual(flexible_copies[0]['enh_counts']['extraCardInfo.enhancementDraw'], 1)
            self.assertEqual(flexible_copies[1]['enh_counts']['extraCardInfo.enhancementDraw'], 0)
            self.assertEqual(flexible_copies[0]['enh_house'], 'HouseAlpha')
            self.assertEqual(as_designed['house_enhancements_assigned'], 1)
            stats_csv_text = (base / 'as-designed.csv').read_text(encoding='utf-8')
            self.assertIn('Enh.House', stats_csv_text.splitlines()[0])
            self.assertIn(';HouseAlpha', stats_csv_text)
            as_designed_bigs = [row for row in as_designed['pool'] if row['title'] == 'Big Unit']
            self.assertEqual(len(as_designed_bigs), 2)
            self.assertEqual(as_designed_bigs[0]['linked_cards'], ['Support A'])
            self.assertIn(as_designed_bigs[1]['linked_cards'][-1], {'Support A', 'Support B'})
            self.assertTrue(as_designed['manual_gigantic_supports'])

            required_recipe = base / 'required-supports.txt'
            required_recipe.write_text(
                '# @gigantic-support-pool: Support A\n'
                '# @gigantic-support-pool: Support B\n'
                '# @manual-gigantic-supports\n'
                'Big Unit | GiganticSupport=Support A\n'
                'Big Unit\n',
                encoding='utf-8',
            )
            with self.assertRaisesRegex(ValueError, 'for every physical copy'):
                generate_cube(
                    cards_txt=required_recipe, cards_json=metadata,
                    output_md=base / 'required.md', log_file=base / 'required.log',
                    stats_csv=None, seed=31, skip_images=True, as_designed=True,
                )

            randomized_runs = []
            for suffix in ('first', 'repeat'):
                randomized_runs.append(generate_cube(
                    cards_txt=recipe, cards_json=metadata,
                    output_md=base / f'{suffix}.md', log_file=base / f'{suffix}.log',
                    stats_csv=None, seed=31, skip_images=True, as_designed=False,
                ))
            self.assertFalse(randomized_runs[0]['manual_enhancements'])
            self.assertFalse(randomized_runs[0]['manual_gigantic_supports'])
            self.assertEqual(randomized_runs[0]['enh_assigned']['extraCardInfo.enhancementAmber'], 2)
            self.assertEqual(randomized_runs[0]['enh_assigned']['extraCardInfo.enhancementDraw'], 0)
            self.assertEqual(randomized_runs[0]['house_enhancements_assigned'], 3)
            for run in randomized_runs:
                for row in run['pool']:
                    total_icons = (
                        sum(row['enh_counts'].values()) + bool(row['enh_house']) + row['amber']
                    )
                    self.assertLessEqual(total_icons, 5)
                    if row['enh_house']:
                        self.assertNotEqual(row['enh_house'], row['house'])
                big_copies = [row for row in run['pool'] if row['title'] == 'Big Unit']
                self.assertEqual(len(big_copies), 2)
                self.assertTrue(all(
                    row['linked_cards'][-1] in {'Support A', 'Support B'}
                    for row in big_copies
                ))
            signature = lambda run: [
                (row['copy_id'], row['house'], row['enh_house'], row['enh_counts'], row['linked_cards'])
                for row in run['pool']
            ]
            self.assertEqual(signature(randomized_runs[0]), signature(randomized_runs[1]))
            exact_count = generate_cube(
                cards_txt=recipe, cards_json=metadata,
                output_md=base / 'exact-count.md', log_file=base / 'exact-count.log',
                stats_csv=None, seed=31, skip_images=True, as_designed=False,
                house_enhancement_rate=1,
            )
            self.assertEqual(exact_count['house_enhancements_assigned'], 1)
            self.assertEqual(exact_count['house_enhancement_target'], 1)

    def test_generator_entry_point_passes_randomized_mode_and_house_rate(self):
        with (
            patch.dict(os.environ, {
                'CUBEFORGE_ASSIGNMENT_MODE': 'randomized',
                'CUBEFORGE_HOUSE_ENHANCEMENT_RATE': '0.1',
            }, clear=True),
            patch('scripts.cube_generator.load_local_env'),
            patch('scripts.cube_generator.generate_cube', return_value={
                'output_md': 'generated.md', 'log_file': 'generated.log',
            }) as generate,
        ):
            cube_generator_main()

        kwargs = generate.call_args.kwargs
        self.assertFalse(kwargs['as_designed'])
        self.assertEqual(kwargs['house_enhancement_rate'], '0.1')
        self.assertTrue(Path(kwargs['output_md']).stem.endswith('-randomized'))
        self.assertEqual(
            Path(kwargs['stats_csv']),
            Path(kwargs['output_md']).with_suffix('.csv'),
        )

    def test_house_enhancement_is_counted_in_statistics(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            csv_path = base / 'cube-stats.csv'
            csv_path.write_text(
                'House;CardTitle;CopyId;IsToken;IsGigantic;Rarity;'
                'AmberControl;ExpectedAmber;ArtifactControl;CreatureControl;Efficiency;Recursion;'
                'Amber;Enh.Amber;Enh.Capture;Enh.Draw;Enh.Damage;Enh.Discard;Enh.Power;Enh.House\n'
                'HouseAlpha;Card With House Pip;copy-1;No;No;;0;0;0;0;0;0;0;0;0;0;0;0;0;HouseBeta\n'
                'HouseBeta;Plain Card;copy-2;No;No;;0;0;0;0;0;0;0;0;0;0;0;0;0;\n',
                encoding='utf-8',
            )
            report = generate_cube_stats_report(
                out_dir=base / 'report', csv_path=csv_path,
            )
            self.assertEqual(report['enhancements_total']['Enh.House'], 1)
            by_house = {row['House']: row for row in report['per_house']}
            self.assertEqual(by_house['HouseAlpha']['HouseEnhancements'], 1)
            self.assertEqual(by_house['HouseAlpha']['EnhPips'], 1)
            self.assertEqual(by_house['HouseBeta']['HouseEnhancements'], 0)

    def test_house_enhancement_contributes_to_auto_deck_priority(self):
        token_names = {
            'HouseAlpha': 'Alpha Filler',
            'HouseBeta': 'Beta Filler',
            'HouseGamma': 'Gamma Filler',
        }
        drafted = [
            {
                'House': 'HouseAlpha', 'CardTitle': f'Alpha {index}',
                'CopyId': f'alpha-{index}',
            }
            for index in range(12)
        ]
        drafted.append({
            'House': 'HouseAlpha', 'CardTitle': 'Alpha House-Pip', 'CopyId': 'alpha-house-pip',
            HOUSE_ENHANCEMENT_KEY: 'HouseGamma',
        })
        for house, slug in (('HouseBeta', 'beta'), ('HouseGamma', 'gamma')):
            drafted.extend({
                'House': house, 'CardTitle': f'{slug.title()} {index}',
                'CopyId': f'{slug}-{index}',
            } for index in range(6))

        with patch('scripts.deckbuilding.TOKEN_NAMES', token_names):
            deck = auto_build_best_deck(drafted)
        self.assertIsNotNone(deck)
        selected = [card for card in deck['cards'] if card.get('copy_id') == 'alpha-house-pip']
        self.assertEqual(len(selected), 1)
        self.assertEqual(selected[0]['house_enhancement'], 'HouseGamma')

    def test_simulation_counts_house_enhancements_as_pips(self):
        synthetic_pick = {
            'House': 'HouseAlpha', 'CardTitle': 'Synthetic Copy',
            'CopyId': 'synthetic-copy-1', HOUSE_ENHANCEMENT_KEY: 'HouseBeta',
        }
        synthetic_deck = {
            'houses': [],
            'cards': [{
                'card': 'Synthetic Copy',
                'enhancements': {'Enh.Draw': 2},
                'house_enhancement': 'HouseBeta',
            }],
            'tokens_per_house': {},
            'gigantic_count': 0,
            'linked_cards_added': 0,
        }
        with (
            patch('scripts.draft_simulator.run_draft', return_value=[[synthetic_pick]]),
            patch('scripts.draft_simulator.auto_build_best_deck', return_value=synthetic_deck),
        ):
            report = simulate_drafts(
                [synthetic_pick], stats={}, house_map={}, num_players=1, num_drafts=1,
            )
        self.assertEqual(report['avg_enh_pips_per_deck'], 3.0)

    def test_assigned_house_badge_and_flexible_card_art_stay_distinct(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            recipe = base / 'cube.txt'
            metadata = base / 'cards.json'
            cards_dir = base / 'assets' / 'cards'
            recipe.write_text('Logos Base\nMars Base\nFalcron\n', encoding='utf-8')
            metadata.write_text(json.dumps([
                {'cardTitle': 'Logos Base', 'houses': ['Logos'], 'cardType': 'Creature'},
                {'cardTitle': 'Mars Base', 'houses': ['Mars'], 'cardType': 'Creature'},
                {'cardTitle': 'Falcron', 'houses': ['Mars', 'Logos'], 'cardType': 'Creature'},
            ]), encoding='utf-8')
            art = cards_dir / 'Mars' / 'Falcron.png'
            art.parent.mkdir(parents=True)
            Image.new('RGBA', (30, 42), (10, 20, 30, 255)).save(art)
            forced_assignments = (
                {'Logos Base': ['Logos'], 'Mars Base': ['Mars'], 'Falcron': ['Logos']},
                ['Logos', 'Mars'],
                Counter({'Logos': 2, 'Mars': 1}),
            )
            with patch('scripts.cube_generator._assign_copy_houses', return_value=forced_assignments):
                diagnostics = generate_cube(
                    cards_txt=recipe,
                    cards_json=metadata,
                    output_md=base / 'cube.md',
                    log_file=base / 'cube.log',
                    cards_dir=cards_dir,
                    stats_csv=None,
                    seed=7,
                    skip_images=True,
                )
            falcron = next(row for row in diagnostics['pool'] if row['title'] == 'Falcron')
            self.assertEqual(falcron['house'], 'Logos')
            self.assertEqual(falcron['image_house'], 'Mars')
            self.assertEqual(falcron['img_path'], 'Mars/Falcron.png')
            self.assertEqual(resolve_card_image_path(
                cards_dir, 'Logos', 'Falcron', candidate_houses=['Mars', 'Logos'],
            ), art)
            app_js = (ROOT / 'web' / 'app.js').read_text(encoding='utf-8')
            styles = (ROOT / 'web' / 'styles.css').read_text(encoding='utf-8')
            self.assertIn('card.imageHouse === card.house', app_js)
            self.assertIn('left: 7.5%', styles)
            self.assertIn('className = \'card-enhancement-stack\'', app_js)

    def test_cube_generation_uses_assigned_house_specific_face(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            recipe = base / 'cube.txt'
            metadata = base / 'cards.json'
            cards_dir = base / 'assets' / 'cards'
            recipe.write_text('Mars Anchor\nShark Bait\n', encoding='utf-8')
            metadata.write_text(json.dumps([
                {'cardTitle': 'Mars Anchor', 'houses': ['Mars'], 'cardType': 'Creature'},
                {
                    'cardTitle': 'Shark Bait',
                    'houses': ['IronyxRebels', 'Mars'],
                    'cardType': 'Action',
                    'cardTitleUrl': (
                        'https://keyforge-card-images.s3-us-west-2.amazonaws.com/'
                        'card-images-houses/ironyxrebels/shark-bait.png'
                    ),
                },
            ]), encoding='utf-8')
            rebels_path = cards_dir / 'IronyxRebels' / 'Shark_Bait.png'
            rebels_path.parent.mkdir(parents=True)
            Image.new('RGBA', (4, 4), 'red').save(rebels_path)

            diagnostics = generate_cube(
                cards_txt=recipe,
                cards_json=metadata,
                output_md=base / 'cube.md',
                log_file=base / 'cube.log',
                cards_dir=cards_dir,
                stats_csv=None,
                seed=19,
                skip_images=True,
            )

            shark_bait = next(row for row in diagnostics['pool'] if row['title'] == 'Shark Bait')
            self.assertEqual(shark_bait['house'], 'Mars')
            self.assertEqual(shark_bait['image_house'], 'Mars')
            self.assertEqual(shark_bait['img_path'], 'Mars/Shark_Bait.png')
            self.assertEqual(
                shark_bait['img_url'],
                'https://keyforge-card-images.s3-us-west-2.amazonaws.com/'
                'card-images-houses/mars/shark-bait.png',
            )
            self.assertIsNone(resolve_card_image_path(
                cards_dir,
                'Mars',
                'Shark Bait',
                candidate_houses=['IronyxRebels'],
                allow_candidate_houses=False,
            ))

    def test_shark_bait_mars_art_is_a_distinct_house_face(self):
        cards_dir = ROOT / 'assets' / 'cards'
        rebels = cards_dir / 'IronyxRebels' / 'Shark_Bait.png'
        mars = cards_dir / 'Mars' / 'Shark_Bait.png'
        self.assertTrue(rebels.is_file())
        self.assertTrue(mars.is_file())
        self.assertNotEqual(rebels.read_bytes(), mars.read_bytes())
        self.assertEqual(
            resolve_card_image_path(
                cards_dir,
                'Mars',
                'Shark Bait',
                candidate_houses=['IronyxRebels', 'Mars'],
                allow_candidate_houses=False,
            ),
            mars,
        )

    def test_generic_multihouse_cards_keep_assigned_house_badges(self):
        records = json.loads((ROOT / 'data' / 'cards.json').read_text(encoding='utf-8'))
        by_title = {card.get('cardTitle'): card for card in records}
        card_specs = (
            ('Naja', 'Dis', 'Dis Anchor', 'Mars'),
            ('Hungry Hippogriff', 'Brobnar', 'Brobnar Anchor', 'Skyborn'),
            ('Red mberdrake', 'Mars', 'Mars Anchor', 'Skyborn'),
            ('Volax', 'Skyborn', 'Skyborn Anchor', 'Mars'),
            ('Icarus 2.0', 'Skyborn', 'Skyborn Anchor', 'Mars'),
        )
        for title, _house, _anchor, alternate_house in card_specs:
            card = by_title[title]
            self.assertTrue(requires_house_icon_overlay(card), title)
            self.assertIn(alternate_house, card['houses'])
            source_slug = card['cardTitleUrl'].rsplit('/', 1)[-1]
            alternate_url = card_image_url_for_house(card['cardTitleUrl'], alternate_house)
            self.assertIn(f'/card-images-houses/{alternate_house.lower()}/', alternate_url)
            self.assertTrue(alternate_url.endswith(source_slug))
        self.assertTrue(requires_house_icon_overlay('Red Æmberdrake'))
        self.assertFalse(requires_house_icon_overlay('Titan Sentry'))

        for title, house, anchor_title, _alternate_house in card_specs:
            card = by_title[title]
            self.assertIn(house, card['houses'])
            with tempfile.TemporaryDirectory() as folder:
                base = Path(folder)
                recipe = base / 'cube.txt'
                metadata = base / 'cards.json'
                recipe.write_text(f"{anchor_title}\n{card['cardTitle']}\n", encoding='utf-8')
                metadata.write_text(json.dumps([
                    {'cardTitle': anchor_title, 'houses': [house], 'cardType': 'Creature'},
                    card,
                ]), encoding='utf-8')
                diagnostics = generate_cube(
                    cards_txt=recipe,
                    cards_json=metadata,
                    output_md=base / 'cube.md',
                    log_file=base / 'cube.log',
                    cards_dir=ROOT / 'assets' / 'cards',
                    stats_csv=None,
                    seed=11,
                    skip_images=True,
                )
                row = next(item for item in diagnostics['pool'] if item['title'] == card['cardTitle'])
                bundled = _bundle_card(row, base / 'site', set())

            self.assertEqual(row['house'], house)
            self.assertTrue(row['always_show_house_badge'])
            self.assertTrue(bundled['alwaysShowHouseBadge'])

        app_js = (ROOT / 'web' / 'app.js').read_text(encoding='utf-8')
        self.assertIn('if (card.alwaysShowHouseBadge && card.house) return true;', app_js)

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

    def test_generator_preserves_generic_and_maverick_house_badge_flags(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            recipe = base / 'cube.txt'
            metadata = base / 'cards.json'
            recipe.write_text(
                'Dis Base\nLogos Base\nMaverick Card\nGeneric Card\n',
                encoding='utf-8',
            )
            metadata.write_text(json.dumps([
                {'cardTitle': 'Dis Base', 'houses': ['Dis'], 'token': False},
                {'cardTitle': 'Logos Base', 'houses': ['Logos'], 'token': False},
                {
                    'cardTitle': 'Maverick Card', 'houses': ['Dis'], 'token': False,
                    'maverickHouse': 'Logos',
                },
                {'cardTitle': 'Generic Card', 'houses': ['Dis', 'Logos'], 'token': False},
            ]), encoding='utf-8')
            rows = generate_cube(
                cards_txt=recipe,
                cards_json=metadata,
                output_md=base / 'cube.md',
                log_file=base / 'cube.log',
                stats_csv=None,
                seed=9,
                skip_images=True,
            )['pool']
            by_title = {row['title']: row for row in rows}
            self.assertTrue(by_title['Maverick Card']['is_maverick'])
            self.assertFalse(by_title['Maverick Card']['is_generic'])
            self.assertTrue(by_title['Generic Card']['is_generic'])
            self.assertEqual(by_title['Generic Card']['house_options'], ['Dis', 'Logos'])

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
            self.assertEqual(export_card(pool[0], 0)['house_enhancement'], 'Logos')
            self.assertIn('House: Logos', format_card_inspector_text(pool[0]))
            self.assertGreater(
                enhancement_score(pool[0], top_houses=['Logos']),
                enhancement_score(pool[0], top_houses=[]),
            )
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

    def test_generator_distributes_only_finite_source_icons_including_linked_companions(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            title_list = base / 'titles.txt'
            metadata = base / 'data.json'
            linked = base / 'linked.json'
            cube = base / 'out.md'
            title_list.write_text('Damage Source\nAmber Source\nTarget Card\n', encoding='utf-8')
            metadata.write_text(
                json.dumps([
                    {
                        'cardTitle': 'Damage Source', 'houses': ['Dis'],
                        'cardType': 'Creature', 'amber': 0, 'token': False,
                        'extraCardInfo.enhancementDamage': 2,
                    },
                    {
                        'cardTitle': 'Amber Source', 'houses': ['Logos'],
                        'cardType': 'Action', 'amber': 0, 'token': False,
                    },
                    {
                        'cardTitle': 'Target Card', 'houses': ['Saurian'],
                        'cardType': 'Action', 'amber': 4, 'token': False,
                    },
                    {
                        'cardTitle': 'Linked Companion', 'houses': ['Logos'],
                        'cardType': 'Action', 'amber': 0, 'token': False,
                        'extraCardInfo.enhancementAmber': 2,
                    },
                ]),
                encoding='utf-8',
            )
            linked.write_text(json.dumps({'Amber Source': ['Linked Companion']}), encoding='utf-8')
            diag = generate_cube(
                cards_txt=title_list, cards_json=metadata, output_md=cube,
                log_file=base / 'out.log', linked_cards_path=linked,
                enable_enhancements=True, seed=7, skip_images=True,
            )
            rows = [card for card in load_cube_md(cube) if not card['IsToken']]
            self.assertEqual(diag['enh_totals']['extraCardInfo.enhancementDamage'], 2)
            self.assertEqual(diag['enh_totals']['extraCardInfo.enhancementAmber'], 2)
            self.assertEqual(diag['enh_assigned'], diag['enh_totals'])
            self.assertEqual(set(diag['enh_unassigned'].values()), {0})
            self.assertEqual(sum(
                sum(card.get(key, 0) for key in ENHANCEMENT_KEYS) for card in rows
            ), 4)
            self.assertTrue(any(
                source['title'] == 'Linked Companion'
                and source['kind'] == 'linked'
                and source['linked_from'] == 'Amber Source'
                for source in diag['enhancement_sources']
            ))
            for card in rows:
                self.assertLessEqual(
                    card['Amber'] + sum(card.get(key, 0) for key in ENHANCEMENT_KEYS),
                    5,
                )
                self.assertEqual(card['Enh.House'], '')
            self.assertIn('Enh.House', cube.read_text(encoding='utf-8').splitlines()[0])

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
                seed=9, skip_images=True,
            )
            rows = [card for card in load_cube_md(cube) if not card['IsToken']]
            by_title = {card['CardTitle']: card for card in rows}
            self.assertEqual(diag['enh_assigned']['extraCardInfo.enhancementPower'], 2)
            self.assertEqual(by_title['Power Source']['Enh.Power'], 2)
            self.assertEqual(by_title['Action Card']['Enh.Power'], 0)

    def test_generator_normalizes_titles_and_distributes_finite_inventory_seeded(self):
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
                seed=1234, skip_images=True,
            )
            first = cube.read_text(encoding='utf-8')
            generate_cube(
                cards_txt=title_list, cards_json=metadata, output_md=cube,
                log_file=log, stats_csv=csv_out, enable_enhancements=True,
                seed=1234, skip_images=True,
            )
            self.assertEqual(first, cube.read_text(encoding='utf-8'))
            self.assertTrue(csv_out.is_file())
            self.assertIn('Enh.Power', csv_out.read_text(encoding='utf-8').splitlines()[0].split(';'))
            self.assertEqual(diag1['gigantic_count'], 1)
            self.assertEqual(diag1['linked_count'], 1)
            self.assertEqual(diag1['enh_totals']['extraCardInfo.enhancementDraw'], 4)
            self.assertEqual(diag1['enh_assigned'], diag1['enh_totals'])
            self.assertTrue(all(count == 0 for count in diag1['enh_unassigned'].values()))

            all_rows = load_cube_md(cube)
            deusillus = next(card for card in all_rows if card['CardTitle'] == 'Deusillus')
            self.assertEqual(
                (cube.parent / deusillus['ImageLink']).resolve(),
                (ROOT / 'assets' / 'cards' / 'Saurian' / 'Deusillus.png').resolve(),
            )
            tokens = [c for c in all_rows if c['IsToken']]
            self.assertEqual(len(tokens), 1)
            self.assertEqual(tokens[0]['Enh.Draw'], 0)
            self.assertEqual(tokens[0]['Enh.House'], '')

            pool, _ = build_card_pool(all_rows)
            self.assertEqual(len(pool), 4)
            self.assertEqual(sum(c['Enh.Draw'] for c in pool), 4)
            self.assertTrue(all(card['Enh.House'] == '' for card in pool))

    def test_build_deck_preserves_enhancements_and_adds_tokens_for_multi_house_samples(self):
        chosen = {}
        for house in ('Saurian', 'StarAlliance', 'Unfathomable'):
            chosen[house] = [
                {
                    'House': house, 'CardTitle': 'Sample', 'CopyId': f'{house}-{i}',
                    'Enh.Draw': 1 if i == 0 else 0,
                }
                for i in range(6)
            ]
        result = build_deck(chosen)
        self.assertEqual(len(result['cards']), 36)
        self.assertEqual(sum(card.get('is_token', False) for card in result['cards']), 18)
        self.assertEqual(result['tokens_per_house'], {house: 6 for house in chosen})
        self.assertEqual(result['cards'][0]['enhancements']['Enh.Draw'], 1)
        self.assertTrue(all('house_enhancement' not in card for card in result['cards']))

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

        deep_trigger = {
            'House': 'Saurian',
            'CardTitle': 'Thing from the Deep',
            'CopyId': 'sau-deep-1',
            'LinkedCards': DEFAULT_LINKED_CARDS['Thing from the Deep'],
        }
        triple_linked = build_deck({
            'Saurian': [
                deep_trigger,
                {'House': 'Saurian', 'CardTitle': 'Dino 1', 'CopyId': 'sau-dino-1'},
                {'House': 'Saurian', 'CardTitle': 'Dino 2', 'CopyId': 'sau-dino-2'},
            ],
            'Logos': [{'House': 'Logos', 'CardTitle': f'Log {i}', 'CopyId': f'log-triple-{i}'} for i in range(6)],
            'Dis': [{'House': 'Dis', 'CardTitle': f'Dis {i}', 'CopyId': f'dis-triple-{i}'} for i in range(6)],
        })
        open_seals = [card for card in triple_linked['cards'] if card['card'] == 'Open the Seal']
        self.assertEqual(len(open_seals), 3)
        self.assertEqual(triple_linked['linked_cards_added'], 3)

        for trigger_title, house, companion_title, companion_count, regular_count in (
            ('Ortannu the Chained', 'Dis', 'Ortannus Binding', 2, 3),
            ('Omnipus', 'Saurian', 'Tentaclid', 4, 1),
        ):
            trigger = {
                'House': house,
                'CardTitle': trigger_title,
                'CopyId': f'{house}-multi-link',
                'LinkedCards': DEFAULT_LINKED_CARDS[trigger_title],
            }
            selected = [trigger] + [
                {'House': house, 'CardTitle': f'{house} extra {index}', 'CopyId': f'{house}-extra-{index}'}
                for index in range(regular_count)
            ]
            expanded = build_deck({
                house: selected,
                'Logos': [{'House': 'Logos', 'CardTitle': f'Log multi {i}', 'CopyId': f'log-multi-{i}'} for i in range(6)],
                'Brobnar': [{'House': 'Brobnar', 'CardTitle': f'Bro multi {i}', 'CopyId': f'bro-multi-{i}'} for i in range(6)],
            })
            companions = [
                card for card in expanded['cards']
                if card['card'] == companion_title and card.get('is_linked')
            ]
            self.assertEqual(len(companions), companion_count)
            self.assertEqual(expanded['linked_cards_added'], companion_count)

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
            progress = []
            with patch('scripts.fetch_card_images.requests.get') as get:
                report = fetch_card_images(
                    metadata,
                    root / 'assets',
                    titles=['Stay Put'],
                    progress=lambda current, total, title: progress.append((current, total, title)),
                )
                get.assert_not_called()
            self.assertEqual(progress, [(1, 1, 'Stay Put')])
            self.assertEqual(report['considered'], 1)
            self.assertEqual(report['skipped_existing'], 1)
            self.assertEqual(report['downloaded'], 0)
            self.assertEqual(report['failed'], 0)

    def test_house_scoped_image_urls_change_only_the_house_directory(self):
        shark_bait_url = (
            'https://keyforge-card-images.s3-us-west-2.amazonaws.com/'
            'card-images-houses/ironyxrebels/shark-bait.png?size=large#front'
        )
        self.assertTrue(is_house_scoped_image_url(shark_bait_url))
        self.assertEqual(
            card_image_url_for_house(shark_bait_url, 'Mars'),
            'https://keyforge-card-images.s3-us-west-2.amazonaws.com/'
            'card-images-houses/mars/shark-bait.png?size=large#front',
        )
        self.assertEqual(card_image_url_for_house(shark_bait_url, 'IronyxRebels'), shark_bait_url)

        # The card's URL slug is canonical source data; it is not regenerated from
        # the display title, which may contain a ligature or imperfect metadata text.
        red_drake_url = (
            'https://keyforge-card-images.s3-us-west-2.amazonaws.com/'
            'card-images-houses/mars/red-aemberdrake.png'
        )
        self.assertEqual(
            card_image_url_for_house(red_drake_url, 'Skyborn'),
            'https://keyforge-card-images.s3-us-west-2.amazonaws.com/'
            'card-images-houses/skyborn/red-aemberdrake.png',
        )
        self.assertFalse(is_house_scoped_image_url('https://example.invalid/shared.png'))
        self.assertEqual(
            card_image_url_for_house('https://example.invalid/shared.png', 'Mars'),
            'https://example.invalid/shared.png',
        )

    def test_house_scoped_image_fetcher_checks_each_house_even_if_first_exists(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            metadata = root / 'cards.json'
            url = (
                'https://keyforge-card-images.s3-us-west-2.amazonaws.com/'
                'card-images-houses/ironyxrebels/shark-bait.png'
            )
            metadata.write_text(json.dumps([{
                'cardTitle': 'Shark Bait',
                'houses': ['IronyxRebels', 'Mars'],
                'cardTitleUrl': url,
            }]), encoding='utf-8')
            rebels_path = root / 'assets' / 'IronyxRebels' / 'Shark_Bait.png'
            rebels_path.parent.mkdir(parents=True)
            Image.new('RGBA', (4, 4), 'red').save(rebels_path)
            mars_png = BytesIO()
            Image.new('RGBA', (4, 4), 'blue').save(mars_png, format='PNG')

            class Response:
                def __init__(self, content):
                    self.content = content

                @staticmethod
                def raise_for_status():
                    return None

            mars_url = url.replace('/ironyxrebels/', '/mars/')
            with patch(
                'scripts.fetch_card_images.requests.get',
                return_value=Response(mars_png.getvalue()),
            ) as get:
                report = fetch_card_images(
                    metadata,
                    root / 'assets',
                    titles=['Shark Bait'],
                )

            get.assert_called_once_with(mars_url, timeout=30)
            mars_path = root / 'assets' / 'Mars' / 'Shark_Bait.png'
            self.assertTrue(mars_path.is_file())
            self.assertEqual(report['considered'], 2)
            self.assertEqual(report['skipped_existing'], 1)
            self.assertEqual(report['downloaded'], 1)
            self.assertEqual(report['failed'], 0)
            with Image.open(mars_path) as image:
                self.assertEqual(image.getpixel((0, 0)), (0, 0, 255, 255))

    def test_image_fetcher_keeps_ligature_in_canonical_asset_filename(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            metadata = root / 'cards.json'
            title = 'Æmberwind'
            metadata.write_text(json.dumps([{
                'cardTitle': title,
                'houses': ['Ekwidon'],
                'cardTitleUrl': 'https://example.invalid/aemberwind.png',
            }]), encoding='utf-8')
            png = BytesIO()
            Image.new('RGBA', (4, 4), 'teal').save(png, format='PNG')

            class Response:
                def __init__(self, content):
                    self.content = content

                @staticmethod
                def raise_for_status():
                    return None

            with patch('scripts.fetch_card_images.requests.get', return_value=Response(png.getvalue())):
                report = fetch_card_images(metadata, root / 'assets', titles=[title])

            expected = root / 'assets' / 'Ekwidon' / 'Æmberwind.png'
            self.assertEqual(report['downloaded'], 1)
            self.assertTrue(expected.is_file())
            self.assertIsNone(resolve_card_image_path(root / 'assets', 'Ekwidon', 'aemberwind'))
            self.assertEqual(
                resolve_card_image_path(root / 'assets', 'Ekwidon', title),
                expected,
            )

    def test_ui_headless_rendering_helpers(self):
        placeholder = render_card_placeholder(
            'Saurian', 'Deusillus',
            profile={'cardType': 'Creature', 'amber': 0, 'power': 20, 'cardText': 'Play: Capture all amber.'},
        )
        self.assertEqual(placeholder.size, (165, 231))
        expected_base_heights = (52, 87, 120, 154, 188)
        for count, expected_height in enumerate(expected_base_heights, start=1):
            holder_asset = Image.open(
                ROOT / 'assets' / 'enhancements' / f'base-{count}.png'
            ).convert('RGBA')
            self.assertEqual(holder_asset.size, (32, expected_height))
            self.assertIsNotNone(holder_asset.getchannel('A').getbbox())
        expected_pip_sizes = {
            'amber.png': (32, 25), 'capture.png': (32, 29),
            'draw.png': (32, 33), 'damage.png': (32, 32),
            'discard.png': (32, 33), 'power.png': (32, 32),
        }
        for filename, expected_size in expected_pip_sizes.items():
            pip_asset = Image.open(ROOT / 'assets' / 'enhancements' / filename).convert('RGBA')
            self.assertEqual(pip_asset.size, expected_size)
            self.assertIsNotNone(pip_asset.getchannel('A').getbbox())
        enhancement_keys = (
            'Enh.Amber', 'Enh.Capture', 'Enh.Draw',
            'Enh.Damage', 'Enh.Discard', 'Enh.Power',
        )
        marker_region = (2, 36, 11, 54)
        connector_crops = []
        for enhancement_key in enhancement_keys:
            card_data = {'Amber': 0, enhancement_key: 1}
            overlaid = overlay_enhancements_and_badges(
                placeholder, card_data, icon_size=14,
                icons_dir=ROOT / 'assets' / 'enhancements',
            )
            self.assertEqual(overlaid.size, (165, 231))
            self.assertEqual(
                overlaid.getchannel('A').tobytes(), placeholder.getchannel('A').tobytes()
            )
            connector_crops.append(overlaid.crop(marker_region).tobytes())
        self.assertTrue(
            all(crop == connector_crops[0] for crop in connector_crops[1:]),
            'every enhancement type must use the same blue lightning connector',
        )
        self.assertNotEqual(
            connector_crops[0], placeholder.crop(marker_region).tobytes(),
            'the blue lightning holder must be visible behind the bonus icon',
        )
        house_pip_card = overlay_enhancements_and_badges(
            placeholder,
            {'Amber': 0, 'Enh.House': 'Logos'},
            icon_size=14,
            icons_dir=ROOT / 'assets' / 'enhancements',
        )
        self.assertEqual(
            house_pip_card.getchannel('A').tobytes(), placeholder.getchannel('A').tobytes()
        )
        self.assertNotEqual(house_pip_card.tobytes(), placeholder.tobytes())
        capture_icon = Image.open(
            ROOT / 'assets' / 'enhancements' / 'capture.png'
        ).convert('RGBA')
        resampling = getattr(Image, 'Resampling', Image).LANCZOS
        capture_icon = capture_icon.resize(
            (14, round(14 * capture_icon.height / capture_icon.width)),
            resample=resampling,
        )
        capture_overlay = overlay_enhancements_and_badges(
            placeholder, {'Amber': 0, 'Enh.Capture': 1}, icon_size=14,
            icons_dir=ROOT / 'assets' / 'enhancements',
        )
        base_x = round(placeholder.width * 14 / 300)
        x_pos = base_x + round(14 * 7 / 32)
        y_pos = round(placeholder.height * 69 / 420)
        self.assertTrue(any(
            capture_icon.getpixel((x, y))[3] == 0
            and capture_overlay.getpixel((x_pos + x, y_pos + y))
            != placeholder.getpixel((x_pos + x, y_pos + y))
            for y in range(capture_icon.height)
            for x in range(capture_icon.width)
        ), 'the backing must remain visible beneath the pip artwork')
        cache = {}
        card_data = {
            'House': 'Saurian', 'CardTitle': 'Deusillus', 'Amber': 0,
            'Enh.Amber': 1, 'Enh.Draw': 1, 'Enh.Power': 1,
            'IsGigantic': True, 'LinkedCards': ['Platopelta'],
        }
        overlay_enhancements_and_badges(
            placeholder, card_data, icon_size=14,
            icons_dir=ROOT / 'assets' / 'enhancements', icon_cache=cache,
        )
        self.assertGreater(len(cache), 0)
        cache_keys = list(cache)
        self.assertEqual(cache_keys[0], ('icon', 'amber.png', 14))
        self.assertIn(('icon', 'power.png', 14), cache)
        text = format_card_inspector_text(card_data, {'cardType': 'Creature', 'expectedAmber': 2.0})
        self.assertIn('GIGANTIC', text)
        self.assertNotIn('House:', text)
        self.assertIn('Power×1', text)
        self.assertIn('Linked package', text)

    def test_deck_and_bot_pick_exports_have_separate_output_folders(self):
        self.assertEqual(GENERATED_DECKS_DIR, ROOT / 'output' / 'decks')
        self.assertEqual(GENERATED_BOT_PICKS_DIR, ROOT / 'output' / 'bot-picks')
        self.assertNotEqual(GENERATED_DECKS_DIR, GENERATED_BOT_PICKS_DIR)

    def test_static_browser_mode_keeps_draft_results_in_memory_until_download(self):
        app_js = (ROOT / 'web' / 'app.js').read_text(encoding='utf-8')
        # Identity and room metadata are local; draft picks are never persisted.
        self.assertIn("STORAGE_KEYS.displayName", app_js)
        self.assertIn("STORAGE_KEYS.rooms", app_js)
        self.assertIn("localStorage", app_js)
        self.assertIn("sessionStorage", app_js)
        self.assertNotIn("indexedDB", app_js)
        self.assertNotIn("JSON.stringify(state.players)", app_js)
        self.assertNotIn("JSON.stringify(state.packs)", app_js)
        self.assertNotIn("JSON.stringify(state.botLogs)", app_js)
        self.assertIn("URL.createObjectURL(blob)", app_js)
        self.assertIn("elements.downloadDeck.addEventListener('click', exportDeck)", app_js)
        self.assertIn("elements.generateArchonCard.addEventListener('click', generateArchonCard)", app_js)
        self.assertIn('function generateArchonCard()', app_js)
        self.assertIn('houseEnhancement', app_js)
        self.assertIn('house_enhancement', app_js)
        self.assertIn('card.house && cardNeedsHouseBadge(card)', app_js)
        self.assertIn('function cardNeedsHouseBadge(card)', app_js)
        self.assertIn('deck-linked-row', app_js)
        self.assertIn('attachCardPreview(linkedName, linkedCardPreview(companion, card))', app_js)
        self.assertNotIn('attachCardPreview(button, card)', app_js)
        self.assertNotIn('Draft complete. Nothing has been saved', app_js)
        self.assertIn('Linked · +1 slot', app_js)
        self.assertIn('assignHouses(state.pool', app_js)
        self.assertIn('assignHouseEnhancements(', app_js)
        self.assertIn('assignEnhancements(', app_js)
        self.assertIn("switchTab('draft-view');", app_js)
        self.assertIn('elements.deckTab.hidden = false', app_js)
        self.assertIn('filler token: ${state.tokenNames[house]}', app_js)
        self.assertIn('Draft seed: ${state.seed}', app_js)
        self.assertIn("_meta: { preset: state.preset, seed: state.seed", app_js)
        self.assertIn('context.fillText(`DRAFT SEED · ${state.seed}`', app_js)
        self.assertNotIn('THREE HOUSES · 36 CARDS', app_js)
        self.assertIn('info-card-preview', app_js)
        self.assertIn('attachCardPreview(image, card)', app_js)
        self.assertIn('activeHouses.length > 3', app_js)
        self.assertIn('showPreview(card, event)', app_js)
        index_html = (ROOT / 'web' / 'index.html').read_text(encoding='utf-8')
        self.assertIn('id="generate-archon-card"', index_html)
        self.assertIn('Generate Archon Card', index_html)
        self.assertIn('href="./favicon.svg"', index_html)
        self.assertIn('id="assignment-mode-field"', index_html)
        self.assertIn('id="as-designed-toggle"', index_html)
        self.assertNotIn('id="manual-mode-toggle"', index_html)
        self.assertNotIn('id="support-mode-toggle"', index_html)
        self.assertIn('<h1>CubeForge <span>Lab</span></h1>', index_html)
        self.assertIn('Uncheck to randomize houses, standard and House Enhancements, and Gigantic supports from the seed', index_html)
        self.assertNotIn('id="relay-notice"', index_html)
        self.assertNotIn('id="relay-notice-text"', index_html)
        self.assertNotIn('CubeForge is an unofficial fan-made KeyForge drafting tool', index_html)
        self.assertIn('<title>CubeForge Lab</title>', index_html)
        self.assertIn('id="contents-view"', index_html)
        self.assertNotIn('01 · Draft', index_html)
        self.assertNotIn('Draft with bots. Compare houses. Build a 36-card deck.', index_html)
        self.assertIn('id="deckbuilder-tab"', index_html)
        self.assertNotIn('QR code', index_html)
        self.assertIn('id="linked-packages-body"', index_html)
        self.assertIn('id="filler-tokens-body"', index_html)
        self.assertNotIn('House tokens from the README reference', index_html)
        self.assertIn('data/linked_cards.json', index_html)
        self.assertNotIn('<th scope="col">Use</th>', index_html)
        styles = (ROOT / 'web' / 'styles.css').read_text(encoding='utf-8')
        app_js = (ROOT / 'web' / 'app.js').read_text(encoding='utf-8')
        self.assertIn('height: 42px', styles)
        self.assertIn('accent-color: #cbd5e1', styles)
        self.assertIn("icon.className = 'card-enhancement-pip'", app_js)
        self.assertIn(
            "src: `./assets/enhancements/${encodeURIComponent(label.toLowerCase())}.png`",
            app_js,
        )
        self.assertNotIn('amber-bonus.png', app_js)
        self.assertIn('.card-enhancement-base', styles)
        self.assertIn('left: 4.666667%', styles)
        self.assertIn('left: 6.708333%', styles)
        self.assertIn('width: 9.333333%', styles)
        self.assertIn('base-${Math.min(pips.length, 5)}.png', app_js)
        self.assertIn('base.style.top = `${((59 + printedAmber * 30) / 420) * 100}%`;', app_js)
        self.assertIn('const pipPitch = 31 * (28 / 32);', app_js)
        self.assertIn('icon.style.top = `${((69 + printedAmber * 30 + index * pipPitch) / 420) * 100}%`;', app_js)
        self.assertIn('height: auto', styles)
        self.assertIn('isolation: isolate', styles)
        self.assertNotIn('bonus-flare.png', styles + app_js)
        self.assertNotIn('.card-enhancement-pip::before', styles)
        self.assertNotIn('card-enhancement-pip--', app_js + styles)
        card_preview_docs = (ROOT / 'docs' / 'content.md').read_text(encoding='utf-8')
        self.assertIn('one count-specific blue backing', card_preview_docs)
        self.assertIn("each bonus type uses its own tightly cropped pip art", card_preview_docs)
        self.assertIn('native aspect ratio', ' '.join(card_preview_docs.split()))
        studio_py = (ROOT / 'scripts' / 'app.py').read_text(encoding='utf-8')
        self.assertIn('Variable-component assignments', studio_py)
        self.assertIn('Randomized mode rerolls all variable ', studio_py)
        self.assertIn('components from the seed.', studio_py)
        readme = (ROOT / 'README.md').read_text(encoding='utf-8')
        self.assertIn('data/linked_cards.json', readme)
        self.assertIn('CubeForge does not infer ordinary packages', readme)
        self.assertIn('Decks of KeyForge', readme)
        self.assertIn('Ghost Galaxy', readme)
        self.assertIn('value=\'as-designed\'', studio_py)
        self.assertIn("'assignment_mode': self.assignment_mode.get()", studio_py)
        self.assertNotIn('self.manual_enhancements', studio_py)
        self.assertNotIn('self.manual_gigantic_supports', studio_py)
        cli_py = (ROOT / 'scripts' / 'cubeforge.py').read_text(encoding='utf-8')
        self.assertIn("'--manual-enhancements'", cli_py)
        self.assertIn("'--manual-gigantic-supports'", cli_py)
        self.assertIn("'--random-gigantic-supports'", cli_py)

        self.assertIn("elements.downloadDeck.addEventListener('click', exportDeck)", app_js)
        self.assertIn("elements.generateArchonCard.addEventListener('click', generateArchonCard)", app_js)
        self.assertIn('function generateArchonCard()', app_js)
        self.assertIn('houseEnhancement', app_js)
        self.assertIn('house_enhancement', app_js)
        self.assertIn('card.house && cardNeedsHouseBadge(card)', app_js)
        self.assertIn('function cardNeedsHouseBadge(card)', app_js)
        self.assertIn('deck-linked-row', app_js)
        self.assertIn('attachCardPreview(linkedName, linkedCardPreview(companion, card))', app_js)
        self.assertNotIn('attachCardPreview(button, card)', app_js)
        self.assertNotIn('Draft complete. Nothing has been saved', app_js)
        self.assertIn('Linked · +1 slot', app_js)
        self.assertIn('assignHouses(state.pool', app_js)
        self.assertIn('assignHouseEnhancements(', app_js)
        self.assertIn('assignEnhancements(', app_js)
        self.assertIn("switchTab('draft-view');", app_js)
        self.assertIn('elements.deckTab.hidden = false', app_js)
        self.assertIn('filler token: ${state.tokenNames[house]}', app_js)
        self.assertIn('Draft seed: ${state.seed}', app_js)
        self.assertIn("_meta: { preset: state.preset, seed: state.seed", app_js)
        self.assertIn('context.fillText(`DRAFT SEED · ${state.seed}`', app_js)
        self.assertNotIn('THREE HOUSES · 36 CARDS', app_js)
        self.assertIn('info-card-preview', app_js)
        self.assertIn('attachCardPreview(image, card)', app_js)
        self.assertIn('activeHouses.length > 3', app_js)
        self.assertIn('showPreview(card, event)', app_js)
        index_html = (ROOT / 'web' / 'index.html').read_text(encoding='utf-8')
        self.assertIn('id="generate-archon-card"', index_html)
        self.assertIn('Generate Archon Card', index_html)
        self.assertIn('href="./favicon.svg"', index_html)
        self.assertIn('id="assignment-mode-field"', index_html)
        self.assertIn('id="as-designed-toggle"', index_html)
        self.assertNotIn('id="manual-mode-toggle"', index_html)
        self.assertNotIn('id="support-mode-toggle"', index_html)
        self.assertIn('<h1>CubeForge <span>Lab</span></h1>', index_html)
        self.assertIn('Uncheck to randomize houses, standard and House Enhancements, and Gigantic supports from the seed', index_html)

    def test_lab_multiplayer_room_lobby_and_seat_controls_exist(self):
        index_html = (ROOT / 'web' / 'index.html').read_text(encoding='utf-8')
        for marker in (
            'id="lobby-view"',
            'id="active-room-panel"',
            'id="room-creation-panel"',
            'id="room-name-input"',
            'id="room-password-input"',
            'id="create-room"',
            'id="seat-grid"',
            'id="seat-count-minus"',
            'id="seat-count-plus"',
            'id="fill-seats-ai"',
            'id="start-room-draft"',
            'id="leave-room"',
            'id="room-list"',
            'id="name-dialog"',
            'id="password-dialog"',
            'id="turn-banner"',
            'id="draft-seat-roster"',
            'id="disconnect-panel"',
        ):
            self.assertIn(marker, index_html)

        app_js = (ROOT / 'web' / 'app.js').read_text(encoding='utf-8')
        for marker in (
            'function createRoom()',
            'function joinRoom(roomId, password)',
            'function setSeatState(seatIndex, nextState)',
            'function changeSeatCount(delta)',
            'function startRoomDraft()',
            'function ensureDisplayName()',
            'function renderSeatGrid(room)',
            'function handleDraftStart(message)',
            'function handleDraftEvent(message)',
            'function handlePickRequest(message)',
            "const ROOM_STATES = ['off', 'ai', 'human'];",
            'function roomMaxSeats()',
            'config: currentDraftConfig()',
            "new BroadcastChannel(ROOM_CHANNEL_NAME)",
            "type: 'pick-request'",
        ):
            self.assertIn(marker, app_js)
        # Room state, not draft picks, is what localStorage persists.
        self.assertNotIn('JSON.stringify(state.players)', app_js)
        self.assertNotIn('JSON.stringify(state.packs)', app_js)

    def test_lab_cloud_relay_is_opt_in_and_documented(self):
        config = (ROOT / 'web' / 'realtime-config.js').read_text(encoding='utf-8')
        relay = (ROOT / 'web' / 'realtime.js').read_text(encoding='utf-8')
        index_html = (ROOT / 'web' / 'index.html').read_text(encoding='utf-8')
        docs = (ROOT / 'docs' / 'multiplayer-cloud.md').read_text(encoding='utf-8')
        app_js = (ROOT / 'web' / 'app.js').read_text(encoding='utf-8')
        self.assertIn('enabled: true', config)
        # The relay is config-driven: it stays off unless this file enables it
        # and supplies the full web config.
        for field in ('apiKey', 'authDomain', 'databaseURL', 'projectId'):
            self.assertIn(field, config)
        self.assertNotIn('firebaseio.com', config)
        self.assertIn('signInAnonymously', relay)
        # The relay uses the namespaced compat API, so it must load the
        # compat CDN bundles (the modular bundles expose no
        # firebase.database()/firebase.auth() namespace).
        for bundle in ('firebase-app-compat.js', 'firebase-database-compat.js', 'firebase-auth-compat.js'):
            self.assertIn(bundle, relay)
        self.assertIn('joinRequests', relay)
        self.assertIn('requestJoin', relay)
        self.assertIn('messages', relay)
        # Pick requests travel as relay messages; the app never writes the
        # separate requests/ branch (the documented rules do not cover it).
        self.assertNotIn('writePickRequest', relay)
        self.assertNotIn('listenPickRequests', relay)
        # Password hashing stays with the app; the relay only carries hashes.
        self.assertNotIn('hashPassword', relay)
        # Actionable setup errors instead of a silent local-only fallback.
        self.assertIn('Anonymous sign-in', relay)
        self.assertIn('PERMISSION_DENIED', relay)
        self.assertIn('realtime-config.js', relay)
        # The app no longer assigns handler slots the relay never consumes.
        self.assertNotIn('state.remote.onMessage', app_js)
        self.assertNotIn('state.remote.onRoom', app_js)
        self.assertNotIn('state.remote.onJoinRequest', app_js)
        # Join-request cleanup must target the room code path that
        # requestJoin() wrote to, not the room id.
        self.assertIn('removeJoinRequest(room.code, uid)', app_js)
        self.assertNotIn('removeJoinRequest(room.id, uid)', app_js)
        # The relay surfaces PERMISSION_DENIED for the join path; the app no
        # longer runs a separate join-by-code panel that handled it inline.
        self.assertIn('PERMISSION_DENIED', relay)
        self.assertIn('realtime-config.js', index_html)
        self.assertIn('realtime.js', index_html)
        self.assertNotIn('join-room-panel', index_html)
        self.assertIn('pending-joins', index_html)
        self.assertIn('Firebase Realtime Database', docs)
        self.assertIn('Anonymous', docs)
        self.assertIn('Realtime Database rules', docs)
        # The documented rules must let approved members write the same
        # message types the app sends, including guest pick requests.
        self.assertIn('pick-request', docs)
        self.assertIn('## Troubleshooting', docs)
        self.assertIn('cloud relay is unavailable', app_js)

    def test_lab_cloud_relay_subscriptions_track_active_room(self):
        app_js = (ROOT / 'web' / 'app.js').read_text(encoding='utf-8')
        relay = (ROOT / 'web' / 'realtime.js').read_text(encoding='utf-8')
        # One helper owns relay subscriptions so switching or leaving a room
        # detaches the previous room's listeners instead of leaking them.
        self.assertIn('function syncRemoteRoom(room)', app_js)
        self.assertIn('remoteSubscriptionRoom', app_js)
        self.assertIn('syncRemoteRoom(state.activeRoom)', app_js)
        self.assertIn('function detachAll()', relay)
        self.assertIn('detachAll,', relay)
        # init() must return the public API object (not the internal runtime)
        # so callers can use listen/subscribeRoom/unlistenJoinRequests etc.
        # without "is not a function" errors that abort the render chain.
        self.assertIn('let api;', relay)
        self.assertIn('return api;', relay)
        self.assertIn('api = {', relay)
        self.assertIn('window.CubeForgeRealtime = api;', relay)
        # The public API exposes localOnly (app.js reads remote.localOnly).
        self.assertIn('get localOnly() { return runtime.localOnly; }', relay)
        # syncRemoteRoom guards every relay call so a missing/failing method
        # never throws and leaves the seat grid / Start button un-rendered.
        self.assertIn('const safe = (fn, ...args) =>', app_js)
        self.assertNotIn('remote.unlistenJoinRequests(state.remoteSubscriptionRoom);', app_js)
        self.assertNotIn('remote.unlistenJoinRequests(roomKey);', app_js)

    def test_lab_header_notice_and_join_panel_are_removed(self):
        index_html = (ROOT / 'web' / 'index.html').read_text(encoding='utf-8')
        app_js = (ROOT / 'web' / 'app.js').read_text(encoding='utf-8')
        # The relay header notice is expected behaviour, not privacy copy: it
        # and the empty bar it left in the lobby are gone.
        self.assertNotIn('id="relay-notice"', index_html)
        self.assertNotIn('id="relay-notice-text"', index_html)
        self.assertNotIn('Rooms sync across devices', app_js)
        self.assertNotIn('<strong>Local-first rooms</strong>', app_js)
        self.assertNotIn('function updateRoomPrivacyNotice()', app_js)
        self.assertNotIn('relayNoticeText', app_js)
        # The JOIN A ROOM panel is gone; the server browser is the join path.
        self.assertNotIn('join-room-panel', index_html)
        self.assertNotIn('JOIN A ROOM', index_html)
        self.assertNotIn('requestRemoteJoin', app_js)
        self.assertNotIn('join-room-code', index_html)
        # The "How rooms work" box and its copy are gone.
        self.assertNotIn('How rooms work', index_html)
        # The room-browser helper text is gone.
        self.assertNotIn('Rooms appear here while their lobby is open', index_html)
        # The host-seat-stays-human copy is gone from the seat helper.
        self.assertNotIn('The host seat stays human', app_js)
        self.assertNotIn('Host seat — stays human', app_js)
        # The name-dialog helper copy is gone.
        self.assertNotIn('This name appears on seats in the room lobby', index_html)
        # The green cube message in the contents view is gone.
        self.assertNotIn('id="contents-description"', index_html)
        self.assertNotIn('contentsDescription', app_js)
        # The nav Draft tab is gone: drafting is reached from the room lobby.
        self.assertNotIn('id="draft-tab"', index_html)
        self.assertNotIn('elements.draftTab.hidden = !room', app_js)

    def test_lab_seat_configuration_lives_in_the_lobby(self):
        index_html = (ROOT / 'web' / 'index.html').read_text(encoding='utf-8')
        app_js = (ROOT / 'web' / 'app.js').read_text(encoding='utf-8')
        # Seat definition and per-seat assignments are configured in the lobby
        # of an already-created room, not on the creation panel.
        self.assertIn('id=\"seat-grid\"', index_html)
        self.assertIn('function renderSeatGrid(room)', app_js)
        self.assertIn('function setSeatState(seatIndex, nextState)', app_js)
        self.assertIn('function changeSeatCount(delta)', app_js)
        # A one-click "Fill seats with AI" helper makes the room startable
        # without configuring each seat manually.
        self.assertIn('id=\"fill-seats-ai\"', index_html)
        self.assertIn('function fillSeatsWithAi()', app_js)
        self.assertIn("elements.fillSeatsAi.addEventListener('click', fillSeatsWithAi)", app_js)
        # The creation panel no longer defines seats.
        self.assertNotIn('id=\"creation-seat-grid\"', index_html)
        self.assertNotIn('id=\"room-seat-count\"', index_html)
        self.assertNotIn('creationSeats', app_js)
        self.assertNotIn('renderCreationSeatGrid', app_js)
        # Creating a room starts with just the host seat; the host adds seats
        # (defaulting to AI) and configures them in the lobby.
        self.assertIn('function updateRoomCreationAvailability()', app_js)
        self.assertIn("room.seats.push({ state: 'ai', name: '', clientId: '', uid: '' })", app_js)
        # The top green "pool ready" load-status card is gone entirely.
        self.assertNotIn('id=\"load-status\"', index_html)
        self.assertNotIn('loadStatus', app_js)
        # The host seat is always human: the restriction is restored even
        # though the descriptive helper copy was removed.
        self.assertIn("seatIndex === 0 && isHost(room) && nextState !== 'human'", app_js)
        self.assertIn('!(index === 0 && isHost(room))', app_js)

    def test_lab_display_name_defaults_to_player_with_number(self):
        app_js = (ROOT / 'web' / 'app.js').read_text(encoding='utf-8')
        # No stored display name: assume "Player <N>" with a stable per-browser
        # numeric suffix instead of blocking on a prompt.
        self.assertIn("playerNumber: 'cubeforge.playerNumber'", app_js)
        self.assertIn('function getPlayerNumber()', app_js)
        self.assertIn('function defaultDisplayName()', app_js)
        self.assertIn('return `Player ${getPlayerNumber()}`;', app_js)
        # ensureDisplayName returns the fallback rather than prompting.
        self.assertIn('const fallback = defaultDisplayName();', app_js)
        self.assertIn('return Promise.resolve(fallback);', app_js)

    def test_lab_host_token_keeps_creator_in_control_across_sessions(self):
        app_js = (ROOT / 'web' / 'app.js').read_text(encoding='utf-8')
        # Rooms persist in localStorage but the host clientId lives in
        # sessionStorage and is regenerated each session. A host token in
        # localStorage lets the creator reclaim their room after a reload or
        # on a fresh browser, so Start draft and seat editing stay available.
        self.assertIn("hostToken: (roomId) => `cubeforge.hostToken.${roomId}`", app_js)
        self.assertIn('function createHostToken()', app_js)
        self.assertIn('function getHostToken(roomId)', app_js)
        self.assertIn('function setHostToken(roomId, token)', app_js)
        # isHost recognizes the token (and the relay hostUid) besides the
        # session clientId.
        self.assertIn('if (room.id && getHostToken(room.id) === room.hostToken) return true;', app_js)
        self.assertIn('room.hostUid && room.hostUid === state.remote.uid', app_js)
        # The token is created at room creation and persisted to localStorage.
        self.assertIn('const hostToken = createHostToken();', app_js)
        self.assertIn('setHostToken(room.id, hostToken);', app_js)
        # The token is a local credential: stripped before relay/broadcast.
        self.assertIn('delete publicRoom.hostToken;', app_js)
        # A returning creator reclaims the host seat instead of joining as a
        # guest, and the room is restored on load.
        self.assertIn('function reclaimHostSeat(room)', app_js)
        self.assertIn('if (reclaimHostSeat(room)) {', app_js)
        self.assertIn('getHostToken(room.id) === room.hostToken', app_js)
        # Remote syncs must not wipe the host's local token.
        self.assertIn('if (!room.hostToken) room.hostToken = state.rooms[index].hostToken;', app_js)

    def test_lab_lobby_notice_collapses_when_empty(self):
        index_html = (ROOT / 'web' / 'index.html').read_text(encoding='utf-8')
        app_js = (ROOT / 'web' / 'app.js').read_text(encoding='utf-8')
        # The empty notice paragraph must not render a floating blank box:
        # it starts hidden and collapses whenever the text is cleared.
        self.assertRegex(index_html, r'id="lobby-notice"[^>]*hidden')
        self.assertIn('node.hidden = !text;', app_js)

    def test_lab_footer_describes_temporary_storage(self):
        index_html = (ROOT / 'web' / 'index.html').read_text(encoding='utf-8')
        self.assertIn('Draft picks stay in memory; display names and room details are temporarily stored while draft occurs.', index_html)

    def test_lab_docs_describe_local_multiplayer_rooms(self):
        lab = (ROOT / 'docs' / 'lab.md').read_text(encoding='utf-8')
        self.assertIn('## Multiplayer rooms', lab)
        self.assertIn('localStorage', lab)
        self.assertIn('BroadcastChannel', lab)
        self.assertIn('same browser', lab)
        self.assertIn('AI', lab)
        self.assertIn('human', lab)

    def test_lab_cube_config_lives_in_the_lobby(self):
        index_html = (ROOT / 'web' / 'index.html').read_text(encoding='utf-8')
        app_js = (ROOT / 'web' / 'app.js').read_text(encoding='utf-8')
        # Cube configuration moved into the room-creation (lobby) panel.
        for marker in (
            'id="preset-select"',
            'id="ruleset-select"',
            'id="pack-size-input"',
            'id="num-packs-input"',
            'id="seed-input"',
            'id="as-designed-toggle"',
            'id="fill-tokens-toggle"',
        ):
            self.assertIn(marker, index_html)
        # The top-level control bar is gone.
        self.assertNotIn('class="control-bar"', index_html)
        self.assertNotIn('id="start-draft"', index_html)
        self.assertNotIn('id="players-select"', index_html)
        # The lobby summary is driven by the room configuration inputs.
        self.assertIn('function currentDraftConfig()', app_js)
        self.assertIn('config: currentDraftConfig()', app_js)
        # The draft tab is the only entry point and is gated on a room.
        self.assertIn('function startDraft()', app_js)
        self.assertIn("tab.dataset.tab === 'draft-view'", app_js)

    def test_lab_empty_rooms_auto_delete(self):
        app_js = (ROOT / 'web' / 'app.js').read_text(encoding='utf-8')
        self.assertIn('function pruneEmptyRooms()', app_js)
        self.assertIn("!room.seats.some(seat => seat.state === 'human')", app_js)
        self.assertIn('pruneEmptyRooms();', app_js)
        # Deletion is broadcast so other tabs drop the room too.
        self.assertIn("type: 'room-remove'", app_js)

    def test_lab_replacement_vote_button_and_cooldown(self):
        app_js = (ROOT / 'web' / 'app.js').read_text(encoding='utf-8')
        index_html = (ROOT / 'web' / 'index.html').read_text(encoding='utf-8')
        # The pick timer was dropped entirely.
        self.assertNotIn('function startPickTimer()', app_js)
        self.assertNotIn('id="pick-timer"', index_html)
        self.assertNotIn('function pickTimeLimitSeconds()', app_js)
        # A "start replacement vote" button replaces the auto-displayed vote.
        self.assertIn('function startReplacementVote()', app_js)
        self.assertIn('Start replacement vote', app_js)
        self.assertIn('function broadcastResyncPending()', app_js)
        # The shared 1-minute cooldown.
        self.assertIn('REPLACEMENT_VOTE_COOLDOWN_MS = 60000', app_js)
        self.assertIn('resyncVoteCooldownUntil', app_js)
        self.assertIn("type: 'resync-cooldown'", app_js)

    def test_lab_draft_resync_vote(self):
        app_js = (ROOT / 'web' / 'app.js').read_text(encoding='utf-8')
        index_html = (ROOT / 'web' / 'index.html').read_text(encoding='utf-8')
        # Presence heartbeats let the host notice a missing human seat.
        self.assertIn('function startPresenceHeartbeat()', app_js)
        self.assertIn("type: 'presence'", app_js)
        # The host polls, flags the away seat, and a vote must be started.
        self.assertIn('function startResyncPolling()', app_js)
        self.assertIn('function startResync(seatIndex)', app_js)
        self.assertIn('function voteResync(decision)', app_js)
        self.assertIn('function resolveResync(decision)', app_js)
        self.assertIn('function applyResyncReplace(seatIndex)', app_js)
        # The poll marks the away seat without auto-starting the vote.
        self.assertIn('state.disconnectSeat = seatIndex', app_js)
        self.assertIn('function broadcastResyncPending()', app_js)
        # Majority +1 of the remaining human seats wins.
        self.assertIn('function resyncMajority()', app_js)
        self.assertIn('Math.floor(resyncVoters() / 2) + 1', app_js)
        # Vote round time limit.
        self.assertIn('RESYNC_VOTE_MS = 60000', app_js)
        # The panel lives in the draft view.
        self.assertIn('id="disconnect-panel"', index_html)
        self.assertIn('function renderDisconnectPanel()', app_js)

    def test_lab_draft_navigation_opens_new_tabs(self):
        app_js = (ROOT / 'web' / 'app.js').read_text(encoding='utf-8')
        # During a draft, other views open in a new browser tab via
        # window.open on the user gesture, leaving the draft tab active.
        self.assertIn('function viewFromHash()', app_js)
        self.assertIn('window.open(target, \'_blank\')', app_js)
        self.assertIn('hashchange', app_js)
        self.assertIn('fromHash', app_js)
        self.assertIn("viewId !== 'draft-view'", app_js)

    def test_lab_new_pick_alert_flashes_unfocused_tabs(self):
        app_js = (ROOT / 'web' / 'app.js').read_text(encoding='utf-8')
        # The alert only fires when the tab is not the active browser tab.
        self.assertIn('function alertNewPick()', app_js)
        self.assertIn("document.visibilityState !== 'hidden'", app_js)
        self.assertIn('pick-alert', app_js)
        # Sound is best-effort: a soft chime, guarded so a failure ships the
        # flash alone with no broken beep.
        self.assertIn('function playPickChime()', app_js)
        self.assertIn('window.AudioContext', app_js)
        self.assertIn('catch {', app_js)

    def test_static_lab_bundles_one_as_designed_pool_for_runtime_assignment_modes(self):
        output_root = ROOT / 'output'
        output_root.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='cubeforge-lab-modes-', dir=output_root) as folder:
            base = Path(folder)
            recipe = base / 'manual.txt'
            metadata = base / 'cards.json'
            card_images = base / 'card-images'
            card_images.mkdir()
            recipe.write_text(
                '# @manual-enhancements\n'
                '# @house-enhancement-rate: 0.5\n'
                'Dis Creature | Enh.Draw=1; Enh.House=Logos\n'
                'Dis Creature\n'
                'Logos Creature\n',
                encoding='utf-8',
            )
            metadata.write_text(json.dumps([
                {
                    'cardTitle': 'Dis Creature', 'houses': ['Dis'], 'cardType': 'Creature',
                    'amber': 0, 'extraCardInfo': {'enhancementAmber': 1},
                },
                {'cardTitle': 'Logos Creature', 'houses': ['Logos'], 'cardType': 'Creature', 'amber': 0},
            ]), encoding='utf-8')
            with (
                patch('scripts.build_static_site.PRESETS', ('full',)),
                patch('scripts.build_static_site.CUBE_LISTS', {'full': recipe}),
                patch('scripts.build_static_site.CARD_DATA_PATH', metadata),
                patch('scripts.build_static_site.CARD_IMAGES_DIR', card_images),
            ):
                site = build_site(base / 'site')
            bundle = json.loads((site / 'data' / 'full.json').read_text(encoding='utf-8'))
            self.assertTrue(bundle['asDesignedAvailable'])
            self.assertEqual(bundle['asDesignedSource'], 'manual.txt')
            self.assertEqual(bundle['assignmentMode'], 'runtime')
            self.assertEqual(bundle['housesInCube'], ['Dis', 'Logos'])
            self.assertEqual(bundle['houseEnhancementRate'], 0.5)
            self.assertEqual(len(bundle['cards']), 3)
            self.assertNotIn('manualCards', bundle)
            dis_copies = [card for card in bundle['cards'] if card['title'] == 'Dis Creature']
            self.assertEqual(dis_copies[0]['enhancements']['Enh.Draw'], 1)
            self.assertEqual(dis_copies[1]['enhancements']['Enh.Draw'], 0)
            self.assertEqual(dis_copies[0]['houseEnhancement'], 'Logos')
            self.assertEqual(dis_copies[1]['houseEnhancement'], '')
            self.assertEqual(bundle['enhancementInventory']['Enh.Amber'], 2)
            self.assertTrue(all('assignmentHouses' in card for card in bundle['cards']))
            self.assertIn('assignHouses(state.pool', (site / 'app.js').read_text(encoding='utf-8'))

    def test_browser_site_bundles_sample_presets_and_enhancement_icons(self):
        self.assertEqual(STATIC_SITE_PRESETS, ('full', 'aember-skies', 'draconian-measures'))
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
            self.assertIn('Keyteki', index_html)
            self.assertIn('assets/enhancements/KEYTEKI-NOTICE.md', index_html)
            # Local assets are cache-busted with a content hash so a rebuilt
            # site always loads fresh JS/CSS instead of a stale cached copy.
            self.assertIn('src="./app.js?v=', index_html)
            self.assertIn('src="./realtime.js?v=', index_html)
            self.assertIn('href="./styles.css?v=', index_html)
            bundled_rulesets = json.loads(
                (site / 'data' / 'rulesets.json').read_text(encoding='utf-8')
            )
            self.assertIn('classic', {entry['name'] for entry in bundled_rulesets})
            self.assertIn('quick', {entry['name'] for entry in bundled_rulesets})
            self.assertTrue(any(entry.get('defaultInLab') for entry in bundled_rulesets))
            for guide_topic in (
                'Six rounds, sixty picks', 'House filler tokens',
                'One copy, one house', 'Draft the trigger; its companions come with it',
                'Shard frequency', 'Cube Contents', 'Info &amp; Rules',
                'Configured house filler tokens',
            ):
                self.assertIn(guide_topic, index_html)
            self.assertTrue((site / 'favicon.svg').is_file())
            for count in range(1, 6):
                self.assertTrue(
                    (site / 'assets' / 'enhancements' / f'base-{count}.png').is_file()
                )
            for pip_name in (
                'amber.png', 'capture.png', 'draw.png',
                'damage.png', 'discard.png', 'power.png',
            ):
                self.assertTrue((site / 'assets' / 'enhancements' / pip_name).is_file())
            self.assertTrue(
                (site / 'assets' / 'enhancements' / 'KEYTEKI-NOTICE.md').is_file()
            )
            self.assertTrue(
                (site / 'assets' / 'enhancements' / 'KEYTEKI-AGPL-3.0.txt').is_file()
            )
            linked_packages = json.loads(
                (site / 'data' / 'linked-packages.json').read_text(encoding='utf-8')
            )
            routine_job_package = next(
                package for package in linked_packages
                if package['trigger']['title'] == 'Routine Job'
            )
            self.assertEqual(
                [card['title'] for card in routine_job_package['companions']],
                ['Routine Job', 'Routine Job'],
            )
            package_by_trigger = {
                package['trigger']['title']: package
                for package in linked_packages
            }
            self.assertEqual(
                [card['title'] for card in package_by_trigger['Ortannu the Chained']['companions']],
                ['Ortannus Binding', 'Ortannus Binding'],
            )
            self.assertEqual(
                [card['title'] for card in package_by_trigger['Omnipus']['companions']],
                ['Tentaclid'] * 4,
            )
            self.assertEqual(package_by_trigger['Æmberwind']['trigger']['title'], 'Æmberwind')
            self.assertEqual(
                [card['title'] for card in package_by_trigger['Dreamcall']['companions']],
                ['Dreamcall', 'Dreamcall'],
            )
            dm_bundle = json.loads((site / 'data' / 'draconian-measures.json').read_text(encoding='utf-8'))
            self.assertTrue(dm_bundle['asDesignedAvailable'])
            self.assertEqual(dm_bundle['asDesignedSource'], 'draconian-measures.txt')
            self.assertEqual(dm_bundle['assignmentMode'], 'runtime')
            self.assertEqual(dm_bundle['houseEnhancementRate'], 0.05)
            self.assertNotIn('manualCards', dm_bundle)
            self.assertEqual(dm_bundle['giganticSupportPool'], [
                'Build Your Champion', 'Digging Up the Monster', 'Tomes Gigantica',
            ])
            self.assertTrue(all(
                title in dm_bundle['linkedCardDetails']
                for title in dm_bundle['giganticSupportPool']
            ))
            dm_cards = dm_bundle['cards']
            dm_titles = {card['title'] for card in dm_cards}
            dm_counts = Counter(card['title'] for card in dm_cards if not card['isToken'])
            self.assertEqual(sum(not card['isToken'] for card in dm_cards), 527)
            self.assertEqual(sum(card['isToken'] for card in dm_cards), 0)
            routine_job_copies = [card for card in dm_cards if card['title'] == 'Routine Job']
            self.assertEqual(len(routine_job_copies), 1)
            self.assertEqual(routine_job_copies[0]['linkedCards'], ['Routine Job', 'Routine Job'])
            dreamcall_copies = [card for card in dm_cards if card['title'] == 'Dreamcall']
            self.assertEqual(len(dreamcall_copies), 2)
            self.assertTrue(all(
                card['linkedCards'] == ['Dreamcall', 'Dreamcall'] for card in dreamcall_copies
            ))
            self.assertTrue({'Boosted B4-RRY', 'Monster Zero', 'Kulsha', 'The Golden Queen',
                             'Hydrogan', 'Zomok', 'Gigantor'}.issubset(dm_titles))
            self.assertTrue(set(dm_bundle['giganticSupportPool']).isdisjoint(dm_titles))
            self.assertNotIn('Open the Seal', dm_titles)
            self.assertIn('Ouboros', {card['house'] for card in dm_cards})
            self.assertNotIn('Ouboros', TOKEN_NAMES)
            dm_gigantic_copies = [card for card in dm_cards if card['isGigantic']]
            self.assertEqual(len(dm_gigantic_copies), 7)
            expected_support_assignments = {
                'The Golden Queen': ['Tomes Gigantica'],
                'Gigantor': ['Build Your Champion'],
                'Monster Zero': ['Build Your Champion'],
                'Kulsha': ['Tomes Gigantica'],
                'Boosted B4-RRY': ['Digging Up the Monster'],
                'Zomok': ['Build Your Champion'],
                'Hydrogan': ['Build Your Champion'],
            }
            self.assertEqual(
                {card['title']: card['linkedCards'] for card in dm_gigantic_copies},
                expected_support_assignments,
            )
            dm_inventory = {
                'Enh.Amber': 12, 'Enh.Capture': 29, 'Enh.Draw': 3,
                'Enh.Damage': 14, 'Enh.Discard': 19, 'Enh.Power': 45,
            }
            self.assertEqual(dm_bundle['enhancementInventory'], dm_inventory)
            manual_totals = Counter()
            for card in dm_cards:
                for key, count in card['enhancements'].items():
                    manual_totals[key] += int(count or 0)
            self.assertEqual(dict(manual_totals), dm_inventory)
            self.assertTrue(all(card['houseEnhancement'] == '' for card in dm_cards))
            self.assertTrue((site / 'favicon.svg').is_file())
            for token_card in ('Brobnar/Warrior.png', 'Logos/Chronicler.png', 'Mars/Researcher.png'):
                self.assertTrue((site / 'assets' / 'cards' / token_card).is_file())
            aember_bundle = json.loads((site / 'data' / 'aember-skies.json').read_text(encoding='utf-8'))
            aember_skies = aember_bundle['cards']
            # Browser bots need synergy/trait data and companion stats bundled.
            self.assertTrue(all('traits' in card for card in aember_skies))
            self.assertTrue(any(card.get('synergies') for card in aember_skies))
            linked_details = aember_bundle.get('linkedCardDetails') or {}
            self.assertTrue(linked_details)
            self.assertTrue(all(
                'stats' in detail for detail in linked_details.values()
            ))
            self.assertEqual(aember_bundle['houseEnhancementRate'], 0.05)
            self.assertTrue(all(card['houseEnhancement'] == '' for card in aember_skies))
            self.assertTrue(any(
                any(int(count) > 0 for count in (card.get('enhancements') or {}).values())
                for card in aember_skies if not card['isToken']
            ))
            aember_titles = {card['title'] for card in aember_skies}
            ligature_title = 'Æmberwind'
            aemberwind_card = next(
                card for card in aember_skies
                if normalized_title(card['title']) == normalized_title(ligature_title)
            )
            self.assertEqual(aemberwind_card['title'], ligature_title)
            self.assertIn('%C3%86mberwind.png', aemberwind_card['image'])
            self.assertTrue((site / unquote(aemberwind_card['image'])).is_file())
            houseless_cards = {card['title']: card for card in aember_skies}
            self.assertTrue(houseless_cards['Red mberdrake']['alwaysShowHouseBadge'])
            self.assertTrue(houseless_cards['Icarus 2.0']['alwaysShowHouseBadge'])
            aember_counts = Counter(card['title'] for card in aember_skies if not card['isToken'])
            linked_triggers = {card['title']: card['linkedCards'] for card in aember_skies if card['linkedCards']}
            self.assertEqual(linked_triggers['Timetraveller'], ['Help from Future Self'])
            self.assertEqual(linked_triggers['Shadys'], ['Purse-a-phone'])
            self.assertEqual(linked_triggers["Flint's Map"], [
                "Flint's Legend", "Flint's Stash", 'Treasure Island',
            ])
            self.assertEqual(linked_triggers['Titan Sentry'], ['Empyrean Charge'])
            self.assertTrue(aember_titles.isdisjoint({
                'Help from Future Self', 'Purse-a-phone', "Flint's Legend",
                "Flint's Stash", 'Treasure Island', 'Empyrean Charge',
            }))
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
            self.assertEqual(sum(not card['isToken'] for card in aember_skies), 573)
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
            presets = json.loads((site / 'data' / 'presets.json').read_text(encoding='utf-8'))
            self.assertEqual(
                [preset['name'] for preset in presets],
                list(STATIC_SITE_PRESETS),
            )
            self.assertEqual(
                [preset['name'] for preset in presets if preset.get('defaultInLab')],
                ['draconian-measures'],
            )
            linked_packages = json.loads(
                (site / 'data' / 'linked-packages.json').read_text(encoding='utf-8')
            )
            linked_triggers = {package['trigger']['title'] for package in linked_packages}
            self.assertEqual(linked_triggers, set(DEFAULT_LINKED_CARDS))
            self.assertTrue(all(
                companion.get('title')
                for package in linked_packages
                for companion in package['companions']
            ))
            filler_tokens = json.loads(
                (site / 'data' / 'filler-tokens.json').read_text(encoding='utf-8')
            )
            self.assertTrue(any(
                entry['house'] == 'Ekwidon' and entry['token']['title'] == 'Trader'
                for entry in filler_tokens
            ))
            self.assertIn('state.tokenNames', app_js)
            self.assertIn("IronyxRebels: 'rebels.png'", app_js)
            self.assertIn('function displayText(value)', app_js)
            self.assertIn('return canonicalText(value).replace(', app_js)
            self.assertIn('card: canonicalText(card.title)', app_js)
            self.assertIn('linkedCards(card).map(canonicalText)', app_js)
            self.assertNotIn('Standard copy', app_js)
            self.assertIn('preview-linked-list', (ROOT / 'web' / 'index.html').read_text(encoding='utf-8'))
            styles = (ROOT / 'web' / 'styles.css').read_text(encoding='utf-8')
            self.assertIn('.card-house-badge {', styles)
            self.assertIn('grid-template-columns: repeat(5, minmax(0, 1fr))', styles)

    def test_draft_window_size_adapts_to_screen(self):
        self.assertEqual(calculate_window_size(1920, 1080), (1400, 820))
        self.assertEqual(calculate_window_size(1024, 768), (984, 688))
        self.assertEqual(calculate_window_size(800, 600), (760, 520))

    def test_sample_card_gallery_uses_real_linked_and_enhancement_source_cards(self):
        samples = build_sample_previews(card_size=(165, 231))
        captions = [caption for caption, _image in samples]
        self.assertEqual(len(samples), 4)
        self.assertIn('Oversized', captions[0])
        self.assertIn('Linked', captions[1])
        self.assertIn('Bonus-icon source', captions[2])
        self.assertIn('Damage ×4', captions[2])
        self.assertIn('Bonus-icon source', captions[3])
        self.assertIn('aember ×2', captions[3])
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

    def test_prepare_cube_passes_recipe_support_pool_to_simulation_unless_manual(self):
        expected_supports = read_cube_definition(
            CUBE_LISTS['draconian-measures'],
        )['gigantic_support_pool']
        for manual in (False, True, None):
            expected_manual = manual is not False
            with self.subTest(manual=manual), tempfile.TemporaryDirectory() as folder:
                base = Path(folder)
                with (
                    patch('scripts.cubeforge.GENERATED_CUBES_DIR', base / 'cubes'),
                    patch('scripts.cubeforge.GENERATED_REPORTS_DIR', base / 'reports'),
                    patch('scripts.cubeforge.LOG_DIR', base / 'logs'),
                    patch('scripts.cubeforge.ensure_runtime_dirs'),
                    patch('scripts.cubeforge.simulate_drafts', return_value={'test': True}) as simulate,
                    patch('scripts.stats.cube_stats.generate_cube_stats_report', return_value=None),
                ):
                    result = prepare_cube(
                        preset='draconian-measures',
                        players=4,
                        seed=41,
                        simulate=1,
                        manual_gigantic_supports=manual,
                    )
                passed_pool = simulate.call_args.kwargs['gigantic_support_pool']
                self.assertEqual(passed_pool, None if expected_manual else expected_supports)
                self.assertEqual(result['manual_gigantic_supports'], expected_manual)

    def test_custom_recipe_support_pool_defaults_to_random_without_preset_assignments(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            recipe = base / 'custom.txt'
            metadata = base / 'cards.json'
            recipe.write_text(
                '# @gigantic-support-pool: Support A\n'
                + 'Big One\n'
                + 'Regular\n' * 119,
                encoding='utf-8',
            )
            metadata.write_text(json.dumps([
                {'cardTitle': 'Big One', 'houses': ['Dis'], 'cardType': 'Creature', 'big': True},
                {'cardTitle': 'Support A', 'houses': ['Dis'], 'cardType': 'Action'},
                {'cardTitle': 'Regular', 'houses': ['Dis'], 'cardType': 'Creature'},
            ]), encoding='utf-8')
            with (
                patch('scripts.cubeforge.GENERATED_CUBES_DIR', base / 'cubes'),
                patch('scripts.cubeforge.GENERATED_REPORTS_DIR', base / 'reports'),
                patch('scripts.cubeforge.LOG_DIR', base / 'logs'),
                patch('scripts.cubeforge.ensure_runtime_dirs'),
                patch('scripts.cubeforge.simulate_drafts', return_value={'test': True}) as simulate,
                patch('scripts.stats.cube_stats.generate_cube_stats_report', return_value=None),
            ):
                result = prepare_cube(
                    preset='custom', card_list=recipe, card_data=metadata,
                    players=2, simulate=1, seed=19,
                )
            self.assertFalse(result['manual_gigantic_supports'])
            self.assertFalse(result['diagnostics']['manual_enhancements'])
            self.assertEqual(
                set(result['diagnostics']['enhancement_inventory'].values()), {0},
                'without source metadata or manual assignments, the draft gets no bonus pips',
            )
            self.assertEqual(result['diagnostics']['gigantic_support_pool'], ['Support A'])
            self.assertEqual(simulate.call_args.kwargs['gigantic_support_pool'], ['Support A'])

    def test_nine_player_aember_skies_pool_distributes_finite_icons_and_builds_decks(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            with (
                patch('scripts.cubeforge.GENERATED_CUBES_DIR', base),
                patch('scripts.cubeforge.LOG_DIR', base),
                patch('scripts.cubeforge.ensure_runtime_dirs'),
            ):
                prepared = prepare_cube(preset='aember-skies', players=9, seed=42)
            diag = prepared['diagnostics']
            self.assertNotIn('house_enhancements', prepared)
            self.assertEqual(diag['enh_assigned'], diag['enh_totals'])
            self.assertTrue(all(count == 0 for count in diag['enh_unassigned'].values()))
            pool, _ = build_card_pool(load_cube_md(prepared['output']))
            self.assertEqual(len(pool), 573)
            self.assertTrue(any(any(card.get(key, 0) for key in ENHANCEMENT_KEYS) for card in pool))
            self.assertTrue(all(card['Enh.House'] == '' for card in pool))

            stats, house_map = load_card_stats_from_json(ROOT / 'data' / 'cards.json')
            initialize_bot_logs(9)
            players = run_draft(pool, house_map, stats, num_players=9, seed=42)
            self.assertEqual([len(picks) for picks in players], [60] * 9)
            for picks in players:
                deck = auto_build_best_deck(picks, stats=stats)
                self.assertIsNotNone(deck)
                self.assertEqual(len(deck['cards']), 36)

    def test_draconian_measures_generation_simulation_and_cubestats_report(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            cube_md = base / 'draconian-measures.md'
            log_file = base / 'draconian-measures.log'
            csv_file = base / 'draconian-measures.csv'
            stats_dir = base / 'stats_out'

            diag = generate_cube(
                cards_txt=ROOT / 'data' / 'cubes' / 'draconian-measures.txt',
                cards_json=ROOT / 'data' / 'cards.json',
                output_md=cube_md,
                log_file=log_file,
                cards_dir=ROOT / 'assets' / 'cards',
                stats_csv=csv_file,
                enable_enhancements=True,
                seed=42,
                skip_images=True,
            )
            self.assertEqual(diag['missing_titles'], [])
            self.assertEqual(diag['manual_enhancements'], True)
            self.assertEqual(diag['gigantic_count'], 7)
            self.assertGreater(diag['linked_count'], 0)
            self.assertEqual(diag['enh_assigned'], diag['enhancement_inventory'])
            self.assertTrue(all(count == 0 for count in diag['enh_unassigned'].values()))
            self.assertEqual(sum(diag['enh_assigned'].values()), 122)
            automatic = generate_cube(
                cards_txt=ROOT / 'data' / 'cubes' / 'draconian-measures.txt',
                cards_json=ROOT / 'data' / 'cards.json',
                output_md=base / 'automatic-seed-42.md',
                log_file=base / 'automatic-seed-42.log',
                cards_dir=ROOT / 'assets' / 'cards',
                stats_csv=None,
                seed=42,
                skip_images=True,
                manual_enhancements=False,
            )
            self.assertEqual(
                [(row['title'], row['enh_counts']) for row in diag['pool']],
                [(row['title'], row['enh_counts']) for row in automatic['pool']],
                'the per-copy recipe must freeze the exact seed-42 automatic allocation',
            )

            pool, _ = build_card_pool(load_cube_md(cube_md))
            self.assertEqual(len(pool), 527)
            self.assertTrue(all(card['Enh.House'] == '' for card in pool))
            stats_data, house_map = load_card_stats_from_json(ROOT / 'data' / 'cards.json')
            supports = diag['gigantic_support_pool']

            # The support helper works on per-draft copies; the source cube pool stays intact.
            pool_len_before = len(pool)
            sim = simulate_drafts(
                pool,
                stats=stats_data,
                house_map=house_map,
                num_players=4,
                num_drafts=2,
                base_seed=42,
                gigantic_support_pool=supports,
            )
            self.assertEqual(len(pool), pool_len_before)
            self.assertEqual(sim['total_seats'], 8)
            self.assertGreater(sim['legal_decks'], 0)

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


class RulesetAndPackCustomizationTests(unittest.TestCase):
    """Draft rulesets, customizable pack sizes/quantities, and token filler."""

    def test_ruleset_catalog_loads_with_classic_default_and_quick_entry(self):
        names = [ruleset['name'] for ruleset in RULESETS]
        self.assertIn('classic', names)
        self.assertIn('quick', names)
        self.assertIn('custom', names)
        classic = resolve_ruleset('classic')
        self.assertEqual(classic['numPacks'], 6)
        self.assertEqual(classic['packSize'], 10)
        self.assertIsNone(classic['maxPlayers'])
        self.assertTrue(classic['fillPodWithTokens'])
        self.assertEqual(picks_per_player('classic'), 60)
        self.assertEqual(DEFAULT_RULESET_NAME, 'classic')
        quick = resolve_ruleset('quick')
        self.assertEqual(picks_per_player('quick'), 28)
        custom = resolve_ruleset('custom')
        self.assertIsNone(custom['maxPlayers'])
        self.assertEqual(picks_per_player('custom'), 60)

    def test_studio_reveals_pack_fields_only_for_custom_ruleset(self):
        studio_py = (ROOT / 'scripts' / 'app.py').read_text(encoding='utf-8')
        self.assertIn('def _set_pack_fields_visible', studio_py)
        self.assertIn("if key == 'custom':", studio_py)
        self.assertIn('self._set_pack_fields_visible(True)', studio_py)
        self.assertIn('self._set_pack_fields_visible(False)', studio_py)
        # Selecting Custom keeps the previously selected ruleset's shape.
        self.assertIn('Keep whatever pack shape is currently set', studio_py)

    def test_resolve_ruleset_accepts_names_dicts_and_empty_seat_caps(self):
        self.assertEqual(resolve_ruleset(None)['name'], DEFAULT_RULESET_NAME)
        custom = resolve_ruleset({
            'name': 'adhoc',
            'displayName': 'Ad hoc',
            'packSize': 5,
            'numPacks': 2,
            'maxPlayers': '',
            'fillPodWithTokens': False,
        })
        self.assertEqual(custom['packSize'], 5)
        self.assertEqual(custom['numPacks'], 2)
        self.assertIsNone(custom['maxPlayers'])
        self.assertFalse(custom['fillPodWithTokens'])
        with self.assertRaises(ValueError):
            resolve_ruleset('no-such-ruleset')
        with self.assertRaises(ValueError):
            resolve_ruleset({'name': 'bad', 'packSize': 0, 'numPacks': 6})

    def test_effective_max_players_follows_cube_size_or_tightened_cap(self):
        # Empty cap → dictated by cube size: 600 copies ÷ 60 picks = 10 seats.
        self.assertEqual(effective_max_players('classic', 600), 10)
        # A stored cap can only lower the cube-size limit.
        capped = {'name': 'capped', 'packSize': 10, 'numPacks': 6, 'maxPlayers': 3}
        self.assertEqual(effective_max_players(capped, 600), 3)
        # And the cube size still wins when it is the tighter limit.
        self.assertEqual(effective_max_players(capped, 120), 2)

    def test_ruleset_catalog_validation_rejects_malformed_files(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            manifest = base / 'rulesets.json'
            manifest.write_text(json.dumps([
                {'id': 1, 'name': 'ok', 'displayName': 'Ok', 'numPacks': 6, 'packSize': 10},
                {'id': 1, 'name': 'dup', 'displayName': 'Dup', 'numPacks': 6, 'packSize': 10},
            ]), encoding='utf-8')
            with self.assertRaises(ValueError):
                load_rulesets(manifest)
            manifest.write_text(json.dumps([
                {'id': 1, 'name': 'nope', 'displayName': 'Nope', 'numPacks': 0, 'packSize': 10},
            ]), encoding='utf-8')
            with self.assertRaises(ValueError):
                load_rulesets(manifest)

    def test_run_draft_supports_custom_pack_sizes_and_quantities(self):
        initialize_bot_logs(2)
        pool = [
            {'CardTitle': f'Card {index}', 'House': 'Brobnar', 'CopyId': f'copy-{index}'}
            for index in range(20)
        ]
        players = run_draft(pool, {}, {}, num_players=2, seed=7, pack_size=5, num_rounds=2)
        self.assertEqual([len(picks) for picks in players], [10, 10])
        drafted_ids = {card['CopyId'] for picks in players for card in picks}
        self.assertEqual(len(drafted_ids), 20, 'every copy is dealt exactly once')

        with self.assertRaises(ValueError):
            run_draft(pool, {}, {}, num_players=2, seed=7, pack_size=0, num_rounds=2)
        with self.assertRaises(ValueError):
            run_draft(pool, {}, {}, num_players=2, seed=7, pack_size=5, num_rounds=3)

    def test_build_deck_honors_fill_pod_with_tokens(self):
        def card(title, house, copy_id):
            return {'CardTitle': title, 'House': house, 'CopyId': copy_id}

        chosen = {
            'Brobnar': [card(f'B{index}', 'Brobnar', f'b-{index}') for index in range(6)],
            'Dis': [card(f'D{index}', 'Dis', f'd-{index}') for index in range(6)],
            'Logos': [card(f'L{index}', 'Logos', f'l-{index}') for index in range(6)],
        }
        filled = build_deck(chosen)
        self.assertEqual(len(filled['cards']), 36)
        self.assertTrue(all(count == 6 for count in filled['tokens_per_house'].values()))
        self.assertTrue(filled['fill_pod_with_tokens'])

        chosen_again = {
            house: [dict(entry) for entry in cards] for house, cards in chosen.items()
        }
        unfilled = build_deck(chosen_again, fill_pod_with_tokens=False)
        self.assertEqual(len(unfilled['cards']), 18)
        self.assertEqual(unfilled['tokens_per_house'], {'Brobnar': 0, 'Dis': 0, 'Logos': 0})
        self.assertFalse(unfilled['fill_pod_with_tokens'])
        self.assertFalse(any(entry.get('is_token') for entry in unfilled['cards']))

        # The 6–12 slot rule still applies with the filler off.
        thin = {
            'Brobnar': [card('B0', 'Brobnar', 'b-thin')],
            'Dis': [card(f'D{index}', 'Dis', f'd-thin-{index}') for index in range(6)],
            'Logos': [card(f'L{index}', 'Logos', f'l-thin-{index}') for index in range(6)],
        }
        with self.assertRaises(ValueError):
            build_deck(thin, fill_pod_with_tokens=False)

    def test_prepare_cube_applies_ruleset_and_pack_overrides(self):
        classic = prepare_cube(preset='full', players=2, seed=42, ruleset='classic')
        self.assertEqual(classic['pack_size'], 10)
        self.assertEqual(classic['num_packs'], 6)
        self.assertEqual(classic['picks_per_player'], 60)
        self.assertTrue(classic['fill_pod_with_tokens'])
        self.assertEqual(classic['max_players'], classic['pool_size'] // 60)

        quick = prepare_cube(preset='full', players=2, seed=42, ruleset='quick')
        self.assertEqual(quick['picks_per_player'], 28)
        self.assertEqual(quick['max_players'], quick['pool_size'] // 28)

        custom = prepare_cube(
            preset='full',
            players=2,
            seed=42,
            ruleset='classic',
            pack_size=5,
            num_packs=4,
            fill_pod_with_tokens=False,
        )
        self.assertEqual(custom['pack_size'], 5)
        self.assertEqual(custom['num_packs'], 4)
        self.assertEqual(custom['picks_per_player'], 20)
        self.assertFalse(custom['fill_pod_with_tokens'])
        self.assertEqual(custom['max_players'], custom['pool_size'] // 20)

        with self.assertRaises(ValueError):
            prepare_cube(preset='full', players=2, pack_size=0)

    def test_docs_folder_covers_components_and_contribution_guides(self):
        for relative in (
            'docs/draft-scripts.md',
            'docs/studio.md',
            'docs/lab.md',
            'docs/content.md',
            'docs/contributing.md',
            'docs/adding-a-cube.md',
            'docs/adding-a-ruleset.md',
        ):
            self.assertTrue((ROOT / relative).is_file(), f'missing {relative}')

        readme = (ROOT / 'README.md').read_text(encoding='utf-8')
        for relative in (
            'docs/draft-scripts.md',
            'docs/studio.md',
            'docs/lab.md',
            'docs/content.md',
            'docs/contributing.md',
            'docs/adding-a-cube.md',
            'docs/adding-a-ruleset.md',
        ):
            self.assertIn(relative, readme, f'README must link {relative}')
        self.assertIn('data/rulesets.json', readme)
        self.assertIn('Feature wishlist', readme)
        self.assertIn('not a commitment', readme)
        self.assertIn('Multiplayer Lab draft', readme)
        self.assertIn(
            'Solve missing filler token for Keyraken and Ouboros houses', readme
        )

    def test_lab_customization_view_and_ruleset_controls_exist(self):
        index_html = (ROOT / 'web' / 'index.html').read_text(encoding='utf-8')
        self.assertIn('id="customization-view"', index_html)
        self.assertIn('data-tab="customization-view"', index_html)
        for topic in (
            'Contribute draft rulesets',
            'Contribute cubes',
            'Contribute code',
            'Contribute content',
        ):
            self.assertIn(topic, index_html)
        for guide in (
            'docs/adding-a-ruleset.md',
            'docs/adding-a-cube.md',
            'docs/contributing.md',
            'docs/content.md',
        ):
            self.assertIn(guide, index_html)
        self.assertIn('id="ruleset-select"', index_html)
        self.assertIn('id="pack-size-input"', index_html)
        self.assertIn('id="num-packs-input"', index_html)
        self.assertIn('id="fill-tokens-toggle"', index_html)
        # Pack inputs belong to the built-in Custom ruleset: present but hidden by
        # default, revealed only when Custom is selected.
        self.assertIn('id="pack-size-field" class="control-field" hidden', index_html)
        self.assertIn('id="num-packs-field" class="control-field" hidden', index_html)
        self.assertIn('id="fill-tokens-field" class="control-field checkbox-field" hidden', index_html)

        app_js = (ROOT / 'web' / 'app.js').read_text(encoding='utf-8')
        self.assertIn("fetchStaticJson('rulesets.json')", app_js)
        self.assertIn('function picksPerPlayer()', app_js)
        self.assertIn("setShapeFieldsVisible(ruleset.name === 'custom')", app_js)
        self.assertIn("keepShape: ruleset.name === 'custom'", app_js)
        self.assertIn('state.fillTokens', app_js)
        self.assertNotIn('playerCount * 60', app_js)
        self.assertNotIn('splice(0, 10)', app_js)


class BotDraftingBehaviorTests(unittest.TestCase):
    """Bots treat AERC goals as a reference, keep scoring past them, and pivot."""

    @staticmethod
    def _profile(ea, ac, cc, eff=2.0, rec=1.0, art=0.5):
        return {
            'expectedAmber': ea, 'amberControl': ac, 'creatureControl': cc,
            'artifactControl': art, 'efficiency': eff, 'recursion': rec,
            'traits': [], 'synergies': [],
        }

    def setUp(self):
        initialize_bot_logs(2)

    def _committed_picks(self):
        picks, stats, house_map = [], {}, {}
        for house, count in (('Brobnar', 8), ('Dis', 4), ('Shadows', 4)):
            for index in range(count):
                title = f'{house}{index}'
                stats[title] = self._profile(4, 3, 3)
                house_map[title] = house
                picks.append({'House': house, 'CardTitle': title})
        return picks, stats, house_map

    def test_bot_pick_scores_stats_beyond_aerc_goals(self):
        picks, stats, house_map = self._committed_picks()
        # The reference goals are already met by the committed picks; surplus
        # expectedAmber must still decide between two otherwise identical cards.
        stats['LowEA'] = self._profile(1, 0, 0, eff=3, rec=0, art=0)
        stats['HighEA'] = self._profile(9, 0, 0, eff=3, rec=0, art=0)
        house_map.update({'LowEA': 'Brobnar', 'HighEA': 'Brobnar'})
        chosen = bot_pick(
            [
                {'House': 'Brobnar', 'CardTitle': 'LowEA'},
                {'House': 'Brobnar', 'CardTitle': 'HighEA'},
            ],
            picks, stats, house_map, 0,
        )
        self.assertEqual(chosen['CardTitle'], 'HighEA')
        self.assertGreater(BEYOND_GOAL_RATE, 0)

    def test_bot_pick_pivots_only_for_a_clearly_better_off_house_card(self):
        picks, stats, house_map = self._committed_picks()
        stats['StrongB'] = self._profile(9, 6, 6, eff=6, rec=3)
        stats['Modest'] = self._profile(6, 3, 3, eff=2, rec=1)
        stats['Monster'] = self._profile(16, 9, 11, eff=8, rec=5)
        house_map.update({'StrongB': 'Brobnar', 'Modest': 'Logos', 'Monster': 'Logos'})

        # Discipline: a modest off-house card still loses to the committed house.
        chosen = bot_pick(
            [
                {'House': 'Brobnar', 'CardTitle': 'StrongB'},
                {'House': 'Logos', 'CardTitle': 'Modest'},
            ],
            picks, stats, house_map, 0,
        )
        self.assertEqual(chosen['CardTitle'], 'StrongB')
        self.assertFalse(get_bot_logs()[0][-1]['score_breakdown'].get('pivot'))

        # Direction change: a genuinely great off-house card is taken anyway.
        chosen = bot_pick(
            [
                {'House': 'Brobnar', 'CardTitle': 'StrongB'},
                {'House': 'Logos', 'CardTitle': 'Monster'},
            ],
            picks, stats, house_map, 0,
        )
        self.assertEqual(chosen['CardTitle'], 'Monster')
        breakdown = get_bot_logs()[0][-1]['score_breakdown']
        self.assertTrue(breakdown.get('pivot'))
        self.assertEqual(breakdown['house_weight'], HOUSE_PIVOT_WEIGHT)
        self.assertGreater(HOUSE_PIVOT_RATIO, 1.0)

    def test_variant_corners_match_keyteki_style_in_both_uis(self):
        app_js = (ROOT / 'web' / 'app.js').read_text(encoding='utf-8')
        styles = (ROOT / 'web' / 'styles.css').read_text(encoding='utf-8')
        self.assertIn("corner.className = 'card-house-corner'", app_js)
        self.assertIn('HOUSE_PIVOT_RATIO', app_js)
        self.assertIn('BEYOND_GOAL_RATE', app_js)
        self.assertIn('applyHouseWeight', app_js)
        self.assertIn('.card-house-corner {', styles)
        self.assertIn('var(--house-color', styles)
        # Keyteki's maverick-<house> corner geometry: triangle only, no border.
        self.assertIn('clip-path: polygon(17.8% 16.7%, 100% 16.7%, 22.2% 100%)', styles)

        draft_ui = (ROOT / 'scripts' / 'draft_ui.py').read_text(encoding='utf-8')
        self.assertIn('def overlay_house_corner', draft_ui)
        self.assertIn('self._needs_house_corner(', draft_ui)

        corner = overlay_house_corner(
            Image.new('RGBA', (60, 84), (90, 90, 90, 255)), 'Brobnar',
        )
        self.assertEqual(corner.size, (60, 84))
        # House-colored corner triangle at keyteki's vertices…
        self.assertEqual(corner.getpixel((15, 4))[:3], (198, 56, 38))
        # …and never a full-card border: the rest stays the raw face.
        self.assertEqual(corner.getpixel((59, 83))[:3], (90, 90, 90))
        self.assertEqual(corner.getpixel((1, 1))[:3], (90, 90, 90))

    def test_static_site_bundles_synergy_data_for_browser_bots(self):
        site_src = (ROOT / 'scripts' / 'build_static_site.py').read_text(encoding='utf-8')
        self.assertIn("'synergies': synergies", site_src)
        self.assertIn("'traits': traits", site_src)
        self.assertIn("'stats': _meta_stats(card)", site_src)

        from scripts.build_static_site import _meta_stats, _meta_synergies

        records = json.loads((ROOT / 'data' / 'cards.json').read_text(encoding='utf-8'))
        with_syn = next(
            record for record in records
            if record.get('extraCardInfo.synergies') or record.get('synergies')
        )
        traits, synergies = _meta_synergies(with_syn)
        self.assertTrue(synergies)
        self.assertTrue(all({'trait', 'house', 'rating'} <= set(item) for item in synergies))
        companion_stats = _meta_stats(records[0])
        self.assertEqual(
            set(companion_stats),
            {'amberControl', 'expectedAmber', 'artifactControl', 'creatureControl', 'efficiency', 'recursion'},
        )


if __name__ == '__main__':
    unittest.main()
