"""Bundled card examples rendered with the same overlays used in the draft UI."""
from __future__ import annotations

import json
from pathlib import Path

from PIL import Image

from .draft_ui import overlay_enhancements_and_badges, render_card_placeholder
from .mechanics import DEFAULT_LINKED_CARDS, resolve_card_image_path
from .paths import CARD_DATA_PATH, CARD_IMAGES_DIR, ENHANCEMENT_ICONS_DIR

# Examples use real metadata sources; no synthetic bonus icons are attached to cards.
SAMPLE_CARD_SPECS = (
    {
        'house': 'Saurian',
        'title': 'Deusillus',
        'caption': 'Oversized · occupies two deck slots',
        'mechanics': {'IsGigantic': True},
    },
    {
        'house': 'Sanctum',
        'title': 'Horseman of Pestilence',
        'caption': 'Linked · drafts with its companions',
        'mechanics': {'LinkedCards': DEFAULT_LINKED_CARDS['Horseman of Pestilence']},
    },
    {
        'house': 'Dis',
        'title': 'Maleficorn',
        'caption': 'Enhancement source',
        'mechanics': {},
    },
    {
        'house': 'Untamed',
        'title': 'Wild Bounty',
        'caption': 'Enhancement source',
        'mechanics': {},
    },
)

SOURCE_ICON_FIELDS = (
    ('extraCardInfo.enhancementAmber', 'aember'),
    ('extraCardInfo.enhancementCapture', 'Capture'),
    ('extraCardInfo.enhancementDraw', 'Draw'),
    ('extraCardInfo.enhancementDamage', 'Damage'),
    ('extraCardInfo.enhancementDiscard', 'Discard'),
    ('extraCardInfo.enhancementPower', 'Power Counter'),
)


def _caption_for(spec: dict, record: dict) -> str:
    caption = spec['caption']
    if caption != 'Enhancement source':
        return caption
    grants = [
        f'{label} ×{int(record.get(field, 0) or 0)}'
        for field, label in SOURCE_ICON_FIELDS
        if int(record.get(field, 0) or 0) > 0
    ]
    return 'Bonus-icon source · ' + (', '.join(grants) if grants else 'none listed')


def build_sample_previews(
    card_size: tuple[int, int] = (165, 231),
    cards_json: str | Path = CARD_DATA_PATH,
    cards_dir: str | Path = CARD_IMAGES_DIR,
    icons_dir: str | Path = ENHANCEMENT_ICONS_DIR,
) -> list[tuple[str, Image.Image]]:
    """Return real card examples as ``(caption, image)`` pairs for the UI gallery."""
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
        record = by_title.get(title, {})
        card_data = {
            'House': house,
            'CardTitle': title,
            'Amber': int(record.get('amber') or 0),
            **spec['mechanics'],
        }
        image_path = resolve_card_image_path(cards_dir, house, title)
        try:
            if image_path is None:
                raise FileNotFoundError(title)
            base = Image.open(image_path).convert('RGBA').resize(card_size)
        except Exception:
            base = render_card_placeholder(
                house,
                title,
                profile={
                    'cardType': record.get('cardType', 'Card'),
                    'amber': card_data['Amber'],
                    'power': record.get('power', 0),
                    'cardText': record.get('cardText', ''),
                },
                size=card_size,
            )
        rendered = overlay_enhancements_and_badges(
            base,
            card_data,
            icon_size=max(8, round(card_size[0] * 0.09)),
            icons_dir=icons_dir,
        )
        previews.append((_caption_for(spec, record), rendered))
    return previews
