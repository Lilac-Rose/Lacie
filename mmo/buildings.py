"""
Town building definitions and bonus helpers.

Six buildings exist in the settlement. Any faction can donate to any building
to rack up points. The faction with the most cumulative donation points on a
building controls it and receives that building's bonus.
"""

from __future__ import annotations
from dataclasses import dataclass, field

# Cumulative point thresholds for levels 1-5.
LEVEL_THRESHOLDS: tuple[int, ...] = (500, 2_000, 5_000, 10_000, 20_000)
MAX_LEVEL = len(LEVEL_THRESHOLDS)


@dataclass(frozen=True)
class Building:
    id: str
    name: str
    emoji: str
    description: str
    default_faction: str
    # item_id -> points awarded per one item donated
    accepts: dict[str, int]
    # Bonus fields (all scale linearly with building level)
    xp_skills: frozenset[str] = field(default_factory=frozenset)
    xp_per_level: float = 0.0        # e.g. 0.05 = +5% XP per level
    gold_per_level: float = 0.0      # e.g. 0.05 = +5% gold per level
    shop_rate_per_level: float = 0.0 # e.g. 0.02 = +2% NPC shop rate per level
    slots_per_level: int = 0         # extra market listing slots per level


BUILDINGS: dict[str, Building] = {b.id: b for b in [
    Building(
        id="barracks",
        name="Barracks",
        emoji="🛡️",
        description="Trains warriors. Boosts Swordplay and Guard XP for the controlling faction.",
        default_faction="thornwall",
        accepts={
            "bones":      2,
            "big_bones":  8,
            "hide":       5,
            "dragonhide": 40,
        },
        xp_skills=frozenset({"swordplay", "guard"}),
        xp_per_level=0.05,
    ),
    Building(
        id="arena",
        name="Arena",
        emoji="⚔️",
        description="A combat pit. Boosts gold drops from combat for the controlling faction.",
        default_faction="thornwall",
        accepts={
            "bronze_arrows":  1,
            "iron_arrows":    3,
            "steel_arrows":   7,
            "mithril_arrows": 20,
            "adamant_arrows": 55,
            "rune_arrows":    160,
        },
        gold_per_level=0.05,
    ),
    Building(
        id="forge",
        name="Forge",
        emoji="🔨",
        description="A master craftsman's workshop. Boosts Smithing and Carpentry XP.",
        default_faction="ashveil",
        accepts={
            "bronze_bar":  10,
            "iron_bar":    20,
            "steel_bar":   35,
            "mithril_bar": 95,
            "adamant_bar": 155,
            "rune_bar":    400,
        },
        xp_skills=frozenset({"smithing", "carpentry"}),
        xp_per_level=0.05,
    ),
    Building(
        id="library",
        name="Library",
        emoji="📚",
        description="A vault of arcane knowledge. Boosts Lore and Spellcraft XP.",
        default_faction="ashveil",
        accepts={
            "air_rune":       3,
            "fire_rune":      4,
            "earth_rune":     3,
            "water_rune":     3,
            "enchanted_cloth": 15,
        },
        xp_skills=frozenset({"lore", "spellcraft"}),
        xp_per_level=0.05,
    ),
    Building(
        id="market",
        name="Market",
        emoji="🏪",
        description="The settlement's main market. Improves NPC shop sell rates.",
        default_faction="dustroad",
        accepts={
            "logs":       1,
            "oak_logs":   3,
            "willow_logs": 7,
            "maple_logs": 14,
            "yew_logs":   32,
            "magic_logs": 80,
            "herbs":      5,
        },
        shop_rate_per_level=0.02,
    ),
    Building(
        id="trading_post",
        name="Trading Post",
        emoji="🏛️",
        description="A network of trade routes. Grants extra market listing slots.",
        default_faction="dustroad",
        accepts={
            "copper_ore":  3,
            "tin_ore":     3,
            "iron_ore":    8,
            "coal":        10,
            "gold_ore":    20,
            "mithril_ore": 35,
            "adamant_ore": 65,
            "rune_ore":    160,
        },
        slots_per_level=1,
    ),
]}


# ── Level helpers ──────────────────────────────────────────────────────────────

def points_to_level(points: int) -> int:
    """Return the level (0–5) for a given cumulative point total."""
    level = 0
    for threshold in LEVEL_THRESHOLDS:
        if points >= threshold:
            level += 1
        else:
            break
    return level


