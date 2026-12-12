"""BizHawk connector for Super Mario Advance 4.

This is the piece that makes the game playable through the shared BizHawk
Client (``worlds/_bizhawk``): the BizHawk Client attaches to a running
BizHawk emulator, and this class teaches it how to talk to SMA4.

Registration is automatic: the ``AutoBizHawkClientRegister`` metaclass runs
when this module is imported, adds ``.sma4`` to the patch files the BizHawk
Client can open, and stores this handler for GBA. Importing it from
``sma4/__init__.py`` is therefore all that is needed to plug the game in.

How a session works once the ROM hooks exist (addresses filled in):

1. ``validate_rom`` reads the GBA header through the emulator and decides
   whether the loaded ROM is a patched SMA4 ROM for this game.
2. ``set_auth`` reads the slot name the patcher wrote into the ROM; the
   server uses it to link this connection to the right player.
3. ``game_watcher`` runs several times per second and does the same three
   jobs as the standalone client's ``poll_game``: report newly-checked
   locations, enqueue received items for the in-game hook to grant, and
   report goal completion - all through emulator memory reads/writes.

While ``addresses.ROM_HOOK_VERSION`` is 0 (the ASM hooks do not exist yet),
``validate_rom`` deliberately reports "not this game" after logging why:
connecting with nothing to read or write would only produce a silently idle
session. When the hooks land, filling in addresses.py activates this
connector with no code changes here.
"""
import typing

import worlds._bizhawk as bizhawk
from NetUtils import ClientStatus
from worlds._bizhawk.client import BizHawkClient

from . import addresses
from .locations import base_location_name_to_id, ereader_location_name_to_id

if typing.TYPE_CHECKING:
    from worlds._bizhawk.context import BizHawkClientContext


# Location ids in the same order the in-game bitfield uses: bit i set means
# the i-th location of the combined table (base checks, then e-Reader levels)
# has been cleared. Built here once so the watcher does not rebuild it per tick.
LOCATION_ID_ORDER: typing.List[int] = [
    *base_location_name_to_id.values(),
    *ereader_location_name_to_id.values(),
]


