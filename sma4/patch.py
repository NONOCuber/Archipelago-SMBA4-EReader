"""Archipelago patch container for Super Mario Advance 4.

The generator produces a ``.sma4`` file that is a standard Archipelago
player container (``APProcedurePatch``): a zip holding an
``archipelago.json`` manifest plus this slot's payload (``sma4.json``).
Because SMA4's integration reads the vanilla game's memory instead of
injecting code, the patch procedure is empty - applying the patch simply
copies the player's own base ROM to the output ``.gba``, exactly as the
BizHawk Client expects (it applies the container, then runs the result).

The base ROM is never modified and never ships with the apworld: at apply
time the framework reads the path stored in host.yaml
(``sma4_options: rom_file``), which the player sets once from the launcher.
"""
import json
import os
from typing import Any, Dict

from settings import get_settings
from worlds.Files import APProcedurePatch

from .rom import PATCH_FORMAT_VERSION, build_patch

# Name of the payload file inside the .sma4 container.
PAYLOAD_NAME = "sma4.json"


def get_base_rom_as_bytes() -> bytes:
    """Load the player's base ROM from the path configured in host.yaml."""
    with open(get_settings().sma4_options.rom_file, "rb") as infile:
        return bytes(infile.read())


class Sma4ProcedurePatch(APProcedurePatch):
    """The .sma4 container: manifest + payload, applied over the base ROM.

    ``procedure`` is empty on purpose - the patched ROM is the untouched
    base ROM, because the client integrates through vanilla memory.
    """

    game = "Super Mario Advance 4"
    patch_file_ending = ".sma4"
    result_file_ending = ".gba"
    # Both USA revisions (Rev 0 4 MiB, Rev 1 8 MiB) are accepted, so no
    # single base checksum is asserted; the header is validated instead.
    hash = ""
    procedure = []

    @classmethod
    def get_source_data(cls) -> bytes:
        return get_base_rom_as_bytes()


def write_patch_file(world, output_directory: str) -> str:
    """Write the .sma4 container for this slot and return its path.

    Name follows AP conventions: P{player}_{name}_{seed}.sma4. The payload
    is everything a client needs without the multiworld: seed identity,
    option values, and the full item/location id tables.
    """
    payload = build_patch(world)
    patch = Sma4ProcedurePatch(
        player=world.player,
        player_name=world.multiworld.get_player_name(world.player),
    )
    patch.write_file(PAYLOAD_NAME, json.dumps(payload, indent=2, sort_keys=True).encode("utf-8"))
    path = os.path.join(
        output_directory,
        f"{world.multiworld.get_out_file_name_base(world.player)}{patch.patch_file_ending}",
    )
    patch.write(path)
    return path


def read_payload(path: str) -> Dict[str, Any]:
    """Read the sma4.json payload out of a .sma4 container."""
    patch = Sma4ProcedurePatch(path)
    patch.read()
    return json.loads(patch.get_file(PAYLOAD_NAME).decode("utf-8"))
