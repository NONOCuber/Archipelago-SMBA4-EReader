"""BizHawk connector for Super Mario Advance 4.

This is the piece that makes the game playable through the shared BizHawk
Client (``worlds/_bizhawk``): the BizHawk Client attaches to a running
BizHawk emulator, and this class teaches it how to talk to SMA4.

Registration is automatic: the ``AutoBizHawkClientRegister`` metaclass runs
when this module is imported, adds ``.sma4`` to the patch files the BizHawk
Client can open, and stores this handler for GBA. Importing it from
``sma4/__init__.py`` is therefore all that is needed to plug the game in.

How a session works:

1. Open a ``.sma4`` in the BizHawk Client: the framework applies the patch
   container (which simply copies your base ROM - no code injection) and
   launches the game in BizHawk.
2. ``validate_rom`` reads the GBA header through the emulator and confirms
   the loaded ROM is SMA4.
3. ``set_auth`` is inherited from the shared client: with no slot name baked
   into a vanilla ROM, the player is prompted to type their slot name once.
4. ``game_watcher`` runs several times per second and reads the vanilla
   game's world-map state from IWRAM:
   - each world map's 14 object slots encode stage clear status, which maps
     to Archipelago location checks (``addresses.STAGE_MAP_SLOTS``);
   - the game completion flag is the goal signal;
   - received items are granted by writing item codes into Mario's map
     inventory (``addresses.INGAME_ITEM_CODES``).
"""
import typing

import worlds._bizhawk as bizhawk
from NetUtils import ClientStatus
from worlds._bizhawk.client import BizHawkClient

from . import addresses, items as items_module
from .locations import location_name_to_id

if typing.TYPE_CHECKING:
    from worlds._bizhawk.context import BizHawkClientContext

# AP item id -> item name, built once so the watcher can translate received
# items (which arrive as numeric ids) into in-game item codes.
ITEM_NAME_BY_ID: typing.Dict[int, str] = {
    item_id: name for name, item_id in items_module.item_name_to_id.items()
}


