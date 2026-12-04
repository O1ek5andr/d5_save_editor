from __future__ import annotations

import struct
import unittest
from pathlib import Path

from d5_save_editor.itemcatalog import (
    ITEM_DAT_HEADER_SIZE,
    ITEM_DAT_RECORD_SIZE,
    ITEM_EQUIPMENT_TYPE_OFFSET,
    ITEM_ID_OFFSET,
    ITEM_NAME_EN_OFFSET,
    ITEM_NAME_SIZE,
    ITEM_RANK_OFFSET,
    parse_item_catalog,
    parse_text_item_catalog,
)


def make_catalog(records: list[tuple[int, str, int, int]]) -> bytes:
    data = bytearray(ITEM_DAT_HEADER_SIZE + len(records) * ITEM_DAT_RECORD_SIZE)
    struct.pack_into("<I", data, 0, len(records))
    for index, (item_id, name, equipment_type, rank) in enumerate(records):
        record = ITEM_DAT_HEADER_SIZE + index * ITEM_DAT_RECORD_SIZE
        struct.pack_into("<I", data, record + ITEM_ID_OFFSET, item_id)
        name_bytes = name.encode("utf-8")
        if len(name_bytes) >= ITEM_NAME_SIZE:
            raise ValueError("test item name is too long")
        data[
            record + ITEM_NAME_EN_OFFSET :
            record + ITEM_NAME_EN_OFFSET + len(name_bytes)
        ] = name_bytes
        data[record + ITEM_EQUIPMENT_TYPE_OFFSET] = equipment_type
        data[record + ITEM_RANK_OFFSET] = rank
    return bytes(data)


class ItemCatalogTests(unittest.TestCase):
    def test_parses_equipment_and_filters_non_equipment(self) -> None:
        catalog = make_catalog(
            [
                (101, "Bronze Sword", 2, 1),
                (2001, "Healing Item", 13, 1),
                (11001, "High Rank Sword", 2, 140),
            ]
        )

        entries = parse_item_catalog(catalog)

        self.assertEqual(
            [
                (entry.item_id, entry.name, entry.equipment_type, entry.rank)
                for entry in entries
            ],
            [
                (101, "Bronze Sword", 2, 1),
                (11001, "High Rank Sword", 2, 140),
            ],
        )

    def test_rejects_truncated_or_inconsistent_catalog(self) -> None:
        with self.assertRaisesRegex(ValueError, "too short"):
            parse_item_catalog(b"\x01\x00")
        with self.assertRaisesRegex(ValueError, "size mismatch"):
            parse_item_catalog(struct.pack("<I", 1) + bytes(ITEM_DAT_RECORD_SIZE - 1))

    def test_rejects_duplicate_equipment_ids(self) -> None:
        catalog = make_catalog(
            [(101, "Sword A", 2, 1), (101, "Sword B", 2, 2)]
        )

        with self.assertRaisesRegex(ValueError, "duplicate equipment ID 101"):
            parse_item_catalog(catalog)

    def test_rejects_catalog_without_supported_equipment(self) -> None:
        catalog = make_catalog([(2001, "Healing Item", 13, 1)])

        with self.assertRaisesRegex(ValueError, "no supported equipment"):
            parse_item_catalog(catalog)

    def test_text_catalog_maps_regular_and_carnage_ranks(self) -> None:
        catalog_text = """Item IDs:
-----Regular-----
Fists
101:Thimble
140:Hrimthurse
141:Unranked Fist
Fun Weapons (Fists)
5206:Special Fist
Staves
702:Cute fearlessrevolution
------Carnage Dimension-----
Carnage Fists
10101:Thimble
10140:Hrimthurse
10141:Unranked Fist
Item Picture:
Fists
3000:Fist
"""

        entries = parse_text_item_catalog(catalog_text)
        by_id = {entry.item_id: entry for entry in entries}

        self.assertEqual(
            (by_id[101].name, by_id[101].equipment_type, by_id[101].rank),
            ("Thimble", 1, 1),
        )
        self.assertEqual(by_id[140].rank, 40)
        self.assertIsNone(by_id[141].rank)
        self.assertIsNone(by_id[5206].rank)
        self.assertEqual(by_id[702].name, "Cute")
        self.assertEqual(by_id[10101].rank, 101)
        self.assertEqual(by_id[10140].rank, 140)
        self.assertIsNone(by_id[10141].rank)
        self.assertNotIn(3000, by_id)

    def test_text_catalog_keeps_names_for_non_equipment_items(self) -> None:
        catalog_text = """Item IDs:
Elixirs
2150:Magic Extract
Item World Items
2201:Mr. Gency Exit
Chara World Items
2408:Taxi Ticket
Item Picture:
"""

        entries = parse_text_item_catalog(catalog_text)
        by_id = {entry.item_id: entry for entry in entries}

        self.assertEqual(by_id[2150].name, "Magic Extract")
        self.assertEqual(by_id[2201].name, "Mr. Gency Exit")
        self.assertEqual(by_id[2408].name, "Taxi Ticket")
        self.assertTrue(
            all(by_id[item_id].equipment_type is None for item_id in by_id)
        )

    def test_text_catalog_requires_item_ids_section(self) -> None:
        with self.assertRaisesRegex(ValueError, "missing the 'Item IDs:' section"):
            parse_text_item_catalog("Fists\n101:Thimble\n")

    def test_project_catalog_has_carnage_entries_and_standard_names(self) -> None:
        catalog_path = Path(__file__).parents[1] / "items_catalog.txt"
        entries = parse_text_item_catalog(
            catalog_path.read_text(encoding="utf-8-sig")
        )
        by_id = {entry.item_id: entry for entry in entries}

        self.assertGreaterEqual(len(entries), 1200)
        self.assertEqual(by_id[101].name, "Thimble")
        self.assertEqual(by_id[10101].name, "Thimble")
        self.assertEqual(by_id[10101].rank, 101)
        self.assertEqual(by_id[2150].name, "Magic Extract")
        self.assertIsNone(by_id[2150].equipment_type)
        self.assertEqual(by_id[2201].name, "Mr. Gency Exit")
        self.assertEqual(by_id[2408].name, "Taxi Ticket")
        self.assertNotIn(3000, by_id)


if __name__ == "__main__":
    unittest.main()
