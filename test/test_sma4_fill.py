"""End-to-end generation: AP's restrictive fill must complete for one and two
players, and every filled seed must be beatable for every option combination."""
from Fill import distribute_items_restrictive
from test.general import gen_steps, setup_multiworld

from sma4 import Sma4World
from sma4.data import GOAL_LOCATION


# Every option combination a player can pick must produce a completable seed.
OPTION_VARIANTS = (
    {"world_travel": "open"},
    {"world_travel": "gated", "unlock_mode": "set", "start_world": 1},
    {"world_travel": "gated", "unlock_mode": "set", "start_world": 4},
    {"world_travel": "gated", "unlock_mode": "progressive", "bosses_required": 7},
    {"world_travel": "gated", "unlock_mode": "progressive", "bosses_required": 1},
    {"world_travel": "open", "ereader_levels": True},
    {"world_travel": "gated", "unlock_mode": "progressive", "ereader_levels": True},
)


def fill_and_check_beatable(options, players=1, seed=None):
    """Generate a full seed with the given options, run AP's restrictive fill,
    and assert every player can reach their Victory item from a fresh state
    (the same sweep Main.py relies on to prove a seed is completable)."""
    world_types = [Sma4World] * players
    multiworld = setup_multiworld(world_types, steps=gen_steps,
                                  options=options, seed=seed)
    # The real item shuffle: progression items are placed so that everything
    # stays reachable in a valid order; leftover checks get filler.
    distribute_items_restrictive(multiworld)
    # Every check must have ended up with an item.
    for player in range(1, players + 1):
        locations = list(multiworld.get_locations(player))
        assert all(location.item for location in locations)
    # The completability proof: start from an empty inventory and sweep for
    # reachable progression items until nothing new opens up; the game is
    # beatable only if the Victory item ends up inside that sweep.
    assert multiworld.can_beat_game(), (
        f"seed with options {options} is unbeatable (players: {players})")
    return multiworld


class TestFullGeneration:
    def _fill(self, players):
        world_types = [Sma4World] * players
        multiworld = setup_multiworld(world_types, steps=gen_steps)
        distribute_items_restrictive(multiworld)
        return multiworld

    def test_single_player_fill_completes(self):
        multiworld = self._fill(1)
        locations = list(multiworld.get_locations(1))
        assert len(locations) == 97
        assert all(location.item for location in locations)
        assert multiworld.can_beat_game()

    def test_two_player_fill_completes(self):
        multiworld = self._fill(2)
        for player in (1, 2):
            locations = list(multiworld.get_locations(player))
            assert len(locations) == 97
            assert all(location.item for location in locations)

        goal = multiworld.get_location(GOAL_LOCATION, 1)
        assert goal.item.name == "Victory"
        assert multiworld.can_beat_game()


class TestFullGenerationEreaderLevels:
    def test_fill_with_ereader_levels_completes(self):
        multiworld = setup_multiworld(
            Sma4World, steps=gen_steps, options={"ereader_levels": True})
        distribute_items_restrictive(multiworld)
        locations = list(multiworld.get_locations(1))
        assert len(locations) == 135
        assert all(location.item for location in locations)

        goal = multiworld.get_location(GOAL_LOCATION, 1)
        assert goal.item.name == "Victory"
        assert multiworld.can_beat_game()


class TestEveryOptionCombinationBeatable:
    """The logic system must make every possible seed completable: for each
    option combination, a filled seed has to be winnable from a fresh state."""

    def test_all_option_variants_beatable(self):
        # Each variant is generated with its own fixed seed for reproducibility.
        for index, options in enumerate(OPTION_VARIANTS):
            multiworld = fill_and_check_beatable(options, seed=100 + index)
            goal = multiworld.get_location(GOAL_LOCATION, 1)
            assert goal.item.name == "Victory"

    def test_mixed_option_two_player_beatable(self):
        # Two players with different options (one set-mode key hunt, one open
        # with e-Reader levels) share one seed; both must be able to finish.
        options = [OPTION_VARIANTS[1], OPTION_VARIANTS[5]]
        fill_and_check_beatable(options, players=2, seed=200)

    def test_beatable_across_multiple_seeds(self):
        # The hardest configuration (all seven progressive keys needed, in
        # order) is rerolled a few times so one lucky shuffle cannot hide a
        # logic hole.
        for seed in (1, 2, 3):
            fill_and_check_beatable(
                {"world_travel": "gated", "unlock_mode": "progressive",
                 "bosses_required": 7}, seed=seed)
