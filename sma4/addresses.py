"""Memory addresses used by the SMA4 client to talk to the game.

SMA4's integration needs **no ROM code injection**: the client reads and
writes the vanilla game's own IWRAM structures through the emulator. The
vanilla game already tracks everything the randomizer needs on its world
maps (stage-clear status per map node, a game-completion flag, and Mario's
item inventory), so the client watches those structures instead of hooking
the game engine.

All in-RAM addresses below are on the IWRAM bus (0x03xxxxxx) and come from
the Data Crystal RAM map for Super Mario Advance 4 (USA):
https://datacrystal.tcrf.net/wiki/Super_Mario_Advance_4:_Super_Mario_Bros._3/RAM_map

Entries whose exact meaning Data Crystal does not fully document are marked
"needs emulator verification" - the client code is correct against this
table, so confirming a value is a data-only change here.
"""
from typing import Dict, Optional, Tuple

# BizHawk memory domain names for the GBA (mGBA core).
ROM_DOMAIN = "ROM"
IWRAM_DOMAIN = "IWRAM"

# Offset of the 4-character game code in the ROM header (0xAC): AX4E USA,
# AX4P PAL, AX4J Japan. Read once by validate_rom to recognize the game.
GAME_CODE_OFFSET = 0xAC
SUPPORTED_GAME_CODES = ("AX4E", "AX4P", "AX4J")

# ---------------------------------------------------------------------------
# World map state (read every tick)
# ---------------------------------------------------------------------------

# Current world on the map, 0-based: 0x00 = World 1 ... 0x07 = World 8
# (0x08 = "World 9", the past/e-Reader area). Source: Data Crystal.
CURRENT_WORLD_ADDRESS = 0x03002A69

# Every world map's object slots, concatenated: 8 worlds x 14 one-byte slots.
# Slot values encode what sits on each map node ("HELP!" panel, stage, Toad
# House, airship, "OK"/CLEAR! bubble, ...). A stage's node carries its
# cleared state, which is how the client detects completed checks.
# Source: Data Crystal (slots #1-#14 per world, 03002BBE..03002C45).
MAP_OBJECT_SLOTS_ADDRESS = 0x03002BBE
SLOTS_PER_WORLD = 14
WORLD_COUNT = 8
MAP_OBJECT_SLOTS_SIZE = SLOTS_PER_WORLD * WORLD_COUNT

# Map object slot values documented by Data Crystal (partial list):
#   0x00 empty, 0x01 "HELP!" panel, 0x09 N-Spade, 0x0A White Toad House,
#   0x0B Treasure Ship, 0x0C-0x10 vehicles, 0x11 "OK" bubble (displays
#   "CLEAR!" variants).
# The value a stage node takes once cleared is not explicitly documented;
# 0x02 is the working hypothesis (the "CLEAR!" display is associated with
# value 0x02 elsewhere on the map). NEEDS EMULATOR VERIFICATION: clear one
# stage in BizHawk, dump the world's 14 slots, and adjust if needed.
SLOT_CLEARED = 0x02

# Non-zero once the game's own completion flag is set. Data Crystal
# documents 0x01 = game beaten. Used as the goal signal.
GAME_COMPLETION_FLAG_ADDRESS = 0x03002C85

# ---------------------------------------------------------------------------
# Mario's inventory (written by the client to grant items)
# ---------------------------------------------------------------------------

# Mario's map inventory, 36 one-byte slots (item code per slot, 0x00 =
# empty). Source: Data Crystal ("Mario Inventory Slot #1..#36"). Luigi has a
# parallel block 0x2B higher; the client grants to Mario only.
MARIO_INVENTORY_ADDRESS = 0x03002C2E
MARIO_INVENTORY_SIZE = 36

# Item codes the game uses for inventory entries, taken from Data Crystal's
# Toad House chest / item tables (the inventory almost certainly shares the
# same code space). NEEDS EMULATOR VERIFICATION for the inventory itself.
INGAME_ITEM_CODES: Dict[str, int] = {
    "Fire Flower": 0x02,
    "Super Leaf": 0x03,
    "Frog Suit": 0x04,
    "Tanooki Suit": 0x05,
    "Hammer Suit": 0x06,
    "Jugem's Cloud": 0x07,
    "P-Wing": 0x08,
    "Starman": 0x09,
    "Anchor": 0x0A,
    "Hammer": 0x0B,
    "Magic Whistle": 0x0C,
    "Music Box": 0x0D,
}

# Mario's coin counter is not yet identified in the RAM map (Luigi's is at
# 0x03002C83). While None, "10 Coins" grants are logged and skipped.
MARIO_COIN_COUNT_ADDRESS: Optional[int] = None

# ---------------------------------------------------------------------------
# Stage -> map slot table
# ---------------------------------------------------------------------------

def _stage_map_slots() -> Dict[str, Tuple[int, int]]:
    """Stage name -> (world index 0-7, slot index 0-13) on its world map.

    Data Crystal documents the slot array but not which node each slot holds
    for every world, so this table is built from each world's map layout:
    slot 0 is the king's "HELP!" panel (World 1 slot #1 defaults to 0x01),
    and the stages follow in map order after it. NEEDS EMULATOR VERIFICATION:
    confirm the node order per world in BizHawk and adjust the offsets here -
    the client code reads this table as pure data.
    """
    from .data import GOAL_LOCATION, WORLDS

    table: Dict[str, Tuple[int, int]] = {}
    for world in WORLDS:
        world_index = world.number - 1
        # Slot 0 = king panel; stages occupy the following slots in map order.
        for slot_index, (stage, kind) in enumerate(world.stages, start=1):
            if slot_index >= SLOTS_PER_WORLD:
                break  # World maps with more nodes than slots: not mappable yet.
            # The castle stage's check is the goal check, named "... - Bowser".
            name = GOAL_LOCATION if kind == "castle" else f"{stage} - Clear"
            table[name] = (world_index, slot_index)
    return table


STAGE_MAP_SLOTS: Dict[str, Tuple[int, int]] = _stage_map_slots()
