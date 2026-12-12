"""Structural tests: registration, data integrity, item pool sizing."""
import pytest
from test.bases import WorldTestBase
from test.general import setup_solo_multiworld

from worlds.sma4 import Sma4World
from worlds.sma4 import items as items_module
from worlds.sma4 import locations as locations_module
from worlds.sma4.data import GOAL_LOCATION, all_stages, stage_count
from worlds.sma4.items import filler_distribution


class TestSma4Basics(WorldTestBase):
    """Structural checks run against a fully-constructed default world."""
    game = Sma4World.game

    def test_world_loaded(self):
        # Archipelago found and registered the world under its exact game name.
        assert self.world.game == "Super Mario Advance 4"

    def test_stage_data_matches_locations(self):
        # Every stage in the data table must have a matching registered check:
        # 88 stages = 87 Clear checks + the Bowser goal check.
        stages = all_stages()
        assert stage_count() == 88
        clears = [f"{stage} - Clear" for _, stage, kind in stages if kind != "castle"]
        assert GOAL_LOCATION in locations_module.location_name_to_id
        for name in clears:
            assert name in locations_module.location_name_to_id

    def test_sma4_world_names(self):
        from worlds.sma4.data import WORLDS
        assert [world.name for world in WORLDS] == [
            "Grass Land", "Desert Hill", "Sea Side", "Big Island", "The Sky",
            "Iced Land", "Pipe Maze", "Bowser's Castle",
        ]

    def test_unique_ids(self):
        # Every item and location needs a unique numeric id for the wire, and
        # the two id spaces must never overlap.
        item_ids = list(items_module.item_name_to_id.values())
        location_ids = list(locations_module.location_name_to_id.values())
        assert len(item_ids) == len(set(item_ids))
        assert len(location_ids) == len(set(location_ids))
        assert not (set(item_ids) & set(location_ids))

    def test_id_bases_do_not_collide_with_smb3_world(self):
        # This game carves out private id ranges far above other games so a
        # multiworld containing several games can never mix ids up.
        assert all(item_id >= 0xBD0000 for item_id in items_module.item_name_to_id.values())
        assert all(location_id >= 0xBE0000
                   for location_id in locations_module.location_name_to_id.values())

    def test_location_count(self):
        # All stage checks + whistle spots + wanderer rewards are always registered,
        # plus the e-Reader card level checks for the Card-e Levels option.
        assert len(locations_module.base_location_name_to_id) == 97
        assert len(locations_module.ereader_location_name_to_id) == 38
        assert len(locations_module.location_name_to_id) == 135

    def test_default_world_has_no_ereader_locations(self):
        assert self.world.location_count == 97
        assert not any(
            location.name.startswith("e-Reader - ")
            for location in self.multiworld.get_locations(1)
        )

    def test_item_counts_match_pool(self):
        # One item per check (minus the goal, which holds Victory): 97 checks
        # means a 96-item pool with the expected fixed items inside.
        world = self.multiworld.worlds[1]
        pool_names = [item.name for item in self.multiworld.itempool]
        assert len(pool_names) == world.location_count - 1
        assert pool_names.count("Magic Whistle") == 3
        assert pool_names.count("Grass Wand") == 1
        assert pool_names.count("Hammer") == 1

    def test_default_filler_distribution(self):
        # The default weights reproduce the vanilla-faithful filler pool:
        # 40 coin bundles, 22 1-Ups, 10 Starmen, 4 Music Boxes.
        pool_names = [item.name for item in self.multiworld.itempool]
        assert pool_names.count("10 Coins") == 40
        assert pool_names.count("1-Up Mushroom") == 22
        assert pool_names.count("Starman") == 10
        assert pool_names.count("Music Box") == 4

    def test_slot_data(self):
        # The payload sent to the server/client must echo the player's options.
        slot_data = self.world.fill_slot_data()
        assert slot_data["world_travel"] == "open"
        assert slot_data["bosses_required"] == 7
        assert slot_data["wand_gate_counts"] == [0] * 7


class TestSma4FillerWeights(WorldTestBase):
    """filler_weights redistributes the 76 filler slots by percentage."""

    game = Sma4World.game
    # 50/50 over 76 slots means the two items split them evenly.
    options = {"filler_weights": {"10 Coins": 50, "1-Up Mushroom": 50}}

    def test_pool_split_proportionally(self):
        # Equal weights, unequal real percentages: both get 38 because the
        # largest-remainder split is exact here. Starmen/Music Boxes vanish.
        pool_names = [item.name for item in self.multiworld.itempool]
        assert len(pool_names) == 96
        assert pool_names.count("10 Coins") == 38
        assert pool_names.count("1-Up Mushroom") == 38
        assert pool_names.count("Starman") == 0
        assert pool_names.count("Music Box") == 0


class TestSma4FillerWeightsSingleItem(WorldTestBase):
    game = Sma4World.game
    options = {"filler_weights": {"Starman": 100}}

    def test_all_filler_is_chosen_item(self):
        # One item at weight 100 takes every filler slot; progression items
        # (wands, whistle, Hammer) are unaffected by filler weights.
        pool_names = [item.name for item in self.multiworld.itempool]
        assert pool_names.count("Starman") == 76
        assert pool_names.count("10 Coins") == 0
        assert pool_names.count("Grass Wand") == 1
        assert pool_names.count("Magic Whistle") == 3


class TestSma4EreaderLevels(WorldTestBase):
    """With Card-e Levels enabled, every e-Reader card level becomes a check in the
    World-e region, reachable from the menu from the start."""

    game = Sma4World.game
    options = {"ereader_levels": True}

    def test_all_ereader_levels_created(self):
        # Card-e Levels on: 38 card levels join the 97 base checks (135 total).
        from worlds.sma4.data import EREADER_LEVELS, ereader_location_name

        assert self.world.location_count == 135
        location_names = {
            location.name for location in self.multiworld.get_locations(1)
        }
        for level in EREADER_LEVELS:
            assert ereader_location_name(level) in location_names

    def test_pool_matches_created_locations(self):
        pool_names = [item.name for item in self.multiworld.itempool]
        assert len(pool_names) == 134

    def test_world_e_reachable_without_items(self):
        from BaseClasses import CollectionState
        from worlds.sma4.data import EREADER_REGION, EREADER_LEVELS, ereader_location_name

        world = self.multiworld.worlds[1]
        state = CollectionState(world.multiworld)
        state.update_reachable_regions(1)
        assert state.can_reach(EREADER_REGION, "Region", 1)
        for level in EREADER_LEVELS:
            assert state.can_reach(ereader_location_name(level), "Location", 1)


class TestFillerDistribution:
    """Unit tests for the largest-remainder splitter itself (no world setup)."""
    WEIGHTS = {"10 Coins": 53, "1-Up Mushroom": 29, "Starman": 13, "Music Box": 5}

    def test_counts_sum_exactly(self):
        # Whatever the slot count, the split must use every slot exactly once.
        for count in (0, 1, 7, 76, 1000):
            dist = filler_distribution(self.WEIGHTS, count)
            assert sum(dist.values()) == count

    def test_proportional_split(self):
        dist = filler_distribution({"10 Coins": 1, "1-Up Mushroom": 3}, 8)
        assert dist["10 Coins"] == 2
        assert dist["1-Up Mushroom"] == 6

    def test_zero_total_returns_empty(self):
        assert filler_distribution({"10 Coins": 0, "Starman": 0}, 10) == {}

    def test_empty_weights_returns_empty(self):
        assert filler_distribution({}, 10) == {}