class Sma4BizHawkClient(BizHawkClient):
    """BizHawk Client handler for Super Mario Advance 4 (GBA)."""

    game = "Super Mario Advance 4"
    system = "GBA"
    patch_suffix = ".sma4"

    local_checked_locations: typing.Set[int]
    """Location ids already reported to the server, so checks are not re-sent."""

    item_grant_index: int
    """Index into ctx.items_received of the next item to grant in-game."""

    def __init__(self) -> None:
        super().__init__()
        self.local_checked_locations = set()
        self.item_grant_index = 0

    async def validate_rom(self, ctx: "BizHawkClientContext") -> bool:
        """Decide whether the ROM loaded in BizHawk is SMA4, and configure ctx."""
        try:
            # The 4-character game code at 0xAC identifies the release
            # (AX4E USA, AX4P PAL, AX4J Japan); anything else is not SMA4.
            # Works on the vanilla ROM: no patch marker is needed because the
            # integration reads the game's own memory structures.
            game_code_bytes = await bizhawk.read(
                ctx.bizhawk_ctx, [(addresses.GAME_CODE_OFFSET, 4, addresses.ROM_DOMAIN)])
        except bizhawk.RequestFailedError:
            return False  # Not connected yet; verify on the next pass.

        game_code = game_code_bytes[0].decode("ascii", errors="replace")
        if game_code not in addresses.SUPPORTED_GAME_CODES:
            return False

        # Found our game: tell the shared client how to talk to the server
        # for this session. items_handling 0b111 = receive all items (own
        # world, other worlds, starting inventory).
        ctx.game = self.game
        ctx.items_handling = 0b111
        ctx.want_slot_data = True
        ctx.watcher_timeout = 0.25
        return True

    async def game_watcher(self, ctx: "BizHawkClientContext") -> None:
        """One tick of emulator observation: checks, goal, and item grants."""
        from CommonClient import logger

        try:
            read_state = await bizhawk.read(ctx.bizhawk_ctx, [
                # All 8 world maps' object slots (stage clear status lives here).
                (addresses.MAP_OBJECT_SLOTS_ADDRESS,
                 addresses.MAP_OBJECT_SLOTS_SIZE, addresses.IWRAM_DOMAIN),
                # Game completion flag (goal signal).
                (addresses.GAME_COMPLETION_FLAG_ADDRESS, 1, addresses.IWRAM_DOMAIN),
                # Mario's inventory (written to grant items).
                (addresses.MARIO_INVENTORY_ADDRESS,
                 addresses.MARIO_INVENTORY_SIZE, addresses.IWRAM_DOMAIN),
            ])
        except bizhawk.RequestFailedError:
            return  # Emulator hiccup; retry on the next tick.

        map_slots = read_state[0]
        completion_flag = read_state[1][0]
        inventory = read_state[2]

        # Decode the map slots: a stage whose node holds the cleared value
        # counts as its check completed. Slots for locations that are not on
        # the map (whistle chests, wanderer rewards) are simply absent from
        # the table and cannot be detected by the vanilla game.
        checked: typing.Set[int] = set()
        for location_name, (world_index, slot_index) in addresses.STAGE_MAP_SLOTS.items():
            offset = world_index * addresses.SLOTS_PER_WORLD + slot_index
            if offset < len(map_slots) and map_slots[offset] == addresses.SLOT_CLEARED:
                location_id = location_name_to_id.get(location_name)
                if location_id is not None:
                    checked.add(location_id)

        # Report only the newly-cleared checks to the server.
        new_checks = checked - self.local_checked_locations
        if new_checks:
            await ctx.send_msgs([{"cmd": "LocationChecks", "locations": sorted(new_checks)}])
        self.local_checked_locations |= checked

        # Goal: the game's own completion flag flips when Bowser falls;
        # report it exactly once (the shared client re-sends after reconnects).
        if completion_flag != 0 and not ctx.finished_game:
            ctx.finished_game = True
            await ctx.send_msgs([
                {"cmd": "StatusUpdate", "status": ClientStatus.CLIENT_GOAL}])

        # Items: grant everything the server has sent since our last tick by
        # writing item codes into Mario's inventory. Duplicates and offline
        # batches are just more entries.
        await self._grant_items(ctx, inventory, logger)

    async def _grant_items(
        self, ctx: "BizHawkClientContext", inventory: bytes, logger: typing.Any
    ) -> None:
        """Write newly received items into Mario's map inventory."""
        pending = ctx.items_received[self.item_grant_index:]
        if not pending:
            return

        # Ap item id -> in-game inventory item code. Items with no in-game
        # representation (filler coins, World Unlock keys) are acknowledged
        # without a write: they are tracked server-side and by the client.
        grants: typing.List[int] = []
        for net_item in pending:
            name = ITEM_NAME_BY_ID.get(net_item.item)
            code = addresses.INGAME_ITEM_CODES.get(name) if name else None
            if code is not None:
                grants.append(code)
            else:
                logger.debug(
                    "SMA4: skipping in-game grant of item id %s (no in-game code)",
                    net_item.item)

        if grants:
            writes = []
            # Fill the first empty inventory slots; leftover items retry on
            # the next tick so a full inventory never drops a grant silently.
            # _next_free_slot skips already-taken slots, so grant N targets
            # the (N+1)-th empty slot of the tick's inventory snapshot.
            for offset, code in enumerate(grants):
                slot = self._next_free_slot(inventory, offset)
                if slot is None:
                    logger.warning(
                        "SMA4: Mario's inventory is full; %d item(s) will be "
                        "granted when space frees up.", len(grants) - offset)
                    break
                writes.append((
                    addresses.MARIO_INVENTORY_ADDRESS + slot,
                    [code],
                    addresses.IWRAM_DOMAIN,
                ))
                self.item_grant_index += 1
            if writes:
                try:
                    await bizhawk.write(ctx.bizhawk_ctx, writes)
                except bizhawk.RequestFailedError:
                    return  # Nothing was granted; the same items retry next tick.
        else:
            # Nothing grantable in this batch; still advance the index so the
            # queue drains (the server already counted these as received).
            self.item_grant_index += len(pending)

    @staticmethod
    def _next_free_slot(inventory: bytes, skip: int) -> typing.Optional[int]:
        """Index of the (skip+1)-th empty inventory slot, or None when full."""
        found = -1
        for index, byte in enumerate(inventory):
            if byte == 0x00:
                found += 1
                if found == skip:
                    return index
        return None
