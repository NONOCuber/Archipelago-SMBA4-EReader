"""Archipelago client for Super Mario Advance 4.

Implements the Archipelago protocol layer required of every client:

* secure and unsecure websocket connections (via ``CommonClient``/``NetUtils``),
* automatic reconnection and keep-alive while playing,
* arbitrary host/port through the connect string, saved on reconnect,
* a status update when the player completes the goal,
* location checks sent as soon as they are observed in-game, including
  checks that happened while offline, and
* item handling that tolerates duplicates, extra copies, items without an
  attributed player or location, items received while offline, and index
  resync through ``CommonClient``'s ``ReceivedItems`` handling.

The in-game memory layer is provided by a :class:`GameInterface`. Until the
ROM ships its hooks (``worlds.sma4.addresses.ROM_HOOK_VERSION == 0``) a
stand-in interface is used that keeps the client idle but connected, so the
full protocol behavior can already be exercised. Emulator implementations
(BizHawk/mGBA) will plug in behind the same interface once the hook
addresses exist.
"""
import asyncio
import os
import typing

import CommonClient
from NetUtils import ClientStatus, NetworkItem

from . import addresses


class Sma4CommandProcessor(CommonClient.ClientCommandProcessor):
    """Console commands for the client; inherits /connect, /disconnect, etc."""

    def _cmd_sma4(self) -> bool:
        """Status of the client and of the ROM hooks it expects."""
        message = [f"Archipelago SMA4 client, rom_hook_version {addresses.ROM_HOOK_VERSION}."]
        if addresses.ROM_HOOK_VERSION == 0 or addresses.GOAL_FLAG_ADDRESS is None:
            # No hook layout defined yet, so there is nothing to attach to.
            message.append("No ROM hooks are available yet; the client is idle until the "
                           "hooked ROM exists.")
        elif self.ctx.game_interface.is_game_open():
            message.append("Game connected.")
        else:
            message.append("ROM hooks present; open Super Mario Advance 4 in the emulator "
                           "to connect.")
        self.output(" ".join(message))
        return True


class GameInterface:
    """Read/write bridge between the client and a running game.

    Subclasses implement the emulator-specific reads and writes; the client
    only relies on these four methods, which keeps the protocol layer
    testable and lets BizHawk/mGBA backends be added without touching it.
    """

    def is_game_open(self) -> bool:
        """Whether a hooked game is currently running and readable."""
        return False

    def read_checked_locations(self) -> typing.Set[int]:
        """Location ids flagged as checked by the game, including ones
        checked while the client was offline."""
        return set()

    def read_goal_complete(self) -> bool:
        """Whether the game reports the goal as completed."""
        return False

    def grant_item(self, item_id: int) -> None:
        """Give the item to the player in-game. May be called any number of
        times for the same id."""


class NullGameInterface(GameInterface):
    """Stand-in used while the ROM has no hooks (rom_hook_version 0).

    Everything reads as "not open / nothing new", so the client's event loop
    spins without touching memory; the warning fires once so a connected
    player knows items will not appear in-game yet.
    """

    def __init__(self) -> None:
        self._warned = False

    def grant_item(self, item_id: int) -> None:
        if not self._warned:
            CommonClient.logger.warning(
                "SMA4 ROM hooks are not implemented yet; received items cannot be "
                "delivered in-game. Locations and goal status still follow the "
                "Archipelago protocol.")
            self._warned = True


