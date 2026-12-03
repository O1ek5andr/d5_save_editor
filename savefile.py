from __future__ import annotations

import os
import random
import re
import struct
import zlib
from dataclasses import dataclass
from pathlib import Path


HEADER_SIZE = 0x1C0
SAVE_MAGIC = b"NIS_DISGAEA5_COMPLETE_SAVEDATA_"
BODY_MAGIC = 0xE5B2688ACB279CA6
BODY_KEY = 0xE76FCBE3F6D46A37
STATE_SIZE = 0x89B8C8

HL_OFFSET = 0xA18
ITEM_POINTS_OFFSET = 0xA30

ROSTER_OFFSET = 0x23B2B8
UNIT_SIZE = 0x4750
UNIT_SLOTS = 128
ARMY_COUNT_OFFSET = 0x5A7F9C
RESERVE_COUNT_OFFSET = 0x5A7F9E
UNIT_USED_OFFSET = 0x0
UNIT_NAME_OFFSET = 0xBC8
UNIT_LEVEL_OFFSET = 0x2DFC
UNIT_MANA_OFFSET = 0x2DF8
# Calculated stats saved by the game: max HP/SP, ATK, DEF, INT, RES, HIT, and SPD.
UNIT_STAT_NAMES = ("HP", "SP", "ATK", "DEF", "INT", "RES", "HIT", "SPD")
UNIT_CURRENT_HP_OFFSET = 0x2CC8
UNIT_CURRENT_SP_OFFSET = 0x2CD0
UNIT_STAT_OFFSETS = (0x2CD8, 0x2CE0, *range(0x2CE8, 0x2D18, 8))
UNIT_MOVEMENT_STAT_NAMES = ("Move", "Jump", "Throw", "Counter", "Critical %")
UNIT_MOVEMENT_STAT_OFFSETS = (
    (0x2E1C, 0x2E1D),
    (0x2E1A, 0x2E1B),
    (0x2E20, 0x2E21),
    (0x2E1E, 0x2E1F),
    (0x2E22, 0x2E23),
)
UNIT_ATTACK_RANGE_OFFSET = 0x2E25
# Source stats used by the game to recalculate the current values when loading.
UNIT_BASE_STAT_OFFSETS = tuple(range(0x2D18, 0x2D58, 8))
# Accumulated permanent stat bonuses from consumed extracts.
UNIT_EXTRACT_STAT_OFFSETS = tuple(range(0x2D58, 0x2D98, 8))
UNIT_LEVEL_SCALED_STAT_OFFSETS = (
    UNIT_CURRENT_HP_OFFSET,
    UNIT_CURRENT_SP_OFFSET,
    *UNIT_STAT_OFFSETS,
    *UNIT_BASE_STAT_OFFSETS,
)
MAX_UNIT_STAT_VALUE = 10_000_000
# Extract bonus thresholds observed in Save_077 at the game's displayed stat cap.
MAX_UNIT_EXTRACT_STAT_VALUES = (
    98_685_065,
    910_000_000,
    96_141_734,
    94_375_814,
    94_441_982,
    94_518_467,
    94_737_414,
    94_104_098,
)
UNIT_WEAPON_OFFSET = 0x2DA8
WEAPON_COUNT = 10
WEAPON_SIZE = 8
EQUIPMENT_OFFSET = 0x10
EQUIPMENT_SIZE = 0x258
EQUIPMENT_COUNT = 5
ITEM_STORAGE_OFFSET = 0x4865C0
ITEM_STORAGE_MAX_COUNT = (ARMY_COUNT_OFFSET - ITEM_STORAGE_OFFSET) // EQUIPMENT_SIZE
EQUIPMENT_ID_OFFSET = 0x128
EQUIPMENT_LEVEL_COPY_OFFSET = 0x12C
EQUIPMENT_LEVEL_OFFSET = 0x13E
EQUIPMENT_RARITY_OFFSET = 0x145
EQUIPMENT_TYPE_OFFSET = 0x147
EQUIPMENT_RESIDENT_CAPACITY_OFFSET = 0x148
EQUIPMENT_RANK_OFFSET = 0x14C
ITEM_RESIDENT_OFFSET = 0x04
ITEM_RESIDENT_SIZE = 0x14
ITEM_RESIDENT_COUNT = 9
ITEM_RESIDENT_ID_OFFSET = 0x00
ITEM_RESIDENT_LEVEL_OFFSET = 0x04
ITEM_RESIDENT_GROWTH_OFFSET = 0x08
ITEM_RESIDENT_SUBDUED_OFFSET = 0x13
STAT_INNOCENT_TYPES = (
    (1, "Dietician", "HP"),
    (2, "Master", "SP"),
    (3, "Gladiator", "ATK"),
    (4, "Sentry", "DEF"),
    (5, "Tutor", "INT"),
    (6, "Physician", "RES"),
    (7, "Marksman", "HIT"),
    (8, "Coach", "SPD"),
)
STAT_INNOCENT_IDS = tuple(innocent_id for innocent_id, _, _ in STAT_INNOCENT_TYPES)
BATCH_INNOCENT_TYPES = STAT_INNOCENT_TYPES + (
    (11, "Muscleman", "ATK + HP"),
    (12, "Sprinter", "ATK + SPD"),
    (13, "Nerd", "INT + SP"),
    (14, "Hard Worker", "ATK + INT"),
    (15, "Patient", "DEF + RES"),
    (16, "Pugilist", "ATK + HIT"),
    (17, "Sniper", "HIT + SPD"),
)
BATCH_INNOCENT_IDS = tuple(
    innocent_id for innocent_id, _, _ in BATCH_INNOCENT_TYPES
)
MAX_STAT_INNOCENT_LEVEL = 50_000
INNOCENCE_WAREHOUSE_OFFSET = 0x87A3EC
INNOCENCE_WAREHOUSE_COUNT = 256
INNOCENCE_WAREHOUSE_TRANSFER_CAPACITY = INNOCENCE_WAREHOUSE_COUNT - 1
INNOCENCE_WAREHOUSE_ENTRY_SIZE = 0x14
INNOCENCE_WAREHOUSE_SUBDUED_OFFSET = ITEM_RESIDENT_SUBDUED_OFFSET
INNOCENCE_WAREHOUSE_VALUE_OFFSET = 0x04
INNOCENCE_WAREHOUSE_GROWTH_OFFSET = 0x08
UNIQUE_RESIDENT_ID_MIN = 0xCA
UNIQUE_RESIDENT_ID_MAX = 0xFC
STAT_INNOCENT_LEVEL_CAP = 50_000
AILMENT_INNOCENT_LEVEL_CAP = 100
WEAPON_RESIST_INNOCENT_LEVEL_CAP = 20
BROKER_INNOCENT_LEVEL_CAP = 300
STATISTICIAN_INNOCENT_LEVEL_CAP = 900
INSTRUCTOR_INNOCENT_LEVEL_CAP = 1_900

