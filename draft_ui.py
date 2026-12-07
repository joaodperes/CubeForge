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

from deckbuilding import build_deck, count_house_slots, export_card as serialize_card
from draft_simulator import (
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
from mechanics import (
    HOUSE_COLORS,
    HOUSE_ENHANCEMENT_KEY,
    TOKEN_NAMES,
    card_deck_slots,
    house_display_name,
    is_gigantic_card,
    parse_linked_cards_field,
    resolve_card_image_path,
    resolve_house_icon_path,
)

CARD_IMAGE_PATH = 'cards'
ICONS_PATH = 'icons'
HOUSES_PATH = 'houses'

ENH_ORDER = [
    ('Enh.Amber', 'amber.png'),
    ('Enh.Capture', 'capture.png'),
    ('Enh.Draw', 'draw.png'),
    ('Enh.Damage', 'damage.png'),
    ('Enh.Discard', 'discard.png'),
    ('Enh.Power', 'power.png'),
]


def _safe_int(val, default: int = 0) -> int:
    try:
        return int(val)
    except Exception:
        return default


def render_house_badge(house: str, size: int = 16, houses_dir: str | Path = HOUSES_PATH) -> Image.Image:
    """Load a house icon PNG or synthesize a crisp colored house monogram badge."""
    icon_path = resolve_house_icon_path(houses_dir, house)
    if icon_path is not None:
        try:
            return Image.open(icon_path).convert('RGBA').resize((size, size))
        except Exception:
            pass
    badge = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(badge)
    color = HOUSE_COLORS.get(house, (90, 90, 110))
    draw.ellipse((0, 0, size - 1, size - 1), fill=(*color, 245), outline=(255, 255, 255, 230), width=1)
    # For houses without a bundled logo, use a text-free geometric fallback.
    cx = cy = size / 2
    diamond = [
        (cx, size * 0.22),
        (size * 0.76, cy),
        (cx, size * 0.78),
        (size * 0.24, cy),
    ]
    draw.polygon(diamond, fill=(255, 255, 255, 245))
    inner = [
        (cx, size * 0.34),
        (size * 0.64, cy),
        (cx, size * 0.66),
        (size * 0.36, cy),
    ]
    draw.polygon(inner, fill=(*color, 255))
    return badge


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
    for line in textwrap.wrap(title, width=wrap_width)[:3]:
        draw.text((8, y), line, fill=(245, 245, 248, 255), font=font)
        y += 13

    # Type + Power/Amber footer
    ctype = profile.get('cardType') or ''
    if ctype:
        draw.text((8, y + 4), ctype, fill=(185, 200, 220, 255), font=font)
        y += 18

    text_snippet = (profile.get('cardText') or '').replace('\r', ' ').replace('\n', ' ').strip()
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


def overlay_enhancements_and_badges(
    card_img: Image.Image,
    card_data: dict,
    icon_size: int = 15,
    icons_dir: str | Path = ICONS_PATH,
    houses_dir: str | Path = HOUSES_PATH,
    icon_cache: dict | None = None,
) -> Image.Image:
    """Overlay enhancement pips, House Enhancement icon, and Gigantic/Linked badges."""
    img = card_img.copy()
    card_width, card_height = img.size
    x_pos = int(card_width * 0.067)
    y_start = int(card_height * 0.198)

    printed_amber = _safe_int(card_data.get('Amber', card_data.get('amber', 0)))
    enh_counts = {k: _safe_int(card_data.get(k, 0)) for k, _ in ENH_ORDER}
    enh_house = (card_data.get(HOUSE_ENHANCEMENT_KEY) or '').strip()

    y_offset = y_start + printed_amber * (icon_size + 2)

    def get_icon(filename: str) -> Image.Image:
        key = ('icon', filename, icon_size)
        if icon_cache is not None and key in icon_cache:
            return icon_cache[key]
        path = Path(icons_dir) / filename
        try:
            loaded = Image.open(path).convert('RGBA').resize((icon_size, icon_size))
        except Exception:
            loaded = Image.new('RGBA', (icon_size, icon_size), (220, 180, 60, 255))
        if icon_cache is not None:
            icon_cache[key] = loaded
        return loaded

    def paste_pip(pip_img: Image.Image):
        nonlocal y_offset
        if y_offset + icon_size <= card_height - 4:
            img.paste(pip_img, (x_pos, y_offset), pip_img)
            y_offset += icon_size + 2

    # House Enhancement is the first added pip (after the card's printed Æmber icons).
    if enh_house:
        hkey = ('house', enh_house, icon_size)
        if icon_cache is not None and hkey in icon_cache:
            hbadge = icon_cache[hkey]
        else:
            hbadge = render_house_badge(enh_house, size=icon_size, houses_dir=houses_dir)
            if icon_cache is not None:
                icon_cache[hkey] = hbadge
        paste_pip(hbadge)

    # Then render the standard enhancement icons, including the +1 Power Counter pip.
    for enh_key, icon_file in ENH_ORDER:
        count = enh_counts.get(enh_key, 0)
        if count > 0:
            pip = get_icon(icon_file)
            for _ in range(count):
                paste_pip(pip)

    # Corner badges for Gigantic & Linked packages (readable at both pack & thumbnail scale)
    draw = ImageDraw.Draw(img)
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

    return img


def format_card_inspector_text(card: dict, profile: dict | None = None) -> str:
    """Build a concise one-to-two line inspector summary for the status bar."""
    profile = profile or {}
    title = card.get('CardTitle', str(card))
    house = house_display_name(card.get('House', 'Unknown'))
    ctype = profile.get('cardType') or 'Card'
    amber = _safe_int(card.get('Amber', profile.get('amber', 0)))
    parts = [f'{title}  [{house} · {ctype}]', f'Printed Æ:{amber}']

    if profile:
        parts.append(
            f"AERC: ExpÆ {profile.get('expectedAmber', 0):.1f} | "
            f"ÆCtrl {profile.get('amberControl', 0):.1f} | "
            f"CrtrCtrl {profile.get('creatureControl', 0):.1f} | "
            f"Eff {profile.get('efficiency', 0):.1f}"
        )

    enh_tags = [
        f'{key[4:]}×{_safe_int(card.get(key, 0))}'
        for key, _ in ENH_ORDER
        if _safe_int(card.get(key, 0)) > 0
    ]
    enh_house = (card.get(HOUSE_ENHANCEMENT_KEY) or '').strip()
    if enh_house:
        enh_tags.append(f'House:{house_display_name(enh_house)}')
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
        self.root = root
        self.root.title('CubeForge Draft Simulator')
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

        env_players = os.environ.get('CUBEFORGE_NUM_PLAYERS')
        if env_players:
            self.num_players = int(env_players)
        else:
            chosen_players = self.prompt_player_count()
            if chosen_players is None:
                self.root.destroy()
                return
            self.num_players = chosen_players

        self.players: list[list[dict]] = [[] for _ in range(self.num_players)]
        self.total_packs = self.num_players * NUM_ROUNDS
        initialize_bot_logs(self.num_players)

        if len(self.card_pool) < self.total_packs * PACK_SIZE:
            messagebox.showerror(
                'Error',
                f'Not enough cards ({len(self.card_pool)}) for {self.num_players} players.',
            )
            self.root.destroy()
            return

        seed = os.environ.get('CUBEFORGE_SEED')
        rng = random.Random(int(seed)) if seed is not None and seed != '' else random
        pool_copy = list(self.card_pool)
        rng.shuffle(pool_copy)
        self.packs = [[pool_copy.pop() for _ in range(PACK_SIZE)] for _ in range(self.total_packs)]

        self.round_index = 0
        self.pick_num = 0
        self.human_index = 0
        self.direction = 1
        self.current_pack: list[dict] = []

        self.setup_ui()
        self.load_next_pack()

    def prompt_player_count(self) -> int | None:
        max_players = len(self.card_pool) // (PACK_SIZE * NUM_ROUNDS)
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

        self.right_panel = tk.Frame(self.root, width=330)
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
            wraplength=920,
            relief=tk.GROOVE,
            padx=8,
            pady=6,
        )
        self.inspector_label.pack(fill='x', pady=(8, 0))

        self.draft_label = tk.Label(self.right_panel, text='Your Picks (0/60)', font=('Arial', 15, 'bold'))
        self.draft_label.pack()

        container = tk.Frame(self.right_panel)
        container.pack(fill='both', expand=True)

        canvas = tk.Canvas(container, width=305, height=560)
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

        def _on_mousewheel(event):
            if getattr(event, 'num', None) == 4:
                canvas.yview_scroll(-1, 'units')
            elif getattr(event, 'num', None) == 5:
                canvas.yview_scroll(1, 'units')
            elif getattr(event, 'delta', 0):
                step = -1 if event.delta > 0 else 1
                canvas.yview_scroll(step, 'units')

        def _bind_scroll(_event):
            canvas.bind_all('<MouseWheel>', _on_mousewheel)
            canvas.bind_all('<Button-4>', _on_mousewheel)
            canvas.bind_all('<Button-5>', _on_mousewheel)

        def _unbind_scroll(_event):
            canvas.unbind_all('<MouseWheel>')
            canvas.unbind_all('<Button-4>')
            canvas.unbind_all('<Button-5>')

        self.picks_frame.bind('<Enter>', _bind_scroll)
        self.picks_frame.bind('<Leave>', _unbind_scroll)
        self.picks_canvas = canvas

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

    def get_card_image_with_icons(
        self,
        house: str,
        title: str,
        card_data: dict,
        size: tuple[int, int] = (165, 231),
        icon_size: int = 14,
    ) -> ImageTk.PhotoImage:
        base_img = self._get_base_card_image(house, title, card_data.get('ImageLink'), size=size)
        rendered = overlay_enhancements_and_badges(
            base_img,
            card_data,
            icon_size=icon_size,
            icons_dir=ICONS_PATH,
            houses_dir=HOUSES_PATH,
            icon_cache=self.pil_icon_cache,
        )
        return ImageTk.PhotoImage(rendered)

    def _inspect_card(self, card: dict):
        title = card.get('CardTitle', str(card)) if isinstance(card, dict) else str(card)
        self.inspector_var.set(format_card_inspector_text(card, self.stats.get(title)))

    def load_next_pack(self):
        if self.pick_num >= PACK_SIZE:
            self.round_index += 1
            self.pick_num = 0
            if self.round_index >= NUM_ROUNDS:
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
        self.title_label.config(text=f'Pack {self.round_index + 1} / {NUM_ROUNDS}  —  Pick {self.pick_num + 1} / {PACK_SIZE}')
        self.render_pack()

    def render_pack(self):
        for widget in self.pack_frame.winfo_children():
            widget.destroy()

        cols = 5
        for idx, card in enumerate(self.current_pack):
            if isinstance(card, dict):
                title = card.get('CardTitle', '')
                house = self._card_house(card)
            else:
                title = str(card)
                house = self._card_house(card)
                card = {'CardTitle': title, 'House': house}

            photo = self.get_card_image_with_icons(house, title, card, size=(165, 231), icon_size=14)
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
        self.draft_label.config(text=f'Your Picks ({len(self.players[0])}/{PACK_SIZE * NUM_ROUNDS})')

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
            max_per_row = 3
            for i in range(0, len(cards), max_per_row):
                row = tk.Frame(row_frame)
                row.pack(anchor='w')
                for c in cards[i:i + max_per_row]:
                    title = c.get('CardTitle') if isinstance(c, dict) else str(c)
                    photo = self.get_card_image_with_icons(house, title, c, size=(90, 126), icon_size=7)
                    lbl = tk.Label(row, image=photo)
                    lbl.image = photo
                    lbl.bind('<Enter>', lambda _e, card_obj=c: self._inspect_card(card_obj))
                    lbl.pack(side=tk.LEFT, padx=2, pady=1)
                    self.pick_images.append(photo)

    @staticmethod
    def export_card(card, index: int) -> dict:
        return serialize_card(card, index)

    def open_deckbuilder(self):
        """Choose three houses and 6–12 effective card slots per house; tokens fill to 12."""
        by_house: dict[str, list[dict]] = {}
        for copy in self.players[0]:
            house = self._card_house(copy)
            if house in TOKEN_NAMES:
                by_house.setdefault(house, []).append(copy)

        eligible = [
            house
            for house, cards in sorted(by_house.items(), key=lambda pair: count_house_slots(pair[1]), reverse=True)
            if count_house_slots(cards) >= 6
        ]
        if len(eligible) < 3:
            messagebox.showwarning(
                'Cannot build deck',
                'You need at least six effective card slots in each of three houses.',
            )
            return

        dialog = tk.Toplevel(self.root)
        dialog.title('CubeForge — Build a 36-Card Deck')
        dialog.geometry('1160x720')
        tk.Label(
            dialog,
            text='Select exactly three houses, then 6–12 card slots per house (Gigantics = 2 slots, Linked triggers bring companions). Tokens fill each house to 12.',
            font=('Arial', 11),
            wraplength=1100,
        ).pack(pady=8)

        houses_frame = tk.Frame(dialog)
        houses_frame.pack(fill='x', padx=10)
        choices = {h: tk.BooleanVar(value=(h in eligible[:3])) for h in eligible}
        cards_frame = tk.Frame(dialog)
        cards_frame.pack(fill='both', expand=True, padx=10, pady=10)
        status = tk.Label(dialog, text='', font=('Arial', 11, 'bold'))
        status.pack(pady=4)
        listboxes: dict[str, tk.Listbox] = {}
        slot_labels: dict[str, tk.Label] = {}

        def selected_houses() -> list[str]:
            return [h for h in eligible if choices[h].get()]

        def update_slot_status(_event=None):
            active = selected_houses()
            if len(active) != 3:
                status.config(text=f'Select exactly three houses ({len(active)} selected).')
                return
            all_valid = True
            for h in active:
                lb = listboxes.get(h)
                sel = [by_house[h][i] for i in lb.curselection()] if lb else []
                slots = count_house_slots(sel)
                toks = max(0, 12 - slots)
                ok = 6 <= slots <= 12
                if not ok:
                    all_valid = False
                slot_labels[h].config(
                    text=f'Selected: {slots}/12 slots (+{toks} {TOKEN_NAMES[h]} tokens)'
                    if ok
                    else f'Selected: {slots}/12 slots (must be 6–12!)',
                    fg='#1f7a1f' if ok else '#b32424',
                )
            status.config(
                text='Deck is legal (36 cards ready to export).' if all_valid else 'Adjust house selections to 6–12 slots each.'
            )

        def refresh():
            for child in cards_frame.winfo_children():
                child.destroy()
            listboxes.clear()
            slot_labels.clear()
            active = selected_houses()
            if len(active) != 3:
                status.config(text=f'Select exactly three houses ({len(active)} selected).')
                return
            for house in active:
                frame = tk.LabelFrame(
                    cards_frame,
                    text=f'{house_display_name(house)} ({len(by_house[house])} drafted)',
                )
                frame.pack(side='left', fill='both', expand=True, padx=4)
                slbl = tk.Label(frame, text='', font=('Arial', 10))
                slbl.pack(anchor='w', padx=4, pady=(2, 4))
                slot_labels[house] = slbl

                scroll = tk.Scrollbar(frame)
                scroll.pack(side='right', fill='y')
                lb = tk.Listbox(
                    frame,
                    selectmode=tk.MULTIPLE,
                    exportselection=False,
                    width=36,
                    height=22,
                    yscrollcommand=scroll.set,
                )
                lb.pack(side='left', fill='both', expand=True)
                scroll.config(command=lb.yview)

                used = 0
                for idx, copy in enumerate(by_house[house]):
                    title = copy.get('CardTitle') if isinstance(copy, dict) else str(copy)
                    tags = []
                    if isinstance(copy, dict):
                        for key, _ in ENH_ORDER:
                            if _safe_int(copy.get(key, 0)) > 0:
                                tags.append(f'{key[4:]}:{copy.get(key)}')
                        if (copy.get(HOUSE_ENHANCEMENT_KEY) or '').strip():
                            tags.append(f"House:{copy[HOUSE_ENHANCEMENT_KEY]}")
                        if is_gigantic_card(copy):
                            tags.append('GIGANTIC:2')
                        linked = parse_linked_cards_field(copy.get('LinkedCards'))
                        if linked:
                            tags.append(f'+{len(linked)} Linked')
                    suffix = f" [{' | '.join(tags)}]" if tags else ''
                    lb.insert(tk.END, title + suffix)
                    slots = card_deck_slots(copy)
                    if used + slots <= 12:
                        lb.selection_set(idx)
                        used += slots

                lb.bind('<<ListboxSelect>>', update_slot_status)
                listboxes[house] = lb
            update_slot_status()

        for house in eligible:
            slots = count_house_slots(by_house[house])
            tk.Checkbutton(
                houses_frame,
                text=f'{house_display_name(house)} ({slots} slots)',
                variable=choices[house],
                command=refresh,
            ).pack(side='left', padx=6)

        def export_deck():
            active = selected_houses()
            if len(active) != 3:
                messagebox.showerror('Invalid deck', 'Select exactly three houses.', parent=dialog)
                return
            chosen = {}
            for house in active:
                lb = listboxes.get(house)
                indexes = lb.curselection() if lb else ()
                chosen[house] = [by_house[house][i] for i in indexes]
            try:
                result = build_deck(chosen)
            except ValueError as exc:
                messagebox.showerror('Invalid deck', str(exc), parent=dialog)
                return
            result['sideboard_count'] = len(self.players[0]) - sum(len(cards) for cards in chosen.values())
            path = f'deck_{uuid4().hex[:8]}.json'
            with open(path, 'w', encoding='utf-8') as handle:
                json.dump(result, handle, indent=2, ensure_ascii=False)
            messagebox.showinfo('Deck exported', f'36 cards saved to {path}', parent=dialog)

        refresh()
        tk.Button(dialog, text='Validate and Export Deck', command=export_deck).pack(pady=10)

    def finish_draft(self):
        self.update_drafted()

        if self.end_window is not None and self.end_window.winfo_exists():
            self.end_window.lift()
            return

        if not self.bot_log_written:
            with open(f'bot_picks_log_{self.draft_uid}.json', 'w', encoding='utf-8') as f:
                json.dump(get_bot_logs(), f, indent=2, ensure_ascii=False)
            self.bot_log_written = True

        self.end_window = tk.Toplevel(self.root)
        self.end_window.title('Draft Complete')
        tk.Label(self.end_window, text='Draft complete! What would you like to do?').pack(padx=14, pady=10)

        export_btn = tk.Button(self.end_window, text='Export JSON')

        def export_json():
            if self.exported:
                return
            filename = f'draft_results_{self.draft_uid}.json'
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
            self.root.destroy()
            subprocess.Popen([sys.executable, __file__], env=os.environ.copy())

        export_btn.config(command=export_json)
        if self.exported:
            export_btn.config(state=tk.DISABLED)
        export_btn.pack(pady=5)
        tk.Button(self.end_window, text='Build 36-Card Deck', command=self.open_deckbuilder).pack(pady=5)
        tk.Button(self.end_window, text='Restart Draft', command=restart).pack(pady=5)
        tk.Button(self.end_window, text='Exit', command=self.root.quit).pack(pady=5)


if __name__ == '__main__':
    root = tk.Tk()
    root.geometry('1400x820')
    app = DraftUI(root)
    root.mainloop()
