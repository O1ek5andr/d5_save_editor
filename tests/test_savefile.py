from __future__ import annotations

import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from d5_save_editor.savefile import (
    ARMY_COUNT_OFFSET,
    BODY_MAGIC,
    EQUIPMENT_ID_OFFSET,
    EQUIPMENT_LEVEL_COPY_OFFSET,
    EQUIPMENT_LEVEL_OFFSET,
    EQUIPMENT_OFFSET,
    EQUIPMENT_RARITY_OFFSET,
    EQUIPMENT_RESIDENT_CAPACITY_OFFSET,
    EQUIPMENT_RANK_OFFSET,
    EQUIPMENT_SIZE,
    EQUIPMENT_TYPE_OFFSET,
    HEADER_SIZE,
    ITEM_POINTS_OFFSET,
    ITEM_RESIDENT_COUNT,
    ITEM_RESIDENT_GROWTH_OFFSET,
    ITEM_RESIDENT_ID_OFFSET,
    ITEM_RESIDENT_LEVEL_OFFSET,
    ITEM_RESIDENT_OFFSET,
    ITEM_RESIDENT_SIZE,
    ITEM_RESIDENT_SUBDUED_OFFSET,
    ITEM_STORAGE_MAX_COUNT,
    ITEM_STORAGE_OFFSET,
    INNOCENCE_WAREHOUSE_COUNT,
    INNOCENCE_WAREHOUSE_ENTRY_SIZE,
    INNOCENCE_WAREHOUSE_OFFSET,
    INNOCENCE_WAREHOUSE_SUBDUED_OFFSET,
    INNOCENCE_WAREHOUSE_TRANSFER_CAPACITY,
    MAX_EQUIPMENT_LEVEL,
    MAX_EQUIPMENT_POP_CAPACITY,
    MAX_EQUIPMENT_RARITY,
    MAX_LEVEL,
    MAX_STAT_INNOCENT_LEVEL,
    MAX_UNIT_EXTRACT_STAT_VALUES,
    MAX_UNIT_STAT_VALUE,
    MAX_HL,
    RESERVE_COUNT_OFFSET,
    ROSTER_OFFSET,
    SAVE_MAGIC,
    STAT_INNOCENT_IDS,
    STATE_SIZE,
    UNIT_ATTACK_RANGE_OFFSET,
    UNIT_BASE_STAT_OFFSETS,
    UNIT_CURRENT_HP_OFFSET,
    UNIT_CURRENT_SP_OFFSET,
    UNIT_EXTRACT_STAT_OFFSETS,
    UNIT_LEVEL_SCALED_STAT_OFFSETS,
    UNIT_LEVEL_OFFSET,
    UNIT_MANA_OFFSET,
    UNIT_MOVEMENT_STAT_OFFSETS,
    UNIT_NAME_OFFSET,
    UNIT_STAT_NAMES,
    UNIT_STAT_OFFSETS,
    UNIT_SIZE,
    UNIT_USED_OFFSET,
    UNIT_SLOTS,
    UNIT_WEAPON_OFFSET,
    WEAPON_SIZE,
    SaveDocument,
    equipment_rarity_label,
    _decode_header,
    _decompress_yukes_lz,
    _encode_header,
)


def make_save() -> bytes:
    header = bytearray(HEADER_SIZE)
    header[:len(SAVE_MAGIC)] = SAVE_MAGIC
    header[0x40:0x40 + len(b"Test save")] = b"Test save"
    header[0xC0:0xC0 + len(b"Test chapter")] = b"Test chapter"

    state = bytearray(STATE_SIZE)
    struct.pack_into("<h", state, ARMY_COUNT_OFFSET, 1)
    unit = ROSTER_OFFSET
    struct.pack_into("<I", state, unit + UNIT_USED_OFFSET, 1)
    state[unit + UNIT_NAME_OFFSET:unit + UNIT_NAME_OFFSET + 5] = b"Test\0"
    struct.pack_into("<H", state, unit + UNIT_LEVEL_OFFSET, 10)
    struct.pack_into("<I", state, unit + UNIT_MANA_OFFSET, 123)

    document = SaveDocument(Path("source.sav"), header, state)
    return document.to_bytes()


def _set_resident_capacity(
    document: SaveDocument, item_base: int, capacity: int
) -> None:
    document.state[item_base + EQUIPMENT_RESIDENT_CAPACITY_OFFSET] = capacity


