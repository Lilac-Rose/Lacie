"""
mmo/achievements.py — Achievement diary definitions for the idle MMO.

Three diaries, four tiers each (Easy → Medium → Hard → Elite).
Completing all tasks in a tier grants XP, gold, and optional item rewards.
"""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class AchievementTask:
    """
    type:
      "skill"    — skill at level `level`
      "activity" — activity `activity` done `count` times
      "item"     — have `quantity` of `item` in inventory (never consumed)
      "gold"     — have at least `gold` gold
    """
    type: str
    label: str
    skill: str = ""
    level: int = 0
    activity: str = ""
    count: int = 0
    item: str = ""
    quantity: int = 0
    gold: int = 0


@dataclass(frozen=True)
class DiaryTier:
    name: str  # "Easy" | "Medium" | "Hard" | "Elite"
    tasks: tuple[AchievementTask, ...]
    reward_xp: tuple[tuple[str, int], ...]
    reward_gold: int
    reward_items: tuple[tuple[str, int], ...] = ()


@dataclass(frozen=True)
class AchievementDiary:
    id: str
    name: str
    description: str
    emoji: str
    tiers: tuple[DiaryTier, DiaryTier, DiaryTier, DiaryTier]  # easy, medium, hard, elite


# ---------------------------------------------------------------------------
# Settler's Log
# ---------------------------------------------------------------------------

settlers_log = AchievementDiary(
    id="settlers_log",
    name="Settler's Log",
    description="Prove your worth to the settlement across all skills.",
    emoji="🏘️",
    tiers=(
        DiaryTier(
            name="Easy",
            tasks=(
                AchievementTask(
                    type="skill",
                    label="Reach level 10 Foraging",
                    skill="foraging",
                    level=10,
                ),
                AchievementTask(
                    type="skill",
                    label="Reach level 5 Angling",
                    skill="angling",
                    level=5,
                ),
                AchievementTask(
                    type="gold",
                    label="Have at least 100 gold",
                    gold=100,
                ),
            ),
            reward_xp=(("foraging", 200), ("angling", 200)),
            reward_gold=200,
        ),
        DiaryTier(
            name="Medium",
            tasks=(
                AchievementTask(
                    type="skill",
                    label="Reach level 25 Foraging",
                    skill="foraging",
                    level=25,
                ),
                AchievementTask(
                    type="skill",
                    label="Reach level 15 Smithing",
                    skill="smithing",
                    level=15,
                ),
                AchievementTask(
                    type="skill",
                    label="Reach level 10 Alchemy",
                    skill="alchemy",
                    level=10,
                ),
                AchievementTask(
                    type="gold",
                    label="Have at least 500 gold",
                    gold=500,
                ),
            ),
            reward_xp=(("foraging", 500), ("smithing", 500), ("alchemy", 500)),
            reward_gold=500,
        ),
        DiaryTier(
            name="Hard",
            tasks=(
                AchievementTask(
                    type="skill",
                    label="Reach level 45 Foraging",
                    skill="foraging",
                    level=45,
                ),
                AchievementTask(
                    type="skill",
                    label="Reach level 35 Smithing",
                    skill="smithing",
                    level=35,
                ),
                AchievementTask(
                    type="skill",
                    label="Reach level 30 Alchemy",
                    skill="alchemy",
                    level=30,
                ),
                AchievementTask(
                    type="gold",
                    label="Have at least 2000 gold",
                    gold=2000,
                ),
            ),
            reward_xp=(("foraging", 1000), ("smithing", 1000), ("alchemy", 1000)),
            reward_gold=1000,
        ),
        DiaryTier(
            name="Elite",
            tasks=(
                AchievementTask(
                    type="skill",
                    label="Reach level 65 Foraging",
                    skill="foraging",
                    level=65,
                ),
                AchievementTask(
                    type="skill",
                    label="Reach level 55 Smithing",
                    skill="smithing",
                    level=55,
                ),
                AchievementTask(
                    type="skill",
                    label="Reach level 55 Alchemy",
                    skill="alchemy",
                    level=55,
                ),
                AchievementTask(
                    type="gold",
                    label="Have at least 10,000 gold",
                    gold=10000,
                ),
            ),
            reward_xp=(("foraging", 2000), ("smithing", 2000), ("alchemy", 2000)),
            reward_gold=2500,
        ),
    ),
)

# ---------------------------------------------------------------------------
# Warrior's Record
# ---------------------------------------------------------------------------

