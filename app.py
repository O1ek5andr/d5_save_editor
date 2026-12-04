from __future__ import annotations

import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk
from typing import Callable

from .itemcatalog import (
    EQUIPMENT_TYPE_NAMES,
    ItemCatalogEntry,
    parse_item_catalog,
    parse_text_item_catalog,
)
from .savefile import (
    EQUIPMENT_COUNT,
    INNOCENCE_WAREHOUSE_COUNT,
    MAX_EQUIPMENT_LEVEL,
    MAX_EQUIPMENT_RARITY,
    MAX_EQUIPMENT_RANK,
    MAX_EQUIPMENT_POP_CAPACITY,
    MAX_LEVEL,
    MAX_STAT_INNOCENT_LEVEL,
    MAX_UNIT_STAT_VALUE,
    BATCH_INNOCENT_TYPES,
    UNIT_MOVEMENT_STAT_NAMES,
    UNIT_STAT_NAMES,
    WEAPON_COUNT,
    SaveDocument,
    equipment_rarity_label,
)


class SaveEditor:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Disgaea 5 Complete Save Editor")
        self.root.minsize(860, 620)

        self.document: SaveDocument | None = None
        self.unit_slots: list[int] = []
        self.selected_slot: int | None = None

        self.path_text = tk.StringVar(value="Open a Save_###.sav or AutoSave.sav file")
        self.header_text = tk.StringVar(value="")
        self.hl_value = tk.StringVar()
        self.item_points_value = tk.StringVar()
        self.unit_level_value = tk.StringVar()
        self.unit_mana_value = tk.StringVar()
        self.class_value = tk.StringVar()
        self.status_text = tk.StringVar(value="No save loaded")

        self.unit_stat_vars: list[tk.StringVar] = []
        self.unit_extract_stat_vars: list[tk.StringVar] = []
        self.unit_calculated_stat_vars: list[tk.StringVar] = []
        self.unit_current_hp_value = tk.StringVar()
        self.unit_current_sp_value = tk.StringVar()
        self.unit_movement_vars: list[
            tuple[tk.StringVar, tk.StringVar]
        ] = []
        self.unit_attack_range_value = tk.StringVar()
        self.weapon_vars: list[tuple[tk.StringVar, tk.StringVar]] = []
        self.equipment_name_vars: list[tk.StringVar] = []
        self.equipment_vars: list[
            tuple[tk.StringVar, tk.StringVar, tk.StringVar, tk.StringVar]
        ] = []
        self.equipment_rarity_vars: list[tk.StringVar] = []
        self.equipment_rarity_label_vars: list[tk.StringVar] = []
        self.equipment_pop_vars: list[tk.StringVar] = []
        self.item_catalog: tuple[ItemCatalogEntry, ...] | None = None
        self.item_catalog_path: Path | None = None
        self.item_catalog_by_id: dict[int, ItemCatalogEntry] = {}

        self._build_ui()
        self.root.state("zoomed")

    def _build_ui(self) -> None:
        menu_bar = tk.Menu(self.root)
        file_menu = tk.Menu(menu_bar, tearoff=False)
        file_menu.add_command(
            label="Open save...",
            command=self.open_save,
            accelerator="Ctrl+O",
        )
        file_menu.add_command(
            label="Save as new slot...",
            command=self.save_copy,
            accelerator="Ctrl+Shift+S",
        )
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self.root.destroy)
        menu_bar.add_cascade(label="File", menu=file_menu)

        tools_menu = tk.Menu(menu_bar, tearoff=False)
        for label, command, accelerator in (
            (
                "Subdue equipped residents...",
                self.subdue_all_equipped_residents,
                "Ctrl+Shift+U",
            ),
            ("Set all equipped levels...", self.set_all_equipment_levels, "Ctrl+E"),
            (
                "Set all equipped rarity...",
                self.set_all_equipment_rarities,
                "Ctrl+R",
            ),
            (
                "Set all equipped POP...",
                self.set_all_equipment_pop_capacities,
                "Ctrl+P",
            ),
            ("Item Bag...", self.open_item_bag, "Ctrl+B"),
            ("Set all character levels...", self.set_all_character_levels, "Ctrl+L"),
            (
                "Max stats for selected...",
                self.max_selected_character_parameters,
                "Ctrl+M",
            ),
            (
                "Max stats for all...",
                self.max_all_character_parameters,
                "Ctrl+Shift+M",
            ),
            ("Innocence Warehouse...", self.open_innocence_warehouse, "Ctrl+I"),
        ):
            tools_menu.add_command(
                label=label,
                command=command,
                accelerator=accelerator,
            )
        menu_bar.add_cascade(label="Tools", menu=tools_menu)

        help_menu = tk.Menu(menu_bar, tearoff=False)
        help_menu.add_command(label="About...", command=self.show_about)
        menu_bar.add_cascade(label="Help", menu=help_menu)
        self.root.configure(menu=menu_bar)

        self._bind_hotkey("<Control-o>", self.open_save)
        self._bind_hotkey("<Control-Shift-s>", self.save_copy)
        self._bind_hotkey("<Control-Shift-u>", self.subdue_all_equipped_residents)
        self._bind_hotkey("<Control-e>", self.set_all_equipment_levels)
        self._bind_hotkey("<Control-r>", self.set_all_equipment_rarities)
        self._bind_hotkey("<Control-p>", self.set_all_equipment_pop_capacities)
        self._bind_hotkey("<Control-b>", self.open_item_bag)
        self._bind_hotkey("<Control-l>", self.set_all_character_levels)
        self._bind_hotkey("<Control-m>", self.max_selected_character_parameters)
        self._bind_hotkey("<Control-Shift-m>", self.max_all_character_parameters)
        self._bind_hotkey("<Control-i>", self.open_innocence_warehouse)

        top = ttk.Frame(self.root, padding=10)
        top.pack(fill="x")
        ttk.Button(top, text="Open", command=self.open_save).pack(side="left")
        ttk.Button(top, text="Save copy", command=self.save_copy).pack(
            side="left", padx=(8, 0)
        )
        ttk.Label(top, textvariable=self.status_text).pack(side="right")

        ttk.Label(self.root, textvariable=self.path_text, padding=(12, 0)).pack(
            anchor="w"
        )
        ttk.Label(
            self.root,
            textvariable=self.header_text,
            padding=(12, 4, 12, 8),
        ).pack(anchor="w")

        resources = ttk.LabelFrame(self.root, text="Resources", padding=8)
        resources.pack(fill="x", padx=10, pady=(0, 8))
        ttk.Label(resources, text="HL").grid(row=0, column=0, sticky="w")
        hl_entry = ttk.Entry(resources, textvariable=self.hl_value, width=22)
        hl_entry.grid(row=0, column=1, padx=(6, 14))
        self._bind_field_commit(hl_entry, self._commit_hl)
        ttk.Label(resources, text="Item Points").grid(row=0, column=2, sticky="w")
        points_entry = ttk.Entry(
            resources, textvariable=self.item_points_value, width=14
        )
        points_entry.grid(row=0, column=3, padx=6)
        self._bind_field_commit(points_entry, self._commit_item_points)

        body = ttk.Frame(self.root, padding=(10, 0, 10, 8))
        body.pack(fill="both", expand=True)
        body.columnconfigure(1, weight=1)
        body.rowconfigure(0, weight=1)

        roster = ttk.LabelFrame(body, text="Army and reserve", padding=6)
        roster.grid(row=0, column=0, sticky="nsw")
        roster.rowconfigure(0, weight=1)
        self.unit_list = tk.Listbox(roster, width=30, height=22, exportselection=False)
        self.unit_list.grid(row=0, column=0, sticky="ns")
        scrollbar = ttk.Scrollbar(roster, orient="vertical", command=self.unit_list.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.unit_list.configure(yscrollcommand=scrollbar.set)
        self.unit_list.bind("<<ListboxSelect>>", self.on_unit_selected)

        editor = ttk.Notebook(body)
        editor.grid(row=0, column=1, sticky="nsew", padx=(10, 0))
        character_page = ttk.Frame(editor, padding=6)
        equipment_page = ttk.Frame(editor, padding=6)
        editor.add(character_page, text="Character")
        editor.add(equipment_page, text="Equipment")
        character_page.columnconfigure(0, weight=1)
        equipment_page.columnconfigure(0, weight=1)

        character = ttk.LabelFrame(
            character_page, text="Character and saved stats", padding=8
        )
        character.grid(row=0, column=0, sticky="ew")
        ttk.Label(character, text="Level").grid(row=0, column=0, sticky="w")
        level_entry = ttk.Entry(
            character, textvariable=self.unit_level_value, width=10
        )
        level_entry.grid(row=0, column=1, padx=(6, 14))
        self._bind_character_field(level_entry)
        ttk.Label(character, text="Mana").grid(row=0, column=2, sticky="w")
        mana_entry = ttk.Entry(
            character, textvariable=self.unit_mana_value, width=16
        )
        mana_entry.grid(row=0, column=3, padx=(6, 14))
        self._bind_character_field(mana_entry)
        ttk.Label(character, text="Class ID").grid(row=0, column=4, sticky="w")
        ttk.Label(character, textvariable=self.class_value).grid(
            row=0, column=5, padx=6, sticky="w"
        )
        ttk.Button(
            character,
            text="Max stats...",
            command=self.max_selected_character_parameters,
        ).grid(row=0, column=6, padx=(8, 0))
        for column, name, variable in (
            (7, "Current HP", self.unit_current_hp_value),
            (9, "Current SP", self.unit_current_sp_value),
        ):
            ttk.Label(character, text=name).grid(
                row=0, column=column, sticky="w", padx=(8, 4)
            )
            current_entry = ttk.Entry(character, textvariable=variable, width=14)
            current_entry.grid(row=0, column=column + 1, sticky="w")
            self._bind_character_field(current_entry)
        ttk.Button(
            roster,
            text="Max stats for all...",
            command=self.max_all_character_parameters,
        ).grid(row=1, column=0, columnspan=2, sticky="ew", pady=(6, 0))

        for column in range(2):
            label_column = column * 4
            for offset, heading in enumerate(
                ("Stat", "Base", "Extract bonus", "Calculated (saved)")
            ):
                ttk.Label(character, text=heading).grid(
                    row=1, column=label_column + offset, sticky="w", padx=(0, 6)
                )
        for index, name in enumerate(UNIT_STAT_NAMES):
            row, column = divmod(index, 2)
            row += 2
            label_column = column * 4
            value = tk.StringVar()
            extract_value = tk.StringVar()
            calculated_value = tk.StringVar()
            self.unit_stat_vars.append(value)
            self.unit_extract_stat_vars.append(extract_value)
            self.unit_calculated_stat_vars.append(calculated_value)
            ttk.Label(character, text=name).grid(
                row=row, column=label_column, sticky="w", padx=(0, 4), pady=1
            )
            stat_entry = ttk.Entry(character, textvariable=value, width=14)
            stat_entry.grid(
                row=row, column=label_column + 1, sticky="w", padx=(0, 18), pady=1
            )
            self._bind_character_field(stat_entry)
            extract_entry = ttk.Entry(
                character, textvariable=extract_value, width=14
            )
            extract_entry.grid(
                row=row, column=label_column + 2, sticky="w", padx=(0, 18), pady=1
            )
            self._bind_character_field(extract_entry)
            ttk.Entry(
                character,
                textvariable=calculated_value,
                width=14,
                state="readonly",
            ).grid(
                row=row, column=label_column + 3, sticky="w", padx=(0, 18), pady=1
            )

        movement = ttk.LabelFrame(
            character_page, text="Movement and combat", padding=8
        )
        movement.grid(row=1, column=0, sticky="ew", pady=(4, 0))
        for column, heading in enumerate(("Stat", "Base", "Effective")):
            ttk.Label(movement, text=heading).grid(
                row=0, column=column, sticky="w", padx=(0, 10)
            )
        for index, name in enumerate(UNIT_MOVEMENT_STAT_NAMES, start=1):
            base_value = tk.StringVar()
            effective_value = tk.StringVar()
            self.unit_movement_vars.append((base_value, effective_value))
            ttk.Label(movement, text=name).grid(
                row=index, column=0, sticky="w", padx=(0, 10), pady=1
            )
            for column, variable in (
                (1, base_value),
                (2, effective_value),
            ):
                entry = ttk.Entry(movement, textvariable=variable, width=8)
                entry.grid(
                    row=index, column=column, sticky="w", padx=(0, 12), pady=1
                )
                self._bind_character_field(entry)

        range_row = len(UNIT_MOVEMENT_STAT_NAMES) + 1
        ttk.Label(movement, text="Attack range (no weapon bonus)").grid(
            row=range_row, column=0, sticky="w", padx=(0, 10), pady=1
        )
        attack_range_entry = ttk.Entry(
            movement, textvariable=self.unit_attack_range_value, width=8
        )
        attack_range_entry.grid(
            row=range_row, column=2, sticky="w", padx=(0, 12), pady=1
        )
        self._bind_character_field(attack_range_entry)

        weapons = ttk.LabelFrame(character_page, text="Weapon mastery", padding=8)
        weapons.grid(row=2, column=0, sticky="ew", pady=(4, 0))
        for column, heading in enumerate(
            ("Type", "Level", "Aptitude", "Type", "Level", "Aptitude")
        ):
            ttk.Label(weapons, text=heading).grid(
                row=0, column=column, sticky="w", padx=(0, 6)
            )
        for index in range(WEAPON_COUNT):
            level = tk.StringVar()
            aptitude = tk.StringVar()
            self.weapon_vars.append((level, aptitude))
            row = index % (WEAPON_COUNT // 2) + 1
            column = (index // (WEAPON_COUNT // 2)) * 3
            ttk.Label(weapons, text=f"Weapon {index + 1}").grid(
                row=row, column=column, sticky="w", pady=1, padx=(0, 6)
            )
            level_entry = ttk.Entry(weapons, textvariable=level, width=8)
            level_entry.grid(
                row=row, column=column + 1, sticky="w", pady=1, padx=(0, 8)
            )
            self._bind_character_field(level_entry)
            aptitude_entry = ttk.Entry(weapons, textvariable=aptitude, width=8)
            aptitude_entry.grid(
                row=row, column=column + 2, sticky="w", pady=1, padx=(0, 8)
            )
            self._bind_character_field(aptitude_entry)

        equipment = ttk.LabelFrame(equipment_page, text="Equipped items", padding=8)
        equipment.grid(row=0, column=0, sticky="ew")
        ttk.Label(equipment, text="Slot").grid(row=0, column=0, sticky="w")
        ttk.Label(equipment, text="Item name").grid(row=0, column=1, sticky="w")
        ttk.Label(equipment, text="Internal item ID").grid(
            row=0, column=2, sticky="w"
        )
        ttk.Label(equipment, text="Level (0–9999)").grid(
            row=0, column=3, sticky="w"
        )
        ttk.Label(equipment, text="Type").grid(row=0, column=4, sticky="w")
        ttk.Label(
            equipment, text=f"Rank (0–{MAX_EQUIPMENT_RANK})"
        ).grid(row=0, column=5, sticky="w")
        ttk.Label(
            equipment, text=f"Rare (0–{MAX_EQUIPMENT_RARITY})"
        ).grid(row=0, column=6, sticky="w")
        ttk.Label(equipment, text="Class").grid(row=0, column=7, sticky="w")
        ttk.Label(
            equipment, text=f"POP (0-{MAX_EQUIPMENT_POP_CAPACITY})"
        ).grid(row=0, column=8, sticky="w")
        for index in range(EQUIPMENT_COUNT):
            item_id = tk.StringVar()
            item_level = tk.StringVar()
            item_type = tk.StringVar()
            rank = tk.StringVar()
            item_name = tk.StringVar()
            rarity = tk.StringVar()
            rarity_label = tk.StringVar()
            pop_capacity = tk.StringVar()
            self.equipment_name_vars.append(item_name)
            self.equipment_vars.append((item_id, item_level, item_type, rank))
            self.equipment_rarity_vars.append(rarity)
            self.equipment_rarity_label_vars.append(rarity_label)
            self.equipment_pop_vars.append(pop_capacity)
            ttk.Label(equipment, text=f"Item {index + 1}").grid(
                row=index + 1, column=0, sticky="w", pady=1
            )
            ttk.Entry(
                equipment,
                textvariable=item_name,
                width=24,
                state="readonly",
            ).grid(row=index + 1, column=1, sticky="w", pady=1, padx=(0, 6))
            item_id_entry = ttk.Entry(equipment, textvariable=item_id, width=9)
            item_id_entry.grid(row=index + 1, column=2, sticky="w", pady=1)
            self._bind_character_field(item_id_entry)
            item_id.trace_add(
                "write",
                lambda *_args, item_index=index: self._update_equipment_rarity_label(
                    item_index
                ),
            )
            item_level_entry = ttk.Entry(
                equipment, textvariable=item_level, width=6
            )
            item_level_entry.grid(row=index + 1, column=3, sticky="w", pady=1)
            self._bind_character_field(item_level_entry)
            ttk.Entry(
                equipment, textvariable=item_type, width=10, state="readonly"
            ).grid(row=index + 1, column=4, sticky="w", pady=1)
            rank_entry = ttk.Entry(equipment, textvariable=rank, width=6)
            rank_entry.grid(row=index + 1, column=5, sticky="w", pady=1)
            self._bind_character_field(rank_entry)
            rarity_entry = ttk.Entry(equipment, textvariable=rarity, width=4)
            rarity_entry.grid(row=index + 1, column=6, sticky="w", pady=1)
            self._bind_character_field(rarity_entry)
            ttk.Label(
                equipment,
                textvariable=rarity_label,
                width=8,
                anchor="w",
            ).grid(row=index + 1, column=7, sticky="w", padx=(4, 0), pady=1)
            rarity.trace_add(
                "write",
                lambda *_args, item_index=index: self._update_equipment_rarity_label(
                    item_index
                ),
            )
            pop_entry = ttk.Entry(
                equipment, textvariable=pop_capacity, width=3
            )
            pop_entry.grid(row=index + 1, column=8, sticky="w", pady=1)
            self._bind_character_field(pop_entry)
            ttk.Button(
                equipment,
                text="Residents...",
                command=lambda item_index=index: self.edit_residents(item_index),
            ).grid(row=index + 1, column=9, padx=(8, 0), pady=1)
            ttk.Button(
                equipment,
                text="Item...",
                command=lambda item_index=index: self.choose_equipped_item(
                    item_index
                ),
            ).grid(row=index + 1, column=10, padx=(4, 0), pady=1)

        ttk.Button(
            equipment,
            text="Add one stat Innocent...",
            command=self.add_stat_innocent_to_selected_item,
        ).grid(
            row=EQUIPMENT_COUNT + 1,
            column=0,
            columnspan=5,
            sticky="ew",
            pady=(6, 0),
        )
        ttk.Button(
            equipment,
            text="Batch add stat Innocents...",
            command=self.add_stat_innocents_to_selected_unit,
        ).grid(
            row=EQUIPMENT_COUNT + 1,
            column=5,
            columnspan=6,
            sticky="ew",
            pady=(6, 0),
        )

        ttk.Label(
            equipment_page,
            text=(
                "Use Item... to search the project item catalog. Changing an ID "
                "does not rebuild hidden item properties. POP controls the "
                "resident limit; lowering it hides rather than deletes excess "
                "residents. Innocence Warehouse... edits separate stored residents."
            ),
            wraplength=560,
            foreground="#8a4b08",
        ).grid(row=1, column=0, sticky="w", pady=(4, 0))

        ttk.Label(
            self.root,
            text="The editor only writes a new file. Close the game before loading the edited slot.",
            padding=(12, 0, 12, 10),
        ).pack(anchor="w")

    def show_about(self) -> None:
        window = tk.Toplevel(self.root)
        window.title("About Disgaea 5 Complete Save Editor")
        window.transient(self.root)
        window.resizable(False, False)

        content = ttk.Frame(window, padding=16)
        content.pack(fill="both", expand=True)
        ttk.Label(
            content,
            text="Disgaea 5 Complete Save Editor",
            font=("TkDefaultFont", 12, "bold"),
        ).pack(anchor="w")
        ttk.Label(
            content,
            text=(
                "An unofficial, offline save editor for Disgaea 5 Complete "
                "on Windows PC.\n"
                "Project by O1ek5andr. Always keep a separate save backup."
            ),
            justify="left",
            wraplength=460,
        ).pack(anchor="w", pady=(6, 12))

        ttk.Label(content, text="Project and research references").pack(
            anchor="w", pady=(0, 4)
        )
        references = (
            (
                "Project home (O1ek5andr/d5_save_editor)",
                "https://github.com/O1ek5andr/d5_save_editor",
            ),
            (
                "D5ModKit save parser and format notes",
                "https://github.com/eraser4521/D5ModKit/blob/main/d5lib/savegame.py",
            ),
            (
                "D5ModKit executable/save analysis",
                "https://github.com/eraser4521/D5ModKit/blob/main/docs/EXE_ANALYSIS.md",
            ),
            (
                "Disgaea 5 save dumper by qeedquan",
                "https://github.com/qeedquan/game_format_dumpers/blob/master/disgaea5/save-dumper.go",
            ),
            (
                "Disgaea 5 Complete community research",
                "https://fearlessrevolution.com/viewtopic.php?f=4&t=6692",
            ),
        )
        for label, url in references:
            link = ttk.Label(
                content,
                text=label,
                cursor="hand2",
                foreground="#0563c1",
                font=("TkDefaultFont", 9, "underline"),
            )
            link.pack(anchor="w", pady=1)
            link.bind(
                "<Button-1>",
                lambda _event, target=url: self._open_about_link(
                    target, window
                ),
            )

        ttk.Label(
            content,
            text=(
                "This is a community project and is not affiliated with "
                "Nippon Ichi Software or NIS America."
            ),
            justify="left",
            wraplength=460,
        ).pack(anchor="w", pady=(12, 10))
        ttk.Button(content, text="Close", command=window.destroy).pack(
            anchor="e"
        )
        window.bind("<Escape>", lambda _event: window.destroy())
        window.grab_set()

    def _open_about_link(self, url: str, parent: tk.Toplevel) -> None:
        if not webbrowser.open(url):
            messagebox.showerror(
                "Could not open link",
                f"Open this address in your browser:\n{url}",
                parent=parent,
            )

    def open_save(self) -> None:
        filename = filedialog.askopenfilename(
            title="Open Disgaea 5 Complete save",
            filetypes=[("Disgaea 5 saves", "*.sav"), ("All files", "*.*")],
        )
        if not filename:
            return
        try:
            document = SaveDocument.load(filename)
            slots = document.unit_slots()
        except (OSError, ValueError) as error:
            messagebox.showerror("Could not open save", str(error))
            return

        self._ensure_item_catalog(prompt_if_missing=False)
        self.document = document
        self.unit_slots = slots
        self.selected_slot = None
        self.path_text.set(str(document.path))
        self.header_text.set(f"{document.title}  |  {document.chapter}")
        self.hl_value.set(str(document.hl))
        self.item_points_value.set(str(document.item_points))
        self.status_text.set("Loaded")

        self.unit_list.delete(0, tk.END)
        for slot in slots:
            info = document.unit_info(slot)
            label = f"{slot + 1:03}  {info['name']}  Lv {info['level']}"
            self.unit_list.insert(tk.END, label)
        if slots:
            self.unit_list.selection_set(0)
            self.unit_list.activate(0)
            self._show_unit(slots[0])

    def on_unit_selected(self, _event: tk.Event) -> None:
        if self.document is None:
            return
        selection = self.unit_list.curselection()
        if not selection:
            return
        new_slot = self.unit_slots[selection[0]]
        if self.selected_slot is not None and new_slot != self.selected_slot:
            try:
                self._apply_current_unit()
            except ValueError as error:
                messagebox.showerror("Invalid character values", str(error))
                old_index = self.unit_slots.index(self.selected_slot)
                self.unit_list.selection_clear(0, tk.END)
                self.unit_list.selection_set(old_index)
                self.unit_list.activate(old_index)
                return
        self._show_unit(new_slot)

    def _show_unit(self, slot: int) -> None:
        assert self.document is not None
        info = self.document.unit_info(slot)
        self.selected_slot = slot
        self.unit_level_value.set(str(info["level"]))
        self.unit_mana_value.set(str(info["mana"]))
        self.class_value.set(str(info["class_id"]))
        for variable, value in zip(
            self.unit_stat_vars, self.document.unit_stat_values(slot)
        ):
            variable.set(str(value))
        for variable, value in zip(
            self.unit_extract_stat_vars,
            self.document.unit_extract_stat_values(slot),
        ):
            variable.set(str(value))
        for variable, value in zip(
            self.unit_calculated_stat_vars,
            self.document.unit_calculated_stat_values(slot),
        ):
            variable.set(str(value))
        current_hp, current_sp = self.document.unit_current_hp_sp(slot)
        self.unit_current_hp_value.set(str(current_hp))
        self.unit_current_sp_value.set(str(current_sp))
        for variables, values in zip(
            self.unit_movement_vars,
            self.document.unit_movement_values(slot),
        ):
            variables[0].set(str(values[0]))
            variables[1].set(str(values[1]))
        self.unit_attack_range_value.set(
            str(self.document.unit_attack_range(slot))
        )
        for variables, values in zip(
            self.weapon_vars, self.document.weapon_values(slot)
        ):
            variables[0].set(str(values[0]))
            variables[1].set(str(values[1]))
        for variables, values in zip(
            self.equipment_vars, self.document.equipment_values(slot)
        ):
            variables[0].set(str(values[0]))
            variables[1].set(str(values[1]))
            variables[2].set(str(values[2]))
            variables[3].set(str(values[3]))
        for item_name, values in zip(
            self.equipment_name_vars, self.document.equipment_values(slot)
        ):
            item_name.set(self._equipment_catalog_name(values[0]))
        for index, (values, rarity, pop_capacity) in enumerate(
            zip(
                self.document.equipment_values(slot),
                self.document.equipment_rarity_values(slot),
                self.document.equipment_pop_capacities(slot),
            )
        ):
            self.equipment_rarity_vars[index].set(
                str(rarity) if values[0] else ""
            )
            self._update_equipment_rarity_label(index)
            self.equipment_pop_vars[index].set(
                str(pop_capacity) if values[0] else ""
            )

    def choose_equipped_item(self, item_index: int) -> None:
        if self.document is None or self.selected_slot is None:
            messagebox.showinfo("No save loaded", "Open a save file first.")
            return
        try:
            self._apply_current_unit()
        except ValueError as error:
            messagebox.showerror(
                "Invalid character or equipment values",
                str(error),
                parent=self.root,
            )
            return

        if not self._ensure_item_catalog():
            return
        for item_name, values in zip(
            self.equipment_name_vars,
            self.document.equipment_values(self.selected_slot),
        ):
            item_name.set(self._equipment_catalog_name(values[0]))
        self._open_equipment_catalog_dialog(item_index)

    def _ensure_item_catalog(self, *, prompt_if_missing: bool = True) -> bool:
        if self.item_catalog is not None:
            return True

        path = Path(__file__).with_name("items_catalog.txt")
        if not path.is_file():
            if not prompt_if_missing:
                return False
            catalog_path = filedialog.askopenfilename(
                title="Open an item catalog",
                filetypes=[
                    ("Item catalog text", "*.txt"),
                    ("Disgaea 5 item data", "item.dat"),
                    ("Data files", "*.dat"),
                    ("All files", "*.*"),
                ],
                parent=self.root,
            )
            if not catalog_path:
                return False
            path = Path(catalog_path)
        try:
            if path.suffix.casefold() == ".txt":
                catalog = parse_text_item_catalog(
                    path.read_text(encoding="utf-8-sig")
                )
            else:
                catalog = parse_item_catalog(path.read_bytes())
        except (OSError, ValueError) as error:
            messagebox.showerror(
                "Could not load item catalog",
                str(error),
                parent=self.root,
            )
            return False
        self.item_catalog = catalog
        self.item_catalog_path = path
        self.item_catalog_by_id = {
            entry.item_id: entry for entry in catalog
        }
        return True

    def open_item_bag(self) -> None:
        if self.document is None:
            messagebox.showinfo("No save loaded", "Open a save file first.")
            return
        try:
            self._apply_current_unit()
        except ValueError as error:
            messagebox.showerror(
                "Invalid character or equipment values",
                str(error),
                parent=self.root,
            )
            return
        if not self._ensure_item_catalog():
            return
        self._open_item_bag_dialog()

    def _open_item_bag_dialog(self) -> None:
        assert self.document is not None
        document = self.document
        try:
            storage_items = document.item_storage_values()
            storage_rarities = document.item_storage_rarity_values()
            storage_pop_capacities = document.item_storage_pop_capacities()
        except ValueError as error:
            messagebox.showerror("Could not read item bag", str(error), parent=self.root)
            return

        window = tk.Toplevel(self.root)
        window.title(f"Item Bag - {len(storage_items)} items")
        window.transient(self.root)
        window.geometry("1120x620")
        window.minsize(900, 480)

        ttk.Label(
            window,
            text="Search bag items by name, ID, type, level, rank, Rare, or POP",
            padding=(10, 10, 10, 2),
        ).pack(anchor="w")
        search_value = tk.StringVar()
        search_entry = ttk.Entry(window, textvariable=search_value)
        search_entry.pack(fill="x", padx=10, pady=(0, 8))

        content = ttk.Frame(window, padding=(10, 0, 10, 8))
        content.pack(fill="both", expand=True)
        tree_frame = ttk.Frame(content)
        tree_frame.pack(side="left", fill="both", expand=True)
        columns = (
            "name",
            "item_id",
            "level",
            "item_type",
            "rank",
            "rarity",
            "class",
            "pop",
        )
        tree = ttk.Treeview(
            tree_frame,
            columns=columns,
            show="headings",
            selectmode="browse",
        )
        for column, heading in (
            ("name", "Item"),
            ("item_id", "ID"),
            ("level", "Level"),
            ("item_type", "Type"),
            ("rank", "Rank"),
            ("rarity", "Rare"),
            ("class", "Class"),
            ("pop", "POP"),
        ):
            tree.heading(column, text=heading)
        for column, width, minimum, anchor in (
            ("name", 210, 130, "w"),
            ("item_id", 65, 55, "e"),
            ("level", 65, 55, "e"),
            ("item_type", 100, 70, "w"),
            ("rank", 55, 45, "e"),
            ("rarity", 50, 45, "e"),
            ("class", 75, 60, "w"),
            ("pop", 45, 40, "e"),
        ):
            tree.column(column, width=width, minwidth=minimum, anchor=anchor)
        tree_scrollbar = ttk.Scrollbar(
            tree_frame, orient="vertical", command=tree.yview
        )
        tree.configure(yscrollcommand=tree_scrollbar.set)
        tree.pack(side="left", fill="both", expand=True)
        tree_scrollbar.pack(side="right", fill="y")

        details = ttk.LabelFrame(content, text="Selected item", padding=10)
        details.pack(side="right", fill="y", padx=(12, 0))
        selected_name = tk.StringVar(value="Select an item")
        ttk.Label(details, textvariable=selected_name, wraplength=250).grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 8)
        )

        item_id_value = tk.StringVar()
        level_value = tk.StringVar()
        type_value = tk.StringVar()
        rank_value = tk.StringVar()
        rarity_value = tk.StringVar()
        rarity_class = tk.StringVar()
        pop_value = tk.StringVar()
        detail_fields = (
            ("Item ID", item_id_value),
            ("Level", level_value),
            ("Type", type_value),
            ("Rank", rank_value),
            ("Rare", rarity_value),
            ("POP capacity", pop_value),
        )
        for row, (label, variable) in enumerate(detail_fields, start=1):
            ttk.Label(details, text=label).grid(
                row=row, column=0, sticky="w", pady=2, padx=(0, 10)
            )
            ttk.Entry(details, textvariable=variable, width=12).grid(
                row=row, column=1, sticky="w", pady=2
            )
        ttk.Label(details, textvariable=rarity_class).grid(
            row=5, column=2, sticky="w", padx=(6, 0)
        )
        ttk.Label(
            details,
            text=(
                "Changing the ID does not rebuild hidden item properties. "
                "Duplicate first to keep the original."
            ),
            wraplength=260,
            foreground="#8a4b08",
        ).grid(row=7, column=0, columnspan=3, sticky="w", pady=(10, 0))

        selected_item_index: int | None = None
        visible_indices: list[int] = []

        def update_rarity_class(*_args: object) -> None:
            try:
                rarity = self._integer(rarity_value.get(), "Item rarity")
            except ValueError:
                rarity_class.set("")
                return
            rarity_class.set(equipment_rarity_label(rarity))

        rarity_value.trace_add("write", update_rarity_class)

        def clear_details() -> None:
            selected_name.set("Select an item")
            item_id_value.set("")
            level_value.set("")
            type_value.set("")
            rank_value.set("")
            rarity_value.set("")
            pop_value.set("")
            rarity_class.set("")

        def set_button_states() -> None:
            state = "normal" if selected_item_index is not None else "disabled"
            apply_button.configure(state=state)
            residents_button.configure(state=state)
            duplicate_button.configure(state=state)
            fill_button.configure(state=state)

        def show_item(item_index: int) -> None:
            nonlocal selected_item_index
            selected_item_index = item_index
            item_id, level, item_type, rank = storage_items[item_index]
            entry = self.item_catalog_by_id.get(item_id)
            selected_name.set(
                entry.name if entry is not None else f"Unknown item (ID {item_id})"
            )
            item_id_value.set(str(item_id))
            level_value.set(str(level))
            type_value.set(str(item_type))
            rank_value.set(str(rank))
            rarity_value.set(str(storage_rarities[item_index]))
            pop_value.set(str(storage_pop_capacities[item_index]))
            set_button_states()

        def selection_changed(_event: tk.Event | None = None) -> None:
            nonlocal selected_item_index
            selection = tree.selection()
            if not selection:
                selected_item_index = None
                clear_details()
                set_button_states()
                return
            try:
                item_index = int(selection[0])
            except ValueError:
                selected_item_index = None
                clear_details()
                set_button_states()
                return
            show_item(item_index)

        def refresh_list(select_index: int | None = None) -> None:
            nonlocal storage_items, storage_rarities, storage_pop_capacities
            nonlocal selected_item_index
            try:
                storage_items = document.item_storage_values()
                storage_rarities = document.item_storage_rarity_values()
                storage_pop_capacities = document.item_storage_pop_capacities()
            except ValueError as error:
                messagebox.showerror("Could not refresh item bag", str(error), parent=window)
                return

            window.title(f"Item Bag - {len(storage_items)} items")
            previous_index = (
                select_index
                if select_index is not None
                else selected_item_index
            )
            query = search_value.get().strip().casefold()
            for row in tree.get_children():
                tree.delete(row)
            visible_indices.clear()
            for item_index, (values, rarity, pop_capacity) in enumerate(
                zip(storage_items, storage_rarities, storage_pop_capacities)
            ):
                item_id, level, item_type, rank = values
                entry = self.item_catalog_by_id.get(item_id)
                item_name = (
                    entry.name
                    if entry is not None
                    else f"Unknown item (ID {item_id})"
                )
                type_name = EQUIPMENT_TYPE_NAMES.get(item_type, str(item_type))
                class_name = equipment_rarity_label(rarity)
                searchable = (
                    f"{item_name} {item_id} {level} {type_name} {item_type} "
                    f"{rank} {rarity} {class_name} {pop_capacity}"
                ).casefold()
                if query and query not in searchable:
                    continue
                visible_indices.append(item_index)
                tree.insert(
                    "",
                    "end",
                    iid=str(item_index),
                    values=(
                        item_name,
                        item_id,
                        level,
                        type_name,
                        rank,
                        rarity,
                        class_name,
                        pop_capacity,
                    ),
                )

            if previous_index in visible_indices:
                tree.selection_set(str(previous_index))
                tree.focus(str(previous_index))
                tree.see(str(previous_index))
                show_item(previous_index)
            elif visible_indices:
                first_index = visible_indices[0]
                tree.selection_set(str(first_index))
                tree.focus(str(first_index))
                show_item(first_index)
            else:
                selected_item_index = None
                clear_details()
                set_button_states()

        def apply_item() -> None:
            if selected_item_index is None:
                return
            try:
                document.set_item_storage_item(
                    selected_item_index,
                    self._integer(item_id_value.get(), "Item ID"),
                    self._integer(level_value.get(), "Item level"),
                    self._integer(type_value.get(), "Item type"),
                    self._integer(rank_value.get(), "Item rank"),
                    self._integer(rarity_value.get(), "Item rarity"),
                    self._integer(pop_value.get(), "Item POP capacity"),
                )
            except ValueError as error:
                messagebox.showerror(
                    "Invalid item values", str(error), parent=window
                )
                return
            self.status_text.set("Item bag entry applied")
            refresh_list(select_index=selected_item_index)

        def edit_selected_residents() -> None:
            if selected_item_index is None:
                return
            item_index = selected_item_index
            try:
                residents = document.item_storage_resident_values(item_index)
                capacity = document.item_storage_resident_capacity(item_index)
            except ValueError as error:
                messagebox.showerror(
                    "Invalid item POP capacity", str(error), parent=window
                )
                return
            if capacity == 0:
                messagebox.showinfo(
                    "No resident slots",
                    "This item has no resident POP capacity.",
                    parent=window,
                )
                return

            def apply_residents(
                values: list[tuple[int, int, int, bool]]
            ) -> None:
                document.set_item_storage_residents(
                    item_index, values + residents[capacity:]
                )

            self._edit_resident_values(
                window,
                f"Residents - Item Bag {item_index + 1}",
                (
                    f"Item ID {storage_items[item_index][0]} - active Pop "
                    f"{sum(resident[0] != 0 for resident in residents[:capacity])}"
                    f"/{capacity}"
                ),
                residents[:capacity],
                apply_residents,
            )
            refresh_list(select_index=item_index)

        def duplicate_selected_item() -> None:
            if selected_item_index is None:
                return
            if not messagebox.askyesno(
                "Duplicate item",
                "Create a full copy of the selected item, including hidden "
                "properties and all resident records?",
                parent=window,
            ):
                return
            try:
                new_index = document.duplicate_item_storage_item(
                    selected_item_index
                )
            except ValueError as error:
                messagebox.showerror(
                    "Could not duplicate item", str(error), parent=window
                )
                return
            self.status_text.set(
                f"Duplicated item to bag slot {new_index + 1}"
            )
            refresh_list(select_index=new_index)

        def fill_item_bag_with_selected() -> None:
            if selected_item_index is None:
                return
            if not messagebox.askyesno(
                "Fill Item Bag",
                "Copy the selected item's current full record into every "
                "empty Item Bag slot? Apply any pending property edits first.",
                parent=window,
            ):
                return
            try:
                copied_count = document.duplicate_item_storage_item_to_fill(
                    selected_item_index
                )
            except ValueError as error:
                messagebox.showerror(
                    "Could not fill Item Bag", str(error), parent=window
                )
                return
            self.status_text.set(
                f"Filled {copied_count} empty Item Bag slots with the selected item"
            )
            refresh_list(select_index=selected_item_index)

        buttons = ttk.Frame(window, padding=(10, 0, 10, 10))
        buttons.pack(fill="x")
        item_count_text = tk.StringVar()
        ttk.Label(buttons, textvariable=item_count_text).pack(side="left")
        fill_button = ttk.Button(
            buttons,
            text="Fill empty slots",
            command=fill_item_bag_with_selected,
            state="disabled",
        )
        fill_button.pack(side="right")
        duplicate_button = ttk.Button(
            buttons,
            text="Duplicate selected",
            command=duplicate_selected_item,
            state="disabled",
        )
        duplicate_button.pack(side="right")
        apply_button = ttk.Button(
            buttons,
            text="Apply properties",
            command=apply_item,
            state="disabled",
        )
        apply_button.pack(side="right", padx=(0, 6))
        residents_button = ttk.Button(
            buttons,
            text="Residents...",
            command=edit_selected_residents,
            state="disabled",
        )
        residents_button.pack(side="right", padx=(0, 6))
        ttk.Button(buttons, text="Close", command=window.destroy).pack(
            side="right", padx=(0, 6)
        )

        def update_item_count(*_args: object) -> None:
            item_count_text.set(
                f"{len(visible_indices)} shown / {len(storage_items)} items"
            )

        def search_changed(*_args: object) -> None:
            refresh_list()
            update_item_count()

        search_value.trace_add("write", search_changed)
        tree.bind("<<TreeviewSelect>>", selection_changed)
        refresh_list()
        update_item_count()
        window.grab_set()
        search_entry.focus_set()

    def _open_equipment_catalog_dialog(self, item_index: int) -> None:
        assert self.document is not None
        assert self.selected_slot is not None
        assert self.item_catalog is not None

        document = self.document
        slot = self.selected_slot
        catalog = sorted(
            (
                entry
                for entry in self.item_catalog
                if entry.equipment_type is not None
            ),
            key=lambda entry: (
                entry.equipment_type,
                entry.name.casefold(),
                entry.item_id,
            ),
        )
        dialog = tk.Toplevel(self.root)
        dialog.title(f"Choose item for equipment slot {item_index + 1}")
        dialog.transient(self.root)
        dialog.geometry("820x540")
        dialog.minsize(680, 420)

        content = ttk.Frame(dialog, padding=10)
        content.pack(fill="both", expand=True)
        ttk.Label(content, text="Search by item name, type, ID, or rank").pack(
            anchor="w"
        )
        search_value = tk.StringVar()
        search_entry = ttk.Entry(content, textvariable=search_value)
        search_entry.pack(fill="x", pady=(4, 8))

        columns = ("name", "item_id", "equipment_type", "rank")
        tree = ttk.Treeview(
            content,
            columns=columns,
            show="headings",
            selectmode="browse",
        )
        tree.heading("name", text="Item")
        tree.heading("item_id", text="ID")
        tree.heading("equipment_type", text="Type")
        tree.heading("rank", text="Catalog rank")
        tree.column("name", width=360, minwidth=180)
        tree.column("item_id", width=90, minwidth=70, anchor="e")
        tree.column("equipment_type", width=170, minwidth=110)
        tree.column("rank", width=100, minwidth=80, anchor="e")
        scrollbar = ttk.Scrollbar(content, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        footer = ttk.Frame(dialog, padding=(10, 0, 10, 10))
        footer.pack(fill="x")
        result_text = tk.StringVar()
        ttk.Label(footer, textvariable=result_text).pack(side="left")
        rank_note = ttk.Label(
            footer,
            text="— means rank isn't listed; selecting the item keeps its current rank.",
        )
        rank_note.pack(side="left", padx=(8, 0))
        button_frame = ttk.Frame(footer)
        button_frame.pack(side="right")

        def selected_catalog_entry() -> ItemCatalogEntry | None:
            selection = tree.selection()
            if not selection:
                return None
            try:
                return self.item_catalog_by_id[int(selection[0])]
            except (KeyError, ValueError):
                return None

        def set_action_states(_event: tk.Event | None = None) -> None:
            enabled = selected_catalog_entry() is not None
            state = "normal" if enabled else "disabled"
            change_button.configure(state=state)
            replace_button.configure(state=state)

        def apply_selection(replace_item: bool) -> None:
            entry = selected_catalog_entry()
            if entry is None:
                return
            if entry.equipment_type is None:
                return
            if replace_item and not messagebox.askyesno(
                "Replace equipped item",
                f"Replace slot {item_index + 1} with {entry.name}?\n\n"
                "This sets the item level to 0 and clears its Innocents. "
                "If the list has no rank for this item, the current rank is kept.",
                parent=dialog,
            ):
                return
            try:
                document.assign_equipment_item(
                    slot,
                    item_index,
                    entry.item_id,
                    entry.equipment_type,
                    entry.rank,
                    replace_item=replace_item,
                )
            except ValueError as error:
                messagebox.showerror(
                    "Could not set equipped item",
                    str(error),
                    parent=dialog,
                )
                return

            values = document.equipment_values(slot)[item_index]
            for variable, value in zip(
                self.equipment_vars[item_index], values
            ):
                variable.set(str(value))
            self.equipment_name_vars[item_index].set(entry.name)
            self.status_text.set(
                f"{'Replaced' if replace_item else 'Changed'} equipped item: "
                f"{entry.name}"
                + (
                    " (rank not listed; kept current rank)"
                    if entry.rank is None
                    else ""
                )
            )
            dialog.destroy()

        change_button = ttk.Button(
            button_frame,
            text="Change (keep level/innocents)",
            command=lambda: apply_selection(False),
            state="disabled",
        )
        change_button.pack(side="left", padx=(0, 6))
        replace_button = ttk.Button(
            button_frame,
            text="Replace (reset/clear)",
            command=lambda: apply_selection(True),
            state="disabled",
        )
        replace_button.pack(side="left", padx=(0, 6))
        ttk.Button(button_frame, text="Cancel", command=dialog.destroy).pack(
            side="left"
        )
        tree.bind("<<TreeviewSelect>>", set_action_states)
        tree.bind("<Double-1>", lambda _event: apply_selection(False))

        def refresh_results(*_args: object) -> None:
            query = search_value.get().strip().casefold()
            for row in tree.get_children():
                tree.delete(row)
            matches = []
            for entry in catalog:
                assert entry.equipment_type is not None
                type_name = EQUIPMENT_TYPE_NAMES[entry.equipment_type]
                searchable = (
                    f"{entry.name} {entry.item_id} {type_name} "
                    f"{entry.rank if entry.rank is not None else ''}"
                ).casefold()
                if query and query not in searchable:
                    continue
                matches.append(entry)
                tree.insert(
                    "",
                    "end",
                    iid=str(entry.item_id),
                    values=(
                        entry.name,
                        entry.item_id,
                        type_name,
                        entry.rank if entry.rank is not None else "—",
                    ),
                )
            catalog_name = (
                self.item_catalog_path.name
                if self.item_catalog_path is not None
                else "item.dat"
            )
            result_text.set(f"{len(matches)} items from {catalog_name}")
            set_action_states()

        search_value.trace_add("write", refresh_results)
        refresh_results()
        current_item_id = self.document.equipment_values(slot)[item_index][0]
        if tree.exists(str(current_item_id)):
            tree.selection_set(str(current_item_id))
            tree.focus(str(current_item_id))
            tree.see(str(current_item_id))
            set_action_states()

        dialog.grab_set()
        search_entry.focus_set()

    def _equipment_catalog_name(self, item_id: int) -> str:
        entry = self.item_catalog_by_id.get(item_id)
        if entry is not None:
            return entry.name
        return f"Unknown item (ID {item_id})" if item_id else ""

    def _update_equipment_rarity_label(self, item_index: int) -> None:
        item_id = self.equipment_vars[item_index][0].get().strip()
        rarity_text = self.equipment_rarity_vars[item_index].get().strip()
        if not item_id or item_id == "0" or not rarity_text:
            self.equipment_rarity_label_vars[item_index].set("")
            return
        try:
            rarity = int(rarity_text)
        except ValueError:
            self.equipment_rarity_label_vars[item_index].set("")
            return
        self.equipment_rarity_label_vars[item_index].set(
            equipment_rarity_label(rarity)
        )

    def _refresh_unit_list(self) -> None:
        if self.document is None:
            return
        selected_indices = self.unit_list.curselection()
        self.unit_list.delete(0, tk.END)
        for slot in self.unit_slots:
            info = self.document.unit_info(slot)
            self.unit_list.insert(
                tk.END,
                f"{slot + 1:03}  {info['name']}  Lv {info['level']}",
            )
        for selected_index in selected_indices:
            self.unit_list.selection_set(selected_index)

    def add_stat_innocent_to_selected_item(self) -> None:
        document = self.document
        selected_slot = self.selected_slot
        if document is None or selected_slot is None:
            messagebox.showinfo("No character selected", "Open a save file first.")
            return

        try:
            self._apply_current_unit()
        except ValueError as error:
            messagebox.showerror(
                "Invalid character or equipment values",
                str(error),
                parent=self.root,
            )
            return

        items = document.equipment_values(selected_slot)
        item_options: dict[str, int] = {}
        for index, item in enumerate(items):
            if item[0] == 0:
                continue
            try:
                capacity = document.equipment_resident_capacity(
                    selected_slot, index
                )
            except ValueError as error:
                messagebox.showerror(
                    "Invalid item Pop capacity", str(error), parent=self.root
                )
                return
            if capacity == 0:
                continue
            residents = document.resident_values(selected_slot, index)
            population = sum(
                resident[0] != 0 for resident in residents[:capacity]
            )
            if population < capacity:
                item_options[
                    f"Item {index + 1} (ID {item[0]}, Pop {population}/{capacity})"
                ] = index
        if not item_options:
            messagebox.showinfo(
                "No resident slots available",
                "Equip an item with available resident Pop capacity before "
                "adding a stat Innocent.",
                parent=self.root,
            )
            return

        innocent_options = {
            f"{name} ({stat})": innocent_id
            for innocent_id, name, stat in STAT_INNOCENT_TYPES
        }
        dialog = tk.Toplevel(self.root)
        dialog.title("Add a stat Innocent")
        dialog.transient(self.root)
        dialog.grab_set()

        ttk.Label(dialog, text="Equipped item").grid(
            row=0, column=0, padx=10, pady=(10, 4), sticky="w"
        )
        item_value = tk.StringVar(value=next(iter(item_options)))
        ttk.Combobox(
            dialog,
            textvariable=item_value,
            values=list(item_options),
            state="readonly",
            width=28,
        ).grid(row=0, column=1, padx=(4, 10), pady=(10, 4))

        ttk.Label(dialog, text="Stat Innocent").grid(
            row=1, column=0, padx=10, pady=4, sticky="w"
        )
        innocent_value = tk.StringVar(value="Gladiator (ATK)")
        ttk.Combobox(
            dialog,
            textvariable=innocent_value,
            values=list(innocent_options),
            state="readonly",
            width=28,
        ).grid(row=1, column=1, padx=(4, 10), pady=4)

        ttk.Label(
            dialog,
            text=(
                f"Adds one subdued Innocent at level "
                f"{MAX_STAT_INNOCENT_LEVEL:,} to an empty active Pop slot. "
                "Run again to add another of the same type."
            ),
            wraplength=360,
            padding=(10, 6, 10, 4),
        ).grid(row=2, column=0, columnspan=2, sticky="w")

        buttons = ttk.Frame(dialog, padding=(10, 4, 10, 10))
        buttons.grid(row=3, column=0, columnspan=2, sticky="e")

        def add_innocent() -> None:
            item_index = item_options.get(item_value.get())
            innocent_id = innocent_options.get(innocent_value.get())
            if item_index is None or innocent_id is None:
                messagebox.showerror(
                    "Invalid selection",
                    "Choose an equipped item and stat Innocent.",
                    parent=dialog,
                )
                return

            try:
                resident_index = document.add_stat_innocent_to_equipment(
                    selected_slot, item_index, innocent_id
                )
            except ValueError as error:
                messagebox.showerror(
                    "Could not add stat Innocent", str(error), parent=dialog
                )
                return

            self._show_unit(selected_slot)
            innocent_name = innocent_value.get()
            item_name = item_value.get()
            self.status_text.set(
                f"Added {innocent_name} to {item_name}, resident slot "
                f"{resident_index + 1}"
            )
            dialog.destroy()
            messagebox.showinfo(
                "Stat Innocent added",
                f"Added {innocent_name} to {item_name}, resident slot "
                f"{resident_index + 1}.",
                parent=self.root,
            )

        ttk.Button(buttons, text="Cancel", command=dialog.destroy).pack(
            side="right"
        )
        ttk.Button(buttons, text="Add", command=add_innocent).pack(
            side="right", padx=(0, 8)
        )
        dialog.wait_window()

    def add_stat_innocents_to_selected_unit(self) -> None:
        if self.document is None or self.selected_slot is None:
            messagebox.showinfo("No character selected", "Open a save file first.")
            return

        document = self.document
        selected_slot = self.selected_slot
        unit_name = document.unit_info(selected_slot)["name"]
        dialog = tk.Toplevel(self.root)
        dialog.title("Batch add stat Innocents")
        dialog.transient(self.root)
        dialog.grab_set()

        mode = tk.StringVar(value="selected")
        ttk.Label(
            dialog,
            text=f"Add subdued level-{MAX_STAT_INNOCENT_LEVEL:,} "
            "stat-boosting Innocents to "
            f"empty active Pop slots on {unit_name}'s equipped items.",
            wraplength=420,
            padding=(10, 10, 10, 6),
        ).grid(row=0, column=0, columnspan=2, sticky="w")
        mode_controls: list[ttk.Radiobutton] = []
        selected_mode_radio = ttk.Radiobutton(
            dialog,
            text="Fill all available slots, cycling through selected types",
            variable=mode,
            value="selected",
        )
        selected_mode_radio.grid(
            row=1, column=0, columnspan=2, padx=10, pady=3, sticky="w"
        )
        mode_controls.append(selected_mode_radio)
        random_mode_radio = ttk.Radiobutton(
            dialog,
            text="Randomly fill every available slot (duplicates allowed)",
            variable=mode,
            value="random",
        )
        random_mode_radio.grid(
            row=2, column=0, columnspan=2, padx=10, pady=3, sticky="w"
        )
        mode_controls.append(random_mode_radio)

        selection_mode = tk.StringVar(value="none")

        def mark_custom_selection() -> None:
            selection_mode.set("custom")

        type_variables: list[tuple[int, tk.BooleanVar]] = []
        type_checkbuttons: list[ttk.Checkbutton] = []
        for index, (innocent_id, name, stat) in enumerate(BATCH_INNOCENT_TYPES):
            variable = tk.BooleanVar(value=False)
            type_variables.append((innocent_id, variable))
            checkbutton = ttk.Checkbutton(
                dialog,
                text=f"{name} ({stat})",
                variable=variable,
                command=mark_custom_selection,
            )
            checkbutton.grid(
                row=4 + index // 2,
                column=index % 2,
                padx=10,
                pady=2,
                sticky="w",
            )
            type_checkbuttons.append(checkbutton)

        selection_controls: list[ttk.Radiobutton] = []

        def set_all_types(selected: bool) -> None:
            for _, variable in type_variables:
                variable.set(selected)

        select_all_radio = ttk.Radiobutton(
            dialog,
            text="Select all",
            variable=selection_mode,
            value="all",
            command=lambda: set_all_types(True),
        )
        select_all_radio.grid(row=3, column=0, padx=10, pady=(4, 0), sticky="w")
        selection_controls.append(select_all_radio)
        deselect_all_radio = ttk.Radiobutton(
            dialog,
            text="Deselect all",
            variable=selection_mode,
            value="none",
            command=lambda: set_all_types(False),
        )
        deselect_all_radio.grid(row=3, column=1, padx=10, pady=(4, 0), sticky="w")
        selection_controls.append(deselect_all_radio)
        custom_radio = ttk.Radiobutton(
            dialog,
            text="Custom",
            variable=selection_mode,
            value="custom",
        )
        custom_radio.grid(row=3, column=2, padx=10, pady=(4, 0), sticky="w")
        selection_controls.append(custom_radio)

        def update_type_controls() -> None:
            state = "normal" if mode.get() == "selected" else "disabled"
            for checkbutton in type_checkbuttons:
                checkbutton.configure(state=state)
            for radio in selection_controls:
                radio.configure(state=state)

        for radio in mode_controls:
            radio.configure(command=update_type_controls)

        buttons = ttk.Frame(dialog, padding=(10, 6, 10, 10))
        buttons.grid(
            row=4 + (len(type_variables) + 1) // 2,
            column=0,
            columnspan=3,
            sticky="e",
        )

        def add_innocents() -> None:
            randomize = mode.get() == "random"
            innocent_ids = tuple(
                innocent_id
                for innocent_id, variable in type_variables
                if variable.get()
            )
            if not randomize and not innocent_ids:
                messagebox.showwarning(
                    "Choose Innocent types",
                    "Select at least one stat-boosting Innocent type.",
                    parent=dialog,
                )
                return

            try:
                self._apply_current_unit()
                added_count, updated_items, incomplete_items = (
                    document.add_stat_innocents_to_equipped_items(
                        selected_slot,
                        innocent_ids=None if randomize else innocent_ids,
                        randomize=randomize,
                    )
                )
            except ValueError as error:
                messagebox.showerror(
                    "Could not add stat Innocents", str(error), parent=dialog
                )
                return

            self._show_unit(selected_slot)
            if added_count == 0:
                if randomize:
                    message = (
                        "No stat Innocents were added. Equipped items have no "
                        "empty active Pop slots."
                    )
                else:
                    message = (
                        "No stat Innocents were added. Equipped items have no "
                        "empty active Pop slots."
                    )
            else:
                message = (
                    f"Added {added_count} stat Innocents across {updated_items} "
                    "equipped item(s)."
                )
                if incomplete_items:
                    message += (
                        f"\n{incomplete_items} item(s) still lack selected "
                        "types because they had too few empty active Pop slots."
                    )
            self.status_text.set(message.replace("\n", " "))
            dialog.destroy()
            messagebox.showinfo("Stat Innocents added", message, parent=self.root)

        ttk.Button(buttons, text="Cancel", command=dialog.destroy).pack(
            side="right"
        )
        ttk.Button(buttons, text="Add", command=add_innocents).pack(
            side="right", padx=(0, 8)
        )
        dialog.wait_window()

    def edit_residents(self, item_index: int) -> None:
        if self.document is None or self.selected_slot is None:
            messagebox.showinfo("No save loaded", "Open a save file first.")
            return

        document = self.document
        selected_slot = self.selected_slot
        item_id = document.equipment_values(selected_slot)[item_index][0]
        if item_id == 0:
            messagebox.showinfo(
                "No equipped item",
                "Equip an item before editing its residents.",
                parent=self.root,
            )
            return
        residents = document.resident_values(selected_slot, item_index)
        try:
            capacity = document.equipment_resident_capacity(
                selected_slot, item_index
            )
        except ValueError as error:
            messagebox.showerror(
                "Invalid item Pop capacity", str(error), parent=self.root
            )
            return
        if capacity == 0:
            messagebox.showinfo(
                "No resident slots",
                "This item has no resident Pop capacity.",
                parent=self.root,
            )
            return
        unit_name = document.unit_info(selected_slot)["name"]

        def apply_residents(
            values: list[tuple[int, int, int, bool]]
        ) -> None:
            document.set_residents(
                selected_slot,
                item_index,
                values + residents[capacity:],
            )

        self._edit_resident_values(
            self.root,
            f"Residents - {unit_name} - Item {item_index + 1}",
            (
                f"Item ID {item_id} - active Pop "
                f"{sum(resident[0] != 0 for resident in residents[:capacity])}"
                f"/{capacity}"
            ),
            residents[:capacity],
            apply_residents,
        )

    def _edit_resident_values(
        self,
        parent: tk.Misc,
        title: str,
        item_description: str,
        values: list[tuple[int, int, int, bool]],
        apply_values: Callable[[list[tuple[int, int, int, bool]]], None],
    ) -> None:
        dialog = tk.Toplevel(parent)
        dialog.title(title)
        dialog.transient(parent)
        dialog.grab_set()

        ttk.Label(
            dialog,
            text=item_description,
            padding=(10, 10, 10, 6),
        ).grid(row=0, column=0, columnspan=5, sticky="w")
        headers = (
            "Slot",
            "Resident ID",
            "Unsubdued level",
            "Max growth",
            "Subdued",
        )
        for column, header in enumerate(headers):
            ttk.Label(dialog, text=header).grid(
                row=1, column=column, padx=6, pady=(0, 4), sticky="w"
            )

        resident_vars: list[
            tuple[tk.StringVar, tk.StringVar, tk.StringVar, tk.BooleanVar]
        ] = []
        for index, resident_values in enumerate(values):
            resident_id = tk.StringVar(value=str(resident_values[0]))
            level = tk.StringVar(value=str(resident_values[1]))
            growth = tk.StringVar(value=str(resident_values[2]))
            subdued = tk.BooleanVar(value=resident_values[3])
            resident_vars.append((resident_id, level, growth, subdued))
            ttk.Label(dialog, text=str(index + 1)).grid(
                row=index + 2, column=0, padx=6, pady=2, sticky="w"
            )
            ttk.Entry(dialog, textvariable=resident_id, width=12).grid(
                row=index + 2, column=1, padx=6, pady=2
            )
            ttk.Entry(dialog, textvariable=level, width=14).grid(
                row=index + 2, column=2, padx=6, pady=2
            )
            ttk.Entry(dialog, textvariable=growth, width=14).grid(
                row=index + 2, column=3, padx=6, pady=2
            )
            ttk.Checkbutton(dialog, variable=subdued).grid(
                row=index + 2, column=4, padx=6, pady=2
            )

        ttk.Label(
            dialog,
            text="IDs are raw game values; 0 means empty. Other resident data is preserved.",
            padding=(10, 6, 10, 4),
        ).grid(row=len(values) + 2, column=0, columnspan=5, sticky="w")

        buttons = ttk.Frame(dialog, padding=(10, 4, 10, 10))
        buttons.grid(
            row=len(values) + 3, column=0, columnspan=5, sticky="e"
        )

        def apply_residents() -> None:
            try:
                values = [
                    (
                        self._integer(resident_id.get(), "Resident ID"),
                        self._integer(level.get(), "Unsubdued level"),
                        self._integer(growth.get(), "Maximum growth"),
                        subdued.get(),
                    )
                    for resident_id, level, growth, subdued in resident_vars
                ]
                apply_values(values)
            except ValueError as error:
                messagebox.showerror("Invalid resident values", str(error), parent=dialog)
                return
            self.status_text.set("Resident changes applied")
            dialog.destroy()

        ttk.Button(buttons, text="Cancel", command=dialog.destroy).pack(
            side="right"
        )
        ttk.Button(buttons, text="Apply", command=apply_residents).pack(
            side="right", padx=(0, 8)
        )
        dialog.wait_window()

    def open_innocence_warehouse(self) -> None:
        if self.document is None:
            messagebox.showinfo("No save loaded", "Open a save file first.")
            return

        try:
            self._apply_current_unit()
        except ValueError as error:
            messagebox.showerror("Invalid character values", str(error))
            return

        document = self.document
        innocence_slots = document.innocence_warehouse_slots()
        window = tk.Toplevel(self.root)
        window.title(
            f"Innocence Warehouse - {len(innocence_slots)} / "
            f"{INNOCENCE_WAREHOUSE_COUNT} entries"
        )
        window.transient(self.root)
        window.minsize(820, 460)
        window.grab_set()

        search_value = tk.StringVar()
        entry_summary = tk.StringVar(value="Select an innocence")
        value_value = tk.StringVar()
        growth_value = tk.StringVar()
        visible_slots: list[int] = []
        selected_slot: int | None = None

        ttk.Label(window, text="Search by slot or record ID").pack(
            anchor="w", padx=10, pady=(10, 2)
        )
        ttk.Entry(window, textvariable=search_value).pack(fill="x", padx=10)

        content = ttk.Frame(window, padding=10)
        content.pack(fill="both", expand=True)
        content.columnconfigure(0, weight=1)
        content.rowconfigure(0, weight=1)

        entry_list = tk.Listbox(content, width=58, height=22, exportselection=False)
        entry_list.grid(row=0, column=0, sticky="nsew")
        scrollbar = ttk.Scrollbar(
            content, orient="vertical", command=entry_list.yview
        )
        scrollbar.grid(row=0, column=1, sticky="ns")
        entry_list.configure(yscrollcommand=scrollbar.set)

        details = ttk.LabelFrame(content, text="Stored innocence", padding=10)
        details.grid(row=0, column=2, sticky="nsew", padx=(12, 0))
        ttk.Label(details, textvariable=entry_summary, wraplength=250).pack(
            anchor="w", pady=(0, 12)
        )
        ttk.Label(details, text="Value").pack(anchor="w")
        ttk.Entry(details, textvariable=value_value, width=16).pack(
            anchor="w", pady=(2, 8)
        )
        ttk.Label(details, text="Growth").pack(anchor="w")
        ttk.Entry(details, textvariable=growth_value, width=16).pack(
            anchor="w", pady=(2, 10)
        )

        def refresh_list(*_args: str) -> None:
            nonlocal innocence_slots, selected_slot
            innocence_slots = document.innocence_warehouse_slots()
            window.title(
                f"Innocence Warehouse - {len(innocence_slots)} / "
                f"{INNOCENCE_WAREHOUSE_COUNT} entries"
            )
            previous_slot = selected_slot
            query = search_value.get().strip().casefold()
            entry_list.delete(0, tk.END)
            visible_slots.clear()

            for slot in innocence_slots:
                record_id, value, growth, subdued = (
                    document.innocence_warehouse_values(slot)
                )
                row = (
                    f"{slot + 1:03d} | Record {record_id:5d} | "
                    f"Value {value:10d} | Growth {growth:10d} | "
                    f"{'Subdued' if subdued else 'Unsubdued'}"
                )
                if query and query not in row.casefold():
                    continue
                visible_slots.append(slot)
                entry_list.insert(tk.END, row)

            if previous_slot is not None and previous_slot in visible_slots:
                row_index = visible_slots.index(previous_slot)
                entry_list.selection_set(row_index)
                entry_list.activate(row_index)
                show_selected()
            else:
                selected_slot = None
                entry_summary.set("Select an innocence")
                value_value.set("")
                growth_value.set("")

        def show_selected(_event: tk.Event | None = None) -> None:
            nonlocal selected_slot
            selection = entry_list.curselection()
            if not selection:
                return
            selected_slot = visible_slots[selection[0]]
            record_id, value, growth, _subdued = document.innocence_warehouse_values(
                selected_slot
            )
            entry_summary.set(
                f"Warehouse slot {selected_slot + 1}\nRecord ID {record_id}"
            )
            value_value.set(str(value))
            growth_value.set(str(growth))

        def apply_entry() -> None:
            if selected_slot is None:
                messagebox.showinfo(
                    "No innocence selected",
                    "Select an innocence warehouse entry first.",
                    parent=window,
                )
                return
            try:
                document.set_innocence_warehouse_values(
                    selected_slot,
                    self._integer(value_value.get(), "Innocence value"),
                    self._integer(growth_value.get(), "Resident growth"),
                )
            except ValueError as error:
                messagebox.showerror(
                    "Invalid innocence warehouse entry", str(error), parent=window
                )
                return
            self.status_text.set("Innocence warehouse entry applied")
            refresh_list()

        def subdue_all() -> None:
            if not innocence_slots:
                messagebox.showinfo(
                    "No innocences found",
                    "There are no active Innocence Warehouse entries.",
                    parent=window,
                )
                return
            if not messagebox.askyesno(
                "Subdue all Innocence Warehouse entries",
                f"Mark eligible entries as subdued? Unique Innocents "
                "(IDs 202-252 with value 1) are left unchanged.",
                parent=window,
            ):
                return
            subdued_count = document.subdue_all_innocence_warehouse()
            self.status_text.set(
                f"Eligible Innocence Warehouse entries subdued: {subdued_count}"
            )
            refresh_list()

        def move_all_residents() -> None:
            if not messagebox.askyesno(
                "Move all item residents",
                "Move every non-empty resident from equipped items and "
                "unequipped items in the saved item list, up to each item's "
                "active Pop capacity, into free Innocence "
                "Warehouse slots? Equipped residents are moved first. Any "
                "resident with amount 1 remains on its item. Max-level "
                "residents with known type caps also remain on equipped "
                "items. Maximized residents on unequipped items can still "
                "move. Any "
                "eligible residents that do not fit also remain there. One "
                "warehouse slot stays empty until full-capacity behavior is "
                "confirmed safe in-game. The "
                "save file will not be overwritten.",
                parent=window,
            ):
                return
            try:
                self._apply_current_unit()
                (
                    moved_count,
                    remaining_count,
                    protected_count,
                    maxed_equipped_count,
                ) = (
                    document.move_all_residents_to_innocence_warehouse()
                )
            except ValueError as error:
                messagebox.showerror(
                    "Could not move residents", str(error), parent=window
                )
                return
            if (
                moved_count == 0
                and remaining_count == 0
                and protected_count == 0
                and maxed_equipped_count == 0
            ):
                messagebox.showinfo(
                    "No residents to move",
                    "No non-empty residents were found on saved items.",
                    parent=window,
                )
                return
            self.status_text.set(
                f"Residents moved: {moved_count}; remaining on items: "
                f"{remaining_count}; amount-1 residents left on items: "
                f"{protected_count}; maxed residents left on equipped items: "
                f"{maxed_equipped_count}"
            )
            if remaining_count:
                messagebox.showwarning(
                    "Innocence Warehouse transfer limit reached",
                    f"Moved {moved_count} residents. "
                    f"{remaining_count} remain on their items because there "
                    "were not enough transfer slots; one warehouse slot is "
                    f"reserved. {protected_count} amount-1 residents and "
                    f"{maxed_equipped_count} max-level residents were left "
                    "on their items.",
                    parent=window,
                )
            elif protected_count or maxed_equipped_count:
                messagebox.showinfo(
                    "Protected residents left on items",
                    f"{protected_count} amount-1 residents were not moved. "
                    f"{maxed_equipped_count} max-level residents with known "
                    "type caps were left on equipped items.",
                    parent=window,
                )
            refresh_list()

        entry_list.bind("<<ListboxSelect>>", show_selected)
        search_value.trace_add("write", refresh_list)
        ttk.Button(details, text="Apply values", command=apply_entry).pack(
            fill="x", pady=(0, 6)
        )
        ttk.Button(
            details, text="Move all residents...", command=move_all_residents
        ).pack(fill="x", pady=(0, 6))
        ttk.Button(details, text="Subdue all...", command=subdue_all).pack(fill="x")
        ttk.Label(
            window,
            text=(
                "Only value/growth fields are editable; other bytes are preserved. "
                "Subdued status uses the item-resident flag; maximize power is "
                "unavailable until "
                "type-specific caps are mapped."
            ),
            padding=(10, 0, 10, 10),
        ).pack(anchor="w")
        refresh_list()

    def subdue_all_equipped_residents(self) -> None:
        if self.document is None:
            messagebox.showinfo("No save loaded", "Open a save file first.")
            return
        if not messagebox.askyesno(
            "Subdue all residents",
            "Mark every non-empty active Pop resident on equipped items as "
            "subdued? This includes all army and reserve characters.",
            parent=self.root,
        ):
            return

        try:
            self._apply_current_unit()
            subdued_count = self.document.subdue_all_equipped_residents()
        except ValueError as error:
            messagebox.showerror(
                "Could not subdue residents", str(error), parent=self.root
            )
            return

        self.status_text.set(
            f"Equipped-item residents subdued: {subdued_count}"
        )

    def set_all_equipment_levels(self) -> None:
        if self.document is None:
            messagebox.showinfo("No save loaded", "Open a save file first.")
            return

        level = simpledialog.askinteger(
            "Set all equipped item levels",
            f"New level (0-{MAX_EQUIPMENT_LEVEL}):",
            minvalue=0,
            maxvalue=MAX_EQUIPMENT_LEVEL,
            parent=self.root,
        )
        if level is None:
            return
        if not messagebox.askyesno(
            "Confirm item level change",
            f"Set every equipped item to level {level}? This includes all "
            "army and reserve characters.",
            parent=self.root,
        ):
            return

        try:
            self._apply_current_unit()
            updated_count = self.document.set_all_equipment_levels(level)
        except ValueError as error:
            messagebox.showerror(
                "Could not set item levels", str(error), parent=self.root
            )
            return

        self.status_text.set(f"Equipped item levels updated: {updated_count}")
        if self.selected_slot is not None:
            self._show_unit(self.selected_slot)

    def set_all_equipment_rarities(self) -> None:
        if self.document is None:
            messagebox.showinfo("No save loaded", "Open a save file first.")
            return

        rarity = simpledialog.askinteger(
            "Set all equipped item rarities",
            "New Rare value (0-24 Common, 25-49 Rare, 50-99 Legend, 100 Epic):",
            minvalue=0,
            maxvalue=MAX_EQUIPMENT_RARITY,
            parent=self.root,
        )
        if rarity is None:
            return
        if not messagebox.askyesno(
            "Confirm item rarity change",
            f"Set every equipped item's Rare value to {rarity} "
            f"({equipment_rarity_label(rarity)})? This includes all army and "
            "reserve characters.",
            parent=self.root,
        ):
            return

        try:
            self._apply_current_unit()
            updated_count = self.document.set_all_equipment_rarities(rarity)
        except ValueError as error:
            messagebox.showerror(
                "Could not set item rarities", str(error), parent=self.root
            )
            return

        self.status_text.set(f"Equipped item rarities updated: {updated_count}")
        if self.selected_slot is not None:
            self._show_unit(self.selected_slot)

    def set_all_equipment_pop_capacities(self) -> None:
        if self.document is None:
            messagebox.showinfo("No save loaded", "Open a save file first.")
            return

        pop_capacity = simpledialog.askinteger(
            "Set all equipped item POP capacities",
            f"New POP capacity (0-{MAX_EQUIPMENT_POP_CAPACITY}):",
            minvalue=0,
            maxvalue=MAX_EQUIPMENT_POP_CAPACITY,
            parent=self.root,
        )
        if pop_capacity is None:
            return
        if not messagebox.askyesno(
            "Confirm POP capacity change",
            f"Set every equipped item's POP capacity to {pop_capacity}? This "
            "includes all army and reserve characters. Lowering POP hides "
            "excess residents but preserves their saved records.",
            parent=self.root,
        ):
            return

        try:
            self._apply_current_unit()
            updated_count = self.document.set_all_equipment_pop_capacities(
                pop_capacity
            )
        except ValueError as error:
            messagebox.showerror(
                "Could not set POP capacities", str(error), parent=self.root
            )
            return

        self.status_text.set(f"Equipped item POP capacities updated: {updated_count}")
        if self.selected_slot is not None:
            self._show_unit(self.selected_slot)

    def set_all_character_levels(self) -> None:
        if self.document is None:
            messagebox.showinfo("No save loaded", "Open a save file first.")
            return

        level = simpledialog.askinteger(
            "Set all character levels",
            f"New level (1-{MAX_LEVEL}):",
            minvalue=1,
            maxvalue=MAX_LEVEL,
            parent=self.root,
        )
        if level is None:
            return
        if not messagebox.askyesno(
            "Confirm character level change",
            f"Set every army and reserve character to level {level} and "
            "approximately scale their saved stats by the new/current level "
            "ratio? This is not the game's exact class and reincarnation "
            "growth calculation. Max Stats is a separate action. Equipment, "
            "aptitudes, and extracts are not changed. Save a backup first.",
            parent=self.root,
        ):
            return

        try:
            self._apply_current_unit()
            updated_count = (
                self.document.set_all_unit_levels_and_approximate_stats(level)
            )
        except ValueError as error:
            messagebox.showerror(
                "Could not set character levels", str(error), parent=self.root
            )
            return

        self._refresh_unit_list()
        if self.selected_slot is not None:
            self._show_unit(self.selected_slot)
        self.status_text.set(
            f"Character levels and approximate stats updated: {updated_count}"
        )

    def max_selected_character_parameters(self) -> None:
        if self.document is None or self.selected_slot is None:
            messagebox.showinfo(
                "No character selected", "Open a save and select a character."
            )
            return

        info = self.document.unit_info(self.selected_slot)
        if not messagebox.askyesno(
            "Set character stats",
            f"Raise {info['name']}'s base stats to at least "
            f"{MAX_UNIT_STAT_VALUE:,} and accumulated Extract bonuses to the "
            "verified maximum-stat thresholds? Values already above their "
            "targets remain unchanged. After recalculation, the level-9999 "
            "test character reached HP 810,055,112 and 99,999,999 for SP and "
            "the other stats. Results may vary by character. Save a backup "
            "first.",
            parent=self.root,
        ):
            return

        try:
            self._apply_current_unit(apply_level=False)
            changed = self.document.set_unit_stats_to_target(self.selected_slot)
        except ValueError as error:
            messagebox.showerror(
                "Could not set character stats", str(error), parent=self.root
            )
            return

        self._show_unit(self.selected_slot)
        self.status_text.set(
            "Selected character base stats and Extract bonuses raised to "
            "maximum-stat targets"
            if changed
            else "Selected character base stats and Extract bonuses were "
            "already at or above their targets"
        )

    def max_all_character_parameters(self) -> None:
        if self.document is None:
            messagebox.showinfo("No save loaded", "Open a save file first.")
            return
        if not messagebox.askyesno(
            "Set all character stats",
            f"Raise every army and reserve character's base stats to at least "
            f"{MAX_UNIT_STAT_VALUE:,} and accumulated Extract bonuses to the "
            "verified maximum-stat thresholds? Values already above their "
            "targets remain unchanged. After recalculation, the level-9999 "
            "test character reached HP 810,055,112 and 99,999,999 for SP and "
            "the other stats. Results may vary by character. Save a backup "
            "first.",
            parent=self.root,
        ):
            return

        try:
            self._apply_current_unit(apply_level=False)
            updated_count = self.document.set_all_unit_stats_to_target()
        except ValueError as error:
            messagebox.showerror(
                "Could not set character stats", str(error), parent=self.root
            )
            return

        if self.selected_slot is not None:
            self._show_unit(self.selected_slot)
        self.status_text.set(
            "Character base stats and Extract bonuses raised to maximum-stat "
            f"targets: "
            f"{updated_count} characters"
        )

    def _apply_current_unit(self, *, apply_level: bool = True) -> None:
        if self.document is None or self.selected_slot is None:
            return
        level = (
            self._integer(self.unit_level_value.get(), "Level")
            if apply_level
            else int(self.document.unit_info(self.selected_slot)["level"])
        )
        mana = self._integer(self.unit_mana_value.get(), "Mana")
        weapons = [
            (
                self._integer(level_var.get(), "Weapon level"),
                self._integer(aptitude_var.get(), "Weapon aptitude"),
            )
            for level_var, aptitude_var in self.weapon_vars
        ]
        equipment = [
            (
                self._integer(item_id.get(), "Item ID"),
                self._integer(item_level.get(), "Item level"),
                self._integer(item_type.get(), "Item type"),
                self._integer(rank.get(), "Item rank"),
            )
            for item_id, item_level, item_type, rank in self.equipment_vars
        ]
        current_rarities = self.document.equipment_rarity_values(
            self.selected_slot
        )
        current_pop_capacities = self.document.equipment_pop_capacities(
            self.selected_slot
        )
        rarities = []
        pop_capacities = []
        for item, rarity_var, current_rarity, pop_var, current_pop in zip(
            equipment,
            self.equipment_rarity_vars,
            current_rarities,
            self.equipment_pop_vars,
            current_pop_capacities,
        ):
            rarity_text = rarity_var.get().strip()
            if item[0] == 0 and not rarity_text:
                rarities.append(current_rarity)
            else:
                rarities.append(self._integer(rarity_text, "Item rarity"))
            pop_text = pop_var.get().strip()
            if item[0] == 0 and not pop_text:
                pop_capacities.append(current_pop)
            else:
                pop_capacities.append(
                    self._integer(pop_text, "Item POP capacity")
                )
        unit_stats = [
            self._integer(variable.get(), name)
            for name, variable in zip(UNIT_STAT_NAMES, self.unit_stat_vars)
        ]
        if unit_stats == self.document.unit_stat_values(self.selected_slot):
            unit_stats = None
        extract_stats = [
            self._integer(variable.get(), f"{name} extract bonus")
            for name, variable in zip(
                UNIT_STAT_NAMES, self.unit_extract_stat_vars
            )
        ]
        if extract_stats == self.document.unit_extract_stat_values(
            self.selected_slot
        ):
            extract_stats = None
        current_hp_sp = (
            self._integer(self.unit_current_hp_value.get(), "Current HP"),
            self._integer(self.unit_current_sp_value.get(), "Current SP"),
        )
        if current_hp_sp == self.document.unit_current_hp_sp(self.selected_slot):
            current_hp_sp = None
        movement_values = [
            (
                self._integer(base_value.get(), f"{name} base"),
                self._integer(effective_value.get(), f"{name} effective"),
            )
            for name, (base_value, effective_value) in zip(
                UNIT_MOVEMENT_STAT_NAMES, self.unit_movement_vars
            )
        ]
        if movement_values == self.document.unit_movement_values(
            self.selected_slot
        ):
            movement_values = None
        attack_range = self._integer(
            self.unit_attack_range_value.get(), "Attack range"
        )
        if attack_range == self.document.unit_attack_range(self.selected_slot):
            attack_range = None
        self.document.set_unit(
            self.selected_slot,
            level,
            mana,
            weapons,
            unit_stats,
            movement_values=movement_values,
            attack_range=attack_range,
            current_hp_sp=current_hp_sp,
            extract_stats=extract_stats,
        )
        self.document.set_equipment(
            self.selected_slot,
            equipment,
            rarities,
            pop_capacities,
        )
        for item_name, values in zip(
            self.equipment_name_vars,
            self.document.equipment_values(self.selected_slot),
        ):
            item_name.set(self._equipment_catalog_name(values[0]))
        for variable, value in zip(
            self.unit_stat_vars,
            self.document.unit_stat_values(self.selected_slot),
        ):
            variable.set(str(value))
        for variable, value in zip(
            self.unit_extract_stat_vars,
            self.document.unit_extract_stat_values(self.selected_slot),
        ):
            variable.set(str(value))
        for variable, value in zip(
            self.unit_calculated_stat_vars,
            self.document.unit_calculated_stat_values(self.selected_slot),
        ):
            variable.set(str(value))
        current_hp, current_sp = self.document.unit_current_hp_sp(
            self.selected_slot
        )
        self.unit_current_hp_value.set(str(current_hp))
        self.unit_current_sp_value.set(str(current_sp))
        for variables, values in zip(
            self.unit_movement_vars,
            self.document.unit_movement_values(self.selected_slot),
        ):
            variables[0].set(str(values[0]))
            variables[1].set(str(values[1]))
        self.unit_attack_range_value.set(
            str(self.document.unit_attack_range(self.selected_slot))
        )
        info = self.document.unit_info(self.selected_slot)
        selected_indices = self.unit_list.curselection()
        list_index = self.unit_slots.index(self.selected_slot)
        if list_index < self.unit_list.size():
            self.unit_list.delete(list_index)
            self.unit_list.insert(
                list_index,
                f"{self.selected_slot + 1:03}  {info['name']}  Lv {info['level']}",
            )
            for selected_index in selected_indices:
                self.unit_list.selection_set(selected_index)
        self.status_text.set("Changes applied")

    def _bind_hotkey(self, sequence: str, action: Callable[[], None]) -> None:
        def invoke(_event: tk.Event) -> str | None:
            focused = self.root.focus_get()
            if focused is not None and focused.winfo_toplevel() != self.root:
                return None
            action()
            return "break"

        self.root.bind_all(sequence, invoke)

    @staticmethod
    def _bind_field_commit(
        widget: ttk.Entry, callback: Callable[[], None]
    ) -> None:
        widget.bind("<FocusOut>", lambda _event: callback(), add="+")

        def commit_on_return(_event: tk.Event) -> str:
            callback()
            return "break"

        widget.bind("<Return>", commit_on_return, add="+")

    def _bind_character_field(self, widget: ttk.Entry) -> None:
        self._bind_field_commit(widget, self._commit_character_fields)

    def _commit_character_fields(self) -> None:
        if self.document is None or self.selected_slot is None:
            return
        try:
            self._apply_current_unit()
        except ValueError as error:
            messagebox.showerror(
                "Invalid character values", str(error), parent=self.root
            )

    def _commit_hl(self) -> None:
        if self.document is None:
            return
        try:
            self.document.set_hl(self._integer(self.hl_value.get(), "HL"))
        except ValueError as error:
            messagebox.showerror("Invalid HL value", str(error), parent=self.root)
            return
        self.status_text.set("HL change applied")

    def _commit_item_points(self) -> None:
        if self.document is None:
            return
        try:
            self.document.set_item_points(
                self._integer(self.item_points_value.get(), "Item Points")
            )
        except ValueError as error:
            messagebox.showerror(
                "Invalid Item Points value", str(error), parent=self.root
            )
            return
        self.status_text.set("Item Points change applied")

    def save_copy(self) -> None:
        if self.document is None:
            messagebox.showinfo("No save loaded", "Open a save file first.")
            return
        try:
            hl = self._integer(self.hl_value.get(), "HL")
            item_points = self._integer(
                self.item_points_value.get(), "Item Points"
            )
            self.document.set_hl(hl)
            self.document.set_item_points(item_points)
            self._apply_current_unit()
        except ValueError as error:
            messagebox.showerror("Invalid values", str(error))
            return

        output = filedialog.asksaveasfilename(
            title="Save edited copy as a new slot",
            initialdir=str(self.document.path.parent),
            initialfile=self.document.suggested_output_name(),
            defaultextension=".sav",
            filetypes=[("Disgaea 5 saves", "*.sav"), ("All files", "*.*")],
        )
        if not output:
            return
        try:
            saved_path = self.document.write_new_file(output)
        except (OSError, ValueError) as error:
            messagebox.showerror("Could not save edited copy", str(error))
            return
        self.status_text.set(f"Saved new file: {saved_path.name}")
        messagebox.showinfo(
            "Save copy created",
            f"Edited save written to:\n{saved_path}\n\n"
            "The original save was not changed.",
        )

    @staticmethod
    def _integer(value: str, label: str) -> int:
        try:
            return int(value.strip())
        except ValueError as error:
            raise ValueError(f"{label} must be a whole number") from error


def main() -> None:
    root = tk.Tk()
    SaveEditor(root)
    root.mainloop()


if __name__ == "__main__":
    main()
