"""Logic and reachability tests."""
from BaseClasses import CollectionState
from test.bases import WorldTestBase
from test.general import setup_multiworld

from sma4 import Sma4World
from sma4.data import GOAL_LOCATION


# Named world keys in map order (Set mode). World 8's key is included: it is
# the one that opens Bowser's Castle on the world menu.
SET_UNLOCKS = [f"World {n} Unlock" for n in range(2, 9)]

ALL_WORLD_REGIONS = ("Desert Hill", "Sea Side", "Big Island", "The Sky",
                     "Iced Land", "Pipe Maze", "Bowser's Castle")


def collect(world, item_names):
    """Return a CollectionState with the given items collected.

    A CollectionState is Archipelago's snapshot of "what the player owns and
    where they can go"; the tests here build custom inventories to ask the
    logic questions like "can I reach Sea Side with only two world keys?"."""
    state = CollectionState(world.multiworld)
    for name in item_names:
        item = world.create_item(name)
        state.collect(item)
    state.update_reachable_regions(1)
    return state


class TestSma4OpenTravel(WorldTestBase):
    """Default options: all worlds are reachable from the start (post-game-style
    travel, like SMA4's world-select map), so even Bowser's Castle is logically
    open before any key."""

    game = Sma4World.game

    def _world(self):
        return self.multiworld.worlds[1]

    def test_all_worlds_reachable_without_items(self):
        # Open travel is the default, so every world - including Bowser's
        # Castle - must be reachable from the Menu with an empty inventory.
        world = self._world()
        state = collect(world, [])
        for region in ALL_WORLD_REGIONS:
            assert state.can_reach(region, "Region", 1)
        assert state.can_reach(GOAL_LOCATION, "Location", 1)

    def test_open_mode_reported_in_slot_data(self):
        # The client learns travel is open from slot_data, so it must agree
        # with the logic (no keys needed anywhere).
        world = self._world()
        assert world.unlock_mode == "open"
        assert world.start_world == 1
        slot_data = world.fill_slot_data()
        assert slot_data["world_travel"] == "open"
        assert slot_data["unlock_mode"] == "open"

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


class TestSma4SetUnlocks:
    """Gated travel + Set mode: the world menu only opens a world whose own
    named key the player holds."""

    game = Sma4World.game

    def _setup(self, options):
        multiworld = setup_multiworld(Sma4World, options=options)
        return multiworld, multiworld.worlds[1]

    def test_keys_gate_the_world_menu(self):
        # With no keys, only the start world (1) is enterable; each named key
        # opens exactly its own world and nothing else.
        multiworld, world = self._setup(
            {"world_travel": "gated", "unlock_mode": "set"})
        assert world.unlock_mode == "set"

        state = collect(world, [])
        assert not state.can_reach("Desert Hill", "Region", 1)
        assert not state.can_reach(GOAL_LOCATION, "Location", 1)

        # World 2's key alone opens Desert Hill only.
        state = collect(world, ["World 2 Unlock"])
        assert state.can_reach("Desert Hill", "Region", 1)
        assert not state.can_reach("Sea Side", "Region", 1)

        # A later world's key does not open the worlds before it.
        state = collect(world, ["World 4 Unlock"])
        assert state.can_reach("Big Island", "Region", 1)
        assert not state.can_reach("Desert Hill", "Region", 1)

        # All seven keys open everything, including Bowser's Castle.
        state = collect(world, SET_UNLOCKS)
        for region in ALL_WORLD_REGIONS:
            assert state.can_reach(region, "Region", 1)
        assert state.can_reach(GOAL_LOCATION, "Location", 1)

    def test_start_world_opens_from_the_start(self):
        # Start World 4: its world (Big Island) must be enterable with an
        # empty inventory, and its key is left out of the pool.
        multiworld, world = self._setup(
            {"world_travel": "gated", "unlock_mode": "set", "start_world": 4})
        assert world.start_world == 4

        state = collect(world, [])
        assert state.can_reach("Big Island", "Region", 1)
        for region in ("Grass Land", "Desert Hill", "Sea Side", "The Sky",
                       "Iced Land", "Pipe Maze", "Bowser's Castle"):
            assert not state.can_reach(region, "Region", 1)

        pool_names = [item.name for item in multiworld.itempool]
        assert pool_names.count("World 4 Unlock") == 0
        for number in (1, 2, 3, 5, 6, 7, 8):
            assert pool_names.count(f"World {number} Unlock") == 1

    def test_start_world_flows_into_slot_data(self):
        # The patcher and client need the start world to spawn Mario on the
        # right map screen, so slot_data must carry it.
        _, world = self._setup(
            {"world_travel": "gated", "unlock_mode": "set", "start_world": 4})
        slot_data = world.fill_slot_data()
        assert slot_data["unlock_mode"] == "set"
        assert slot_data["start_world"] == 4

    def test_bosses_required_is_ignored_in_set_mode(self):
        # Set mode prices every world at exactly its own key, so shrinking
        # bosses_required must not change any gate.
        multiworld, world = self._setup(
            {"world_travel": "gated", "unlock_mode": "set", "bosses_required": 1})

        state = collect(world, ["World 8 Unlock"])
        assert state.can_reach("Bowser's Castle", "Region", 1)
        assert not state.can_reach("Desert Hill", "Region", 1)


class TestSma4ProgressiveUnlocks:
    """Gated travel + Progressive mode: each "World Unlock" copy opens the
    next world in map order (vanilla-style depth, capped by bosses_required)."""

    game = Sma4World.game

    def _setup(self, options):
        multiworld = setup_multiworld(Sma4World, options=options)
        return multiworld, multiworld.worlds[1]

    def test_copies_open_worlds_in_order(self):
        multiworld, world = self._setup(
            {"world_travel": "gated", "unlock_mode": "progressive"})
        assert world.unlock_mode == "progressive"

        # Zero copies: only world 1.
        state = collect(world, [])
        assert not state.can_reach("Desert Hill", "Region", 1)

        # Two copies open worlds 2 and 3, but not world 4.
        state = collect(world, ["World Unlock", "World Unlock"])
        assert state.can_reach("Sea Side", "Region", 1)
        assert not state.can_reach("Big Island", "Region", 1)

        # Seven copies open everything, including Bowser's Castle.
        state = collect(world, ["World Unlock"] * 7)
        for region in ALL_WORLD_REGIONS:
            assert state.can_reach(region, "Region", 1)
        assert state.can_reach(GOAL_LOCATION, "Location", 1)

    def test_bosses_required_caps_progressive_gates(self):
        # bosses_required=3 caps every gate at 3 keys, so three Koopalings'
        # worth of unlocks are enough to open the road to Bowser.
        multiworld, world = self._setup(
            {"world_travel": "gated", "unlock_mode": "progressive",
             "bosses_required": 3})

        state = collect(world, ["World Unlock"] * 3)
        assert state.can_reach("Bowser's Castle", "Region", 1)
        assert state.can_reach(GOAL_LOCATION, "Location", 1)

        state = collect(world, ["World Unlock"] * 2)
        assert not state.can_reach("Bowser's Castle", "Region", 1)

    def test_slot_data_reports_progressive_mode(self):
        _, world = self._setup(
            {"world_travel": "gated", "unlock_mode": "progressive"})
        slot_data = world.fill_slot_data()
        assert slot_data["unlock_mode"] == "progressive"
        assert slot_data["start_world"] == 1
