from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk
from typing import Callable

from .savefile import (
    EQUIPMENT_COUNT,
    INNOCENCE_WAREHOUSE_COUNT,
    MAX_EQUIPMENT_LEVEL,
    MAX_LEVEL,
    MAX_STAT_INNOCENT_LEVEL,
    MAX_UNIT_STAT_VALUE,
    BATCH_INNOCENT_TYPES,
    UNIT_STAT_NAMES,
    WEAPON_COUNT,
    SaveDocument,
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
        self.weapon_vars: list[tuple[tk.StringVar, tk.StringVar]] = []
        self.equipment_vars: list[
            tuple[tk.StringVar, tk.StringVar, tk.StringVar, tk.StringVar]
        ] = []

        self._build_ui()

    def _build_ui(self) -> None:
        top = ttk.Frame(self.root, padding=10)
        top.pack(fill="x")
        ttk.Button(top, text="Open save...", command=self.open_save).pack(side="left")
        ttk.Button(top, text="Save as new slot...", command=self.save_copy).pack(
            side="left", padx=(8, 0)
        )
        ttk.Button(
            top,
            text="Subdue equipped residents...",
            command=self.subdue_all_equipped_residents,
        ).pack(side="left", padx=(8, 0))
        ttk.Button(
            top,
            text="Set all equipped levels...",
            command=self.set_all_equipment_levels,
        ).pack(side="left", padx=(8, 0))
        ttk.Button(
            top,
            text="Set all levels + max stats...",
            command=self.set_all_character_levels,
        ).pack(side="left", padx=(8, 0))
        ttk.Button(
            top,
            text="Innocence Warehouse...",
            command=self.open_innocence_warehouse,
        ).pack(side="left", padx=(8, 0))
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
        ttk.Entry(resources, textvariable=self.hl_value, width=22).grid(
            row=0, column=1, padx=(6, 14)
        )
        ttk.Label(resources, text="Item Points").grid(row=0, column=2, sticky="w")
        ttk.Entry(resources, textvariable=self.item_points_value, width=14).grid(
            row=0, column=3, padx=6
        )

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

        editor_container = ttk.Frame(body)
        editor_container.grid(row=0, column=1, sticky="nsew", padx=(10, 0))
        editor_container.columnconfigure(0, weight=1)
        editor_container.rowconfigure(0, weight=1)

        editor_canvas = tk.Canvas(editor_container, highlightthickness=0)
        editor_canvas.grid(row=0, column=0, sticky="nsew")
        editor_scrollbar = ttk.Scrollbar(
            editor_container, orient="vertical", command=editor_canvas.yview
        )
        editor_scrollbar.grid(row=0, column=1, sticky="ns")
        editor_canvas.configure(yscrollcommand=editor_scrollbar.set)

        editor = ttk.Frame(editor_canvas)
        editor_window = editor_canvas.create_window(
            (0, 0), window=editor, anchor="nw"
        )
        editor.bind(
            "<Configure>",
            lambda _event: editor_canvas.configure(
                scrollregion=editor_canvas.bbox("all")
            ),
        )
        editor_canvas.bind(
            "<Configure>",
            lambda event: editor_canvas.itemconfigure(
                editor_window, width=event.width
            ),
        )
        editor.columnconfigure(0, weight=1)

        character = ttk.LabelFrame(editor, text="Character", padding=8)
        character.grid(row=0, column=0, sticky="ew")
        ttk.Label(character, text="Level").grid(row=0, column=0, sticky="w")
        ttk.Entry(character, textvariable=self.unit_level_value, width=10).grid(
            row=0, column=1, padx=(6, 14)
        )
        ttk.Label(character, text="Mana").grid(row=0, column=2, sticky="w")
        ttk.Entry(character, textvariable=self.unit_mana_value, width=16).grid(
            row=0, column=3, padx=(6, 14)
        )
        ttk.Label(character, text="Class ID").grid(row=0, column=4, sticky="w")
        ttk.Label(character, textvariable=self.class_value).grid(
            row=0, column=5, padx=6, sticky="w"
        )
        ttk.Button(
            character,
            text="Max stats...",
            command=self.max_selected_character_parameters,
        ).grid(row=0, column=6, padx=(8, 0))
        ttk.Button(
            roster,
            text="Max stats for all...",
            command=self.max_all_character_parameters,
        ).grid(row=1, column=0, columnspan=2, sticky="ew", pady=(6, 0))

        stats = ttk.LabelFrame(editor, text="Character stats", padding=8)
        stats.grid(row=1, column=0, sticky="ew", pady=(8, 0))
        for index, name in enumerate(UNIT_STAT_NAMES):
            row, column = divmod(index, 2)
            label_column = column * 2
            value = tk.StringVar()
            self.unit_stat_vars.append(value)
            ttk.Label(stats, text=name).grid(
                row=row, column=label_column, sticky="w", padx=(0, 4), pady=1
            )
            ttk.Entry(stats, textvariable=value, width=18).grid(
                row=row, column=label_column + 1, sticky="w", padx=(0, 18), pady=1
            )
        ttk.Button(
            stats,
            text="Apply character changes",
            command=self.apply_character_changes,
        ).grid(row=0, column=4, rowspan=4, sticky="ns", padx=(4, 0))

        weapons = ttk.LabelFrame(editor, text="Weapon mastery", padding=8)
        weapons.grid(row=2, column=0, sticky="ew", pady=(8, 0))
        ttk.Label(weapons, text="Type").grid(row=0, column=0, sticky="w")
        ttk.Label(weapons, text="Level (0–101)").grid(row=0, column=1, sticky="w")
        ttk.Label(weapons, text="Aptitude (0–255)").grid(row=0, column=2, sticky="w")
        for index in range(WEAPON_COUNT):
            level = tk.StringVar()
            aptitude = tk.StringVar()
            self.weapon_vars.append((level, aptitude))
            ttk.Label(weapons, text=f"Weapon {index + 1}").grid(
                row=index + 1, column=0, sticky="w", pady=1
            )
            ttk.Entry(weapons, textvariable=level, width=12).grid(
                row=index + 1, column=1, sticky="w", pady=1
            )
            ttk.Entry(weapons, textvariable=aptitude, width=12).grid(
                row=index + 1, column=2, sticky="w", pady=1
            )

        equipment = ttk.LabelFrame(editor, text="Equipped items", padding=8)
        equipment.grid(row=3, column=0, sticky="ew", pady=(8, 0))
        ttk.Label(equipment, text="Slot").grid(row=0, column=0, sticky="w")
        ttk.Label(equipment, text="Internal item ID").grid(
            row=0, column=1, sticky="w"
        )
        ttk.Label(equipment, text="Level (0–9999)").grid(
            row=0, column=2, sticky="w"
        )
        ttk.Label(equipment, text="Type").grid(row=0, column=3, sticky="w")
        ttk.Label(equipment, text="Rank (0–39)").grid(row=0, column=4, sticky="w")
        for index in range(EQUIPMENT_COUNT):
            item_id = tk.StringVar()
            item_level = tk.StringVar()
            item_type = tk.StringVar()
            rank = tk.StringVar()
            self.equipment_vars.append((item_id, item_level, item_type, rank))
            ttk.Label(equipment, text=f"Item {index + 1}").grid(
                row=index + 1, column=0, sticky="w", pady=1
            )
            ttk.Entry(equipment, textvariable=item_id, width=12).grid(
                row=index + 1, column=1, sticky="w", pady=1
            )
            ttk.Entry(equipment, textvariable=item_level, width=12).grid(
                row=index + 1, column=2, sticky="w", pady=1
            )
            ttk.Entry(
                equipment, textvariable=item_type, width=10, state="readonly"
            ).grid(row=index + 1, column=3, sticky="w", pady=1)
            ttk.Entry(equipment, textvariable=rank, width=12).grid(
                row=index + 1, column=4, sticky="w", pady=1
            )
            ttk.Button(
                equipment,
                text="Residents...",
                command=lambda item_index=index: self.edit_residents(item_index),
            ).grid(row=index + 1, column=5, padx=(8, 0), pady=1)

        ttk.Button(
            equipment,
            text="Add one stat Innocent...",
            command=self.add_stat_innocent_to_selected_item,
        ).grid(
            row=EQUIPMENT_COUNT + 1,
            column=0,
            columnspan=3,
            sticky="ew",
            pady=(6, 0),
        )
        ttk.Button(
            equipment,
            text="Batch add stat Innocents...",
            command=self.add_stat_innocents_to_selected_unit,
        ).grid(
            row=EQUIPMENT_COUNT + 1,
            column=3,
            columnspan=3,
            sticky="ew",
            pady=(6, 0),
        )

        ttk.Label(
            editor,
            text=(
                "Equipment IDs are raw game IDs; changing an ID does not copy item "
                "properties. Innocence Warehouse... edits the separate stored residents."
            ),
            wraplength=560,
            foreground="#8a4b08",
        ).grid(row=4, column=0, sticky="w", pady=(8, 0))

        ttk.Label(
            self.root,
            text="The editor only writes a new file. Close the game before loading the edited slot.",
            padding=(12, 0, 12, 10),
        ).pack(anchor="w")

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
        ttk.Radiobutton(
            dialog,
            text="Fill all available slots, cycling through selected types",
            variable=mode,
            value="selected",
        ).grid(row=1, column=0, columnspan=2, padx=10, pady=3, sticky="w")
        ttk.Radiobutton(
            dialog,
            text="Randomly fill every available slot (duplicates allowed)",
            variable=mode,
            value="random",
        ).grid(row=2, column=0, columnspan=2, padx=10, pady=3, sticky="w")

        type_variables: list[tuple[int, tk.BooleanVar]] = []
        type_checkbuttons: list[ttk.Checkbutton] = []
        for index, (innocent_id, name, stat) in enumerate(BATCH_INNOCENT_TYPES):
            variable = tk.BooleanVar(value=False)
            type_variables.append((innocent_id, variable))
            checkbutton = ttk.Checkbutton(
                dialog,
                text=f"{name} ({stat})",
                variable=variable,
            )
            checkbutton.grid(
                row=4 + index // 2,
                column=index % 2,
                padx=10,
                pady=2,
                sticky="w",
            )
            type_checkbuttons.append(checkbutton)

        def set_all_types(selected: bool) -> None:
            for _, variable in type_variables:
                variable.set(selected)

        options_button = ttk.Menubutton(dialog, text="Options")
        options_menu = tk.Menu(options_button, tearoff=False)
        options_menu.add_command(
            label="Select all", command=lambda: set_all_types(True)
        )
        options_menu.add_command(
            label="Deselect all", command=lambda: set_all_types(False)
        )
        options_button.configure(menu=options_menu)
        options_button.grid(
            row=3, column=0, columnspan=2, padx=10, sticky="e"
        )

        def update_type_controls() -> None:
            state = "normal" if mode.get() == "selected" else "disabled"
            for checkbutton in type_checkbuttons:
                checkbutton.configure(state=state)
            options_button.configure(state=state)

        for child in dialog.winfo_children():
            if isinstance(child, ttk.Radiobutton):
                child.configure(command=update_type_controls)

        buttons = ttk.Frame(dialog, padding=(10, 6, 10, 10))
        buttons.grid(
            row=4 + (len(type_variables) + 1) // 2,
            column=0,
            columnspan=2,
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

    def set_all_character_levels(self) -> None:
        if self.document is None:
            messagebox.showinfo("No save loaded", "Open a save file first.")
            return

        level = simpledialog.askinteger(
            "Set all character levels and stats",
            f"New level (1-{MAX_LEVEL}):",
            minvalue=1,
            maxvalue=MAX_LEVEL,
            parent=self.root,
        )
        if level is None:
            return
        if not messagebox.askyesno(
            "Confirm level and max stat change",
            f"Set every army and reserve character to level {level} and "
            f"raise HP, SP, ATK, DEF, INT, RES, HIT, SPD, and their base values "
            f"to at least {MAX_UNIT_STAT_VALUE:,}? Values already above this "
            "will remain unchanged. The game recalculates current stats "
            "from base values when loading. Current HP/SP are updated only if "
            "they were full or exceed the new maximum. Equipment, aptitudes, "
            "extracts, and other bonuses are separate. Save a backup first.",
            parent=self.root,
        ):
            return

        try:
            self._apply_current_unit(apply_level=False)
            level_count, stat_count = (
                self.document.set_all_unit_levels_and_max_stats(level)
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
            f"Character levels updated: {level_count}; "
            f"max stats updated: {stat_count}"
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
            f"Set {info['name']}'s saved HP, SP, ATK, DEF, INT, RES, HIT, and "
            f"SPD and their base values to at least {MAX_UNIT_STAT_VALUE:,}? "
            "Values already above this will remain unchanged. The game "
            "recalculates current stats from base values when loading. "
            "Current HP/SP are updated only "
            "if they were full or exceed the new maximum. Equipment, "
            "aptitudes, extracts, and other bonuses are separate. Save a "
            "backup first.",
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
            f"Selected character stats raised to at least "
            f"{MAX_UNIT_STAT_VALUE:,}"
            if changed
            else f"Selected character stats were already at or above "
            f"{MAX_UNIT_STAT_VALUE:,}"
        )

    def apply_character_changes(self) -> None:
        try:
            self._apply_current_unit()
        except ValueError as error:
            messagebox.showerror(
                "Invalid character values", str(error), parent=self.root
            )

    def max_all_character_parameters(self) -> None:
        if self.document is None:
            messagebox.showinfo("No save loaded", "Open a save file first.")
            return
        if not messagebox.askyesno(
            "Set all character stats",
            f"Set every army and reserve character's HP, SP, ATK, DEF, INT, "
            f"RES, HIT, SPD, and corresponding base stats to "
            f"at least {MAX_UNIT_STAT_VALUE:,}? Values already above this "
            "will remain unchanged. The game recalculates current stats "
            "from base values when loading. Current HP/SP are updated only "
            "if they were full or "
            "exceed the new maximum. Equipment, aptitudes, extracts, and "
            "other bonuses are separate. Save a backup first.",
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
            f"Character stats raised to at least {MAX_UNIT_STAT_VALUE:,}: "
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
        unit_stats = [
            self._integer(variable.get(), name)
            for name, variable in zip(UNIT_STAT_NAMES, self.unit_stat_vars)
        ]
        if unit_stats == self.document.unit_stat_values(self.selected_slot):
            unit_stats = None
        self.document.set_unit(
            self.selected_slot, level, mana, weapons, unit_stats
        )
        self.document.set_equipment(self.selected_slot, equipment)
        for variable, value in zip(
            self.unit_stat_vars,
            self.document.unit_stat_values(self.selected_slot),
        ):
            variable.set(str(value))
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
