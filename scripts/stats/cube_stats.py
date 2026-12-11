"""CubeForge CubeStats: cube composition, enhancement, and draft balance reports.

Modernized from the CubeStats branch to work headlessly from any directory,
accepting either a generated cube.md (+ cards.json) or a CubeStats CSV file,
and optionally rendering automated draft simulation balance reports.
"""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import sys

from ..paths import CARD_DATA_PATH, DEFAULT_CUBE_OUTPUT, GENERATED_REPORTS_DIR, PROJECT_ROOT

ROOT = PROJECT_ROOT

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns

from ..draft_simulator import load_card_stats_from_json, load_cube_md
from ..mechanics import ENHANCEMENT_KEYS, HOUSE_ENHANCEMENT_KEY, is_gigantic_card

NUMERIC_COLS = [
    'AmberControl',
    'ExpectedAmber',
    'ArtifactControl',
    'CreatureControl',
    'Efficiency',
    'Recursion',
]

PLOT_INFO = [
    ('UniqueCards', 'Number of Unique Cards per House'),
    ('AvgAmberControl', 'Average Amber Control per House'),
    ('AvgExpectedAmber', 'Average Expected Amber per House'),
    ('AvgArtifactControl', 'Average Artifact Control per House'),
    ('AvgCreatureControl', 'Average Creature Control per House'),
    ('AvgEfficiency', 'Average Efficiency per House'),
    ('AvgRecursion', 'Average Recursion per House'),
]


def _coerce_numeric_series(series: pd.Series) -> pd.Series:
    if pd.api.types.is_numeric_dtype(series):
        return series.astype(float)
    return pd.to_numeric(series.astype(str).str.replace(',', '.', regex=False), errors='coerce').fillna(0.0)


def load_dataframe_from_csv(csv_path: str | Path) -> pd.DataFrame:
    df = pd.read_csv(csv_path, sep=';', quotechar='"', encoding='utf-8')
    for col in NUMERIC_COLS:
        if col in df.columns:
            df[col] = _coerce_numeric_series(df[col])
        else:
            df[col] = 0.0
    if 'IsToken' in df.columns:
        df = df[df['IsToken'].fillna('').astype(str).str.lower() != 'yes'].copy()
    for col in (*ENHANCEMENT_KEYS, 'Amber'):
        df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0).astype(int) if col in df.columns else 0
    if HOUSE_ENHANCEMENT_KEY in df.columns:
        df['HasHouseEnh'] = df[HOUSE_ENHANCEMENT_KEY].fillna('').astype(str).str.strip().ne('')
    else:
        df['HasHouseEnh'] = False
    if 'IsGigantic' not in df.columns:
        df['IsGigantic'] = False
    else:
        df['IsGigantic'] = df['IsGigantic'].fillna('').astype(str).str.lower().isin(['yes', 'true', '1'])
    if 'CardType' not in df.columns:
        df['CardType'] = 'Unknown'
    if 'LinkedCount' not in df.columns:
        df['LinkedCount'] = 0
    return df


def load_dataframe_from_cube(
    cube_md: str | Path,
    cards_json: str | Path = CARD_DATA_PATH,
) -> pd.DataFrame:
    cards = load_cube_md(cube_md)
    stats, _ = load_card_stats_from_json(cards_json)
    rows = []
    for card in cards:
        if card.get('IsToken'):
            continue
        title = card.get('CardTitle', '')
        prof = stats.get(title, {})
        rows.append({
            'House': card.get('House', 'Unknown'),
            'CardTitle': title,
            'CopyId': card.get('CopyId', ''),
            'CardType': prof.get('cardType') or 'Unknown',
            'Amber': int(card.get('Amber', prof.get('amber', 0)) or 0),
            'AmberControl': float(prof.get('amberControl', card.get('AmberControl', 0.0))),
            'ExpectedAmber': float(prof.get('expectedAmber', card.get('ExpectedAmber', 0.0))),
            'ArtifactControl': float(prof.get('artifactControl', card.get('ArtifactControl', 0.0))),
            'CreatureControl': float(prof.get('creatureControl', card.get('CreatureControl', 0.0))),
            'Efficiency': float(prof.get('efficiency', card.get('Efficiency', 0.0))),
            'Recursion': float(prof.get('recursion', card.get('Recursion', 0.0))),
            'Enh.Amber': int(card.get('Enh.Amber', 0) or 0),
            'Enh.Capture': int(card.get('Enh.Capture', 0) or 0),
            'Enh.Draw': int(card.get('Enh.Draw', 0) or 0),
            'Enh.Damage': int(card.get('Enh.Damage', 0) or 0),
            'Enh.Discard': int(card.get('Enh.Discard', 0) or 0),
            'Enh.Power': int(card.get('Enh.Power', 0) or 0),
            HOUSE_ENHANCEMENT_KEY: str(card.get(HOUSE_ENHANCEMENT_KEY, '') or ''),
            'HasHouseEnh': bool(str(card.get(HOUSE_ENHANCEMENT_KEY, '') or '').strip()),
            'IsGigantic': is_gigantic_card(card),
            'LinkedCount': len(card.get('LinkedCards') or []),
            'Rarity': card.get('Rarity', ''),
        })
    return pd.DataFrame(rows)


