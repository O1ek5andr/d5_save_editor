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

You can also double-click `run_editor.bat` inside the project folder.

The editor opens maximized. Character stats, weapon mastery, and equipped
items use a compact layout intended to keep resident controls visible without
scrolling on a typical desktop display.

Open `Save_###.sav` or `AutoSave.sav` from:

```text
%APPDATA%\Nippon Ichi Software, Inc\Disgaea 5 Complete\<Steam account ID>\SaveData
```

The first version edits:

- HL (64-bit) and Item Points
- Character level, Mana, editable current HP/SP, editable base stats and
  accumulated extract bonuses, and the last calculated stats saved by the
  game (HP, SP, ATK, DEF, INT, RES, HIT, and SPD)
- Character movement and combat values: base/effective Move, Jump, Throw,
  Counter, and Critical %, plus Attack range before weapon bonuses
- A batch action to set levels for all army and reserve characters, with
  approximate scaling of their current and base stats
- Actions to raise one character's or all army/reserve characters' base stats
  to at least 10,000,000 and accumulated Extract bonuses to verified
  maximum-stat thresholds
- Ten weapon mastery levels and aptitudes
- The five equipped-item IDs, levels, types, catalog ranks (0–140), Rare
  values, and POP capacities for a selected character
- An Item Bag browser to search stored items, edit their properties and
  residents, duplicate an item with its full record, or fill every empty slot
  with copies of the selected item (Ctrl+B)
- A batch action to set equipped-item levels across army and reserve characters
- A batch action to set the Rare value on every equipped item across army and
  reserve characters (Ctrl+R)
- A batch action to set POP capacity on every equipped item across army and
  reserve characters (Ctrl+P)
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

The movement and combat editor shows base and effective values separately for
Move, Jump, Throw, Counter, and Critical; Attack range is a single saved value.
Effective values can include item bonuses.
Current HP and SP are editable separately from their calculated maximums.
The editable base stat and accumulated extract bonus fields are separate.
Extract bonuses are the permanent values already applied to the character;
editing them does not change an unused extract item's potency. The neighboring
read-only fields show calculated values last saved by the game, which may
change by a different amount than the popup when an extract is used. The
in-game status screen may also show different totals after applying equipment
and other bonuses.
Attack range is the character's normal range before weapon bonuses.

The Item Bag browser edits existing stored items and duplicates selected
records byte-for-byte, including hidden fields and residents. The bundled
catalog supplies names for equipment and listed consumable, Item World, and
Chara World items. Its batch fill action copies the selected record into every
empty slot. Changing an item ID
does not rebuild hidden item properties; verify such edits in-game. There is
no delete action. The Innocence Warehouse browser covers its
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
`SystemSave.sav` is not edited. Click **Item...** beside an equipment slot to
search the bundled `items_catalog.txt` by name, type, ID, or rank. The same
catalog supplies names in the Item Bag browser, including non-equipment items.
If the bundled catalog is absent, the picker can load an extracted `item.dat`
or another text catalog. **Change** sets the selected
item's ID, type, and known rank while preserving the slot's level and
Innocents. **Replace** sets the catalog identity/rank, resets level to 0, and
clears all resident records. Ranks 1–40 are mapped from the standard item-rank
progression, and Carnage IDs map to ranks 101–140. The local text catalog does
not specify ranks for every special/DLC item; those entries display an unknown
rank and keep the save slot's existing rank when selected. Manual item IDs
remain available, but changing an ID does not rebuild hidden item properties;
verify edited items in-game. Each equipped item also has an editable **Rare**
value, separate from rank and Pop capacity. Values 0–24 display as Common,
25–49 as Rare, 50–99 as Legend, and 100 as Epic. **POP** capacity is editable
from 0 to 8. Lowering it hides residents beyond the new limit but preserves
their serialized records. Item levels can be set from 0 to 9999. The older
[GameFAQs rank chart](https://gamefaqs.gamespot.com/ps4/835980-disgaea-5-alliance-of-vengeance/map/12096-item-rank-chart)
and [detailed Scribd chart](https://www.scribd.com/document/352730965/Item-Rank-Chart-Detailed)
cover the standard item-rank progression. The picker takes equipment names and
IDs from the local catalog and derives known ranks from its regular/Carnage ID
sections. Items not in the catalog are shown as `Unknown item (ID n)` so their
IDs remain visible and searchable. The optional binary catalog parser follows the
[D5ModKit item schema](https://github.com/eraser4521/D5ModKit/blob/main/d5lib/schemas/item.json).

The batch level action sets every army and reserve character to the chosen
level and approximately scales their current and base stats. Individual and
batch max-stat actions raise editable base stats to at least 10,000,000 and
accumulated Extract bonuses to per-stat thresholds observed in `Save_077`;
higher values are preserved. After game recalculation, the level-9999 test
character reached HP 810,055,112 and 99,999,999 for SP and the other stats.
Other characters may calculate differently. The read-only calculated fields
show the game's last saved result; equipment and other bonuses may change the
in-game totals.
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
Character, stat, weapon, and equipment edits are applied when you press Enter
or move focus out of the edited field. HL and Item Points apply the same way.
The **Set all character levels** action only sets levels and approximately
scales stats; use **Max stats** separately when needed. Changes are held in
memory until you choose **Save as new slot...**, which writes them to a new
save file.

Keyboard shortcuts:

| Action | Shortcut |
| --- | --- |
| Open save | Ctrl+O |
| Save copy | Ctrl+Shift+S |
| Subdue equipped residents | Ctrl+Shift+U |
| Set all equipped item levels | Ctrl+E |
| Set all character levels | Ctrl+L |
| Max stats for selected character | Ctrl+M |
| Max stats for all characters | Ctrl+Shift+M |
| Open Innocence Warehouse | Ctrl+I |

## Safety

The editor never overwrites the selected input save. “Save as new slot…” uses an
exclusive create and refuses to replace an existing file. The suggested output
is the next unused `Save_###.sav` in the same folder, so the game can load it as
a separate slot. Close the game before loading the edited slot.

Keep a separate backup of your saves before using any editor.

For step-by-step installation and editing instructions, see
[STEAM_MANUAL.md](./STEAM_MANUAL.md).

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
