"""Static Super Mario Advance 4: Super Mario Bros. 3 game data used by the randomizer.

Stage lists follow the world maps of Super Mario Advance 4 (GBA, USA), as documented on
the Super Mario Wiki and StrategyWiki. SMA4 uses the original (pre-PRG1) Super Mario
Bros. 3 world names: Grass Land, Desert Hill, Sea Side, Big Island, The Sky, Iced Land,
and Pipe Maze, and renames the final stage to "Bowser's Castle". Duplicate names within
a world (fortresses, Piranha Plant stages) are disambiguated with "1"/"2"/"3" suffixes
to keep Archipelago location names unique.

The 38 e-Reader card levels are not included in this check table; they are documented as
a roadmap item in the repository README.
"""
from dataclasses import dataclass, field
from typing import Dict, Tuple


@dataclass(frozen=True)
class WorldData:
    """One Mushroom World: its map number, region name, Koopaling boss, the
    Magic Wand item it awards, and its stage list.

    Each stage is a (stage name, kind) pair; kind decides the location naming
    and which entry becomes the goal check.
    """
    number: int
    name: str
    boss: str
    wand: str | None
    stages: Tuple[Tuple[str, str], ...] = field(default=())

    @property
    def airship(self) -> str:
        """Name of this world's airship stage, e.g. "1-Airship"."""
        return f"{self.number}-Airship"


# The eight Mushroom Worlds in map order. Stage kinds: level, fortress, tower,
# special, vehicle, airship, castle. The order here fixes region and location
# id numbering, so never reorder or insert mid-sequence.
WORLDS: Tuple[WorldData, ...] = (
    WorldData(1, "Grass Land", "Larry Koopa", "Grass Wand", (
        ("1-1", "level"), ("1-2", "level"), ("1-3", "level"), ("1-4", "level"),
        ("1-Fortress", "fortress"), ("1-5", "level"), ("1-6", "level"), ("1-Airship", "airship"),
    )),
    WorldData(2, "Desert Hill", "Morton Koopa Jr.", "Desert Wand", (
        ("2-1", "level"), ("2-2", "level"), ("2-Fortress", "fortress"), ("2-3", "level"),
        ("2-Desert", "special"), ("2-4", "level"), ("2-5", "level"),
        ("2-Pyramid", "special"), ("2-Airship", "airship"),
    )),
    WorldData(3, "Sea Side", "Wendy O. Koopa", "Sea Wand", (
        ("3-1", "level"), ("3-2", "level"), ("3-3", "level"), ("3-Fortress 1", "fortress"),
        ("3-4", "level"), ("3-5", "level"), ("3-6", "level"), ("3-7", "level"),
        ("3-Fortress 2", "fortress"), ("3-8", "level"), ("3-9", "level"), ("3-Airship", "airship"),
    )),
    WorldData(4, "Big Island", "Iggy Koopa", "Big Wand", (
        ("4-1", "level"), ("4-2", "level"), ("4-3", "level"), ("4-Fortress 1", "fortress"),
        ("4-4", "level"), ("4-5", "level"), ("4-6", "level"), ("4-Fortress 2", "fortress"),
        ("4-Airship", "airship"),
    )),
    WorldData(5, "The Sky", "Roy Koopa", "Sky Wand", (
        ("5-1", "level"), ("5-2", "level"), ("5-3", "level"), ("5-Fortress 1", "fortress"),
        ("5-Tower", "tower"), ("5-4", "level"), ("5-5", "level"), ("5-6", "level"),
        ("5-7", "level"), ("5-Fortress 2", "fortress"), ("5-8", "level"), ("5-9", "level"),
        ("5-Airship", "airship"),
    )),
    WorldData(6, "Iced Land", "Lemmy Koopa", "Ice Wand", (
        ("6-1", "level"), ("6-2", "level"), ("6-3", "level"), ("6-Fortress 1", "fortress"),
        ("6-4", "level"), ("6-5", "level"), ("6-6", "level"), ("6-7", "level"),
        ("6-Fortress 2", "fortress"), ("6-8", "level"), ("6-9", "level"), ("6-10", "level"),
        ("6-Fortress 3", "fortress"), ("6-Airship", "airship"),
    )),
    WorldData(7, "Pipe Maze", "Ludwig von Koopa", "Pipe Wand", (
        ("7-1", "level"), ("7-2", "level"), ("7-3", "level"), ("7-4", "level"), ("7-5", "level"),
        ("7-Piranha Plant 1", "special"), ("7-Fortress 1", "fortress"), ("7-6", "level"),
        ("7-7", "level"), ("7-8", "level"), ("7-9", "level"), ("7-Fortress 2", "fortress"),
        ("7-Piranha Plant 2", "special"), ("7-Airship", "airship"),
    )),
    WorldData(8, "Bowser's Castle", "Bowser", None, (
        ("8-Big Tanks", "vehicle"), ("8-Battleships", "vehicle"), ("8-Hand Traps", "special"),
        ("8-Airships", "vehicle"), ("8-1", "level"), ("8-2", "level"),
        ("8-Fortress", "fortress"), ("8-Super Tank", "vehicle"),
        ("8-Bowser's Castle", "castle"),
    )),
)