def generate_cube_stats_report(
    out_dir: str | Path,
    cube_md: str | Path | None = None,
    csv_path: str | Path | None = None,
    cards_json: str | Path = CARD_DATA_PATH,
    simulation_results: dict | None = None,
) -> dict:
    """Generate PNG charts plus balance_report.json and balance_report.md."""
    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    if cube_md is not None:
        df = load_dataframe_from_cube(cube_md, cards_json=cards_json)
        source_label = str(cube_md)
    elif csv_path is not None:
        df = load_dataframe_from_csv(csv_path)
        source_label = str(csv_path)
    else:
        raise ValueError('Provide either cube_md or csv_path to generate_cube_stats_report.')

    if df.empty:
        raise ValueError('Cube contains no non-token cards to analyze.')

    df = df.copy()
    if 'HasHouseEnh' not in df.columns:
        df['HasHouseEnh'] = False
    df['TotalEnhPips'] = df[list(ENHANCEMENT_KEYS)].sum(axis=1) + df['HasHouseEnh'].astype(int)

    grouped = (
        df.groupby('House', as_index=False)
        .agg(
            TotalCopies=('CardTitle', 'count'),
            UniqueCards=('CardTitle', 'nunique'),
            AvgAmberControl=('AmberControl', 'mean'),
            AvgExpectedAmber=('ExpectedAmber', 'mean'),
            AvgArtifactControl=('ArtifactControl', 'mean'),
            AvgCreatureControl=('CreatureControl', 'mean'),
            AvgEfficiency=('Efficiency', 'mean'),
            AvgRecursion=('Recursion', 'mean'),
            EnhPips=('TotalEnhPips', 'sum'),
            HouseEnhancements=('HasHouseEnh', 'sum'),
            Gigantics=('IsGigantic', 'sum'),
            LinkedTriggers=('LinkedCount', lambda s: int((s > 0).sum())),
        )
        .sort_values('House')
        .reset_index(drop=True)
    )

    sns.set_theme(style='whitegrid')
    generated_files: list[str] = []

    # 1) Original 7 house-level CubeStats bar charts
    for column, title in PLOT_INFO:
        fig, ax = plt.subplots(figsize=(10, 6))
        sns.barplot(data=grouped, x='House', y=column, hue='House', palette='viridis', legend=False, ax=ax)
        ax.set_title(title)
        ax.set_xlabel('House')
        ax.set_ylabel('')
        ax.tick_params(axis='x', rotation=40)
        fig.tight_layout()
        target = out_path / f'{column}.png'
        fig.savefig(target, dpi=120)
        plt.close(fig)
        generated_files.append(str(target))

    # 2) Enhancement distribution chart (stacked by type + pip histogram)
    enh_by_house = df.groupby('House')[list(ENHANCEMENT_KEYS) + ['HasHouseEnh']].sum()
    enh_by_house = enh_by_house.rename(columns={'HasHouseEnh': HOUSE_ENHANCEMENT_KEY})
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5.5))
    if int(enh_by_house.values.sum()) > 0:
        enh_by_house.plot(kind='bar', stacked=True, ax=ax1, colormap='Set2')
        ax1.set_title('Enhancements Assigned by House')
        ax1.set_xlabel('House')
        ax1.set_ylabel('Total Enhancement Pips')
        ax1.tick_params(axis='x', rotation=40)
    else:
        ax1.text(0.5, 0.5, 'No enhancements assigned in this cube', ha='center', va='center')
        ax1.set_title('Enhancements Assigned by House')
        ax1.axis('off')

    pip_counts = df['TotalEnhPips'].value_counts().sort_index()
    ax2.bar([str(k) for k in pip_counts.index], pip_counts.values, color='#4C72B0')
    ax2.set_title('Enhancement Pips per Card Copy')
    ax2.set_xlabel('Enhancement Pips on Copy')
    ax2.set_ylabel('Card Copies')
    fig.tight_layout()
    enh_chart = out_path / 'EnhancementDistribution.png'
    fig.savefig(enh_chart, dpi=120)
    plt.close(fig)
    generated_files.append(str(enh_chart))

    # 3) Card type mix & aember curve
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5.5))
    type_counts = df['CardType'].value_counts()
    ax1.bar(type_counts.index.astype(str), type_counts.values, color='#55A868')
    ax1.set_title('Card Types in Cube')
    ax1.set_xlabel('Card Type')
    ax1.set_ylabel('Copies')
    ax1.tick_params(axis='x', rotation=30)

    total_amber = df['Amber'] + df['Enh.Amber']
    amber_dist = total_amber.value_counts().sort_index()
    ax2.bar([str(k) for k in amber_dist.index], amber_dist.values, color='#E1A12C')
    ax2.set_title('Total aember Pips per Copy (Printed + Enhanced)')
    ax2.set_xlabel('aember Pips')
    ax2.set_ylabel('Copies')
    fig.tight_layout()
    curve_chart = out_path / 'CardTypeAndAmberCurve.png'
    fig.savefig(curve_chart, dpi=120)
    plt.close(fig)
    generated_files.append(str(curve_chart))

    # 4) Optional Draft Simulation Balance Chart
    if simulation_results:
        hs = simulation_results.get('house_summary', {})
        if hs:
            houses = list(hs.keys())
            pool_pct = [hs[h]['pool_share_pct'] for h in houses]
            deck_pct = [hs[h]['deck_inclusion_pct'] for h in houses]
            fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5.5))
            x = range(len(houses))
            width = 0.38
            ax1.bar([i - width / 2 for i in x], pool_pct, width=width, label='Cube Pool Share (%)', color='#4C72B0')
            ax1.bar([i + width / 2 for i in x], deck_pct, width=width, label='Deck Inclusion Rate (%)', color='#DD8452')
            ax1.set_xticks(list(x))
            ax1.set_xticklabels(houses, rotation=40, ha='right')
            ax1.set_ylabel('Percentage (%)')
            ax1.set_title('House Representation: Pool Share vs Bot Decks')
            ax1.legend()

            avg_aerc = simulation_results.get('avg_deck_aerc', {})
            targets = simulation_results.get('target_stats', {})
            metrics = list(targets.keys())
            ax2.bar(
                [i - width / 2 for i in range(len(metrics))],
                [targets[m] for m in metrics],
                width=width,
                label='Bot Target',
                color='#8172B3',
            )
            ax2.bar(
                [i + width / 2 for i in range(len(metrics))],
                [avg_aerc.get(m, 0.0) for m in metrics],
                width=width,
                label='Avg Drafted Deck',
                color='#55A868',
            )
            ax2.set_xticks(list(range(len(metrics))))
            ax2.set_xticklabels(metrics, rotation=25, ha='right')
            ax2.set_ylabel('AERC Score')
            ax2.set_title('Average 36-Card Deck AERC vs Target Goals')
            ax2.legend()

            fig.tight_layout()
            sim_chart = out_path / 'DraftSimulationReport.png'
            fig.savefig(sim_chart, dpi=120)
            plt.close(fig)
            generated_files.append(str(sim_chart))

    # Build structured summary JSON + Markdown
    enh_totals = {col: int(df[col].sum()) for col in ENHANCEMENT_KEYS}
    enh_totals[HOUSE_ENHANCEMENT_KEY] = int(df['HasHouseEnh'].sum())

    # Balance spread across houses (lower std dev = more balanced houses)
    house_copy_std = round(float(grouped['TotalCopies'].std(ddof=0)), 2) if len(grouped) > 1 else 0.0
    aerc_house_spread = {
        col: round(float(grouped[f'Avg{col}'].std(ddof=0)), 3) if len(grouped) > 1 else 0.0
        for col in NUMERIC_COLS
    }

    report = {
        'source': source_label,
        'total_draftable_copies': int(len(df)),
        'unique_cards': int(df['CardTitle'].nunique()),
        'num_houses': int(grouped['House'].nunique()),
        'max_players': int(len(df) // 60),
        'gigantic_copies': int(df['IsGigantic'].sum()),
        'linked_trigger_copies': int((df['LinkedCount'] > 0).sum()),
        'enhancements_total': enh_totals,
        'house_copy_stddev': house_copy_std,
        'aerc_house_stddev': aerc_house_spread,
        'per_house': grouped.round(3).to_dict(orient='records'),
        'simulation': simulation_results,
        'charts': generated_files,
    }

    json_path = out_path / 'balance_report.json'
    json_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf-8')

    md_lines = [
        '# CubeForge Balance Report',
        '',
        f'- **Source**: `{source_label}`',
        f"- **Draftable copies**: {report['total_draftable_copies']} ({report['unique_cards']} unique titles, supports up to **{report['max_players']} players**)",
        f"- **Houses**: {report['num_houses']} (copy-count stddev: {house_copy_std})",
        f"- **Gigantics**: {report['gigantic_copies']} | **Linked Triggers**: {report['linked_trigger_copies']}",
        f"- **Enhancements**: " + ', '.join(f'{k}={v}' for k, v in enh_totals.items()),
        '',
        '## Per-House Summary',
        '',
        '| House | Copies | Unique | Avg AmberCtrl | Avg ExpAmber | Avg ArtCtrl | Avg CrtrCtrl | Avg Eff | Avg Rec | Enh Pips | House Enh | Gigantics |',
        '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |',
    ]
    for row in report['per_house']:
        md_lines.append(
            f"| {row['House']} | {row['TotalCopies']} | {row['UniqueCards']} "
            f"| {row['AvgAmberControl']:.2f} | {row['AvgExpectedAmber']:.2f} "
            f"| {row['AvgArtifactControl']:.2f} | {row['AvgCreatureControl']:.2f} "
            f"| {row['AvgEfficiency']:.2f} | {row['AvgRecursion']:.2f} "
            f"| {row['EnhPips']} | {row['HouseEnhancements']} | {row['Gigantics']} |"
        )

    if simulation_results:
        md_lines.extend([
            '',
            '## Automated Bot Draft Simulation',
            '',
            f"- **Drafts simulated**: {simulation_results['num_drafts']} × {simulation_results['num_players']} bots ({simulation_results['total_seats']} seats)",
            f"- **Legal 36-card decks built**: {simulation_results['legal_decks']}/{simulation_results['total_seats']} ({simulation_results['legal_deck_rate_pct']}%)",
            f"- **Average filler tokens per deck**: {simulation_results['avg_tokens_per_deck']}",
            f"- **Average enhancement pips per deck**: {simulation_results['avg_enh_pips_per_deck']}",
            f"- **Average deck AERC**: " + ', '.join(
                f"{k}={v}" for k, v in simulation_results['avg_deck_aerc'].items()
            ),
            '',
            '| House | Pool Share % | Bot Deck Inclusion % | Total Picks |',
            '| --- | ---: | ---: | ---: |',
        ])
        for house, info in simulation_results['house_summary'].items():
            md_lines.append(
                f"| {house} | {info['pool_share_pct']}% | {info['deck_inclusion_pct']}% | {info['total_picks']} |"
            )

    md_path = out_path / 'balance_report.md'
    md_path.write_text('\n'.join(md_lines) + '\n', encoding='utf-8')

    report['json_report'] = str(json_path)
    report['markdown_report'] = str(md_path)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description='Generate CubeStats charts and balance reports.')
    parser.add_argument('--cube', type=Path, help='Path to generated cube.md')
    parser.add_argument('--csv', type=Path, help='Path to CubeStats CSV (semicolon-separated)')
    parser.add_argument('--cards-json', type=Path, default=CARD_DATA_PATH)
    parser.add_argument('--out-dir', type=Path, default=GENERATED_REPORTS_DIR)
    args = parser.parse_args(argv)

    if not args.cube and not args.csv:
        if DEFAULT_CUBE_OUTPUT.is_file():
            args.cube = DEFAULT_CUBE_OUTPUT
        else:
            parser.error(
                f'No generated cube found at {DEFAULT_CUBE_OUTPUT}. '
                'Run `python cubeforge.py --prepare-only` first or pass --cube/--csv.'
            )

    report = generate_cube_stats_report(
        out_dir=args.out_dir,
        cube_md=args.cube,
        csv_path=args.csv,
        cards_json=args.cards_json,
    )
    print(f"Generated {len(report['charts'])} charts and balance report in {args.out_dir}")
    print(f"Markdown report: {report['markdown_report']}")


if __name__ == '__main__':
    main()
