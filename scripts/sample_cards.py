"""Bundled card examples rendered with the same overlays used in the draft UI."""
from __future__ import annotations

import json
from pathlib import Path

from PIL import Image

from .draft_ui import overlay_enhancements_and_badges, render_card_placeholder
from .mechanics import DEFAULT_LINKED_CARDS, resolve_card_image_path
from .paths import CARD_DATA_PATH, CARD_IMAGES_DIR, ENHANCEMENT_ICONS_DIR, HOUSE_ICONS_DIR

# Keep a concrete example for every key mechanic, plus separate Power Counter and
# House Enhancement examples so their distinct icon artwork is easy to inspect.
SAMPLE_CARD_SPECS = (
    {
        'house': 'Saurian',
        'title': 'Deusillus',
        'caption': 'Gigantic · occupies two deck slots',
        'mechanics': {'IsGigantic': True},
    },
    {
        'house': 'Sanctum',
        'title': 'Horseman of Pestilence',
        'caption': 'Linked · drafts with its companions',
        'mechanics': {'LinkedCards': DEFAULT_LINKED_CARDS['Horseman of Pestilence']},
    },
    {
        'house': 'Skyborn',
        'title': 'Remmi Hound',
        'caption': 'Æmber lightning · Power Counter',
        'mechanics': {'Enh.Power': 1, 'Enh.Amber': 1},
    },
    {
        'house': 'Ekwidon',
        'title': 'Chromatic Guardian',
        'caption': 'Skyborn House Enhancement',
        'mechanics': {'Enh.House': 'Skyborn'},
    },
)


def build_sample_previews(
    card_size: tuple[int, int] = (165, 231),
    cards_json: str | Path = CARD_DATA_PATH,
    cards_dir: str | Path = CARD_IMAGES_DIR,
    icons_dir: str | Path = ENHANCEMENT_ICONS_DIR,
    houses_dir: str | Path = HOUSE_ICONS_DIR,
) -> list[tuple[str, Image.Image]]:
    """Return example card images as ``(caption, image)`` pairs for the UI gallery.

    The image fetch utility can fill in any missing art later. For offline use, a
    house-themed placeholder keeps each example visible; enhanced Æmber keeps the
    bundled amber silhouette with its electric treatment, and no text is painted over pips.
    """
    metadata_path = Path(cards_json)
    records = json.loads(metadata_path.read_text(encoding='utf-8')) if metadata_path.is_file() else []
    by_title = {
        row.get('cardTitle'): row
        for row in records
        if isinstance(row, dict) and row.get('cardTitle')
    }

    previews: list[tuple[str, Image.Image]] = []
    for spec in SAMPLE_CARD_SPECS:
        house = spec['house']
        title = spec['title']
        card_data = {
            'House': house,
            'CardTitle': title,
            'Amber': int(by_title.get(title, {}).get('amber') or 0),
            **spec['mechanics'],
        }
        record = by_title.get(title, {})
        image_path = resolve_card_image_path(cards_dir, house, title)
        try:
            if image_path is None:
                raise FileNotFoundError(title)
            base = Image.open(image_path).convert('RGBA').resize(card_size)
        except Exception:
            base = render_card_placeholder(
                house,
                title,
                profile={'cardType': record.get('cardType', 'Card'), 'amber': card_data['Amber']},
                size=card_size,
            )
        rendered = overlay_enhancements_and_badges(
            base,
            card_data,
            icon_size=max(8, round(card_size[0] * 0.09)),
            icons_dir=icons_dir,
            houses_dir=houses_dir,
        )
        previews.append((spec['caption'], rendered))
    return previews
