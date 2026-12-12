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

> Note: the in-game ROM hooks are still on the roadmap, so seeds cannot yet be
> patched onto a playable ROM.

## Connecting to Archipelago

The Archipelago client is included with the world. From your Archipelago source
checkout (with this world installed under `worlds/`):

