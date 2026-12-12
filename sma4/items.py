"""Item pool definition for the Super Mario Advance 4 apworld.

Defines the item id space (a per-game block far above other games' ids), the
static item tables Archipelago needs (ids, classifications, counts, hint
groups), and the weighted filler distribution driven by the filler_weights
option.

World access is governed by "World Unlock" items instead of the vanilla Magic
Wands: in Set mode each world has its own named key ("World 1 Unlock", ...),
and in Progressive mode a single "World Unlock" item repeats - each copy opens
the next world in map order. Neither kind is placed in open travel mode.
"""
from typing import Dict, Mapping, Tuple

# Start of this game's item id block. Each game owns a private id range so ids
# never collide across games in a multiworld.
ITEM_BASE_ID = 0xBD0000

# One named unlock item per world, ids fixed by map number even though world 8
# normally never receives one (its unlock only appears if plando asks for it).
# Reserving an id for every world keeps "World n Unlock" -> id stable forever.
UNLOCK_ITEMS: Tuple[str, ...] = tuple(
    f"World {number} Unlock" for number in range(1, 9)
)

# The repeating key used by Progressive mode: each copy collected opens the
# next world (1 copy -> World 2, 7 copies -> World 8).
PROGRESSIVE_UNLOCK_ITEM = "World Unlock"

# How many unlock keys enter the pool in Set and Progressive modes: eight
# worlds, minus the one the player starts in, leaves seven keys to find.
UNLOCK_POOL_SIZE = 7

# Power-up inventory items; those used by logic are progression-classified below.
POWERUP_ITEMS: Tuple[str, ...] = (
    "Super Leaf", "Fire Flower", "Frog Suit", "Tanooki Suit",
    "Hammer Suit", "Kuribo's Shoe", "Jugem's Cloud", "P-Wing", "Anchor",
)

# Map items kept in the inventory; the Hammer breaks the rock guarding a whistle.
MAP_ITEM_ITEMS: Tuple[str, ...] = ("Hammer",)

WHISTLE_ITEM = "Magic Whistle"

# Relative percentage weights for the filler pool, configurable per player via the
# filler_weights option. The defaults reproduce a vanilla-faithful pool spread
# over the filler slots left after the fixed and unlock items are placed.
DEFAULT_FILLER_WEIGHTS: Dict[str, int] = {
    "10 Coins": 53,
    "1-Up Mushroom": 29,
    "Starman": 13,
    "Music Box": 5,
}

# The filler item names, in id order; derived from the default weights so the
# option and the id table can never drift apart.
FILLER_ITEMS: Tuple[str, ...] = tuple(DEFAULT_FILLER_WEIGHTS)

# Name -> id map. Ids are assigned in the order items are concatenated here;
# never reorder the tuple, or existing seeds and clients break. Each item gets
# ITEM_BASE_ID + its position, so every id is unique within the game's block.
item_name_to_id: Dict[str, int] = {
    name: ITEM_BASE_ID + index
    for index, name in enumerate(
        UNLOCK_ITEMS + (PROGRESSIVE_UNLOCK_ITEM,) + (WHISTLE_ITEM,)
        + MAP_ITEM_ITEMS + POWERUP_ITEMS + FILLER_ITEMS
    )
}

# Hint groups shown on the webhost and usable in YAML hints.
item_name_groups = {
    "World Unlocks": {*UNLOCK_ITEMS, PROGRESSIVE_UNLOCK_ITEM},
    "Warp Whistles": {WHISTLE_ITEM},
    "Powerups": set(POWERUP_ITEMS),
    "Map Items": set(MAP_ITEM_ITEMS),
    "Flight": {"Super Leaf", "Tanooki Suit", "P-Wing"},
    "Filler": set(FILLER_ITEMS),
}

# Classification per item: progression items gate checks and are tracked in
# CollectionState; useful items help but gate nothing; filler does neither.
# Archipelago uses these tags to decide what must be reachable when filling
# (progression) and what can be dumped anywhere (filler).
item_classification = {
    # Every world key is progression: in gated modes they are what opens the
    # world menu entries and, eventually, the road to Bowser.
    **{name: "progression" for name in UNLOCK_ITEMS},
    PROGRESSIVE_UNLOCK_ITEM: "progression",
    # The Hammer opens the path to the World 2 Fire Brother whistle chest, and the
    # flight power-ups clear Ice Land's 6-5: all four are used by logic and must be
    # progression-classified so CollectionState tracks them.
    "Hammer": "progression",
    "Super Leaf": "progression",
    "Tanooki Suit": "progression",
    "P-Wing": "progression",
    WHISTLE_ITEM: "useful",
    **{name: "useful" for name in
       ("Fire Flower", "Frog Suit", "Hammer Suit", "Kuribo's Shoe", "Jugem's Cloud", "Anchor")},
    **{name: "filler" for name in FILLER_ITEMS},
}

# How many of each item go into the pool. Unlock items are excluded here
# because their count depends on the unlock mode / start world (see
# Sma4World.create_items); filler is likewise sized in create_items by
# filler_distribution. Everything here has a fixed count.
item_counts: Dict[str, int] = {
    WHISTLE_ITEM: 3,
    **{name: 1 for name in MAP_ITEM_ITEMS + POWERUP_ITEMS},
}


def filler_distribution(weights: Mapping[str, int], count: int) -> Dict[str, int]:
    """Split `count` filler items across `weights` (relative percentages) so the
    returned counts always sum exactly to `count`.

    Uses the largest remainder method: each item first receives the floor of its
    proportional share, then leftover slots go to the items with the largest
    fractional remainders (ties broken by the higher weight).

    Example: weights {A: 50, B: 50} with count 5 gives {A: 3, B: 2} - the
    proportional split is 2.5 each, and A wins the extra slot on the higher
    fractional remainder (tie broken by weight).
    """
    total = sum(weights.values())
    # Nothing to distribute (no slots, or every weight is 0).
    if count <= 0 or total <= 0:
        return {}
    # Exact real-valued share per item, then the integer floor of each.
    quota = {name: count * weight / total for name, weight in weights.items()}
    counts = {name: int(share) for name, share in quota.items()}
    # Leftover slots after flooring (at most one per item); hand them out in
    # descending fractional-remainder order.
    remainder = count - sum(counts.values())
    by_fraction = sorted(
        quota,
        key=lambda name: (quota[name] - counts[name], weights[name]),
        reverse=True,
    )
    for name in by_fraction[:remainder]:
        counts[name] += 1
    return counts
