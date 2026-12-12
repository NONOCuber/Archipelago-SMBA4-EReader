import pathlib
import warnings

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
