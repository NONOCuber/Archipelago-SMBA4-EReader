"""ROM handling and Archipelago patch-file output for Super Mario Advance 4.

The generator produces a JSON patch file with the ``.sma4`` extension describing the
seed: the check table (location -> AP location id), the option values the client needs,
and a list of byte writes to apply to the base ROM. ROM writes are empty in v0.1; the
ROM hooks section of the repository README describes the ASM work that will populate
them.

GBA ROM validation follows the cartridge header specification: entry instruction
(``0xEA``) at 0x00, game title at 0xA0, game code at 0xAC (``AX4E`` USA, ``AX4P`` PAL,
``AX4J`` Japan), fixed value 0x96 at 0xB2, and the header complement checksum at 0xBD.
Both released USA revisions are accepted (Rev 0 is a 4 MiB image, Rev 1 is 8 MiB after
the e-Reader expansion), so the size is only required to be a multiple of 32 KiB and at
least 1 MiB. Patch write offsets are absolute GBA ROM addresses (no iNES-style header
is skipped).

CLI:
    python -m sma4.rom inspect <patch.sma4>
    python -m sma4.rom apply <rom.gba> <patch.sma4> <output.gba>
"""
import argparse
import hashlib
import json
import os
import sys
from dataclasses import dataclass
from typing import Any, Dict, Tuple

from .data import GOAL_LOCATION
from .items import item_name_to_id
from .locations import location_name_to_id

# Patch format version; bump when the payload layout changes. Readers reject
# files with a version they do not understand.
PATCH_FORMAT_VERSION = 1
PATCH_FILE_EXTENSION = ".sma4"

# GBA cartridge header layout (offsets into the raw ROM image):
#   0x00 entry instruction, 0xA0 title, 0xAC game code, 0xB2 fixed value,
#   0xBC ROM version, 0xBD header complement checksum.
ENTRY_INSTRUCTION = 0xEA
HEADER_OFFSET = 0xA0
GAME_CODE_OFFSET = 0xAC
FIXED_VALUE_OFFSET = 0xB2
FIXED_VALUE = 0x96
VERSION_OFFSET = 0xBC
CHECKSUM_OFFSET = 0xBD
# USA, Europe, and Japan releases of SMA4 (game code is checked case-sensitively).
SUPPORTED_GAME_CODES = ("AX4E", "AX4P", "AX4J")
MIN_ROM_SIZE = 0x100000  # 1 MiB
SIZE_ALIGNMENT = 0x8000  # 32 KiB


class Sma4RomError(Exception):
    """Raised when a ROM file or patch file is not usable."""


@dataclass(frozen=True)
class RomInfo:
    """Summary of a validated ROM, printed by the inspect CLI command."""
    title: str
    game_code: str
    rom_size: int
    version: int
    checksum_ok: bool
    sha256: str


def _complement_checksum(rom: bytes) -> int:
    """The GBA header checksum: running two's-complement subtraction over the
    header bytes 0xA0-0xBC, minus 0x19, truncated to 8 bits."""
    # Nintendo computes this at the factory; every real cartridge matches it,
    # so a mismatch means a corrupt or badly-dumped file.
    checksum = 0
    for byte in rom[HEADER_OFFSET:CHECKSUM_OFFSET]:
        # & 0xFF keeps the running value inside one unsigned byte.
        checksum = (checksum - byte) & 0xFF
    return (checksum - 0x19) & 0xFF


def inspect_rom(rom: bytes) -> RomInfo:
    """Validate a GBA ROM image and return its header summary.

    Raises Sma4RomError with a specific message for each failure mode: not a
    GBA image, wrong size or alignment, wrong fixed value, wrong game code, or
    a corrupt header checksum.
    """
    # A real GBA ROM starts with the ARM branch instruction 0xEA.
    if len(rom) < 0x100 or rom[0] != ENTRY_INSTRUCTION:
        raise Sma4RomError("not a GBA ROM (missing 0xEA entry instruction at 0x00)")
    if len(rom) % SIZE_ALIGNMENT != 0:
        raise Sma4RomError(f"ROM size {len(rom)} is not a multiple of {SIZE_ALIGNMENT} bytes")
    if len(rom) < MIN_ROM_SIZE:
        raise Sma4RomError(f"ROM size {len(rom)} is too small for Super Mario Advance 4")
    if rom[FIXED_VALUE_OFFSET] != FIXED_VALUE:
        raise Sma4RomError(
            f"invalid GBA header fixed value 0x{rom[FIXED_VALUE_OFFSET]:02X} "
            f"(expected 0x{FIXED_VALUE:02X})"
        )
    # The 4-character game code identifies the release (region/revision).
    game_code = rom[GAME_CODE_OFFSET:GAME_CODE_OFFSET + 4].decode("ascii", errors="replace")
    if game_code not in SUPPORTED_GAME_CODES:
        raise Sma4RomError(
            f"unexpected game code {game_code!r} (expected one of {SUPPORTED_GAME_CODES})"
        )
    checksum_ok = _complement_checksum(rom) == rom[CHECKSUM_OFFSET]
    if not checksum_ok:
        raise Sma4RomError("GBA header complement checksum mismatch (corrupt ROM or bad dump)")
    title = rom[HEADER_OFFSET:GAME_CODE_OFFSET].decode("ascii", errors="replace").rstrip("\x00 ")
    return RomInfo(
        title=title,
        game_code=game_code,
        rom_size=len(rom),
        version=rom[VERSION_OFFSET],
        checksum_ok=checksum_ok,
        sha256=hashlib.sha256(rom).hexdigest(),
    )


