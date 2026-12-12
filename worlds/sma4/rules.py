"""Logic rules for the Super Mario Advance 4 apworld.

Each rule factory returns a closure taking CollectionState, the standard shape
Archipelago expects for access_rule / entrance access rules. A rule returns
True when the player's current inventory satisfies it.
"""
from typing import Callable, List

from BaseClasses import CollectionState

from .data import WORLDS
from .items import POWERUP_ITEMS, WAND_ITEMS


def wand_count(state: CollectionState, player: int) -> int:
    """Total Magic Wands the player owns, across all seven worlds."""
    return sum(state.count(wand, player) for wand in WAND_ITEMS)


def has_wands(player: int, count: int) -> Callable[[CollectionState], bool]:
    """True when the player holds at least `count` wands of any kind."""
    def rule(state: CollectionState) -> bool:
        return wand_count(state, player) >= count
    return rule


def has_hammer(player: int) -> Callable[[CollectionState], bool]:
    """True with the Hammer, which breaks the rock hiding a whistle chest."""
    def rule(state: CollectionState) -> bool:
        return state.has("Hammer", player)
    return rule


def has_super_leaf(player: int) -> Callable[[CollectionState], bool]:
    """True with the Super Leaf, needed to reach the Fortress whistle chest."""
    def rule(state: CollectionState) -> bool:
        return state.has("Super Leaf", player)
    return rule


def can_fly(player: int) -> Callable[[CollectionState], bool]:
    """True with any flight-capable power-up (used by the 6-5 check)."""
    def rule(state: CollectionState) -> bool:
        return state.has_any({"Super Leaf", "Tanooki Suit", "P-Wing"}, player)
    return rule


def wand_gate_counts(bosses_required: int, open_world_travel: bool) -> List[int]:
    """Wands required to travel from world n to world n+1, for n = 1..7.

    With open world travel every world is reachable from the start (like SMA4's
    post-game world-select map), so all gates are 0. Otherwise each world opens
    after its Koopaling falls (one wand per world, vanilla progression), capped by
    `bosses_required` so a value below 7 shortens the game.
    """
    if open_world_travel:
        return [0] * 7
    return [min(n, bosses_required) for n in range(1, 8)]
