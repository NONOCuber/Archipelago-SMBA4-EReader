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
    # state.count(name, player) returns how many of that item the player holds;
    # any of the seven wands satisfies the gate, so we sum them all.
    return sum(state.count(wand, player) for wand in WAND_ITEMS)


def has_wands(player: int, count: int) -> Callable[[CollectionState], bool]:
    """True when the player holds at least `count` wands of any kind."""
    # This is a "rule factory": it captures `player` and `count` now and returns
    # a closure Archipelago can call later (once per logic check) with whatever
    # inventory the player has at that moment.
    def rule(state: CollectionState) -> bool:
        return wand_count(state, player) >= count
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


def wand_gate_counts(bosses_required: int, open_world_travel: bool) -> List[int]:
    """Wands required to travel from world n to world n+1, for n = 1..7.

    With open world travel every world is reachable from the start (like SMA4's
    post-game world-select map), so all gates are 0. Otherwise each world opens
    after its Koopaling falls (one wand per world, vanilla progression), capped by
    `bosses_required` so a value below 7 shortens the game.
    """
    if open_world_travel:
        # Open mode: no gates at all, one 0 per world->next-world entrance.
        return [0] * 7
    # Gated mode: entering world n needs n wands, but bosses_required caps the
    # price so a smaller value shortens the game (all later gates cost the cap).
    # Example with bosses_required=3: [1, 2, 3, 3, 3, 3, 3].
    return [min(n, bosses_required) for n in range(1, 8)]
