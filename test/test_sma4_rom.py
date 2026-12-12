"""ROM/patch layer tests, run against a synthetic GBA image (no game ROM needed)."""
import json
import os
import tempfile

import pytest
from test.bases import WorldTestBase

from worlds.sma4.rom import (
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
    write_patch_file,
)


def make_rom(size=4 * 1024 * 1024, game_code=b"AX4E", version=0, good_checksum=True):
    rom = bytearray(b"\x00" * size)
    rom[0] = 0xEA
    rom[HEADER_OFFSET:HEADER_OFFSET + 12] = b"SMARIOADV4".ljust(12, b"\x00")
    rom[GAME_CODE_OFFSET:GAME_CODE_OFFSET + 4] = game_code
    rom[HEADER_OFFSET + 18:HEADER_OFFSET + 20] = b"01"
    rom[0xB2] = 0x96
    rom[0xBC] = version
    checksum = 0
    for byte in rom[HEADER_OFFSET:CHECKSUM_OFFSET]:
        checksum = (checksum - byte) & 0xFF
    rom[CHECKSUM_OFFSET] = (checksum - 0x19) & 0xFF
    if not good_checksum:
        rom[CHECKSUM_OFFSET] ^= 0xFF
    return bytes(rom)


class TestRomInspection:
    def test_valid_rom_rev0(self):
        info = inspect_rom(make_rom())
        assert info.game_code == "AX4E"
        assert info.rom_size == 4 * 1024 * 1024
        assert info.version == 0
        assert info.checksum_ok
        assert len(info.sha256) == 64

    def test_valid_rom_rev1_8mb(self):
        info = inspect_rom(make_rom(size=8 * 1024 * 1024, version=1))
        assert info.rom_size == 8 * 1024 * 1024
        assert info.version == 1

    def test_rejects_non_gba(self):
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
    def test_apply_writes_absolute_offsets(self):
        rom = make_rom()
        patch = {
            "format_version": 1,
            "writes": {"0x10": "DEADBEEF"},
        }
        result = apply_patch(rom, patch)
        assert result[0x10:0x14] == bytes.fromhex("DEADBEEF")
        assert rom[0x10:0x14] == b"\x00" * 4

    def test_out_of_range_write_rejected(self):
        with pytest.raises(Sma4RomError):
            apply_patch(make_rom(), {"format_version": 1, "writes": {"0xFFFFFFF0": "00"}})

    def test_read_patch_rejects_bad_version(self, tmp_path):
        path = tmp_path / "bad.apsma4"
        path.write_text(json.dumps({"format_version": 999}), encoding="utf-8")
        with pytest.raises(Sma4RomError):
            read_patch(str(path))


class TestGeneratedOutput(WorldTestBase):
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
        assert patch["game"] == "Super Mario Advance 4"
        assert patch["player_name"] == world.multiworld.get_player_name(1)
        assert patch["options"]["bosses_required"] == 7
        assert patch["options"]["world_travel"] == "open"
        assert patch["options"]["ereader_levels"] is False
        assert patch["wand_gate_counts"] == [0] * 7
        assert len(patch["location_table"]) == 135
        assert len(patch["item_table"]) == 22
        assert patch["goal_location"] == "8-Bowser's Castle - Bowser"
        assert patch["writes"] == {}

        result = apply_patch(make_rom(), patch)
        assert len(result) == 4 * 1024 * 1024
