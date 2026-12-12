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
  post-game travel, before beating the game. `gated` locks the world menu behind
  World Unlock keys, styled by `unlock_mode`.
- `unlock_mode`: how keys work in `gated` travel. `set` (default) uses seven named
  keys, one per non-starting world ("World 1 Unlock", "World 2 Unlock", ...); a
  world only opens with its own key. `progressive` uses one repeating "World
  Unlock" item where each copy opens the next world in map order.
- `start_world`: the world Mario starts in (`gated` + `set` mode only, default 1).
  Its world menu entry is open from the start and its key is left out of the pool.
- `bosses_required`: with `progressive` unlocks, how many "World Unlock" copies
  open every remaining world (vanilla is 7). Ignored in `set` mode and `open`
  travel.
- `ereader_levels`: when enabled, the e-Reader card levels (World-e) become checks,
  playable from the menu from the start.
- `filler_weights`: relative percentage of each filler item type (10 Coins,
  1-Up Mushroom, Starman, Music Box). Weights are relative and do not need to sum
  to 100; set a weight to 0 to remove that item.

## Game Progression

Clear stages to find checks. The goal is to defeat Bowser in Bowser's Castle in
World 8. In `gated` travel, World Unlock keys gate the world menu (see
`unlock_mode` above); the Magic Whistles, the Hammer, and flight power-ups
matter for the special checks.

> Note: SMA4 needs no ROM code injection. The client watches the vanilla game's
> own world-map memory, so a `.sma4` patch simply wraps your ROM unmodified.
> Two details still need in-emulator confirmation before release: the exact map
> slot value for a cleared stage, and each world's map node order (see
> `sma4/addresses.py`, which documents both).

## Connecting to Archipelago

1. Set `sma4_options: rom_file` in your `host.yaml` to your legally obtained
   ROM (the launcher's host.yaml editor has a file picker for it).
2. Open your `.sma4` file with the **Archipelago BizHawk Client**. It copies
   your base ROM (unmodified) and launches it in BizHawk.
3. When prompted, type your slot name to link the client to your player.
4. Connect to the server (the patch remembers the address). Cleared stages
   are sent as checks automatically; items you receive appear in Mario's map
   inventory; beating Bowser finishes the game.

A standalone client is also included with the world for protocol testing, but
the BizHawk Client is the playable path.

