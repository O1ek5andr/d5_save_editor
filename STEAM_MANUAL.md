# Disgaea 5 Complete Save Editor - User Guide

This guide is for the Windows PC version of **Disgaea 5 Complete**. The editor
does not support PS4/PS5 saves or the original Disgaea PC game.

## Before you begin

1. Close Disgaea 5 Complete.
2. Make a separate backup of your save folder before editing.
3. Use the editor's output save as a new slot and confirm it loads in-game
   before replacing or removing any backup.

The editor never overwrites the save you open. It writes changes to a new save
slot only when you choose **Save as new slot...**.

## Install and start

1. Install Python 3.10 or newer for Windows from
   [python.org](https://www.python.org/downloads/). During installation, enable
   **Add python.exe to PATH**.
2. Download the [editor ZIP](https://github.com/O1ek5andr/d5_save_editor/archive/refs/heads/main.zip)
   and extract it. Name the extracted folder `d5_save_editor` if Windows added
   `-main` to its name.
3. Double-click `run_editor.bat` inside the extracted folder. Alternatively,
   open PowerShell in the folder that contains `d5_save_editor` and run:

   ```powershell
   python -m d5_save_editor.app
   ```

The editor uses only Python's standard library. The item-name catalog is
included in the project; no separate catalog download is required.

## Find and open a save

Save files are normally in:

```text
%APPDATA%\Nippon Ichi Software, Inc\Disgaea 5 Complete\<Steam account ID>\SaveData
```

In the editor, press **Ctrl+O** and select a `Save_###.sav` or `AutoSave.sav`
file. If you have multiple Steam account folders, open the save from the account
you use in-game.

## Edit and save safely

1. Select the character or item you want to edit.
2. Edit a value and press **Enter** or move focus away to apply it.
3. Review the values. Batch actions affect multiple characters or items; read
   each confirmation prompt before proceeding.
4. Choose **Save as new slot...**. The suggested filename is the next unused
   `Save_###.sav` in the same folder. Keep the suggested new filename.
5. Start the game and load that new slot from **Load Game**. Do not use
   **Continue** if it would load a different slot.

If the new slot does not appear, verify that it is in the correct account's
`SaveData` folder and that the game is closed while saving.

## Item names and equipment

- The Item Bag browser uses the bundled catalog to show names for equipment,
  Extracts, consumables, and other listed items.
- The catalog loads automatically when you open a save, so equipped-item names
  appear immediately.
- An entry shown as **Unknown item (ID n)** is not in the bundled list. Its
  saved ID is still visible; this label does not mean the save is damaged.
- In an equipped-item slot, **Change** updates the item's ID, type, and known
  rank while preserving its level and residents.
- **Replace** sets the catalog identity/rank, resets the item's level to 0,
  and clears its residents.
- Changing an item's ID does not rebuild hidden item data. Use caution, keep
  your original save, and verify changes in-game.
- Item names and ranks can vary for special or downloadable-content items.
  An unlisted rank is kept as-is when selecting an item.

## Character stats

The editor separates base stats, accumulated Extract bonuses, and the last
calculated stats saved by the game. The game may recalculate displayed totals
after loading, and equipment or other bonuses can affect those totals.

**Max stats** raises base stats and accumulated Extract bonuses. Its target
Extract values were measured from a level-9999 character; other characters may
show different final totals after the game recalculates.

## About and credits

Open **Help → About...** in the editor for project information and clickable
reference links. The editor is a community project by **O1ek5andr**, and is not
affiliated with Nippon Ichi Software or NIS America.

Research references:

- [D5ModKit save parser and format notes](https://github.com/eraser4521/D5ModKit/blob/main/d5lib/savegame.py)
- [D5ModKit executable/save analysis](https://github.com/eraser4521/D5ModKit/blob/main/docs/EXE_ANALYSIS.md)
- [Disgaea 5 save dumper by qeedquan](https://github.com/qeedquan/game_format_dumpers/blob/master/disgaea5/save-dumper.go)
- [Disgaea 5 Complete community research](https://fearlessrevolution.com/viewtopic.php?f=4&t=6692)

## Important notes

- `SystemSave.sav` is not edited.
- The editor does not change the opened save in place. Save to a new slot.
- Keep backups and test the new slot in-game before relying on it.
- If an item or stat behaves unexpectedly, close the game, restore your backup,
  and report the save slot, item ID, and steps that led to the issue.