class Sma4Context(CommonClient.CommonContext):
    """One player's live connection: server link, game link, and item queue.

    CommonClient (the shared Archipelago client base) owns the server
    websocket, reconnection, and the console; this subclass only adds the
    game-specific observation loop in poll_game().
    """
    # Must match the World class's game string; the server only sends this
    # player's locations/items to a client with the same game name.
    game = "Super Mario Advance 4"
    command_processor = Sma4CommandProcessor
    # Bit flags telling the server which items to send us: bit 0 = own-world
    # items, bit 1 = items from other worlds' generations for us, bit 2 = our
    # starting inventory. 0b111 = everything, which a game client always wants.
    items_handling = 0b111
    """Receive all items: own world, other worlds, starting inventory."""

    def __init__(self, server_address: typing.Optional[str], password: typing.Optional[str]) -> None:
        super().__init__(server_address, password)
        # Swapped for an emulator-backed interface once ROM hooks exist.
        self.game_interface: GameInterface = NullGameInterface()
        # Index into items_received of the next item to grant in-game.
        self.item_grant_index = 0
        # Location ids already reported to the server, so checks are not sent twice.
        self.known_checked_locations: typing.Set[int] = set()

    async def poll_game(self) -> None:
        """One tick of game observation. Safe to call without a connection.

        Three duties per tick: report newly-checked locations, grant any
        items received since the last tick, and report goal completion.
        """
        if not self.game_interface.is_game_open():
            return
        # Locations: the game reports its full checked set every tick; diffing
        # against what we have already sent means offline checks (made while
        # disconnected) are caught up automatically on the next tick.
        current = self.game_interface.read_checked_locations()
        new = current - self.known_checked_locations
        if new:
            await self.check_locations(new)
        self.known_checked_locations |= current
        # Items: CommonClient keeps items_received a strictly ordered list.
        # Granting from item_grant_index onward handles duplicates (same id
        # twice), extra copies, items with no player/location, and items that
        # arrived while offline - all are just further entries in the list.
        # An empty list (fresh server connection resets it) rewinds the index
        # so a resend from the server is granted again in full.
        if not self.items_received:
            self.item_grant_index = 0
        for net_item in self.items_received[self.item_grant_index:]:
            self.game_interface.grant_item(net_item.item)
            self.item_grant_index += 1
        # Goal: send CLIENT_GOAL exactly once; CommonClient re-sends the status
        # itself after a reconnect while finished_game is set.
        if self.game_interface.read_goal_complete() and not self.finished_game:
            self.finished_game = True
            await self.send_msgs([{"cmd": "StatusUpdate", "status": ClientStatus.CLIENT_GOAL}])

    async def watch_game(self) -> None:
        """Background task: poll the game once per second until shutdown."""
        # Runs beside the server loop: one task talks to Archipelago, this one
        # talks to the game. exit_event is set when the user closes the client.
        while not self.exit_event.is_set():
            await self.poll_game()
            await asyncio.sleep(1)

    def make_gui(self) -> "type[CommonClient.kvui.GameManager]":
        """Kivy window class for the graphical client (kivy only, optional)."""
        from kvui import GameManager

        class Sma4Manager(GameManager):
            # Which loggers show as tabs in the client window.
            logging_pairs = [
                ("Client", "Archipelago"),
            ]
            base_title = "Archipelago Super Mario Advance 4 Client"

            def __init__(self, ctx) -> None:
                super().__init__(ctx)
                # Swap the default Archipelago icon for the SMA4 logo shipped
                # inside the apworld. An absolute path is required because
                # Kivy resolves relative paths against the current working
                # directory, not against this file's location.
                self.icon = os.path.join(os.path.dirname(__file__), "logo.png")

        return Sma4Manager


async def main() -> None:
    """Entry point: start the server connection loop and the game watcher, then
    run until the user quits. get_base_parser supplies --connect/--password; the
    server loop handles websockets (ws/wss), reconnects, and keep-alives."""
    CommonClient.logger.info("Starting Archipelago Super Mario Advance 4 client")
    parser = CommonClient.get_base_parser(
        description="Archipelago client for Super Mario Advance 4.")
    args = parser.parse_args()

    ctx = Sma4Context(args.connect, args.password)
    ctx.server_task = asyncio.create_task(CommonClient.server_loop(ctx), name="ServerLoop")
    if CommonClient.gui_enabled:
        ctx.run_gui()
    ctx.run_cli()
    watcher = asyncio.create_task(ctx.watch_game(), name="GameWatcher")

    # Block until the user closes the GUI/console (exit_event is set by shutdown).
    await ctx.exit_event.wait()
    watcher.cancel()
    await ctx.shutdown()


def launch(*args: str) -> None:
    """Launcher entry point (called by worlds.sma4.components)."""
    # Fix Windows console colors before anything logs; optional dependency.
    try:
        import colorama

        colorama.just_fix_windows_console()
    except ImportError:
        pass
    asyncio.run(main())