class Sma4BizHawkClient(BizHawkClient):
    """BizHawk Client handler for Super Mario Advance 4 (GBA)."""

    game = "Super Mario Advance 4"
    system = "GBA"
    patch_suffix = ".sma4"

    local_checked_locations: typing.Set[int]
    """Location ids already reported to the server, so checks are not re-sent."""

    local_goal: bool
    """Whether the goal flag has already been reported."""

    item_grant_index: int
    """Index into ctx.items_received of the next item to enqueue in-game."""

    def __init__(self) -> None:
        super().__init__()
        self.local_checked_locations = set()
        self.local_goal = False
        self.item_grant_index = 0

    async def validate_rom(self, ctx: "BizHawkClientContext") -> bool:
        """Decide whether the ROM loaded in BizHawk is ours, and configure ctx."""
        from CommonClient import logger

        if addresses.ROM_HOOK_VERSION == 0:
            logger.warning(
                "SMA4 ROM hooks are not implemented yet (rom_hook_version 0), so the "
                "BizHawk connector cannot attach. The connector will activate "
                "automatically once the hooked-ROM layout lands in sma4/addresses.py.")
            return False

        try:
            # The 4-character game code at 0xAC identifies the release
            # (AX4E USA, AX4P PAL, AX4J Japan); anything else is not SMA4.
            game_code_bytes = await bizhawk.read(
                ctx.bizhawk_ctx, [(addresses.GAME_CODE_OFFSET, 4, "ROM")])
        except bizhawk.RequestFailedError:
            return False  # Not connected yet; verify on the next pass.

        game_code = game_code_bytes[0].decode("ascii", errors="replace")
        if game_code not in ("AX4E", "AX4P", "AX4J"):
            return False

        # Found our game: tell the shared client how to talk to the server
        # for this session. items_handling 0b111 = receive all items (own
        # world, other worlds, starting inventory).
        ctx.game = self.game
        ctx.items_handling = 0b111
        ctx.want_slot_data = True
        ctx.watcher_timeout = 0.25
        return True

    async def set_auth(self, ctx: "BizHawkClientContext") -> None:
        """Read the slot name the patcher baked into the ROM as the auth."""
        if addresses.SLOT_NAME_ADDRESS is None:
            raise bizhawk.ConnectorError(
                "SLOT_NAME_ADDRESS is not set; the patched ROM layout is incomplete.")
        name_bytes = await bizhawk.read(
            ctx.bizhawk_ctx, [(addresses.SLOT_NAME_ADDRESS, addresses.SLOT_NAME_SIZE, "ROM")])
        ctx.auth = bytes(byte for byte in name_bytes[0] if byte != 0).decode("utf-8")

    async def game_watcher(self, ctx: "BizHawkClientContext") -> None:
        """One tick of emulator observation: checks, goal, and item queue."""
        from CommonClient import logger

        if addresses.ROM_HOOK_VERSION == 0 or addresses.CHECKED_LOCATIONS_ADDRESS is None:
            return

        try:
            reads = [
                # Full checked-locations bitfield, re-read every tick; diffing
                # against what we already sent also catches offline checks.
                (addresses.CHECKED_LOCATIONS_ADDRESS, addresses.CHECKED_LOCATIONS_SIZE, "EWRAM"),
            ]
            if addresses.GOAL_FLAG_ADDRESS is not None:
                reads.append((addresses.GOAL_FLAG_ADDRESS, 1, "EWRAM"))
            read_state = await bizhawk.read(ctx.bizhawk_ctx, reads)
        except bizhawk.RequestFailedError:
            return  # Emulator hiccup; retry on the next tick.

        # Decode the bitfield: bit (byte_index * 8 + bit_index) set means the
        # location at that table index was cleared in-game.
        checked: typing.Set[int] = set()
        for byte_index, byte in enumerate(read_state[0]):
            for bit_index in range(8):
                if byte & (1 << bit_index):
                    location_index = byte_index * 8 + bit_index
                    if location_index < len(LOCATION_ID_ORDER):
                        checked.add(LOCATION_ID_ORDER[location_index])

        # Report only the newly-cleared checks to the server.
        new_checks = checked - self.local_checked_locations
        if new_checks:
            await ctx.send_msgs([{"cmd": "LocationChecks", "locations": sorted(new_checks)}])
        self.local_checked_locations |= checked

        # Goal: the in-game flag flips when the player finishes; report it
        # exactly once (the shared client re-sends it after reconnects).
        if addresses.GOAL_FLAG_ADDRESS is not None and len(read_state) > 1:
            if read_state[1][0] != 0 and not ctx.finished_game:
                ctx.finished_game = True
                await ctx.send_msgs([
                    {"cmd": "StatusUpdate", "status": ClientStatus.CLIENT_GOAL}])

        # Items: everything the server has sent since our last tick gets
        # written into the in-game ring buffer for the ROM hook to dequeue
        # and grant. Duplicates and offline batches are just more entries.
        await self._enqueue_items(ctx)

    async def _enqueue_items(self, ctx: "BizHawkClientContext") -> None:
        """Write newly received item ids into the in-game item queue."""
        if addresses.ITEM_QUEUE_ADDRESS is None or addresses.ITEM_QUEUE_COUNT_ADDRESS is None:
            return
        pending = ctx.items_received[self.item_grant_index:]
        if not pending:
            return
        try:
            count_bytes = await bizhawk.read(
                ctx.bizhawk_ctx, [(addresses.ITEM_QUEUE_COUNT_ADDRESS, 1, "EWRAM")])
        except bizhawk.RequestFailedError:
            return
        current_count = count_bytes[0][0]

        writes = []
        for offset, net_item in enumerate(pending):
            # 16-bit little-endian id at the next ring-buffer slot; the hook
            # reads `count` entries and wraps using ITEM_QUEUE_CAPACITY.
            slot = (current_count + offset) % addresses.ITEM_QUEUE_CAPACITY
            item_id = net_item.item & 0xFFFF
            writes.append((
                addresses.ITEM_QUEUE_ADDRESS + slot * 2,
                list(item_id.to_bytes(2, "little")),
                "EWRAM",
            ))
        # Update the count last so the hook only sees complete entries.
        new_count = (current_count + len(pending)) & 0xFF
        writes.append((addresses.ITEM_QUEUE_COUNT_ADDRESS, [new_count], "EWRAM"))
        try:
            await bizhawk.write(ctx.bizhawk_ctx, writes)
        except bizhawk.RequestFailedError:
            return  # Nothing was granted; the same items retry next tick.
        self.item_grant_index += len(pending)
