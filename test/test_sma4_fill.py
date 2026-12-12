"""End-to-end generation: AP's restrictive fill must complete for one and two players."""
from Fill import distribute_items_restrictive
from test.general import gen_steps, setup_multiworld

from worlds.sma4 import Sma4World
from worlds.sma4.data import GOAL_LOCATION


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

    def test_two_player_fill_completes(self):
        multiworld = self._fill(2)
        for player in (1, 2):
            locations = list(multiworld.get_locations(player))
            assert len(locations) == 97
            assert all(location.item for location in locations)

        goal = multiworld.get_location(GOAL_LOCATION, 1)
        assert goal.item.name == "Victory"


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
