# Disgaea 5 Complete Save Editor

A small, offline Tkinter utility for Windows and Python 3.10+ that reads
Disgaea 5 Complete PC save files and writes edited copies. It uses only Python's
standard library.

## Run

From the directory containing the checkout folder (for this workspace,
`D:\Projects`):

```powershell
python -m d5_save_editor.app
```

Open `Save_###.sav` or `AutoSave.sav` from:

```text
%APPDATA%\Nippon Ichi Software, Inc\Disgaea 5 Complete\<Steam account ID>\SaveData
```

The first version edits:

- HL (64-bit) and Item Points
- Character level, Mana, and editable saved stats (HP, SP, ATK, DEF, INT, RES,
  HIT, and SPD)
- A batch action to set levels for all army and reserve characters and set
  their current and base stats to the 10,000,000 cap
- Actions to set one character's or all army/reserve characters' saved stats
  to the 10,000,000 cap
- Ten weapon mastery levels and aptitudes
- The five equipped-item IDs, levels, types, and ranks for a selected character
- A batch action to set equipped-item levels across army and reserve characters
- The serialized resident records on each equipped item, including resident
  ID, unsubdued level, maximum growth, and subdued state; resident actions
  respect each item's stored Pop capacity
- Actions to add a selected stat Innocent to one equipped item, or all missing
  stat Innocent types to the selected character's equipped items
- A batch action to move active residents (up to each item's stored Pop
  capacity) from equipped and unequipped saved items into free Innocence
  Warehouse slots, leaving one slot empty
- A bulk action to subdue active residents on equipped items for every
  army and reserve character
- A separate Innocence Warehouse browser for editing existing value/growth
  fields, plus a bulk subdued action

The editor exposes direct resident editing for equipped items and can move
residents from equipped and unequipped saved items, but it does not expose a
separate item warehouse editor. The Innocence Warehouse browser covers its
256-record table, edits value/growth fields, and preserves unmapped bytes; the
batch transfer currently reserves one slot pending in-game validation of full
capacity.
If there are more residents than transfer slots, it moves equipped residents
first, then moves what fits from unequipped items and leaves the rest on their
items. Maximized residents on equipped items are left in place when their
saved value reaches a known type cap; the same residents on unequipped items
can still be moved. This check uses known caps from the
[D5ModKit HABIT schema](https://github.com/eraser4521/D5ModKit/blob/main/d5lib/schemas/HABIT.json)
and applies to the saved level/value field, not the separate growth field.
Warehouse subduing uses the item-resident flag at byte `+0x13`; the earlier
`+0x03` mapping caused a crash when applied to all entries. The corrected
mapping still needs in-game validation. Any resident whose saved amount is 1
is protected from transfer, regardless of ID, to avoid moving special
Innocents whose IDs are not mapped. Bulk subduing still skips known Unique
Innocents (IDs 202 through 252 with value 1); the green Hostage Negotiator in
the supplied screenshot maps to ID 229.
`SystemSave.sav` is not edited. Equipment IDs are raw game IDs; the editor does
not validate them against the game's item database, and changing an ID does not
copy the other item's properties. Item levels can be set from 0 to 9999.

The batch level action sets every army and reserve character to the chosen
level and raises both current and base stat fields to at least 10,000,000.
Individual and batch max-stat actions also raise both fields to that minimum;
values already above 10,000,000 are preserved. The game recalculates current
stats from base values on load. Editing HP/SP updates current HP/SP if they
were full, or caps them at the new maximum. Equipment and other bonuses are
separate.
The references are the
[Steam stat discussion](https://steamcommunity.com/app/803600/discussions/0/1748980761809715801/)
and the [D5ModKit unit-field notes](https://github.com/eraser4521/D5ModKit/blob/main/d5lib/native/d5auto.c).

Click **Residents...** beside an equipped item to edit its active resident
slots, limited to that item's stored Pop capacity. The serialized save has nine
resident records per item, but records beyond Pop capacity stay hidden and are
preserved when editing. Capacity is read from the item's save record rather
than inferred from its rarity. Resident IDs are raw game values (0 means empty); the
editor preserves unmapped bytes in each resident record. Use **Innocence
Warehouse...** for the separate stored innocence entries; these are not
residents attached to equipped items.
Its **Subdue all...** action sets the subdued flag on eligible active entries,
leaving Unique Innocents unchanged.
Click **Add one stat Innocent...** to choose an equipped item with free Pop
capacity and a named single-stat type. The editor adds one subdued Innocent at
the documented 50,000 level cap to the next empty active slot; run it again to
add another copy of that type. **Batch add stat Innocents...** lets you select
one or more stat-boosting types to fill every available active Pop slot,
cycling through the selection, or randomly fill each slot (duplicates
allowed). It includes the eight single-stat types plus seven dual-stat types:
Muscleman, Sprinter, Nerd, Hard Worker, Patient, Pugilist, and Sniper. These
actions use empty active slots only and
never replace existing residents or alter records beyond Pop capacity. If a
selected-type batch doesn't have enough room, it fills available active slots
and reports the missing types. Stat Innocents affect item bonuses, not the
character's saved base-stat
fields, and are subject to in-game item limits. The type IDs and level cap are
based on the
[D5ModKit HABIT schema](https://github.com/eraser4521/D5ModKit/blob/main/d5lib/schemas/HABIT.json)
and the [Steam Innocent guide](https://steamcommunity.com/sharedfiles/filedetails/?id=1550979800);
verify the generated save in-game.
Select a character to view or edit its eight saved stats in the
**Character stats** section. Click **Apply character changes** to apply the
edited character fields. Resource fields (HL and Item Points) are applied when
you click **Save as new slot...**, which writes the changes to a new save file.

## Safety

The editor never overwrites the selected input save. “Save as new slot…” uses an
exclusive create and refuses to replace an existing file. The suggested output
is the next unused `Save_###.sav` in the same folder, so the game can load it as
a separate slot. Close the game before loading the edited slot.

Keep a separate backup of your saves before using any editor.

## Verify

Run the focused tests from the directory containing the checkout folder:

```powershell
python -m unittest discover -s .\d5_save_editor\tests
```

## Format references

- [D5 Mod Kit save parser and format notes](https://github.com/eraser4521/D5ModKit/blob/main/d5lib/savegame.py)
- [D5 Mod Kit executable/save analysis](https://github.com/eraser4521/D5ModKit/blob/main/docs/EXE_ANALYSIS.md)
- [Disgaea 5 save dumper](https://github.com/qeedquan/game_format_dumpers/blob/master/disgaea5/save-dumper.go)
- [Disgaea 5 Complete Cheat Engine table discussion](https://fearlessrevolution.com/viewtopic.php?f=4&t=6692)

The linked `disgaea-pc-tools` project targets the original Disgaea PC release,
not Disgaea 5 Complete.