warriors_record = AchievementDiary(
    id="warriors_record",
    name="Warrior's Record",
    description="Survive what the wilds throw at you.",
    emoji="⚔️",
    tiers=(
        DiaryTier(
            name="Easy",
            tasks=(
                AchievementTask(
                    type="skill",
                    label="Reach level 10 Swordplay",
                    skill="swordplay",
                    level=10,
                ),
                AchievementTask(
                    type="activity",
                    label="Skirmish the goblin camp 3 times",
                    activity="goblin_camp",
                    count=3,
                ),
                AchievementTask(
                    type="item",
                    label="Own a bronze sword",
                    item="bronze_sword",
                    quantity=1,
                ),
            ),
            reward_xp=(("swordplay", 300),),
            reward_gold=200,
        ),
        DiaryTier(
            name="Medium",
            tasks=(
                AchievementTask(
                    type="skill",
                    label="Reach level 25 Swordplay",
                    skill="swordplay",
                    level=25,
                ),
                AchievementTask(
                    type="skill",
                    label="Reach level 20 Guard",
                    skill="guard",
                    level=20,
                ),
                AchievementTask(
                    type="activity",
                    label="Engage the wolf pack 5 times",
                    activity="wolf_pack",
                    count=5,
                ),
                AchievementTask(
                    type="item",
                    label="Own an iron sword",
                    item="iron_sword",
                    quantity=1,
                ),
            ),
            reward_xp=(("swordplay", 600), ("guard", 600)),
            reward_gold=500,
        ),
        DiaryTier(
            name="Hard",
            tasks=(
                AchievementTask(
                    type="skill",
                    label="Reach level 45 Swordplay",
                    skill="swordplay",
                    level=45,
                ),
                AchievementTask(
                    type="skill",
                    label="Reach level 40 Guard",
                    skill="guard",
                    level=40,
                ),
                AchievementTask(
                    type="skill",
                    label="Reach level 30 Marksmanship",
                    skill="marksmanship",
                    level=30,
                ),
                AchievementTask(
                    type="activity",
                    label="Raid the bandit ruins 10 times",
                    activity="bandit_ruins",
                    count=10,
                ),
            ),
            reward_xp=(
                ("swordplay", 1200),
                ("guard", 1200),
                ("marksmanship", 1200),
            ),
            reward_gold=1000,
        ),
        DiaryTier(
            name="Elite",
            tasks=(
                AchievementTask(
                    type="skill",
                    label="Reach level 65 Swordplay",
                    skill="swordplay",
                    level=65,
                ),
                AchievementTask(
                    type="skill",
                    label="Reach level 60 Guard",
                    skill="guard",
                    level=60,
                ),
                AchievementTask(
                    type="skill",
                    label="Reach level 55 Marksmanship",
                    skill="marksmanship",
                    level=55,
                ),
                AchievementTask(
                    type="skill",
                    label="Reach level 50 Spellcraft",
                    skill="spellcraft",
                    level=50,
                ),
            ),
            reward_xp=(
                ("swordplay", 2500),
                ("guard", 2500),
                ("marksmanship", 2500),
                ("spellcraft", 2500),
            ),
            reward_gold=2500,
        ),
    ),
)

# ---------------------------------------------------------------------------
# Artisan's Compendium
# ---------------------------------------------------------------------------

artisans_compendium = AchievementDiary(
    id="artisans_compendium",
    name="Artisan's Compendium",
    description="Master the crafts that keep the settlement running.",
    emoji="⚒️",
    tiers=(
        DiaryTier(
            name="Easy",
            tasks=(
                AchievementTask(
                    type="skill",
                    label="Reach level 10 Smithing",
                    skill="smithing",
                    level=10,
                ),
                AchievementTask(
                    type="skill",
                    label="Reach level 5 Alchemy",
                    skill="alchemy",
                    level=5,
                ),
                AchievementTask(
                    type="item",
                    label="Have 10 bronze bars in inventory",
                    item="bronze_bar",
                    quantity=10,
                ),
            ),
            reward_xp=(("smithing", 300), ("alchemy", 300)),
            reward_gold=200,
        ),
        DiaryTier(
            name="Medium",
            tasks=(
                AchievementTask(
                    type="skill",
                    label="Reach level 25 Smithing",
                    skill="smithing",
                    level=25,
                ),
                AchievementTask(
                    type="skill",
                    label="Reach level 20 Alchemy",
                    skill="alchemy",
                    level=20,
                ),
                AchievementTask(
                    type="skill",
                    label="Reach level 10 Carpentry",
                    skill="carpentry",
                    level=10,
                ),
                AchievementTask(
                    type="activity",
                    label="Smelt iron 5 times",
                    activity="smelt_iron",
                    count=5,
                ),
            ),
            reward_xp=(("smithing", 600), ("alchemy", 600), ("carpentry", 600)),
            reward_gold=500,
        ),
        DiaryTier(
            name="Hard",
            tasks=(
                AchievementTask(
                    type="skill",
                    label="Reach level 45 Smithing",
                    skill="smithing",
                    level=45,
                ),
                AchievementTask(
                    type="skill",
                    label="Reach level 35 Alchemy",
                    skill="alchemy",
                    level=35,
                ),
                AchievementTask(
                    type="skill",
                    label="Reach level 30 Lore",
                    skill="lore",
                    level=30,
                ),
                AchievementTask(
                    type="skill",
                    label="Reach level 25 Carpentry",
                    skill="carpentry",
                    level=25,
                ),
            ),
            reward_xp=(
                ("smithing", 1200),
                ("alchemy", 1200),
                ("lore", 1200),
                ("carpentry", 1200),
            ),
            reward_gold=1000,
        ),
        DiaryTier(
            name="Elite",
            tasks=(
                AchievementTask(
                    type="skill",
                    label="Reach level 65 Smithing",
                    skill="smithing",
                    level=65,
                ),
                AchievementTask(
                    type="skill",
                    label="Reach level 55 Alchemy",
                    skill="alchemy",
                    level=55,
                ),
                AchievementTask(
                    type="skill",
                    label="Reach level 50 Lore",
                    skill="lore",
                    level=50,
                ),
                AchievementTask(
                    type="skill",
                    label="Reach level 45 Carpentry",
                    skill="carpentry",
                    level=45,
                ),
            ),
            reward_xp=(
                ("smithing", 2500),
                ("alchemy", 2500),
                ("lore", 2500),
                ("carpentry", 2500),
            ),
            reward_gold=2500,
        ),
    ),
)


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------

DIARIES: dict[str, AchievementDiary] = {
    d.id: d
    for d in (
        settlers_log,
        warriors_record,
        artisans_compendium,
    )
}