def progress_bar(points: int, level: int, width: int = 10) -> str:
    """Return a text progress bar toward the next level."""
    if level >= MAX_LEVEL:
        return "█" * width + " MAX"
    prev = LEVEL_THRESHOLDS[level - 1] if level > 0 else 0
    nxt = LEVEL_THRESHOLDS[level]
    filled = int((points - prev) / (nxt - prev) * width)
    filled = max(0, min(width, filled))
    return "█" * filled + "░" * (width - filled)


# ── DB query helpers ───────────────────────────────────────────────────────────

def _building_row(conn, building_id: str):
    return conn.execute(
        "SELECT level, controlling_faction, progress FROM town_buildings WHERE id = ?",
        (building_id,),
    ).fetchone()


def get_building_xp_bonus(conn, faction_id: str | None, skill: str) -> float:
    """Return additional XP multiplier for a skill from buildings (0.0 if none)."""
    if not faction_id:
        return 0.0
    total = 0.0
    for bdef in BUILDINGS.values():
        if bdef.xp_per_level <= 0 or skill not in bdef.xp_skills:
            continue
        row = _building_row(conn, bdef.id)
        if row and row["controlling_faction"] == faction_id and row["level"] > 0:
            total += bdef.xp_per_level * row["level"]
    return total


def get_building_gold_bonus(conn, faction_id: str | None) -> float:
    """Return gold multiplier bonus from the Arena (0.0 if no bonus)."""
    if not faction_id:
        return 0.0
    row = _building_row(conn, "arena")
    arena = BUILDINGS["arena"]
    if row and row["controlling_faction"] == faction_id and row["level"] > 0:
        return arena.gold_per_level * row["level"]
    return 0.0


def get_building_shop_bonus(conn, faction_id: str | None) -> float:
    """Return additional sell rate from the Market building (e.g. 0.04 = +4%)."""
    if not faction_id:
        return 0.0
    row = _building_row(conn, "market")
    mkt = BUILDINGS["market"]
    if row and row["controlling_faction"] == faction_id and row["level"] > 0:
        return mkt.shop_rate_per_level * row["level"]
    return 0.0


def get_building_slot_bonus(conn, faction_id: str | None) -> int:
    """Return extra market listing slots from the Trading Post."""
    if not faction_id:
        return 0
    row = _building_row(conn, "trading_post")
    tp = BUILDINGS["trading_post"]
    if row and row["controlling_faction"] == faction_id and row["level"] > 0:
        return tp.slots_per_level * row["level"]
    return 0


# ── Donation logic ─────────────────────────────────────────────────────────────

def process_donation(
    conn,
    uid: str,
    faction_id: str,
    building_id: str,
    item_id: str,
    qty: int,
) -> tuple[int, int, int, str | None]:
    """
    Record a donation and update building state.

    Returns (points_added, old_level, new_level, new_controlling_faction).
    Does NOT commit — caller is responsible.
    """
    bdef = BUILDINGS[building_id]
    pts_each = bdef.accepts[item_id]
    points_added = pts_each * qty

    conn.execute(
        """INSERT INTO building_donations (building_id, user_id, faction_id, points)
           VALUES (?, ?, ?, ?)""",
        (building_id, uid, faction_id, points_added),
    )

    # Update cumulative progress on the building row
    conn.execute(
        "UPDATE town_buildings SET progress = progress + ? WHERE id = ?",
        (points_added, building_id),
    )

    row = conn.execute(
        "SELECT level, controlling_faction, progress FROM town_buildings WHERE id = ?",
        (building_id,),
    ).fetchone()
    old_level = row["level"]
    new_progress = row["progress"]
    new_level = points_to_level(new_progress)

    # Recalculate controlling faction: whoever has the most total points wins
    faction_totals = conn.execute(
        """SELECT faction_id, SUM(points) AS total
           FROM building_donations WHERE building_id = ?
           GROUP BY faction_id ORDER BY total DESC""",
        (building_id,),
    ).fetchall()

    new_ctrl = row["controlling_faction"]
    if faction_totals:
        top = faction_totals[0]
        # Only flip control if one faction is strictly ahead
        if len(faction_totals) == 1 or top["total"] > faction_totals[1]["total"]:
            new_ctrl = top["faction_id"]

    conn.execute(
        "UPDATE town_buildings SET level = ?, controlling_faction = ? WHERE id = ?",
        (new_level, new_ctrl, building_id),
    )

    return points_added, old_level, new_level, new_ctrl
