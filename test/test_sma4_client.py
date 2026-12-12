import asyncio
import unittest

from NetUtils import ClientStatus, NetworkItem

from worlds.sma4 import addresses
from worlds.sma4.client import GameInterface, Sma4Context


class RecordingGameInterface(GameInterface):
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
    def test_poll_idle_without_game(self):
        interface = RecordingGameInterface(game_open=False, checked={0xBE0000})
        ctx, sent = self.make_ctx(interface)
        self.poll(ctx)
        self.assertEqual(sent, [])
        self.assertEqual(ctx.known_checked_locations, set())

    def test_poll_sends_only_new_checks(self):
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
        interface = RecordingGameInterface(checked=set())
        ctx, sent = self.make_ctx(interface, missing={10, 11, 12})
        self.poll(ctx)
        self.assertEqual(sent, [])
        interface.checked.update({10, 11})
        self.poll(ctx)
        self.assertEqual(sorted(sent[0][0]["locations"]), [10, 11])


class TestSma4ClientItemHandling(Sma4ClientTestBase):
    def test_items_granted_in_order(self):
        interface = RecordingGameInterface()
        ctx, _ = self.make_ctx(interface)
        ctx.items_received = [self.make_item(7), self.make_item(8)]
        self.poll(ctx)
        self.assertEqual(interface.granted, [7, 8])
        self.assertEqual(ctx.item_grant_index, 2)
        self.poll(ctx)
        self.assertEqual(interface.granted, [7, 8])

    def test_duplicate_items_granted_again(self):
        interface = RecordingGameInterface()
        ctx, _ = self.make_ctx(interface)
        ctx.items_received = [self.make_item(7), self.make_item(7)]
        self.poll(ctx)
        self.assertEqual(interface.granted, [7, 7])

    def test_grant_index_resets_when_items_received_empties(self):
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
        interface = RecordingGameInterface()
        ctx, _ = self.make_ctx(interface)
        ctx.items_received = [self.make_item(1)]
        self.poll(ctx)
        ctx.items_received.append(self.make_item(2))
        self.poll(ctx)
        self.assertEqual(interface.granted, [1, 2])


class TestSma4ClientGoal(Sma4ClientTestBase):
    def test_goal_sends_status_once(self):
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
        interface = RecordingGameInterface(goal=False)
        ctx, sent = self.make_ctx(interface)
        self.poll(ctx)
        self.assertFalse(ctx.finished_game)
        self.assertEqual(self.status_messages(sent), [])


class TestSma4ClientAddresses(unittest.TestCase):
    def test_hook_version_matches_address_state(self):
        names = ("CHECKED_LOCATIONS_ADDRESS", "GOAL_FLAG_ADDRESS",
                 "ITEM_QUEUE_ADDRESS", "ITEM_QUEUE_COUNT_ADDRESS")
        if addresses.ROM_HOOK_VERSION == 0:
            for name in names:
                self.assertIsNone(getattr(addresses, name))
        else:
            for name in names:
                self.assertIsNotNone(getattr(addresses, name))

    def test_game_interface_contract(self):
        base = GameInterface()
        self.assertFalse(base.is_game_open())
        self.assertEqual(base.read_checked_locations(), set())
        self.assertFalse(base.read_goal_complete())
