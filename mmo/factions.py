"""
Faction definitions.

Three fixed factions compete for influence over the shared town.
Players join one faction permanently (per season, when seasons are added).
Each faction grants a 1.2x XP bonus to a set of skills.
"""

from dataclasses import dataclass, field

XP_BONUS_RATE = 1.2  # Multiplier applied to bonus skills


@dataclass(frozen=True)
class Faction:
    id: str
    name: str
    description: str
    bonus_skills: frozenset[str]       # Skills that get XP_BONUS_RATE
    town_buildings: tuple[str, ...]    # Buildings this faction can control
    color: int                         # Discord embed color (hex int)
    emoji: str


FACTIONS: dict[str, Faction] = {f.id: f for f in [
    Faction(
        id="thornwall",
        name="The Thornwall",
        description=(
            "Warriors and defenders who keep the settlement standing. "
            "Where others flee, the Thornwall holds the line."
        ),
        bonus_skills=frozenset({"swordplay", "marksmanship", "spellcraft", "guard"}),
        town_buildings=("barracks", "arena"),
        color=0xC0392B,  # Deep red
        emoji="⚔️",
    ),
    Faction(
        id="ashveil",
        name="The Ashveil",
        description=(
            "Scholars and craftspeople who believe the pen and the forge "
            "outlast any blade. Keepers of the settlement's history and craft."
        ),
        bonus_skills=frozenset({"smithing", "alchemy", "tailoring", "lore"}),
        town_buildings=("forge", "library"),
        color=0x8E44AD,  # Purple
        emoji="📖",
    ),
    Faction(
        id="dustroad",
        name="The Dustroad",
        description=(
            "Wanderers, scouts, and traders who keep the settlement supplied. "
            "They know every route and every price."
        ),
        bonus_skills=frozenset({"foraging", "prospecting", "angling", "trapping", "commerce"}),
        town_buildings=("market", "trading_post"),
        color=0xD4A017,  # Amber
        emoji="🧭",
    ),
]}


def get_xp_rate(faction_id: str | None, skill: str) -> float:
    """Return the XP multiplier for a player in a given faction training a skill."""
    if faction_id and faction_id in FACTIONS:
        if skill in FACTIONS[faction_id].bonus_skills:
            return XP_BONUS_RATE
    return 1.0