class SaveFileTests(unittest.TestCase):
    def test_header_cipher_round_trip(self) -> None:
        original = bytes(range(256))
        self.assertEqual(_encode_header(_decode_header(original)), original)

    def test_yukes_lz_literal_and_overlapping_reference(self) -> None:
        self.assertEqual(
            _decompress_yukes_lz(b"\x03abc\xA2", 6),
            b"abcabc",
        )

    def test_rejects_bad_back_reference(self) -> None:
        with self.assertRaisesRegex(ValueError, "back-reference"):
            _decompress_yukes_lz(b"\xA0", 1)

    def test_edits_round_trip_to_a_new_file(self) -> None:
        source = make_save()
        document = SaveDocument.from_bytes(source, "source.sav")
        slot = document.unit_slots()[0]

        document.set_hl(999_999_999)
        document.set_item_points(500)
        current_weapons = document.weapon_values(slot)
        current_weapons[0] = (10, 120)
        document.set_unit(slot, 9999, 999_999_999, current_weapons)
        document.set_equipment(slot, [(123, 250, 4, 20)] * 5)

        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "Save_002.sav"
            document.write_new_file(destination)
            saved = SaveDocument.load(destination)

        self.assertEqual(saved.hl, 999_999_999)
        self.assertEqual(saved.item_points, 500)
        info = saved.unit_info(slot)
        self.assertEqual(info["level"], 9999)
        self.assertEqual(info["mana"], 999_999_999)
        self.assertEqual(saved.weapon_values(slot)[0], (10, 120))
        self.assertEqual(saved.equipment_values(slot)[0], (123, 250, 4, 20))
        item = ROSTER_OFFSET + slot * UNIT_SIZE + EQUIPMENT_OFFSET
        self.assertEqual(
            struct.unpack_from("<H", saved.state, item + EQUIPMENT_LEVEL_COPY_OFFSET)[0],
            250,
        )
        self.assertEqual(
            struct.unpack_from("<H", saved.state, item + EQUIPMENT_LEVEL_OFFSET)[0],
            250,
        )

    def test_set_unit_scales_saved_stats_with_level(self) -> None:
        document = SaveDocument.from_bytes(make_save())
        slot = document.unit_slots()[0]
        base = ROSTER_OFFSET + slot * UNIT_SIZE
        extract_values = [
            100 + index for index in range(len(UNIT_EXTRACT_STAT_OFFSETS))
        ]
        for offset, value in zip(UNIT_EXTRACT_STAT_OFFSETS, extract_values):
            struct.pack_into("<Q", document.state, base + offset, value)
        struct.pack_into("<Q", document.state, base + UNIT_STAT_OFFSETS[0], 120)
        struct.pack_into("<Q", document.state, base + UNIT_STAT_OFFSETS[1], 60)
        struct.pack_into("<Q", document.state, base + UNIT_STAT_OFFSETS[2], 80)
        struct.pack_into("<Q", document.state, base + UNIT_CURRENT_HP_OFFSET, 100)
        struct.pack_into("<Q", document.state, base + UNIT_CURRENT_SP_OFFSET, 50)
        struct.pack_into("<Q", document.state, base + UNIT_BASE_STAT_OFFSETS[0], 40)
        unknown_stat_field = base + 0x2D98
        struct.pack_into("<Q", document.state, unknown_stat_field, 12345)
        document.state[base + 0x2DA0] = 0xA5

        document.set_unit(
            slot,
            20,
            document.unit_info(slot)["mana"],
            document.weapon_values(slot),
        )

        self.assertEqual(document.unit_info(slot)["level"], 20)
        self.assertEqual(document.unit_extract_stat_values(slot), extract_values)
        self.assertEqual(
            struct.unpack_from("<Q", document.state, base + UNIT_STAT_OFFSETS[0])[0],
            240,
        )
        self.assertEqual(
            struct.unpack_from(
                "<Q", document.state, base + UNIT_CURRENT_HP_OFFSET
            )[0],
            200,
        )
        self.assertEqual(
            struct.unpack_from(
                "<Q", document.state, base + UNIT_CURRENT_SP_OFFSET
            )[0],
            100,
        )
        self.assertEqual(
            struct.unpack_from(
                "<Q", document.state, base + UNIT_BASE_STAT_OFFSETS[0]
            )[0],
            80,
        )
        self.assertEqual(
            struct.unpack_from("<Q", document.state, unknown_stat_field)[0], 12345
        )
        self.assertEqual(document.state[base + 0x2DA0], 0xA5)

    def test_set_unit_stats_to_target_updates_base_and_extract_fields(self) -> None:
        document = SaveDocument.from_bytes(make_save())
        slot = document.unit_slots()[0]
        base = ROSTER_OFFSET + slot * UNIT_SIZE
        calculated_values = [22_000_000, 100, 200, 300, 400, 500, 600, 700]
        base_values = [11_000_000, 100, 18_000_000, 300, 400, 500, 600, 700]
        extract_values = [
            MAX_UNIT_EXTRACT_STAT_VALUES[0] + 5_000_000,
            100,
            18_000_000,
            300,
            400,
            500,
            600,
            700,
        ]
        for offset, value in zip(UNIT_STAT_OFFSETS, calculated_values):
            struct.pack_into("<Q", document.state, base + offset, value)
        for offset, value in zip(UNIT_BASE_STAT_OFFSETS, base_values):
            struct.pack_into("<Q", document.state, base + offset, value)
        for offset, value in zip(UNIT_EXTRACT_STAT_OFFSETS, extract_values):
            struct.pack_into("<Q", document.state, base + offset, value)
        struct.pack_into(
            "<Q", document.state, base + UNIT_CURRENT_HP_OFFSET, 22_000_000
        )
        struct.pack_into("<Q", document.state, base + UNIT_CURRENT_SP_OFFSET, 50)
        unknown_stat_field = base + 0x2D98
        struct.pack_into("<Q", document.state, unknown_stat_field, 12345)
        document.state[base + 0x2DA0] = 0xA5

        self.assertTrue(document.set_unit_stats_to_target(slot))
        self.assertFalse(document.set_unit_stats_to_target(slot))

        for index, relative_offset in enumerate(UNIT_STAT_OFFSETS):
            self.assertEqual(
                struct.unpack_from("<Q", document.state, base + relative_offset)[0],
                calculated_values[index],
            )
        for index, relative_offset in enumerate(UNIT_BASE_STAT_OFFSETS):
            self.assertEqual(
                struct.unpack_from("<Q", document.state, base + relative_offset)[0],
                max(base_values[index], MAX_UNIT_STAT_VALUE),
            )
        for index, relative_offset in enumerate(UNIT_EXTRACT_STAT_OFFSETS):
            self.assertEqual(
                struct.unpack_from("<Q", document.state, base + relative_offset)[0],
                max(extract_values[index], MAX_UNIT_EXTRACT_STAT_VALUES[index]),
            )
        self.assertEqual(
            struct.unpack_from(
                "<Q", document.state, base + UNIT_CURRENT_HP_OFFSET
            )[0],
            22_000_000,
        )
        self.assertEqual(
            struct.unpack_from(
                "<Q", document.state, base + UNIT_CURRENT_SP_OFFSET
            )[0],
            50,
        )
        self.assertEqual(
            struct.unpack_from("<Q", document.state, unknown_stat_field)[0], 12345
        )
        self.assertEqual(document.state[base + 0x2DA0], 0xA5)

    def test_base_and_calculated_stats_can_be_viewed_and_edited(self) -> None:
        document = SaveDocument.from_bytes(make_save())
        slot = document.unit_slots()[0]
        base = ROSTER_OFFSET + slot * UNIT_SIZE
        values = [101, 202, 303, 404, 505, 606, 707, 808]
        calculated_values = [1_000 + index for index in range(len(values))]
        for offset, value in zip(UNIT_STAT_OFFSETS, calculated_values):
            struct.pack_into("<Q", document.state, base + offset, value)
        for offset, value in zip(UNIT_BASE_STAT_OFFSETS, (2_000 + index for index in range(len(values)))):
            struct.pack_into("<Q", document.state, base + offset, value)
        struct.pack_into(
            "<Q", document.state, base + UNIT_CURRENT_HP_OFFSET, 1_000
        )
        struct.pack_into(
            "<Q", document.state, base + UNIT_CURRENT_SP_OFFSET, 1_000
        )

        document.set_unit(
            slot,
            document.unit_info(slot)["level"],
            document.unit_info(slot)["mana"],
            document.weapon_values(slot),
            values,
        )

        saved = SaveDocument.from_bytes(document.to_bytes())
        self.assertEqual(saved.unit_stat_values(slot), values)
        self.assertEqual(
            saved.unit_calculated_stat_values(slot), calculated_values
        )
        self.assertEqual(
            struct.unpack_from("<Q", saved.state, base + UNIT_CURRENT_HP_OFFSET)[0],
            1_000,
        )
        self.assertEqual(
            struct.unpack_from("<Q", saved.state, base + UNIT_CURRENT_SP_OFFSET)[0],
            1_000,
        )
        for offset, value in zip(UNIT_STAT_OFFSETS, calculated_values):
            self.assertEqual(
                struct.unpack_from("<Q", saved.state, base + offset)[0],
                value,
            )
        for offset, value in zip(UNIT_BASE_STAT_OFFSETS, values):
            self.assertEqual(
                struct.unpack_from("<Q", saved.state, base + offset)[0],
                value,
            )

    def test_extract_bonuses_can_be_viewed_and_edited(self) -> None:
        document = SaveDocument.from_bytes(make_save())
        slot = document.unit_slots()[0]
        base = ROSTER_OFFSET + slot * UNIT_SIZE
        initial_base = document.unit_stat_values(slot)
        initial_calculated = document.unit_calculated_stat_values(slot)
        initial_current = document.unit_current_hp_sp(slot)
        extract_values = [20_524, 0, 14_510, 10_323, 10_482, 10_674, 11_182, 9_688]

        document.set_unit(
            slot,
            document.unit_info(slot)["level"],
            document.unit_info(slot)["mana"],
            document.weapon_values(slot),
            extract_stats=extract_values,
        )

        saved = SaveDocument.from_bytes(document.to_bytes())
        self.assertEqual(saved.unit_extract_stat_values(slot), extract_values)
        self.assertEqual(saved.unit_stat_values(slot), initial_base)
        self.assertEqual(
            saved.unit_calculated_stat_values(slot), initial_calculated
        )
        self.assertEqual(saved.unit_current_hp_sp(slot), initial_current)
        for offset, value in zip(UNIT_EXTRACT_STAT_OFFSETS, extract_values):
            self.assertEqual(
                struct.unpack_from("<Q", saved.state, base + offset)[0], value
            )

    def test_current_hp_and_sp_can_be_viewed_and_edited(self) -> None:
        document = SaveDocument.from_bytes(make_save())
        slot = document.unit_slots()[0]
        base = ROSTER_OFFSET + slot * UNIT_SIZE
        initial_current = (120_000, 30_000)
        for offset, value in zip(
            (UNIT_CURRENT_HP_OFFSET, UNIT_CURRENT_SP_OFFSET), initial_current
        ):
            struct.pack_into("<Q", document.state, base + offset, value)
        self.assertEqual(document.unit_current_hp_sp(slot), initial_current)

        updated_current = (95_000, 25_000)
        document.set_unit(
            slot,
            document.unit_info(slot)["level"],
            document.unit_info(slot)["mana"],
            document.weapon_values(slot),
            current_hp_sp=updated_current,
        )

        saved = SaveDocument.from_bytes(document.to_bytes())
        self.assertEqual(saved.unit_current_hp_sp(slot), updated_current)
        self.assertEqual(
            saved.unit_stat_values(slot), document.unit_stat_values(slot)
        )
        self.assertEqual(
            saved.unit_calculated_stat_values(slot),
            document.unit_calculated_stat_values(slot),
        )

    def test_unit_movement_and_combat_stats_can_be_viewed_and_edited(self) -> None:
        document = SaveDocument.from_bytes(make_save())
        slot = document.unit_slots()[0]
        base = ROSTER_OFFSET + slot * UNIT_SIZE
        movement_values = [(5, 6), (20, 30), (5, 5), (2, 2), (6, 17)]
        for offsets, values in zip(
            UNIT_MOVEMENT_STAT_OFFSETS, movement_values
        ):
            document.state[base + offsets[0]] = values[0]
            document.state[base + offsets[1]] = values[1]
        struct.pack_into(
            "<H", document.state, base + UNIT_ATTACK_RANGE_OFFSET, 2
        )
        document.state[base + UNIT_ATTACK_RANGE_OFFSET + 2] = 0xA5

        self.assertEqual(document.unit_movement_values(slot), movement_values)
        self.assertEqual(document.unit_attack_range(slot), 2)

        updated_values = [(7, 8), (25, 30), (6, 6), (3, 3), (10, 12)]
        document.set_unit(
            slot,
            document.unit_info(slot)["level"],
            document.unit_info(slot)["mana"],
            document.weapon_values(slot),
            movement_values=updated_values,
            attack_range=4,
        )

        self.assertEqual(document.unit_movement_values(slot), updated_values)
        self.assertEqual(document.unit_attack_range(slot), 4)
        self.assertEqual(
            document.state[base + UNIT_ATTACK_RANGE_OFFSET + 2], 0xA5
        )
        saved = SaveDocument.from_bytes(document.to_bytes())
        self.assertEqual(saved.unit_movement_values(slot), updated_values)
        self.assertEqual(saved.unit_attack_range(slot), 4)
        before_invalid_write = bytes(document.state)
        invalid_values = [(0x100, 8), *updated_values[1:]]
        with self.assertRaisesRegex(ValueError, "Move base"):
            document.set_unit(
                slot,
                document.unit_info(slot)["level"],
                document.unit_info(slot)["mana"],
                document.weapon_values(slot),
                movement_values=invalid_values,
                attack_range=4,
            )
        self.assertEqual(bytes(document.state), before_invalid_write)

    def test_set_unit_rejects_invalid_stats_without_partial_changes(self) -> None:
        document = SaveDocument.from_bytes(make_save())
        slot = document.unit_slots()[0]
        before = bytes(document.state)

        with self.assertRaisesRegex(ValueError, "ATK must be"):
            document.set_unit(
                slot,
                20,
                document.unit_info(slot)["mana"],
                document.weapon_values(slot),
                [1, 2, -1, 4, 5, 6, 7, 8],
            )

        with self.assertRaisesRegex(ValueError, "Current SP must be"):
            document.set_unit(
                slot,
                20,
                document.unit_info(slot)["mana"],
                document.weapon_values(slot),
                current_hp_sp=(1, -1),
            )

        with self.assertRaisesRegex(ValueError, "SPD extract bonus must be"):
            document.set_unit(
                slot,
                20,
                document.unit_info(slot)["mana"],
                document.weapon_values(slot),
                extract_stats=[1, 2, 3, 4, 5, 6, 7, -1],
            )

        self.assertEqual(bytes(document.state), before)

    def test_source_file_is_never_overwritten(self) -> None:
        document = SaveDocument.from_bytes(make_save(), "source.sav")
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "already-exists.sav"
            destination.write_bytes(b"untouched")
            with self.assertRaises(FileExistsError):
                document.write_new_file(destination)
            self.assertEqual(destination.read_bytes(), b"untouched")

    def test_residents_round_trip_and_preserve_unmapped_bytes(self) -> None:
        document = SaveDocument.from_bytes(make_save())
        slot = document.unit_slots()[0]
        item_index = 2
        item = ROSTER_OFFSET + slot * UNIT_SIZE + EQUIPMENT_OFFSET
        resident = item + item_index * EQUIPMENT_SIZE + ITEM_RESIDENT_OFFSET
        document.state[resident + 2] = 0xA5
        document.state[resident + 0x10] = 0x5A
        values = [(3, 28, 56, False), (64, 2, 4, True)] + [
            (0, 0, 0, False)
        ] * (ITEM_RESIDENT_COUNT - 2)

        document.set_residents(slot, item_index, values)
        saved = SaveDocument.from_bytes(document.to_bytes())

        self.assertEqual(saved.resident_values(slot, item_index), values)
        self.assertEqual(saved.state[resident + 2], 0xA5)
        self.assertEqual(saved.state[resident + 0x10], 0x5A)

    def test_item_bag_listing_editing_and_duplication_preserve_record_data(self) -> None:
        document = SaveDocument.from_bytes(make_save())
        source_base = ITEM_STORAGE_OFFSET
        struct.pack_into(
            "<H", document.state, source_base + EQUIPMENT_ID_OFFSET, 1809
        )
        struct.pack_into(
            "<H", document.state, source_base + EQUIPMENT_LEVEL_COPY_OFFSET, 99
        )
        struct.pack_into(
            "<H", document.state, source_base + EQUIPMENT_LEVEL_OFFSET, 99
        )
        document.state[source_base + EQUIPMENT_TYPE_OFFSET] = 31
        document.state[source_base + EQUIPMENT_RANK_OFFSET] = 36
        document.state[source_base + EQUIPMENT_RARITY_OFFSET] = 50
        document.state[
            source_base + EQUIPMENT_RESIDENT_CAPACITY_OFFSET
        ] = 6
        document.state[source_base + 0x200] = 0x5A
        residents = [(3, 500, 700, True)] + [
            (0, 0, 0, False)
        ] * (ITEM_RESIDENT_COUNT - 1)
        document.set_item_storage_residents(0, residents)
        original_item = bytes(
            document.state[source_base : source_base + EQUIPMENT_SIZE]
        )

        self.assertEqual(document.item_storage_values(), [(1809, 99, 31, 36)])
        self.assertEqual(document.item_storage_rarity_values(), [50])
        self.assertEqual(document.item_storage_pop_capacities(), [6])
        self.assertEqual(document.duplicate_item_storage_item(0), 1)
        duplicate_base = ITEM_STORAGE_OFFSET + EQUIPMENT_SIZE
        self.assertEqual(
            bytes(document.state[duplicate_base : duplicate_base + EQUIPMENT_SIZE]),
            original_item,
        )
        self.assertEqual(document.item_storage_resident_values(1), residents)

        document.set_item_storage_item(1, 1808, 55, 51, 32, 100, 8)

        self.assertEqual(
            document.item_storage_values(),
            [(1809, 99, 31, 36), (1808, 55, 51, 32)],
        )
        self.assertEqual(document.item_storage_rarity_values(), [50, 100])
        self.assertEqual(document.item_storage_pop_capacities(), [6, 8])
        self.assertEqual(document.item_storage_resident_capacity(1), 8)
        self.assertEqual(document.item_storage_resident_values(1), residents)
        self.assertEqual(document.state[duplicate_base + 0x200], 0x5A)

    def test_fill_item_bag_duplicates_selected_record_into_all_empty_slots(
        self,
    ) -> None:
        document = SaveDocument.from_bytes(make_save())
        source_base = ITEM_STORAGE_OFFSET
        struct.pack_into(
            "<H", document.state, source_base + EQUIPMENT_ID_OFFSET, 1809
        )
        document.state[source_base + 0x200] = 0x5A
        original_item = bytes(
            document.state[source_base : source_base + EQUIPMENT_SIZE]
        )

        copied_count = document.duplicate_item_storage_item_to_fill(0)

        self.assertEqual(copied_count, ITEM_STORAGE_MAX_COUNT - 1)
        self.assertEqual(len(document.item_storage_values()), ITEM_STORAGE_MAX_COUNT)
        self.assertEqual(
            bytes(
                document.state[
                    source_base : source_base + EQUIPMENT_SIZE
                ]
            ),
            original_item,
        )
        last_base = (
            ITEM_STORAGE_OFFSET + (ITEM_STORAGE_MAX_COUNT - 1) * EQUIPMENT_SIZE
        )
        self.assertEqual(
            bytes(document.state[last_base : last_base + EQUIPMENT_SIZE]),
            original_item,
        )
        full_storage = bytes(
            document.state[
                ITEM_STORAGE_OFFSET :
                ITEM_STORAGE_OFFSET + ITEM_STORAGE_MAX_COUNT * EQUIPMENT_SIZE
            ]
        )
        with self.assertRaisesRegex(ValueError, "item bag is full"):
            document.duplicate_item_storage_item_to_fill(0)
        self.assertEqual(
            bytes(
                document.state[
                    ITEM_STORAGE_OFFSET :
                    ITEM_STORAGE_OFFSET + ITEM_STORAGE_MAX_COUNT * EQUIPMENT_SIZE
                ]
            ),
            full_storage,
        )

    def test_equipment_resident_capacity_reads_item_pop_and_rejects_bad_values(
        self,
    ) -> None:
        document = SaveDocument.from_bytes(make_save())
        slot = document.unit_slots()[0]
        document.set_equipment(
            slot, [(100, 0, 0, 0)] + [(0, 0, 0, 0)] * 4
        )
        item_base = ROSTER_OFFSET + slot * UNIT_SIZE + EQUIPMENT_OFFSET
        _set_resident_capacity(document, item_base, 4)

        self.assertEqual(document.equipment_resident_capacity(slot, 0), 4)
        self.assertEqual(document.equipment_resident_capacity(slot, 1), 0)
        _set_resident_capacity(document, item_base, ITEM_RESIDENT_COUNT + 1)
        with self.assertRaisesRegex(ValueError, "exceeds the"):
            document.equipment_resident_capacity(slot, 0)

    def test_adds_missing_max_level_stat_innocents_to_equipped_items(self) -> None:
        document = SaveDocument.from_bytes(make_save())
        slot = document.unit_slots()[0]
        document.set_equipment(
            slot, [(100, 0, 0, 0), (200, 0, 0, 0)] + [(0, 0, 0, 0)] * 3
        )
        for item_index in range(2):
            item_base = (
                ROSTER_OFFSET
                + slot * UNIT_SIZE
                + EQUIPMENT_OFFSET
                + item_index * EQUIPMENT_SIZE
            )
            _set_resident_capacity(document, item_base, 6)
        first_resident = (
            ROSTER_OFFSET + slot * UNIT_SIZE + EQUIPMENT_OFFSET + ITEM_RESIDENT_OFFSET
        )
        document.state[first_resident + 2] = 0xA5
        document.state[first_resident + 0x10] = 0x5A
        hidden_resident = first_resident + 6 * ITEM_RESIDENT_SIZE
        struct.pack_into("<H", document.state, hidden_resident, 77)
        struct.pack_into("<I", document.state, hidden_resident + 4, 123)
        struct.pack_into("<I", document.state, hidden_resident + 8, 456)

        self.assertEqual(
            document.add_stat_innocents_to_equipped_items(slot), (12, 2, 2)
        )
        for item_index in range(2):
            residents = document.resident_values(slot, item_index)
            self.assertEqual(
                residents[:6],
                [
                    (innocent_id, MAX_STAT_INNOCENT_LEVEL, 0, True)
                    for innocent_id in STAT_INNOCENT_IDS[:6]
                ],
            )
            expected_inactive = (
                (77, 123, 456, False) if item_index == 0 else (0, 0, 0, False)
            )
            self.assertEqual(residents[6], expected_inactive)
            self.assertEqual(residents[7:], [(0, 0, 0, False)] * 2)

        saved = SaveDocument.from_bytes(document.to_bytes())
        self.assertEqual(
            saved.resident_values(slot, 0)[:6],
            [
                (innocent_id, MAX_STAT_INNOCENT_LEVEL, 0, True)
                for innocent_id in STAT_INNOCENT_IDS[:6]
            ],
        )
        self.assertEqual(saved.state[first_resident + 2], 0xA5)
        self.assertEqual(saved.state[first_resident + 0x10], 0x5A)
        self.assertEqual(
            saved.resident_values(slot, 0)[6], (77, 123, 456, False)
        )
        self.assertEqual(
            document.add_stat_innocents_to_equipped_items(slot), (0, 0, 2)
        )

    def test_adds_selected_stat_innocent_and_allows_stacking(self) -> None:
        document = SaveDocument.from_bytes(make_save())
        slot = document.unit_slots()[0]
        document.set_equipment(
            slot, [(100, 0, 0, 0)] + [(0, 0, 0, 0)] * 4
        )
        item_base = ROSTER_OFFSET + slot * UNIT_SIZE + EQUIPMENT_OFFSET
        _set_resident_capacity(document, item_base, 4)
        document.set_residents(
            slot,
            0,
            [(229, 1, 0, False)]
            + [(0, 0, 0, False)] * 3
            + [(77, 123, 456, False)]
            + [(0, 0, 0, False)] * 4,
        )

        self.assertEqual(document.add_stat_innocent_to_equipment(slot, 0, 3), 1)
        self.assertEqual(document.add_stat_innocent_to_equipment(slot, 0, 3), 2)
        residents = document.resident_values(slot, 0)
        self.assertEqual(residents[0], (229, 1, 0, False))
        self.assertEqual(
            residents[1:3],
            [
                (3, MAX_STAT_INNOCENT_LEVEL, 0, True),
                (3, MAX_STAT_INNOCENT_LEVEL, 0, True),
            ],
        )
        self.assertEqual(residents[4], (77, 123, 456, False))

        full_item = [
            (20 + index, index + 1, 0, True)
            for index in range(ITEM_RESIDENT_COUNT)
        ]
        document.set_residents(slot, 0, full_item)
        with self.assertRaisesRegex(ValueError, "no empty resident slots"):
            document.add_stat_innocent_to_equipment(slot, 0, 3)
        self.assertEqual(document.resident_values(slot, 0), full_item)
        with self.assertRaisesRegex(ValueError, "supported stat Innocent"):
            document.add_stat_innocent_to_equipment(slot, 0, 100)
        with self.assertRaisesRegex(ValueError, "must be an integer"):
            document.add_stat_innocent_to_equipment(slot, 0, 3.0)

    def test_batch_fills_all_slots_by_cycling_selected_types(self) -> None:
        document = SaveDocument.from_bytes(make_save())
        slot = document.unit_slots()[0]
        document.set_equipment(
            slot, [(100, 0, 0, 0), (200, 0, 0, 0)] + [(0, 0, 0, 0)] * 3
        )
        equipment_base = ROSTER_OFFSET + slot * UNIT_SIZE + EQUIPMENT_OFFSET
        _set_resident_capacity(document, equipment_base, 4)
        _set_resident_capacity(
            document, equipment_base + EQUIPMENT_SIZE, 4
        )
        document.set_residents(
            slot,
            0,
            [(3, 100, 0, True)]
            + [(0, 0, 0, False)] * 3
            + [(77, 123, 456, False)]
            + [(0, 0, 0, False)] * 4,
        )

        self.assertEqual(
            document.add_stat_innocents_to_equipped_items(
                slot, innocent_ids=(3, 3, 8)
            ),
            (7, 2, 0),
        )
        self.assertEqual(
            [resident[0] for resident in document.resident_values(slot, 0)[:4]],
            [3, 3, 8, 3],
        )
        self.assertEqual(
            [resident[0] for resident in document.resident_values(slot, 1)[:4]],
            [3, 8, 3, 8],
        )
        self.assertEqual(
            document.resident_values(slot, 0)[4], (77, 123, 456, False)
        )

    def test_batch_adds_dual_stat_innocents(self) -> None:
        document = SaveDocument.from_bytes(make_save())
        slot = document.unit_slots()[0]
        document.set_equipment(slot, [(100, 0, 0, 0)] + [(0, 0, 0, 0)] * 4)
        item_base = ROSTER_OFFSET + slot * UNIT_SIZE + EQUIPMENT_OFFSET
        _set_resident_capacity(document, item_base, 4)

        self.assertEqual(
            document.add_stat_innocents_to_equipped_items(
                slot, innocent_ids=(12, 14, 15, 17)
            ),
            (4, 1, 0),
        )
        self.assertEqual(
            document.resident_values(slot, 0)[:4],
            [
                (innocent_id, MAX_STAT_INNOCENT_LEVEL, 0, True)
                for innocent_id in (12, 14, 15, 17)
            ],
        )

    def test_batch_random_fill_uses_empty_active_slots_and_preserves_tail(
        self,
    ) -> None:
        document = SaveDocument.from_bytes(make_save())
        slot = document.unit_slots()[0]
        document.set_equipment(
            slot, [(100, 0, 0, 0), (200, 0, 0, 0)] + [(0, 0, 0, 0)] * 3
        )
        equipment_base = ROSTER_OFFSET + slot * UNIT_SIZE + EQUIPMENT_OFFSET
        _set_resident_capacity(document, equipment_base, 3)
        _set_resident_capacity(
            document, equipment_base + EQUIPMENT_SIZE, 2
        )
        document.set_residents(
            slot,
            0,
            [(0, 0, 0, False)] * 3
            + [(77, 123, 456, False)]
            + [(0, 0, 0, False)] * 5,
        )
        document.set_residents(
            slot,
            1,
            [(229, 1, 0, False)] + [(0, 0, 0, False)] * 8,
        )

        with patch(
            "d5_save_editor.savefile.random.choice",
            side_effect=(3, 3, 8, 1),
        ) as choose:
            result = document.add_stat_innocents_to_equipped_items(
                slot, randomize=True
            )

        self.assertEqual(result, (4, 2, 0))
        self.assertEqual(choose.call_count, 4)
        self.assertEqual(
            [resident[0] for resident in document.resident_values(slot, 0)[:3]],
            [3, 3, 8],
        )
        self.assertEqual(
            document.resident_values(slot, 0)[3], (77, 123, 456, False)
        )
        self.assertEqual(
            [resident[0] for resident in document.resident_values(slot, 1)[:2]],
            [229, 1],
        )

    def test_stat_innocent_addition_preserves_existing_unique_and_full_items(
        self,
    ) -> None:
        document = SaveDocument.from_bytes(make_save())
        slot = document.unit_slots()[0]
        document.set_equipment(
            slot, [(100, 0, 0, 0), (200, 0, 0, 0)] + [(0, 0, 0, 0)] * 3
        )
        equipment_base = ROSTER_OFFSET + slot * UNIT_SIZE + EQUIPMENT_OFFSET
        _set_resident_capacity(document, equipment_base, 4)
        _set_resident_capacity(
            document, equipment_base + EQUIPMENT_SIZE, 4
        )
        document.set_residents(
            slot,
            0,
            [(3, 123, 456, False), (229, 1, 0, False)]
            + [(0, 0, 0, False)] * (ITEM_RESIDENT_COUNT - 2),
        )
        full_item = [(20 + index, index + 1, 0, True) for index in range(9)]
        document.set_residents(slot, 1, full_item)

        self.assertEqual(
            document.add_stat_innocents_to_equipped_items(slot), (2, 1, 2)
        )
        residents = document.resident_values(slot, 0)
        self.assertEqual(residents[0], (3, 123, 456, False))
        self.assertEqual(residents[1], (229, 1, 0, False))
        self.assertEqual(
            {resident_id for resident_id, _, _, _ in residents if resident_id},
            {1, 2, 3, 229},
        )
        self.assertEqual(document.resident_values(slot, 1), full_item)

    def test_subdue_all_equipped_residents_only_changes_nonempty(
        self,
    ) -> None:
        document = SaveDocument.from_bytes(make_save())
        army_slot = document.unit_slots()[0]
        reserve_slot = UNIT_SLOTS - 1
        struct.pack_into("<h", document.state, RESERVE_COUNT_OFFSET, 1)
        struct.pack_into(
            "<I",
            document.state,
            ROSTER_OFFSET + reserve_slot * UNIT_SIZE + UNIT_USED_OFFSET,
            1,
        )

        document.set_equipment(
            army_slot, [(100, 0, 0, 0)] + [(0, 0, 0, 0)] * 4
        )
        army_item_base = (
            ROSTER_OFFSET + army_slot * UNIT_SIZE + EQUIPMENT_OFFSET
        )
        _set_resident_capacity(document, army_item_base, 2)
        document.set_residents(
            army_slot,
            0,
            [(3, 28, 56, False), (64, 2, 4, True), (44, 33, 22, False)]
            + [(0, 0, 0, False)] * (ITEM_RESIDENT_COUNT - 3),
        )
        document.set_residents(
            army_slot,
            1,
            [(99, 7, 9, False)]
            + [(0, 0, 0, False)] * (ITEM_RESIDENT_COUNT - 1),
        )
        document.set_equipment(
            reserve_slot, [(200, 0, 0, 0)] + [(0, 0, 0, 0)] * 4
        )
        reserve_item_base = (
            ROSTER_OFFSET + reserve_slot * UNIT_SIZE + EQUIPMENT_OFFSET
        )
        _set_resident_capacity(document, reserve_item_base, 1)
        document.set_residents(
            reserve_slot,
            0,
            [(7, 11, 22, False)] + [(0, 0, 0, False)] * (ITEM_RESIDENT_COUNT - 1),
        )
        unmapped_byte = (
            ROSTER_OFFSET
            + reserve_slot * UNIT_SIZE
            + EQUIPMENT_OFFSET
            + ITEM_RESIDENT_OFFSET
            + 0x10
        )
        document.state[unmapped_byte] = 0x5A

        self.assertEqual(document.subdue_all_equipped_residents(), 2)
        saved = SaveDocument.from_bytes(document.to_bytes())
        self.assertEqual(
            saved.resident_values(army_slot, 0)[:2],
            [(3, 28, 56, True), (64, 2, 4, True)],
        )
        self.assertEqual(
            saved.resident_values(army_slot, 0)[2], (44, 33, 22, False)
        )
        self.assertEqual(
            saved.resident_values(army_slot, 1)[0], (99, 7, 9, False)
        )
        self.assertEqual(
            saved.resident_values(reserve_slot, 0)[0], (7, 11, 22, True)
        )
        self.assertEqual(saved.state[unmapped_byte], 0x5A)
        self.assertEqual(document.subdue_all_equipped_residents(), 0)

    def test_set_all_equipment_levels_for_army_and_reserve(self) -> None:
        document = SaveDocument.from_bytes(make_save())
        army_slot = document.unit_slots()[0]
        reserve_slot = UNIT_SLOTS - 1
        struct.pack_into("<h", document.state, RESERVE_COUNT_OFFSET, 1)
        struct.pack_into(
            "<I",
            document.state,
            ROSTER_OFFSET + reserve_slot * UNIT_SIZE + UNIT_USED_OFFSET,
            1,
        )

        document.set_equipment(
            army_slot,
            [(100, 10, 1, 2), (200, 20, 3, 4)] + [(0, 0, 0, 0)] * 3,
        )
        document.set_equipment(
            reserve_slot, [(300, 30, 5, 6)] + [(0, 0, 0, 0)] * 4
        )
        empty_item = (
            ROSTER_OFFSET
            + army_slot * UNIT_SIZE
            + EQUIPMENT_OFFSET
            + 2 * EQUIPMENT_SIZE
        )
        struct.pack_into(
            "<H", document.state, empty_item + EQUIPMENT_LEVEL_COPY_OFFSET, 77
        )
        struct.pack_into(
            "<H", document.state, empty_item + EQUIPMENT_LEVEL_OFFSET, 88
        )

        target_level = MAX_EQUIPMENT_LEVEL
        self.assertEqual(document.set_all_equipment_levels(target_level), 3)
        saved = SaveDocument.from_bytes(document.to_bytes())
        self.assertEqual(
            saved.equipment_values(army_slot),
            [(100, target_level, 1, 2), (200, target_level, 3, 4)]
            + [(0, 88, 0, 0), (0, 0, 0, 0), (0, 0, 0, 0)],
        )
        self.assertEqual(
            saved.equipment_values(reserve_slot)[0], (300, target_level, 5, 6)
        )
        self.assertEqual(
            struct.unpack_from(
                "<H", saved.state, empty_item + EQUIPMENT_LEVEL_COPY_OFFSET
            )[0],
            77,
        )
        self.assertEqual(
            struct.unpack_from("<H", saved.state, empty_item + EQUIPMENT_LEVEL_OFFSET)[0],
            88,
        )
        self.assertEqual(document.set_all_equipment_levels(target_level), 0)

    def test_set_all_equipment_rarities_updates_equipped_army_and_reserve(self) -> None:
        document = SaveDocument.from_bytes(make_save())
        army_slot = document.unit_slots()[0]
        reserve_slot = UNIT_SLOTS - 1
        struct.pack_into("<h", document.state, RESERVE_COUNT_OFFSET, 1)
        struct.pack_into(
            "<I",
            document.state,
            ROSTER_OFFSET + reserve_slot * UNIT_SIZE + UNIT_USED_OFFSET,
            1,
        )
        document.set_equipment(
            army_slot,
            [(100, 0, 1, 2), (200, 0, 1, 2)] + [(0, 0, 0, 0)] * 3,
            [22, 50, 0, 0, 0],
        )
        document.set_equipment(
            reserve_slot,
            [(300, 0, 1, 2)] + [(0, 0, 0, 0)] * 4,
            [25, 0, 0, 0, 0],
        )
        empty_item_base = document._item_base(army_slot, 2)
        document.state[empty_item_base + EQUIPMENT_RARITY_OFFSET] = 77

        self.assertEqual(document.set_all_equipment_rarities(100), 3)
        self.assertEqual(
            document.equipment_rarity_values(army_slot),
            [100, 100, 77, 0, 0],
        )
        self.assertEqual(
            document.equipment_rarity_values(reserve_slot),
            [100, 0, 0, 0, 0],
        )
        self.assertEqual(document.set_all_equipment_rarities(100), 0)
        with self.assertRaisesRegex(ValueError, "Item rarity must be"):
            document.set_all_equipment_rarities(101)

    def test_set_all_equipment_pop_capacities_updates_army_and_reserve(self) -> None:
        document = SaveDocument.from_bytes(make_save())
        army_slot = document.unit_slots()[0]
        reserve_slot = UNIT_SLOTS - 1
        struct.pack_into("<h", document.state, RESERVE_COUNT_OFFSET, 1)
        struct.pack_into(
            "<I",
            document.state,
            ROSTER_OFFSET + reserve_slot * UNIT_SIZE + UNIT_USED_OFFSET,
            1,
        )
        document.set_equipment(
            army_slot,
            [(100, 0, 1, 2), (200, 0, 1, 2)] + [(0, 0, 0, 0)] * 3,
            pop_capacities=[4, 6, 0, 0, 0],
        )
        document.set_equipment(
            reserve_slot,
            [(300, 0, 1, 2)] + [(0, 0, 0, 0)] * 4,
            pop_capacities=[2, 0, 0, 0, 0],
        )
        empty_item_base = document._item_base(army_slot, 2)
        document.state[
            empty_item_base + EQUIPMENT_RESIDENT_CAPACITY_OFFSET
        ] = 7

        self.assertEqual(document.set_all_equipment_pop_capacities(8), 3)
        self.assertEqual(
            document.equipment_pop_capacities(army_slot),
            [8, 8, 7, 0, 0],
        )
        self.assertEqual(
            document.equipment_pop_capacities(reserve_slot),
            [8, 0, 0, 0, 0],
        )
        self.assertEqual(document.set_all_equipment_pop_capacities(8), 0)
        with self.assertRaisesRegex(ValueError, "Item POP capacity must be"):
            document.set_all_equipment_pop_capacities(
                MAX_EQUIPMENT_POP_CAPACITY + 1
            )

    def test_set_equipment_preserves_unchanged_rank_above_catalog_limit(self) -> None:
        document = SaveDocument.from_bytes(make_save())
        slot = document.unit_slots()[0]
        item_base = ROSTER_OFFSET + slot * UNIT_SIZE + EQUIPMENT_OFFSET
        document.set_equipment(
            slot, [(10901, 0, 7, 24)] + [(0, 0, 0, 0)] * 4
        )
        document.state[item_base + EQUIPMENT_RANK_OFFSET] = 141
        values = document.equipment_values(slot)
        values[0] = (10901, 50, 7, 141)

        document.set_equipment(slot, values)

        self.assertEqual(document.equipment_values(slot)[0], (10901, 50, 7, 141))
        self.assertEqual(document.set_all_equipment_levels(9999), 1)
        self.assertEqual(document.equipment_values(slot)[0], (10901, 9999, 7, 141))

        invalid_edit = document.equipment_values(slot)
        invalid_edit[0] = (10901, 50, 7, 142)
        with self.assertRaisesRegex(ValueError, "Item rank must be"):
            document.set_equipment(slot, invalid_edit)

    def test_set_equipment_accepts_catalog_rank_140_and_rejects_above_it(self) -> None:
        document = SaveDocument.from_bytes(make_save())
        slot = document.unit_slots()[0]
        document.set_equipment(
            slot, [(10901, 0, 7, 140)] + [(0, 0, 0, 0)] * 4
        )
        self.assertEqual(document.equipment_values(slot)[0][3], 140)

        invalid_edit = document.equipment_values(slot)
        invalid_edit[0] = (10901, 0, 7, 141)
        with self.assertRaisesRegex(ValueError, "Item rank must be"):
            document.set_equipment(slot, invalid_edit)

    def test_equipment_rarity_values_and_labels(self) -> None:
        document = SaveDocument.from_bytes(make_save())
        slot = document.unit_slots()[0]
        equipment = document.equipment_values(slot)
        rarities = [24, 25, 49, 50, 100]

        document.set_equipment(slot, equipment, rarities)

        self.assertEqual(document.equipment_rarity_values(slot), rarities)
        self.assertEqual(
            [equipment_rarity_label(value) for value in rarities],
            ["Common", "Rare", "Rare", "Legend", "Epic"],
        )
        self.assertEqual(equipment_rarity_label(101), "Unknown")
        self.assertEqual(equipment_rarity_label(-1), "Unknown")

        invalid_rarities = [24, 25, 49, 50, MAX_EQUIPMENT_RARITY + 1]
        with self.assertRaisesRegex(ValueError, "Item rarity must be"):
            document.set_equipment(slot, equipment, invalid_rarities)
        self.assertEqual(document.equipment_rarity_values(slot), rarities)

        base = document._item_base(slot, 3)
        self.assertEqual(
            document.state[base + EQUIPMENT_RARITY_OFFSET],
            50,
        )

    def test_equipment_pop_capacity_edit_preserves_hidden_residents(self) -> None:
        document = SaveDocument.from_bytes(make_save())
        slot = document.unit_slots()[0]
        equipment = [(100, 0, 1, 2)] + [(0, 0, 0, 0)] * 4
        document.set_equipment(
            slot, equipment, pop_capacities=[6, 0, 0, 0, 0]
        )
        residents = [(3, 500, 700, True)] * 6 + [
            (0, 0, 0, False)
        ] * (ITEM_RESIDENT_COUNT - 6)
        document.set_residents(slot, 0, residents)

        document.set_equipment(
            slot, equipment, pop_capacities=[4, 0, 0, 0, 0]
        )

        self.assertEqual(document.equipment_pop_capacities(slot)[0], 4)
        self.assertEqual(document.resident_values(slot, 0), residents)

        with self.assertRaisesRegex(ValueError, "Item POP capacity must be"):
            document.set_equipment(
                slot,
                equipment,
                pop_capacities=[
                    MAX_EQUIPMENT_POP_CAPACITY + 1,
                    0,
                    0,
                    0,
                    0,
                ],
            )
        self.assertEqual(document.equipment_pop_capacities(slot)[0], 4)

    def test_assign_equipment_item_changes_or_replaces_save_data(self) -> None:
        document = SaveDocument.from_bytes(make_save())
        slot = document.unit_slots()[0]
        document.set_equipment(
            slot, [(100, 25, 5, 50)] + [(0, 0, 0, 0)] * 4
        )
        residents = [(3, 456, 789, True)] + [
            (0, 0, 0, False)
        ] * (ITEM_RESIDENT_COUNT - 1)
        document.set_residents(slot, 0, residents)

        document.assign_equipment_item(
            slot, 0, 200, 4, 115, replace_item=False
        )
        self.assertEqual(document.equipment_values(slot)[0], (200, 25, 4, 115))
        self.assertEqual(document.resident_values(slot, 0), residents)

        document.assign_equipment_item(
            slot, 0, 300, 9, 140, replace_item=True
        )
        self.assertEqual(document.equipment_values(slot)[0], (300, 0, 9, 140))
        self.assertEqual(
            document.resident_values(slot, 0),
            [(0, 0, 0, False)] * ITEM_RESIDENT_COUNT,
        )

        document.assign_equipment_item(
            slot, 0, 400, 2, None, replace_item=False
        )
        self.assertEqual(document.equipment_values(slot)[0], (400, 0, 2, 140))

    def test_set_all_unit_levels_scales_parameters_for_army_and_reserve(self) -> None:
        document = SaveDocument.from_bytes(make_save())
        army_second = 1
        reserve_slot = UNIT_SLOTS - 1
        struct.pack_into("<h", document.state, ARMY_COUNT_OFFSET, 2)
        struct.pack_into("<h", document.state, RESERVE_COUNT_OFFSET, 1)
        for slot, level in ((army_second, 20), (reserve_slot, 30)):
            base = ROSTER_OFFSET + slot * UNIT_SIZE
            struct.pack_into("<I", document.state, base + UNIT_USED_OFFSET, 1)
            struct.pack_into("<H", document.state, base + UNIT_LEVEL_OFFSET, level)

        for slot, base_level, value_step in (
            (0, 10, 10),
            (army_second, 20, 10),
            (reserve_slot, 30, 30),
        ):
            base = ROSTER_OFFSET + slot * UNIT_SIZE
            for index, relative_offset in enumerate(
                UNIT_LEVEL_SCALED_STAT_OFFSETS
            ):
                struct.pack_into(
                    "<Q",
                    document.state,
                    base + relative_offset,
                    base_level * 10 + index * value_step,
                )
            document.state[base + 0x2D60] = 0xA5

        before = bytes(document.state)
        self.assertEqual(
            document.set_all_unit_levels_and_approximate_stats(20), 2
        )
        actual_offsets = [
            index
            for index, (old, new) in enumerate(zip(before, document.state))
            if old != new
        ]
        expected_offsets = set()
        for slot in (0, reserve_slot):
            base = ROSTER_OFFSET + slot * UNIT_SIZE
            expected_offsets.update(
                range(base + UNIT_LEVEL_OFFSET, base + UNIT_LEVEL_OFFSET + 2)
            )
            for relative_offset in UNIT_LEVEL_SCALED_STAT_OFFSETS:
                expected_offsets.update(
                    range(base + relative_offset, base + relative_offset + 8)
                )
        self.assertTrue(expected_offsets.issuperset(actual_offsets))

        saved = SaveDocument.from_bytes(document.to_bytes())
        self.assertEqual(
            [saved.unit_info(slot)["level"] for slot in (0, army_second, reserve_slot)],
            [20, 20, 20],
        )
        for index, relative_offset in enumerate(UNIT_LEVEL_SCALED_STAT_OFFSETS):
            self.assertEqual(
                struct.unpack_from(
                    "<Q", saved.state, ROSTER_OFFSET + relative_offset
                )[0],
                200 + index * 20,
            )
            self.assertEqual(
                struct.unpack_from(
                    "<Q",
                    saved.state,
                    ROSTER_OFFSET + army_second * UNIT_SIZE + relative_offset,
                )[0],
                200 + index * 10,
            )
            self.assertEqual(
                struct.unpack_from(
                    "<Q",
                    saved.state,
                    ROSTER_OFFSET + reserve_slot * UNIT_SIZE + relative_offset,
                )[0],
                200 + index * 20,
            )
        self.assertEqual(saved.state[ROSTER_OFFSET + 0x2D60], 0xA5)
        self.assertEqual(
            document.set_all_unit_levels_and_approximate_stats(20), 0
        )

    def test_set_all_unit_stats_to_target_covers_army_and_reserve(self) -> None:
        document = SaveDocument.from_bytes(make_save())
        second_army_slot = 1
        reserve_slot = UNIT_SLOTS - 1
        struct.pack_into("<h", document.state, ARMY_COUNT_OFFSET, 2)
        struct.pack_into("<h", document.state, RESERVE_COUNT_OFFSET, 1)
        first_base = ROSTER_OFFSET
        for relative_offset in UNIT_STAT_OFFSETS:
            struct.pack_into(
                "<Q",
                document.state,
                first_base + relative_offset,
                MAX_UNIT_STAT_VALUE + 5_000_000,
            )
        for index, relative_offset in enumerate(UNIT_EXTRACT_STAT_OFFSETS):
            struct.pack_into(
                "<Q",
                document.state,
                first_base + relative_offset,
                MAX_UNIT_EXTRACT_STAT_VALUES[index] + 5_000_000
                if index == 0
                else index + 1,
            )
        struct.pack_into(
            "<Q", document.state, first_base + UNIT_BASE_STAT_OFFSETS[2], 18_000_000
        )
        struct.pack_into(
            "<Q",
            document.state,
            first_base + UNIT_CURRENT_HP_OFFSET,
            MAX_UNIT_STAT_VALUE + 5_000_000,
        )

        for slot in (second_army_slot, reserve_slot):
            base = ROSTER_OFFSET + slot * UNIT_SIZE
            struct.pack_into("<I", document.state, base + UNIT_USED_OFFSET, 1)
            for index, relative_offset in enumerate(UNIT_STAT_OFFSETS):
                struct.pack_into(
                    "<Q", document.state, base + relative_offset, index + 1
                )
            struct.pack_into(
                "<Q", document.state, base + UNIT_CURRENT_HP_OFFSET, 777
            )

        self.assertEqual(document.set_all_unit_stats_to_target(), 3)
        self.assertEqual(document.set_all_unit_stats_to_target(), 0)
        for slot in (0, second_army_slot, reserve_slot):
            base = ROSTER_OFFSET + slot * UNIT_SIZE
            for index, relative_offset in enumerate(UNIT_STAT_OFFSETS):
                self.assertEqual(
                    struct.unpack_from("<Q", document.state, base + relative_offset)[0],
                    MAX_UNIT_STAT_VALUE + 5_000_000
                    if slot == 0
                    else index + 1,
                )
            for index, relative_offset in enumerate(UNIT_BASE_STAT_OFFSETS):
                self.assertEqual(
                    struct.unpack_from("<Q", document.state, base + relative_offset)[0],
                    18_000_000
                    if slot == 0 and index == 2
                    else MAX_UNIT_STAT_VALUE,
                )
            for index, relative_offset in enumerate(UNIT_EXTRACT_STAT_OFFSETS):
                self.assertEqual(
                    struct.unpack_from("<Q", document.state, base + relative_offset)[0],
                    MAX_UNIT_EXTRACT_STAT_VALUES[index] + 5_000_000
                    if slot == 0 and index == 0
                    else MAX_UNIT_EXTRACT_STAT_VALUES[index],
                )
            self.assertEqual(
                struct.unpack_from(
                    "<Q", document.state, base + UNIT_CURRENT_HP_OFFSET
                )[0],
                MAX_UNIT_STAT_VALUE + 5_000_000 if slot == 0 else 777,
            )

    def test_set_all_unit_levels_and_max_stats_updates_army_and_reserve(self) -> None:
        document = SaveDocument.from_bytes(make_save())
        second_army_slot = 1
        reserve_slot = UNIT_SLOTS - 1
        struct.pack_into("<h", document.state, ARMY_COUNT_OFFSET, 2)
        struct.pack_into("<h", document.state, RESERVE_COUNT_OFFSET, 1)

        for slot, level in ((0, 10), (second_army_slot, 20), (reserve_slot, 30)):
            base = ROSTER_OFFSET + slot * UNIT_SIZE
            struct.pack_into("<I", document.state, base + UNIT_USED_OFFSET, 1)
            struct.pack_into("<H", document.state, base + UNIT_LEVEL_OFFSET, level)
            for index, offset in enumerate(UNIT_STAT_OFFSETS):
                struct.pack_into("<Q", document.state, base + offset, 1000 + index)
            for index, offset in enumerate(UNIT_BASE_STAT_OFFSETS):
                struct.pack_into("<Q", document.state, base + offset, 2000 + index)
            for index, offset in enumerate(UNIT_EXTRACT_STAT_OFFSETS):
                struct.pack_into("<Q", document.state, base + offset, 3000 + index)
            struct.pack_into(
                "<Q",
                document.state,
                base + UNIT_CURRENT_HP_OFFSET,
                1000 if slot != second_army_slot else 77,
            )
            struct.pack_into(
                "<Q",
                document.state,
                base + UNIT_CURRENT_SP_OFFSET,
                1001 if slot != second_army_slot else 55,
            )

        first_base = ROSTER_OFFSET
        struct.pack_into(
            "<Q", document.state, first_base + UNIT_STAT_OFFSETS[0], 12_000_000
        )
        struct.pack_into(
            "<Q", document.state, first_base + UNIT_BASE_STAT_OFFSETS[0], 13_000_000
        )
        struct.pack_into(
            "<Q", document.state, first_base + UNIT_CURRENT_HP_OFFSET, 12_000_000
        )
        struct.pack_into(
            "<Q", document.state, first_base + UNIT_BASE_STAT_OFFSETS[2], 15_000_000
        )
        struct.pack_into(
            "<Q",
            document.state,
            first_base + UNIT_EXTRACT_STAT_OFFSETS[0],
            MAX_UNIT_EXTRACT_STAT_VALUES[0] + 5_000_000,
        )
        struct.pack_into(
            "<Q",
            document.state,
            first_base + UNIT_EXTRACT_STAT_OFFSETS[2],
            MAX_UNIT_EXTRACT_STAT_VALUES[2] + 5_000_000,
        )

        self.assertEqual(document.set_all_unit_levels_and_max_stats(20), (2, 3))
        self.assertEqual(document.set_all_unit_levels_and_max_stats(20), (0, 0))

        for slot, expected_hp, expected_sp in (
            (0, 12_000_000, 1001),
            (second_army_slot, 77, 55),
            (reserve_slot, 1000, 1001),
        ):
            base = ROSTER_OFFSET + slot * UNIT_SIZE
            self.assertEqual(
                struct.unpack_from("<H", document.state, base + UNIT_LEVEL_OFFSET)[0],
                20,
            )
            for index, offset in enumerate(UNIT_STAT_OFFSETS):
                self.assertEqual(
                    struct.unpack_from("<Q", document.state, base + offset)[0],
                    12_000_000 if slot == 0 and index == 0 else 1000 + index,
                )
            for index, offset in enumerate(UNIT_BASE_STAT_OFFSETS):
                self.assertEqual(
                    struct.unpack_from("<Q", document.state, base + offset)[0],
                    13_000_000
                    if slot == 0 and index == 0
                    else 15_000_000
                    if slot == 0 and index == 2
                    else MAX_UNIT_STAT_VALUE,
                )
            for index, offset in enumerate(UNIT_EXTRACT_STAT_OFFSETS):
                self.assertEqual(
                    struct.unpack_from("<Q", document.state, base + offset)[0],
                    MAX_UNIT_EXTRACT_STAT_VALUES[0] + 5_000_000
                    if slot == 0 and index == 0
                    else MAX_UNIT_EXTRACT_STAT_VALUES[2] + 5_000_000
                    if slot == 0 and index == 2
                    else MAX_UNIT_EXTRACT_STAT_VALUES[index],
                )
            self.assertEqual(
                struct.unpack_from("<Q", document.state, base + UNIT_CURRENT_HP_OFFSET)[0],
                expected_hp,
            )
            self.assertEqual(
                struct.unpack_from("<Q", document.state, base + UNIT_CURRENT_SP_OFFSET)[0],
                expected_sp,
            )

    def test_set_all_unit_levels_rejects_zero_level_without_partial_changes(self) -> None:
        document = SaveDocument.from_bytes(make_save())
        second_slot = 1
        struct.pack_into("<h", document.state, ARMY_COUNT_OFFSET, 2)
        struct.pack_into(
            "<I",
            document.state,
            ROSTER_OFFSET + second_slot * UNIT_SIZE + UNIT_USED_OFFSET,
            1,
        )
        struct.pack_into(
            "<H",
            document.state,
            ROSTER_OFFSET + second_slot * UNIT_SIZE + UNIT_LEVEL_OFFSET,
            0,
        )
        before = bytes(document.state)

        with self.assertRaisesRegex(ValueError, "current level is 0"):
            document.set_all_unit_levels_and_approximate_stats(20)

        self.assertEqual(bytes(document.state), before)

    def test_innocence_warehouse_edit_preserves_unmapped_bytes(self) -> None:
        document = SaveDocument.from_bytes(make_save())
        first_entry = INNOCENCE_WAREHOUSE_OFFSET
        last_entry = (
            first_entry
            + (INNOCENCE_WAREHOUSE_COUNT - 1) * INNOCENCE_WAREHOUSE_ENTRY_SIZE
        )
        for entry, record_id, subdued in (
            (first_entry, 1, False),
            (last_entry, 428, True),
        ):
            struct.pack_into("<H", document.state, entry, record_id)
            document.state[entry + 2] = 0x12
            document.state[entry + 3] = 0x34
            struct.pack_into("<II", document.state, entry + 4, 61, 4)
            struct.pack_into("<II", document.state, entry + 0x0C, 8, 2210)
            document.state[entry + INNOCENCE_WAREHOUSE_SUBDUED_OFFSET] = int(
                subdued
            )

        document.set_innocence_warehouse_values(0, 42, 256)
        saved = SaveDocument.from_bytes(document.to_bytes())
        self.assertEqual(saved.innocence_warehouse_slots(), [0, 255])
        self.assertEqual(saved.innocence_warehouse_values(0), (1, 42, 256, False))
        self.assertEqual(
            saved.innocence_warehouse_values(255), (428, 61, 4, True)
        )
        self.assertEqual(saved.state[first_entry + 2], 0x12)
        self.assertEqual(saved.state[first_entry + 3], 0x34)
        self.assertEqual(
            struct.unpack_from("<II", saved.state, first_entry + 0x0C), (8, 2210)
        )
        with self.assertRaises(ValueError):
            saved.set_innocence_warehouse_values(1, 42, 256)
        with self.assertRaises(ValueError):
            saved.set_innocence_warehouse_values(0, 0x100000000, 256)
        with self.assertRaises(ValueError):
            saved.innocence_warehouse_values(INNOCENCE_WAREHOUSE_COUNT)

    def test_subdue_all_skips_unique_innocents_and_preserves_other_bytes(self) -> None:
        document = SaveDocument.from_bytes(make_save())
        first_entry = INNOCENCE_WAREHOUSE_OFFSET
        second_entry = first_entry + INNOCENCE_WAREHOUSE_ENTRY_SIZE
        unique_entry_min = first_entry + 2 * INNOCENCE_WAREHOUSE_ENTRY_SIZE
        unique_entry_max = first_entry + 3 * INNOCENCE_WAREHOUSE_ENTRY_SIZE
        struct.pack_into("<H", document.state, first_entry, 356)
        document.state[first_entry + 2] = 0x12
        document.state[first_entry + 3] = 0x34
        struct.pack_into("<II", document.state, first_entry + 4, 62, 6)
        document.state[
            first_entry + 0x0C : first_entry + 0x14
        ] = b"\x0A\x00\x00\x00\x04\x08\x00\x00"
        struct.pack_into("<H", document.state, second_entry, 227)
        document.state[
            second_entry + INNOCENCE_WAREHOUSE_SUBDUED_OFFSET
        ] = 1
        struct.pack_into("<H", document.state, unique_entry_min, 202)
        struct.pack_into("<I", document.state, unique_entry_min + 4, 1)
        document.state[unique_entry_min + 3] = 0x7F
        struct.pack_into("<H", document.state, unique_entry_max, 252)
        struct.pack_into("<I", document.state, unique_entry_max + 4, 1)
        document.state[unique_entry_max + 3] = 0x6F

        self.assertEqual(document.subdue_all_innocence_warehouse(), 1)
        self.assertEqual(document.subdue_all_innocence_warehouse(), 0)
        saved = SaveDocument.from_bytes(document.to_bytes())
        self.assertEqual(saved.innocence_warehouse_slots(), [0, 1, 2, 3])
        self.assertEqual(saved.innocence_warehouse_values(0), (356, 62, 6, True))
        self.assertEqual(saved.innocence_warehouse_values(1), (227, 0, 0, True))
        self.assertEqual(saved.innocence_warehouse_values(2), (202, 1, 0, False))
        self.assertEqual(saved.innocence_warehouse_values(3), (252, 1, 0, False))
        self.assertEqual(saved.state[first_entry + 2], 0x12)
        self.assertEqual(saved.state[first_entry + 3], 0x34)
        self.assertEqual(
            saved.state[first_entry + 0x0C : first_entry + 0x14],
            b"\x0A\x00\x00\x00\x04\x08\x00\x01",
        )
        self.assertEqual(saved.state[unique_entry_min + 3], 0x7F)
        self.assertEqual(saved.state[unique_entry_max + 3], 0x6F)

    def test_move_all_residents_from_stored_and_equipped_items(self) -> None:
        document = SaveDocument.from_bytes(make_save())
        slot = document.unit_slots()[0]
        document.set_equipment(slot, [(1807, 0, 1, 1)] + [(0, 0, 0, 0)] * 4)
        equipment_base = ROSTER_OFFSET + slot * UNIT_SIZE + EQUIPMENT_OFFSET
        _set_resident_capacity(document, equipment_base, 1)
        equipped_resident = equipment_base + ITEM_RESIDENT_OFFSET
        equipped_record = bytes.fromhex(
            "07 00 00 00 23 00 00 00 46 00 00 00 "
            "89 08 00 00 eb 00 02 00"
        )
        inactive_equipped_record = bytes.fromhex(
            "08 00 00 00 24 00 00 00 47 00 00 00 "
            "8a 08 00 00 ec 00 02 00"
        )
        document.state[
            equipped_resident : equipped_resident + ITEM_RESIDENT_SIZE
        ] = equipped_record
        document.state[
            equipped_resident
            + ITEM_RESIDENT_SIZE : equipped_resident
            + 2 * ITEM_RESIDENT_SIZE
        ] = inactive_equipped_record

        stored_item = ITEM_STORAGE_OFFSET
        struct.pack_into("<H", document.state, stored_item + EQUIPMENT_ID_OFFSET, 219)
        _set_resident_capacity(document, stored_item, 1)
        stored_resident = stored_item + ITEM_RESIDENT_OFFSET
        stored_record = bytes.fromhex(
            "01 00 00 00 10 00 00 00 20 00 00 00 "
            "f0 07 00 00 1d 01 02 00"
        )
        document.state[
            stored_resident : stored_resident + ITEM_RESIDENT_SIZE
        ] = stored_record

        existing_entry = INNOCENCE_WAREHOUSE_OFFSET
        existing_record = bytes.fromhex(
            "63 00 12 00 3e 00 00 00 06 00 00 00 "
            "0a 00 00 00 04 08 00 00"
        )
        document.state[
            existing_entry : existing_entry + INNOCENCE_WAREHOUSE_ENTRY_SIZE
        ] = existing_record
        before = bytes(document.state)

        self.assertEqual(
            document.move_all_residents_to_innocence_warehouse(), (2, 0, 0, 0)
        )

        first_free = INNOCENCE_WAREHOUSE_OFFSET + INNOCENCE_WAREHOUSE_ENTRY_SIZE
        second_free = first_free + INNOCENCE_WAREHOUSE_ENTRY_SIZE
        self.assertEqual(
            document.state[first_free : first_free + ITEM_RESIDENT_SIZE],
            equipped_record,
        )
        self.assertEqual(
            document.state[second_free : second_free + ITEM_RESIDENT_SIZE],
            stored_record,
        )
        self.assertEqual(
            document.state[
                stored_resident : stored_resident + ITEM_RESIDENT_SIZE
            ],
            bytes(ITEM_RESIDENT_SIZE),
        )
        self.assertEqual(
            document.state[
                equipped_resident : equipped_resident + ITEM_RESIDENT_SIZE
            ],
            bytes(ITEM_RESIDENT_SIZE),
        )
        self.assertEqual(
            document.state[
                equipped_resident
                + ITEM_RESIDENT_SIZE : equipped_resident
                + 2 * ITEM_RESIDENT_SIZE
            ],
            inactive_equipped_record,
        )
        self.assertEqual(
            document.state[
                existing_entry : existing_entry + INNOCENCE_WAREHOUSE_ENTRY_SIZE
            ],
            existing_record,
        )
        self.assertEqual(document.innocence_warehouse_slots(), [0, 1, 2])

        expected_changed = set(
            range(stored_resident, stored_resident + ITEM_RESIDENT_SIZE)
        ) | set(
            range(equipped_resident, equipped_resident + ITEM_RESIDENT_SIZE)
        ) | set(range(first_free, first_free + ITEM_RESIDENT_SIZE)) | set(
            range(second_free, second_free + ITEM_RESIDENT_SIZE)
        )
        actual_changed = {
            index
            for index, (old, new) in enumerate(zip(before, document.state))
            if old != new
        }
        self.assertLessEqual(actual_changed, expected_changed)

        saved = SaveDocument.from_bytes(document.to_bytes())
        self.assertEqual(saved.innocence_warehouse_slots(), [0, 1, 2])
        self.assertEqual(
            saved.state[first_free : first_free + ITEM_RESIDENT_SIZE],
            equipped_record,
        )
        self.assertEqual(
            saved.state[second_free : second_free + ITEM_RESIDENT_SIZE],
            stored_record,
        )

    def test_move_all_residents_leaves_overflow_residents_on_items(self) -> None:
        document = SaveDocument.from_bytes(make_save())
        total_residents = INNOCENCE_WAREHOUSE_COUNT + 1
        items_needed = (total_residents + ITEM_RESIDENT_COUNT - 1) // ITEM_RESIDENT_COUNT
        for item_index in range(items_needed):
            item_base = ITEM_STORAGE_OFFSET + item_index * EQUIPMENT_SIZE
            struct.pack_into(
                "<H", document.state, item_base + EQUIPMENT_ID_OFFSET, 219
            )
            resident_count = min(
                ITEM_RESIDENT_COUNT,
                total_residents - item_index * ITEM_RESIDENT_COUNT,
            )
            _set_resident_capacity(document, item_base, resident_count)
            for resident_index in range(resident_count):
                resident = (
                    item_base
                    + ITEM_RESIDENT_OFFSET
                    + resident_index * ITEM_RESIDENT_SIZE
                )
                struct.pack_into(
                    "<H",
                    document.state,
                    resident + ITEM_RESIDENT_ID_OFFSET,
                    resident_index + 1,
                )

        last_resident = (
            ITEM_STORAGE_OFFSET
            + (items_needed - 1) * EQUIPMENT_SIZE
            + ITEM_RESIDENT_OFFSET
            + (total_residents - (items_needed - 1) * ITEM_RESIDENT_COUNT - 1)
            * ITEM_RESIDENT_SIZE
        )
        last_record = bytes(
            document.state[last_resident : last_resident + ITEM_RESIDENT_SIZE]
        )

        self.assertEqual(
            document.move_all_residents_to_innocence_warehouse(),
            (INNOCENCE_WAREHOUSE_TRANSFER_CAPACITY, 2, 0, 0),
        )
        self.assertEqual(
            document.innocence_warehouse_slots(),
            list(range(INNOCENCE_WAREHOUSE_TRANSFER_CAPACITY)),
        )
        self.assertEqual(
            document.state[last_resident : last_resident + ITEM_RESIDENT_SIZE],
            last_record,
        )

    def test_move_all_residents_reserves_capacity_with_existing_entries(self) -> None:
        document = SaveDocument.from_bytes(make_save())
        existing_count = INNOCENCE_WAREHOUSE_TRANSFER_CAPACITY - 1
        for slot in range(existing_count):
            struct.pack_into(
                "<H",
                document.state,
                INNOCENCE_WAREHOUSE_OFFSET
                + slot * INNOCENCE_WAREHOUSE_ENTRY_SIZE,
                slot + 1,
            )

        item_base = ITEM_STORAGE_OFFSET
        struct.pack_into("<H", document.state, item_base + EQUIPMENT_ID_OFFSET, 219)
        _set_resident_capacity(document, item_base, 2)
        first_resident = item_base + ITEM_RESIDENT_OFFSET
        second_resident = first_resident + ITEM_RESIDENT_SIZE
        struct.pack_into("<H", document.state, first_resident, 1)
        struct.pack_into("<H", document.state, second_resident, 2)
        second_record = bytes(
            document.state[second_resident : second_resident + ITEM_RESIDENT_SIZE]
        )

        self.assertEqual(
            document.move_all_residents_to_innocence_warehouse(), (1, 1, 0, 0)
        )
        self.assertEqual(
            document.innocence_warehouse_slots(),
            list(range(INNOCENCE_WAREHOUSE_TRANSFER_CAPACITY)),
        )
        self.assertEqual(
            document.state[second_resident : second_resident + ITEM_RESIDENT_SIZE],
            second_record,
        )
        final_slot = (
            INNOCENCE_WAREHOUSE_OFFSET
            + (INNOCENCE_WAREHOUSE_COUNT - 1) * INNOCENCE_WAREHOUSE_ENTRY_SIZE
        )
        self.assertEqual(
            document.state[final_slot : final_slot + INNOCENCE_WAREHOUSE_ENTRY_SIZE],
            bytes(INNOCENCE_WAREHOUSE_ENTRY_SIZE),
        )

    def test_move_all_residents_leaves_amount_one_residents_on_items(self) -> None:
        document = SaveDocument.from_bytes(make_save())
        item_base = ITEM_STORAGE_OFFSET
        struct.pack_into("<H", document.state, item_base + EQUIPMENT_ID_OFFSET, 219)
        _set_resident_capacity(document, item_base, 5)
        special_resident = item_base + ITEM_RESIDENT_OFFSET
        regular_resident = special_resident + 3 * ITEM_RESIDENT_SIZE
        unknown_unique_resident = regular_resident + ITEM_RESIDENT_SIZE
        special_records = [
            struct.pack("<II", resident_id, 1) + bytes(ITEM_RESIDENT_SIZE - 8)
            for resident_id in (202, 229, 252)
        ]
        regular_record = struct.pack("<II", 3, 2) + bytes(ITEM_RESIDENT_SIZE - 8)
        unknown_unique_record = struct.pack("<II", 300, 1) + bytes(
            ITEM_RESIDENT_SIZE - 8
        )
        for index, record in enumerate(special_records):
            start = special_resident + index * ITEM_RESIDENT_SIZE
            document.state[start : start + ITEM_RESIDENT_SIZE] = record
        document.state[
            regular_resident : regular_resident + ITEM_RESIDENT_SIZE
        ] = regular_record
        document.state[
            unknown_unique_resident : unknown_unique_resident + ITEM_RESIDENT_SIZE
        ] = unknown_unique_record

        self.assertEqual(
            document.move_all_residents_to_innocence_warehouse(), (1, 0, 4, 0)
        )
        self.assertEqual(
            document.state[
                INNOCENCE_WAREHOUSE_OFFSET : INNOCENCE_WAREHOUSE_OFFSET
                + ITEM_RESIDENT_SIZE
            ],
            regular_record,
        )
        for index, record in enumerate(special_records):
            start = special_resident + index * ITEM_RESIDENT_SIZE
            self.assertEqual(
                document.state[start : start + ITEM_RESIDENT_SIZE], record
            )
        self.assertEqual(
            document.state[
                unknown_unique_resident : unknown_unique_resident
                + ITEM_RESIDENT_SIZE
            ],
            unknown_unique_record,
        )
        self.assertEqual(
            document.state[
                regular_resident : regular_resident + ITEM_RESIDENT_SIZE
            ],
            bytes(ITEM_RESIDENT_SIZE),
        )

    def test_move_all_residents_preserves_max_level_equipped_residents(self) -> None:
        document = SaveDocument.from_bytes(make_save())
        slot = document.unit_slots()[0]
        document.set_equipment(slot, [(1807, 0, 1, 1)] + [(0, 0, 0, 0)] * 4)
        equipment_base = ROSTER_OFFSET + slot * UNIT_SIZE + EQUIPMENT_OFFSET
        _set_resident_capacity(document, equipment_base, 2)

        maxed_equipped = equipment_base + ITEM_RESIDENT_OFFSET
        movable_equipped = maxed_equipped + ITEM_RESIDENT_SIZE
        maxed_record = struct.pack("<II", 3, 50_000) + bytes(
            ITEM_RESIDENT_SIZE - 8
        )
        movable_record = struct.pack("<II", 3, 49_999) + bytes(
            ITEM_RESIDENT_SIZE - 8
        )
        document.state[
            maxed_equipped : maxed_equipped + ITEM_RESIDENT_SIZE
        ] = maxed_record
        document.state[
            movable_equipped : movable_equipped + ITEM_RESIDENT_SIZE
        ] = movable_record

        stored_item = ITEM_STORAGE_OFFSET
        struct.pack_into("<H", document.state, stored_item + EQUIPMENT_ID_OFFSET, 219)
        _set_resident_capacity(document, stored_item, 1)
        maxed_stored = stored_item + ITEM_RESIDENT_OFFSET
        document.state[
            maxed_stored : maxed_stored + ITEM_RESIDENT_SIZE
        ] = maxed_record

        self.assertEqual(
            document.move_all_residents_to_innocence_warehouse(),
            (2, 0, 0, 1),
        )
        first_destination = INNOCENCE_WAREHOUSE_OFFSET
        second_destination = first_destination + INNOCENCE_WAREHOUSE_ENTRY_SIZE
        self.assertEqual(
            document.state[
                first_destination : first_destination + ITEM_RESIDENT_SIZE
            ],
            movable_record,
        )
        self.assertEqual(
            document.state[
                second_destination : second_destination + ITEM_RESIDENT_SIZE
            ],
            maxed_record,
        )
        self.assertEqual(
            document.state[
                maxed_equipped : maxed_equipped + ITEM_RESIDENT_SIZE
            ],
            maxed_record,
        )
        self.assertEqual(
            document.state[
                movable_equipped : movable_equipped + ITEM_RESIDENT_SIZE
            ],
            bytes(ITEM_RESIDENT_SIZE),
        )
        self.assertEqual(
            document.state[
                maxed_stored : maxed_stored + ITEM_RESIDENT_SIZE
            ],
            bytes(ITEM_RESIDENT_SIZE),
        )

    def test_setters_reject_out_of_range_values(self) -> None:
        document = SaveDocument.from_bytes(make_save())
        with self.assertRaises(ValueError):
            document.set_hl(MAX_HL + 1)
        with self.assertRaises(ValueError):
            document.set_item_points(-1)
        slot = document.unit_slots()[0]
        with self.assertRaises(ValueError):
            document.set_equipment(slot, [(0, MAX_EQUIPMENT_LEVEL + 1, 0, 0)] * 5)
        with self.assertRaises(ValueError):
            document.set_all_equipment_levels(-1)
        with self.assertRaises(ValueError):
            document.set_all_equipment_levels(MAX_EQUIPMENT_LEVEL + 1)
        with self.assertRaises(ValueError):
            document.set_all_unit_levels_and_approximate_stats(0)
        with self.assertRaises(ValueError):
            document.set_all_unit_levels_and_approximate_stats(MAX_LEVEL + 1)
        with self.assertRaises(ValueError):
            document.set_residents(slot, 0, [(0, 0, 0, False)] * 8)
        with self.assertRaises(ValueError):
            document.set_residents(
                slot,
                0,
                [(0, 0, 0, False)] * 8 + [(0x10000, 0, 0, False)],
            )
        with self.assertRaises(ValueError):
            document.set_residents(
                slot,
                0,
                [(0, 0x100000000, 0, False)]
                + [(0, 0, 0, False)] * (ITEM_RESIDENT_COUNT - 1),
            )


if __name__ == "__main__":
    unittest.main()
