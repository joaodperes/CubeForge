"""Fetch missing KeyForge card images from bundled cards.json metadata.

Existing valid images are left alone. This can fetch only the cards in a cube list
or every unique card in the metadata database.
"""
from __future__ import annotations

import argparse
from collections import Counter
from io import BytesIO
import json
from pathlib import Path
from typing import Callable

from PIL import Image
import requests

from .mechanics import normalized_title, resolve_card_image_path, sanitize_filename
from .paths import CARD_DATA_PATH, CARD_IMAGES_DIR, CUBE_DEFINITIONS_DIR


def _read_list_titles(path: str | Path) -> list[str]:
    return [
        line.strip()
        for line in Path(path).read_text(encoding='utf-8').splitlines()
        if line.strip() and not line.lstrip().startswith('#')
    ]


def _choose_records(records: list[dict], titles: list[str] | None) -> tuple[list[dict], list[str]]:
    if titles is None:
        return records, []

    by_exact = {row.get('cardTitle'): row for row in records if row.get('cardTitle')}
    normalized: dict[str, list[dict]] = {}
    for row in records:
        title = row.get('cardTitle')
        if title:
            normalized.setdefault(normalized_title(title), []).append(row)

    selected: dict[tuple[str, str], dict] = {}
    missing: list[str] = []
    for requested in titles:
        row = by_exact.get(requested)
        if row is None:
            matches = normalized.get(normalized_title(requested), [])
            if len(matches) == 1:
                row = matches[0]
            elif not matches:
                missing.append(requested)
                continue
            else:
                missing.append(requested + ' (ambiguous title)')
                continue
        house = (row.get('houses') or [row.get('house') or ''])[0]
        selected[(str(house), str(row.get('cardTitle')))] = row
    return list(selected.values()), missing


def fetch_card_images(
    cards_json: str | Path = CARD_DATA_PATH,
    output_dir: str | Path = CARD_IMAGES_DIR,
    titles: list[str] | None = None,
    request_timeout: int = 30,
    progress: Callable[[int, int, str], None] | None = None,
) -> dict:
    """Download missing card art and return fetched/skipped/failed counts.

    A title list limits work to a cube definition. If ``titles`` is ``None``, all
    unique card records in cards.json are considered. The data's first house is used
    as the image subfolder, matching cube generation and asset resolution.
    """
    cards_path = Path(cards_json)
    target_root = Path(output_dir)
    if not cards_path.is_file():
        raise FileNotFoundError(f'Card metadata not found: {cards_path}')

    records = json.loads(cards_path.read_text(encoding='utf-8'))
    if not isinstance(records, list):
        raise ValueError(f'Expected a JSON array in {cards_path}')
    if titles is not None:
        records, missing_titles = _choose_records(records, titles)
    else:
        missing_titles = []

    # Stable de-duplication also protects against metadata feeds containing multiple
    # versions of a title in the future.
    unique: dict[tuple[str, str], dict] = {}
    for row in records:
        title = str(row.get('cardTitle') or '').strip()
        houses = row.get('houses') or row.get('house') or []
        house = houses[0] if isinstance(houses, list) and houses else houses if isinstance(houses, str) else ''
        if title and house:
            unique.setdefault((str(house), title), row)
    work = list(unique.values())

    fetched = skipped = failed = 0
    failures: list[dict] = []
    total = len(work)
    target_root.mkdir(parents=True, exist_ok=True)

    for index, row in enumerate(work, start=1):
        title = str(row.get('cardTitle') or '').strip()
        houses = row.get('houses') or row.get('house') or []
        house = houses[0] if isinstance(houses, list) and houses else houses if isinstance(houses, str) else ''
        image_url = str(row.get('cardTitleUrl') or '').strip()
        if not title or not house or not image_url.startswith(('https://', 'http://')):
            failed += 1
            failures.append({'title': title, 'reason': 'Missing title, house, or usable cardTitleUrl'})
            if progress:
                progress(index, total, title)
            continue

        existing = resolve_card_image_path(target_root, str(house), title)
        if existing is not None and existing.stat().st_size > 0:
            try:
                with Image.open(existing) as image:
                    image.verify()
                skipped += 1
                if progress:
                    progress(index, total, title)
                continue
            except Exception:
                # An invalid/partial file is repaired from the source URL below.
                pass

        destination = target_root / str(house) / f'{sanitize_filename(title)}.png'
        try:
            response = requests.get(image_url, timeout=request_timeout)
            response.raise_for_status()
            with Image.open(BytesIO(response.content)) as source:
                image = source.convert('RGBA')
                destination.parent.mkdir(parents=True, exist_ok=True)
                temporary = destination.with_suffix('.png.part')
                try:
                    image.save(temporary, format='PNG', optimize=True)
                    temporary.replace(destination)
                finally:
                    temporary.unlink(missing_ok=True)
            fetched += 1
        except Exception as exc:
            failed += 1
            failures.append({'title': title, 'reason': str(exc)})
        finally:
            if progress:
                progress(index, total, title)

    return {
        'considered': total,
        'downloaded': fetched,
        'skipped_existing': skipped,
        'failed': failed,
        'missing_titles': missing_titles,
        'failures': failures,
        'output_dir': str(target_root),
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description='Download missing card images using cards.json URLs.')
    parser.add_argument('--cards-json', type=Path, default=CARD_DATA_PATH)
    parser.add_argument('--output-dir', type=Path, default=CARD_IMAGES_DIR)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--all', action='store_true', help='Check every unique house/card title in cards.json')
    group.add_argument('--list', type=Path, help='Check titles from one cube definition text file')
    group.add_argument('--preset', choices=['full', 'expanded', 'enhancement-test'])
    args = parser.parse_args(argv)

    title_list = _read_list_titles(args.list) if args.list else None
    if args.preset:
        preset_paths = {
            'full': CUBE_DEFINITIONS_DIR / 'classic-7-house.txt',
            'expanded': CUBE_DEFINITIONS_DIR / 'expanded-10-house.txt',
            'enhancement-test': CUBE_DEFINITIONS_DIR / 'enhancement-test.txt',
        }
        title_list = _read_list_titles(preset_paths[args.preset])

    report = fetch_card_images(args.cards_json, args.output_dir, titles=title_list)
    print(
        f"Checked {report['considered']} card images: downloaded {report['downloaded']}, "
        f"already present {report['skipped_existing']}, failed {report['failed']}."
    )
    if report['missing_titles']:
        print('Titles not resolved in cards.json: ' + ', '.join(report['missing_titles'][:30]))
    if report['failures']:
        print('Image failures (first 20):')
        for item in report['failures'][:20]:
            print(f" - {item['title']}: {item['reason']}")
    return 0 if not report['failed'] and not report['missing_titles'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
