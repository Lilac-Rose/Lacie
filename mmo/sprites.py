"""
Sprite resolution helpers.

Art doesn't exist yet — this module makes it easy to add sprites later
without touching any other code. When a sprite file exists on disk it's
returned as a discord.File ready to attach. When it doesn't, None is
returned and the caller renders without an image.

Folder layout (all PNG):
  mmo/assets/items/{item_id}.png
  mmo/assets/monsters/{monster_id}.png
  mmo/assets/portraits/{portrait_id}.png   (character portraits / origin art)
  mmo/assets/factions/{faction_id}.png
  mmo/assets/ui/{name}.png                 (icons, backgrounds, etc.)
"""

import discord
from pathlib import Path

ASSETS_DIR = Path(__file__).parent / "assets"


def _resolve(subdir: str, name: str) -> Path | None:
    path = ASSETS_DIR / subdir / f"{name}.png"
    return path if path.exists() else None


def item_sprite(item_id: str) -> discord.File | None:
    path = _resolve("items", item_id)
    return discord.File(path, filename=f"{item_id}.png") if path else None


def monster_sprite(monster_id: str) -> discord.File | None:
    path = _resolve("monsters", monster_id)
    return discord.File(path, filename=f"{monster_id}.png") if path else None


def portrait_sprite(portrait_id: str) -> discord.File | None:
    path = _resolve("portraits", portrait_id)
    return discord.File(path, filename=f"{portrait_id}.png") if path else None


def faction_sprite(faction_id: str) -> discord.File | None:
    path = _resolve("factions", faction_id)
    return discord.File(path, filename=f"{faction_id}.png") if path else None


def attach_thumbnail(embed: discord.Embed, file: discord.File | None) -> discord.File | None:
    """
    Set an embed thumbnail from a sprite file if one was found.
    Returns the file so the caller can pass it to send_message(file=...).

    Usage:
        f = attach_thumbnail(embed, item_sprite("iron_sword"))
        await interaction.response.send_message(embed=embed, file=f) if f else ...
        await interaction.response.send_message(embed=embed)
    """
    if file:
        embed.set_thumbnail(url=f"attachment://{file.filename}")
    return file