MAX_HL = 0x7FFFFFFFFFFFFFFF
MAX_ITEM_POINTS = 0xFFFFFFFF
MAX_LEVEL = 9999
MAX_WEAPON_LEVEL = 101
MAX_EQUIPMENT_RANK = 140
MAX_EQUIPMENT_LEVEL = 9999
MAX_EQUIPMENT_RARITY = 100
MAX_EQUIPMENT_POP_CAPACITY = 8


def equipment_rarity_label(rarity: int) -> str:
    if not 0 <= rarity <= MAX_EQUIPMENT_RARITY:
        return "Unknown"
    if 0 <= rarity < 25:
        return "Common"
    if rarity < 50:
        return "Rare"
    if rarity < 100:
        return "Legend"
    if rarity == 100:
        return "Epic"
    return "Unknown"


def _decode_header(data: bytes) -> bytes:
    return bytes(
        (((value ^ 0xF0) >> 4) | (((value ^ 0xF0) & 0x0F) << 4))
        for value in data
    )


def _encode_header(data: bytes) -> bytes:
    return bytes(
        (((value >> 4) | ((value & 0x0F) << 4)) ^ 0xF0)
        for value in data
    )


def _xor_body(data: bytes) -> bytes:
    key = struct.pack("<Q", BODY_KEY)
    whole_words = len(data) // len(key)
    masked = bytearray(data)
    for offset in range(whole_words * len(key)):
        masked[offset] ^= key[offset % len(key)]
    return bytes(masked)


def _decompress_yukes_lz(data: bytes, expected_size: int) -> bytes:
    output = bytearray()
    position = 0

    def require(count: int) -> None:
        if position + count > len(data):
            raise ValueError("truncated Yukes LZ stream")

    while len(output) < expected_size:
        require(1)
        command = data[position]
        position += 1

        if command < 0x80:
            length = command
            require(length)
            if len(output) + length > expected_size:
                raise ValueError("Yukes LZ stream exceeds its declared size")
            output.extend(data[position:position + length])
            position += length
            continue

        if command < 0xC0:
            length = ((command >> 4) & 0x03) + 1
            distance = (command & 0x0F) + 1
        elif command < 0xE0:
            length = (command & 0x3F) + 2
            require(1)
            distance = data[position] + 1
            position += 1
        else:
            require(2)
            next_one, next_two = data[position:position + 2]
            position += 2
            length = (((command & 0x1F) << 4) | (next_one >> 4)) + 3
            distance = (((next_one & 0x0F) << 8) | next_two) + 1

        if distance > len(output):
            raise ValueError("invalid Yukes LZ back-reference")
        if len(output) + length > expected_size:
            raise ValueError("Yukes LZ stream exceeds its declared size")
        for _ in range(length):
            output.append(output[-distance])

    return bytes(output)


def _decompress_ykcmp(data: bytes) -> bytes:
    if len(data) < 20 or data[:8] != b"YKCMP_V1":
        raise ValueError("missing YKCMP_V1 container")

    compression_type, total_size, raw_size = struct.unpack_from("<III", data, 8)
    if total_size < 20 or total_size > len(data):
        raise ValueError("invalid YKCMP container size")
    if raw_size != STATE_SIZE:
        raise ValueError(
            f"unexpected game-state size {raw_size:#x}; expected {STATE_SIZE:#x}"
        )

    if compression_type == 4:
        output = _decompress_yukes_lz(data[20:total_size], raw_size)
    elif compression_type == 7:
        try:
            output = zlib.decompress(data[20:total_size])
        except zlib.error as error:
            raise ValueError(f"invalid YKCMP zlib stream: {error}") from error
    else:
        raise ValueError(f"unsupported YKCMP compression type {compression_type}")

    if len(output) != raw_size:
        raise ValueError(
            f"YKCMP size mismatch: decoded {len(output)} bytes, expected {raw_size}"
        )
    return output


def _compress_ykcmp(data: bytes) -> bytes:
    compressed = zlib.compress(data, level=9)
    return (
        b"YKCMP_V1"
        + struct.pack("<III", 7, len(compressed) + 20, len(data))
        + compressed
    )


def _text(data: bytes) -> str:
    return data.split(b"\0", 1)[0].decode("utf-8", errors="replace")


def _is_unique_innocent(resident_id: int, value: int) -> bool:
    return (
        UNIQUE_RESIDENT_ID_MIN <= resident_id <= UNIQUE_RESIDENT_ID_MAX
        and value == 1
    )


def _innocent_level_cap(resident_id: int) -> int | None:
    if 1 <= resident_id <= 8 or 11 <= resident_id <= 17:
        return STAT_INNOCENT_LEVEL_CAP
    if (
        21 <= resident_id <= 28
        or 41 <= resident_id <= 47
        or 51 <= resident_id <= 53
    ):
        return AILMENT_INNOCENT_LEVEL_CAP
    if 61 <= resident_id <= 68:
        return WEAPON_RESIST_INNOCENT_LEVEL_CAP
    if resident_id in (71, 73):
        return BROKER_INNOCENT_LEVEL_CAP
    if resident_id == 72:
        return STATISTICIAN_INNOCENT_LEVEL_CAP
    if 74 <= resident_id <= 75:
        return INSTRUCTOR_INNOCENT_LEVEL_CAP
    return None


