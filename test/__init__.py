import pathlib
import sys
import warnings

# The repository is split into main/ (the Archipelago framework), sma4/ (the
# apworld), and test/ (this suite). main/ must be at the FRONT of sys.path
# before anything imports framework modules (settings, ModuleUpdate, Utils,
# worlds, ...), because this package's __init__ runs before any conftest.
# The front position also guarantees main/worlds (the complete worlds
# package) wins over the leftover worlds/ husk at the repo root.
_MAIN_DIR = str(pathlib.Path(__file__).parent.parent / "main")
if _MAIN_DIR in sys.path:
    sys.path.remove(_MAIN_DIR)
sys.path.insert(0, _MAIN_DIR)

import settings

warnings.simplefilter("always")
warnings.filterwarnings(action="ignore", category=DeprecationWarning, module="s2clientprotocol")
settings.no_gui = True
settings.skip_autosave = True

import ModuleUpdate

ModuleUpdate.update_ran = True  # don't upgrade

import Utils

file_path = pathlib.Path(__file__).parent.parent
# The Archipelago framework (Utils, worlds/, data/, ...) lives in the main/
# folder of this repository, so "local path" must point there, not at the
# repo root - tests resolve world folders and data files through it.
Utils.local_path.cached_path = file_path / "main"
Utils.user_path()  # initialize cached_path
