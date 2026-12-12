"""Super Mario Advance 4: Super Mario Bros. 3 apworld for Archipelago.

This module defines the World subclass Archipelago calls during generation. The
pipeline is: generate_early (option math) -> create_regions (map + checks) ->
create_items (pool) -> set_rules (logic) -> pre_fill (Victory) ->
fill_slot_data (server payload) -> generate_output (.sma4 patch file).
"""
from typing import Dict, List

import settings
from BaseClasses import Item, ItemClassification, Location, Region, Tutorial
from worlds.AutoWorld import WebWorld, World

# Sub-modules, aliased so the World class can read the static tables without
# shadowing the World's own item_name_to_id / location_name_to_id attributes.
from . import items as items_module
from . import locations as locations_module
from . import patch as patch_module
from . import rom
from . import rules
from .data import GOAL_LOCATION, WORLDS
from .options import Sma4Options, option_groups as sma4_option_groups, option_presets as sma4_option_presets


class Sma4Settings(settings.Group):
    """Entries written to the host.yaml file (path to the player's base ROM).

    host.yaml is Archipelago's own config file; these settings tell the
    launcher where each player keeps their legally-obtained copy of the
    game, so no ROM is ever shipped with the apworld itself.
    """

    class Sma4RomFile(settings.UserFilePath):
        """File name of the Super Mario Advance 4 (USA) ROM"""
        # Text shown next to the file picker in the launcher's host.yaml editor.
        description = "Super Mario Advance 4 (USA) ROM File"
        # When the user picks their ROM, Archipelago copies it under this name
        # so later steps can find it without re-picking every time.
        copy_to = "Super Mario Advance 4 (USA).gba"

    # The actual host.yaml key: "sma4_options: rom_file: <path>". Defaults to
    # the copy_to name so a fresh install works without editing host.yaml first.
    rom_file: Sma4RomFile = Sma4RomFile(Sma4RomFile.copy_to)


class Sma4WebWorld(WebWorld):
    """Webhost integration: which docs and option grouping the options page shows."""

    # The setup guide shown on the game's webhost page. The last three
    # arguments are: the guide markdown file, its subfolder, and its authors.
    setup_en = Tutorial(
        "Multiworld Setup Guide",
        "A guide to playing Super Mario Advance 4: Super Mario Bros. 3 (GBA) with Archipelago.",
        "English",
        "setup_en.md",
        "setup/en",
        ["SMA4 Archipelago Team"],
    )
    # Every Tutorial listed here appears as a language link on the docs page.
    tutorials = [setup_en]
    option_groups = sma4_option_groups
    options_presets = sma4_option_presets


