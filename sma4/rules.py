"""Logic rules for the Super Mario Advance 4 apworld.

Each rule factory returns a closure taking CollectionState, the standard shape
Archipelago expects for access_rule / entrance access rules. A rule returns
True when the player's current inventory satisfies it.

World-menu gating uses the World Unlock items: Set mode needs a specific named
key per world, Progressive mode needs a number of repeating "World Unlock"
copies (each copy opens the next world in map order).
"""
from typing import Callable, List

from BaseClasses import CollectionState

from .items import PROGRESSIVE_UNLOCK_ITEM


def has_world_unlock(player: int, number: int) -> Callable[[CollectionState], bool]:
    """True when the player holds the named key for `number`'s world.

    Set mode uses one specific item per world ("World 2 Unlock" opens Desert
    Hill), so the world menu only lets you enter a world whose key you own.
    """
    # Capture the item name and player now; Archipelago calls the returned
    # closure with the live CollectionState whenever it re-evaluates access.
    def rule(state: CollectionState) -> bool:
        return state.has(f"World {number} Unlock", player)
    return rule


def has_progressive_unlocks(player: int, count: int) -> Callable[[CollectionState], bool]:
    """True when the player holds at least `count` copies of "World Unlock".

    Progressive mode: copy 1 opens World 2, copy 2 World 3, and so on, so
    entering world n needs n-1 copies (capped by bosses_required).
    """
    def rule(state: CollectionState) -> bool:
        # state.count returns how many copies the player owns, so repeated
        # copies of the one item accumulate into deeper world access.
        return state.count(PROGRESSIVE_UNLOCK_ITEM, player) >= count
    return rule


def has_hammer(player: int) -> Callable[[CollectionState], bool]:
    """True with the Hammer, which breaks the rock hiding a whistle chest."""
    def rule(state: CollectionState) -> bool:
        # state.has(name, player) is True when the player owns at least one.
        return state.has("Hammer", player)
    return rule


def has_super_leaf(player: int) -> Callable[[CollectionState], bool]:
    """True with the Super Leaf, needed to reach the Fortress whistle chest."""
    def rule(state: CollectionState) -> bool:
        return state.has("Super Leaf", player)
    return rule


def can_fly(player: int) -> Callable[[CollectionState], bool]:
    """True with any flight-capable power-up (used by the 6-5 check)."""
    # has_any is the same as has, but satisfied by any of the given names -
    # matching the game, where Leaf, Tanooki, or P-Wing all make 6-5 clearable.
    def rule(state: CollectionState) -> bool:
        return state.has_any({"Super Leaf", "Tanooki Suit", "P-Wing"}, player)
    return rule


def progressive_gate_counts(bosses_required: int) -> List[int]:
    """Progressive keys required to enter worlds 2..8, in map order.

    Entering world n normally needs n-1 copies, but `bosses_required` caps the
    price so a smaller value shortens the game. Example with
    bosses_required=3: [1, 2, 3, 3, 3, 3, 3]. (Set mode does not use this -
    each world costs exactly its own named key - and open travel needs no
    gates at all.)
    """
    return [min(number - 1, bosses_required) for number in range(2, 9)]
