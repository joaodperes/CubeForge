"""CubeForge command-line coordinator and shared workflow functions.

Run ``python cubeforge.py`` for the graphical control center. All features remain
available from the CLI for contributors and automated workflows.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

import requests

from .cube_definition import read_cube_definition, read_cube_titles
from .cube_generator import generate_cube
from .draft_simulator import (
    build_card_pool,
    load_card_stats_from_json,
    load_cube_md,
    simulate_drafts,
)
from .fetch_card_images import fetch_card_images
from .mechanics import display_text
from .rulesets import (
    DEFAULT_RULESET_NAME,
    RULESETS,
    effective_max_players,
    resolve_ruleset,
)
from .paths import (
    CARD_DATA_PATH,
    CARD_IMAGES_DIR,
    ENHANCEMENT_ICONS_DIR,
    HOUSE_ICONS_DIR,
    CUBE_LISTS,
    DEFAULT_STUDIO_PRESET,
    GENERATED_CUBES_DIR,
    GENERATED_REPORTS_DIR,
    LOG_DIR,
    PROJECT_ROOT,
    PRESET_OUTPUT_STEMS,
    ensure_runtime_dirs,
    load_local_env,
)

DOK_URL = 'https://decksofkeyforge.com/public-api/v1/cards'
PRESETS = dict(CUBE_LISTS)


def flatten_card_fields(value, prefix=''):
    """Preserve DoK arrays and flatten nested objects to dotted keys."""
    result = {}
    for key, data in value.items():
        path = f'{prefix}.{key}' if prefix else key
        if isinstance(data, dict):
            result.update(flatten_card_fields(data, path))
        else:
            result[path] = data
    return result


def refresh_card_database(destination: str | Path = CARD_DATA_PATH) -> int:
    """Refresh the bundled card JSON; only this operation needs DOK_API_KEY."""
    load_local_env()
    key = os.environ.get('DOK_API_KEY')
    if not key:
        raise ValueError(
            'DOK_API_KEY is missing. Add it to the project .env file (copy .env.example) '
            'or set it in your environment. Normal cube generation uses the bundled cards.json and needs no key.'
        )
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

    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(destination.suffix + '.tmp')
    try:
        temporary.write_text(json.dumps(flattened, ensure_ascii=False, indent=2), encoding='utf-8')
        temporary.replace(destination)
    finally:
        temporary.unlink(missing_ok=True)
    return len(flattened)


def _read_titles(path: Path, cards_json_path: Path = CARD_DATA_PATH) -> list[str]:
    return read_cube_titles(path, cards_json_path)


def prepare_cube(
    preset: str | None = DEFAULT_STUDIO_PRESET,
    players: int = 3,
    seed: int | None = None,
    no_enhancements: bool = False,
    card_list: str | Path | None = None,
    card_data: str | Path = CARD_DATA_PATH,
    linked_cards: str | Path | None = None,
    download_images: bool = False,
    stats: bool = False,
    simulate: int = 0,
    assignment_mode: str = 'as-designed',
    house_enhancement_rate: float | int | None = None,
    manual_enhancements: bool | None = None,
    manual_gigantic_supports: bool | None = None,
    ruleset: str | dict | None = None,
    pack_size: int | None = None,
    num_packs: int | None = None,
    fill_pod_with_tokens: bool | None = None,
) -> dict:
    """Build a cube and optionally update its art, stats, and bot simulation.

    The draft shape comes from a stored ruleset (``data/rulesets.json``); the
    explicit ``pack_size``, ``num_packs``, and ``fill_pod_with_tokens`` arguments
    override that ruleset's defaults for one run.
    """
    load_local_env()
    if preset is None:
        raise ValueError(
            'No cube preset recipes were found in data/cubes/. '
            'Add a recipe or choose preset="custom" with card_list.'
        )
    if preset == 'custom':
        if not card_list:
            raise ValueError('Custom cubes need a card list file.')
        list_path = Path(card_list).expanduser().resolve()
    else:
        if card_list is not None:
            raise ValueError('A custom card list is only valid with preset="custom".')
        if preset not in PRESETS:
            raise ValueError(f'Unknown preset: {preset}')
        list_path = PRESETS[preset]
    if not list_path.is_file():
        raise FileNotFoundError(f'Cube definition not found: {list_path}')

    card_data_path = Path(card_data).expanduser().resolve()
    if not card_data_path.is_file():
        raise FileNotFoundError(f'Card metadata not found: {card_data_path}')
    if players < 2:
        raise ValueError('A draft needs at least two players.')
    if simulate < 0:
        raise ValueError('Simulation count cannot be negative.')
    normalized_assignment_mode = str(assignment_mode or '').strip().casefold().replace('_', '-')
    if normalized_assignment_mode not in {'as-designed', 'randomized'}:
        raise ValueError('Assignment mode must be either "as-designed" or "randomized".')
    as_designed = normalized_assignment_mode == 'as-designed'

    resolved_ruleset = resolve_ruleset(ruleset)
    resolved_pack_size = resolved_ruleset['packSize'] if pack_size is None else pack_size
    resolved_num_packs = resolved_ruleset['numPacks'] if num_packs is None else num_packs
    if isinstance(resolved_pack_size, bool) or not isinstance(resolved_pack_size, int) or resolved_pack_size < 1:
        raise ValueError(f'Cards per pack must be a whole number of at least 1, got {pack_size!r}.')
    if isinstance(resolved_num_packs, bool) or not isinstance(resolved_num_packs, int) or resolved_num_packs < 1:
        raise ValueError(f'Number of packs must be a whole number of at least 1, got {num_packs!r}.')
    resolved_fill_tokens = (
        resolved_ruleset['fillPodWithTokens'] if fill_pod_with_tokens is None
        else bool(fill_pod_with_tokens)
    )
    picks_per_player = resolved_pack_size * resolved_num_packs

    ensure_runtime_dirs()
    variant = 'plain' if no_enhancements else normalized_assignment_mode
    output_stem = PRESET_OUTPUT_STEMS.get(preset, preset)
    output = GENERATED_CUBES_DIR / f'{output_stem}-{variant}.md'
    stats_csv = GENERATED_CUBES_DIR / f'{output_stem}-{variant}.csv'
    log_path = LOG_DIR / f'{output_stem}-{variant}.log'

    image_report = None
    if download_images:
        image_report = fetch_card_images(
            cards_json=card_data_path,
            output_dir=CARD_IMAGES_DIR,
            titles=_read_titles(list_path, card_data_path),
        )

    diagnostics = generate_cube(
        cards_txt=list_path,
        cards_json=card_data_path,
        output_md=output,
        log_file=log_path,
        cards_dir=CARD_IMAGES_DIR,
        stats_csv=stats_csv,
        enable_enhancements=not no_enhancements,
        linked_cards_path=Path(linked_cards).expanduser().resolve() if linked_cards else None,
        seed=seed,
        as_designed=as_designed,
        house_enhancement_rate=house_enhancement_rate,
        manual_enhancements=manual_enhancements,
        manual_gigantic_supports=manual_gigantic_supports,
        # Image downloads go through the dedicated skip-existing image manager above.
        skip_images=True,
    )

    pool, _ = build_card_pool(load_cube_md(output))
    gigantic_support_pool = list(diagnostics['gigantic_support_pool'])
    use_preset_supports = bool(diagnostics['manual_gigantic_supports'])
    cube_max_players = len(pool) // picks_per_player
    ruleset_max_players = resolved_ruleset['maxPlayers']
    max_players = effective_max_players(
        resolved_ruleset,
        len(pool),
        pack_size=resolved_pack_size,
        num_packs=resolved_num_packs,
    )
    if players > max_players:
        if ruleset_max_players is not None and cube_max_players > ruleset_max_players:
            reason = (
                f'the {resolved_ruleset["displayName"]} ruleset caps seats at {ruleset_max_players}'
            )
        else:
            reason = f'{len(pool)} draftable copies support 2–{max_players} players'
        raise ValueError(f'{reason}; requested {players}.')

    sim_results = None
    if simulate > 0:
        stats_data, house_map = load_card_stats_from_json(card_data_path)
        sim_results = simulate_drafts(
            pool,
            stats=stats_data,
            house_map=house_map,
            num_players=players,
            num_drafts=simulate,
            base_seed=seed if seed is not None else 42,
            gigantic_support_pool=(
                gigantic_support_pool
                if gigantic_support_pool and not use_preset_supports
                else None
            ),
            pack_size=resolved_pack_size,
            num_rounds=resolved_num_packs,
        )

    report = None
    if stats or sim_results is not None:
        from .stats.cube_stats import generate_cube_stats_report
        report_variant = f'{output_stem}-{variant}'
        if gigantic_support_pool:
            support_mode = 'preset-supports' if use_preset_supports else 'random-supports'
            report_variant = f'{report_variant}-{support_mode}'
        report = generate_cube_stats_report(
            out_dir=GENERATED_REPORTS_DIR / report_variant,
            cube_md=output,
            cards_json=card_data_path,
            simulation_results=sim_results,
        )

    return {
        'preset': preset,
        'variant': variant,
        'assignment_mode': normalized_assignment_mode,
        'house_enhancement_rate': diagnostics['house_enhancement_rate'],
        'players': players,
        'output': output,
        'stats_csv': stats_csv,
        'log': log_path,
        'diagnostics': diagnostics,
        'pool_size': len(pool),
        'max_players': max_players,
        'image_report': image_report,
        'simulation': sim_results,
        'report': report,
        'card_data': card_data_path,
        'gigantic_support_pool': gigantic_support_pool,
        'manual_gigantic_supports': use_preset_supports,
        'ruleset': resolved_ruleset['name'],
        'ruleset_display': resolved_ruleset['displayName'],
        'pack_size': resolved_pack_size,
        'num_packs': resolved_num_packs,
        'picks_per_player': picks_per_player,
        'fill_pod_with_tokens': resolved_fill_tokens,
        'ruleset_max_players': ruleset_max_players,
    }


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description='Prepare, analyze, simulate, and play CubeForge.')
    p.add_argument('--preset', choices=[*PRESETS, 'custom'], default=DEFAULT_STUDIO_PRESET)
    p.add_argument('--card-list', type=Path, help='One title per line; only for --preset custom')
    p.add_argument('--card-data', type=Path, default=CARD_DATA_PATH, help='Optional alternate card metadata JSON')
    p.add_argument('--linked-cards', type=Path, help='Optional JSON mapping linked trigger cards to companions')
    p.add_argument('--players', type=int, default=3, help='Players including the human (default: 3)')
    p.add_argument(
        '--seed', type=int,
        help='Make variable-component assignments, icon distribution, and pack randomization reproducible',
    )
    p.add_argument(
        '--assignment-mode',
        choices=('as-designed', 'randomized'),
        default='as-designed',
        help='Use recipe-authored assignments where present, or reroll variable components from the seed',
    )
    p.add_argument(
        '--house-enhancement-rate',
        type=float,
        help='Randomized-mode House Enhancement rate (0–1) or exact whole-number count (1+); recipe default otherwise',
    )
    p.add_argument(
        '--no-enhancements',
        action='store_true',
        help='Disable bonus-icon assignment',
    )
    assignment_mode = p.add_mutually_exclusive_group()
    assignment_mode.add_argument(
        '--manual-enhancements',
        dest='manual_enhancements',
        action='store_true',
        help='(Compatibility override) Read per-copy Enh.* assignments from the selected cube list',
    )
    assignment_mode.add_argument(
        '--auto-enhancements',
        dest='manual_enhancements',
        action='store_false',
        help='(Compatibility override) Ignore recipe annotations for standard enhancement pips',
    )
    p.set_defaults(manual_enhancements=None)
    support_mode = p.add_mutually_exclusive_group()
    support_mode.add_argument(
        '--manual-gigantic-supports',
        dest='manual_gigantic_supports',
        action='store_true',
        help='(Compatibility override) Use per-copy Gigantic support assignments from the recipe',
    )
    support_mode.add_argument(
        '--random-gigantic-supports',
        dest='manual_gigantic_supports',
        action='store_false',
        help='(Compatibility override) Randomize Gigantic supports from the recipe pool',
    )
    p.set_defaults(manual_gigantic_supports=None)
    p.add_argument(
        '--ruleset',
        choices=[ruleset['name'] for ruleset in RULESETS],
        default=None,
        help='Stored draft ruleset controlling pack size, pack count, seat cap, and token filler '
             f'(default: {DEFAULT_RULESET_NAME})',
    )
    p.add_argument(
        '--pack-size', type=int, metavar='N',
        help='Cards per pack; overrides the selected ruleset for this run',
    )
    p.add_argument(
        '--num-packs', type=int, metavar='N',
        help='Packs (rounds) per player; overrides the selected ruleset for this run',
    )
    token_filler = p.add_mutually_exclusive_group()
    token_filler.add_argument(
        '--fill-pod-with-tokens',
        dest='fill_pod_with_tokens',
        action='store_true',
        help='Fill exported decks to 36 cards with house filler tokens (ruleset default unless set)',
    )
    token_filler.add_argument(
        '--no-fill-pod-with-tokens',
        dest='fill_pod_with_tokens',
        action='store_false',
        help='Export decks with drafted slots only; no filler tokens are added',
    )
    p.set_defaults(fill_pod_with_tokens=None)
    p.add_argument('--download-images', action='store_true', help='Fetch missing artwork for the chosen cube list')
    p.add_argument('--refresh-cards', action='store_true', help='Refresh metadata from DoK (only this needs DOK_API_KEY)')
    p.add_argument('--stats', action='store_true', help='Generate CubeStats charts and reports')
    p.add_argument('--simulate', type=int, default=0, metavar='N', help='Run N headless all-bot drafts')
    p.add_argument('--prepare-only', action='store_true', help='Prepare/analyze without opening the draft window')
    p.add_argument('--ui', action='store_true', help='Open the CubeForge control center')
    return p


def _print_summary(result: dict) -> None:
    d = result['diagnostics']
    icon_count = sum(d['enh_assigned'].values())
    print(
        f"Prepared {result['pool_size']} draftable card copies for {result['players']} players "
        f"(mode={result['assignment_mode']}, oversized={d['gigantic_count']}, "
        f"linked={d['linked_count']}, standard bonus icons={icon_count}, "
        f"House Enhancements={d['house_enhancements_assigned']})."
    )
    print(
        f"Draft ruleset: {result.get('ruleset_display', DEFAULT_RULESET_NAME)} "
        f"({result.get('num_packs', 6)} packs × {result.get('pack_size', 10)} cards, "
        f"up to {result['max_players']} players, "
        f"token filler {'on' if result.get('fill_pod_with_tokens', True) else 'off'})."
    )
    print(f"Cube definition: {PRESETS.get(result['preset'], result['output'])}")
    if result.get('gigantic_support_pool'):
        if result.get('manual_gigantic_supports'):
            print('Gigantic supports: recipe-pinned choices are honored; unpinned copies use seeded fallbacks.')
        else:
            print(
                'Gigantic supports: one seeded random pick per physical Gigantic copy with replacement from '
                + ', '.join(display_text(title) for title in result['gigantic_support_pool']) + '.'
            )
    print(f"Generated cube table: {result['output']}")
    print(f"Generation log: {result['log']}")
    if result['image_report']:
        report = result['image_report']
        print(
            f"Images: downloaded {report['downloaded']}, skipped existing "
            f"{report['skipped_existing']}, failed {report['failed']}."
        )
    sim = result['simulation']
    if sim:
        print(
            f"Simulated {sim['num_drafts']} drafts × {sim['num_players']} bots: "
            f"{sim['legal_decks']}/{sim['total_seats']} legal 36-card decks "
            f"({sim['legal_deck_rate_pct']}%), avg tokens={sim['avg_tokens_per_deck']}, "
            f"avg enhancement pips={sim['avg_enh_pips_per_deck']}."
        )
    if result['report']:
        print(f"CubeStats report: {result['report']['markdown_report']}")
    if d['missing_titles']:
        print(f"Unresolved titles (see generation log): {', '.join(d['missing_titles'][:20])}", file=sys.stderr)


def _launch_draft(result: dict, args) -> None:
    env = os.environ.copy()
    env.update({
        'CUBEFORGE_CUBE_PATH': str(result['output']),
        'CUBEFORGE_CARDS_JSON': str(result['card_data']),
        'CUBEFORGE_CARDS_DIR': str(CARD_IMAGES_DIR),
        'CUBEFORGE_HOUSES_DIR': str(HOUSE_ICONS_DIR),
        'CUBEFORGE_ICONS_DIR': str(ENHANCEMENT_ICONS_DIR),
        'CUBEFORGE_LOG_DIR': str(LOG_DIR),
        'CUBEFORGE_NUM_PLAYERS': str(args.players),
        'CUBEFORGE_ENABLE_ENHANCEMENTS': '0' if args.no_enhancements else '1',
        'CUBEFORGE_PRESET': str(result['preset']),
        'CUBEFORGE_ASSIGNMENT_MODE': result['assignment_mode'],
        'CUBEFORGE_RULESET': str(result['ruleset']),
        'CUBEFORGE_PACK_SIZE': str(result['pack_size']),
        'CUBEFORGE_NUM_PACKS': str(result['num_packs']),
        'CUBEFORGE_FILL_POD_WITH_TOKENS': '1' if result['fill_pod_with_tokens'] else '0',
        'CUBEFORGE_MAX_PLAYERS': str(result['max_players']),
    })
    if args.seed is not None:
        env['CUBEFORGE_SEED'] = str(args.seed)
    else:
        env.pop('CUBEFORGE_SEED', None)
    subprocess.run([sys.executable, '-m', 'scripts.draft_ui'], cwd=PROJECT_ROOT, env=env, check=True)


def main(argv=None) -> int:
    load_local_env()
    actual_argv = list(sys.argv[1:] if argv is None else argv)
    if not actual_argv or actual_argv == ['--ui']:
        from .app import launch_app
        launch_app()
        return 0

    p = parser()
    args = p.parse_args(actual_argv)
    if args.ui:
        from .app import launch_app
        launch_app()
        return 0
    if args.preset is None:
        p.error('No cube preset recipes were found in data/cubes/. Add a recipe or choose --preset custom --card-list.')
    if args.preset == 'custom' and not args.card_list:
        p.error('--preset custom requires --card-list')
    if args.preset != 'custom' and args.card_list:
        p.error('--card-list can only be used with --preset custom')

    try:
        if args.refresh_cards:
            count = refresh_card_database(args.card_data)
            print(f'Refreshed {count} card records into {args.card_data}.')

        result = prepare_cube(
            preset=args.preset,
            players=args.players,
            seed=args.seed,
            no_enhancements=args.no_enhancements,
            assignment_mode=args.assignment_mode,
            house_enhancement_rate=args.house_enhancement_rate,
            manual_enhancements=args.manual_enhancements,
            card_list=args.card_list,
            card_data=args.card_data,
            linked_cards=args.linked_cards,
            download_images=args.download_images,
            stats=args.stats,
            simulate=args.simulate,
            manual_gigantic_supports=args.manual_gigantic_supports,
            ruleset=args.ruleset,
            pack_size=args.pack_size,
            num_packs=args.num_packs,
            fill_pod_with_tokens=args.fill_pod_with_tokens,
        )
    except (ValueError, OSError, requests.RequestException) as exc:
        p.error(str(exc))

    _print_summary(result)
    if not args.prepare_only and args.simulate == 0:
        _launch_draft(result, args)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
