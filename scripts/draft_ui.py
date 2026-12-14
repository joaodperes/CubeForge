"""Graphical KeyForge CubeForge draft interface and 36-card deckbuilder."""
from __future__ import annotations

import json
import os
from pathlib import Path
import random
import subprocess
import sys
import textwrap
import tkinter as tk
from tkinter import messagebox
from uuid import uuid4

from PIL import Image, ImageDraw, ImageFont, ImageTk

from .deckbuilding import (
    auto_build_best_deck,
    build_deck,
    count_house_slots,
    export_card as serialize_card,
)
from .draft_simulator import (
    CARDS_JSON_PATH,
    CUBE_MD_PATH,
    DEFAULT_NUM_PLAYERS,
    NUM_ROUNDS,
    PACK_SIZE,
    _remove_card_instance,
    bot_pick,
    build_card_pool,
    get_bot_logs,
    initialize_bot_logs,
    load_card_stats_from_json,
    load_cube_md,
)
from .mechanics import (
    HOUSE_COLORS,
    HOUSE_ENHANCEMENT_KEY,
    TOKEN_NAMES,
    card_deck_slots,
    display_text,
    house_display_name,
    is_gigantic_card,
    parse_linked_cards_field,
    requires_house_icon_overlay,
    resolve_card_image_path,
    resolve_house_icon_path,
)
from .paths import (
    CARD_IMAGES_DIR,
    ENHANCEMENT_ICONS_DIR,
    GENERATED_BOT_PICKS_DIR,
    GENERATED_DECKS_DIR,
    GENERATED_DRAFTS_DIR,
    HOUSE_ICONS_DIR,
    PROJECT_ROOT,
    ensure_runtime_dirs,
    load_local_env,
)

load_local_env()
CARD_IMAGE_PATH = Path(os.environ.get('CUBEFORGE_CARDS_DIR', str(CARD_IMAGES_DIR)))
ICONS_PATH = Path(os.environ.get('CUBEFORGE_ICONS_DIR', str(ENHANCEMENT_ICONS_DIR)))
HOUSES_PATH = Path(os.environ.get('CUBEFORGE_HOUSES_DIR', str(HOUSE_ICONS_DIR)))
ENH_ORDER = [
    ('Enh.Amber', 'amber.png'),
    ('Enh.Capture', 'capture.png'),
    ('Enh.Draw', 'draw.png'),
    ('Enh.Damage', 'damage.png'),
    ('Enh.Discard', 'discard.png'),
    ('Enh.Power', 'power.png'),
]


def calculate_window_size(screen_width: int, screen_height: int) -> tuple[int, int]:
    """Fit a draft window to the available display while keeping a usable minimum."""
    width = max(700, min(1400, int(screen_width) - 40))
    height = max(520, min(820, int(screen_height) - 80))
    return width, height


def _safe_int(val, default: int = 0) -> int:
    try:
        return int(val)
    except Exception:
        return default


