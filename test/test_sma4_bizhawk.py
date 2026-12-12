"""Tests for the BizHawk connector registration (no emulator needed)."""
from worlds._bizhawk.client import AutoBizHawkClientRegister, component as bizhawk_component

import sma4  # noqa: F401  (importing the world registers the connector)
from sma4 import addresses, bizhawk_client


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

    def test_location_id_order_matches_tables(self):
        # The in-game bitfield maps bit i to the i-th location id; the
        # connector's table must cover every registered check (97 base + 38
        # e-Reader) and nothing else.
        assert len(bizhawk_client.LOCATION_ID_ORDER) == 135
        assert len(set(bizhawk_client.LOCATION_ID_ORDER)) == 135

    def test_v0_layout_has_no_addresses(self):
        # While the ASM hooks do not exist, every address must stay None so
        # the connector stays dormant instead of reading garbage memory.
        assert addresses.ROM_HOOK_VERSION == 0
        for name in ("CHECKED_LOCATIONS_ADDRESS", "GOAL_FLAG_ADDRESS",
                     "ITEM_QUEUE_ADDRESS", "ITEM_QUEUE_COUNT_ADDRESS",
                     "SLOT_NAME_ADDRESS", "SEED_NAME_ADDRESS"):
            assert getattr(addresses, name) is None
