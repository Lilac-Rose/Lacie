"""
Skill definitions and XP/level calculations.

Level is always derived from XP using level_from_xp() — it is never stored.
Adding a new skill is just adding it to SKILLS. No DB changes needed.
"""

from dataclasses import dataclass

# OSRS XP formula. Each level requires progressively more XP.
# Level 1 = 0 XP, Level 99 = 13,034,431 XP.
_XP_TABLE: list[int] = [0]
for _lvl in range(1, 120):
    _points = int(_lvl + 300 * (2 ** (_lvl / 7)))
    _XP_TABLE.append(int(_XP_TABLE[-1] + _points / 4))

LEVEL_CAP = 120
OFFLINE_CAP_HOURS = 12  # Max hours of offline progress that will accumulate


def level_from_xp(xp: int) -> int:
    level = 1
    for i, threshold in enumerate(_XP_TABLE):
        if xp >= threshold:
            level = i + 1
        else:
            break
    return min(level, LEVEL_CAP)


def xp_for_level(level: int) -> int:
    if level <= 1:
        return 0
    return _XP_TABLE[level - 1]


def xp_to_next_level(xp: int) -> int:
    current = level_from_xp(xp)
    if current >= LEVEL_CAP:
        return 0
    return xp_for_level(current + 1) - xp


@dataclass(frozen=True)
class Skill:
    name: str         # Internal key, used in DB
    display: str      # Pretty name shown to players
    category: str     # 'combat', 'gathering', 'processing', 'support'
    description: str


SKILLS: dict[str, Skill] = {s.name: s for s in [
    # Combat
    Skill("endurance",    "Endurance",    "combat",     "Your maximum health and stamina."),
    Skill("swordplay",    "Swordplay",    "combat",     "Melee combat — accuracy and power combined."),
    Skill("guard",        "Guard",        "combat",     "Reduces damage taken in combat."),
    Skill("marksmanship", "Marksmanship", "combat",     "Accuracy and damage with ranged weapons."),
    Skill("spellcraft",   "Spellcraft",   "combat",     "Accuracy and damage with magic."),
    Skill("devotion",     "Devotion",     "combat",     "Unlocks passive boons and prayers."),

    # Gathering
    Skill("foraging",     "Foraging",     "gathering",  "Gather wood, plants, and wild resources."),
    Skill("prospecting",  "Prospecting",  "gathering",  "Mine ore and stone from the earth."),
    Skill("angling",      "Angling",      "gathering",  "Catch fish from rivers and sea."),
    Skill("trapping",     "Trapping",     "gathering",  "Hunt and trap wild creatures."),

    # Processing
    Skill("alchemy",      "Alchemy",      "processing", "Brew potions and cook food."),
    Skill("smithing",     "Smithing",     "processing", "Smelt ore and forge metal gear."),
    Skill("tailoring",    "Tailoring",    "processing", "Work leather, cloth, and gems."),
    Skill("carpentry",    "Carpentry",    "processing", "Shape wood into tools, bows, and furniture."),

    # Support
    Skill("expedition",   "Expedition",   "support",    "Unlocks new areas and faster travel."),
    Skill("commerce",     "Commerce",     "support",    "Better market prices and trading contacts."),
    Skill("contracts",    "Contracts",    "support",    "Take assigned bounties for bonus rewards."),
    Skill("lore",         "Lore",         "support",    "Deepen your knowledge of the world for bonus XP from events."),
]}

SKILL_NAMES = set(SKILLS.keys())

COMBAT_SKILLS = {"swordplay", "marksmanship", "spellcraft", "guard"}
# Endurance XP is awarded at this ratio whenever a combat skill earns XP
ENDURANCE_XP_RATIO = 4 / 3
GUARD_PASSIVE_RATIO = 0.25  # guard XP gained passively alongside offensive combat

# Starting XP — endurance begins at level 10 like OSRS hitpoints
STARTING_XP: dict[str, int] = {
    "endurance": xp_for_level(10),
}

CATEGORIES = ("combat", "gathering", "processing", "support")