def render_card_placeholder(
    house: str,
    title: str,
    profile: dict | None = None,
    size: tuple[int, int] = (165, 231),
) -> Image.Image:
    """Create a legible, house-themed placeholder card when local artwork is absent."""
    profile = profile or {}
    w, h = size
    accent = HOUSE_COLORS.get(house, (90, 96, 108))
    img = Image.new('RGBA', size, (34, 37, 46, 255))
    draw = ImageDraw.Draw(img)

    # Outer frame & top house banner
    draw.rectangle((0, 0, w - 1, h - 1), outline=(*accent, 255), width=3)
    banner_h = max(24, int(h * 0.16))
    draw.rectangle((3, 3, w - 4, banner_h), fill=(*accent, 255))
    font = ImageFont.load_default()
    draw.text((8, 6), house_display_name(house)[:18], fill=(255, 255, 255, 255), font=font)

    # Title area
    y = banner_h + 10
    wrap_width = max(12, w // 8)
    for line in textwrap.wrap(display_text(title), width=wrap_width)[:3]:
        draw.text((8, y), line, fill=(245, 245, 248, 255), font=font)
        y += 13

    # Type + Power/Amber footer
    ctype = display_text(profile.get('cardType') or '')
    if ctype:
        draw.text((8, y + 4), ctype, fill=(185, 200, 220, 255), font=font)
        y += 18

    text_snippet = display_text((profile.get('cardText') or '').replace('\r', ' ').replace('\n', ' ').strip())
    if text_snippet and h >= 160:
        for line in textwrap.wrap(text_snippet, width=wrap_width)[:5]:
            if y > h - 32:
                break
            draw.text((8, y), line, fill=(205, 210, 220, 255), font=font)
            y += 12

    amber = profile.get('amber', 0)
    power = profile.get('power', 0)
    footer = f'A:{amber}' + (f'  P:{power}' if power else '')
    draw.rectangle((3, h - 22, w - 4, h - 4), fill=(24, 26, 33, 255))
    draw.text((8, h - 18), footer, fill=(240, 205, 92, 255), font=font)
    return img


def _draw_bonus_connector(
    img: Image.Image,
    base_x: int,
    base_y: int,
    size: int,
    enhancement_count: int,
    icons_dir: str | Path,
) -> None:
    """Draw the count-specific Keyteki backing beneath the complete pip stack."""
    base_count = min(max(1, enhancement_count), 5)
    holder_path = Path(icons_dir) / f'base-{base_count}.png'
    try:
        with Image.open(holder_path) as source:
            holder = source.convert('RGBA')
    except Exception:
        return

    source_width, source_height = holder.size
    holder_width = max(1, int(round(size)))
    holder_height = max(1, int(round(size * source_height / source_width)))
    resampling = getattr(Image, 'Resampling', Image).LANCZOS
    holder = holder.resize((holder_width, holder_height), resample=resampling)
    img.alpha_composite(holder, dest=(base_x, base_y))


def render_house_enhancement_icon(
    house: str,
    size: int,
    houses_dir: str | Path = HOUSES_PATH,
) -> Image.Image:
    """Return a house logo pip, with a text-free geometric fallback if art is absent."""
    size = max(1, int(size))
    icon_path = resolve_house_icon_path(houses_dir, house)
    if icon_path is not None:
        try:
            with Image.open(icon_path) as source:
                icon = source.convert('RGBA')
            resampling = getattr(Image, 'Resampling', Image).LANCZOS
            return icon.resize((size, size), resample=resampling)
        except Exception:
            pass

    color = HOUSE_COLORS.get(house, (90, 96, 108))
    icon = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(icon)
    draw.ellipse((0, 0, size - 1, size - 1), fill=(*color, 250), outline=(255, 255, 255, 235), width=1)
    cx = cy = size / 2
    draw.polygon(
        [(cx, size * 0.18), (size * 0.82, cy), (cx, size * 0.82), (size * 0.18, cy)],
        fill=(245, 247, 251, 245),
    )
    draw.polygon(
        [(cx, size * 0.34), (size * 0.66, cy), (cx, size * 0.66), (size * 0.34, cy)],
        fill=(*color, 255),
    )
    return icon


def overlay_house_corner(
    card_img: Image.Image,
    house: str,
    icon_size: int | None = None,
    icons_dir: str | Path = HOUSE_ICONS_DIR,
    icon_cache: dict | None = None,
) -> Image.Image:
    """Draw a Keyteki-style house corner: colored triangle + corner house sigil.

    Mirrors keyteki's ``maverick-<house>`` corner piece: a house-colored
    triangle at the top-left (vertices at (5.3%, 3.3%), (30%, 3.3%),
    (6.7%, 20%) of the card) with the sigil centered at (15%, 10%) — used for
    faces without a printed house mark or faces borrowed from another house.
    Never a full-card border.
    """
    img = card_img.convert('RGBA').copy()
    width, height = img.size
    color = HOUSE_COLORS.get(house, (90, 96, 108))
    draw = ImageDraw.Draw(img)
    triangle = [
        (round(width * 0.0533), round(height * 0.0333)),
        (round(width * 0.30), round(height * 0.0333)),
        (round(width * 0.0667), round(height * 0.20)),
    ]
    draw.polygon(triangle, fill=(*color, 255))

    sigil = max(12, int(round(width * 0.147))) if icon_size is None else max(1, int(icon_size))
    center_x, center_y = width * 0.15, height * 0.10
    box = (
        round(center_x - sigil / 2),
        round(center_y - sigil / 2),
        round(center_x + sigil / 2),
        round(center_y + sigil / 2),
    )
    draw.ellipse(box, fill=(17, 21, 29, 238), outline=(255, 255, 255, 225), width=1)

    key = ('corner-sigil', house, sigil)
    if icon_cache is not None and key in icon_cache:
        icon = icon_cache[key]
    else:
        inner = max(1, int(round(sigil * 0.72)))
        icon = render_house_enhancement_icon(house, inner, icons_dir)
        if icon_cache is not None:
            icon_cache[key] = icon
    offset_x = round(center_x - icon.width / 2)
    offset_y = round(center_y - icon.height / 2)
    img.alpha_composite(icon, (offset_x, offset_y))
    return img


def overlay_enhancements_and_badges(
    card_img: Image.Image,
    card_data: dict,
    icon_size: int | None = None,
    icons_dir: str | Path = ICONS_PATH,
    icon_cache: dict | None = None,
) -> Image.Image:
    """Overlay Keyteki-style enhancement pips and oversized/linked badges on card art."""
    img = card_img.convert('RGBA').copy()
    card_width, card_height = img.size
    if icon_size is None:
        icon_size = max(1, int(round(card_width * 28 / 300)))
    else:
        icon_size = max(1, int(icon_size))

    printed_amber = max(0, _safe_int(card_data.get('Amber', card_data.get('amber', 0))))
    enh_counts = {k: _safe_int(card_data.get(k, 0)) for k, _ in ENH_ORDER}
    house_enhancement = str(card_data.get(HOUSE_ENHANCEMENT_KEY, '') or '').strip()

    # Keep Keyteki's base anchors, but render its 32px source pips at 28px per
    # 300px card: base (14, 59 + 30a), first pip (20, 69 + 30a), scaled pitch.
    base_x = int(round(card_width * 14 / 300))
    base_y = int(round(card_height * (59 + 30 * printed_amber) / 420))
    x_pos = base_x + int(round(icon_size * 7 / 32))
    y_start = int(round(card_height * (69 + 30 * printed_amber) / 420))
    pip_pitch = icon_size * 31 / 32

    resampling = getattr(Image, 'Resampling', Image).LANCZOS

    def get_icon(filename: str) -> Image.Image:
        key = ('icon', filename, icon_size)
        if icon_cache is not None and key in icon_cache:
            return icon_cache[key]
        path = Path(icons_dir) / filename
        try:
            with Image.open(path) as source:
                original = source.convert('RGBA')
            pip_height = max(1, int(round(icon_size * original.height / original.width)))
            loaded = original.resize((icon_size, pip_height), resample=resampling)
        except Exception:
            loaded = Image.new('RGBA', (icon_size, icon_size), (220, 180, 60, 255))
        if icon_cache is not None:
            icon_cache[key] = loaded
        return loaded

    def get_house_icon(house: str) -> Image.Image:
        key = ('house-icon', house, icon_size)
        if icon_cache is not None and key in icon_cache:
            return icon_cache[key]
        loaded = render_house_enhancement_icon(house, icon_size, HOUSES_PATH)
        if icon_cache is not None:
            icon_cache[key] = loaded
        return loaded

    enhancement_count = sum(max(0, count) for count in enh_counts.values()) + bool(house_enhancement)
    if enhancement_count and y_start + icon_size <= card_height - 4:
        _draw_bonus_connector(
            img, base_x, base_y, icon_size, enhancement_count, icons_dir
        )

    pip_index = 0
    if house_enhancement:
        house_pip = get_house_icon(house_enhancement)
        house_y = y_start + int(round(pip_index * pip_pitch))
        if house_y + house_pip.height <= card_height - 4:
            img.alpha_composite(house_pip, dest=(x_pos, house_y))
        pip_index += 1
    for enh_key, icon_file in ENH_ORDER:
        count = enh_counts.get(enh_key, 0)
        if count > 0:
            pip = get_icon(icon_file)
            for _ in range(count):
                pip_y = y_start + int(round(pip_index * pip_pitch))
                if pip_y + pip.height <= card_height - 4:
                    img.alpha_composite(pip, dest=(x_pos, pip_y))
                pip_index += 1

    # Corner badges for Gigantic & Linked packages (readable at both pack & thumbnail scale)
    badge_layer = Image.new('RGBA', img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(badge_layer)
    font = ImageFont.load_default()
    badge_y = 4
    if is_gigantic_card(card_data):
        text = '2x GIGANTIC' if card_width >= 120 else '2x'
        bw = len(text) * 6 + 8
        draw.rectangle((card_width - bw - 4, badge_y, card_width - 4, badge_y + 15), fill=(214, 158, 28, 235))
        draw.text((card_width - bw, badge_y + 2), text, fill=(20, 20, 20, 255), font=font)
        badge_y += 17

    linked = parse_linked_cards_field(card_data.get('LinkedCards', card_data.get('linked_cards')))
    if linked:
        text = f'+{len(linked)} LINKED' if card_width >= 120 else f'+{len(linked)}'
        bw = len(text) * 6 + 8
        draw.rectangle((card_width - bw - 4, badge_y, card_width - 4, badge_y + 15), fill=(36, 152, 188, 235))
        draw.text((card_width - bw, badge_y + 2), text, fill=(255, 255, 255, 255), font=font)

    img.alpha_composite(badge_layer)
    return img


def format_card_inspector_text(card: dict, profile: dict | None = None) -> str:
    """Build a concise one-to-two line inspector summary for the status bar."""
    profile = profile or {}
    title = display_text(card.get('CardTitle', str(card)))
    house = house_display_name(card.get('House', 'Unknown'))
    ctype = display_text(profile.get('cardType') or 'Card')
    amber = _safe_int(card.get('Amber', profile.get('amber', 0)))
    parts = [f'{title}  [{house} · {ctype}]', f'Printed aember: {amber}']

    if profile:
        parts.append(
            f"AERC: Expected aember {profile.get('expectedAmber', 0):.1f} | "
            f"Aember control {profile.get('amberControl', 0):.1f} | "
            f"Creature control {profile.get('creatureControl', 0):.1f} | "
            f"Efficiency {profile.get('efficiency', 0):.1f}"
        )

    enh_tags = [
        f'{key[4:]}×{_safe_int(card.get(key, 0))}'
        for key, _ in ENH_ORDER
        if _safe_int(card.get(key, 0)) > 0
    ]
    house_enhancement = str(card.get(HOUSE_ENHANCEMENT_KEY, '') or '').strip()
    if house_enhancement:
        enh_tags.insert(0, f'House: {house_display_name(house_enhancement)}')
    if enh_tags:
        parts.append('Enh: ' + ', '.join(enh_tags))

    if is_gigantic_card(card):
        parts.append('GIGANTIC (occupies 2 deck slots)')
    linked = parse_linked_cards_field(card.get('LinkedCards', card.get('linked_cards')))
    if linked:
        parts.append('Linked package: +' + ', '.join(linked))

    return '   •   '.join(parts)


class DraftUI:
    def __init__(self, root: tk.Tk):
        load_local_env()
        ensure_runtime_dirs()
        self.root = root
        self.root.title('CubeForge Draft Simulator')
        self.window_width, self.window_height = calculate_window_size(
            self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        )
        self.root.geometry(f'{self.window_width}x{self.window_height}')
        self.root.minsize(min(760, self.window_width), min(580, self.window_height))
        self.pack_columns = 5 if self.window_width >= 1280 else 4 if self.window_width >= 960 else 3
        self.right_panel_width = max(245, min(330, int(self.window_width * 0.24)))
        usable_pack_width = self.window_width - self.right_panel_width - 70 - (self.pack_columns - 1) * 12
        max_card_width_by_height = int((self.window_height - 220) / 2 / 1.4)
        card_width = max(100, min(165, usable_pack_width // self.pack_columns, max_card_width_by_height))
        self.pack_card_size = (card_width, round(card_width * 1.4))
        thumb_width = max(70, round(card_width * 0.545))
        self.pick_thumb_size = (thumb_width, round(thumb_width * 1.4))
        self.exported = False
        self.bot_log_written = False
        self.draft_uid = uuid4().hex[:8]
        self.end_window = None

        # Caches to eliminate redundant disk I/O across 60 picks
        self.pil_icon_cache: dict = {}
        self.base_image_cache: dict[tuple, Image.Image] = {}
        self.pick_images: list = []

        # Load data
        self.cards = load_cube_md(CUBE_MD_PATH)
        self.card_pool, _ = build_card_pool(self.cards)
        self.stats, self.house_map = load_card_stats_from_json(CARDS_JSON_PATH)

        # Draft shape from the active ruleset (passed by the CLI/Studio launcher);
        # defaults preserve the classic 6 packs × 10 cards.
        self.pack_size = int(os.environ.get('CUBEFORGE_PACK_SIZE') or PACK_SIZE)
        self.num_packs = int(os.environ.get('CUBEFORGE_NUM_PACKS') or NUM_ROUNDS)
        self.fill_tokens = os.environ.get('CUBEFORGE_FILL_POD_WITH_TOKENS', '1') != '0'
        self.total_picks = self.pack_size * self.num_packs
        env_max_players = os.environ.get('CUBEFORGE_MAX_PLAYERS')

        env_players = os.environ.get('CUBEFORGE_NUM_PLAYERS')
        if env_players:
            self.num_players = int(env_players)
        else:
            chosen_players = self.prompt_player_count(
                max_players_override=int(env_max_players) if env_max_players else None
            )
            if chosen_players is None:
                self.root.destroy()
                return
            self.num_players = chosen_players

        self.players: list[list[dict]] = [[] for _ in range(self.num_players)]
        self.total_packs = self.num_players * self.num_packs
        initialize_bot_logs(self.num_players)

        if len(self.card_pool) < self.total_packs * self.pack_size:
            messagebox.showerror(
                'Error',
                f'Not enough cards ({len(self.card_pool)}) for {self.num_players} players '
                f'under the current pack settings.',
            )
            self.root.destroy()
            return

        seed = os.environ.get('CUBEFORGE_SEED')
        seed_value = int(seed) if seed is not None and seed != '' else None
        rng = random.Random(seed_value) if seed_value is not None else random
        # House, enhancement, and Gigantic-support assignments are already frozen in
        # the generated cube table; this seed now controls only the draft itself.
        pool_copy = list(self.card_pool)
        rng.shuffle(pool_copy)
        self.packs = [
            [pool_copy.pop() for _ in range(self.pack_size)]
            for _ in range(self.total_packs)
        ]

        self.round_index = 0
        self.pick_num = 0
        self.human_index = 0
        self.direction = 1
        self.current_pack: list[dict] = []

        self.setup_ui()
        self.load_next_pack()

    def prompt_player_count(self, max_players_override: int | None = None) -> int | None:
        cube_max = len(self.card_pool) // (self.pack_size * self.num_packs)
        max_players = cube_max if max_players_override is None else min(cube_max, max_players_override)
        result: dict[str, int | None] = {'value': None}

        self.root.withdraw()
        count_window = tk.Toplevel(self.root)
        count_window.geometry('320x150')
        count_window.title('Number of Players')

        def on_close():
            result['value'] = None
            count_window.destroy()

        def submit(_event=None):
            try:
                val = int(entry.get().strip())
                if val < 2 or val > max_players:
                    raise ValueError
            except ValueError:
                messagebox.showerror(
                    'Invalid Input',
                    f'Enter a number between 2 and {max_players}.',
                    parent=count_window,
                )
                return
            result['value'] = val
            count_window.destroy()
            self.root.deiconify()
            self.root.lift()
            self.root.focus_force()

        count_window.protocol('WM_DELETE_WINDOW', on_close)
        tk.Label(count_window, text=f'Enter number of players (2–{max_players}):').pack(padx=10, pady=12)
        entry = tk.Entry(count_window)
        entry.pack(padx=10)
        entry.insert(0, str(min(DEFAULT_NUM_PLAYERS, max(2, max_players))))
        entry.bind('<Return>', submit)
        entry.focus_set()
        tk.Button(count_window, text='Start Draft', command=submit).pack(pady=12)
        self.root.wait_window(count_window)
        return result['value']

    def setup_ui(self):
        self.left_panel = tk.Frame(self.root)
        self.left_panel.pack(side=tk.LEFT, padx=10, pady=10, fill='both', expand=True)

        self.right_panel = tk.Frame(self.root, width=self.right_panel_width)
        self.right_panel.pack_propagate(False)
        self.right_panel.pack(side=tk.RIGHT, padx=10, pady=10, fill='y', expand=False)

        self.title_label = tk.Label(
            self.left_panel,
            text=f'Pack {self.round_index + 1} - Pick {self.pick_num + 1}',
            font=('Arial', 16, 'bold'),
        )
        self.title_label.pack(pady=(0, 6))

        self.pack_frame = tk.Frame(self.left_panel)
        self.pack_frame.pack(fill='both', expand=True)

        # Hover card inspector bar
        self.inspector_var = tk.StringVar(value='Hover over a card to inspect AERC stats, enhancements, and mechanics.')
        self.inspector_label = tk.Label(
            self.left_panel,
            textvariable=self.inspector_var,
            font=('Arial', 10),
            anchor='w',
            justify='left',
            wraplength=max(300, self.window_width - self.right_panel_width - 80),
            relief=tk.GROOVE,
            padx=8,
            pady=6,
        )
        self.inspector_label.pack(fill='x', pady=(8, 0))

        self.draft_label = tk.Label(
            self.right_panel,
            text=f'Your Picks (0/{self.total_picks})',
            font=('Arial', 15, 'bold'),
        )
        self.draft_label.pack()

        container = tk.Frame(self.right_panel)
        container.pack(fill='both', expand=True)

        canvas = tk.Canvas(
            container,
            width=max(210, self.right_panel_width - 25),
            height=max(300, self.window_height - 250),
        )
        scrollbar = tk.Scrollbar(container, orient='vertical', command=canvas.yview)
        self.picks_frame = tk.Frame(canvas)

        self.picks_frame.bind(
            '<Configure>',
            lambda _e: canvas.configure(scrollregion=canvas.bbox('all')),
        )
        canvas.create_window((0, 0), window=self.picks_frame, anchor='nw')
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side='left', fill='both', expand=True)
        scrollbar.pack(side='right', fill='y')

        self.picks_canvas = canvas
        self._scroll_bindtag = f'CubeForgePickScroll_{id(self)}'
        self.root.bind_class(self._scroll_bindtag, '<MouseWheel>', self._on_pick_mousewheel)
        self.root.bind_class(self._scroll_bindtag, '<Button-4>', self._on_pick_mousewheel)
        self.root.bind_class(self._scroll_bindtag, '<Button-5>', self._on_pick_mousewheel)
        self._bind_pick_scroll_widget(canvas)
        self._bind_pick_scroll_widget(self.picks_frame)

    def _on_pick_mousewheel(self, event):
        if getattr(event, 'num', None) == 4:
            step = -1
        elif getattr(event, 'num', None) == 5:
            step = 1
        else:
            delta = getattr(event, 'delta', 0)
            if not delta:
                return 'break'
            step = -1 if delta > 0 else 1
        self.picks_canvas.yview_scroll(step, 'units')
        return 'break'

    def _bind_pick_scroll_widget(self, widget):
        """Attach the picks-only wheel handler to a canvas widget or its child."""
        if not hasattr(self, '_scroll_bindtag'):
            return
        tags = widget.bindtags()
        if self._scroll_bindtag not in tags:
            widget.bindtags((self._scroll_bindtag, *tags))

    def _bind_pick_scroll_descendants(self, widget):
        self._bind_pick_scroll_widget(widget)
        for child in widget.winfo_children():
            self._bind_pick_scroll_descendants(child)

    def _card_house(self, card) -> str:
        if isinstance(card, dict):
            return card.get('House') or self.house_map.get(card.get('CardTitle', ''), 'Unknown')
        return self.house_map.get(str(card), 'Unknown')

    def _get_base_card_image(
        self,
        house: str,
        title: str,
        image_link: str | None,
        size: tuple[int, int],
    ) -> Image.Image:
        cache_key = (house, title, image_link or '', size)
        if cache_key in self.base_image_cache:
            return self.base_image_cache[cache_key]
        img_path = resolve_card_image_path(CARD_IMAGE_PATH, house, title, image_link=image_link)
        if img_path is not None:
            try:
                loaded = Image.open(img_path).convert('RGBA').resize(size)
                self.base_image_cache[cache_key] = loaded
                return loaded
            except Exception:
                pass
        placeholder = render_card_placeholder(house, title, profile=self.stats.get(title), size=size)
        self.base_image_cache[cache_key] = placeholder
        return placeholder

    def _face_house(self, house: str, title: str, image_link: str | None) -> str:
        """House whose local art the renderer will actually show for this copy."""
        resolved = resolve_card_image_path(CARD_IMAGE_PATH, house, title, image_link=image_link)
        if resolved is None:
            return house
        try:
            relative = resolved.resolve().relative_to(Path(CARD_IMAGE_PATH).resolve())
            return relative.parts[0] if relative.parts else house
        except (ValueError, OSError):
            parts = resolved.parts
            return parts[0] if parts and not parts[0].startswith('.') else house

    def _needs_house_corner(self, house: str, title: str, card_data: dict) -> bool:
        """Frame faces that lack a printed house mark or come from another house."""
        if not house or house == 'Unknown':
            return False
        image_link = card_data.get('ImageLink')
        if self._face_house(house, title, image_link) != house:
            return True
        return requires_house_icon_overlay({
            'cardTitle': title,
            'cardTitleUrl': str(image_link or ''),
        })

    def get_card_image_with_icons(
        self,
        house: str,
        title: str,
        card_data: dict,
        size: tuple[int, int] = (165, 231),
        icon_size: int | None = None,
    ) -> ImageTk.PhotoImage:
        base_img = self._get_base_card_image(house, title, card_data.get('ImageLink'), size=size)
        rendered = overlay_enhancements_and_badges(
            base_img,
            card_data,
            icon_size=icon_size,
            icons_dir=ICONS_PATH,
            icon_cache=self.pil_icon_cache,
        )
        if self._needs_house_corner(house, title, card_data):
            rendered = overlay_house_corner(
                rendered,
                house,
                icons_dir=HOUSE_ICONS_DIR,
                icon_cache=self.pil_icon_cache,
            )
        return ImageTk.PhotoImage(rendered)

    def _inspect_card(self, card: dict):
        title = card.get('CardTitle', str(card)) if isinstance(card, dict) else str(card)
        self.inspector_var.set(format_card_inspector_text(card, self.stats.get(title)))

    def load_next_pack(self):
        if self.pick_num >= self.pack_size:
            self.round_index += 1
            self.pick_num = 0
            if self.round_index >= self.num_packs:
                for widget in self.pack_frame.winfo_children():
                    widget.destroy()
                self.finish_draft()
                return

        round_packs = [
            self.packs[self.round_index * self.num_players + i]
            for i in range(self.num_players)
        ]
        self.direction = 1 if self.round_index % 2 == 0 else -1
        self.current_pack = round_packs[(self.human_index + self.pick_num * self.direction) % self.num_players]
        self.title_label.config(
            text=f'Pack {self.round_index + 1} / {self.num_packs}  —  '
                 f'Pick {self.pick_num + 1} / {self.pack_size}'
        )
        self.render_pack()

    def render_pack(self):
        for widget in self.pack_frame.winfo_children():
            widget.destroy()

        cols = self.pack_columns
        for idx, card in enumerate(self.current_pack):
            if isinstance(card, dict):
                title = card.get('CardTitle', '')
                house = self._card_house(card)
            else:
                title = str(card)
                house = self._card_house(card)
                card = {'CardTitle': title, 'House': house}

            photo = self.get_card_image_with_icons(
                house,
                title,
                card,
                size=self.pack_card_size,
                icon_size=max(9, round(self.pack_card_size[0] * 0.085)),
            )
            frame = tk.Frame(self.pack_frame)
            frame.grid(row=idx // cols, column=idx % cols, padx=6, pady=6)

            btn = tk.Button(frame, image=photo, command=lambda i=idx: self.pick_card(i))
            btn.image = photo
            btn.bind('<Enter>', lambda _e, c=card: self._inspect_card(c))
            btn.pack()

    def pick_card(self, index: int):
        if not self.current_pack or index >= len(self.current_pack):
            return
        pick = self.current_pack.pop(index)
        self.players[0].append(pick)

        for i in range(1, self.num_players):
            bot_pack = self.packs[
                self.round_index * self.num_players
                + ((i + self.pick_num * self.direction) % self.num_players)
            ]
            bot_pick_result = bot_pick(bot_pack, self.players[i], self.stats, self.house_map, i)
            _remove_card_instance(bot_pack, bot_pick_result)
            self.players[i].append(bot_pick_result)

        self.pick_num += 1
        self.update_drafted()
        self.load_next_pack()

    def update_drafted(self):
        for widget in self.picks_frame.winfo_children():
            widget.destroy()
        self.pick_images.clear()
        self.draft_label.config(text=f'Your Picks ({len(self.players[0])}/{self.total_picks})')

        house_grouped: dict[str, list[dict]] = {}
        for card in self.players[0]:
            house = self._card_house(card)
            house_grouped.setdefault(house, []).append(card)

        for house, cards in sorted(house_grouped.items(), key=lambda kv: count_house_slots(kv[1]), reverse=True):
            slots = count_house_slots(cards)
            label_text = (
                f'[{house_display_name(house)}] {len(cards)} picks ({slots} slots)'
                if slots != len(cards)
                else f'[{house_display_name(house)}] ({len(cards)})'
            )
            tk.Label(self.picks_frame, text=label_text, font=('Arial', 11, 'bold')).pack(anchor='w', pady=(4, 0))
            row_frame = tk.Frame(self.picks_frame)
            row_frame.pack(anchor='w', fill='x')
            max_per_row = max(1, min(3, (self.right_panel_width - 24) // (self.pick_thumb_size[0] + 4)))
            for i in range(0, len(cards), max_per_row):
                row = tk.Frame(row_frame)
                row.pack(anchor='w')
                for c in cards[i:i + max_per_row]:
                    title = c.get('CardTitle') if isinstance(c, dict) else str(c)
                    photo = self.get_card_image_with_icons(
                        house,
                        title,
                        c,
                        size=self.pick_thumb_size,
                        icon_size=max(5, round(self.pick_thumb_size[0] * 0.078)),
                    )
                    lbl = tk.Label(row, image=photo)
                    lbl.image = photo
                    lbl.bind('<Enter>', lambda _e, card_obj=c: self._inspect_card(card_obj))
                    lbl.pack(side=tk.LEFT, padx=2, pady=1)
                    self.pick_images.append(photo)

        # The mouse may be over any nested label/frame in the canvas window, so
        # attach the wheel handler to every rendered descendant after each refresh.
        self._bind_pick_scroll_descendants(self.picks_frame)

    @staticmethod
    def export_card(card, index: int) -> dict:
        return serialize_card(card, index)

    def auto_build_drafted_deck(self):
        """Offer a one-click legal deck export directly from Player 1's finished draft."""
        picks = self.players[0] if self.players else []
        try:
            result = auto_build_best_deck(
                picks,
                stats=self.stats,
                fill_pod_with_tokens=self.fill_tokens,
            )
        except (TypeError, ValueError, KeyError) as exc:
            messagebox.showerror('Deck build failed', str(exc), parent=self.end_window or self.root)
            return
        if result is None:
            by_house: dict[str, list[dict]] = {}
            for card in picks:
                house = self._card_house(card)
                if house in TOKEN_NAMES:
                    by_house.setdefault(house, []).append(card)
            details = ', '.join(
                f'{house_display_name(house)}: {count_house_slots(cards)} slots'
                for house, cards in sorted(
                    by_house.items(), key=lambda pair: count_house_slots(pair[1]), reverse=True
                )
            ) or 'no supported-house cards'
            messagebox.showwarning(
                'No legal deck found',
                'This draft does not currently contain 6 effective slots in each of three '
                'supported houses. Drafted pool: ' + details,
                parent=self.end_window or self.root,
            )
            return

        used_pick_ids = {
            entry.get('copy_id')
            for entry in result['cards']
            if entry.get('copy_id')
            and not entry.get('is_token')
            and not entry.get('is_linked')
            and entry.get('half') != 'bottom'
        }
        result['sideboard_count'] = max(0, len(picks) - len(used_pick_ids))
        path = GENERATED_DECKS_DIR / f'deck_{uuid4().hex[:8]}.json'
        with open(path, 'w', encoding='utf-8') as handle:
            json.dump(result, handle, indent=2, ensure_ascii=False)
        deck_size = len(result['cards'])
        filler_note = (
            f'A legal 36-card deck was built from your {len(picks)} drafted picks'
            if self.fill_tokens
            else f'A {deck_size}-card deck (token filler off) was built from your {len(picks)} drafted picks'
        )
        messagebox.showinfo(
            'Deck exported',
            f'{filler_note} and saved to {path}.',
            parent=self.end_window or self.root,
        )

    def _bind_house_token_tooltip(self, widget, house: str):
        """Show a small hover tooltip naming the selected house's filler token."""
        window_ref = {'window': None}

        def show(event):
            window = window_ref['window']
            if window is None or not window.winfo_exists():
                window = tk.Toplevel(widget)
                window.overrideredirect(True)
                window.configure(background='#353a43')
                tk.Label(
                    window,
                    text=f'{house_display_name(house)} token: {TOKEN_NAMES[house]}',
                    background='#252a34',
                    foreground='#f4ead1',
                    padx=8,
                    pady=4,
                    font=('Arial', 9),
                ).pack()
                window_ref['window'] = window
            window.geometry(f'+{event.x_root + 14}+{event.y_root + 14}')
            window.deiconify()
            window.lift()

        def hide(_event=None):
            window = window_ref['window']
            if window is not None and window.winfo_exists():
                window.withdraw()

        widget.bind('<Enter>', show, add='+')
        widget.bind('<Leave>', hide, add='+')

    def open_deckbuilder(self):
        """Compare house pools and select three houses with 6–12 slots each."""
        drafted_by_house: dict[str, list[dict]] = {}
        for copy in self.players[0]:
            house = self._card_house(copy)
            if house in TOKEN_NAMES:
                drafted_by_house.setdefault(house, []).append(copy)
        by_house: dict[str, list[dict]] = {}
        for house, cards in drafted_by_house.items():
            companion_titles = {
                companion
                for card in cards
                for companion in parse_linked_cards_field(
                    card.get('LinkedCards', card.get('linked_cards'))
                )
                if companion != card.get('CardTitle', '')
            }
            # Companions owned by a different trigger belong to that package; do not
            # offer them as a second manual pick. A self-linked trigger stays selectable.
            by_house[house] = [
                card for card in cards
                if card.get('CardTitle', '') not in companion_titles
            ]

        eligible = [
            house
            for house, cards in sorted(by_house.items(), key=lambda pair: count_house_slots(pair[1]), reverse=True)
            if count_house_slots(cards) >= 6
        ]
        if len(eligible) < 3:
            slot_summary = ', '.join(
                f'{house_display_name(house)}: {count_house_slots(cards)}'
                for house, cards in sorted(
                    by_house.items(), key=lambda pair: count_house_slots(pair[1]), reverse=True
                )
            ) or 'no supported-house picks'
            messagebox.showwarning(
                'Cannot build deck from these picks',
                'A legal deck needs at least six effective slots in each of three houses. '
                f'Your drafted pool has: {slot_summary}. Bonus icons do not add deck slots; '
                'linked companions and oversized halves do count.',
            )
            return

        dialog = tk.Toplevel(self.root)
        dialog.title('CubeForge — Build a 36-Card Deck')
        dialog.geometry('1160x720')
        filler_note = (
            'Tokens fill each house to 12.'
            if self.fill_tokens
            else 'Token filler is off for this ruleset, so the deck exports drafted slots only.'
        )
        tk.Label(
            dialog,
            text='Compare any number of houses, then select exactly three for the deck. Choose 6–12 card slots per house; Gigantics use 2 slots and linked companions are added automatically. ' + filler_note,
            font=('Arial', 11),
            wraplength=1100,
        ).pack(pady=8)

        houses_frame = tk.LabelFrame(dialog, text='House pools to compare')
        houses_frame.pack(fill='x', padx=10, pady=(0, 4))
        choices = {house: tk.BooleanVar(value=(house in eligible[:3])) for house in eligible}

        comparison_area = tk.Frame(dialog)
        comparison_area.pack(fill='both', expand=True, padx=10, pady=6)
        comparison_area.rowconfigure(0, weight=1)
        comparison_area.columnconfigure(0, weight=1)
        cards_canvas = tk.Canvas(comparison_area, highlightthickness=0)
        cards_canvas.grid(row=0, column=0, sticky='nsew')
        horizontal_scroll = tk.Scrollbar(
            comparison_area,
            orient='horizontal',
            command=cards_canvas.xview,
        )
        horizontal_scroll.grid(row=1, column=0, sticky='ew')
        cards_canvas.configure(xscrollcommand=horizontal_scroll.set)
        cards_frame = tk.Frame(cards_canvas)
        cards_window = cards_canvas.create_window((0, 0), window=cards_frame, anchor='nw')
        cards_frame.bind(
            '<Configure>',
            lambda _event: cards_canvas.configure(scrollregion=cards_canvas.bbox('all')),
        )
        cards_canvas.bind(
            '<Configure>',
            lambda event: cards_canvas.itemconfigure(cards_window, height=event.height),
        )

        status = tk.Label(dialog, text='', font=('Arial', 11, 'bold'))
        status.pack(pady=4)
        listboxes: dict[str, tk.Listbox] = {}
        slot_labels: dict[str, tk.Label] = {}

        def default_indexes(house: str) -> list[int]:
            indexes: list[int] = []
            slots_used = 0
            reserved_linked: set[str] = set()
            for idx, card in enumerate(by_house[house]):
                title = card.get('CardTitle', '') if isinstance(card, dict) else str(card)
                if title in reserved_linked:
                    continue
                slots = card_deck_slots(card)
                if slots_used + slots <= 12:
                    indexes.append(idx)
                    slots_used += slots
                    if isinstance(card, dict):
                        reserved_linked.update(
                            companion
                            for companion in parse_linked_cards_field(
                                card.get('LinkedCards', card.get('linked_cards'))
                            )
                            if companion != title
                        )
            return indexes

        # Preserve a useful legal starting selection for every candidate house.
        selected_indexes = {house: default_indexes(house) for house in eligible}
        hover_preview: dict[str, object] = {'window': None, 'label': None, 'photo': None}
        preview_images: dict[str, ImageTk.PhotoImage] = {}

        def hide_hover_preview(_event=None):
            window = hover_preview['window']
            if window is not None and window.winfo_exists():
                window.withdraw()

        def show_hover_preview(event, house: str):
            listbox = event.widget
            index = listbox.nearest(event.y)
            if index < 0 or index >= len(by_house[house]):
                hide_hover_preview()
                return
            card = by_house[house][index]
            card_data = card if isinstance(card, dict) else {'CardTitle': str(card), 'House': house}
            title = card_data.get('CardTitle', str(card))
            cache_key = str(card_data.get('CopyId') or f'{house}:{index}:{title}')
            photo = preview_images.get(cache_key)
            if photo is None:
                photo = self.get_card_image_with_icons(
                    house,
                    title,
                    card_data,
                    size=(165, 231),
                    icon_size=14,
                )
                preview_images[cache_key] = photo

            window = hover_preview['window']
            if window is None or not window.winfo_exists():
                window = tk.Toplevel(dialog)
                window.overrideredirect(True)
                window.withdraw()
                label = tk.Label(window, bd=1, relief=tk.SOLID, background='#161a22')
                label.pack()
                hover_preview['window'] = window
                hover_preview['label'] = label
            label = hover_preview['label']
            label.configure(image=photo)
            hover_preview['photo'] = photo

            x = event.x_root + 18
            y = event.y_root + 18
            if x + 175 > dialog.winfo_screenwidth():
                x = max(0, event.x_root - 180)
            if y + 240 > dialog.winfo_screenheight():
                y = max(0, event.y_root - 245)
            window.geometry(f'+{x}+{y}')
            window.deiconify()
            window.lift()

        def selected_houses() -> list[str]:
            return [house for house in eligible if choices[house].get()]

        def update_slot_status(_event=None):
            active = selected_houses()
            all_valid = True
            for house in active:
                listbox = listboxes.get(house)
                indexes = [int(index) for index in listbox.curselection()] if listbox else []
                if listbox:
                    selected_indexes[house] = indexes
                selected_cards = [by_house[house][index] for index in indexes]
                slots = count_house_slots(selected_cards)
                valid = 6 <= slots <= 12
                all_valid = all_valid and valid
                label = slot_labels.get(house)
                if label is not None and label.winfo_exists():
                    filler = max(0, 12 - slots)
                    if not valid:
                        slot_text = f'Selected: {slots}/12 slots (must be 6–12)'
                    elif self.fill_tokens:
                        slot_text = f'Selected: {slots}/12 slots  ·  +{filler} {TOKEN_NAMES[house]} tokens'
                    else:
                        slot_text = f'Selected: {slots}/12 slots  ·  token filler off'
                    label.config(
                        text=slot_text,
                        fg='#1f7a1f' if valid else '#b32424',
                    )

            if len(active) != 3:
                if active:
                    status.config(
                        text=f'{len(active)} houses selected for comparison. Select exactly three to export; all selected card lists remain visible.'
                    )
                else:
                    status.config(text='Select one or more houses to compare their drafted cards.')
                return
            if not all_valid:
                status.config(text='Adjust each house selection to 6–12 effective card slots.')
            elif self.fill_tokens:
                status.config(text='Deck is legal (36 cards ready to export).')
            else:
                status.config(text='Deck is legal (token filler off; exports drafted slots only).')

        def refresh():
            # Save visible selections before rebuilding the horizontally scrollable columns.
            for house, listbox in listboxes.items():
                if listbox.winfo_exists():
                    selected_indexes[house] = [int(index) for index in listbox.curselection()]
            hide_hover_preview()
            for child in cards_frame.winfo_children():
                child.destroy()
            listboxes.clear()
            slot_labels.clear()

            active = selected_houses()
            if not active:
                tk.Label(cards_frame, text='Select houses above to compare card options.').pack(anchor='w', padx=12, pady=12)
                update_slot_status()
                return

            for house in active:
                frame = tk.LabelFrame(
                    cards_frame,
                    text=f'{house_display_name(house)} ({len(by_house[house])} drafted)',
                )
                frame.configure(width=350)
                frame.pack(side='left', fill='y', padx=4, pady=4)
                frame.pack_propagate(False)
                self._bind_house_token_tooltip(frame, house)

                slot_label = tk.Label(frame, text='', font=('Arial', 10), anchor='w')
                slot_label.pack(anchor='w', fill='x', padx=4, pady=(3, 4))
                self._bind_house_token_tooltip(slot_label, house)
                slot_labels[house] = slot_label

                scrollbar = tk.Scrollbar(frame)
                scrollbar.pack(side='right', fill='y')
                listbox = tk.Listbox(
                    frame,
                    selectmode=tk.MULTIPLE,
                    exportselection=False,
                    width=36,
                    height=22,
                    yscrollcommand=scrollbar.set,
                )
                listbox.pack(side='left', fill='both', expand=True)
                scrollbar.config(command=listbox.yview)

                saved = set(selected_indexes.get(house, default_indexes(house)))
                for index, copy in enumerate(by_house[house]):
                    title = copy.get('CardTitle') if isinstance(copy, dict) else str(copy)
                    tags = []
                    if isinstance(copy, dict):
                        for key, _icon in ENH_ORDER:
                            if _safe_int(copy.get(key, 0)) > 0:
                                tags.append(f'{key[4:]}:{copy.get(key)}')
                        house_enhancement = str(copy.get(HOUSE_ENHANCEMENT_KEY, '') or '').strip()
                        if house_enhancement:
                            tags.append(f'House:{house_display_name(house_enhancement)}')
                        if is_gigantic_card(copy):
                            tags.append('GIGANTIC:2')
                        linked = parse_linked_cards_field(
                            copy.get('LinkedCards', copy.get('linked_cards'))
                        )
                        if linked:
                            tags.append('Linked: ' + ', '.join(display_text(name) for name in linked))
                    suffix = f" [{' | '.join(tags)}]" if tags else ''
                    listbox.insert(tk.END, display_text(title) + suffix)
                    if index in saved:
                        listbox.selection_set(index)

                listbox.bind('<<ListboxSelect>>', update_slot_status)
                listbox.bind('<Motion>', lambda event, h=house: show_hover_preview(event, h))
                listbox.bind('<Leave>', hide_hover_preview)
                listboxes[house] = listbox

            update_slot_status()

        columns = min(5, max(1, len(eligible)))
        for index, house in enumerate(eligible):
            slots = count_house_slots(by_house[house])
            checkbox = tk.Checkbutton(
                houses_frame,
                text=f'{house_display_name(house)} ({slots} slots)',
                variable=choices[house],
                command=refresh,
            )
            self._bind_house_token_tooltip(checkbox, house)
            checkbox.grid(row=index // columns, column=index % columns, sticky='w', padx=6, pady=2)

        def export_deck():
            active = selected_houses()
            if len(active) != 3:
                messagebox.showerror('Invalid deck', 'Select exactly three houses.', parent=dialog)
                return
            chosen = {}
            for house in active:
                listbox = listboxes.get(house)
                indexes = listbox.curselection() if listbox else ()
                chosen[house] = [by_house[house][int(index)] for index in indexes]
            try:
                result = build_deck(chosen, fill_pod_with_tokens=self.fill_tokens)
            except ValueError as exc:
                messagebox.showerror('Invalid deck', str(exc), parent=dialog)
                return
            result['sideboard_count'] = len(self.players[0]) - sum(len(cards) for cards in chosen.values())
            path = GENERATED_DECKS_DIR / f'deck_{uuid4().hex[:8]}.json'
            with open(path, 'w', encoding='utf-8') as handle:
                json.dump(result, handle, indent=2, ensure_ascii=False)
            messagebox.showinfo(
                'Deck exported',
                f'{len(result["cards"])} cards saved to {path}',
                parent=dialog,
            )

        refresh()
        tk.Button(dialog, text='Validate and Export Deck', command=export_deck).pack(pady=10)

    def finish_draft(self):
        self.update_drafted()

        if self.end_window is not None and self.end_window.winfo_exists():
            self.end_window.lift()
            return

        if not self.bot_log_written:
            with open(GENERATED_BOT_PICKS_DIR / f'bot_picks_{self.draft_uid}.json', 'w', encoding='utf-8') as f:
                json.dump(get_bot_logs(), f, indent=2, ensure_ascii=False)
            self.bot_log_written = True

        self.end_window = tk.Toplevel(self.root)
        self.end_window.title('Draft Complete')
        tk.Label(self.end_window, text='Draft complete! What would you like to do?').pack(padx=14, pady=10)

        export_btn = tk.Button(self.end_window, text='Export JSON')

        def export_json():
            if self.exported:
                return
            filename = GENERATED_DRAFTS_DIR / f'draft_results_{self.draft_uid}.json'
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(
                    {
                        f'Player {i + 1}': [self.export_card(c, idx) for idx, c in enumerate(picks)]
                        for i, picks in enumerate(self.players)
                    },
                    f,
                    indent=2,
                    ensure_ascii=False,
                )
            self.exported = True
            export_btn.config(state=tk.DISABLED)
            messagebox.showinfo('Exported', f'Draft results saved to {filename}', parent=self.end_window)

        def restart():
            env = os.environ.copy()
            self.root.destroy()
            subprocess.Popen(
                [sys.executable, '-m', 'scripts.draft_ui'],
                cwd=PROJECT_ROOT,
                env=env,
            )

        export_btn.config(command=export_json)
        if self.exported:
            export_btn.config(state=tk.DISABLED)
        export_btn.pack(pady=5)
        tk.Button(self.end_window, text='Build 36-Card Deck', command=self.open_deckbuilder).pack(pady=5)
        tk.Button(
            self.end_window,
            text='Auto-build Legal Deck from My Picks',
            command=self.auto_build_drafted_deck,
        ).pack(pady=5)
        tk.Button(self.end_window, text='Restart Draft', command=restart).pack(pady=5)
        tk.Button(self.end_window, text='Exit', command=self.root.quit).pack(pady=5)


if __name__ == '__main__':
    root = tk.Tk()
    app = DraftUI(root)
    root.mainloop()
