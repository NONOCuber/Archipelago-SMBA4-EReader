"""Tests for the BizHawk connector (registration, memory protocol, watcher)."""
import asyncio
from types import SimpleNamespace

from worlds._bizhawk.client import AutoBizHawkClientRegister, component as bizhawk_component

import sma4  # noqa: F401  (importing the world registers the connector)
from sma4 import addresses, bizhawk_client, locations as locations_module


class TestBizHawkRegistration:
    def test_connector_registered_for_gba_sma4(self):
        # The metaclass stores one handler instance per (system, game) pair;
        # ours must be present for GBA under the exact game name the World
        # class and the server use.
        handlers = AutoBizHawkClientRegister.game_handlers.get(("GBA",), {})
        assert "Super Mario Advance 4" in handlers
        assert isinstance(handlers["Super Mario Advance 4"], bizhawk_client.Sma4BizHawkClient)

    def test_patch_suffix_registered_with_bizhawk_client(self):
        # The BizHawk Client decides which files it can open from its
        # Component's suffix list; ".sma4" must be among them so players can
        # double-click a patch file to launch into the right client.
        suffixes = bizhawk_component.file_identifier.suffixes
        assert ".sma4" in suffixes


class TestVanillaMemoryProtocol:
    """The address table must describe a coherent vanilla-memory protocol."""

    def test_core_addresses_are_set(self):
        # The vanilla-memory protocol needs the world-map slots, the
        # completion flag, and Mario's inventory to exist; the client cannot
        # observe the game without them.
        assert addresses.MAP_OBJECT_SLOTS_ADDRESS is not None
        assert addresses.GAME_COMPLETION_FLAG_ADDRESS is not None
        assert addresses.MARIO_INVENTORY_ADDRESS is not None
        assert addresses.WORLD_COUNT == 8
        assert addresses.MAP_OBJECT_SLOTS_SIZE == addresses.WORLD_COUNT * addresses.SLOTS_PER_WORLD

    def test_stage_slot_table_maps_registered_locations(self):
        # Every mapped stage must be a real registered check.
        for location_name in addresses.STAGE_MAP_SLOTS:
            assert location_name in locations_module.location_name_to_id

    def test_stage_slot_table_respects_world_bounds(self):
        # Slot indices stay inside the 8 x 14 map-slot array.
        for world_index, slot_index in addresses.STAGE_MAP_SLOTS.values():
            assert 0 <= world_index < addresses.WORLD_COUNT
            assert 0 <= slot_index < addresses.SLOTS_PER_WORLD

    def test_ingame_item_codes_are_real_items(self):
        # Every in-game item code must correspond to a defined AP item name.
        from sma4 import items as items_module
        for name in addresses.INGAME_ITEM_CODES:
            assert name in items_module.item_name_to_id


