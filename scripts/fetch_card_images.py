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

from .cube_definition import read_cube_titles
from .mechanics import (
    card_image_url_for_house,
    display_text,
    is_house_scoped_image_url,
    normalized_title,
    resolve_card_image_path,
    sanitize_filename,
)
from .paths import CARD_DATA_PATH, CARD_IMAGES_DIR, CUBE_LISTS


def _record_houses(row: dict) -> list[str]:
    """Return a record's distinct house labels without treating a string as an array."""
    raw = row.get('houses') or row.get('house') or []
    if isinstance(raw, str):
        raw = [raw]
    if not isinstance(raw, (list, tuple)):
        return []
    return list(dict.fromkeys(str(house).strip() for house in raw if str(house).strip()))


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
                missing.append(display_text(requested))
                continue
            else:
                missing.append(display_text(requested) + ' (ambiguous title)')
                continue
        houses = _record_houses(row)
        house = houses[0] if houses else ''
        selected[(str(house), str(row.get('cardTitle')))] = row
    return list(selected.values()), missing


def fetch_card_images(
    cards_json: str | Path = CARD_DATA_PATH,
    output_dir: str | Path = CARD_IMAGES_DIR,
    titles: list[str] | None = None,
    request_timeout: int = 30,
    progress: Callable[[int, int, str], None] | None = None,
) -> dict:
    """Download missing house-appropriate art and return image counts.

    A title list limits work to a cube definition. If ``titles`` is ``None``, all
    unique card records in cards.json are considered. For house-scoped Keyteki URLs,
    each metadata house is a distinct image task: a valid file for one house must not
    suppress another house's potentially different printed face. Shared URLs without
    a house directory are downloaded once under their first metadata house.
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
    # versions of a title in the future. Keep the full house list in the key because
    # it determines the per-house image tasks below.
    unique: dict[tuple[tuple[str, ...], str], dict] = {}
    for row in records:
        title = str(row.get('cardTitle') or '').strip()
        houses = _record_houses(row)
        if title and houses:
            unique.setdefault((tuple(houses), title), row)

    work: list[tuple[dict, str]] = []
    for row in unique.values():
        houses = _record_houses(row)
        base_url = str(row.get('cardTitleUrl') or '').strip()
        image_houses = houses if is_house_scoped_image_url(base_url) else houses[:1]
        work.extend((row, house) for house in image_houses)

    fetched = skipped = failed = 0
    failures: list[dict] = []
    total = len(work)
    target_root.mkdir(parents=True, exist_ok=True)

    for index, (row, house) in enumerate(work, start=1):
        title = str(row.get('cardTitle') or '').strip()
        base_url = str(row.get('cardTitleUrl') or '').strip()
        image_url = card_image_url_for_house(base_url, house)
        if not title or not house or not image_url.startswith(('https://', 'http://')):
            failed += 1
            failures.append({
                'title': display_text(title),
                'house': house,
                'reason': 'Missing title, house, or usable cardTitleUrl',
            })
            if progress:
                progress(index, total, display_text(title))
            continue

        # Check only this house's destination. Falling back to another eligible
        # house here is exactly how an existing Rebels face used to hide a missing
        # Mars-specific Shark Bait download.
        existing = resolve_card_image_path(
            target_root,
            house,
            title,
            allow_candidate_houses=False,
        )
        if existing is not None and existing.stat().st_size > 0:
            try:
                with Image.open(existing) as image:
                    image.verify()
                skipped += 1
                if progress:
                    progress(index, total, display_text(title))
                continue
            except Exception:
                # An invalid/partial file is repaired from the source URL below.
                pass

        destination = target_root / house / f'{sanitize_filename(title)}.png'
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
            failures.append({'title': display_text(title), 'house': house, 'reason': str(exc)})
        finally:
            if progress:
                progress(index, total, display_text(title))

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
    group.add_argument('--all', action='store_true', help='Check every card and house-specific image in cards.json')
    group.add_argument('--list', type=Path, help='Check titles from one cube definition text file')
    group.add_argument('--preset', choices=list(CUBE_LISTS))
    args = parser.parse_args(argv)

    title_list = read_cube_titles(args.list, args.cards_json) if args.list else None
    if args.preset:
        title_list = read_cube_titles(CUBE_LISTS[args.preset], args.cards_json)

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
