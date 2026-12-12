"""Player options for the Super Mario Advance 4 apworld.

Each Option subclass is one YAML key on the player's file. Sma4Options bundles
them into the options dataclass Archipelago reads, and the groups/presets at
the bottom organize them on the webhost options page.
"""
from dataclasses import dataclass

from Options import Choice, OptionCounter, OptionError, OptionGroup, PerGameCommonOptions, Range, Toggle

from .items import DEFAULT_FILLER_WEIGHTS


class WorldTravel(Choice):
    """How Mario travels between worlds on the Mushroom World map.

    Open: every world is reachable from the start, like post-game travel (SMA4's
    world-select map), before beating the game. World Unlock items do not gate
    world access. Gated: worlds open as their World Unlock keys are found -
    see World Unlock Mode for the two key styles.
    """
    display_name = "World Travel"
    # Internal values sent to the client in slot_data; the YAML words "gated"
    # and "open" map onto these numbers automatically by naming convention.
    option_gated = 0
    option_open = 1
    # Default is Open: world travel works from the start, like post-game.
    default = 1


class UnlockMode(Choice):
    """The style of World Unlock keys used when World Travel is Gated.

    Set: seven named keys, one per non-starting world ("World 1 Unlock",
    "World 2 Unlock", ...); a world's own key is the only thing that opens it
    on the world menu. Progressive: one repeating "World Unlock" item - each
    copy collected opens the next world in map order.
    """
    display_name = "World Unlock Mode"
    option_set = 0
    option_progressive = 1
    # Default is Set: named keys read more clearly on trackers and hints.
    default = 0


class StartWorld(Range):
    """The world Mario starts in when World Travel is Gated and World Unlock
    Mode is Set. That world's map entry is open from the start (and its key is
    left out of the item pool); the other six worlds each need their key."""
    display_name = "Start World"
    # Worlds 1-7 only: starting inside Bowser's Castle (World 8) would put the
    # goal on the same map screen Mario spawns on.
    range_start = 1
    range_end = 7
    default = 1


class BossesRequired(Range):
    """With Progressive World Unlocks, the number of "World Unlock" copies that
    opens every remaining world - a smaller value shortens the game. Vanilla
    behavior is 7. Ignored in Set mode (each world costs exactly its own key)
    and in Open travel."""
    display_name = "Bosses Required"
    # The slider bounds on the webhost options page: 1 (just one key to find)
    # through 7 (full vanilla progression depth).
    range_start = 1
    range_end = 7
    default = 7


class FillerWeights(OptionCounter):
    """Relative percentage of each filler item type in the item pool.

    Keys are filler item names, values are percentage weights from 0 to 100. The
    weights do not need to add up to 100 - each filler slot is distributed
    proportionally. Setting a weight to 0 removes that item from the pool.
    """
    display_name = "Filler Item Weights"
    # Each weight is a percentage 0-100; weights need not sum to 100 because
    # they are treated as ratios (see items.filler_distribution).
    min = 0
    max = 100
    # Drop keys set to 0 from the YAML so the pool truly excludes that item.
    cull_zeroes = True
    # Reject the YAML if a key is not a real item name in this game.
    verify_item_name = True
    default = DEFAULT_FILLER_WEIGHTS

    def verify(self, world, player_name, plando_options) -> None:
        """Reject a YAML where every filler weight is 0 (no filler could be made)."""
        super().verify(world, player_name, plando_options)
        if sum(self.value.values()) <= 0:
            raise OptionError(
                f"Player {player_name}: Filler Item Weights must have at least "
                "one weight above 0."
            )


class EreaderLevels(Toggle):
    """Adds the e-Reader card levels (World-e) as checks.

    When enabled, every card level - the Classic remakes, the Mushroom card levels,
    and the promotional levels, as restored in the Rev 1 ROM - becomes a check,
    playable from the World-e menu from the start.
    """
    display_name = "Card-e Levels"
    # Off by default: the card levels require the Rev 1 ROM or Wii U VC release.
    # Toggle options are 0 (off) / 1 (on) internally.
    default = 0


# The options dataclass Archipelago instantiates for this game. The attribute
# names are the YAML keys (with underscores in place of spaces).
@dataclass
class Sma4Options(PerGameCommonOptions):
    world_travel: WorldTravel
    unlock_mode: UnlockMode
    start_world: StartWorld
    bosses_required: BossesRequired
    filler_weights: FillerWeights
    ereader_levels: EreaderLevels


# How the options page groups the game's own options. Archipelago appends the
# common item & location options group automatically.
option_groups = [
    OptionGroup(
        "Gameplay Options",
        [WorldTravel, UnlockMode, StartWorld, BossesRequired, EreaderLevels],
    ),
    OptionGroup(
        "Item Pool Options",
        [FillerWeights],
    ),
]

# One-click option sets on the webhost: unlisted keys keep their defaults.
# Each preset is just a partial YAML snippet applied over the player's file.
option_presets = {
    "vanilla-progression": {
        "world_travel": "gated",
        "unlock_mode": "progressive",
        "bosses_required": 7,
        "ereader_levels": False,
    },
    "open-world": {
        "world_travel": "open",
        "ereader_levels": False,
    },
    "full-content": {
        "world_travel": "open",
        "ereader_levels": True,
    },
}
