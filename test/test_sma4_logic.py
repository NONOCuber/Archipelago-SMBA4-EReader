"""Logic and reachability tests."""
from BaseClasses import CollectionState
from test.bases import WorldTestBase
from test.general import setup_multiworld

from worlds.sma4 import Sma4World
from worlds.sma4.data import GOAL_LOCATION


WANDS = ["Grass Wand", "Desert Wand", "Sea Wand", "Big Wand",
         "Sky Wand", "Ice Wand", "Pipe Wand"]


def collect(world, item_names):
    """Return a CollectionState with the given items collected.

    A CollectionState is Archipelago's snapshot of "what the player owns and
    where they can go"; the tests here build custom inventories to ask the
    logic questions like "can I reach Sea Side with only two wands?"."""
    state = CollectionState(world.multiworld)
    for name in item_names:
        item = world.create_item(name)
        state.collect(item)
    state.update_reachable_regions(1)
    return state


class TestSma4OpenTravel(WorldTestBase):
    """Default options: all worlds are reachable from the start (post-game-style
    travel, like SMA4's world-select map), so even Bowser's Castle is logically
    open before any wand."""

    game = Sma4World.game

    def _world(self):
        return self.multiworld.worlds[1]

    def test_all_worlds_reachable_without_items(self):
        # Open travel is the default, so every world - including Bowser's
        # Castle - must be reachable from the Menu with an empty inventory.
        world = self._world()
        state = collect(world, [])
        for region in ("Desert Hill", "Sea Side", "Big Island", "The Sky",
                       "Iced Land", "Pipe Maze", "Bowser's Castle"):
            assert state.can_reach(region, "Region", 1)
        assert state.can_reach(GOAL_LOCATION, "Location", 1)

    def test_gates_are_open_in_slot_data(self):
        # The client learns travel is open from slot_data, so it must agree
        # with the logic (all gate counts 0).
        world = self._world()
        assert world.wand_gate_counts == [0] * 7
        slot_data = world.fill_slot_data()
        assert slot_data["world_travel"] == "open"
        assert slot_data["wand_gate_counts"] == [0] * 7

    def test_whistle_chests_still_have_vanilla_requirements(self):
        # Even with open travel, the hidden chests keep their vanilla item
        # requirements: flight for the Fortress ceiling, Hammer for the rock.
        world = self._world()
        state = collect(world, [])
        assert not state.can_reach("1-Fortress - Whistle Chest", "Location", 1)
        assert not state.can_reach("2-Fire Brother - Whistle Chest", "Location", 1)

        state = collect(world, ["Super Leaf"])
        assert state.can_reach("1-Fortress - Whistle Chest", "Location", 1)

        state = collect(world, ["Hammer"])
        assert state.can_reach("2-Fire Brother - Whistle Chest", "Location", 1)

    def test_iced_land_flight_stage(self):
        # 6-5 is only completable with a flight power-up; any one of the three
        # flight items must satisfy the rule.
        world = self._world()
        state = collect(world, [])
        assert not state.can_reach("6-5 - Clear", "Location", 1)

        state = collect(world, ["Super Leaf"])
        assert state.can_reach("6-5 - Clear", "Location", 1)

        state = collect(world, ["Tanooki Suit"])
        assert state.can_reach("6-5 - Clear", "Location", 1)

    def test_goal_holds_victory_after_pre_fill(self):
        # pre_fill pinned the Victory item onto Bowser's check; this confirms
        # the goal check really is locked before the item shuffle begins.
        multiworld = self.multiworld
        assert multiworld.get_location(GOAL_LOCATION, 1).item is not None
        assert multiworld.get_location(GOAL_LOCATION, 1).item.name == "Victory"


class TestSma4GatedTravel:
    """Vanilla progression, selected via world_travel: gated."""

    game = Sma4World.game

    def _setup(self, options):
        multiworld = setup_multiworld(Sma4World, options=options)
        return multiworld, multiworld.worlds[1]

    def test_vanilla_wand_gates(self):
        # Gated mode = vanilla progression: world n opens after n wands.
        multiworld, world = self._setup({"world_travel": "gated"})
        assert world.wand_gate_counts == [1, 2, 3, 4, 5, 6, 7]

        state = collect(world, [])
        assert not state.can_reach("Desert Hill", "Region", 1)

        state = collect(world, WANDS[:2])
        assert state.can_reach("Sea Side", "Region", 1)
        assert not state.can_reach("Big Island", "Region", 1)

        state = collect(world, WANDS)
        for region in ("Desert Hill", "Sea Side", "Big Island", "The Sky",
                       "Iced Land", "Pipe Maze", "Bowser's Castle"):
            assert state.can_reach(region, "Region", 1)

    def test_bosses_required_shortens_gated_game(self):
        # bosses_required=3 caps every gate at 3 wands, so three Koopalings
        # (from anywhere) are enough to open the road to Bowser.
        multiworld, world = self._setup(
            {"world_travel": "gated", "bosses_required": 3})
        assert world.wand_gate_counts[-1] == 3

        state = collect(world, WANDS[:3])
        assert state.can_reach("Bowser's Castle", "Region", 1)
        assert state.can_reach(GOAL_LOCATION, "Location", 1)

        state = collect(world, WANDS[:2])
        assert not state.can_reach("Bowser's Castle", "Region", 1)
