"""ROM/patch layer tests, run against a synthetic GBA image (no game ROM needed)."""
import json
import os
import tempfile
import zipfile

import pytest
from test.bases import WorldTestBase

from sma4.patch import write_patch_file
from sma4.rom import (
    CHECKSUM_OFFSET,
    GAME_CODE_OFFSET,
    HEADER_OFFSET,
    MIN_ROM_SIZE,
    PATCH_FILE_EXTENSION,
    SIZE_ALIGNMENT,
    Sma4RomError,
    apply_patch,
    inspect_rom,
    read_patch,
)


def make_rom(size=4 * 1024 * 1024, game_code=b"AX4E", version=0, good_checksum=True):
    """Build a synthetic GBA image that passes header validation: a fake but
    correctly-shaped cartridge header (entry branch, title, game code, fixed
    value, version, and a matching complement checksum), zero-filled body.
    Tests use this instead of a real game ROM so the suite runs anywhere."""
    rom = bytearray(b"\x00" * size)
    rom[0] = 0xEA  # ARM entry branch every real GBA ROM starts with
    rom[HEADER_OFFSET:HEADER_OFFSET + 12] = b"SMARIOADV4".ljust(12, b"\x00")
    rom[GAME_CODE_OFFSET:GAME_CODE_OFFSET + 4] = game_code
    rom[HEADER_OFFSET + 18:HEADER_OFFSET + 20] = b"01"
    rom[0xB2] = 0x96  # Nintendo's fixed header byte
    rom[0xBC] = version
    # Compute the same checksum inspect_rom will check, so the image is valid.
    checksum = 0
    for byte in rom[HEADER_OFFSET:CHECKSUM_OFFSET]:
        checksum = (checksum - byte) & 0xFF
    rom[CHECKSUM_OFFSET] = (checksum - 0x19) & 0xFF
    if not good_checksum:
        # Corrupt the checksum on purpose to test the corrupt-ROM rejection.
        rom[CHECKSUM_OFFSET] ^= 0xFF
    return bytes(rom)


class TestRomInspection:
    """The validator must accept both real USA revisions and reject every
    non-SMA4 file with a specific error."""

    def test_valid_rom_rev0(self):
        # The common 4 MiB Rev 0 cartridge dump passes with correct metadata.
        info = inspect_rom(make_rom())
        assert info.game_code == "AX4E"
        assert info.rom_size == 4 * 1024 * 1024
        assert info.version == 0
        assert info.checksum_ok
        assert len(info.sha256) == 64

    def test_valid_rom_rev1_8mb(self):
        # The 8 MiB Rev 1 dump (with the e-Reader expansion) also passes.
        info = inspect_rom(make_rom(size=8 * 1024 * 1024, version=1))
        assert info.rom_size == 8 * 1024 * 1024
        assert info.version == 1

    def test_rejects_non_gba(self):
        # An iNES header (emulator file format) is not a GBA image.
        with pytest.raises(Sma4RomError):
            inspect_rom(b"NES\x1a" + b"\x00" * 4096)

    def test_rejects_wrong_game_code(self):
        with pytest.raises(Sma4RomError):
            inspect_rom(make_rom(game_code=b"AGFJ"))

    def test_rejects_bad_checksum(self):
        with pytest.raises(Sma4RomError):
            inspect_rom(make_rom(good_checksum=False))

    def test_rejects_undersized_rom(self):
        with pytest.raises(Sma4RomError):
            inspect_rom(make_rom(size=MIN_ROM_SIZE // 2))

    def test_rejects_unaligned_size(self):
        with pytest.raises(Sma4RomError):
            inspect_rom(make_rom(size=4 * 1024 * 1024 + 1))


class TestPatchApplication:
    """Patching must be additive-on-a-copy: writes land in the output image
    and the caller's original ROM bytes stay untouched."""

    def test_apply_writes_absolute_offsets(self):
        rom = make_rom()
        patch = {
            "format_version": 1,
            "writes": {"0x10": "DEADBEEF"},
        }
        result = apply_patch(rom, patch)
        # The patched copy carries the write...
        assert result[0x10:0x14] == bytes.fromhex("DEADBEEF")
        # ...and the original ROM bytes are unchanged.
        assert rom[0x10:0x14] == b"\x00" * 4

    def test_out_of_range_write_rejected(self):
        # A write past the end of the image would silently corrupt memory
        # models, so it must raise instead of truncating or wrapping.
        with pytest.raises(Sma4RomError):
            apply_patch(make_rom(), {"format_version": 1, "writes": {"0xFFFFFFF0": "00"}})

    def test_read_patch_rejects_bad_version(self, tmp_path):
        # A patch written by a newer generator layout cannot be applied safely,
        # so reading it must fail rather than guess the format.
        path = tmp_path / "bad.sma4"
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("sma4.json", json.dumps({"format_version": 999}))
        with pytest.raises(Sma4RomError):
            read_patch(str(path))

    def test_read_patch_rejects_non_container(self, tmp_path):
        # A file without the payload member is not a SMA4 patch at all.
        path = tmp_path / "bad.sma4"
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("other.json", "{}")
        with pytest.raises(Sma4RomError):
            read_patch(str(path))


class TestGeneratedOutput(WorldTestBase):
    """End-to-end: generation must produce a .sma4 patch file whose contents
    fully describe the seed (tables, options, gates) and apply cleanly."""
    game = "Super Mario Advance 4"

    def test_generate_output_writes_patch(self):
        world = self.world
        with tempfile.TemporaryDirectory() as tmp_path:
            self._check_patch(world, tmp_path)

    def _check_patch(self, world, tmp_path):
        written = write_patch_file(world, str(tmp_path))
        assert written.endswith(PATCH_FILE_EXTENSION)
        assert os.path.exists(written)

        patch = read_patch(written)
        # The patch payload is self-contained: the client needs no other file
        # from the generator to know this player's tables and options.
        assert patch["game"] == "Super Mario Advance 4"
        assert patch["player_name"] == world.multiworld.get_player_name(1)
        assert patch["options"]["bosses_required"] == 7
        assert patch["options"]["world_travel"] == "open"
        assert patch["options"]["ereader_levels"] is False
        # Default travel is open, so the patch records the collapsed mode and
        # the vanilla start world.
        assert patch["unlock_mode"] == "open"
        assert patch["start_world"] == 1
        assert len(patch["location_table"]) == 135
        # 8 named unlock ids + 1 progressive + 3 whistles + 1 Hammer + 9
        # power-ups + 4 filler items.
        assert len(patch["item_table"]) == 24
        assert patch["goal_location"] == "8-Bowser's Castle - Bowser"
        assert patch["writes"] == {}

        result = apply_patch(make_rom(), patch)
        assert len(result) == 4 * 1024 * 1024
