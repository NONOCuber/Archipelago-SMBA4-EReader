"""Test bootstrap for this repository's split folder layout.

The repo is organized as three folders:
  main/  - the full Archipelago framework (moved out of the repo root)
  sma4/  - the Super Mario Advance 4 apworld (moved out of main/worlds/)
  test/  - the test suite, including the SMA4 test files

pytest imports this conftest before any test module, so it:
1. puts main/ at the FRONT of sys.path, so framework modules (BaseClasses,
   Fill, worlds, Utils, settings, ...) resolve to main/, while the root stays
   on the path for the test package itself and the sma4 package. The ordering
   also guarantees main/worlds (the complete worlds package) wins over the
   leftover worlds/ husk at the repo root, and that ``import test`` still
   finds this repo's test package (main/ has no test folder).
2. imports the sma4 package, which registers Sma4World in
   AutoWorldRegister, and injects it into the network data package that
   worlds/__init__ already built from main/worlds (SMA4 is not inside
   main/worlds anymore, so the automatic build skips it - clients and tests
   look the game up there, e.g. CommonClient's checksum check).
"""
import sys
from pathlib import Path

MAIN_DIR = str(Path(__file__).parent / "main")
if MAIN_DIR in sys.path:
    sys.path.remove(MAIN_DIR)
sys.path.insert(0, MAIN_DIR)

import sma4  # noqa: E402  (registers the World class on import)
from worlds import AutoWorldRegister, network_data_package  # noqa: E402

_SMA4_GAME = sma4.Sma4World.game
if _SMA4_GAME not in network_data_package["games"]:
    network_data_package["games"][_SMA4_GAME] = (
        AutoWorldRegister.world_types[_SMA4_GAME].get_data_package_data())