@dataclass
class SaveDocument:
    path: Path
    header: bytearray
    state: bytearray

    @classmethod
    def load(cls, path: str | os.PathLike[str]) -> SaveDocument:
        save_path = Path(path)
        return cls.from_bytes(save_path.read_bytes(), save_path)

    @classmethod
    def from_bytes(
        cls, data: bytes, path: str | os.PathLike[str] = "save.sav"
    ) -> SaveDocument:
        if len(data) < HEADER_SIZE + 8:
            raise ValueError("file is too short to be a Disgaea 5 save")

        header = bytearray(_decode_header(data[:HEADER_SIZE]))
        if not header.startswith(SAVE_MAGIC):
            raise ValueError("not a Disgaea 5 Complete save file")

        body_size = struct.unpack_from("<I", header, 0x38)[0]
        available_body_size = len(data) - HEADER_SIZE
        if body_size < 8 or body_size > available_body_size:
            raise ValueError("invalid save body size in header")

        body = data[HEADER_SIZE:HEADER_SIZE + body_size]
        if struct.unpack_from("<Q", body)[0] != BODY_MAGIC:
            raise ValueError("unknown Disgaea 5 save body")

        state = _decompress_ykcmp(_xor_body(body[8:]))
        if len(state) != STATE_SIZE:
            raise ValueError(
                f"unexpected game-state size {len(state):#x}; expected {STATE_SIZE:#x}"
            )

        return cls(Path(path), header, bytearray(state))

    @property
    def title(self) -> str:
        return _text(self.header[0x40:0xC0])

    @property
    def chapter(self) -> str:
        return _text(self.header[0xC0:0x140])

    @property
    def hl(self) -> int:
        return struct.unpack_from("<Q", self.state, HL_OFFSET)[0]

    @property
    def item_points(self) -> int:
        return struct.unpack_from("<I", self.state, ITEM_POINTS_OFFSET)[0]

    def set_hl(self, value: int) -> None:
        self._validate_range(value, 0, MAX_HL, "HL")
        struct.pack_into("<Q", self.state, HL_OFFSET, value)

    def set_item_points(self, value: int) -> None:
        self._validate_range(value, 0, MAX_ITEM_POINTS, "Item Points")
        struct.pack_into("<I", self.state, ITEM_POINTS_OFFSET, value)

    def unit_slots(self) -> list[int]:
        army_count = struct.unpack_from("<h", self.state, ARMY_COUNT_OFFSET)[0]
        reserve_count = struct.unpack_from("<h", self.state, RESERVE_COUNT_OFFSET)[0]
        if not 0 <= army_count <= UNIT_SLOTS:
            raise ValueError(f"invalid army count in save: {army_count}")
        if not 0 <= reserve_count <= UNIT_SLOTS:
            raise ValueError(f"invalid reserve count in save: {reserve_count}")
        if army_count + reserve_count > UNIT_SLOTS:
            raise ValueError("army and reserve counts exceed the roster capacity")
        return list(range(army_count)) + list(
            range(UNIT_SLOTS - reserve_count, UNIT_SLOTS)
        )

    def unit_info(self, slot: int) -> dict[str, int | str]:
        base = self._unit_base(slot)
        name = _text(self.state[base + UNIT_NAME_OFFSET:base + UNIT_NAME_OFFSET + 52])
        level = struct.unpack_from("<H", self.state, base + UNIT_LEVEL_OFFSET)[0]
        mana = struct.unpack_from("<I", self.state, base + UNIT_MANA_OFFSET)[0]
        class_id = struct.unpack_from("<I", self.state, base + 0x2E04)[0]
        return {
            "name": name or f"Unit slot {slot + 1}",
            "level": level,
            "mana": mana,
            "class_id": class_id,
        }

    def unit_current_hp_sp(self, slot: int) -> tuple[int, int]:
        base = self._unit_base(slot)
        return (
            struct.unpack_from("<Q", self.state, base + UNIT_CURRENT_HP_OFFSET)[0],
            struct.unpack_from("<Q", self.state, base + UNIT_CURRENT_SP_OFFSET)[0],
        )

    def unit_stat_values(self, slot: int) -> list[int]:
        base = self._unit_base(slot)
        return [
            struct.unpack_from("<Q", self.state, base + offset)[0]
            for offset in UNIT_BASE_STAT_OFFSETS
        ]

    def unit_extract_stat_values(self, slot: int) -> list[int]:
        base = self._unit_base(slot)
        return [
            struct.unpack_from("<Q", self.state, base + offset)[0]
            for offset in UNIT_EXTRACT_STAT_OFFSETS
        ]

    def unit_calculated_stat_values(self, slot: int) -> list[int]:
        base = self._unit_base(slot)
        return [
            struct.unpack_from("<Q", self.state, base + offset)[0]
            for offset in UNIT_STAT_OFFSETS
        ]

    def unit_movement_values(self, slot: int) -> list[tuple[int, int]]:
        base = self._unit_base(slot)
        return [
            (self.state[base + base_offset], self.state[base + effective_offset])
            for base_offset, effective_offset in UNIT_MOVEMENT_STAT_OFFSETS
        ]

    def unit_attack_range(self, slot: int) -> int:
        base = self._unit_base(slot)
        return struct.unpack_from(
            "<H", self.state, base + UNIT_ATTACK_RANGE_OFFSET
        )[0]

    def weapon_values(self, slot: int) -> list[tuple[int, int]]:
        base = self._unit_base(slot) + UNIT_WEAPON_OFFSET
        return [
            (
                self.state[base + index * WEAPON_SIZE + 4],
                self.state[base + index * WEAPON_SIZE + 6],
            )
            for index in range(WEAPON_COUNT)
        ]

    def set_unit(
        self,
        slot: int,
        level: int,
        mana: int,
        weapon_values: list[tuple[int, int]],
        unit_stats: list[int] | None = None,
        movement_values: list[tuple[int, int]] | None = None,
        attack_range: int | None = None,
        current_hp_sp: tuple[int, int] | None = None,
        extract_stats: list[int] | None = None,
    ) -> None:
        self._validate_range(level, 1, MAX_LEVEL, "Level")
        self._validate_range(mana, 0, 0xFFFFFFFF, "Mana")
        if len(weapon_values) != WEAPON_COUNT:
            raise ValueError(f"exactly {WEAPON_COUNT} weapon entries are required")
        for weapon_level, aptitude in weapon_values:
            self._validate_range(
                weapon_level, 0, MAX_WEAPON_LEVEL, "Weapon level"
            )
            self._validate_range(aptitude, 0, 0xFF, "Weapon aptitude")
        if unit_stats is not None:
            if len(unit_stats) != len(UNIT_STAT_OFFSETS):
                raise ValueError(
                    f"exactly {len(UNIT_STAT_OFFSETS)} character stats are required"
                )
            for name, value in zip(UNIT_STAT_NAMES, unit_stats):
                self._validate_range(value, 0, 0xFFFFFFFFFFFFFFFF, name)
        if extract_stats is not None:
            if len(extract_stats) != len(UNIT_EXTRACT_STAT_OFFSETS):
                raise ValueError(
                    f"exactly {len(UNIT_EXTRACT_STAT_OFFSETS)} extract bonuses are required"
                )
            for name, value in zip(UNIT_STAT_NAMES, extract_stats):
                self._validate_range(
                    value, 0, 0xFFFFFFFFFFFFFFFF, f"{name} extract bonus"
                )
        if current_hp_sp is not None:
            if len(current_hp_sp) != 2:
                raise ValueError("exactly current HP and SP values are required")
            for name, value in zip(("Current HP", "Current SP"), current_hp_sp):
                self._validate_range(value, 0, 0xFFFFFFFFFFFFFFFF, name)
        if movement_values is not None:
            if len(movement_values) != len(UNIT_MOVEMENT_STAT_NAMES):
                raise ValueError(
                    f"exactly {len(UNIT_MOVEMENT_STAT_NAMES)} movement stats are required"
                )
            for name, (base_value, effective_value) in zip(
                UNIT_MOVEMENT_STAT_NAMES, movement_values
            ):
                self._validate_range(base_value, 0, 0xFF, f"{name} base")
                self._validate_range(
                    effective_value, 0, 0xFF, f"{name} effective"
                )
        if attack_range is not None:
            self._validate_range(attack_range, 0, 0xFFFF, "Attack range")

        base = self._unit_base(slot)
        current_level = struct.unpack_from(
            "<H", self.state, base + UNIT_LEVEL_OFFSET
        )[0]
        if unit_stats is None:
            parameter_updates = self._scaled_unit_stat_updates(
                base, current_level, level
            )
        else:
            parameter_updates = self._unit_stat_write_updates(base, unit_stats)
        struct.pack_into("<H", self.state, base + UNIT_LEVEL_OFFSET, level)
        struct.pack_into("<I", self.state, base + UNIT_MANA_OFFSET, mana)
        for offset, value in parameter_updates:
            struct.pack_into("<Q", self.state, offset, value)
        if current_hp_sp is not None:
            struct.pack_into(
                "<Q", self.state, base + UNIT_CURRENT_HP_OFFSET, current_hp_sp[0]
            )
            struct.pack_into(
                "<Q", self.state, base + UNIT_CURRENT_SP_OFFSET, current_hp_sp[1]
            )
        if extract_stats is not None:
            for offset, value in zip(UNIT_EXTRACT_STAT_OFFSETS, extract_stats):
                struct.pack_into("<Q", self.state, base + offset, value)
        for index, (weapon_level, aptitude) in enumerate(weapon_values):
            weapon = base + UNIT_WEAPON_OFFSET + index * WEAPON_SIZE
            struct.pack_into("<I", self.state, weapon, _weapon_experience(weapon_level))
            self.state[weapon + 4] = weapon_level
            self.state[weapon + 6] = aptitude
        if movement_values is not None:
            for (base_offset, effective_offset), (base_value, effective_value) in zip(
                UNIT_MOVEMENT_STAT_OFFSETS, movement_values
            ):
                self.state[base + base_offset] = base_value
                self.state[base + effective_offset] = effective_value
        if attack_range is not None:
            struct.pack_into(
                "<H", self.state, base + UNIT_ATTACK_RANGE_OFFSET, attack_range
            )

    def set_all_unit_levels_and_approximate_stats(self, level: int) -> int:
        self._validate_range(level, 1, MAX_LEVEL, "Level")
        level_updates: list[tuple[int, int]] = []
        parameter_updates: list[tuple[int, int]] = []
        changed_count = 0

        for slot in self.unit_slots():
            base = self._unit_base(slot)
            level_offset = base + UNIT_LEVEL_OFFSET
            current_level = struct.unpack_from("<H", self.state, level_offset)[0]
            parameter_updates.extend(
                self._scaled_unit_stat_updates(base, current_level, level)
            )

            if current_level != level:
                level_updates.append((level_offset, level))
                changed_count += 1

        for offset, value in level_updates:
            struct.pack_into("<H", self.state, offset, value)
        for offset, value in parameter_updates:
            struct.pack_into("<Q", self.state, offset, value)
        return changed_count

    def set_all_unit_levels_and_max_stats(self, level: int) -> tuple[int, int]:
        self._validate_range(level, 1, MAX_LEVEL, "Level")
        level_updates: list[tuple[int, int]] = []
        stat_updates: list[tuple[int, int]] = []
        changed_level_count = 0
        changed_stat_slots = set()
        max_stats = [MAX_UNIT_STAT_VALUE] * len(UNIT_STAT_OFFSETS)
        max_extracts = list(MAX_UNIT_EXTRACT_STAT_VALUES)

        for slot in self.unit_slots():
            base = self._unit_base(slot)
            level_offset = base + UNIT_LEVEL_OFFSET
            current_level = struct.unpack_from("<H", self.state, level_offset)[0]
            if current_level != level:
                level_updates.append((level_offset, level))
                changed_level_count += 1

            unit_updates = self._unit_stat_write_updates(
                base, max_stats, preserve_above_target=True
            )
            unit_updates.extend(
                self._unit_extract_stat_write_updates(
                    base, max_extracts, preserve_above_target=True
                )
            )
            if unit_updates:
                changed_stat_slots.add(slot)
                stat_updates.extend(unit_updates)

        for offset, value in level_updates:
            struct.pack_into("<H", self.state, offset, value)
        for offset, value in stat_updates:
            struct.pack_into("<Q", self.state, offset, value)
        return changed_level_count, len(changed_stat_slots)

    def set_unit_stats_to_target(self, slot: int) -> bool:
        base = self._unit_base(slot)
        values = [MAX_UNIT_STAT_VALUE] * len(UNIT_STAT_OFFSETS)
        updates = self._unit_stat_write_updates(
            base, values, preserve_above_target=True
        )
        updates.extend(
            self._unit_extract_stat_write_updates(
                base,
                list(MAX_UNIT_EXTRACT_STAT_VALUES),
                preserve_above_target=True,
            )
        )
        for offset, value in updates:
            struct.pack_into("<Q", self.state, offset, value)
        return bool(updates)

    def set_all_unit_stats_to_target(self) -> int:
        updates: list[tuple[int, int]] = []
        changed_slots = set()
        max_extracts = list(MAX_UNIT_EXTRACT_STAT_VALUES)
        for slot in self.unit_slots():
            base = self._unit_base(slot)
            values = [MAX_UNIT_STAT_VALUE] * len(UNIT_STAT_OFFSETS)
            unit_updates = self._unit_stat_write_updates(
                base, values, preserve_above_target=True
            )
            unit_updates.extend(
                self._unit_extract_stat_write_updates(
                    base,
                    max_extracts,
                    preserve_above_target=True,
                )
            )
            if unit_updates:
                changed_slots.add(slot)
                updates.extend(unit_updates)

        for offset, value in updates:
            struct.pack_into("<Q", self.state, offset, value)
        return len(changed_slots)

    def _unit_stat_write_updates(
        self,
        base: int,
        values: list[int],
        *,
        preserve_above_target: bool = False,
    ) -> list[tuple[int, int]]:
        updates = []
        for offset, value in zip(UNIT_BASE_STAT_OFFSETS, values):
            full_offset = base + offset
            current_value = struct.unpack_from("<Q", self.state, full_offset)[0]
            new_value = max(current_value, value) if preserve_above_target else value
            if current_value != new_value:
                updates.append((full_offset, new_value))
        return updates

    def _unit_extract_stat_write_updates(
        self,
        base: int,
        values: list[int],
        *,
        preserve_above_target: bool = False,
    ) -> list[tuple[int, int]]:
        updates = []
        for offset, value in zip(UNIT_EXTRACT_STAT_OFFSETS, values):
            full_offset = base + offset
            current_value = struct.unpack_from("<Q", self.state, full_offset)[0]
            new_value = max(current_value, value) if preserve_above_target else value
            if current_value != new_value:
                updates.append((full_offset, new_value))
        return updates

    def _scaled_unit_stat_updates(
        self, base: int, current_level: int, new_level: int
    ) -> list[tuple[int, int]]:
        if current_level == 0:
            slot = (base - ROSTER_OFFSET) // UNIT_SIZE
            raise ValueError(
                f"cannot scale parameters for unit slot {slot + 1} "
                "because its current level is 0"
            )

        updates = []
        for relative_offset in UNIT_LEVEL_SCALED_STAT_OFFSETS:
            offset = base + relative_offset
            current_value = struct.unpack_from("<Q", self.state, offset)[0]
            scaled_value = (
                current_value * new_level + current_level // 2
            ) // current_level
            if scaled_value > 0xFFFFFFFFFFFFFFFF:
                slot = (base - ROSTER_OFFSET) // UNIT_SIZE
                raise ValueError(
                    f"scaled parameter at unit slot {slot + 1} exceeds "
                    "the save format limit"
                )
            if scaled_value != current_value:
                updates.append((offset, scaled_value))
        return updates

    def equipment_values(self, slot: int) -> list[tuple[int, int, int, int]]:
        base = self._unit_base(slot) + EQUIPMENT_OFFSET
        return [
            self._item_values(base + index * EQUIPMENT_SIZE)
            for index in range(EQUIPMENT_COUNT)
        ]

    def equipment_rarity_values(self, slot: int) -> list[int]:
        base = self._unit_base(slot) + EQUIPMENT_OFFSET
        return [
            self.state[
                base + index * EQUIPMENT_SIZE + EQUIPMENT_RARITY_OFFSET
            ]
            for index in range(EQUIPMENT_COUNT)
        ]

    def equipment_pop_capacities(self, slot: int) -> list[int]:
        base = self._unit_base(slot) + EQUIPMENT_OFFSET
        return [
            self.state[
                base
                + index * EQUIPMENT_SIZE
                + EQUIPMENT_RESIDENT_CAPACITY_OFFSET
            ]
            for index in range(EQUIPMENT_COUNT)
        ]

    def item_storage_values(self) -> list[tuple[int, int, int, int]]:
        return [
            self._item_values(item_base)
            for item_base in self._item_storage_bases()
        ]

    def item_storage_rarity_values(self) -> list[int]:
        return [
            self.state[item_base + EQUIPMENT_RARITY_OFFSET]
            for item_base in self._item_storage_bases()
        ]

    def item_storage_pop_capacities(self) -> list[int]:
        return [
            self.state[item_base + EQUIPMENT_RESIDENT_CAPACITY_OFFSET]
            for item_base in self._item_storage_bases()
        ]

    def innocence_warehouse_slots(self) -> list[int]:
        return [
            slot
            for slot in range(INNOCENCE_WAREHOUSE_COUNT)
            if self.innocence_warehouse_values(slot)[0] != 0
        ]

    def innocence_warehouse_values(self, slot: int) -> tuple[int, int, int, bool]:
        base = self._innocence_warehouse_base(slot)
        return (
            struct.unpack_from("<H", self.state, base)[0],
            struct.unpack_from(
                "<I", self.state, base + INNOCENCE_WAREHOUSE_VALUE_OFFSET
            )[0],
            struct.unpack_from(
                "<I", self.state, base + INNOCENCE_WAREHOUSE_GROWTH_OFFSET
            )[0],
            bool(self.state[base + INNOCENCE_WAREHOUSE_SUBDUED_OFFSET]),
        )

    def set_innocence_warehouse_values(
        self, slot: int, value: int, growth: int
    ) -> None:
        base = self._innocence_warehouse_base(slot)
        if self.innocence_warehouse_values(slot)[0] == 0:
            raise ValueError(f"innocence warehouse slot {slot + 1} is empty")
        self._validate_range(value, 0, 0xFFFFFFFF, "Innocence value")
        self._validate_range(growth, 0, 0xFFFFFFFF, "Resident growth")
        struct.pack_into(
            "<I", self.state, base + INNOCENCE_WAREHOUSE_VALUE_OFFSET, value
        )
        struct.pack_into(
            "<I", self.state, base + INNOCENCE_WAREHOUSE_GROWTH_OFFSET, growth
        )

    def subdue_all_innocence_warehouse(self) -> int:
        subdued_count = 0
        for slot in self.innocence_warehouse_slots():
            record_id, value, _, _ = self.innocence_warehouse_values(slot)
            if _is_unique_innocent(record_id, value):
                continue
            base = self._innocence_warehouse_base(slot)
            flag = base + INNOCENCE_WAREHOUSE_SUBDUED_OFFSET
            if not self.state[flag]:
                self.state[flag] = 1
                subdued_count += 1
        return subdued_count

    def move_all_residents_to_innocence_warehouse(
        self,
    ) -> tuple[int, int, int, int]:
        sources: list[tuple[int, bytes]] = []
        protected_count = 0
        maxed_equipped_count = 0
        equipped_item_bases = [
            self._item_base(slot, item_index)
            for slot in self.unit_slots()
            for item_index, item in enumerate(self.equipment_values(slot))
            if item[0] != 0
        ]
        item_bases = [(item_base, True) for item_base in equipped_item_bases]
        item_bases.extend(
            (item_base, False) for item_base in self._item_storage_bases()
        )

        for item_base, is_equipped in item_bases:
            for index in range(self._resident_capacity_at(item_base)):
                resident = (
                    item_base
                    + ITEM_RESIDENT_OFFSET
                    + index * ITEM_RESIDENT_SIZE
                )
                resident_id = struct.unpack_from(
                    "<H", self.state, resident + ITEM_RESIDENT_ID_OFFSET
                )[0]
                if resident_id == 0:
                    continue
                resident_value = struct.unpack_from(
                    "<I", self.state, resident + ITEM_RESIDENT_LEVEL_OFFSET
                )[0]
                if resident_value == 1:
                    protected_count += 1
                    continue
                level_cap = _innocent_level_cap(resident_id)
                if is_equipped and level_cap is not None and resident_value >= level_cap:
                    maxed_equipped_count += 1
                    continue
                sources.append(
                    (
                        resident,
                        bytes(self.state[resident : resident + ITEM_RESIDENT_SIZE]),
                    )
                )

        if not sources:
            return 0, 0, protected_count, maxed_equipped_count

        active_slots = self.innocence_warehouse_slots()
        remaining_capacity = max(
            0, INNOCENCE_WAREHOUSE_TRANSFER_CAPACITY - len(active_slots)
        )
        free_slots = [
            slot
            for slot in range(INNOCENCE_WAREHOUSE_COUNT - 1)
            if self.innocence_warehouse_values(slot)[0] == 0
        ][:remaining_capacity]
        moved_count = min(len(sources), len(free_slots))
        for (source, record), slot in zip(sources[:moved_count], free_slots):
            destination = self._innocence_warehouse_base(slot)
            self.state[
                destination : destination + INNOCENCE_WAREHOUSE_ENTRY_SIZE
            ] = record
            self.state[source : source + ITEM_RESIDENT_SIZE] = bytes(
                ITEM_RESIDENT_SIZE
            )
        return (
            moved_count,
            len(sources) - moved_count,
            protected_count,
            maxed_equipped_count,
        )

    def set_equipment(
        self,
        slot: int,
        values: list[tuple[int, int, int, int]],
        rarities: list[int] | None = None,
        pop_capacities: list[int] | None = None,
    ) -> None:
        if len(values) != EQUIPMENT_COUNT:
            raise ValueError(f"exactly {EQUIPMENT_COUNT} equipment entries are required")
        if rarities is not None and len(rarities) != EQUIPMENT_COUNT:
            raise ValueError(f"exactly {EQUIPMENT_COUNT} equipment rarities are required")
        if pop_capacities is not None and len(pop_capacities) != EQUIPMENT_COUNT:
            raise ValueError(f"exactly {EQUIPMENT_COUNT} POP capacities are required")
        base = self._unit_base(slot) + EQUIPMENT_OFFSET
        current_values = self.equipment_values(slot)
        current_rarities = (
            self.equipment_rarity_values(slot) if rarities is not None else None
        )
        current_pop_capacities = (
            self.equipment_pop_capacities(slot)
            if pop_capacities is not None
            else None
        )
        for current, proposed in zip(current_values, values):
            item_id, item_level, item_type, rank = proposed
            if item_id != current[0]:
                self._validate_range(item_id, 0, 0xFFFF, "Item ID")
            if item_level != current[1]:
                self._validate_range(
                    item_level, 0, MAX_EQUIPMENT_LEVEL, "Item level"
                )
            if item_type != current[2]:
                self._validate_range(item_type, 0, 0xFF, "Item type")
            if rank != current[3]:
                self._validate_range(rank, 0, MAX_EQUIPMENT_RANK, "Item rank")
        if rarities is not None and current_rarities is not None:
            for current, proposed in zip(current_rarities, rarities):
                if proposed != current:
                    self._validate_range(
                        proposed, 0, MAX_EQUIPMENT_RARITY, "Item rarity"
                    )
        if pop_capacities is not None and current_pop_capacities is not None:
            for current, proposed in zip(current_pop_capacities, pop_capacities):
                if proposed != current:
                    self._validate_range(
                        proposed,
                        0,
                        MAX_EQUIPMENT_POP_CAPACITY,
                        "Item POP capacity",
                    )

        for index, (item_id, item_level, item_type, rank) in enumerate(values):
            item = base + index * EQUIPMENT_SIZE
            struct.pack_into("<H", self.state, item + EQUIPMENT_ID_OFFSET, item_id)
            struct.pack_into(
                "<H", self.state, item + EQUIPMENT_LEVEL_COPY_OFFSET, item_level
            )
            struct.pack_into("<H", self.state, item + EQUIPMENT_LEVEL_OFFSET, item_level)
            self.state[item + EQUIPMENT_TYPE_OFFSET] = item_type
            self.state[item + EQUIPMENT_RANK_OFFSET] = rank
            if rarities is not None:
                self.state[item + EQUIPMENT_RARITY_OFFSET] = rarities[index]
            if pop_capacities is not None:
                self.state[item + EQUIPMENT_RESIDENT_CAPACITY_OFFSET] = (
                    pop_capacities[index]
                )

    def assign_equipment_item(
        self,
        slot: int,
        item_index: int,
        item_id: int,
        item_type: int,
        catalog_rank: int | None,
        *,
        replace_item: bool,
    ) -> None:
        self._validate_range(item_index, 0, EQUIPMENT_COUNT - 1, "Equipment slot")
        self._validate_range(item_id, 1, 0xFFFF, "Item ID")
        self._validate_range(item_type, 1, 0xFF, "Item type")

        values = self.equipment_values(slot)
        _, current_level, _, current_rank = values[item_index]
        rank = current_rank if catalog_rank is None else catalog_rank
        if catalog_rank is not None:
            self._validate_range(catalog_rank, 0, MAX_EQUIPMENT_RANK, "Item rank")
        values[item_index] = (
            item_id,
            0 if replace_item else current_level,
            item_type,
            rank,
        )
        self.set_equipment(slot, values)

        if replace_item:
            self.set_residents(
                slot,
                item_index,
                [(0, 0, 0, False)] * ITEM_RESIDENT_COUNT,
            )

    def set_item_storage_item(
        self,
        item_index: int,
        item_id: int,
        item_level: int,
        item_type: int,
        rank: int,
        rarity: int,
        pop_capacity: int,
    ) -> None:
        item_base = self._item_storage_base(item_index)
        current = self._item_values(item_base)
        current_rarity = self.state[item_base + EQUIPMENT_RARITY_OFFSET]
        current_pop_capacity = self.state[
            item_base + EQUIPMENT_RESIDENT_CAPACITY_OFFSET
        ]

        if item_id != current[0]:
            self._validate_range(item_id, 1, 0xFFFF, "Item ID")
        if item_level != current[1]:
            self._validate_range(
                item_level, 0, MAX_EQUIPMENT_LEVEL, "Item level"
            )
        if item_type != current[2]:
            self._validate_range(item_type, 0, 0xFF, "Item type")
        if rank != current[3]:
            self._validate_range(rank, 0, MAX_EQUIPMENT_RANK, "Item rank")
        if rarity != current_rarity:
            self._validate_range(
                rarity, 0, MAX_EQUIPMENT_RARITY, "Item rarity"
            )
        if pop_capacity != current_pop_capacity:
            self._validate_range(
                pop_capacity,
                0,
                MAX_EQUIPMENT_POP_CAPACITY,
                "Item POP capacity",
            )

        struct.pack_into("<H", self.state, item_base + EQUIPMENT_ID_OFFSET, item_id)
        self._set_item_level(item_base, item_level)
        self.state[item_base + EQUIPMENT_TYPE_OFFSET] = item_type
        self.state[item_base + EQUIPMENT_RANK_OFFSET] = rank
        self.state[item_base + EQUIPMENT_RARITY_OFFSET] = rarity
        self.state[item_base + EQUIPMENT_RESIDENT_CAPACITY_OFFSET] = pop_capacity

    def duplicate_item_storage_item(self, item_index: int) -> int:
        bases = self._item_storage_bases()
        if not 0 <= item_index < len(bases):
            raise ValueError("select an item from the item bag to duplicate")
        if len(bases) >= ITEM_STORAGE_MAX_COUNT:
            raise ValueError("the item bag is full")

        source_base = bases[item_index]
        destination_base = ITEM_STORAGE_OFFSET + len(bases) * EQUIPMENT_SIZE
        copied_item = bytes(
            self.state[source_base : source_base + EQUIPMENT_SIZE]
        )
        self.state[destination_base : destination_base + EQUIPMENT_SIZE] = (
            copied_item
        )
        return len(bases)

    def duplicate_item_storage_item_to_fill(self, item_index: int) -> int:
        bases = self._item_storage_bases()
        if not 0 <= item_index < len(bases):
            raise ValueError("select an item from the item bag to duplicate")
        empty_count = ITEM_STORAGE_MAX_COUNT - len(bases)
        if empty_count == 0:
            raise ValueError("the item bag is full")

        source_base = bases[item_index]
        copied_item = bytes(
            self.state[source_base : source_base + EQUIPMENT_SIZE]
        )
        destination_base = ITEM_STORAGE_OFFSET + len(bases) * EQUIPMENT_SIZE
        destination_end = destination_base + empty_count * EQUIPMENT_SIZE
        self.state[destination_base:destination_end] = copied_item * empty_count
        return empty_count

    def set_all_equipment_levels(self, level: int) -> int:
        self._validate_range(level, 0, MAX_EQUIPMENT_LEVEL, "Item level")
        item_bases: list[int] = []
        for slot in self.unit_slots():
            for item_index, item in enumerate(self.equipment_values(slot)):
                if item[0] != 0:
                    item_bases.append(self._item_base(slot, item_index))

        updates: list[int] = []
        for item_base in item_bases:
            visible_level = struct.unpack_from(
                "<H", self.state, item_base + EQUIPMENT_LEVEL_OFFSET
            )[0]
            copied_level = struct.unpack_from(
                "<H", self.state, item_base + EQUIPMENT_LEVEL_COPY_OFFSET
            )[0]
            if visible_level != level or copied_level != level:
                updates.append(item_base)

        for item_base in updates:
            self._set_item_level(item_base, level)
        return len(updates)

    def set_all_equipment_rarities(self, rarity: int) -> int:
        self._validate_range(rarity, 0, MAX_EQUIPMENT_RARITY, "Item rarity")
        rarity_offsets: list[int] = []
        for slot in self.unit_slots():
            base = self._unit_base(slot) + EQUIPMENT_OFFSET
            for item_index, item in enumerate(self.equipment_values(slot)):
                if item[0] == 0:
                    continue
                rarity_offset = (
                    base + item_index * EQUIPMENT_SIZE + EQUIPMENT_RARITY_OFFSET
                )
                if self.state[rarity_offset] != rarity:
                    rarity_offsets.append(rarity_offset)

        for rarity_offset in rarity_offsets:
            self.state[rarity_offset] = rarity
        return len(rarity_offsets)

    def set_all_equipment_pop_capacities(self, pop_capacity: int) -> int:
        self._validate_range(
            pop_capacity,
            0,
            MAX_EQUIPMENT_POP_CAPACITY,
            "Item POP capacity",
        )
        capacity_offsets: list[int] = []
        for slot in self.unit_slots():
            base = self._unit_base(slot) + EQUIPMENT_OFFSET
            for item_index, item in enumerate(self.equipment_values(slot)):
                if item[0] == 0:
                    continue
                capacity_offset = (
                    base
                    + item_index * EQUIPMENT_SIZE
                    + EQUIPMENT_RESIDENT_CAPACITY_OFFSET
                )
                if self.state[capacity_offset] != pop_capacity:
                    capacity_offsets.append(capacity_offset)

        for capacity_offset in capacity_offsets:
            self.state[capacity_offset] = pop_capacity
        return len(capacity_offsets)

    def resident_values(
        self, slot: int, item_index: int
    ) -> list[tuple[int, int, int, bool]]:
        return self._resident_values_at(self._item_base(slot, item_index))

    def equipment_resident_capacity(self, slot: int, item_index: int) -> int:
        item_base = self._item_base(slot, item_index)
        if self._item_values(item_base)[0] == 0:
            return 0
        return self._resident_capacity_at(item_base)

    def item_storage_resident_values(
        self, item_index: int
    ) -> list[tuple[int, int, int, bool]]:
        return self._resident_values_at(self._item_storage_base(item_index))

    def item_storage_resident_capacity(self, item_index: int) -> int:
        return self._resident_capacity_at(
            self._item_storage_base(item_index)
        )

    def set_item_storage_residents(
        self,
        item_index: int,
        values: list[tuple[int, int, int, bool]],
    ) -> None:
        self._set_residents_at(self._item_storage_base(item_index), values)

    def _resident_values_at(self, item_base: int) -> list[tuple[int, int, int, bool]]:
        values = []
        for index in range(ITEM_RESIDENT_COUNT):
            resident = item_base + ITEM_RESIDENT_OFFSET + index * ITEM_RESIDENT_SIZE
            values.append(
                (
                    struct.unpack_from(
                        "<H", self.state, resident + ITEM_RESIDENT_ID_OFFSET
                    )[0],
                    struct.unpack_from(
                        "<I", self.state, resident + ITEM_RESIDENT_LEVEL_OFFSET
                    )[0],
                    struct.unpack_from(
                        "<I", self.state, resident + ITEM_RESIDENT_GROWTH_OFFSET
                    )[0],
                    bool(self.state[resident + ITEM_RESIDENT_SUBDUED_OFFSET]),
                )
            )
        return values

    def _resident_capacity_at(self, item_base: int) -> int:
        capacity = self.state[item_base + EQUIPMENT_RESIDENT_CAPACITY_OFFSET]
        if capacity > ITEM_RESIDENT_COUNT:
            raise ValueError(
                f"item resident capacity {capacity} exceeds the "
                f"{ITEM_RESIDENT_COUNT}-slot save record"
            )
        return capacity

    def set_residents(
        self,
        slot: int,
        item_index: int,
        values: list[tuple[int, int, int, bool]],
    ) -> None:
        self._set_residents_at(self._item_base(slot, item_index), values)

    def add_stat_innocent_to_equipment(
        self, slot: int, item_index: int, innocent_id: int
    ) -> int:
        self._validate_range(innocent_id, 0, 0xFFFF, "Stat Innocent ID")
        if innocent_id not in STAT_INNOCENT_IDS:
            raise ValueError("select a supported stat Innocent")

        item_base = self._item_base(slot, item_index)
        if self._item_values(item_base)[0] == 0:
            raise ValueError(f"equipped item slot {item_index + 1} is empty")

        residents = self._resident_values_at(item_base)
        capacity = self._resident_capacity_at(item_base)
        resident_index = next(
            (
                index
                for index, resident in enumerate(residents[:capacity])
                if resident[0] == 0
            ),
            None,
        )
        if resident_index is None:
            raise ValueError(
                f"equipped item slot {item_index + 1} has no empty resident "
                f"slots (Pop capacity {capacity})"
            )

        residents[resident_index] = (
            innocent_id,
            MAX_STAT_INNOCENT_LEVEL,
            0,
            True,
        )
        self._set_residents_at(item_base, residents)
        return resident_index

    def add_stat_innocents_to_equipped_items(
        self,
        slot: int,
        innocent_ids: tuple[int, ...] | None = None,
        *,
        randomize: bool = False,
    ) -> tuple[int, int, int]:
        if randomize and innocent_ids is not None:
            raise ValueError("choose specific Innocents or random fill, not both")
        selected_ids = BATCH_INNOCENT_IDS if innocent_ids is None else tuple(innocent_ids)
        if not selected_ids:
            raise ValueError("select at least one stat-boosting Innocent")
        for innocent_id in selected_ids:
            self._validate_range(innocent_id, 0, 0xFFFF, "Stat Innocent ID")
            if innocent_id not in BATCH_INNOCENT_IDS:
                raise ValueError("select supported stat-boosting Innocents")
        selected_ids = tuple(dict.fromkeys(selected_ids))

        added_count = 0
        updated_items = 0
        incomplete_items = 0

        for item_index, item in enumerate(self.equipment_values(slot)):
            if item[0] == 0:
                continue

            item_base = self._item_base(slot, item_index)
            residents = self._resident_values_at(item_base)
            capacity = self._resident_capacity_at(item_base)
            empty_slots = [
                index
                for index, resident in enumerate(residents[:capacity])
                if resident[0] == 0
            ]
            if randomize:
                for resident_index in empty_slots:
                    innocent_id = random.choice(BATCH_INNOCENT_IDS)
                    residents[resident_index] = (
                        innocent_id,
                        MAX_STAT_INNOCENT_LEVEL,
                        0,
                        True,
                    )
                count_to_add = len(empty_slots)
            else:
                for index, resident_index in enumerate(empty_slots):
                    innocent_id = selected_ids[index % len(selected_ids)]
                    residents[resident_index] = (
                        innocent_id,
                        MAX_STAT_INNOCENT_LEVEL,
                        0,
                        True,
                    )
                count_to_add = len(empty_slots)
                present_ids = {
                    resident_id
                    for resident_id, _, _, _ in residents[:capacity]
                }
                if not set(selected_ids).issubset(present_ids):
                    incomplete_items += 1

            if count_to_add:
                self._set_residents_at(item_base, residents)
                added_count += count_to_add
                updated_items += 1

        return added_count, updated_items, incomplete_items

    def _set_residents_at(
        self, item_base: int, values: list[tuple[int, int, int, bool]]
    ) -> None:
        if len(values) != ITEM_RESIDENT_COUNT:
            raise ValueError(
                f"exactly {ITEM_RESIDENT_COUNT} resident entries are required"
            )
        for resident_id, level, growth, subdued in values:
            self._validate_range(resident_id, 0, 0xFFFF, "Resident ID")
            self._validate_range(level, 0, 0xFFFFFFFF, "Resident level")
            self._validate_range(growth, 0, 0xFFFFFFFF, "Resident growth")
            if not isinstance(subdued, bool):
                raise ValueError("Resident subdued state must be true or false")

        for index, (resident_id, level, growth, subdued) in enumerate(values):
            resident = item_base + ITEM_RESIDENT_OFFSET + index * ITEM_RESIDENT_SIZE
            struct.pack_into(
                "<H", self.state, resident + ITEM_RESIDENT_ID_OFFSET, resident_id
            )
            struct.pack_into(
                "<I", self.state, resident + ITEM_RESIDENT_LEVEL_OFFSET, level
            )
            struct.pack_into(
                "<I", self.state, resident + ITEM_RESIDENT_GROWTH_OFFSET, growth
            )
            self.state[resident + ITEM_RESIDENT_SUBDUED_OFFSET] = int(subdued)

    def subdue_all_equipped_residents(self) -> int:
        item_bases: list[int] = []
        for slot in self.unit_slots():
            for item_index, item in enumerate(self.equipment_values(slot)):
                if item[0] != 0:
                    item_bases.append(self._item_base(slot, item_index))
        subdued_count = 0
        for item_base in item_bases:
            residents = self._resident_values_at(item_base)
            capacity = self._resident_capacity_at(item_base)
            pending = sum(
                1
                for resident_id, _, _, subdued in residents[:capacity]
                if resident_id != 0 and not subdued
            )
            if pending == 0:
                continue
            self._set_residents_at(
                item_base,
                [
                    (
                        resident_id,
                        level,
                        growth,
                        subdued or (index < capacity and resident_id != 0),
                    )
                    for index, (resident_id, level, growth, subdued) in enumerate(
                        residents
                    )
                ],
            )
            subdued_count += pending
        return subdued_count

    def _item_values(self, item_base: int) -> tuple[int, int, int, int]:
        return (
            struct.unpack_from("<H", self.state, item_base + EQUIPMENT_ID_OFFSET)[0],
            struct.unpack_from("<H", self.state, item_base + EQUIPMENT_LEVEL_OFFSET)[0],
            self.state[item_base + EQUIPMENT_TYPE_OFFSET],
            self.state[item_base + EQUIPMENT_RANK_OFFSET],
        )

    def _set_item_level(self, item_base: int, level: int) -> None:
        struct.pack_into(
            "<H", self.state, item_base + EQUIPMENT_LEVEL_COPY_OFFSET, level
        )
        struct.pack_into(
            "<H", self.state, item_base + EQUIPMENT_LEVEL_OFFSET, level
        )

    def _innocence_warehouse_base(self, slot: int) -> int:
        self._validate_range(
            slot, 0, INNOCENCE_WAREHOUSE_COUNT - 1, "Innocence warehouse slot"
        )
        return INNOCENCE_WAREHOUSE_OFFSET + slot * INNOCENCE_WAREHOUSE_ENTRY_SIZE

    def _item_storage_bases(self) -> list[int]:
        bases: list[int] = []
        for index in range(ITEM_STORAGE_MAX_COUNT):
            item_base = ITEM_STORAGE_OFFSET + index * EQUIPMENT_SIZE
            if self._item_values(item_base)[0] == 0:
                return bases
            bases.append(item_base)
        return bases

    def _item_storage_base(self, item_index: int) -> int:
        bases = self._item_storage_bases()
        if not 0 <= item_index < len(bases):
            raise ValueError(f"item bag slot {item_index + 1} is out of range")
        return bases[item_index]

    def _item_base(self, slot: int, item_index: int) -> int:
        self._validate_range(item_index, 0, EQUIPMENT_COUNT - 1, "Equipment slot")
        return (
            self._unit_base(slot)
            + EQUIPMENT_OFFSET
            + item_index * EQUIPMENT_SIZE
        )

    def to_bytes(self) -> bytes:
        body = struct.pack("<Q", BODY_MAGIC) + _xor_body(_compress_ykcmp(bytes(self.state)))
        header = bytearray(self.header)
        struct.pack_into("<I", header, 0x38, len(body))
        return _encode_header(bytes(header)) + body

    def write_new_file(self, path: str | os.PathLike[str]) -> Path:
        output_path = Path(path)
        if os.path.normcase(os.path.abspath(output_path)) == os.path.normcase(
            os.path.abspath(self.path)
        ):
            raise ValueError("choose a new output file; the source save is never overwritten")

        data = self.to_bytes()
        descriptor = os.open(
            output_path,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL,
            0o600,
        )
        try:
            with os.fdopen(descriptor, "wb") as output:
                output.write(data)
                output.flush()
                os.fsync(output.fileno())
        except Exception:
            try:
                output_path.unlink()
            except OSError:
                pass
            raise
        return output_path

    def suggested_output_name(self) -> str:
        match = re.fullmatch(r"Save_(\d{3})", self.path.stem, flags=re.IGNORECASE)
        next_slot = int(match.group(1)) + 1 if match else 1
        for slot in range(next_slot, 1000):
            candidate = f"Save_{slot:03}.sav"
            candidate_path = self.path.with_name(candidate)
            if (
                candidate_path.exists()
                or os.path.normcase(os.path.abspath(candidate_path))
                == os.path.normcase(os.path.abspath(self.path))
            ):
                continue
            return candidate
        return f"{self.path.stem}_edited.sav"

    def _unit_base(self, slot: int) -> int:
        if slot not in self.unit_slots():
            raise ValueError(f"unit slot {slot} is not in the army or reserve")
        base = ROSTER_OFFSET + slot * UNIT_SIZE
        if struct.unpack_from("<I", self.state, base + UNIT_USED_OFFSET)[0] == 0:
            raise ValueError(f"unit slot {slot} is empty")
        return base

    @staticmethod
    def _validate_range(value: int, minimum: int, maximum: int, label: str) -> None:
        if not isinstance(value, int) or not minimum <= value <= maximum:
            raise ValueError(f"{label} must be an integer from {minimum} to {maximum}")


def _weapon_experience(level: int) -> int:
    return 300 * (level * (level + 1) // 2 + 4 * level)