class TestGameWatcher:
    """The watcher loop against a fake emulator (bizhawk.read/write patched)."""

    @staticmethod
    def _fake_ctx(map_slots, completion=0, inventory=None, items_received=()):
        """A BizHawkClientContext stand-in plus a monkeypatched bizhawk module."""
        sent = []

        async def fake_send_msgs(msgs):
            sent.extend(msgs)

        ctx = SimpleNamespace(
            bizhawk_ctx=object(),
            finished_game=False,
            items_received=list(items_received),
            send_msgs=fake_send_msgs,
        )

        async def fake_read(bizhawk_ctx, reads):
            assert bizhawk_ctx is ctx.bizhawk_ctx
            out = []
            for offset, size, domain in reads:
                if domain == addresses.IWRAM_DOMAIN and offset == addresses.MAP_OBJECT_SLOTS_ADDRESS:
                    out.append(bytes(map_slots))
                elif offset == addresses.GAME_COMPLETION_FLAG_ADDRESS:
                    out.append(bytes([completion]))
                elif offset == addresses.MARIO_INVENTORY_ADDRESS:
                    out.append(bytes(inventory or [0] * addresses.MARIO_INVENTORY_SIZE))
                else:
                    raise AssertionError(f"unexpected read {offset:#x} {domain}")
            return out

        writes = []

        async def fake_write(bizhawk_ctx, pending):
            writes.extend(pending)

        return ctx, sent, writes, fake_read, fake_write

    def test_cleared_map_slots_become_location_checks(self):
        import worlds._bizhawk as bizhawk

        handler = bizhawk_client.Sma4BizHawkClient()
        # Mark World 1's first mapped stage (slot 1) as cleared.
        slots = [0] * addresses.MAP_OBJECT_SLOTS_SIZE
        world_index, slot_index = addresses.STAGE_MAP_SLOTS["1-1 - Clear"]
        slots[world_index * addresses.SLOTS_PER_WORLD + slot_index] = addresses.SLOT_CLEARED
        ctx, sent, _writes, fake_read, fake_write = self._fake_ctx(slots)
        original_read, original_write = bizhawk.read, bizhawk.write
        bizhawk.read, bizhawk.write = fake_read, fake_write
        try:
            asyncio.run(handler.game_watcher(ctx))
            checks = [msg for msg in sent if msg["cmd"] == "LocationChecks"]
            assert checks and checks[0]["locations"] == [
                locations_module.location_name_to_id["1-1 - Clear"]]
            # A second tick must not re-report the same check.
            sent.clear()
            asyncio.run(handler.game_watcher(ctx))
            assert not [msg for msg in sent if msg["cmd"] == "LocationChecks"]
        finally:
            bizhawk.read, bizhawk.write = original_read, original_write

    def test_completion_flag_reports_goal_once(self):
        import worlds._bizhawk as bizhawk

        handler = bizhawk_client.Sma4BizHawkClient()
        ctx, sent, _writes, fake_read, fake_write = self._fake_ctx(
            [0] * addresses.MAP_OBJECT_SLOTS_SIZE, completion=1)
        original_read, original_write = bizhawk.read, bizhawk.write
        bizhawk.read, bizhawk.write = fake_read, fake_write
        try:
            asyncio.run(handler.game_watcher(ctx))
            assert ctx.finished_game
            from NetUtils import ClientStatus
            statuses = [msg for msg in sent if msg["cmd"] == "StatusUpdate"]
            assert statuses and statuses[0]["status"] == ClientStatus.CLIENT_GOAL
            # A second tick must not re-report the goal.
            sent.clear()
            asyncio.run(handler.game_watcher(ctx))
            assert not [msg for msg in sent if msg["cmd"] == "StatusUpdate"]
        finally:
            bizhawk.read, bizhawk.write = original_read, original_write

    def test_received_items_written_to_inventory(self):
        import worlds._bizhawk as bizhawk
        from NetUtils import NetworkItem
        from sma4 import items as items_module

        handler = bizhawk_client.Sma4BizHawkClient()
        leaf_id = items_module.item_name_to_id["Super Leaf"]
        hammer_id = items_module.item_name_to_id["Hammer"]
        ctx, sent, writes, fake_read, fake_write = self._fake_ctx(
            [0] * addresses.MAP_OBJECT_SLOTS_SIZE,
            items_received=[NetworkItem(item=leaf_id, location=0, player=1, flags=0),
                            NetworkItem(item=hammer_id, location=0, player=1, flags=0)])
        original_read, original_write = bizhawk.read, bizhawk.write
        bizhawk.read, bizhawk.write = fake_read, fake_write
        try:
            asyncio.run(handler.game_watcher(ctx))
        finally:
            bizhawk.read, bizhawk.write = original_read, original_write
        # Both grants land in the first two empty inventory slots.
        grants = {offset: data[0] for offset, data, _domain in writes}
        assert grants[addresses.MARIO_INVENTORY_ADDRESS + 0] == \
            addresses.INGAME_ITEM_CODES["Super Leaf"]
        assert grants[addresses.MARIO_INVENTORY_ADDRESS + 1] == \
            addresses.INGAME_ITEM_CODES["Hammer"]
        assert handler.item_grant_index == 2

    def test_validate_rom_accepts_sma4_game_code(self):
        import worlds._bizhawk as bizhawk

        handler = bizhawk_client.Sma4BizHawkClient()
        ctx, _sent, _writes, _fake_read, _fake_write = self._fake_ctx([])

        async def fake_rom_read(bizhawk_ctx, reads):
            return [b"AX4E"]

        original_read = bizhawk.read
        bizhawk.read = fake_rom_read
        try:
            assert asyncio.run(handler.validate_rom(ctx))
        finally:
            bizhawk.read = original_read
        assert ctx.game == "Super Mario Advance 4"
        assert ctx.items_handling == 0b111
        assert ctx.want_slot_data is True
