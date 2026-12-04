from __future__ import annotations

import re
import struct
from dataclasses import dataclass


ITEM_DAT_HEADER_SIZE = 4
ITEM_DAT_RECORD_SIZE = 1120
ITEM_ID_OFFSET = 72
ITEM_NAME_EN_OFFSET = 153
ITEM_NAME_SIZE = 64
ITEM_RANK_OFFSET = 1094
ITEM_EQUIPMENT_TYPE_OFFSET = 1113
ITEM_CATALOG_TEXT_RANK_OFFSET = 10000
EQUIPMENT_TYPE_NAMES = {
    1: "Fist",
    2: "Sword",
    3: "Spear",
    4: "Bow",
    5: "Gun",
    6: "Axe",
    7: "Staff",
    8: "Monster weapon",
    9: "Armor",
    10: "Accessory",
    11: "Emblem",
}
TEXT_CATEGORY_EQUIPMENT_TYPES = {
    "Fists": 1,
    "Swords": 2,
    "Spears": 3,
    "Bows": 4,
    "Guns": 5,
    "Axes": 6,
    "Staves": 7,
    "Monster Weapons (ATK)": 8,
    "Monster Weapons (INT)": 8,
    "Armors": 9,
    "Belts": 10,
    "Shoes": 10,
    "Orbs": 10,
    "Glasses": 10,
    "Muscles": 10,
    "Emblems": 11,
}
TEXT_CATEGORY_RANK_BASES = {
    "Fists": 100,
    "Swords": 200,
    "Spears": 300,
    "Bows": 400,
    "Guns": 500,
    "Axes": 600,
    "Staves": 700,
    "Monster Weapons (ATK)": 900,
    "Monster Weapons (INT)": 1000,
    "Armors": 1200,
    "Belts": 1300,
    "Shoes": 1400,
    "Orbs": 1500,
    "Glasses": 1600,
    "Muscles": 1700,
    "Emblems": 1800,
}
TEXT_CATEGORY_RANK_LIMITS = {
    "Fists": 40,
    "Swords": 40,
    "Spears": 40,
    "Bows": 40,
    "Guns": 40,
    "Axes": 40,
    "Staves": 40,
    "Monster Weapons (ATK)": 40,
    "Monster Weapons (INT)": 40,
    "Armors": 40,
    "Belts": 10,
    "Shoes": 11,
    "Orbs": 10,
    "Glasses": 10,
    "Muscles": 10,
    "Emblems": 11,
}


@dataclass(frozen=True)
class ItemCatalogEntry:
    item_id: int
    name: str
    equipment_type: int | None
    rank: int | None


def parse_item_catalog(data: bytes) -> tuple[ItemCatalogEntry, ...]:
    if len(data) < ITEM_DAT_HEADER_SIZE:
        raise ValueError("item.dat is too short to contain its record count")

    record_count = struct.unpack_from("<I", data)[0]
    expected_size = ITEM_DAT_HEADER_SIZE + record_count * ITEM_DAT_RECORD_SIZE
    if expected_size != len(data):
        raise ValueError(
            f"item.dat size mismatch: expected {expected_size} bytes, "
            f"found {len(data)}"
        )

    entries = []
    seen_ids = set()
    for index in range(record_count):
        record = ITEM_DAT_HEADER_SIZE + index * ITEM_DAT_RECORD_SIZE
        item_id = struct.unpack_from("<I", data, record + ITEM_ID_OFFSET)[0]
        equipment_type = data[record + ITEM_EQUIPMENT_TYPE_OFFSET]
        if not 0 < item_id <= 0xFFFF or equipment_type not in EQUIPMENT_TYPE_NAMES:
            continue

        name_bytes = data[
            record + ITEM_NAME_EN_OFFSET :
            record + ITEM_NAME_EN_OFFSET + ITEM_NAME_SIZE
        ]
        name = name_bytes.split(b"\0", 1)[0].decode("utf-8").strip()
        if not name:
            continue
        if item_id in seen_ids:
            raise ValueError(f"item.dat contains duplicate equipment ID {item_id}")
        seen_ids.add(item_id)
        entries.append(
            ItemCatalogEntry(
                item_id=item_id,
                name=name,
                equipment_type=equipment_type,
                rank=data[record + ITEM_RANK_OFFSET],
            )
        )

    if not entries:
        raise ValueError("item.dat contains no supported equipment entries")
    return tuple(entries)


def parse_text_item_catalog(data: str) -> tuple[ItemCatalogEntry, ...]:
    entries = []
    seen_ids = set()
    section = ""
    catalog_started = False

    for line_number, raw_line in enumerate(data.splitlines(), start=1):
        line = raw_line.strip()
        if line == "Item IDs:":
            catalog_started = True
            section = ""
            continue
        if line == "Item Picture:":
            break
        if not catalog_started or not line:
            continue
        if "Carnage Dimension" in line:
            section = ""
            continue
        if "Regular" in line and set(line.replace("Regular", "").strip()) <= {"-"}:
            section = ""
            continue

        match = re.fullmatch(r"(\d+):(.*)", line)
        if match is None:
            section = line
            continue

        item_id = int(match.group(1))
        item_name = re.sub(
            r"\s+fearlessrevolution$",
            "",
            match.group(2).strip(),
            flags=re.IGNORECASE,
        )
        is_carnage = section.startswith("Carnage ")
        category = section[len("Carnage ") :] if is_carnage else section
        fun_weapon = re.fullmatch(r"Fun Weapons \(([^)]+)\)", category)
        type_category = (
            fun_weapon.group(1)
            if fun_weapon is not None
            else category
        )
        if type_category.startswith("Monster Weapons"):
            type_category = category
        if not 0 < item_id <= 0xFFFF:
            continue
        if item_id in seen_ids:
            raise ValueError(
                f"item catalog contains duplicate item ID {item_id} "
                f"on line {line_number}"
            )
        seen_ids.add(item_id)

        equipment_type = TEXT_CATEGORY_EQUIPMENT_TYPES.get(type_category)
        rank_base = TEXT_CATEGORY_RANK_BASES.get(type_category)
        rank_limit = TEXT_CATEGORY_RANK_LIMITS.get(type_category)
        base_item_id = (
            item_id - ITEM_CATALOG_TEXT_RANK_OFFSET
            if is_carnage
            else item_id
        )
        rank = None
        if (
            equipment_type is not None
            and rank_base is not None
            and rank_limit is not None
        ):
            normal_rank = base_item_id - rank_base
            if 1 <= normal_rank <= rank_limit:
                rank = normal_rank + (100 if is_carnage else 0)
        entries.append(
            ItemCatalogEntry(
                item_id=item_id,
                name=item_name,
                equipment_type=equipment_type,
                rank=rank,
            )
        )

    if not catalog_started:
        raise ValueError("item catalog is missing the 'Item IDs:' section")
    if not entries:
        raise ValueError("item catalog contains no supported equipment entries")
    return tuple(entries)
