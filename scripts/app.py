"""Tkinter control center for normal CubeForge use."""
from __future__ import annotations

import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import messagebox, ttk

from PIL import ImageTk

from .cube_definition import read_cube_titles
from .cubeforge import prepare_cube, refresh_card_database
from .fetch_card_images import fetch_card_images
from .rulesets import DEFAULT_RULESET_NAME, RULESETS, RULESET_BY_NAME
from .paths import (
    CARD_DATA_PATH,
    CARD_IMAGES_DIR,
    CUBE_LISTS,
    CUBE_PRESETS,
    DEFAULT_STUDIO_PRESET,
    ENHANCEMENT_ICONS_DIR,
    LOCAL_ENV_PATH,
    PROJECT_ROOT,
    ensure_runtime_dirs,
    load_local_env,
)

PRESET_BY_NAME = {preset['name']: preset for preset in CUBE_PRESETS}
PRESET_LABELS = {name: preset['displayName'] for name, preset in PRESET_BY_NAME.items()}
PRESET_DESCRIPTIONS = {name: preset['description'] for name, preset in PRESET_BY_NAME.items()}
RULESET_LABELS = {ruleset['name']: ruleset['displayName'] for ruleset in RULESETS}
RULESET_DESCRIPTIONS = {ruleset['name']: ruleset['description'] for ruleset in RULESETS}
UI_SEAT_CEILING = 10