def build_patch(world) -> Dict[str, Any]:
    """Build the patch payload for this slot. `world` is an instantiated Sma4World.

    The payload is everything a client/patcher needs without the multiworld:
    seed identity, option values, the effective unlock mode/start world, and
    the full item/location id tables. `writes` stays empty until the ROM hooks
    are implemented.
    """
    return {
        "format_version": PATCH_FORMAT_VERSION,
        "game": world.game,
        "seed": getattr(world.multiworld, "seed_name", str(world.multiworld.seed)),
        "player": world.player,
        "player_name": world.multiworld.get_player_name(world.player),
        "options": {
            "world_travel": world.options.world_travel.current_key,
            "bosses_required": int(world.options.bosses_required),
            "ereader_levels": bool(world.options.ereader_levels),
        },
        # The effective gating (open travel collapses set/progressive to
        # "open") and the starting world, so the patch can spawn Mario on the
        # right map screen and unlock exactly the worlds the logic allows.
        "unlock_mode": world.unlock_mode,
        "start_world": world.start_world,
        "item_table": dict(item_name_to_id),
        "location_table": dict(location_name_to_id),
        "goal_location": GOAL_LOCATION,
        "rom_hook_version": 0,
        "writes": {},
    }


def write_patch_file(world, output_directory: str) -> str:
    """Write the .sma4 file and return its path. Name follows AP conventions:
    P{player}_{name}_{seed}.{ext}."""
    patch = build_patch(world)
    base = f"P{world.player}_{patch['player_name']}_{patch['seed']}"
    path = os.path.join(output_directory, base + PATCH_FILE_EXTENSION)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(patch, handle, indent=2, sort_keys=True)
    return path


def read_patch(path: str) -> Dict[str, Any]:
    """Load a patch file, rejecting formats this code cannot safely apply."""
    with open(path, "r", encoding="utf-8") as handle:
        patch = json.load(handle)
    if int(patch.get("format_version", 0)) != PATCH_FORMAT_VERSION:
        raise Sma4RomError(
            f"unsupported patch format version {patch.get('format_version')} "
            f"(expected {PATCH_FORMAT_VERSION})"
        )
    return patch


def apply_patch(rom: bytes, patch: Dict[str, Any]) -> bytes:
    """Apply the `writes` section of a patch to ROM bytes and return the new image.

    Writes are given as {"<hex offset>": "<hex bytes>"} where the offset is an
    absolute GBA ROM address.
    """
    # Re-validate the base ROM before touching it.
    info = inspect_rom(rom)
    # Work on a copy: the caller's original ROM bytes are never modified, and
    # the patched result is returned as a brand-new image.
    out = bytearray(rom)
    for raw_offset, raw_bytes in patch.get("writes", {}).items():
        # Accept both hex strings ("1A2B") and integer offsets from JSON.
        offset = int(raw_offset, 16) if isinstance(raw_offset, str) else int(raw_offset)
        data = bytes.fromhex(raw_bytes) if isinstance(raw_bytes, str) else bytes(raw_bytes)
        start = offset
        end = start + len(data)
        # Refuse any write that would run past the edge of the image.
        if not (0 <= start < len(out)) or end > len(out):
            raise Sma4RomError(
                f"patch write at ROM offset 0x{offset:X} is out of range "
                f"(ROM is {info.rom_size} bytes)"
            )
        out[start:end] = data
    return bytes(out)


def main(argv: Tuple[str, ...] = tuple(sys.argv[1:])) -> int:
    """CLI entry: `inspect` summarizes a patch file, `apply` writes a patched ROM."""
    parser = argparse.ArgumentParser(prog="python -m sma4.rom")
    sub = parser.add_subparsers(dest="command", required=True)

    p_inspect = sub.add_parser("inspect", help="print a summary of a patch file")
    p_inspect.add_argument("patch")

    p_apply = sub.add_parser("apply", help="apply a patch file to a base ROM")
    p_apply.add_argument("rom")
    p_apply.add_argument("patch")
    p_apply.add_argument("output")

    args = parser.parse_args(list(argv))
    if args.command == "inspect":
        # Read-only summary: useful to check which player/seed a .sma4 is for
        # without applying anything.
        patch = read_patch(args.patch)
        print(f"game          : {patch['game']}")
        print(f"player        : {patch['player_name']} ({patch['player']})")
        print(f"seed          : {patch['seed']}")
        print(f"format version: {patch['format_version']}")
        print(f"options       : {patch['options']}")
        print(f"locations     : {len(patch['location_table'])}")
        print(f"rom writes    : {len(patch['writes'])}")
        return 0
    if args.command == "apply":
        # Load the player's own base ROM from disk (it is never modified - the
        # patched copy is written to the separate output path below).
        with open(args.rom, "rb") as handle:
            rom = handle.read()
        patch = read_patch(args.patch)
        result = apply_patch(rom, patch)
        # Write the new image to the output file the user chose.
        with open(args.output, "wb") as handle:
            handle.write(result)
        print(f"wrote {args.output} ({len(result)} bytes, "
              f"{len(patch.get('writes', {}))} writes applied)")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