# Quick lookup by region name (e.g. "Grass Land" -> its WorldData).
WORLD_BY_NAME: Dict[str, WorldData] = {world.name: world for world in WORLDS}

# Wandering Hammer Brother family encounters on the world maps. Each defeated pair
# leaves a treasure chest with a fixed reward in the vanilla game.
WANDERER_SPOTS: Tuple[Tuple[str, str], ...] = (
    ("1-Hammer Brother - Reward", "Grass Land"),
    ("2-Boomerang Brother - Reward", "Desert Hill"),
    ("3-Hammer Brother - Reward", "Sea Side"),
    ("4-Sledge Brother - Reward", "Big Island"),
    ("5-Hammer Brother - Reward", "The Sky"),
    ("6-Hammer Brother - Reward", "Iced Land"),
)

# The three Magic Whistle hiding spots. 1-3 uses the White Block room, the second is
# the hidden chest behind the ceiling of the World 1 Fortress (vanilla requires a Super
# Leaf), and the third is the World 2 Fire Brother chest behind the rock broken by the
# Hammer from the Boomerang Brother.
WHISTLE_SPOTS: Tuple[Tuple[str, str], ...] = (
    ("1-3 - White Block Room", "Grass Land"),
    ("1-Fortress - Whistle Chest", "Grass Land"),
    ("2-Fire Brother - Whistle Chest", "Desert Hill"),
)

# The goal check: defeating Bowser in World 8 grants Victory in pre_fill.
GOAL_LOCATION = "8-Bowser's Castle - Bowser"


def stage_location_name(stage: str) -> str:
    """Check name for clearing a stage, e.g. "1-1 - Clear"."""
    return f"{stage} - Clear"


def all_stages() -> Tuple[Tuple[str, str, str], ...]:
    """Yield (world name, stage name, kind) for every stage in the game."""
    return tuple(
        (world.name, stage, kind)
        for world in WORLDS
        for stage, kind in world.stages
    )


def stage_count() -> int:
    """Total number of stages across all worlds."""
    return len(all_stages())


# The e-Reader card levels (World-e), as restored in the Rev 1 ROM and the Wii U
# Virtual Console release. They are optional checks, enabled per player with the
# ereader_levels option, and live in their own region reachable from the menu.
# Card level names grouped by card type, in card-release order. Names follow
# the in-game World-e menu as restored in the Rev 1 ROM.
STAR_CARD_LEVELS: Tuple[str, ...] = (
    "Classic World 1-1",
    "Classic World 1-2",
    "Classic World 1-3",
    "Classic World 1-4",
    "Classic World 2-2",
)

MUSHROOM_CARD_LEVELS: Tuple[str, ...] = (
    "Wild Ride in the Sky",
    "Slidin' the Slopes",
    "Vegetable Volley",
    "Doors o' Plenty",
    "Bombarded by Bob-Ombs",
    "Magical Note Blocks",
    "The ol' Switcheroo",
    "Piped Full of Plants",
    "Swinging Bars of Doom",
    "Para Beetle Challenge",
    "A Musical Trek",
    "Armored Airship",
    "Ice Dungeon",
    "A Sky-High Adventure",
    "Sea to Sky",
    "It's a Shoe-In",
    "Slip Slidin' Away",
    "Ice Cubed",
    "Puzzling Pipe Maze",
    "A Towering Tour",
    "Castle Dash",
    "Rich with Ropes",
    "Vexing Doors",
    "Caped Escape",
    "Ground Work",
    "An Aqueous Adventure",
    "Bowser's Last Stand",
    "Koopaling Confusion",
    "Bowser's Airship 1",
    "Bowser's Airship 2",
)

PR_CARD_LEVELS: Tuple[str, ...] = (
    "Airship's Revenge",
    "No Time to Dawdle",
    "Treacherous Halls",
)

# All 38 card levels concatenated (this order fixes their location ids).
EREADER_LEVELS: Tuple[str, ...] = STAR_CARD_LEVELS + MUSHROOM_CARD_LEVELS + PR_CARD_LEVELS

# The region holding the card-level checks when ereader_levels is enabled.
EREADER_REGION = "World-e"


def ereader_location_name(level: str) -> str:
    """Check name for a card level, e.g. "e-Reader - Classic World 1-1"."""
    return f"e-Reader - {level}"
