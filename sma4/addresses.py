"""Memory addresses used by the SMA4 client to talk to the game.

The GBA ROM does not yet carry the ASM hooks the client reads through an
emulator interface, so every address is unset and ``ROM_HOOK_VERSION`` is 0.
When hooks land, bump ``ROM_HOOK_VERSION`` and fill in each address; the
client then wires a real game interface (BizHawk/mGBA) in place of the
stand-in in ``worlds.sma4.client``.
"""
from typing import Optional

ROM_HOOK_VERSION = 0
"""Version of the ROM hook layout the client expects. 0 means "no hooks yet"."""

# Read by the client every tick: bitfield/flag buffer of locations checked
# in-game. The client diffs this against what it has already reported, so it
# also serves as the offline-catch-up source.
CHECKED_LOCATIONS_ADDRESS: Optional[int] = None
"""Bitfield/flag buffer of locations checked in-game."""

CHECKED_LOCATIONS_SIZE = 16
"""Size in bytes of the checked-locations buffer."""

# Non-zero once the player has completed the goal; triggers CLIENT_GOAL.
GOAL_FLAG_ADDRESS: Optional[int] = None
"""Byte that is non-zero once the player has completed the goal."""

# Written by the client: ring buffer of item ids for the game's ASM hook to
# dequeue and grant to the player. Count tells the hook how many are pending.
ITEM_QUEUE_ADDRESS: Optional[int] = None
"""Ring buffer of item ids granted to the player, written by the client."""

ITEM_QUEUE_COUNT_ADDRESS: Optional[int] = None
"""Number of entries currently in the item queue."""

ITEM_QUEUE_CAPACITY = 32
"""Maximum number of items the in-game queue can hold; the client only
enqueues up to this many per tick and carries the rest over."""
