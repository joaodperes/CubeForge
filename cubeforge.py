"""Run CubeForge with full, expanded, enhancement-test, or custom cubes.

Examples:
    python cubeforge.py
    python cubeforge.py --preset expanded --players 4 --seed 42
    python cubeforge.py --preset expanded --stats --simulate 10 --prepare-only
    python cubeforge.py --preset enhancement-test --seed 42
    python cubeforge.py --preset custom --card-list my_cube.txt --house-enhancements 0.05 --prepare-only
    DOK_API_KEY=... python cubeforge.py --refresh-cards --prepare-only
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

import requests

from cube_generator import generate_cube
from draft_simulator import (
    build_card_pool,
    load_card_stats_from_json,
    load_cube_md,
    simulate_drafts,
)

ROOT = Path(__file__).resolve().parent
PRESETS = {
    'full': ROOT / 'presets' / 'full.txt',
    'expanded': ROOT / 'presets' / 'expanded.txt',
    'enhancement-test': ROOT / 'presets' / 'enhancement-test.txt',
}
DOK_URL = 'https://decksofkeyforge.com/public-api/v1/cards'
GENERATED = ROOT / 'cards' / 'generated'
STATS_GENERATED = ROOT / 'stats' / 'generated'


def flatten_card_fields(value, prefix=''):
    """Preserve DoK array fields and flatten nested objects to dotted keys."""
    result = {}
    for key, data in value.items():
        path = f'{prefix}.{key}' if prefix else key
        if isinstance(data, dict):
            result.update(flatten_card_fields(data, path))
        else:
            result[path] = data
    return result


def refresh_card_database(destination: Path):
    """Update local DoK metadata; never commit or print an API key."""
    key = os.environ.get('DOK_API_KEY')
    if not key:
        raise ValueError('Set DOK_API_KEY in your environment to use --refresh-cards.')
    response = requests.get(
        DOK_URL,
        headers={'Api-Key': key, 'Accept': 'application/json'},
        timeout=90,
    )
    response.raise_for_status()
    records = response.json()
    if not isinstance(records, list) or not records or not isinstance(records[0], dict):
        raise ValueError('DoK did not return a card array; existing metadata left intact.')
    flattened = [flatten_card_fields(card) for card in records]
    if not all(isinstance(card.get('cardTitle'), str) for card in flattened):
        raise ValueError('DoK response is missing card titles; existing metadata left intact.')
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix('.tmp')
    try:
        temporary.write_text(json.dumps(flattened, ensure_ascii=False, indent=2), encoding='utf-8')
        temporary.replace(destination)
    finally:
        temporary.unlink(missing_ok=True)
    print(f'Updated card metadata: {len(flattened)} cards -> {destination}')


def parser():
    p = argparse.ArgumentParser(description='Prepare, analyze, simulate, and play CubeForge.')
    p.add_argument(
        '--preset',
        choices=['full', 'expanded', 'enhancement-test', 'custom'],
        default='full',
        help='Cube preset to use (default: full)',
    )
    p.add_argument('--card-list', type=Path, help='One card title per line (required for custom preset)')
    p.add_argument(
        '--card-data',
        type=Path,
        default=ROOT / 'cards' / 'cards.json',
        help='Optional alternative DoK JSON database',
    )
    p.add_argument(
        '--linked-cards',
        type=Path,
        help='Optional JSON file mapping trigger card titles to linked companion lists',
    )
    p.add_argument('--players', type=int, default=3, help='Total players, including the human (default: 3)')
    p.add_argument('--seed', type=int, help='Reproduce the same randomized enhancements and packs')
    p.add_argument('--no-enhancements', action='store_true', help='Disable all generated enhancements')
    p.add_argument(
        '--house-enhancements',
        type=float,
        default=None,
        help='House enhancement rate (0-1) or exact count (>= 1). Defaults to 0.05 for expanded, 0 otherwise.',
    )
    p.add_argument('--download-images', action='store_true', help='Fetch missing card images')
    p.add_argument('--refresh-cards', action='store_true', help='Download DoK data (requires DOK_API_KEY)')
    p.add_argument('--stats', action='store_true', help='Generate CubeStats charts and balance report')
    p.add_argument(
        '--simulate',
        type=int,
        default=0,
        metavar='N',
        help='Run N headless all-bot drafts and print/export balance metrics',
    )
    p.add_argument('--prepare-only', action='store_true', help='Generate and validate without opening the UI')
    return p


def main(argv=None):
    p = parser()
    args = p.parse_args(argv)
    if args.preset == 'custom':
        if not args.card_list:
            p.error('--preset custom requires --card-list')
        card_list = args.card_list.expanduser().resolve()
    else:
        if args.card_list:
            p.error('--card-list requires --preset custom')
        card_list = PRESETS[args.preset]
    if not card_list.is_file():
        p.error(f'Card list not found: {card_list}')
    card_data = args.card_data.expanduser().resolve()
    if args.refresh_cards:
        refresh_card_database(card_data)
    if not card_data.is_file():
        p.error(f'Card database not found: {card_data}')
    if args.simulate < 0:
        p.error('--simulate must be 0 or greater')

    house_enh = args.house_enhancements
    if house_enh is None:
        house_enh = 0.05 if (args.preset == 'expanded' and not args.no_enhancements) else 0.0
    if args.no_enhancements:
        house_enh = 0.0

    GENERATED.mkdir(parents=True, exist_ok=True)
    variant = 'plain' if args.no_enhancements else 'enhanced'
    output = GENERATED / f'{args.preset}-{variant}.md'
    log = output.with_suffix('.log')
    stats_csv = output.with_suffix('.csv')

    diagnostics = generate_cube(
        cards_txt=card_list,
        cards_json=card_data,
        output_md=output,
        log_file=log,
        cards_dir=ROOT / 'cards',
        stats_csv=stats_csv,
        enable_enhancements=not args.no_enhancements,
        house_enhancements=house_enh,
        linked_cards_path=args.linked_cards.expanduser().resolve() if args.linked_cards else None,
        seed=args.seed,
        skip_images=not args.download_images,
    )

    pool, _ = build_card_pool(load_cube_md(output))
    max_players = len(pool) // 60
    if args.players < 2 or args.players > max_players:
        p.error(f'{len(pool)} draftable cards support 2–{max_players} players; requested {args.players}.')

    if diagnostics['missing_titles']:
        print(
            f"Warning: {len(diagnostics['missing_titles'])} title(s) were not resolved. See {log}",
            file=sys.stderr,
        )

    print(
        f"Prepared {len(pool)} draftable card copies for {args.players} players "
        f"(gigantics={diagnostics['gigantic_count']}, linked={diagnostics['linked_count']}, "
        f"house_enh={diagnostics['house_enh_assigned']})."
    )
    print(f'Card cube: {output}')

    sim_results = None
    if args.simulate > 0:
        stats_data, house_map = load_card_stats_from_json(card_data)
        sim_results = simulate_drafts(
            pool,
            stats=stats_data,
            house_map=house_map,
            num_players=args.players,
            num_drafts=args.simulate,
            base_seed=args.seed if args.seed is not None else 42,
        )
        print(
            f"Simulated {sim_results['num_drafts']} drafts × {sim_results['num_players']} bots: "
            f"{sim_results['legal_decks']}/{sim_results['total_seats']} legal 36-card decks "
            f"({sim_results['legal_deck_rate_pct']}%), avg tokens={sim_results['avg_tokens_per_deck']}, "
            f"avg enh pips={sim_results['avg_enh_pips_per_deck']}."
        )

    if args.stats or sim_results is not None:
        from stats.cube_stats import generate_cube_stats_report

        report_dir = STATS_GENERATED / f'{args.preset}-{variant}'
        report = generate_cube_stats_report(
            out_dir=report_dir,
            cube_md=output,
            cards_json=card_data,
            simulation_results=sim_results,
        )
        print(f"CubeStats report ({len(report['charts'])} charts): {report['markdown_report']}")

    if not args.prepare_only and args.simulate == 0:
        env = os.environ.copy()
        env.update({
            'CUBEFORGE_CARD_LIST': str(card_list),
            'CUBEFORGE_CARDS_JSON': str(card_data),
            'CUBEFORGE_CUBE_OUTPUT': str(output),
            'CUBEFORGE_CUBE_PATH': str(output),
            'CUBEFORGE_LOG_OUTPUT': str(log),
            'CUBEFORGE_ENABLE_ENHANCEMENTS': '0' if args.no_enhancements else '1',
            'CUBEFORGE_HOUSE_ENHANCEMENTS': str(house_enh),
            'CUBEFORGE_NUM_PLAYERS': str(args.players),
            'SKIP_IMAGE_DOWNLOAD': '0' if args.download_images else '1',
        })
        if args.seed is not None:
            env['CUBEFORGE_SEED'] = str(args.seed)
        else:
            env.pop('CUBEFORGE_SEED', None)
        subprocess.run([sys.executable, str(ROOT / 'draft_ui.py')], cwd=ROOT, env=env, check=True)


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, requests.RequestException, subprocess.CalledProcessError) as exc:
        print(f'CubeForge error: {exc}', file=sys.stderr)
        sys.exit(1)
