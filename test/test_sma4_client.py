import asyncio
import os
import unittest

from NetUtils import ClientStatus, NetworkItem

from worlds.sma4 import addresses
from worlds.sma4 import client as sma4_client_module
from worlds.sma4.client import GameInterface, Sma4Context


class RecordingGameInterface(GameInterface):
    """A fake "game" for tests: instead of reading emulator memory it just
    returns whatever scenario the test sets up and records every granted item
    so assertions can check what the client would have given the player."""
    def __init__(self, *, game_open=True, checked=None, goal=False):
        self.game_open = game_open
        self.checked = set(checked or [])
        self.goal = goal
        self.granted = []

    def is_game_open(self):
        return self.game_open

    def read_checked_locations(self):
        return set(self.checked)

    def read_goal_complete(self):
        return self.goal

    def grant_item(self, item_id):
        self.granted.append(item_id)


class Sma4ClientTestBase(unittest.TestCase):
    """CommonContext starts a keep-alive task, so the context and every poll
    must run on a real event loop."""

    def setUp(self):
        self.loop = asyncio.new_event_loop()
        self.addCleanup(self._close_loop)

    def _close_loop(self):
        try:
            pending = asyncio.all_tasks(self.loop)
            for task in pending:
                task.cancel()
            self.loop.run_until_complete(
                asyncio.gather(*pending, return_exceptions=True))
        finally:
            self.loop.close()

    def async_run(self, coro):
        return self.loop.run_until_complete(coro)

    def make_ctx(self, interface, missing=()):
        # Builds a real client context wired to the fake game, with two test
        # hooks: `missing_locations` tells the client which checks the player
        # still needs, and `send_msgs` is replaced by a recorder so tests can
        # inspect exactly what would be sent to the server.
        sent = []

        async def create():
            ctx = Sma4Context(None, None)
            ctx.game_interface = interface
            ctx.missing_locations = set(missing)

            async def send_msgs(msgs):
                sent.append(msgs)

            ctx.send_msgs = send_msgs
            return ctx

        ctx = self.async_run(create())
        return ctx, sent

    def poll(self, ctx):
        return self.async_run(ctx.poll_game())

    def make_item(self, item):
        return NetworkItem(item=item, location=0, player=0, flags=0)

    def status_messages(self, sent):
        return [msgs[0] for msgs in sent if msgs[0]["cmd"] == "StatusUpdate"]


class TestSma4ClientLocationHandling(Sma4ClientTestBase):
    """Checks flow one way: game -> client -> server, only for new checks."""

    def test_poll_idle_without_game(self):
        # The game is not open, so a poll must do nothing at all.
        interface = RecordingGameInterface(game_open=False, checked={0xBE0000})
        ctx, sent = self.make_ctx(interface)
        self.poll(ctx)
        self.assertEqual(sent, [])
        self.assertEqual(ctx.known_checked_locations, set())

    def test_poll_sends_only_new_checks(self):
        # First poll reports checks 1 and 2; polling again without changes
        # must not re-send them; a new check (3) is reported by itself.
        interface = RecordingGameInterface(checked={1, 2})
        ctx, sent = self.make_ctx(interface, missing={1, 2, 3})
        self.poll(ctx)
        self.assertEqual(len(sent), 1)
        self.assertEqual(sent[0][0]["cmd"], "LocationChecks")
        self.assertEqual(sorted(sent[0][0]["locations"]), [1, 2])
        self.assertEqual(ctx.known_checked_locations, {1, 2})

        self.poll(ctx)
        self.assertEqual(len(sent), 1)

        interface.checked.add(3)
        self.poll(ctx)
        self.assertEqual(len(sent), 2)
        self.assertEqual(sent[1][0]["locations"], (3,))
        self.assertEqual(ctx.known_checked_locations, {1, 2, 3})

    def test_offline_checks_sent_on_next_poll(self):
        # Checks made while the game was closed are caught up on the next
        # poll, because the game reports its full checked set every tick.
        interface = RecordingGameInterface(checked=set())
        ctx, sent = self.make_ctx(interface, missing={10, 11, 12})
        self.poll(ctx)
        self.assertEqual(sent, [])
        interface.checked.update({10, 11})
        self.poll(ctx)
        self.assertEqual(sorted(sent[0][0]["locations"]), [10, 11])