class Sma4World(World):
    """Super Mario Advance 4: Super Mario Bros. 3 (GBA): Bowser and the Koopalings
    have locked the Mushroom World's map behind World Unlock keys. Clear stages to
    find the keys, unlock your way across the world menu, and storm Bowser's Castle
    in World 8 to rescue Princess Toadstool."""

    # The exact game name; clients and the server match on this string.
    game = "Super Mario Advance 4"
    # The map is a hub (the Menu reaches every world directly, like the
    # in-game world-select menu), so declare the topology so the tracker
    # draws region connectivity.
    topology_present = True

    # Which key in host.yaml holds this game's settings block.
    settings_key = "sma4_options"
    settings: Sma4Settings

    # Which dataclass describes this game's YAML options, and the parsed
    # instance Archipelago fills in from the player's YAML file.
    options_dataclass = Sma4Options
    options: Sma4Options

    # Static id maps and hint groups; ids are what the server and clients use to
    # identify items/locations on the wire instead of names.
    item_name_to_id = items_module.item_name_to_id
    location_name_to_id = locations_module.location_name_to_id
    item_name_groups = items_module.item_name_groups
    location_name_groups = locations_module.location_name_groups

    web = Sma4WebWorld()

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        # The fields below are filled in by the generation steps that follow,
        # in order: generate_early, create_regions, create_items.
        # Effective world-unlock style: "open" (no keys), "set" (one named key
        # per world), or "progressive" (repeating keys). Open travel forces
        # "open" regardless of the unlock_mode option.
        self.unlock_mode: str = "open"
        # The world number Mario starts in. Only meaningful in set mode (the
        # option is set by generate_early there); other modes start in world 1.
        self.start_world: int = 1
        # Entrance objects for Menu -> world n, keyed by the target world name.
        self.world_entrances: Dict[str, object] = {}
        # Total checks for this slot; e-Reader levels add to it when enabled.
        self.location_count: int = 0

    def generate_early(self) -> None:
        """Runs before regions/items exist: resolve the effective unlock mode
        and start world from the player's options."""
        # Open travel means no keys at all, whatever the unlock mode says;
        # otherwise the YAML's set/progressive choice is used verbatim.
        self.unlock_mode = (
            "open" if self.options.world_travel == "open"
            else self.options.unlock_mode.current_key
        )
        # The start-world picker only exists in set mode (each non-start world
        # has its own key there, so the start choice matters); every other
        # mode begins in world 1 like vanilla.
        self.start_world = (
            int(self.options.start_world) if self.unlock_mode == "set" else 1
        )

    def create_regions(self) -> None:
        """Build the region graph: Menu as a hub with an entrance to each of
        the eight worlds, plus World-e.

        Regions are containers for the checks; entrances get their access rules
        later in set_rules, here we only wire up the graph.
        """
        # The origin region: the player always starts (and can return) here.
        menu = Region("Menu", self.player, self.multiworld)
        self.multiworld.regions.append(menu)

        # One region per Mushroom World, holding that world's checks. Regions are
        # appended (never assigned with =) so other games in the seed are untouched.
        world_regions: Dict[str, Region] = {}
        for world_data in WORLDS:
            region = Region(world_data.name, self.player, self.multiworld)
            for location_name in locations_module.locations_by_region[world_data.name]:
                region.locations.append(Location(
                    self.player,
                    location_name,
                    locations_module.location_name_to_id[location_name],
                    region,
                ))
            self.multiworld.regions.append(region)
            world_regions[world_data.name] = region

        # The world menu is a hub: from the Menu, Mario can pick any world he
        # has unlocked (matching SMA4's world-select map). Every Entrance is
        # kept so set_rules can gate "the door into world n" with its key.
        for world_data in WORLDS:
            self.world_entrances[world_data.name] = menu.connect(world_regions[world_data.name])

        # The 38 card levels are opt-in; when enabled they form their own region
        # reachable from the menu from the start (card levels need no progression,
        # so no entrance rule is needed - a plain connect() leaves it always open).
        if self.options.ereader_levels:
            world_e = Region(locations_module.EREADER_REGION, self.player, self.multiworld)
            for location_name in locations_module.ereader_location_name_to_id:
                world_e.locations.append(Location(
                    self.player,
                    location_name,
                    locations_module.ereader_location_name_to_id[location_name],
                    world_e,
                ))
            self.multiworld.regions.append(world_e)
            menu.connect(world_e)

        # Total checks for this slot; create_items sizes the pool from this.
        self.location_count = sum(
            len(region.locations)
            for region in self.multiworld.regions
            if region.player == self.player
        )

    def create_item(self, name: str) -> Item:
        """Create an item by name; also called by plando and other worlds' code."""
        # Look up how this item is classified: "progression" (unlocks checks),
        # "useful" (helps but unlocks nothing), or "filler" (does neither).
        # Unknown names fall back to filler classification so a typo'd plando
        # entry cannot crash generation.
        classification = ItemClassification[items_module.item_classification.get(name, "filler")]
        # The numeric id the server uses on the wire; None for special items
        # like Victory that never travel between players.
        item_id = self.item_name_to_id.get(name)
        return Item(name, classification, item_id, self.player)

    def get_filler_item_name(self) -> str:
        """Fallback filler used when Archipelago needs to top up the pool itself."""
        return "10 Coins"

    def create_items(self) -> None:
        """Build this player's item pool, sized to match the check count.

        The pool is: progression/useful items at their fixed counts, then filler
        distributed by the player's filler_weights until the pool is as large as
        the number of locations (minus the goal, which gets Victory in pre_fill).
        """
        filler_names = set(items_module.FILLER_ITEMS)
        pool = []
        # Step 1: add every progression/useful item at its fixed count from
        # item_counts (3 whistles, 1 Hammer, power-ups, ...). Unlock items are
        # added separately in step 2 because their count depends on the mode.
        # item_counts intentionally excludes filler so the filler split below
        # can use whatever slots remain.
        for name, count in items_module.item_counts.items():
            if name not in filler_names:
                pool.extend(self.create_item(name) for _ in range(count))

        # Step 2: the world keys. Open travel needs no keys. Set mode places
        # one named key per world except the start world (its map entry is
        # open from the start, so its key would be unusable). Progressive
        # mode places seven copies of the one repeating key: copies 1..7 open
        # worlds 2..8 in order.
        if self.unlock_mode == "progressive":
            pool.extend(
                self.create_item(items_module.PROGRESSIVE_UNLOCK_ITEM)
                for _ in range(items_module.UNLOCK_POOL_SIZE)
            )
        elif self.unlock_mode == "set":
            for world_data in WORLDS:
                if world_data.number != self.start_world:
                    pool.append(self.create_item(
                        items_module.UNLOCK_ITEMS[world_data.number - 1]))

        # Step 3: the pool must be exactly as large as the number of checks
        # (one item per check), so the remaining "filler" slots are split by
        # the player's filler_weights percentages. The goal location is
        # subtracted because it receives the Victory item in pre_fill instead.
        target_size = self.location_count - 1  # goal location holds Victory
        weights = dict(self.options.filler_weights)
        # FillerWeights.verify already rejects an all-zero config; this guard
        # covers programmatic World construction with an empty mapping.
        if sum(weights.values()) <= 0:
            weights = dict(items_module.DEFAULT_FILLER_WEIGHTS)
        # Largest-remainder split of the remaining slots by relative weight.
        # Example: 3 slots at 50/50 weights become 2 Coins + 1 1-Up, not 1.5+1.5.
        for name, count in items_module.filler_distribution(weights, target_size - len(pool)).items():
            pool.extend(self.create_item(name) for _ in range(count))

        # Trimming is a no-op when the math is exact; it keeps generation alive
        # instead of crashing if a future option ever skews the count by one.
        # The pool is NOT placed yet - it is handed to Archipelago, whose fill
        # algorithm shuffles the items across all players' checks later.
        self.multiworld.itempool.extend(pool[:target_size])

    def set_rules(self) -> None:
        """Attach logic: item-gated special checks, world-menu unlock gates,
        and the win condition."""
        player = self.player

        # Vanilla-hidden checks: the Fire Brother chest needs the Hammer to break
        # the rock, the World 1 Fortress chest needs flight to reach the ceiling,
        # and Ice Land 6-5 is only completable with a flight power-up.
        # An access_rule is a function Archipelago calls with the player's
        # current inventory; it returns True when the check may be reached.
        self.multiworld.get_location(
            "2-Fire Brother - Whistle Chest", player
        ).access_rule = rules.has_hammer(player)
        self.multiworld.get_location(
            "1-Fortress - Whistle Chest", player
        ).access_rule = rules.has_super_leaf(player)
        self.multiworld.get_location(
            "6-5 - Clear", player
        ).access_rule = rules.can_fly(player)

        # Gate each Menu -> world entrance so the world menu only lets Mario
        # enter worlds he has unlocked. Open mode adds no rules (every world
        # is enterable from the start). Set mode requires the world's own
        # named key, except for the start world whose entry is free.
        # Progressive mode requires a number of repeating keys equal to the
        # world's depth, capped by bosses_required (world 1 is always free:
        # 1 - 1 = 0 keys needed).
        for world_data in WORLDS:
            entrance = self.world_entrances[world_data.name]
            if self.unlock_mode == "set":
                if world_data.number != self.start_world:
                    entrance.access_rule = rules.has_world_unlock(
                        player, world_data.number)
            elif self.unlock_mode == "progressive":
                required = min(
                    world_data.number - 1, int(self.options.bosses_required))
                if required > 0:
                    entrance.access_rule = rules.has_progressive_unlocks(
                        player, required)

        # The player wins when the Victory item placed on Bowser is collected.
        # This lambda is what the server evaluates to decide "player finished";
        # the playthrough/fill machinery uses it to guarantee every seed is winnable.
        self.multiworld.completion_condition[player] = lambda state: state.has(
            "Victory", player
        )

    def pre_fill(self) -> None:
        """Lock Victory onto the goal check (Bowser) before the fill starts.

        Locked items are placed directly rather than put in the multiworld pool,
        as required by Archipelago's guidelines.
        """
        # The Victory item has no id (None) because it never travels the wire -
        # it lives only on this player's goal check and flips their completion
        # condition when collected.
        victory = Item("Victory", ItemClassification.progression, None, self.player)
        # place_locked_item pins Victory to Bowser's check before the shuffle,
        # so no other item can ever land there and the goal always exists.
        self.multiworld.get_location(GOAL_LOCATION, self.player).place_locked_item(victory)

    def fill_slot_data(self) -> Dict[str, object]:
        """Values delivered to the server and echoed to the client in the
        Connected packet: everything it needs to interpret game state."""
        # These values reach the client inside the "Connected" packet. The
        # client uses them to interpret what it sees in game memory; the patch
        # format version lets it refuse seeds it cannot understand.
        return {
            "world_travel": self.options.world_travel.current_key,
            # The effective unlock mode/start world (open travel collapses
            # every mode to "open"), so the client/patcher can mirror the
            # same world-menu gating the generator used.
            "unlock_mode": self.unlock_mode,
            "start_world": self.start_world,
            "bosses_required": int(self.options.bosses_required),
            "ereader_levels": bool(self.options.ereader_levels),
            "patch_format_version": rom.PATCH_FORMAT_VERSION,
        }

    def generate_output(self, output_directory: str) -> None:
        """Write the .sma4 container players distribute instead of a patched ROM."""
        patch_module.write_patch_file(self, output_directory)


# Importing the BizHawk connector registers it with the shared BizHawk Client
# (via its AutoBizHawkClientRegister metaclass) and adds ".sma4" to the patch
# files the BizHawk Client can open. The import runs at package import time,
# so simply installing this apworld plugs the game into the BizHawk Client.
from . import bizhawk_client  # noqa: E402,F401  (registration import)