class CubeForgeApp:
    """One-window launcher for drafting, metadata, images, reports, and simulation."""

    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title('CubeForge Studio')
        self.window_width = max(760, min(1100, root.winfo_screenwidth() - 40))
        self.window_height = max(560, min(820, root.winfo_screenheight() - 80))
        self.root.geometry(f'{self.window_width}x{self.window_height}')
        self.root.minsize(min(760, self.window_width), min(560, self.window_height))
        self.ui_columns = 4 if self.window_width >= 1000 else 2
        self.events: queue.Queue = queue.Queue()
        self.busy = False
        self.buttons: list[ttk.Button] = []
        load_local_env()
        ensure_runtime_dirs()
        self._build_ui()
        self.root.after(100, self._poll_events)

    def _build_ui(self):
        outer = ttk.Frame(self.root, padding=18)
        outer.pack(fill='both', expand=True)

        ttk.Label(outer, text='CubeForge Studio', font=('TkDefaultFont', 22, 'bold')).pack(anchor='w')
        ttk.Label(
            outer,
            text='Build a cube, open a draft, refresh card data, fetch art, and run balance reports from one place.',
            wraplength=self.window_width - 55,
        ).pack(anchor='w', pady=(3, 16))

        setup = ttk.LabelFrame(outer, text='Draft and cube setup', padding=12)
        setup.pack(fill='x')
        initial_preset = DEFAULT_STUDIO_PRESET or next(iter(PRESET_LABELS), '')
        self.preset = tk.StringVar(value=initial_preset)
        self.preset_label = tk.StringVar(
            value=PRESET_LABELS.get(initial_preset, 'No cube recipes found')
        )
        self.players = tk.StringVar(value='3')
        self.seed = tk.StringVar(value='')
        self.simulations = tk.StringVar(value='10')
        self.assignment_mode = tk.StringVar(value='as-designed')
        initial_ruleset = DEFAULT_RULESET_NAME
        initial_ruleset_data = RULESET_BY_NAME.get(initial_ruleset, {})
        self.ruleset = tk.StringVar(value=initial_ruleset)
        self.ruleset_label = tk.StringVar(
            value=RULESET_LABELS.get(initial_ruleset, 'No rulesets found')
        )
        self.pack_size = tk.StringVar(value=str(initial_ruleset_data.get('packSize', 10)))
        self.num_packs = tk.StringVar(value=str(initial_ruleset_data.get('numPacks', 6)))
        self.fill_tokens = tk.BooleanVar(
            value=bool(initial_ruleset_data.get('fillPodWithTokens', True))
        )

        ttk.Label(setup, text='Cube list').grid(row=0, column=0, sticky='w', padx=(0, 8), pady=5)
        preset_box = ttk.Combobox(
            setup,
            textvariable=self.preset_label,
            values=list(PRESET_LABELS.values()),
            state='readonly' if PRESET_LABELS else 'disabled',
            width=26,
        )
        preset_box.grid(row=0, column=1, sticky='w', pady=5)
        preset_box.bind('<<ComboboxSelected>>', self._preset_changed)
        self.preset_description = ttk.Label(
            setup,
            text=PRESET_DESCRIPTIONS.get(initial_preset, 'Add a matching .txt recipe in data/cubes/.')
        )
        self.preset_description.grid(row=0, column=2, columnspan=3, sticky='w', padx=12)

        ttk.Label(setup, text='Draft ruleset').grid(row=1, column=0, sticky='w', padx=(0, 8), pady=5)
        ruleset_box = ttk.Combobox(
            setup,
            textvariable=self.ruleset_label,
            values=list(RULESET_LABELS.values()),
            state='readonly' if RULESET_LABELS else 'disabled',
            width=26,
        )
        ruleset_box.grid(row=1, column=1, sticky='w', pady=5)
        ruleset_box.bind('<<ComboboxSelected>>', self._ruleset_changed)
        self.ruleset_description = ttk.Label(
            setup,
            text=RULESET_DESCRIPTIONS.get(
                initial_ruleset,
                'Add a draft ruleset in data/rulesets.json.',
            ),
        )
        self.ruleset_description.grid(row=1, column=2, columnspan=3, sticky='w', padx=12)

        ttk.Label(setup, text='Players').grid(row=2, column=0, sticky='w', padx=(0, 8), pady=5)
        self.players_spinbox = ttk.Spinbox(
            setup,
            from_=2,
            to=self._ruleset_seat_ceiling(),
            textvariable=self.players,
            width=7,
        )
        self.players_spinbox.grid(row=2, column=1, sticky='w', pady=5)
        ttk.Label(setup, text='Seed (optional)').grid(row=2, column=2, sticky='e', padx=8, pady=5)
        ttk.Entry(setup, textvariable=self.seed, width=13).grid(row=2, column=3, sticky='w', pady=5)

        self._pack_shape_widgets = [
            ttk.Label(setup, text='Cards per pack'),
            ttk.Spinbox(setup, from_=1, to=20, textvariable=self.pack_size, width=7),
            ttk.Label(setup, text='Packs per player'),
            ttk.Spinbox(setup, from_=1, to=12, textvariable=self.num_packs, width=7),
        ]
        self._pack_shape_widgets[0].grid(row=3, column=0, sticky='w', padx=(0, 8), pady=5)
        self._pack_shape_widgets[1].grid(row=3, column=1, sticky='w', pady=5)
        self._pack_shape_widgets[2].grid(row=3, column=2, sticky='e', padx=8, pady=5)
        self._pack_shape_widgets[3].grid(row=3, column=3, sticky='w', pady=5)
        self._fill_widgets = [
            ttk.Label(setup, text='Deck export'),
            ttk.Checkbutton(setup, text='Fill decks with tokens', variable=self.fill_tokens),
            ttk.Label(
                setup,
                text=(
                    'Pack structure and token filler follow the selected ruleset. Choose Custom '
                    'in the ruleset list to set cards per pack, packs per player, and token '
                    'filler yourself — an empty seat cap means the cube size dictates the '
                    'maximum number of players.'
                ),
                wraplength=self.window_width - 75,
                justify='left',
            ),
        ]
        self._fill_widgets[0].grid(row=4, column=0, sticky='w', padx=(0, 8), pady=5)
        self._fill_widgets[1].grid(row=4, column=1, sticky='w', pady=5)
        self._fill_widgets[2].grid(row=4, column=2, columnspan=3, sticky='w', padx=8)
        if initial_ruleset != 'custom':
            self._set_pack_fields_visible(False)

        ttk.Label(setup, text='Simulation drafts').grid(row=5, column=0, sticky='w', padx=(0, 8), pady=5)
        ttk.Spinbox(setup, from_=1, to=1000, textvariable=self.simulations, width=7).grid(row=5, column=1, sticky='w', pady=5)
        ttk.Label(setup, text='Variable-component assignments').grid(
            row=6, column=0, sticky='nw', padx=(0, 8), pady=(7, 2)
        )
        mode_frame = ttk.Frame(setup)
        mode_frame.grid(row=6, column=1, columnspan=3, sticky='w', pady=(7, 2))
        ttk.Radiobutton(
            mode_frame,
            text='As designed',
            value='as-designed',
            variable=self.assignment_mode,
        ).pack(side='left', padx=(0, 14))
        ttk.Radiobutton(
            mode_frame,
            text='Randomized',
            value='randomized',
            variable=self.assignment_mode,
        ).pack(side='left')
        ttk.Label(
            setup,
            text=(
                'As designed honors recipe House=…, Enh.*=…, Enh.House=…, and GiganticSupport=… annotations; '
                'unassigned components use their normal seeded defaults. Randomized mode rerolls all variable '
                'components from the seed. House Enhancement rate is set in the recipe.'
            ),
            wraplength=self.window_width - 75,
            justify='left',
        ).grid(row=7, column=0, columnspan=4, sticky='w', pady=(0, 4))

        actions = ttk.LabelFrame(outer, text='Run CubeForge', padding=12)
        actions.pack(fill='x', pady=(12, 0))
        action_items = (
            ('Generate cube', self._generate_cube),
            ('Generate and play draft', self._generate_and_play),
            ('Generate stats report', self._generate_stats),
            ('Simulate bot drafts', self._simulate),
        )
        for index, (label, callback) in enumerate(action_items):
            row, column = divmod(index, self.ui_columns)
            self._button(actions, label, callback).grid(row=row, column=column, padx=5, pady=5, sticky='ew')
        for column in range(self.ui_columns):
            actions.columnconfigure(column, weight=1)
        action_rows = (len(action_items) + self.ui_columns - 1) // self.ui_columns
        self._button(actions, 'View samples: oversized, linked, enhancement sources', self._show_sample_cards).grid(
            row=action_rows, column=0, columnspan=self.ui_columns, padx=5, pady=(8, 3), sticky='ew'
        )

        data_tools = ttk.LabelFrame(outer, text='Card data and artwork', padding=12)
        data_tools.pack(fill='x', pady=(12, 0))
        data_items = (
            ('Update card metadata (requires API key)', self._update_metadata),
            ('Fetch missing images for this cube', self._update_selected_images),
            ('Fetch every missing card image', self._update_all_images),
            ('Create local .env config', self._create_env),
        )
        for index, (label, callback) in enumerate(data_items):
            row, column = divmod(index, self.ui_columns)
            self._button(data_tools, label, callback).grid(row=row, column=column, padx=5, pady=5, sticky='ew')
        for column in range(self.ui_columns):
            data_tools.columnconfigure(column, weight=1)

        ttk.Label(
            outer,
            text=(
                'Card metadata is bundled in data/cards.json, so ordinary use is offline and needs no API key. '
                'Only the explicit “Update card metadata” action needs DOK_API_KEY in .env. '
                'Image fetching uses the URLs already in cards.json and skips existing image files. '
                'Ordinary linked packages require explicit mappings in data/linked_cards.json; links are not inferred. '
                'Cube-specific Gigantic support pools and per-copy assignments are declared in each cube recipe; randomized mode rerolls supports from that pool. '
                'Card-data credit: Decks of KeyForge (https://decksofkeyforge.com/). Ghost Galaxy (https://keyforging.com/) owns the KeyForge IP. This is an unofficial fan project, not affiliated with or endorsed by either.'
            ),
            wraplength=self.window_width - 55,
            justify='left',
        ).pack(anchor='w', pady=(10, 10))

        log_frame = ttk.LabelFrame(outer, text='Activity', padding=8)
        log_frame.pack(fill='both', expand=True)
        self.log_view = tk.Text(log_frame, height=13, wrap='word', state='disabled')
        scroll = ttk.Scrollbar(log_frame, orient='vertical', command=self.log_view.yview)
        self.log_view.configure(yscrollcommand=scroll.set)
        self.log_view.pack(side='left', fill='both', expand=True)
        scroll.pack(side='right', fill='y')
        self.progress_text = tk.StringVar(value='Ready')
        ttk.Label(outer, textvariable=self.progress_text, anchor='w').pack(fill='x', pady=(7, 2))
        self.progressbar = ttk.Progressbar(outer, mode='determinate', maximum=1, value=0)
        self.progressbar.pack(fill='x')
        self.status = tk.StringVar(value=f'Ready · metadata: {CARD_DATA_PATH.relative_to(PROJECT_ROOT)}')
        ttk.Label(outer, textvariable=self.status, anchor='w').pack(fill='x', pady=(5, 0))
        self._log('Ready. Choose a cube list and use the actions above.')

    def _button(self, parent, text, command) -> ttk.Button:
        button = ttk.Button(parent, text=text, command=command)
        self.buttons.append(button)
        return button

    def _preset_changed(self, _event=None):
        label = self.preset_label.get()
        fallback = DEFAULT_STUDIO_PRESET or next(iter(PRESET_LABELS), '')
        key = next((preset for preset, description in PRESET_LABELS.items() if description == label), fallback)
        self.preset.set(key)
        self.preset_description.configure(
            text=PRESET_DESCRIPTIONS.get(key, 'Add a matching .txt recipe in data/cubes/.')
        )

    def _ruleset_seat_ceiling(self) -> int:
        """UI seat ceiling: the ruleset cap when stored, otherwise the classic 10."""
        ruleset = RULESET_BY_NAME.get(self.ruleset.get(), {})
        cap = ruleset.get('maxPlayers')
        return int(cap) if cap else UI_SEAT_CEILING

    def _set_pack_fields_visible(self, visible: bool) -> None:
        """Show the pack/token inputs only for the Custom ruleset."""
        for widget in (*self._pack_shape_widgets, *self._fill_widgets):
            if visible:
                widget.grid()
            else:
                widget.grid_remove()

    def _ruleset_changed(self, _event=None):
        label = self.ruleset_label.get()
        fallback = DEFAULT_RULESET_NAME
        key = next(
            (name for name, display in RULESET_LABELS.items() if display == label),
            fallback,
        )
        self.ruleset.set(key)
        ruleset = RULESET_BY_NAME.get(key, {})
        self.ruleset_description.configure(
            text=RULESET_DESCRIPTIONS.get(key, 'Add a draft ruleset in data/rulesets.json.')
        )
        if key == 'custom':
            # Keep whatever pack shape is currently set so Custom starts from the
            # previously selected ruleset's values, then reveal the inputs.
            self._set_pack_fields_visible(True)
        else:
            self.pack_size.set(str(ruleset.get('packSize', 10)))
            self.num_packs.set(str(ruleset.get('numPacks', 6)))
            self.fill_tokens.set(bool(ruleset.get('fillPodWithTokens', True)))
            self._set_pack_fields_visible(False)
        self.players_spinbox.configure(to=self._ruleset_seat_ceiling())

    def _show_sample_cards(self):
        from .sample_cards import build_sample_previews

        window = tk.Toplevel(self.root)
        window.title('CubeForge — Sample Mechanics')
        sample_width = max(680, min(780, window.winfo_screenwidth() - 40))
        sample_height = max(520, min(620, window.winfo_screenheight() - 80))
        window.geometry(f'{sample_width}x{sample_height}')
        window.minsize(min(700, sample_width), min(520, sample_height))
        ttk.Label(
            window,
            text='Examples use bundled card art and the same enhancement overlays as a live draft. '
                 'Pips use project icon assets; no text is painted over icons.',
            wraplength=sample_width - 40,
            justify='left',
        ).pack(anchor='w', padx=16, pady=(14, 8))

        gallery = ttk.Frame(window, padding=(12, 4, 12, 12))
        gallery.pack(fill='both', expand=True)
        gallery.columnconfigure(0, weight=1)
        gallery.columnconfigure(1, weight=1)
        window.sample_images = []
        card_width = min(165, max(112, int((sample_height - 155) / 2 / 1.4)))
        preview_size = (card_width, round(card_width * 1.4))
        for index, (caption, image) in enumerate(build_sample_previews(card_size=preview_size)):
            row, column = divmod(index, 2)
            tile = ttk.LabelFrame(gallery, text=caption, padding=8)
            tile.grid(row=row, column=column, padx=8, pady=8, sticky='nsew')
            photo = ImageTk.PhotoImage(image)
            window.sample_images.append(photo)
            ttk.Label(tile, image=photo).pack(anchor='center')

    def _log(self, message: str):
        self.log_view.configure(state='normal')
        self.log_view.insert('end', message.rstrip() + '\n')
        self.log_view.see('end')
        self.log_view.configure(state='disabled')

    def _snapshot_settings(self) -> dict:
        key = self.preset.get()
        if key not in CUBE_LISTS:
            raise ValueError('No available cube recipe was found in data/cubes/.')
        try:
            players = int(self.players.get())
        except ValueError as exc:
            raise ValueError('Players must be a whole number.') from exc
        seed_text = self.seed.get().strip()
        try:
            seed = int(seed_text) if seed_text else None
        except ValueError as exc:
            raise ValueError('Seed must be a whole number or left blank.') from exc
        try:
            pack_size = int(self.pack_size.get())
        except ValueError as exc:
            raise ValueError('Cards per pack must be a whole number.') from exc
        if pack_size < 1:
            raise ValueError('Cards per pack must be at least 1.')
        try:
            num_packs = int(self.num_packs.get())
        except ValueError as exc:
            raise ValueError('Packs per player must be a whole number.') from exc
        if num_packs < 1:
            raise ValueError('Packs per player must be at least 1.')
        return {
            'preset': key,
            'players': players,
            'seed': seed,
            'assignment_mode': self.assignment_mode.get(),
            'ruleset': self.ruleset.get(),
            'pack_size': pack_size,
            'num_packs': num_packs,
            'fill_pod_with_tokens': bool(self.fill_tokens.get()),
        }

    def _settings_or_error(self) -> dict | None:
        try:
            return self._snapshot_settings()
        except ValueError as exc:
            messagebox.showerror('Invalid setup', str(exc), parent=self.root)
            return None

    def _start_job(self, label: str, task, success_message: str | None = None):
        if self.busy:
            messagebox.showinfo('CubeForge is busy', 'Please wait for the current task to finish.', parent=self.root)
            return
        self.busy = True
        self.status.set(f'Working: {label}…')
        self.progressbar.configure(maximum=1, value=0)
        self.progress_text.set('Working…')
        self._log(f'▶ {label}')
        for button in self.buttons:
            button.state(['disabled'])

        def worker():
            try:
                result = task()
                self.events.put(('success', label, result, success_message))
            except Exception as exc:
                self.events.put(('error', label, exc, None))

        threading.Thread(target=worker, name='CubeForge task', daemon=True).start()

    def _poll_events(self):
        try:
            while True:
                kind, label, payload, success_message = self.events.get_nowait()
                if kind == 'progress':
                    current, total, title = payload
                    self.progressbar.configure(maximum=max(1, total), value=current)
                    self.progress_text.set(
                        f'Checking image {current:,} of {total:,}'
                        + (f' · {title}' if title else '')
                    )
                    self.status.set(f'Working: {label} · {current:,}/{total:,}')
                    continue

                self.busy = False
                for button in self.buttons:
                    button.state(['!disabled'])
                if kind == 'success':
                    message = success_message or str(payload)
                    self.status.set(f'Completed: {label}')
                    self.progress_text.set(f'Complete · {message}')
                    self._log(f'✓ {label}: {message}')
                else:
                    self.status.set(f'Failed: {label}')
                    self.progress_text.set('Failed')
                    self._log(f'✗ {label}: {payload}')
                    messagebox.showerror(label, str(payload), parent=self.root)
        except queue.Empty:
            pass
        self.root.after(100, self._poll_events)

    def _generate_cube(self):
        settings = self._settings_or_error()
        if settings is None:
            return
        self._start_job(
            'Generate cube',
            lambda: prepare_cube(**settings),
            'Cube table, CSV, and log are ready under output/ and logs/.',
        )

    def _generate_and_play(self):
        settings = self._settings_or_error()
        if settings is None:
            return

        def task():
            result = prepare_cube(**settings)
            env = os.environ.copy()
            env.update({
                'CUBEFORGE_CUBE_PATH': str(result['output']),
                'CUBEFORGE_CARDS_JSON': str(CARD_DATA_PATH),
                'CUBEFORGE_CARDS_DIR': str(CARD_IMAGES_DIR),
                'CUBEFORGE_ICONS_DIR': str(ENHANCEMENT_ICONS_DIR),
                'CUBEFORGE_NUM_PLAYERS': str(settings['players']),
                'CUBEFORGE_LOG_DIR': str(PROJECT_ROOT / 'logs'),
                'CUBEFORGE_PRESET': str(settings['preset']),
                'CUBEFORGE_ASSIGNMENT_MODE': settings['assignment_mode'],
                'CUBEFORGE_RULESET': str(settings['ruleset']),
                'CUBEFORGE_PACK_SIZE': str(settings['pack_size']),
                'CUBEFORGE_NUM_PACKS': str(settings['num_packs']),
                'CUBEFORGE_FILL_POD_WITH_TOKENS': (
                    '1' if settings['fill_pod_with_tokens'] else '0'
                ),
                'CUBEFORGE_MAX_PLAYERS': str(result['max_players']),
            })
            if settings['seed'] is not None:
                env['CUBEFORGE_SEED'] = str(settings['seed'])
            else:
                env.pop('CUBEFORGE_SEED', None)
            subprocess.Popen([sys.executable, '-m', 'scripts.draft_ui'], cwd=PROJECT_ROOT, env=env)
            icon_count = sum(result.get('diagnostics', {}).get('enh_assigned', {}).values())
            support_note = ''
            if result['gigantic_support_pool']:
                support_note = (
                    ' Recipe-pinned Gigantic supports are honored; unpinned copies use seeded fallbacks.'
                    if result['manual_gigantic_supports'] else
                    ' Gigantic supports are selected with replacement from the recipe pool.'
                )
            house_pip_count = result['diagnostics']['house_enhancements_assigned']
            return (
                f"Draft window opened with {result['pool_size']} card copies from "
                f"{result['output'].name} ({settings['assignment_mode']} mode); "
                f"{icon_count} standard bonus icons and {house_pip_count} House Enhancements were assigned."
                + support_note
            )

        self._start_job('Generate and play draft', task)

    def _generate_stats(self):
        settings = self._settings_or_error()
        if settings is None:
            return
        self._start_job(
            'Generate CubeStats report',
            lambda: prepare_cube(**settings, stats=True),
            'Balance charts and Markdown/JSON reports are ready under output/reports/.',
        )

    def _simulate(self):
        settings = self._settings_or_error()
        if settings is None:
            return
        try:
            count = int(self.simulations.get())
        except ValueError:
            messagebox.showerror('Invalid simulation count', 'Enter a whole number of draft simulations.', parent=self.root)
            return
        if count < 1:
            messagebox.showerror('Invalid simulation count', 'Run at least one draft simulation.', parent=self.root)
            return
        self._start_job(
            f'Simulate {count} bot drafts',
            lambda: prepare_cube(**settings, stats=True, simulate=count),
            f'{count} bot drafts completed; metrics and reports are under output/reports/.',
        )

    def _update_metadata(self):
        def task():
            count = refresh_card_database(CARD_DATA_PATH)
            return f'Refreshed {count} card records in data/cards.json.'
        self._start_job('Update card metadata', task)

    def _image_progress_callback(self, job_label: str):
        """Forward worker-thread image progress to the Tk event loop."""
        def report(current: int, total: int, title: str):
            self.events.put(('progress', job_label, (current, total, title), None))
        return report

    def _update_selected_images(self):
        preset = self.preset.get()
        list_path = CUBE_LISTS[preset]
        titles = read_cube_titles(list_path, CARD_DATA_PATH)
        job_label = f'Fetch missing images for {PRESET_LABELS[preset]}'

        def task():
            report = fetch_card_images(
                CARD_DATA_PATH,
                CARD_IMAGES_DIR,
                titles=titles,
                progress=self._image_progress_callback(job_label),
            )
            return (
                f"checked {report['considered']}; downloaded {report['downloaded']}; "
                f"skipped existing {report['skipped_existing']}; failed {report['failed']}"
            )
        self._start_job(job_label, task)

    def _update_all_images(self):
        if not messagebox.askyesno(
            'Fetch all card images?',
            'This checks every title in data/cards.json and may download many image files. Existing images are skipped. Continue?',
            parent=self.root,
        ):
            return
        job_label = 'Fetch all missing card images'

        def task():
            report = fetch_card_images(
                CARD_DATA_PATH,
                CARD_IMAGES_DIR,
                titles=None,
                progress=self._image_progress_callback(job_label),
            )
            return (
                f"checked {report['considered']}; downloaded {report['downloaded']}; "
                f"skipped existing {report['skipped_existing']}; failed {report['failed']}"
            )
        self._start_job(job_label, task)

    def _create_env(self):
        template = PROJECT_ROOT / '.env.example'
        if not template.is_file():
            messagebox.showerror('Missing template', f'Cannot find {template}', parent=self.root)
            return
        if LOCAL_ENV_PATH.exists():
            messagebox.showinfo('Config already exists', f'{LOCAL_ENV_PATH} already exists. Edit that file to update your local settings.', parent=self.root)
            return
        LOCAL_ENV_PATH.write_text(template.read_text(encoding='utf-8'), encoding='utf-8')
        messagebox.showinfo(
            'Local config created',
            f'Created {LOCAL_ENV_PATH}. Add DOK_API_KEY there only if you want to refresh metadata; ordinary cube use does not need a key.',
            parent=self.root,
        )


def launch_app() -> None:
    load_local_env()
    root = tk.Tk()
    CubeForgeApp(root)
    root.mainloop()