class TestSma4ClientItemHandling(Sma4ClientTestBase):
    """Items flow the other way: server -> client -> game, granted exactly once."""

    def test_items_granted_in_order(self):
        # Two received items are granted in server order, and a second poll
        # with no new items grants nothing again.
        interface = RecordingGameInterface()
        ctx, _ = self.make_ctx(interface)
        ctx.items_received = [self.make_item(7), self.make_item(8)]
        self.poll(ctx)
        self.assertEqual(interface.granted, [7, 8])
        self.assertEqual(ctx.item_grant_index, 2)
        self.poll(ctx)
        self.assertEqual(interface.granted, [7, 8])

    def test_duplicate_items_granted_again(self):
        # The same item id twice is two separate grants (the game may allow
        # duplicates like two extra hearts); the index-based loop handles this.
        interface = RecordingGameInterface()
        ctx, _ = self.make_ctx(interface)
        ctx.items_received = [self.make_item(7), self.make_item(7)]
        self.poll(ctx)
        self.assertEqual(interface.granted, [7, 7])

    def test_grant_index_resets_when_items_received_empties(self):
        # A fresh server connection clears items_received; the client must
        # rewind its index so the server's full resend is granted again.
        interface = RecordingGameInterface()
        ctx, _ = self.make_ctx(interface)
        ctx.items_received = [self.make_item(7)]
        self.poll(ctx)
        self.assertEqual(ctx.item_grant_index, 1)
        ctx.items_received = []
        self.poll(ctx)
        self.assertEqual(ctx.item_grant_index, 0)
        ctx.items_received = [self.make_item(9)]
        self.poll(ctx)
        self.assertEqual(interface.granted, [7, 9])

    def test_late_items_granted_after_reconnect(self):
        # An item that arrives after earlier ones was still granted is queued
        # in order; only the new tail of the list is granted on the next poll.
        interface = RecordingGameInterface()
        ctx, _ = self.make_ctx(interface)
        ctx.items_received = [self.make_item(1)]
        self.poll(ctx)
        ctx.items_received.append(self.make_item(2))
        self.poll(ctx)
        self.assertEqual(interface.granted, [1, 2])


class TestSma4ClientGoal(Sma4ClientTestBase):
    """The client tells the server the player finished, exactly once."""

    def test_goal_sends_status_once(self):
        # The goal flag is set: one CLIENT_GOAL status goes out, and further
        # polls must not repeat it (the server re-sends it itself on reconnect).
        interface = RecordingGameInterface(goal=True)
        ctx, sent = self.make_ctx(interface)
        self.poll(ctx)
        self.assertTrue(ctx.finished_game)
        self.assertEqual(len(self.status_messages(sent)), 1)
        self.assertEqual(self.status_messages(sent)[0]["status"],
                         ClientStatus.CLIENT_GOAL)

        self.poll(ctx)
        self.assertEqual(len(self.status_messages(sent)), 1)

    def test_no_goal_when_flag_clear(self):
        # No goal flag in game memory means no finish is ever reported.
        interface = RecordingGameInterface(goal=False)
        ctx, sent = self.make_ctx(interface)
        self.poll(ctx)
        self.assertFalse(ctx.finished_game)
        self.assertEqual(self.status_messages(sent), [])


class TestSma4ClientAddresses(unittest.TestCase):
    """Guards against a half-updated ROM hook layout."""

    def test_hook_version_matches_address_state(self):
        # Version 0 means "no hooks yet", so every address must still be None;
        # any other version means the ASM hooks exist, so none may be None.
        # This keeps addresses.py and client.py from drifting apart.
        names = ("CHECKED_LOCATIONS_ADDRESS", "GOAL_FLAG_ADDRESS",
                 "ITEM_QUEUE_ADDRESS", "ITEM_QUEUE_COUNT_ADDRESS")
        if addresses.ROM_HOOK_VERSION == 0:
            for name in names:
                self.assertIsNone(getattr(addresses, name))
        else:
            for name in names:
                self.assertIsNotNone(getattr(addresses, name))

    def test_game_interface_contract(self):
        # The abstract base must report "nothing open, nothing new" so code
        # can safely call it before an emulator backend is attached.
        base = GameInterface()
        self.assertFalse(base.is_game_open())
        self.assertEqual(base.read_checked_locations(), set())
        self.assertFalse(base.read_goal_complete())


class TestSma4ClientLogo(unittest.TestCase):
    """The client window ships its own icon next to client.py."""

    def test_logo_file_exists_and_is_png(self):
        # The GUI points Kivy at logo.png beside client.py; verify it is
        # really there and is a valid PNG (starts with the PNG signature).
        path = os.path.join(os.path.dirname(sma4_client_module.__file__), "logo.png")
        self.assertTrue(os.path.exists(path), "logo.png is missing from worlds/sma4")
        with open(path, "rb") as handle:
            self.assertEqual(handle.read(8), b"\x89PNG\r\n\x1a\n")
