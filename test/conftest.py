"""Pytest bootstrap for the SMA4 apworld in this repository's split layout.

The sys.path bootstrap itself lives at the top of test/__init__.py, because
pytest imports the test package before any conftest inside it, and that
__init__ needs main/ on the path for its own framework imports.

This conftest adds what only tests need: it imports the sma4 package, which
registers Sma4World in AutoWorldRegister, and injects it into the network
data package that worlds/__init__ already built from main/worlds (SMA4 is
not inside main/worlds anymore, so the automatic build skips it - tests and
client code look the game up there, e.g. CommonClient's checksum check).
"""
import sma4  # noqa: E402  (registers the World class on import)
from worlds import AutoWorldRegister, network_data_package  # noqa: E402

_SMA4_GAME = sma4.Sma4World.game
if _SMA4_GAME not in network_data_package["games"]:
    network_data_package["games"][_SMA4_GAME] = (
        AutoWorldRegister.world_types[_SMA4_GAME].get_data_package_data())
