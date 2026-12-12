"""Launcher integration so the SMA4 client shows up in the Archipelago Launcher.

Importing this module appends the Component to LauncherComponents.components;
the Launcher imports every world's components module to discover entries.
"""
from worlds.LauncherComponents import Component, Type, components, launch


def run_client(*args: str) -> None:
    """Start the client as a subprocess so it can run beside other clients.

    The import is deferred so simply loading the world package never imports
    the client's asyncio stack.
    """
    from .client import launch

    launch(*args)


# game_name links this component to webhost launch links for our game.
components.append(Component(
    "SMA4 Client",
    component_type=Type.CLIENT,
    func=run_client,
    game_name="Super Mario Advance 4",
))
