# Super Mario Advance 4 Setup Guide

## Required Software

- Archipelago (this fork)
- A legally obtained copy of **Super Mario Advance 4: Super Mario Bros. 3** (Game Boy
  Advance, USA serial AGB-AX4E). Both revisions are supported: Rev 0 (4 MiB) and
  Rev 1 (8 MiB, with the e-Reader level data).
- A GBA emulator supported by Archipelago (mGBA or BizHawk) for playing.

## Generating a Multiworld

1. Add each player's YAML file (see `examples/SMA4_player.yaml` in the standalone
   repository, or craft one following the options below).
2. Run `Generate.py` (or upload the YAMLs to the web host).

## Options

- `world_travel`: `open` (default) makes every world reachable from the start, like
  post-game travel, before beating the game. `gated` uses vanilla progression, where
  each world opens after the previous Koopaling falls.
- `bosses_required`: how many Magic Wands open the road to Bowser's Castle in
  World 8 (gated mode only, vanilla is 7).
- `ereader_levels`: when enabled, the e-Reader card levels (World-e) become checks,
  playable from the menu from the start.
- `filler_weights`: relative percentage of each filler item type (10 Coins,
  1-Up Mushroom, Starman, Music Box). Weights are relative and do not need to sum
  to 100; set a weight to 0 to remove that item.

## Game Progression

Clear stages to find checks. The goal is to defeat Bowser in Bowser's Castle in
World 8. Wands from the Koopalings gate world travel in `gated` mode; the Magic
Whistles, the Hammer, and flight power-ups matter for the special checks.

> Note: the in-game ROM hooks are still on the roadmap, so seeds cannot yet be
> patched onto a playable ROM.

## Connecting to Archipelago

The Archipelago client is included with the world. From your Archipelago source
checkout (with this world installed under `worlds/`):

