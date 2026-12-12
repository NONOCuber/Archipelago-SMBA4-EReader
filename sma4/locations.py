"""Location table for the Super Mario Advance 4 apworld.

Every stage grants a "Clear" check when completed. The final castle grants the goal
check instead. Wandering Hammer Brother encounters and the three Magic Whistle spots
add additional checks.
"""
from typing import Dict, Tuple

from .data import (
    EREADER_LEVELS,
    EREADER_REGION,
    GOAL_LOCATION,
    WANDERER_SPOTS,
    WHISTLE_SPOTS,
    all_stages,
    ereader_location_name,
    stage_location_name,
)

# Start of this game's location id block, in a private range like ITEM_BASE_ID.
LOCATION_BASE_ID = 0xBE0000


def _build() -> Tuple[Tuple[str, str], ...]:
    """Return (location name, owning region name) pairs for every check in the game.

    Order matters: it fixes the id numbering below, so entries must never be
    inserted in the middle of an existing sequence.
    """
    entries = []
    # One check per stage; the final castle is the goal check instead of a Clear.
    for world_name, stage, kind in all_stages():
        if kind == "castle":
            # "8-Bowser's Castle - Bowser": beating Bowser wins the game.
            entries.append((GOAL_LOCATION, world_name))
        else:
            # e.g. "1-1 - Clear": finishing the stage grants the check.
            entries.append((stage_location_name(stage), world_name))
    # Then the optional map-overworld checks (whistle hides, wanderer chests).
    for name, world_name in WHISTLE_SPOTS + WANDERER_SPOTS:
        entries.append((name, world_name))
    return tuple(entries)


LOCATION_ENTRIES: Tuple[Tuple[str, str], ...] = _build()

# Base checks always exist; ids are consecutive from the block start, in the
# same order as LOCATION_ENTRIES (stages first, then whistle/wanderer spots).
base_location_name_to_id: Dict[str, int] = {
    name: LOCATION_BASE_ID + index
    for index, (name, _) in enumerate(LOCATION_ENTRIES)
}

# e-Reader card level checks, registered always but only created when the player
# enables the ereader_levels option. Their ids continue after the base block so
# ids stay stable whether or not the option is on.
EREADER_ENTRIES: Tuple[Tuple[str, str], ...] = tuple(
    (ereader_location_name(level), EREADER_REGION)
    for level in EREADER_LEVELS
)

ereader_location_name_to_id: Dict[str, int] = {
    name: LOCATION_BASE_ID + len(LOCATION_ENTRIES) + index
    for index, (name, _) in enumerate(EREADER_ENTRIES)
}

# The full table Archipelago registers in the datapackage: base + e-Reader.
location_name_to_id: Dict[str, int] = {
    **base_location_name_to_id,
    **ereader_location_name_to_id,
}

# Inverse of LOCATION_ENTRIES: region name -> its check names, used by
# create_regions to place each check in the right region. Built with a plain
# loop (not a comprehension) so every world appears even before checks are
# appended, and the tuple grows one name at a time.
locations_by_region: Dict[str, Tuple[str, ...]] = {}
for _name, _region in LOCATION_ENTRIES:
    locations_by_region.setdefault(_region, ())
    locations_by_region[_region] += (_name,)

# Hint groups for the webhost and YAML hints. Each group is just a set of
# location names; players can ask for hints per group (e.g. "Bosses") instead
# of naming every check. Bosses = fortresses + airships + the castle, since
# those are the stages the unlock/boss progression hangs on.
location_name_groups = {
    "Bosses": {
        stage_location_name(stage)
        for _, stage, kind in all_stages()
        if kind in ("fortress", "airship", "castle")
    },
    "Warp Whistle Spots": {name for name, _ in WHISTLE_SPOTS},
    "Wandering Enemies": {name for name, _ in WANDERER_SPOTS},
    "Card-e Levels": set(ereader_location_name_to_id),
}
