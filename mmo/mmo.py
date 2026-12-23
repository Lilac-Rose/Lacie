"""
mmo.py — Main cog. Slash commands for the idle MMO.

Commands:
  /mmo start <name>         Create a character
  /mmo status               View your character and current activity
  /mmo train <skill> <action>  Set your idle activity
  /mmo collect              Collect offline progress
  /mmo stop                 Stop current activity
  /mmo skills               View all skill levels
  /mmo inventory            View carried items
"""

import json
import math
import random
from datetime import datetime, timezone, timedelta

import discord
from discord import app_commands
from discord.ext import commands, tasks

from utils.logger import get_logger
from .database import get_db, init_db
from .skills import SKILLS, SKILL_NAMES, STARTING_XP, OFFLINE_CAP_HOURS, COMBAT_SKILLS, ENDURANCE_XP_RATIO, GUARD_PASSIVE_RATIO, level_from_xp, xp_for_level, xp_to_next_level, LEVEL_CAP
from .items import ITEMS
from .activities import ACTIVITIES, BY_SKILL, Enemy
from .factions import FACTIONS, get_xp_rate
from .origins import ORIGINS, Origin
from .sprites import portrait_sprite, attach_thumbnail
from .flavor import get_flavor
from .recipes import RECIPES, BY_SKILL as RECIPES_BY_SKILL
from .quests import QUESTS, TIERS, TIER_EMOJI, TIER_COLOR
from .buildings import (
    BUILDINGS, LEVEL_THRESHOLDS, MAX_LEVEL, progress_bar, points_to_level,
    get_building_xp_bonus, get_building_gold_bonus,
    get_building_shop_bonus, get_building_slot_bonus,
    process_donation,
)
from .achievements import DIARIES

logger = get_logger(__name__)


MMO_COLOR = discord.Color.from_str("#8B6FAE")  # Soft purple

MARKET_MAX_LISTINGS = 6  # Max active listings per player at once
MARKET_BLOCKLIST = {"gold"}  # Items that cannot be listed on the market

_MARKET_CATEGORY_EMOJI = {
    "weapon":   "⚔️",
    "armour":   "🛡️",
    "material": "⚒️",
    "food":     "🍖",
    "tool":     "🔧",
    "misc":     "📦",
}
_MARKET_CATEGORY_LABEL = {
    "weapon":   "Weapons",
    "armour":   "Armour",
    "material": "Materials",
    "food":     "Food",
    "tool":     "Tools",
    "misc":     "Miscellaneous",
}
_MARKET_CATEGORY_ORDER = ("weapon", "armour", "material", "food", "tool", "misc")

CONTRACT_REFRESH_HOURS = 24
LOADOUT_MAX_SLOTS = 3

_CONTRACT_POOL: list[tuple] = [
    # (skill, item_id, base_qty, xp_per_item, gold_per_item)
    # Foraging
    ("foraging",    "logs",           80,  3,  0.5),
    ("foraging",    "oak_logs",       60,  5,  1.0),
    ("foraging",    "willow_logs",    50,  8,  1.5),
    ("foraging",    "maple_logs",     40, 12,  2.5),
    ("foraging",    "yew_logs",       30, 18,  4.0),
    ("foraging",    "magic_logs",     20, 28,  7.5),
    # Prospecting
    ("prospecting", "copper_ore",     80,  3,  0.6),
    ("prospecting", "iron_ore",       60,  5,  1.5),
    ("prospecting", "coal",           50,  7,  2.0),
    ("prospecting", "gold_ore",       40, 10,  4.0),
    ("prospecting", "mithril_ore",    30, 15,  7.0),
    ("prospecting", "adamant_ore",    20, 22, 12.0),
    ("prospecting", "rune_ore",       12, 35, 20.0),
    # Angling
    ("angling",     "raw_shrimp",    100,  2,  0.3),
    ("angling",     "raw_trout",      70,  5,  1.2),
    ("angling",     "raw_salmon",     60,  7,  2.0),
    ("angling",     "raw_tuna",       50, 10,  3.5),
    ("angling",     "raw_lobster",    40, 13,  6.0),
    ("angling",     "raw_swordfish",  30, 18,  8.5),
    ("angling",     "raw_shark",      20, 28, 15.0),
    # Trapping
    ("trapping",    "bones",          80,  3,  0.5),
    ("trapping",    "big_bones",      40,  7,  1.5),
    ("trapping",    "hide",           50,  5,  0.5),
    # Alchemy
    ("alchemy",     "shrimp",         80,  4,  0.5),
    ("alchemy",     "trout",          60,  7,  2.0),
    ("alchemy",     "lobster",        40, 13,  5.0),
    ("alchemy",     "swordfish",      25, 20,  9.0),
    ("alchemy",     "shark",          15, 32, 18.0),
    # Smithing (bars)
    ("smithing",    "bronze_bar",     60,  5,  1.5),
    ("smithing",    "iron_bar",       50,  8,  3.5),
    ("smithing",    "steel_bar",      40, 12,  6.5),
    ("smithing",    "mithril_bar",    30, 18, 17.5),
    ("smithing",    "adamant_bar",    20, 25, 28.0),
    ("smithing",    "rune_bar",       10, 40, 75.0),
    # Combat (gold drops)
    ("swordplay",   "gold",          200,  2,  0.0),
    ("swordplay",   "bones",          80,  3,  0.5),
    ("guard",       "gold",          150,  2,  0.0),
    ("marksmanship","gold",          150,  2,  0.0),
    # Spellcraft / Lore
    ("spellcraft",  "air_rune",       60,  5,  0.5),
    ("spellcraft",  "fire_rune",      50,  7,  0.8),
    ("lore",        "air_rune",       60,  5,  0.5),
    ("lore",        "enchanted_cloth",20, 15,  3.0),
    # Carpentry
    ("carpentry",   "bronze_arrows", 100,  2,  0.2),
    ("carpentry",   "iron_arrows",    80,  3,  0.5),
]


def _progress_bar(current: int, total: int, width: int = 10) -> str:
    filled = int(current / total * width) if total > 0 else 0
    return "█" * filled + "░" * (width - filled)


def _get_or_generate_contracts(conn, uid: str, skills: dict[str, int]) -> list:
    """Return active contracts from the last 24h, or generate a fresh board."""
    cutoff = (utcnow() - timedelta(hours=CONTRACT_REFRESH_HOURS)).isoformat()
    rows = conn.execute(
        "SELECT * FROM contracts WHERE user_id = ? AND issued_at > ? ORDER BY id",
        (uid, cutoff),
    ).fetchall()
    if rows:
        return list(rows)

    available = [e for e in _CONTRACT_POOL if level_from_xp(skills.get(e[0], 0)) >= 1]
    if not available:
        return []

    picks = random.sample(available, min(3, len(available)))
    issued = utcnow().isoformat()
    for skill, item_id, base_qty, xp_per_item, gold_per_item in picks:
        skill_level = level_from_xp(skills.get(skill, 0))
        scale = max(1, 1 + skill_level // 25)
        target_qty = int(base_qty * scale)
        reward_xp   = int(target_qty * xp_per_item)
        reward_gold = int(target_qty * gold_per_item)
        conn.execute(
            """INSERT INTO contracts (user_id, skill, item_id, target_qty, reward_xp, reward_gold, issued_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (uid, skill, item_id, target_qty, reward_xp, reward_gold, issued),
        )

    return conn.execute(
        "SELECT * FROM contracts WHERE user_id = ? AND issued_at > ? ORDER BY id",
        (uid, cutoff),
    ).fetchall()


def _tick_contracts(conn, uid: str, loot: dict[str, int]) -> list[dict]:
    """Update contract progress from newly gained loot. Returns completed contracts."""
    if not loot:
        return []
    contracts = conn.execute(
        "SELECT * FROM contracts WHERE user_id = ? AND completed = 0", (uid,)
    ).fetchall()
    completed = []
    for c in contracts:
        gained = loot.get(c["item_id"], 0)
        if gained <= 0:
            continue
        new_progress = min(c["target_qty"], c["progress"] + gained)
        if new_progress >= c["target_qty"]:
            _add_xp(conn, uid, c["skill"], c["reward_xp"])
            _add_xp(conn, uid, "contracts", max(1, c["reward_xp"] // 5))
            if c["reward_gold"] > 0:
                _add_item(conn, uid, "gold", c["reward_gold"])
            conn.execute(
                "UPDATE contracts SET progress = ?, completed = 1 WHERE id = ?",
                (c["target_qty"], c["id"]),
            )
            completed.append({
                "item_id":    c["item_id"],
                "target_qty": c["target_qty"],
                "reward_xp":  c["reward_xp"],
                "reward_gold":c["reward_gold"],
                "skill":      c["skill"],
            })
        else:
            conn.execute("UPDATE contracts SET progress = ? WHERE id = ?", (new_progress, c["id"]))
    return completed


# ── Helpers ──────────────────────────────────────────────────────────────────

def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _get_player(conn, user_id: str):
    return conn.execute("SELECT * FROM players WHERE user_id = ?", (user_id,)).fetchone()


def _get_skills(conn, user_id: str) -> dict[str, int]:
    rows = conn.execute("SELECT skill, xp FROM player_skills WHERE user_id = ?", (user_id,)).fetchall()
    return {r["skill"]: r["xp"] for r in rows}


def _get_activity(conn, user_id: str):
    return conn.execute("SELECT * FROM activity WHERE user_id = ?", (user_id,)).fetchone()


def _add_xp(conn, user_id: str, skill: str, amount: int):
    """Add XP to a skill, inserting the row if it doesn't exist yet."""
    conn.execute("""
        INSERT INTO player_skills (user_id, skill, xp) VALUES (?, ?, ?)
        ON CONFLICT(user_id, skill) DO UPDATE SET xp = xp + excluded.xp
    """, (user_id, skill, amount))


def _add_item(conn, user_id: str, item_id: str, qty: int):
    conn.execute("""
        INSERT INTO inventory (user_id, item_id, quantity) VALUES (?, ?, ?)
        ON CONFLICT(user_id, item_id) DO UPDATE SET quantity = quantity + excluded.quantity
    """, (user_id, item_id, qty))


def _skill_bar(xp: int, width: int = 10) -> str:
    """A simple text progress bar showing progress toward the next level."""
    level = level_from_xp(xp)
    if level >= LEVEL_CAP:
        return "█" * width
    needed = xp_for_level(level + 1) - xp_for_level(level)
    progress = xp - xp_for_level(level)
    filled = int((progress / needed) * width)
    return "█" * filled + "░" * (width - filled)


def _fmt_xp(skill: str, xp_before: int, xp_after: int) -> str:
    """Format an XP gain line with optional level-up and progress-to-next info."""
    gained = xp_after - xp_before
    lvl_before = level_from_xp(xp_before)
    lvl_after  = level_from_xp(xp_after)
    skill_name = SKILLS[skill].display if skill in SKILLS else skill
    line = f"+{gained:,} {skill_name} XP (level {lvl_after})"
    if lvl_after > lvl_before:
        line += f"\n🎉 **Level up!** {lvl_before} → {lvl_after}"
    if lvl_after < LEVEL_CAP:
        to_next = xp_to_next_level(xp_after)
        line += f"\n_{to_next:,} XP to level {lvl_after + 1}_"
    return line


OFFENSIVE_COMBAT_SKILLS = {"swordplay", "marksmanship", "spellcraft"}


def _get_combat_weapon_skill(conn, uid: str) -> str | None:
    """Return the combat skill trained by the player's equipped weapon, or None."""
    row = conn.execute(
        "SELECT item_id FROM equipment WHERE user_id = ? AND slot = 'weapon'", (uid,)
    ).fetchone()
    if not row:
        return None
    item = ITEMS.get(row["item_id"])
    if not item or not item.equip_stats:
        return None
    stats = item.equip_stats
    if getattr(stats, "ranged_bonus", 0):
        return "marksmanship"
    if getattr(stats, "magic_bonus", 0):
        return "spellcraft"
    if getattr(stats, "attack_bonus", 0) or getattr(stats, "strength_bonus", 0):
        return "swordplay"
    return None


def _calculate_rewards(act_row, faction_id: str | None = None, conn=None) -> tuple[int, dict[str, int], dict[str, int], float]:
    """
    Return (xp_gained, loot_dict, consumed_dict, effective_hours).
    Progress is capped at OFFLINE_CAP_HOURS. If the activity consumes materials,
    output is further capped by what's available in inventory.
    For combat areas, the trained skill is determined by the equipped weapon.
    """
    if act_row["action"] not in ACTIVITIES:
        return 0, {}, {}, 0.0
    act = ACTIVITIES[act_row["action"]]
    started = datetime.fromisoformat(act_row["started_at"]).replace(tzinfo=timezone.utc)
    hours = min((utcnow() - started).total_seconds() / 3600, OFFLINE_CAP_HOURS)

    if hours <= 0:
        return 0, {}, {}, 0.0

    uid = act_row["user_id"]

    # Determine effective skill: combat areas use equipped weapon slot
    if act.combat_area and conn:
        effective_skill = _get_combat_weapon_skill(conn, uid) or act.skill
    else:
        effective_skill = act.skill

    # Choose which per-weapon consumables apply
    if act.combat_area and conn:
        weapon_skill = _get_combat_weapon_skill(conn, uid)
        if weapon_skill == "marksmanship":
            weapon_consumes = act.consumes_ranged
        elif weapon_skill == "spellcraft":
            weapon_consumes = act.consumes_magic
        else:
            weapon_consumes = ()
        base_consumes = act.consumes + weapon_consumes
    else:
        base_consumes = act.consumes

    # Cap hours by available materials
    if base_consumes and conn is not None:
        for item_id, qty_per_hour in base_consumes:
            inv = conn.execute(
                "SELECT quantity FROM inventory WHERE user_id = ? AND item_id = ?", (uid, item_id)
            ).fetchone()
            available = inv["quantity"] if inv else 0
            hours = min(hours, available / qty_per_hour if qty_per_hour > 0 else hours)
        hours = max(0.0, hours)

    if hours <= 0:
        return 0, {}, {}, 0.0

    rate = get_xp_rate(faction_id, effective_skill)
    building_xp = get_building_xp_bonus(conn, faction_id, effective_skill) if conn else 0.0
    xp = int(act.xp_per_hour * hours * rate * (1.0 + building_xp))

    loot: dict[str, int] = {}
    for drop in act.loot_table:
        qty = int(hours * random.uniform(drop.min_qty, drop.max_qty) * drop.chance)
        if qty > 0:
            loot[drop.item_id] = loot.get(drop.item_id, 0) + qty

    # Thornwall perk: combat activities drop 15% more gold
    if faction_id == "thornwall" and effective_skill in COMBAT_SKILLS and "gold" in loot:
        loot["gold"] = int(loot["gold"] * 1.15)

    # Arena building bonus: extra gold from combat
    if conn and faction_id and effective_skill in COMBAT_SKILLS and "gold" in loot:
        gold_bonus = get_building_gold_bonus(conn, faction_id)
        if gold_bonus > 0:
            loot["gold"] = int(loot["gold"] * (1.0 + gold_bonus))

    consumed: dict[str, int] = {}
    for item_id, qty_per_hour in base_consumes:
        qty = int(hours * qty_per_hour)
        if qty > 0:
            consumed[item_id] = consumed.get(item_id, 0) + qty

    return xp, loot, consumed, hours


def _time_str(hours: float) -> str:
    total_minutes = int(hours * 60)
    h, m = divmod(total_minutes, 60)
    if h and m:
        return f"{h}h {m}m"
    if h:
        return f"{h}h"
    return f"{m}m"


def _consume_food_for_combat(conn, uid: str, hp_per_hour: float, hours: float) -> tuple[dict[str, int], float]:
    """
    Consume food from inventory for a combat activity.
    Returns (food_consumed dict, fed_ratio) where fed_ratio is 0.0–1.0.
    hp_per_hour is HP healed needed per hour; better food means fewer items consumed.
    Food is used best-first by heal value (shark before shrimp, etc.).
    """
    if hp_per_hour <= 0:
        return {}, 1.0

    hp_needed = hours * hp_per_hour

    # Collect all food items in inventory, sorted best heal value first
    food_items_sorted = sorted(
        [(iid, itm) for iid, itm in ITEMS.items() if itm.heals > 0],
        key=lambda x: x[1].heals,
        reverse=True,
    )

    consumed: dict[str, int] = {}
    total_healed = 0.0

    for item_id, itm in food_items_sorted:
        if total_healed >= hp_needed:
            break
        row = conn.execute(
            "SELECT quantity FROM inventory WHERE user_id = ? AND item_id = ?",
            (uid, item_id),
        ).fetchone()
        if not row or row["quantity"] <= 0:
            continue
        hp_remaining = hp_needed - total_healed
        items_needed = math.ceil(hp_remaining / itm.heals)
        can_take = min(row["quantity"], items_needed)
        consumed[item_id] = can_take
        total_healed += can_take * itm.heals

    for item_id, qty in consumed.items():
        conn.execute(
            "UPDATE inventory SET quantity = quantity - ? WHERE user_id = ? AND item_id = ?",
            (qty, uid, item_id),
        )

    fed_ratio = min(total_healed, hp_needed) / hp_needed if hp_needed > 0 else 1.0
    return consumed, fed_ratio


def _apply_food_penalty(xp: int, loot: dict[str, int], fed_ratio: float) -> tuple[int, dict[str, int]]:
    """Scale xp/loot down for the unfed portion of a combat session (50% penalty for unfed hours)."""
    if fed_ratio >= 1.0:
        return xp, loot
    multiplier = 0.5 + 0.5 * fed_ratio
    new_xp = int(xp * multiplier)
    new_loot = {k: max(1, int(v * multiplier)) for k, v in loot.items()}
    return new_xp, new_loot


# ── Character creation UI ────────────────────────────────────────────────────

class _OriginSelectView(discord.ui.View):
    """Step 2: choose an origin after filling out the creation modal."""

    def __init__(self, name: str, appearance: str, backstory: str):
        super().__init__(timeout=300)
        self.name = name
        self.appearance = appearance
        self.backstory = backstory
        self.add_item(_OriginSelect(name, appearance, backstory))


class _OriginSelect(discord.ui.Select):
    def __init__(self, name: str, appearance: str, backstory: str):
        self.char_name = name
        self.appearance = appearance
        self.backstory = backstory
        options = [
            discord.SelectOption(
                label=o.name,
                value=o.id,
                description=o.tagline[:100],
                emoji=o.emoji,
            )
            for o in ORIGINS.values()
        ]
        super().__init__(placeholder="Choose your origin…", options=options, min_values=1, max_values=1)

    async def callback(self, interaction: discord.Interaction):
        origin_id = self.values[0]
        origin = ORIGINS[origin_id]
        uid = str(interaction.user.id)

        conn = get_db()
        try:
            if _get_player(conn, uid):
                await interaction.response.send_message(
                    "You already have a character.", ephemeral=True
                )
                return

            conn.execute(
                "INSERT INTO players (user_id, name, origin_id, appearance, backstory) VALUES (?, ?, ?, ?, ?)",
                (uid, self.char_name, origin_id, self.appearance or None, self.backstory or None),
            )
            for skill in SKILLS:
                conn.execute(
                    "INSERT INTO player_skills (user_id, skill, xp) VALUES (?, ?, ?)",
                    (uid, skill, STARTING_XP.get(skill, 0)),
                )
            # Grant starting items from origin
            for si in origin.starting_items:
                _add_item(conn, uid, si.item_id, si.quantity)
            if origin.starting_gold > 0:
                _add_item(conn, uid, "gold", origin.starting_gold)

            conn.commit()
        finally:
            conn.close()

        embed = discord.Embed(
            title=self.char_name,
            description=origin.description,
            color=MMO_COLOR,
        )
        embed.add_field(name="Origin", value=f"{origin.emoji} {origin.name}", inline=True)
        embed.add_field(name="Starting gold", value=str(origin.starting_gold), inline=True)

        item_lines = []
        for si in origin.starting_items:
            item = ITEMS.get(si.item_id)
            item_lines.append(f"{item.name if item else si.item_id} ×{si.quantity}")
        if item_lines:
            embed.add_field(name="Starting items", value="\n".join(item_lines), inline=False)

        if self.appearance:
            embed.add_field(name="Appearance", value=self.appearance, inline=False)
        if self.backstory:
            embed.add_field(name="Backstory", value=self.backstory, inline=False)

        embed.set_footer(text="Use /mmo train to start your first activity, then /mmo faction to choose a side.")

        # Portrait art — None for now, slot is ready
        portrait = portrait_sprite(origin.portrait or "")
        files = [portrait] if portrait else []

        await interaction.response.edit_message(
            content=None,
            embed=embed,
            view=None,
            attachments=files,
        )


class _CharacterCreationModal(discord.ui.Modal, title="Create Your Character"):
    char_name = discord.ui.TextInput(
        label="Character Name",
        placeholder="What are you called?",
        min_length=2,
        max_length=24,
    )
    appearance = discord.ui.TextInput(
        label="Appearance",
        style=discord.TextStyle.paragraph,
        placeholder="Describe how your character looks. (optional)",
        required=False,
        max_length=300,
    )
    backstory = discord.ui.TextInput(
        label="Backstory",
        style=discord.TextStyle.paragraph,
        placeholder="A little about where you come from. (optional)",
        required=False,
        max_length=500,
    )

    async def on_submit(self, interaction: discord.Interaction):
        name = self.char_name.value.strip()
        appearance = self.appearance.value.strip()
        backstory = self.backstory.value.strip()

        # Build the origin selection embed
        embed = discord.Embed(
            title=f"Welcome, {name}.",
            description="Before you begin — where do you come from?",
            color=MMO_COLOR,
        )
        for origin in ORIGINS.values():
            embed.add_field(
                name=f"{origin.emoji} {origin.name}",
                value=f"*{origin.tagline}*\n{origin.description}",
                inline=False,
            )

        view = _OriginSelectView(name, appearance, backstory)
        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)


# ── Town event definitions ────────────────────────────────────────────────────

_EVENT_DEFS = [
    {
        "type": "veil_surge",
        "name": "The Veil Surges",
        "emoji": "🌀",
        "description": (
            "Something moves through the boundary between here and wherever things like this come from. "
            "The settlement's spellcasters are needed at the outer wards before it reaches the walls."
        ),
        "duration_hours": 3,
        "reward_skill": "spellcraft",
        "reward_xp": 400,
        "reward_gold": 15,
        "town_condition_delta": -5.0,
        "town_xp": 150,
    },
    {
        "type": "bandit_column",
        "name": "Bandit Column",
        "emoji": "⚔️",
        "description": (
            "A column of armed bandits has been spotted on the road east of the settlement. "
            "Anyone who can hold a weapon is needed at the barricades."
        ),
        "duration_hours": 2,
        "reward_skill": "swordplay",
        "reward_xp": 350,
        "reward_gold": 25,
        "town_condition_delta": -8.0,
        "town_xp": 100,
    },
    {
        "type": "trade_caravan",
        "name": "Trade Caravan",
        "emoji": "🧭",
        "description": (
            "A merchant caravan has arrived from the south. "
            "They're offering favourable rates to anyone who helps move goods and negotiate contracts."
        ),
        "duration_hours": 4,
        "reward_skill": "commerce",
        "reward_xp": 300,
        "reward_gold": 40,
        "town_condition_delta": 3.0,
        "town_xp": 200,
    },
    {
        "type": "forge_rush",
        "name": "Forge Rush",
        "emoji": "🔥",
        "description": (
            "The settlement's iron and coal reserves are running low with a hard winter coming. "
            "The forge master is calling anyone with an ounce of smithing skill."
        ),
        "duration_hours": 4,
        "reward_skill": "smithing",
        "reward_xp": 350,
        "reward_gold": 20,
        "town_condition_delta": 5.0,
        "town_xp": 180,
    },
    {
        "type": "harvest_call",
        "name": "Harvest Call",
        "emoji": "🌾",
        "description": (
            "Rain is coming and the fields aren't cleared. "
            "Every able hand is needed in the forest and fields before the weather turns."
        ),
        "duration_hours": 5,
        "reward_skill": "foraging",
        "reward_xp": 300,
        "reward_gold": 10,
        "town_condition_delta": 8.0,
        "town_xp": 250,
    },
    {
        "type": "scouting_run",
        "name": "Scouting Run",
        "emoji": "🗺️",
        "description": (
            "The settlement needs reliable maps of the surrounding terrain. "
            "Experienced scouts are asked to range out and report back before dark."
        ),
        "duration_hours": 6,
        "reward_skill": "expedition",
        "reward_xp": 400,
        "reward_gold": 20,
        "town_condition_delta": 2.0,
        "town_xp": 300,
    },
]


# ── Town event join button ─────────────────────────────────────────────────────

class JoinEventView(discord.ui.View):
    """Persistent join button for town events. Re-registered on bot startup."""

    def __init__(self, event_id: int):
        super().__init__(timeout=None)
        self.event_id = event_id
        btn = discord.ui.Button(
            label="Join",
            style=discord.ButtonStyle.green,
            custom_id=f"vw_join_{event_id}",
        )
        btn.callback = self._join_callback
        self.add_item(btn)

    async def _join_callback(self, interaction: discord.Interaction):
        uid = str(interaction.user.id)
        conn = get_db()
        try:
            player = _get_player(conn, uid)
            if not player:
                await interaction.response.send_message(
                    "You need a character to participate. Use `/start`.", ephemeral=True
                )
                return

            event = conn.execute(
                "SELECT * FROM town_events WHERE id = ? AND resolved = 0", (self.event_id,)
            ).fetchone()
            if not event:
                await interaction.response.send_message(
                    "This event has already concluded.", ephemeral=True
                )
                return

            already = conn.execute(
                "SELECT 1 FROM town_event_participants WHERE event_id = ? AND user_id = ?",
                (self.event_id, uid),
            ).fetchone()
            if already:
                await interaction.response.send_message(
                    "You've already joined this event.", ephemeral=True
                )
                return

            conn.execute(
                "INSERT INTO town_event_participants (event_id, user_id, contribution) VALUES (?, ?, 1)",
                (self.event_id, uid),
            )
            conn.commit()
        finally:
            conn.close()

        await interaction.response.send_message(
            "You're in. Rewards will be distributed when the event concludes.", ephemeral=True
        )


# ── Guide topic definitions ───────────────────────────────────────────────────

_GUIDE_TOPICS: list[dict] = [
    {
        "id": "start",
        "label": "Getting Started",
        "emoji": "📖",
        "title": "Getting Started",
        "body": (
            "**1. Create your character**\n"
            "`/start` — fill in a name, appearance, and backstory, then pick an Origin.\n"
            "• 🧭 **Wanderer** — balanced, modest starting gear\n"
            "• ⚒️ **Ironhand** — crafting materials, forge-ready\n"
            "• ⚔️ **Bladesworn** — bronze sword, combat basics\n"
            "• 📜 **Inkscribe** — herbs and knowledge\n"
            "• 🎣 **Tidecaller** — fishing supplies\n"
            "• 🌑 **Veilborn** — runes and enchanted cloth\n"
            "You can change your origin later with `/origin` for 500 gold.\n\n"
            "**2. Choose a faction**\n"
            "`/faction join <name>` — each gives a **1.2× XP bonus** to linked skills plus a unique perk.\n"
            "• ⚔️ **Thornwall** — Swordplay, Marksmanship, Spellcraft, Guard\n"
            "• 📖 **Ashveil** — Smithing, Alchemy, Tailoring, Lore, Spellcraft\n"
            "• 🧭 **Dustroad** — Foraging, Prospecting, Angling, Trapping, Commerce\n\n"
            "**3. Start training**\n"
            "`/train <skill> <activity>` — set your character working.\n"
            "Time passes offline. Use `/collect` to bank your progress."
        ),
    },
    {
        "id": "training",
        "label": "Training & Collecting",
        "emoji": "⏱️",
        "title": "Training & Collecting",
        "body": (
            "**Starting an activity**\n"
            "`/train <skill> <activity>` — pick a skill and an unlocked activity.\n"
            "Only one activity runs at a time. Higher-level activities unlock as your skill grows.\n\n"
            "**Collecting offline progress**\n"
            "`/collect` — banks up to **12 hours** of XP and loot.\n"
            "After collecting, the activity restarts automatically.\n\n"
            "**Stopping early**\n"
            "`/stop` — ends your current activity and collects partial progress.\n\n"
            "**Checking in**\n"
            "`/status` — see your character, current activity, and time elapsed.\n"
            "`/skills` — see all your skill levels at once.\n\n"
            "**Contracts**\n"
            "`/contracts` — view your 3 daily bounties. Auto-tracked as you collect."
        ),
    },
    {
        "id": "gathering",
        "label": "Gathering Skills",
        "emoji": "🌲",
        "title": "Gathering Skills",
        "body": (
            "Gathering skills produce raw materials for processing and trade.\n\n"
            "🌲 **Foraging** — chop trees for logs (scrub → magic). Used by Carpentry and Smithing.\n"
            "⛏️ **Prospecting** — mine ore: copper, tin, iron, coal, gold, mithril, adamant, rune.\n"
            "🎣 **Angling** — catch raw fish for Alchemy to cook into food.\n"
            "🏹 **Trapping** — hunt creatures for bones, big bones, hides, and herbs.\n"
            "  • **Bones** → train Devotion at shrines\n"
            "  • **Hides** → Tailoring crafts leather and dragonhide armour\n"
            "  • **Herbs** → Alchemy brews healing potions\n\n"
            "Raw materials can be sold on the market or used in processing activities."
        ),
    },
    {
        "id": "processing",
        "label": "Processing Skills",
        "emoji": "🔥",
        "title": "Processing Skills",
        "body": (
            "Processing skills turn raw materials into gear and supplies. They **consume items** as they run.\n\n"
            "🍳 **Alchemy** — cook raw fish into food (heals in combat); brew healing potions from herbs.\n"
            "⚒️ **Smithing** — smelt ore into bars, then craft melee gear via `/craft`.\n"
            "🧵 **Tailoring** — craft ranged armour (leather/dragonhide) and magic robes (enchanted cloth).\n"
            "  • Hides from Trapping → leather/studded/dragonhide coif, body, chaps\n"
            "  • Enchanted cloth from Lore → wizard, mystic, arcane robe sets\n"
            "🪵 **Carpentry** — craft bows (logs → shortbow/oak/willow/yew/magic bow) and staves via `/craft`.\n"
            "  • Also fletch arrows via training (logs + bars → bronze/iron/steel arrows)\n"
            "📚 **Lore** — study texts to produce runes (for Spellcraft) and enchanted cloth (for Tailoring).\n\n"
            "Tip: batch craft with `/craft <recipe> <quantity>` to save clicks."
        ),
    },
    {
        "id": "combat",
        "label": "Combat Skills",
        "emoji": "⚔️",
        "title": "Combat Skills",
        "body": (
            "Combat areas run idle, dropping gold and bones. **Your equipped weapon determines which skill you train.**\n\n"
            "⚔️ **Swordplay** — equip a sword. Marsh Slimes (lv 1) → Greater Fiends (lv 70).\n"
            "🏹 **Marksmanship** — equip a bow. Same areas; consumes arrows each hour.\n"
            "  Arrows are crafted via Carpentry or looted from combat.\n"
            "🔮 **Spellcraft** — equip a staff. Same areas; consumes runes each hour.\n"
            "  Runes are produced by Lore or found in activities. Cantrip Study is non-combat spellcraft training.\n"
            "🛡️ **Guard** — trains passively at 25% rate alongside any combat skill. No dedicated area.\n\n"
            "🙏 **Devotion** — pray at shrines by consuming bones. Settlement Shrine (lv 1) → High Altar (lv 50).\n\n"
            "**🍖 Food** — mid and high-tier combat areas consume food (cooked fish or healing potions).\n"
            "Without food, XP and loot are reduced. If completely unfed, you may be knocked out early.\n\n"
            "**Gear matters** — equip better weapons and armour.\n"
            "`/gear` — see your equipped slots and bonuses.\n"
            "`/loadout save/load` — save gear presets for quick combat style switching."
        ),
    },
    {
        "id": "crafting",
        "label": "Crafting & Equipment",
        "emoji": "🛡️",
        "title": "Crafting & Equipment",
        "body": (
            "**Crafting** with `/craft <recipe> [quantity]`\n\n"
            "**Melee gear (Smithing)**\n"
            "Bronze → Iron → Steel → Mithril → Adamant → Rune\n"
            "Each tier: sword, helm, platebody, platelegs, shield.\n\n"
            "**Ranged gear (Tailoring + Carpentry)**\n"
            "Leather/Studded/Dragonhide coif, body, chaps.\n"
            "Bows: Shortbow → Oak → Willow → Yew → Magic (via Carpentry).\n\n"
            "**Magic gear (Tailoring + Carpentry)**\n"
            "Wizard/Battle/Mystic/Arcane robes (hood, top, bottom).\n"
            "Staves: Apprentice → Adept → Mystic → Arcane → Void (via Carpentry).\n\n"
            "**Equipping**\n"
            "`/equip <item>` · `/unequip <slot>` · `/gear`\n\n"
            "**Loadout presets** (up to 3 saved sets)\n"
            "`/loadout save <name>` — save current gear\n"
            "`/loadout load <name>` — swap to a saved preset\n"
            "`/loadout list` — view presets"
        ),
    },
    {
        "id": "market",
        "label": "Market & Shop",
        "emoji": "💰",
        "title": "Market & Shop",
        "body": (
            "**Player market** — trade with other players for gold.\n"
            "`/market listings` — browse listings by category.\n"
            "`/market listings <item>` — filter to one item.\n"
            "`/market buy <id>` — buy a listing.\n"
            "`/market sell <item> <qty> <price>` — list an item.\n"
            "`/market mine` — view your listings.\n"
            "`/market delist <id>` — cancel and get items back.\n"
            "Each player has **6 listing slots** (7 for Dustroad members, +more from the Trading Post building). Gold cannot be listed.\n\n"
            "**NPC store** — last resort, pays 60% of base value (70% for Ashveil members, +more from the Market building).\n"
            "`/shop sell <item> <qty>` — sell directly to the settlement.\n"
            "`/shop prices` — browse store prices.\n\n"
            "**Item lookup**\n"
            "`/item <name>` — see where to get an item and what it's used for."
        ),
    },
    {
        "id": "contracts",
        "label": "Contracts",
        "emoji": "📋",
        "title": "Contracts",
        "body": (
            "The settlement posts **daily bounties** for needed supplies.\n\n"
            "`/contracts` — view your 3 active contracts and progress.\n\n"
            "Each contract asks for a specific item and quantity. As you collect from activities, "
            "matching items automatically count toward progress.\n\n"
            "Completing a contract rewards **bonus XP and gold** on top of your normal earnings.\n\n"
            "Contracts refresh every **24 hours**. The 3 tasks are scaled to your current skill levels.\n\n"
            "_Tip: check your contracts before choosing an activity — you might earn bonus rewards "
            "for training you were already planning._"
        ),
    },
    {
        "id": "factions",
        "label": "Factions",
        "emoji": "⚜️",
        "title": "Factions",
        "body": (
            "Three factions compete for influence over the settlement.\n\n"
            "⚔️ **The Thornwall** — _\"Where others flee, the Thornwall holds the line.\"_\n"
            "Bonus: Swordplay, Marksmanship, Spellcraft, Guard\n"
            "Perk: combat activities drop **15% extra gold**.\n\n"
            "📖 **The Ashveil** — _\"The pen and the forge outlast any blade.\"_\n"
            "Bonus: Smithing, Alchemy, Tailoring, Lore, Spellcraft\n"
            "Perk: the settlement store pays **70%** instead of 60%.\n\n"
            "🧭 **The Dustroad** — _\"They know every route and every price.\"_\n"
            "Bonus: Foraging, Prospecting, Angling, Trapping, Commerce\n"
            "Perk: **7 market listing slots** instead of 6.\n\n"
            "`/faction` — view standings (total faction XP), join a faction.\n"
            "You can only join once — switching may be possible between seasons."
        ),
    },
    {
        "id": "quests",
        "label": "Quests",
        "emoji": "📜",
        "title": "Quests",
        "body": (
            "Quests are multi-stage stories that reward XP, gold, items, and **quest points**.\n\n"
            "**Four tiers:** 🌱 Novice · ⚔️ Intermediate · 🔥 Advanced · ⭐ Master\n\n"
            "**Commands**\n"
            "`/quest list` — browse all 23 quests with your completion status.\n"
            "`/quest view <name>` — see a quest's story, tasks, and rewards.\n"
            "`/quest advance <name>` — start a quest or advance to the next stage.\n\n"
            "**How quests work**\n"
            "Each quest unfolds in stages. When you `/quest advance`, you'll see the opening "
            "scene and your first objective. Complete it — gather items, train skills, or finish "
            "activities — then advance again to continue the story.\n\n"
            "Some quests require others to be completed first. Check prerequisites in `/quest view`.\n\n"
            "Quest points accumulate across all completed quests and unlock later content."
        ),
    },
    {
        "id": "achievements",
        "label": "Achievement Diaries",
        "emoji": "🏆",
        "title": "Achievement Diaries",
        "body": (
            "Achievement diaries reward dedicated play across different disciplines.\n\n"
            "**Three diaries, four tiers each (Easy → Elite):**\n"
            "🏘️ **Settler's Log** — gathering, smithing, alchemy, and gold milestones.\n"
            "⚔️ **Warrior's Record** — combat skill levels and activity completions.\n"
            "⚒️ **Artisan's Compendium** — smithing, alchemy, lore, and carpentry mastery.\n\n"
            "**Commands**\n"
            "`/achievements list` — see all three diaries and your tier progress.\n"
            "`/achievements view <diary>` — see every task with ✅/❌ per requirement.\n"
            "`/achievements claim <diary> <tier>` — collect your reward once all tasks are done.\n\n"
            "_Unlike quests, diary tasks check your current state at claim time — previous "
            "training counts. No need to start them first._"
        ),
    },
]

_GUIDE_BY_ID = {t["id"]: t for t in _GUIDE_TOPICS}


def _guide_embed(topic: dict) -> discord.Embed:
    embed = discord.Embed(
        title=f"{topic['emoji']} {topic['title']}",
        description=topic["body"],
        color=MMO_COLOR,
    )
    embed.set_footer(text="Veilwatch Guide — use the menu to switch topics")
    return embed


class _GuideSelect(discord.ui.Select):
    def __init__(self):
        options = [
            discord.SelectOption(
                label=t["label"],
                value=t["id"],
                emoji=t["emoji"],
            )
            for t in _GUIDE_TOPICS
        ]
        super().__init__(placeholder="Choose a topic…", options=options, min_values=1, max_values=1)

    async def callback(self, interaction: discord.Interaction):
        topic = _GUIDE_BY_ID.get(self.values[0])
        if topic:
            await interaction.response.edit_message(embed=_guide_embed(topic), view=self.view)
        else:
            await interaction.response.defer()


class GuideView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=300)
        self.add_item(_GuideSelect())


# ── Quest / Achievement helpers ───────────────────────────────────────────────

def _get_quest_points(conn, uid: str) -> int:
    """Return total quest points earned by the player."""
    rows = conn.execute(
        "SELECT quest_id FROM quest_completions WHERE user_id = ?", (uid,)
    ).fetchall()
    return sum(QUESTS[r["quest_id"]].quest_points for r in rows if r["quest_id"] in QUESTS)


def _check_quest_task(conn, uid: str, task) -> tuple[bool, str]:
    """
    Check whether a quest task is satisfied.
    Returns (is_done, progress_description).
    Returns (True, "") for story-only stages (item quantity == 0).
    """
    if task.type == "item":
        if task.quantity == 0:
            return True, ""   # Story-only / NPC-visit stage
        row = conn.execute(
            "SELECT quantity FROM inventory WHERE user_id = ? AND item_id = ?",
            (uid, task.item),
        ).fetchone()
        have = row["quantity"] if row else 0
        item_name = ITEMS[task.item].name if task.item in ITEMS else task.item
        return have >= task.quantity, f"{have:,}/{task.quantity:,} {item_name}"

    elif task.type == "skill":
        row = conn.execute(
            "SELECT xp FROM player_skills WHERE user_id = ? AND skill = ?",
            (uid, task.skill),
        ).fetchone()
        xp = row["xp"] if row else 0
        lvl = level_from_xp(xp)
        skill_name = SKILLS[task.skill].display if task.skill in SKILLS else task.skill
        return lvl >= task.level, f"Level {lvl}/{task.level} {skill_name}"

    elif task.type == "activity":
        row = conn.execute(
            "SELECT count FROM activity_counts WHERE user_id = ? AND activity = ?",
            (uid, task.activity),
        ).fetchone()
        have = row["count"] if row else 0
        act_name = ACTIVITIES[task.activity].name if task.activity in ACTIVITIES else task.activity
        return have >= task.count, f"{have}/{task.count} {act_name} completions"

    elif task.type == "gold":
        row = conn.execute(
            "SELECT quantity FROM inventory WHERE user_id = ? AND item_id = 'gold'",
            (uid,),
        ).fetchone()
        have = row["quantity"] if row else 0
        return have >= task.gold, f"{have:,}/{task.gold:,} gold"

    elif task.type == "skills_at":
        rows = conn.execute(
            "SELECT skill, xp FROM player_skills WHERE user_id = ?", (uid,)
        ).fetchall()
        qualifying = sum(1 for r in rows if level_from_xp(r["xp"]) >= task.level)
        return qualifying >= task.count, f"{qualifying}/{task.count} skills at level {task.level}+"

    elif task.type == "quest_points":
        qp = _get_quest_points(conn, uid)
        return qp >= task.count, f"{qp}/{task.count} quest points"

    return False, "Unknown task type"


def _check_achievement_task(conn, uid: str, task) -> tuple[bool, str]:
    """Check whether an achievement task is satisfied."""
    if task.type == "skill":
        row = conn.execute(
            "SELECT xp FROM player_skills WHERE user_id = ? AND skill = ?",
            (uid, task.skill),
        ).fetchone()
        xp = row["xp"] if row else 0
        lvl = level_from_xp(xp)
        skill_name = SKILLS[task.skill].display if task.skill in SKILLS else task.skill
        return lvl >= task.level, f"Level {lvl}/{task.level} {skill_name}"

    elif task.type == "activity":
        row = conn.execute(
            "SELECT count FROM activity_counts WHERE user_id = ? AND activity = ?",
            (uid, task.activity),
        ).fetchone()
        have = row["count"] if row else 0
        act_name = ACTIVITIES[task.activity].name if task.activity in ACTIVITIES else task.activity
        return have >= task.count, f"{have}/{task.count} {act_name} completions"

    elif task.type == "item":
        row = conn.execute(
            "SELECT quantity FROM inventory WHERE user_id = ? AND item_id = ?",
            (uid, task.item),
        ).fetchone()
        have = row["quantity"] if row else 0
        item_name = ITEMS[task.item].name if task.item in ITEMS else task.item
        return have >= task.quantity, f"{have:,}/{task.quantity:,} {item_name}"

    elif task.type == "gold":
        row = conn.execute(
            "SELECT quantity FROM inventory WHERE user_id = ? AND item_id = 'gold'",
            (uid,),
        ).fetchone()
        have = row["quantity"] if row else 0
        return have >= task.gold, f"{have:,}/{task.gold:,} gold"

    return False, "Unknown task type"


def _diary_ready_lines(conn, uid: str) -> list[str]:
    """Return one line per diary tier that is now fully completable but unclaimed."""
    claimed = {
        (r["diary_id"], r["tier"])
        for r in conn.execute(
            "SELECT diary_id, tier FROM achievement_completions WHERE user_id = ?", (uid,)
        ).fetchall()
    }
    lines = []
    for d in DIARIES.values():
        for tier_obj in d.tiers:
            if (d.id, tier_obj.name) in claimed:
                continue
            if all(_check_achievement_task(conn, uid, t)[0] for t in tier_obj.tasks):
                lines.append(
                    f"🏆 **{d.name} — {tier_obj.name}** ready to claim!"
                )
    return lines


# ── Channel check ────────────────────────────────────────────────────────────

async def _check_mmo_channel(interaction: discord.Interaction) -> bool:
    conn = get_db()
    try:
        row = conn.execute("SELECT value FROM mmo_config WHERE key = 'mmo_channels'").fetchone()
    finally:
        conn.close()
    if not row:
        return True  # not configured — allow everywhere until set up
    ids = {int(c.strip()) for c in row["value"].split(",") if c.strip()}
    if not ids or interaction.channel_id in ids:
        return True
    if not interaction.response.is_done():
        await interaction.response.send_message(
            "MMO commands can only be used in the designated MMO channels.",
            ephemeral=True,
        )
    return False


mmo_only = app_commands.check(_check_mmo_channel)


class MMOGroup(app_commands.Group):
    """app_commands.Group subclass that enforces the MMO channel restriction."""
    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        return await _check_mmo_channel(interaction)


# ── Cog ──────────────────────────────────────────────────────────────────────

class MMO(commands.Cog):
    """Idle MMO commands."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot

    async def cog_load(self):
        init_db()
        # Re-register persistent views for any unresolved events
        conn = get_db()
        try:
            rows = conn.execute(
                "SELECT id FROM town_events WHERE resolved = 0"
            ).fetchall()
            for row in rows:
                self.bot.add_view(JoinEventView(row["id"]))
        finally:
            conn.close()
        self.event_task.start()
        logger.info("MMO cog loaded.")

    def cog_unload(self):
        self.event_task.cancel()

    # ── /mmo start ───────────────────────────────────────────────────────────

    @mmo_only
    @app_commands.command(name="start", description="Create your character.")
    async def start(self, interaction: discord.Interaction):
        uid = str(interaction.user.id)
        conn = get_db()
        try:
            if _get_player(conn, uid):
                await interaction.response.send_message(
                    "You already have a character. Use `/status` to check on them.",
                    ephemeral=True,
                )
                return
        finally:
            conn.close()

        await interaction.response.send_modal(_CharacterCreationModal())

    # ── /mmo status ──────────────────────────────────────────────────────────

    @mmo_only
    @app_commands.command(name="status", description="View your character and current activity.")
    async def status(self, interaction: discord.Interaction):
        uid = str(interaction.user.id)
        conn = get_db()
        try:
            player = _get_player(conn, uid)
            if not player:
                await interaction.response.send_message("You don't have a character yet. Use `/start` to make one.", ephemeral=True)
                return

            skills = _get_skills(conn, uid)
            act_row = _get_activity(conn, uid)
        finally:
            conn.close()

        origin = ORIGINS.get(player["origin_id"] or "")
        faction = FACTIONS.get(player["faction_id"] or "")

        embed = discord.Embed(
            title=player["name"],
            description=player["appearance"] or None,
            color=faction.color if faction else MMO_COLOR,
        )
        embed.set_author(
            name=interaction.user.display_name,
            icon_url=interaction.user.display_avatar.url,
        )

        if origin:
            embed.add_field(name="Origin", value=f"{origin.emoji} {origin.name}", inline=True)
        if faction:
            embed.add_field(name="Faction", value=f"{faction.emoji} {faction.name}", inline=True)
        if origin or faction:
            embed.add_field(name="\u200b", value="\u200b", inline=True)

        # Combat level (average of combat skills)
        combat_xp = [skills.get(s, 0) for s in COMBAT_SKILLS]
        combat_level = sum(level_from_xp(x) for x in combat_xp) // len(COMBAT_SKILLS)
        hp_level = level_from_xp(skills.get("endurance", 0))

        embed.add_field(name="Combat Level", value=str(combat_level), inline=True)
        embed.add_field(name="Endurance", value=str(hp_level), inline=True)
        embed.add_field(name="\u200b", value="\u200b", inline=True)

        # Current activity
        if act_row:
            act = ACTIVITIES.get(act_row["action"])
            started = datetime.fromisoformat(act_row["started_at"]).replace(tzinfo=timezone.utc)
            elapsed_hours = min((utcnow() - started).total_seconds() / 3600, OFFLINE_CAP_HOURS)
            capped = elapsed_hours >= OFFLINE_CAP_HOURS

            status_line = f"**{act.name}** ({SKILLS[act_row['skill']].display})\n"
            status_line += f"Running for {_time_str(elapsed_hours)}"
            if capped:
                status_line += " — **cap reached, collect now!**"
            embed.add_field(name="Activity", value=status_line, inline=False)
        else:
            embed.add_field(name="Activity", value="Idle — use `/train` to start something.", inline=False)

        if player["backstory"]:
            embed.add_field(name="Backstory", value=player["backstory"], inline=False)

        await interaction.response.send_message(embed=embed)

    # ── /mmo skills ──────────────────────────────────────────────────────────

    @mmo_only
    @app_commands.command(name="skills", description="View all your skill levels.")
    async def skills_cmd(self, interaction: discord.Interaction):
        uid = str(interaction.user.id)
        conn = get_db()
        try:
            player = _get_player(conn, uid)
            if not player:
                await interaction.response.send_message("You don't have a character yet. Use `/start` to make one.", ephemeral=True)
                return
            skills = _get_skills(conn, uid)
        finally:
            conn.close()

        embed = discord.Embed(title=f"{player['name']} — Skills", color=MMO_COLOR)

        from .skills import CATEGORIES
        for category in CATEGORIES:
            lines = []
            for skill_name, skill in SKILLS.items():
                if skill.category != category:
                    continue
                xp = skills.get(skill_name, 0)
                lvl = level_from_xp(xp)
                bar = _skill_bar(xp, width=8)
                lines.append(f"`{lvl:>2}` {bar} {skill.display}")
            if lines:
                embed.add_field(
                    name=category.title(),
                    value="\n".join(lines),
                    inline=True,
                )

        await interaction.response.send_message(embed=embed)

    # ── /mmo train ───────────────────────────────────────────────────────────

    @mmo_only
    @app_commands.command(name="train", description="Set your character's idle activity.")
    @app_commands.describe(skill="Which skill to train", action="What to do")
    async def train(self, interaction: discord.Interaction, skill: str, action: str):
        uid = str(interaction.user.id)

        if skill not in SKILLS:
            await interaction.response.send_message("Unknown skill.", ephemeral=True)
            return
        if action not in ACTIVITIES:
            await interaction.response.send_message("Unknown action.", ephemeral=True)
            return

        act = ACTIVITIES[action]
        # Combat areas accept any combat skill; non-combat must match
        if not act.combat_area and act.skill != skill:
            await interaction.response.send_message(f"`{action}` doesn't train {skill}.", ephemeral=True)
            return

        conn = get_db()
        effective_skill = skill
        try:
            player = _get_player(conn, uid)
            if not player:
                await interaction.response.send_message("You don't have a character yet. Use `/start` to make one.", ephemeral=True)
                return

            skills = _get_skills(conn, uid)

            if act.combat_area:
                effective_skill = _get_combat_weapon_skill(conn, uid) or ""
                if not effective_skill:
                    await interaction.response.send_message(
                        "You need a weapon equipped to train in a combat area. Use `/equip` to gear up first.",
                        ephemeral=True,
                    )
                    return
            else:
                effective_skill = skill

            current_level = level_from_xp(skills.get(effective_skill, 0))
            if current_level < act.level_req:
                await interaction.response.send_message(
                    f"You need level **{act.level_req}** {SKILLS[effective_skill].display} to do that (you have {current_level}).",
                    ephemeral=True,
                )
                return

            # Collect any pending progress before switching
            existing = _get_activity(conn, uid)
            prev_summary: str | None = None
            if existing and existing["action"] in ACTIVITIES:
                xp, loot, consumed, hours = _calculate_rewards(existing, player["faction_id"], conn=conn)
                if xp > 0 or loot:
                    prev_act = ACTIVITIES.get(existing["action"])
                    if prev_act and prev_act.hp_per_hour > 0:
                        hp_rate = prev_act.hp_per_hour
                        if prev_act.enemy_pool:
                            enc = random.choices(prev_act.enemy_pool, weights=[e.weight for e in prev_act.enemy_pool])[0]
                            xp = int(xp * enc.xp_mult)
                            loot = {k: max(1, int(v * enc.loot_mult)) for k, v in loot.items()}
                            hp_rate = prev_act.hp_per_hour * enc.hp_mult
                        fc, fr = _consume_food_for_combat(conn, uid, hp_rate, hours)
                        xp, loot = _apply_food_penalty(xp, loot, fr)
                    _apply_rewards(conn, uid, existing["skill"], xp, loot, consumed)
                    _tick_contracts(conn, uid, loot)
                    conn.execute(
                        "INSERT INTO activity_counts (user_id, activity, count) VALUES (?, ?, 1) "
                        "ON CONFLICT (user_id, activity) DO UPDATE SET count = count + 1",
                        (uid, existing["action"]),
                    )
                    prev_name = prev_act.name if prev_act else existing["action"]
                    top_loot = sorted(loot.items(), key=lambda kv: kv[1], reverse=True)[:3]
                    loot_str = ", ".join(
                        f"{ITEMS[k].name if k in ITEMS else k} ×{v:,}" for k, v in top_loot
                    )
                    prev_summary = f"**{prev_name}** ({_time_str(hours)}): {xp:,} XP" + (f", {loot_str}" if loot_str else "")

            now = utcnow().isoformat()
            cap = (utcnow() + timedelta(hours=OFFLINE_CAP_HOURS)).isoformat()
            conn.execute("""
                INSERT INTO activity (user_id, skill, action, started_at, ends_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    skill = excluded.skill,
                    action = excluded.action,
                    started_at = excluded.started_at,
                    ends_at = excluded.ends_at,
                    collected = 0
            """, (uid, effective_skill, action, now, cap))
            conn.commit()
        finally:
            conn.close()

        embed = discord.Embed(
            title=act.name,
            description=act.description,
            color=MMO_COLOR,
        )
        embed.add_field(name="Skill", value=SKILLS[effective_skill].display, inline=True)
        embed.add_field(name="XP/hr", value=f"{act.xp_per_hour:,.0f}", inline=True)
        embed.add_field(name="Cap", value=f"{OFFLINE_CAP_HOURS}h", inline=True)

        loot_lines = []
        for d in act.loot_table:
            item = ITEMS.get(d.item_id)
            name = item.name if item else d.item_id
            loot_lines.append(f"{name}: {d.min_qty}–{d.max_qty}/hr")
        if loot_lines:
            embed.add_field(name="Loot", value="\n".join(loot_lines), inline=False)

        # Show ammo/rune consumption for combat areas
        if act.combat_area:
            if effective_skill == "marksmanship" and act.consumes_ranged:
                cons_lines = [f"{ITEMS[iid].name if iid in ITEMS else iid}: {qty}/hr" for iid, qty in act.consumes_ranged]
                embed.add_field(name="Ammo", value="\n".join(cons_lines), inline=False)
            elif effective_skill == "spellcraft" and act.consumes_magic:
                cons_lines = [f"{ITEMS[iid].name if iid in ITEMS else iid}: {qty}/hr" for iid, qty in act.consumes_magic]
                embed.add_field(name="Runes", value="\n".join(cons_lines), inline=False)
            embed.set_footer(text="Guard trains passively alongside combat.")

        if prev_summary:
            embed.add_field(name="Collected from previous", value=prev_summary, inline=False)

        await interaction.response.send_message(embed=embed, ephemeral=True)

    @train.autocomplete("skill")
    async def train_skill_autocomplete(self, interaction: discord.Interaction, current: str):
        try:
            return [
                app_commands.Choice(name=s.display, value=s.name)
                for s in SKILLS.values()
                if current.lower() in s.display.lower()
                and (s.name in BY_SKILL or s.name in COMBAT_SKILLS)
            ][:25]
        except Exception:
            logger.exception("Error in train skill autocomplete")
            return []

    @train.autocomplete("action")
    async def train_action_autocomplete(self, interaction: discord.Interaction, current: str):
        try:
            skill_val = interaction.namespace.skill
            if skill_val in COMBAT_SKILLS:
                # All combat skills share the unified combat areas
                source = [a for a in ACTIVITIES.values() if a.combat_area]
            else:
                source = BY_SKILL.get(skill_val, list(ACTIVITIES.values()))
            return [
                app_commands.Choice(name=a.name, value=a.id)
                for a in source
                if current.lower() in a.name.lower()
            ][:25]
        except Exception:
            logger.exception("Error in train action autocomplete")
            return []

    # ── /mmo collect ─────────────────────────────────────────────────────────

    @mmo_only
    @app_commands.command(name="collect", description="Collect your offline progress and loot.")
    async def collect(self, interaction: discord.Interaction):
        uid = str(interaction.user.id)
        conn = get_db()
        try:
            player = _get_player(conn, uid)
            if not player:
                await interaction.response.send_message("You don't have a character yet. Use `/start` to make one.", ephemeral=True)
                return

            act_row = _get_activity(conn, uid)
            if not act_row:
                await interaction.response.send_message("You're not doing anything. Use `/train` to start.", ephemeral=True)
                return

            if act_row["action"] not in ACTIVITIES:
                conn.execute("DELETE FROM activity WHERE user_id = ?", (uid,))
                conn.commit()
                await interaction.response.send_message(
                    "Your previous activity is no longer available after a game update. Use `/train` to start a new one.",
                    ephemeral=True,
                )
                return

            skills_before = _get_skills(conn, uid)
            xp_gained, loot, consumed, hours = _calculate_rewards(act_row, player["faction_id"], conn=conn)

            if hours < (1 / 60):  # Less than 1 minute
                await interaction.response.send_message("Not enough time has passed yet.", ephemeral=True)
                return

            # Enemy roll + food consumption for combat activities
            act_def = ACTIVITIES.get(act_row["action"])
            food_consumed: dict[str, int] = {}
            fed_ratio = 1.0
            knocked_out = False
            enemy_encountered: Enemy | None = None
            if act_def and act_def.hp_per_hour > 0:
                hp_rate = act_def.hp_per_hour
                if act_def.enemy_pool:
                    enemy_encountered = random.choices(act_def.enemy_pool, weights=[e.weight for e in act_def.enemy_pool])[0]
                    xp_gained = int(xp_gained * enemy_encountered.xp_mult)
                    loot = {k: max(1, int(v * enemy_encountered.loot_mult)) for k, v in loot.items()}
                    hp_rate = act_def.hp_per_hour * enemy_encountered.hp_mult
                food_consumed, fed_ratio = _consume_food_for_combat(conn, uid, hp_rate, hours)
                xp_gained, loot = _apply_food_penalty(xp_gained, loot, fed_ratio)
                # Death roll: 20% chance of knockout if completely unfed
                if fed_ratio == 0.0 and random.random() < 0.20:
                    knocked_out = True
            consumed = {**consumed, **food_consumed}

            _apply_rewards(conn, uid, act_row["skill"], xp_gained, loot, {k: v for k, v in consumed.items() if k not in food_consumed})
            completed_contracts = _tick_contracts(conn, uid, loot)
            conn.execute(
                "INSERT INTO activity_counts (user_id, activity, count) VALUES (?, ?, 1) "
                "ON CONFLICT (user_id, activity) DO UPDATE SET count = count + 1",
                (uid, act_row["action"]),
            )

            if knocked_out:
                # Activity ends — delete the row so the player must retrain
                conn.execute("DELETE FROM activity WHERE user_id = ?", (uid,))
            else:
                # Reset the activity timer
                now = utcnow().isoformat()
                cap = (utcnow() + timedelta(hours=OFFLINE_CAP_HOURS)).isoformat()
                conn.execute(
                    "UPDATE activity SET started_at = ?, ends_at = ?, collected = collected + 1 WHERE user_id = ?",
                    (now, cap, uid),
                )
            conn.commit()

            skills_after = _get_skills(conn, uid)
            flavor = get_flavor(act_row["action"], conn)
        finally:
            conn.close()

        act = ACTIVITIES[act_row["action"]]
        skill = act_row["skill"]

        desc = f"*{flavor}*\n\n{_time_str(hours)} of progress" if flavor else f"{_time_str(hours)} of progress"

        embed = discord.Embed(
            title=f"Collected — {act.name}",
            description=desc,
            color=MMO_COLOR,
        )

        # Enemy encountered
        if enemy_encountered:
            mods = []
            if enemy_encountered.xp_mult != 1.0:
                sign = "+" if enemy_encountered.xp_mult > 1 else ""
                mods.append(f"{sign}{int((enemy_encountered.xp_mult - 1) * 100)}% XP")
            if enemy_encountered.loot_mult != 1.0:
                sign = "+" if enemy_encountered.loot_mult > 1 else ""
                mods.append(f"{sign}{int((enemy_encountered.loot_mult - 1) * 100)}% loot")
            mod_str = f" *({"," .join(mods)})*" if mods else ""
            embed.add_field(
                name="Enemy",
                value=f"**{enemy_encountered.name}**{mod_str}\n_{enemy_encountered.description}_",
                inline=False,
            )

        # XP field with level-up detection and progress
        xp_line = _fmt_xp(skill, skills_before.get(skill, 0), skills_after.get(skill, 0))
        embed.add_field(name="XP", value=xp_line, inline=False)

        # HP XP if combat
        if skill in COMBAT_SKILLS:
            hp_xp = int(xp_gained * ENDURANCE_XP_RATIO)
            hp_line = _fmt_xp("endurance", skills_before.get("endurance", 0), skills_after.get("endurance", 0))
            embed.add_field(name="\u200b", value=hp_line, inline=False)

        # Loot
        if loot:
            loot_lines = []
            for item_id, qty in loot.items():
                item = ITEMS.get(item_id)
                name = item.name if item else item_id
                loot_lines.append(f"+{qty:,} {name}")
            embed.add_field(name="Loot", value="\n".join(loot_lines), inline=False)
        else:
            embed.add_field(name="Loot", value="Nothing this time.", inline=False)

        # Consumed materials (activity consumes + food)
        if consumed:
            consumed_lines = [
                f"-{qty:,} {ITEMS[iid].name if iid in ITEMS else iid}"
                for iid, qty in consumed.items()
            ]
            embed.add_field(name="Used", value="\n".join(consumed_lines), inline=False)

        # Food penalty / knockout warning
        if knocked_out:
            embed.add_field(
                name="💀 Knocked Out",
                value="You fought without food and were driven back. Activity stopped — use `/train` to get back out there.",
                inline=False,
            )
        elif fed_ratio < 1.0:
            pct = int((1.0 - fed_ratio) * 100)
            embed.add_field(
                name="⚠️ Fought Hungry",
                value=f"You ran out of food for {pct}% of this session. XP and loot reduced — stock up before next time!",
                inline=False,
            )

        if completed_contracts:
            cc_lines = []
            for c in completed_contracts:
                iname = ITEMS[c["item_id"]].name if c["item_id"] in ITEMS else c["item_id"]
                cc_lines.append(
                    f"✅ **{c['target_qty']:,}× {iname}** → {c['reward_xp']:,} XP · {c['reward_gold']:,}g"
                )
            embed.add_field(name="Contracts Completed!", value="\n".join(cc_lines), inline=False)

        # Achievement diary notifications
        conn2 = get_db()
        try:
            diary_lines = _diary_ready_lines(conn2, uid)
        finally:
            conn2.close()
        if diary_lines:
            embed.add_field(
                name="Achievement Diaries",
                value="\n".join(diary_lines) + "\nUse `/achievements claim` to collect rewards.",
                inline=False,
            )

        footer = "Activity stopped — use /mmo train to restart." if knocked_out else "Activity continues. Come back in up to 12h to collect again."
        embed.set_footer(text=footer)
        await interaction.response.send_message(embed=embed)

    # ── /mmo stop ────────────────────────────────────────────────────────────

    @mmo_only
    @app_commands.command(name="stop", description="Stop your current activity (collects progress first).")
    async def stop(self, interaction: discord.Interaction):
        uid = str(interaction.user.id)
        conn = get_db()
        try:
            player = _get_player(conn, uid)
            if not player:
                await interaction.response.send_message("You don't have a character yet.", ephemeral=True)
                return

            act_row = _get_activity(conn, uid)
            if not act_row:
                await interaction.response.send_message("You're not doing anything.", ephemeral=True)
                return

            xp_gained, loot, consumed, hours = _calculate_rewards(act_row, player["faction_id"], conn=conn)
            act_def_stop = ACTIVITIES.get(act_row["action"])
            food_consumed_stop: dict[str, int] = {}
            if act_def_stop and act_def_stop.hp_per_hour > 0 and (xp_gained > 0 or loot):
                hp_rate_stop = act_def_stop.hp_per_hour
                if act_def_stop.enemy_pool:
                    enc_stop = random.choices(act_def_stop.enemy_pool, weights=[e.weight for e in act_def_stop.enemy_pool])[0]
                    xp_gained = int(xp_gained * enc_stop.xp_mult)
                    loot = {k: max(1, int(v * enc_stop.loot_mult)) for k, v in loot.items()}
                    hp_rate_stop = act_def_stop.hp_per_hour * enc_stop.hp_mult
                food_consumed_stop, fed_ratio_stop = _consume_food_for_combat(conn, uid, hp_rate_stop, hours)
                xp_gained, loot = _apply_food_penalty(xp_gained, loot, fed_ratio_stop)
            if xp_gained > 0 or loot:
                _apply_rewards(conn, uid, act_row["skill"], xp_gained, loot, consumed)
            _tick_contracts(conn, uid, loot)

            conn.execute("DELETE FROM activity WHERE user_id = ?", (uid,))
            conn.commit()
        finally:
            conn.close()

        act = ACTIVITIES.get(act_row["action"])
        act_name = act.name if act else act_row["action"]
        msg = f"Stopped **{act_name}**."
        if hours > 0:
            msg += f" Collected {_time_str(hours)} of progress."
        await interaction.response.send_message(msg)

    # ── /mmo craft ───────────────────────────────────────────────────────────

    @mmo_only
    @app_commands.command(name="craft", description="Craft an item from materials in your inventory.")
    @app_commands.describe(recipe="What to craft", quantity="How many to make (default: 1)")
    async def craft(self, interaction: discord.Interaction, recipe: str, quantity: int = 1):
        uid = str(interaction.user.id)

        recipe_def = RECIPES.get(recipe)
        if not recipe_def:
            await interaction.response.send_message("Unknown recipe.", ephemeral=True)
            return

        conn = get_db()
        try:
            player = _get_player(conn, uid)
            if not player:
                await interaction.response.send_message("You don't have a character yet.", ephemeral=True)
                return

            skills = _get_skills(conn, uid)
            current_level = level_from_xp(skills.get(recipe_def.skill, 0))
            if current_level < recipe_def.level_req:
                skill_display = SKILLS[recipe_def.skill].display if recipe_def.skill in SKILLS else recipe_def.skill
                await interaction.response.send_message(
                    f"You need level **{recipe_def.level_req}** {skill_display} to craft that (you have {current_level}).",
                    ephemeral=True,
                )
                return

            if quantity < 1 or quantity > 1000:
                await interaction.response.send_message("Quantity must be between 1 and 1,000.", ephemeral=True)
                return

            # Check all ingredients (scaled by quantity)
            for item_id, qty_needed in recipe_def.ingredients:
                total_needed = qty_needed * quantity
                row = conn.execute(
                    "SELECT quantity FROM inventory WHERE user_id = ? AND item_id = ?", (uid, item_id)
                ).fetchone()
                have = row["quantity"] if row else 0
                if have < total_needed:
                    item_name = ITEMS[item_id].name if item_id in ITEMS else item_id
                    can_make = have // qty_needed if qty_needed else 0
                    await interaction.response.send_message(
                        f"You need {total_needed:,}× {item_name} for {quantity}× but only have {have:,}. "
                        f"(Can make up to {can_make})",
                        ephemeral=True,
                    )
                    return

            # Consume ingredients
            for item_id, qty_needed in recipe_def.ingredients:
                conn.execute(
                    "UPDATE inventory SET quantity = quantity - ? WHERE user_id = ? AND item_id = ?",
                    (qty_needed * quantity, uid, item_id),
                )

            # Grant output + XP
            total_output = recipe_def.output_qty * quantity
            total_xp     = recipe_def.xp_reward * quantity
            _add_item(conn, uid, recipe_def.output_item, total_output)
            _add_xp(conn, uid, recipe_def.skill, total_xp)
            conn.commit()

            skills_after = _get_skills(conn, uid)
        finally:
            conn.close()

        output_def = ITEMS.get(recipe_def.output_item)
        output_name = output_def.name if output_def else recipe_def.output_item
        skill_display = SKILLS[recipe_def.skill].display if recipe_def.skill in SKILLS else recipe_def.skill

        embed = discord.Embed(title=f"Crafted — {output_name}", color=MMO_COLOR)
        embed.add_field(name="Output", value=f"{total_output:,}× {output_name}", inline=True)
        xp_line = _fmt_xp(recipe_def.skill, skills.get(recipe_def.skill, 0), skills_after.get(recipe_def.skill, 0))
        embed.add_field(name="XP", value=xp_line, inline=False)

        ing_lines = []
        for item_id, qty in recipe_def.ingredients:
            ing_lines.append(f"-{qty * quantity:,}× {ITEMS[item_id].name if item_id in ITEMS else item_id}")
        embed.add_field(name="Used", value="\n".join(ing_lines), inline=False)

        await interaction.response.send_message(embed=embed)

    @craft.autocomplete("recipe")
    async def craft_autocomplete(self, interaction: discord.Interaction, current: str):
        uid = str(interaction.user.id)
        conn = get_db()
        try:
            skills = _get_skills(conn, uid)
            inv = {
                r["item_id"]: r["quantity"]
                for r in conn.execute(
                    "SELECT item_id, quantity FROM inventory WHERE user_id = ? AND quantity > 0", (uid,)
                ).fetchall()
            }
        finally:
            conn.close()

        results = []
        for r in RECIPES.values():
            if current.lower() not in r.id.replace("_", " ") and current.lower() not in (ITEMS[r.output_item].name.lower() if r.output_item in ITEMS else ""):
                continue
            level = level_from_xp(skills.get(r.skill, 0))
            can_craft = level >= r.level_req and all(inv.get(iid, 0) >= qty for iid, qty in r.ingredients)
            output_name = ITEMS[r.output_item].name if r.output_item in ITEMS else r.output_item
            ing_str = ", ".join(f"{qty}× {ITEMS[iid].name if iid in ITEMS else iid}" for iid, qty in r.ingredients)
            label = f"{'✓' if can_craft else '✗'} {output_name} ({ing_str})"
            results.append(app_commands.Choice(name=label[:100], value=r.id))

        return results[:25]

    # ── /mmo inventory ───────────────────────────────────────────────────────

    @mmo_only
    @app_commands.command(name="inventory", description="View your carried items.")
    async def inventory(self, interaction: discord.Interaction):
        uid = str(interaction.user.id)
        conn = get_db()
        try:
            player = _get_player(conn, uid)
            if not player:
                await interaction.response.send_message("You don't have a character yet.", ephemeral=True)
                return
            rows = conn.execute(
                """SELECT item_id, quantity FROM inventory
                   WHERE user_id = ? AND quantity > 0
                   ORDER BY CASE WHEN item_id = 'gold' THEN 0 ELSE 1 END, item_id""",
                (uid,),
            ).fetchall()
        finally:
            conn.close()

        embed = discord.Embed(title=f"{player['name']} — Inventory", color=MMO_COLOR)

        if not rows:
            embed.description = "Your inventory is empty."
        else:
            lines = []
            for row in rows:
                item = ITEMS.get(row["item_id"])
                name = item.name if item else row["item_id"]
                if row["item_id"] == "gold":
                    lines.append(f"💰 **{name}**: {row['quantity']:,}")
                else:
                    lines.append(f"{name}: {row['quantity']:,}")
            embed.description = "\n".join(lines)

        await interaction.response.send_message(embed=embed, ephemeral=True)


    # ── /mmo equip / unequip / gear ──────────────────────────────────────────

    @mmo_only
    @app_commands.command(name="equip", description="Equip an item from your inventory.")
    @app_commands.describe(item="Item to equip")
    async def equip(self, interaction: discord.Interaction, item: str):
        uid = str(interaction.user.id)
        conn = get_db()
        try:
            player = _get_player(conn, uid)
            if not player:
                await interaction.response.send_message("You don't have a character yet.", ephemeral=True)
                return

            item_def = ITEMS.get(item)
            if not item_def or not item_def.equip_slot:
                await interaction.response.send_message("That item can't be equipped.", ephemeral=True)
                return

            inv_row = conn.execute(
                "SELECT quantity FROM inventory WHERE user_id = ? AND item_id = ?", (uid, item)
            ).fetchone()
            if not inv_row or inv_row["quantity"] < 1:
                await interaction.response.send_message(
                    f"You don't have a {item_def.name} in your inventory.", ephemeral=True
                )
                return

            if item_def.skill_req:
                skills = _get_skills(conn, uid)
                for skill_name, req_level in item_def.skill_req.items():
                    current = level_from_xp(skills.get(skill_name, 0))
                    if current < req_level:
                        s_display = SKILLS[skill_name].display if skill_name in SKILLS else skill_name
                        await interaction.response.send_message(
                            f"You need level **{req_level}** {s_display} to equip that (you have {current}).",
                            ephemeral=True,
                        )
                        return

            existing = conn.execute(
                "SELECT item_id FROM equipment WHERE user_id = ? AND slot = ?",
                (uid, item_def.equip_slot),
            ).fetchone()
            old_item_id = existing["item_id"] if existing else None

            if old_item_id:
                _add_item(conn, uid, old_item_id, 1)
                conn.execute(
                    "DELETE FROM equipment WHERE user_id = ? AND slot = ?",
                    (uid, item_def.equip_slot),
                )

            conn.execute(
                "UPDATE inventory SET quantity = quantity - 1 WHERE user_id = ? AND item_id = ?",
                (uid, item),
            )
            conn.execute(
                "INSERT INTO equipment (user_id, slot, item_id) VALUES (?, ?, ?)",
                (uid, item_def.equip_slot, item),
            )
            conn.commit()
        finally:
            conn.close()

        old_name = ITEMS[old_item_id].name if old_item_id and old_item_id in ITEMS else None
        slot_label = item_def.equip_slot.title()
        desc = f"**{slot_label}** slot"
        if old_name:
            desc += f" (replaced {old_name})"

        embed = discord.Embed(title=f"Equipped — {item_def.name}", description=desc, color=MMO_COLOR)
        s = item_def.equip_stats
        stat_lines = []
        if s.attack_bonus:   stat_lines.append(f"Attack +{s.attack_bonus}")
        if s.strength_bonus: stat_lines.append(f"Strength +{s.strength_bonus}")
        if s.defense_bonus:  stat_lines.append(f"Defense +{s.defense_bonus}")
        if s.ranged_bonus:   stat_lines.append(f"Ranged +{s.ranged_bonus}")
        if s.magic_bonus:    stat_lines.append(f"Magic +{s.magic_bonus}")
        if stat_lines:
            embed.add_field(name="Bonuses", value="  ·  ".join(stat_lines), inline=False)

        await interaction.response.send_message(embed=embed, ephemeral=True)

    @equip.autocomplete("item")
    async def equip_autocomplete(self, interaction: discord.Interaction, current: str):
        uid = str(interaction.user.id)
        conn = get_db()
        try:
            rows = conn.execute(
                "SELECT item_id FROM inventory WHERE user_id = ? AND quantity > 0", (uid,)
            ).fetchall()
        finally:
            conn.close()
        return [
            app_commands.Choice(name=ITEMS[r["item_id"]].name, value=r["item_id"])
            for r in rows
            if r["item_id"] in ITEMS and ITEMS[r["item_id"]].equip_slot
            and current.lower() in ITEMS[r["item_id"]].name.lower()
        ][:25]

    @mmo_only
    @app_commands.command(name="unequip", description="Unequip an item, returning it to your inventory.")
    @app_commands.describe(slot="Slot to unequip")
    async def unequip(self, interaction: discord.Interaction, slot: str):
        uid = str(interaction.user.id)
        conn = get_db()
        try:
            player = _get_player(conn, uid)
            if not player:
                await interaction.response.send_message("You don't have a character yet.", ephemeral=True)
                return

            equip_row = conn.execute(
                "SELECT item_id FROM equipment WHERE user_id = ? AND slot = ?", (uid, slot)
            ).fetchone()
            if not equip_row:
                await interaction.response.send_message(f"Nothing equipped in {slot}.", ephemeral=True)
                return

            item_id = equip_row["item_id"]
            _add_item(conn, uid, item_id, 1)
            conn.execute("DELETE FROM equipment WHERE user_id = ? AND slot = ?", (uid, slot))
            conn.commit()
        finally:
            conn.close()

        item_name = ITEMS[item_id].name if item_id in ITEMS else item_id
        await interaction.response.send_message(
            f"Unequipped **{item_name}** — returned to inventory.", ephemeral=True
        )

    @unequip.autocomplete("slot")
    async def unequip_autocomplete(self, interaction: discord.Interaction, current: str):
        uid = str(interaction.user.id)
        conn = get_db()
        try:
            rows = conn.execute(
                "SELECT slot, item_id FROM equipment WHERE user_id = ?", (uid,)
            ).fetchall()
        finally:
            conn.close()
        return [
            app_commands.Choice(
                name=f"{r['slot'].title()} ({ITEMS[r['item_id']].name if r['item_id'] in ITEMS else r['item_id']})",
                value=r["slot"],
            )
            for r in rows
            if current.lower() in r["slot"]
        ][:25]

    @mmo_only
    @app_commands.command(name="gear", description="View your equipped items and total stat bonuses.")
    async def gear(self, interaction: discord.Interaction):
        uid = str(interaction.user.id)
        conn = get_db()
        try:
            player = _get_player(conn, uid)
            if not player:
                await interaction.response.send_message("You don't have a character yet.", ephemeral=True)
                return
            rows = conn.execute(
                "SELECT slot, item_id FROM equipment WHERE user_id = ? ORDER BY slot", (uid,)
            ).fetchall()
        finally:
            conn.close()

        embed = discord.Embed(title=f"{player['name']} — Gear", color=MMO_COLOR)
        if not rows:
            embed.description = "Nothing equipped."
        else:
            slot_lines = []
            atk = str_b = def_b = rng = mag = 0
            for row in rows:
                item_def = ITEMS.get(row["item_id"])
                name = item_def.name if item_def else row["item_id"]
                slot_lines.append(f"**{row['slot'].title()}** — {name}")
                if item_def:
                    s = item_def.equip_stats
                    atk   += s.attack_bonus
                    str_b += s.strength_bonus
                    def_b += s.defense_bonus
                    rng   += s.ranged_bonus
                    mag   += s.magic_bonus

            embed.add_field(name="Slots", value="\n".join(slot_lines), inline=True)

            stat_lines = []
            if atk:   stat_lines.append(f"Attack +{atk}")
            if str_b: stat_lines.append(f"Strength +{str_b}")
            if def_b: stat_lines.append(f"Defense +{def_b}")
            if rng:   stat_lines.append(f"Ranged +{rng}")
            if mag:   stat_lines.append(f"Magic +{mag}")
            if stat_lines:
                embed.add_field(name="Total bonuses", value="\n".join(stat_lines), inline=True)

        await interaction.response.send_message(embed=embed)

    # ── /mmo flavor (staff) ──────────────────────────────────────────────────

    flavor_group = app_commands.Group(
        name="flavor",
        description="Manage activity flavor text.",
    )
    flavor_group.default_member_permissions = discord.Permissions(manage_guild=True)

    @flavor_group.command(name="list", description="List flavor lines for an activity.")
    @app_commands.describe(activity="Activity ID to inspect")
    async def flavor_list(self, interaction: discord.Interaction, activity: str):
        from .flavor import _FLAVOR
        conn = get_db()
        try:
            db_rows = conn.execute(
                "SELECT id, text FROM activity_flavor WHERE activity_id = ? ORDER BY id",
                (activity,),
            ).fetchall()
        finally:
            conn.close()

        hardcoded = _FLAVOR.get(activity, [])
        embed = discord.Embed(title=f"Flavor — {activity}", color=MMO_COLOR)

        if hardcoded:
            embed.add_field(
                name=f"Hardcoded ({len(hardcoded)})",
                value="\n".join(f"• {l}" for l in hardcoded),
                inline=False,
            )
        if db_rows:
            embed.add_field(
                name=f"Added via bot ({len(db_rows)})",
                value="\n".join(f"`{r['id']}` {r['text']}" for r in db_rows),
                inline=False,
            )
        if not hardcoded and not db_rows:
            embed.description = "No flavor lines for this activity."

        await interaction.response.send_message(embed=embed, ephemeral=True)

    @flavor_list.autocomplete("activity")
    async def flavor_list_autocomplete(self, interaction: discord.Interaction, current: str):
        return [
            app_commands.Choice(name=a_id, value=a_id)
            for a_id in ACTIVITIES
            if current.lower() in a_id.lower()
        ][:25]

    @flavor_group.command(name="add", description="Add a flavor line for an activity.")
    @app_commands.describe(activity="Activity ID", text="The flavor line to add")
    async def flavor_add(self, interaction: discord.Interaction, activity: str, text: str):
        if activity not in ACTIVITIES:
            await interaction.response.send_message(f"Unknown activity `{activity}`.", ephemeral=True)
            return
        if len(text) > 300:
            await interaction.response.send_message("Text must be 300 characters or fewer.", ephemeral=True)
            return

        conn = get_db()
        try:
            cursor = conn.execute(
                "INSERT INTO activity_flavor (activity_id, text, added_by) VALUES (?, ?, ?)",
                (activity, text, str(interaction.user.id)),
            )
            new_id = cursor.lastrowid
            conn.commit()
        finally:
            conn.close()

        await interaction.response.send_message(
            f"Added flavor line `#{new_id}` to `{activity}`.", ephemeral=True
        )

    @flavor_add.autocomplete("activity")
    async def flavor_add_autocomplete(self, interaction: discord.Interaction, current: str):
        return [
            app_commands.Choice(name=a_id, value=a_id)
            for a_id in ACTIVITIES
            if current.lower() in a_id.lower()
        ][:25]

    @flavor_group.command(name="remove", description="Remove a flavor line by its DB ID.")
    @app_commands.describe(id="The numeric ID shown in /mmo flavor list")
    async def flavor_remove(self, interaction: discord.Interaction, id: int):
        conn = get_db()
        try:
            row = conn.execute(
                "SELECT activity_id, text FROM activity_flavor WHERE id = ?", (id,)
            ).fetchone()
            if not row:
                await interaction.response.send_message(f"No flavor line with ID `{id}`.", ephemeral=True)
                return
            conn.execute("DELETE FROM activity_flavor WHERE id = ?", (id,))
            conn.commit()
        finally:
            conn.close()

        await interaction.response.send_message(
            f"Removed line `#{id}` from `{row['activity_id']}`:\n> {row['text']}",
            ephemeral=True,
        )

    # ── /mmo faction ─────────────────────────────────────────────────────────

    @mmo_only
    @app_commands.command(name="faction", description="View factions or join one.")
    @app_commands.describe(join="Faction to join (leave blank to just browse)")
    async def faction(self, interaction: discord.Interaction, join: str | None = None):
        uid = str(interaction.user.id)
        conn = get_db()
        try:
            player = _get_player(conn, uid)
            if not player:
                await interaction.response.send_message("You don't have a character yet. Use `/start` to make one.", ephemeral=True)
                return

            if join is None:
                # Faction standings: member count + total XP
                stats = {
                    r["faction_id"]: {"n": r["n"], "xp": r["total_xp"] or 0}
                    for r in conn.execute(
                        "SELECT p.faction_id, COUNT(*) AS n, "
                        "COALESCE(SUM(ps.xp_sum), 0) AS total_xp "
                        "FROM players p "
                        "LEFT JOIN (SELECT user_id, SUM(xp) AS xp_sum FROM player_skills GROUP BY user_id) ps "
                        "ON p.user_id = ps.user_id "
                        "WHERE p.faction_id IS NOT NULL "
                        "GROUP BY p.faction_id"
                    ).fetchall()
                }
                # Determine leading faction by total XP
                leader = max(stats, key=lambda fid: stats[fid]["xp"], default=None) if stats else None

                switch_note = ""
                if player["faction_id"] and player["faction_switch_free"]:
                    switch_note = "\n*You have one free faction switch available — use `/faction join <name>`.*"
                elif not player["faction_id"]:
                    switch_note = "\n*Use `/faction join <name>` to join a faction.*"
                embed = discord.Embed(title="Factions", description=switch_note.strip() or None, color=MMO_COLOR)
                for f in FACTIONS.values():
                    bonus_names = ", ".join(SKILLS[s].display for s in f.bonus_skills if s in SKILLS)
                    s = stats.get(f.id, {"n": 0, "xp": 0})
                    tags = []
                    if player["faction_id"] == f.id:
                        tags.append("*(yours)*")
                    if f.id == leader:
                        tags.append("🏆 **Leading**")
                    tag_str = "  " + " ".join(tags) if tags else ""
                    value = (
                        f"{f.description}\n"
                        f"**Bonus skills:** {bonus_names}\n"
                        f"**Perk:** {f.perk}\n"
                        f"**Members:** {s['n']}  |  **Total XP:** {s['xp']:,}{tag_str}"
                    )
                    embed.add_field(name=f"{f.emoji} {f.name}", value=value, inline=False)
                await interaction.response.send_message(embed=embed)
                return

            join = join.lower()
            if join not in FACTIONS:
                names = ", ".join(FACTIONS.keys())
                await interaction.response.send_message(f"Unknown faction. Options: {names}", ephemeral=True)
                return

            if player["faction_id"] == join:
                await interaction.response.send_message(f"You're already in {FACTIONS[join].name}.", ephemeral=True)
                return

            if player["faction_id"] and not player["faction_switch_free"]:
                await interaction.response.send_message(
                    "You've used your free faction switch. Switching again will be possible between seasons.",
                    ephemeral=True,
                )
                return

            conn.execute("UPDATE players SET faction_id = ?, faction_switch_free = 0 WHERE user_id = ?", (join, uid))
            conn.commit()
        finally:
            conn.close()

        f = FACTIONS[join]
        bonus_names = ", ".join(SKILLS[s].display for s in f.bonus_skills if s in SKILLS)
        was_switch = bool(player["faction_id"])
        embed = discord.Embed(
            title=f"{f.emoji} {'Switched to' if was_switch else 'Joined'} {f.name}",
            description=f.description,
            color=f.color,
        )
        embed.add_field(name="Bonus skills (1.2× XP)", value=bonus_names, inline=False)
        embed.add_field(name="Faction perk", value=f.perk, inline=False)
        if was_switch:
            embed.set_footer(text="You've used your one free faction switch.")
        await interaction.response.send_message(embed=embed)

    @faction.autocomplete("join")
    async def faction_autocomplete(self, interaction: discord.Interaction, current: str):
        return [
            app_commands.Choice(name=f.name, value=f.id)
            for f in FACTIONS.values()
            if current.lower() in f.name.lower()
        ]

    # ── /mmo origin ───────────────────────────────────────────────────────────

    ORIGIN_CHANGE_COST = 500

    @mmo_only
    @app_commands.command(name="origin", description="Browse origins or change yours for 500 gold.")
    @app_commands.describe(change="Origin to change to (costs 500 gold)")
    async def origin_cmd(self, interaction: discord.Interaction, change: str | None = None):
        uid = str(interaction.user.id)
        conn = get_db()
        try:
            player = _get_player(conn, uid)
            if not player:
                await interaction.response.send_message("You need a character first.", ephemeral=True)
                return

            if change is None:
                no_origin = player["origin_id"] is None
                desc = (
                    "You haven't chosen an origin yet — pick one free with `/origin <name>`."
                    if no_origin else
                    f"Change your origin with `/origin <name>` for **{self.ORIGIN_CHANGE_COST} gold**."
                )
                embed = discord.Embed(title="Origins", description=desc, color=MMO_COLOR)
                for o in ORIGINS.values():
                    val = f"*{o.tagline}*\n{o.description}"
                    if player["origin_id"] == o.id:
                        val += "\n*(current)*"
                    embed.add_field(name=f"{o.emoji} {o.name}", value=val, inline=False)
                await interaction.response.send_message(embed=embed, ephemeral=True)
                return

            origin = ORIGINS.get(change)
            if not origin:
                names = ", ".join(ORIGINS.keys())
                await interaction.response.send_message(f"Unknown origin. Options: {names}", ephemeral=True)
                return
            if player["origin_id"] == change:
                await interaction.response.send_message("You already have that origin.", ephemeral=True)
                return

            free = player["origin_id"] is None  # First-time pick is free

            if not free:
                gold_row = conn.execute(
                    "SELECT quantity FROM inventory WHERE user_id = ? AND item_id = 'gold'", (uid,)
                ).fetchone()
                gold = gold_row["quantity"] if gold_row else 0
                if gold < self.ORIGIN_CHANGE_COST:
                    await interaction.response.send_message(
                        f"You need **{self.ORIGIN_CHANGE_COST}g** to change origins (you have {gold}g).",
                        ephemeral=True,
                    )
                    return
                conn.execute(
                    "UPDATE inventory SET quantity = quantity - ? WHERE user_id = ? AND item_id = 'gold'",
                    (self.ORIGIN_CHANGE_COST, uid),
                )

            conn.execute("UPDATE players SET origin_id = ? WHERE user_id = ?", (change, uid))
            conn.commit()
        finally:
            conn.close()

        embed = discord.Embed(
            title=f"Origin set to {origin.emoji} {origin.name}" if free else f"Origin changed to {origin.emoji} {origin.name}",
            description=origin.description,
            color=MMO_COLOR,
        )
        if not free:
            embed.set_footer(text=f"-{self.ORIGIN_CHANGE_COST} gold")
        await interaction.response.send_message(embed=embed)

    @origin_cmd.autocomplete("change")
    async def origin_autocomplete(self, interaction: discord.Interaction, current: str):
        return [
            app_commands.Choice(name=f"{o.emoji} {o.name}", value=o.id)
            for o in ORIGINS.values()
            if current.lower() in o.name.lower()
        ]

    # ── /mmo roster ───────────────────────────────────────────────────────────

    @mmo_only
    @app_commands.command(name="roster", description="See all players and their factions.")
    async def roster(self, interaction: discord.Interaction):
        conn = get_db()
        try:
            rows = conn.execute(
                """SELECT user_id, name, faction_id,
                          (SELECT SUM(xp) FROM player_skills WHERE user_id = players.user_id) AS total_xp
                   FROM players ORDER BY faction_id NULLS LAST, total_xp DESC"""
            ).fetchall()
        finally:
            conn.close()

        if not rows:
            await interaction.response.send_message("No characters yet.", ephemeral=True)
            return

        def _member_line(row) -> str:
            member = interaction.guild.get_member(int(row["user_id"])) if interaction.guild else None
            disc = f" *({member.display_name})*" if member else ""
            return f"{row['name']}{disc}"

        embed = discord.Embed(title="Veilwatch Roster", color=MMO_COLOR)

        for faction_id, f in FACTIONS.items():
            members = [r for r in rows if r["faction_id"] == faction_id]
            if members:
                embed.add_field(
                    name=f"{f.emoji} {f.name} ({len(members)})",
                    value="\n".join(_member_line(r) for r in members),
                    inline=True,
                )

        unaffiliated = [r for r in rows if not r["faction_id"]]
        if unaffiliated:
            embed.add_field(
                name=f"Unaffiliated ({len(unaffiliated)})",
                value="\n".join(_member_line(r) for r in unaffiliated),
                inline=True,
            )

        await interaction.response.send_message(embed=embed)

    # ── /mmo leaderboard ──────────────────────────────────────────────────────

    @mmo_only
    @app_commands.command(name="leaderboard", description="Top players in a skill.")
    @app_commands.describe(skill="Skill to rank by")
    async def leaderboard(self, interaction: discord.Interaction, skill: str):
        if skill not in SKILLS:
            await interaction.response.send_message("Unknown skill.", ephemeral=True)
            return

        conn = get_db()
        try:
            rows = conn.execute(
                """SELECT p.user_id, p.name, ps.xp
                   FROM player_skills ps
                   JOIN players p ON p.user_id = ps.user_id
                   WHERE ps.skill = ?
                   ORDER BY ps.xp DESC LIMIT 10""",
                (skill,),
            ).fetchall()
        finally:
            conn.close()

        skill_def = SKILLS[skill]
        embed = discord.Embed(
            title=f"{skill_def.display} Leaderboard",
            color=MMO_COLOR,
        )

        if not rows:
            embed.description = "No one has trained this skill yet."
        else:
            medals = ["🥇", "🥈", "🥉"]
            lines = []
            for i, row in enumerate(rows):
                rank = medals[i] if i < 3 else f"`{i+1}.`"
                lvl = level_from_xp(row["xp"])
                member = interaction.guild.get_member(int(row["user_id"])) if interaction.guild else None
                disc = f" *({member.display_name})*" if member else ""
                lines.append(f"{rank} **{row['name']}**{disc} — Lv {lvl} ({row['xp']:,} XP)")
            embed.description = "\n".join(lines)

        await interaction.response.send_message(embed=embed)

    @leaderboard.autocomplete("skill")
    async def leaderboard_autocomplete(self, interaction: discord.Interaction, current: str):
        return [
            app_commands.Choice(name=s.display, value=s.name)
            for s in SKILLS.values()
            if current.lower() in s.display.lower()
        ][:25]

    # ── /mmo lookup ───────────────────────────────────────────────────────────

    lookup_group = MMOGroup(name="lookup", description="Look up items and skill training info.")

    @lookup_group.command(name="item", description="Look up an item — how to get it, what it's used for.")
    @app_commands.describe(item="Item to look up")
    async def item_lookup(self, interaction: discord.Interaction, item: str):
        item_def = ITEMS.get(item)
        if not item_def:
            await interaction.response.send_message("Unknown item. Try the item ID (e.g. `bronze_sword`).", ephemeral=True)
            return

        shop_price = max(1, int(item_def.value * self.SHOP_RATE))
        info_lines = [f"*{item_def.description}*", f"**Category:** {item_def.category}"]
        if item_def.value > 0:
            info_lines.append(f"**Base value:** {item_def.value}g  |  **Shop sells for:** {shop_price}g")
        if item_def.heals:
            info_lines.append(f"**Heals:** {item_def.heals} HP")
        if item_def.equip_slot:
            info_lines.append(f"**Equip slot:** {item_def.equip_slot}")
            s = item_def.equip_stats
            bonuses = []
            if s.attack_bonus:   bonuses.append(f"Attack +{s.attack_bonus}")
            if s.strength_bonus: bonuses.append(f"Strength +{s.strength_bonus}")
            if s.defense_bonus:  bonuses.append(f"Defence +{s.defense_bonus}")
            if s.ranged_bonus:   bonuses.append(f"Ranged +{s.ranged_bonus}")
            if s.magic_bonus:    bonuses.append(f"Magic +{s.magic_bonus}")
            if s.prayer_bonus:   bonuses.append(f"Prayer +{s.prayer_bonus}")
            if bonuses:
                info_lines.append(f"**Bonuses:** {', '.join(bonuses)}")
        if item_def.skill_req:
            reqs = ", ".join(
                f"Level {lvl} {SKILLS[sk].display if sk in SKILLS else sk}"
                for sk, lvl in item_def.skill_req.items()
            )
            info_lines.append(f"**Requires:** {reqs}")

        embed = discord.Embed(title=item_def.name, description="\n".join(info_lines), color=MMO_COLOR)

        # Where to get it: activities that drop it
        sources = [a for a in ACTIVITIES.values() if any(d.item_id == item for d in a.loot_table)]
        if sources:
            source_lines = [
                f"{a.name} ({SKILLS[a.skill].display if a.skill in SKILLS else a.skill}, lv {a.level_req})"
                for a in sorted(sources, key=lambda a: a.level_req)[:6]
            ]
            embed.add_field(name="Dropped by", value="\n".join(source_lines), inline=False)

        # Recipes that produce it
        produces = [r for r in RECIPES.values() if r.output_item == item]
        if produces:
            lines = []
            for r in produces[:4]:
                ing = ", ".join(
                    f"{q}× {ITEMS[i].name if i in ITEMS else i}" for i, q in r.ingredients
                )
                skill_disp = SKILLS[r.skill].display if r.skill in SKILLS else r.skill
                lines.append(f"`/craft {r.id}` — {ing} (lv {r.level_req} {skill_disp})")
            embed.add_field(name="Crafted via", value="\n".join(lines), inline=False)

        # Activities that consume it
        consumes_in = [a for a in ACTIVITIES.values() if any(c[0] == item for c in a.consumes)]
        if consumes_in:
            lines = [
                f"{a.name} ({SKILLS[a.skill].display if a.skill in SKILLS else a.skill})"
                for a in sorted(consumes_in, key=lambda a: a.level_req)[:5]
            ]
            embed.add_field(name="Used by activities", value="\n".join(lines), inline=False)

        # Recipes that use it as an ingredient
        used_in = [r for r in RECIPES.values() if any(i == item for i, _ in r.ingredients)]
        if used_in:
            lines = [
                f"`/craft {r.id}` → {ITEMS[r.output_item].name if r.output_item in ITEMS else r.output_item}"
                for r in used_in[:5]
            ]
            embed.add_field(name="Used in recipes", value="\n".join(lines), inline=False)

        await interaction.response.send_message(embed=embed, ephemeral=True)

    @item_lookup.autocomplete("item")
    async def item_lookup_autocomplete(self, interaction: discord.Interaction, current: str):
        return [
            app_commands.Choice(name=itm.name, value=iid)
            for iid, itm in ITEMS.items()
            if current.lower() in itm.name.lower() or current.lower() in iid.lower()
        ][:25]

    # ── /mmo lookup skill ─────────────────────────────────────────────────────

    @lookup_group.command(name="skill", description="Training guide for a skill — activities, recipes, XP rates, and quests.")
    @app_commands.describe(skill="Skill to look up")
    async def wiki(self, interaction: discord.Interaction, skill: str):
        if skill not in SKILLS:
            await interaction.response.send_message("Unknown skill.", ephemeral=True)
            return

        sk = SKILLS[skill]
        activities = BY_SKILL.get(skill, [])
        recipes = sorted(RECIPES_BY_SKILL.get(skill, []), key=lambda r: r.level_req)
        related_quests = [q for q in QUESTS.values() if any(s == skill for s, _ in q.reward_xp)]
        faction_bonuses = [f for f in FACTIONS.values() if skill in f.bonus_skills]

        _CAT_EMOJI = {"combat": "⚔️", "gathering": "🌲", "processing": "🔥", "support": "📚"}
        cat_emoji = _CAT_EMOJI.get(sk.category, "📋")

        embed = discord.Embed(
            title=f"{cat_emoji} {sk.display}",
            description=f"*{sk.description}*\n**Category:** {sk.category.capitalize()}",
            color=MMO_COLOR,
        )

        if faction_bonuses:
            embed.add_field(
                name="Faction Bonus (1.2× XP)",
                value="  ".join(f"{f.emoji} {f.name}" for f in faction_bonuses),
                inline=False,
            )

        # For combat skills that share combat areas, show appropriate activities/notes
        if skill == "guard":
            embed.add_field(
                name="Training",
                value="Guard trains passively at 25% rate alongside any combat skill (Swordplay, Marksmanship, Spellcraft).",
                inline=False,
            )
            activities = []  # suppress normal display
        elif skill in ("marksmanship", "spellcraft"):
            weapon = "a bow" if skill == "marksmanship" else "a staff"
            cons_field = "consumes_ranged" if skill == "marksmanship" else "consumes_magic"
            combat_areas = [a for a in ACTIVITIES.values() if a.combat_area]
            act_lines = [f"*Equip {weapon} to train {sk.display} at any combat area:*"]
            for a in sorted(combat_areas, key=lambda x: x.level_req):
                cons = getattr(a, cons_field, ())
                cons_str = ", ".join(f"{q}× {ITEMS[i].name if i in ITEMS else i}" for i, q in cons)
                line = f"**Lv {a.level_req}** — {a.name} · **{a.xp_per_hour:,.0f} XP/hr**"
                if cons_str:
                    line += f"\n  ↳ Needs: {cons_str}/hr"
                act_lines.append(line)
            full = "\n".join(act_lines)
            if len(full) <= 1024:
                embed.add_field(name="Training Activities", value=full, inline=False)
            else:
                mid = len(act_lines) // 2
                embed.add_field(name="Training Activities", value="\n".join(act_lines[:mid]), inline=False)
                embed.add_field(name="\u200b", value="\n".join(act_lines[mid:]), inline=False)
            activities = []  # suppress normal display

        if activities:
            act_lines = []
            for a in activities:
                line = f"**Lv {a.level_req}** — {a.name} · **{a.xp_per_hour:,.0f} XP/hr**"
                if a.consumes:
                    cons = ", ".join(
                        f"{q}× {ITEMS[i].name if i in ITEMS else i}" for i, q in a.consumes
                    )
                    line += f"\n  ↳ Needs: {cons}/hr"
                if a.combat_area:
                    line += " · ⚔️ equip weapon to choose skill"
                if a.hp_per_hour > 0:
                    line += f" · 🍖 {a.hp_per_hour} HP/hr"
                if a.loot_table:
                    main_drops = ", ".join(
                        f"{d.min_qty}–{d.max_qty}× {ITEMS[d.item_id].name if d.item_id in ITEMS else d.item_id}"
                        for d in a.loot_table[:3]
                    )
                    line += f"\n  ↳ Drops: {main_drops}"
                act_lines.append(line)
            # Split into chunks if many activities (field limit 1024 chars)
            full = "\n".join(act_lines)
            if len(full) <= 1024:
                embed.add_field(name="Training Activities", value=full, inline=False)
            else:
                mid = len(act_lines) // 2
                embed.add_field(name="Training Activities", value="\n".join(act_lines[:mid]), inline=False)
                embed.add_field(name="\u200b", value="\n".join(act_lines[mid:]), inline=False)

        if recipes:
            rec_lines = []
            for r in recipes[:15]:
                ing = ", ".join(
                    f"{q}× {ITEMS[i].name if i in ITEMS else i}" for i, q in r.ingredients
                )
                output = ITEMS[r.output_item].name if r.output_item in ITEMS else r.output_item
                rec_lines.append(f"**Lv {r.level_req}** — {output} · {ing} · {r.xp_reward} XP")
            full = "\n".join(rec_lines)
            if len(full) <= 1024:
                embed.add_field(name="Craftable Items (`/craft`)", value=full, inline=False)
            else:
                mid = len(rec_lines) // 2
                embed.add_field(name="Craftable Items (`/craft`)", value="\n".join(rec_lines[:mid]), inline=False)
                embed.add_field(name="\u200b", value="\n".join(rec_lines[mid:]), inline=False)

        if related_quests:
            q_lines = []
            for q in related_quests:
                xp = next(x for s, x in q.reward_xp if s == skill)
                q_lines.append(
                    f"{TIER_EMOJI.get(q.tier, '')} {q.emoji} **{q.name}** *(+{xp:,} XP · {q.tier})*"
                )
            embed.add_field(name="Quests That Reward XP", value="\n".join(q_lines), inline=False)

        embed.set_footer(text="/mmo lookup item <name> for item details · /mmo quest list skill:<name> to filter quests")
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @wiki.autocomplete("skill")
    async def wiki_autocomplete(self, interaction: discord.Interaction, current: str):
        return [
            app_commands.Choice(name=s.display, value=s.name)
            for s in SKILLS.values()
            if current.lower() in s.display.lower()
        ][:25]

    # ── /mmo guide ────────────────────────────────────────────────────────────

    @mmo_only
    @app_commands.command(name="guide", description="Browse the Veilwatch player guide.")
    @app_commands.describe(topic="Topic to open (optional — defaults to Getting Started)")
    async def guide(self, interaction: discord.Interaction, topic: str | None = None):
        t = _GUIDE_BY_ID.get(topic or "start", _GUIDE_TOPICS[0])
        await interaction.response.send_message(
            embed=_guide_embed(t),
            view=GuideView(),
            ephemeral=True,
        )

    @guide.autocomplete("topic")
    async def guide_autocomplete(self, interaction: discord.Interaction, current: str):
        return [
            app_commands.Choice(name=f"{t['emoji']} {t['label']}", value=t["id"])
            for t in _GUIDE_TOPICS
            if current.lower() in t["label"].lower()
        ][:25]

    # ── /mmo contracts ────────────────────────────────────────────────────────

    @mmo_only
    @app_commands.command(name="contracts", description="View your daily contract board.")
    async def contracts_cmd(self, interaction: discord.Interaction):
        uid = str(interaction.user.id)
        conn = get_db()
        try:
            player = _get_player(conn, uid)
            if not player:
                await interaction.response.send_message("No character yet. Use `/start`.", ephemeral=True)
                return
            skills = _get_skills(conn, uid)
            board = _get_or_generate_contracts(conn, uid, skills)
            conn.commit()
        finally:
            conn.close()

        now = utcnow()
        if board:
            earliest = min(
                datetime.fromisoformat(c["issued_at"]).replace(tzinfo=timezone.utc)
                for c in board
            )
            refresh_at = earliest + timedelta(hours=CONTRACT_REFRESH_HOURS)
            remaining  = max(timedelta(0), refresh_at - now)
            rh = int(remaining.total_seconds() // 3600)
            rm = int((remaining.total_seconds() % 3600) // 60)
            refresh_str = f"refreshes in {rh}h {rm}m" if remaining.total_seconds() > 0 else "ready to refresh"
        else:
            refresh_str = "no contracts"

        contracts_xp = skills.get("contracts", 0)
        contracts_lvl = level_from_xp(contracts_xp)

        embed = discord.Embed(
            title=f"📋 Contract Board  ({refresh_str})",
            color=MMO_COLOR,
        )

        if not board:
            embed.description = "No contracts available yet."
        else:
            sections = []
            for c in board:
                item_def = ITEMS.get(c["item_id"])
                iname    = item_def.name if item_def else c["item_id"]
                skill_def = SKILLS.get(c["skill"])
                sname    = skill_def.display if skill_def else c["skill"]
                prog     = c["progress"]
                tgt      = c["target_qty"]
                bar      = _progress_bar(prog, tgt)
                pct      = int(prog / tgt * 100) if tgt > 0 else 100

                if c["completed"]:
                    sections.append(f"✅ ~~{tgt:,}× {iname}~~ — _completed_")
                else:
                    sections.append(
                        f"**{tgt:,}× {iname}** _{sname}_\n"
                        f"{bar} {prog:,}/{tgt:,} ({pct}%)\n"
                        f"Reward: **{c['reward_xp']:,} XP** · **{c['reward_gold']:,}g**"
                    )
            embed.description = "\n\n".join(sections)

        embed.set_footer(text=f"Contracts lv {contracts_lvl} · Board refreshes every 24h · Progress tracked automatically on /mmo collect")
        await interaction.response.send_message(embed=embed, ephemeral=True)

    # ── /mmo loadout ──────────────────────────────────────────────────────────

    loadout_group = MMOGroup(
        name="loadout",
        description="Save and swap equipment loadouts.",
    )

    @loadout_group.command(name="save", description="Save your current gear as a named loadout.")
    @app_commands.describe(name="Loadout name (e.g. 'melee', 'range', 'magic')")
    async def loadout_save(self, interaction: discord.Interaction, name: str):
        if len(name) > 24:
            await interaction.response.send_message("Name must be 24 characters or fewer.", ephemeral=True)
            return
        uid = str(interaction.user.id)
        conn = get_db()
        try:
            player = _get_player(conn, uid)
            if not player:
                await interaction.response.send_message("No character yet.", ephemeral=True)
                return

            # Check slot count (don't count the one being overwritten)
            count = conn.execute(
                "SELECT COUNT(*) AS n FROM loadouts WHERE user_id = ? AND name != ?", (uid, name)
            ).fetchone()["n"]
            if count >= LOADOUT_MAX_SLOTS:
                await interaction.response.send_message(
                    f"You already have {LOADOUT_MAX_SLOTS} loadouts. Delete one first with `/loadout delete`.",
                    ephemeral=True,
                )
                return

            rows = conn.execute(
                "SELECT slot, item_id FROM equipment WHERE user_id = ?", (uid,)
            ).fetchall()
            gear = {r["slot"]: r["item_id"] for r in rows}
            if not gear:
                await interaction.response.send_message("Nothing equipped to save.", ephemeral=True)
                return

            conn.execute(
                """INSERT INTO loadouts (user_id, name, gear_json, saved_at)
                   VALUES (?, ?, ?, ?)
                   ON CONFLICT(user_id, name) DO UPDATE SET gear_json = excluded.gear_json, saved_at = excluded.saved_at""",
                (uid, name, json.dumps(gear), utcnow().isoformat()),
            )
            conn.commit()
        finally:
            conn.close()

        slots_used = [f"{s.title()}: {ITEMS[i].name if i in ITEMS else i}" for s, i in gear.items()]
        embed = discord.Embed(title=f"Loadout Saved — {name}", color=MMO_COLOR)
        embed.description = "\n".join(slots_used)
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @loadout_group.command(name="load", description="Swap to a saved loadout.")
    @app_commands.describe(name="Loadout to equip")
    async def loadout_load(self, interaction: discord.Interaction, name: str):
        uid = str(interaction.user.id)
        conn = get_db()
        try:
            player = _get_player(conn, uid)
            if not player:
                await interaction.response.send_message("No character yet.", ephemeral=True)
                return

            row = conn.execute(
                "SELECT gear_json FROM loadouts WHERE user_id = ? AND name = ?", (uid, name)
            ).fetchone()
            if not row:
                await interaction.response.send_message(f"No loadout named **{name}**.", ephemeral=True)
                return

            target_gear: dict[str, str] = json.loads(row["gear_json"])

            # Check all items exist in inventory (or current equipment)
            skills = _get_skills(conn, uid)
            current_equip = {r["slot"]: r["item_id"] for r in conn.execute(
                "SELECT slot, item_id FROM equipment WHERE user_id = ?", (uid,)
            ).fetchall()}

            missing = []
            for slot, item_id in target_gear.items():
                # Item is fine if it's already equipped in that slot
                if current_equip.get(slot) == item_id:
                    continue
                # Otherwise must be in inventory
                inv = conn.execute(
                    "SELECT quantity FROM inventory WHERE user_id = ? AND item_id = ?", (uid, item_id)
                ).fetchone()
                if not inv or inv["quantity"] < 1:
                    item_def = ITEMS.get(item_id)
                    missing.append(item_def.name if item_def else item_id)

            if missing:
                await interaction.response.send_message(
                    f"Missing from inventory: {', '.join(missing)}", ephemeral=True
                )
                return

            # Check skill requirements for all target items
            for slot, item_id in target_gear.items():
                item_def = ITEMS.get(item_id)
                if item_def and item_def.skill_req:
                    for skill_name, req_level in item_def.skill_req.items():
                        if level_from_xp(skills.get(skill_name, 0)) < req_level:
                            s_disp = SKILLS[skill_name].display if skill_name in SKILLS else skill_name
                            await interaction.response.send_message(
                                f"You need level {req_level} {s_disp} to equip {item_def.name}.", ephemeral=True
                            )
                            return

            # Unequip everything into inventory (except items going straight into the new loadout)
            for slot, old_item in current_equip.items():
                if target_gear.get(slot) != old_item:
                    _add_item(conn, uid, old_item, 1)
            conn.execute("DELETE FROM equipment WHERE user_id = ?", (uid,))

            # Equip all items from the loadout
            for slot, item_id in target_gear.items():
                if current_equip.get(slot) != item_id:
                    conn.execute(
                        "UPDATE inventory SET quantity = quantity - 1 WHERE user_id = ? AND item_id = ?",
                        (uid, item_id),
                    )
                conn.execute(
                    "INSERT INTO equipment (user_id, slot, item_id) VALUES (?, ?, ?)",
                    (uid, slot, item_id),
                )

            conn.commit()
        finally:
            conn.close()

        lines = [
            f"**{s.title()}** — {ITEMS[i].name if i in ITEMS else i}"
            for s, i in target_gear.items()
        ]
        embed = discord.Embed(title=f"Loadout Equipped — {name}", color=MMO_COLOR)
        embed.description = "\n".join(lines)
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @loadout_load.autocomplete("name")
    async def loadout_load_autocomplete(self, interaction: discord.Interaction, current: str):
        uid = str(interaction.user.id)
        conn = get_db()
        try:
            rows = conn.execute(
                "SELECT name FROM loadouts WHERE user_id = ?", (uid,)
            ).fetchall()
        finally:
            conn.close()
        return [
            app_commands.Choice(name=r["name"], value=r["name"])
            for r in rows if current.lower() in r["name"].lower()
        ][:25]

    @loadout_group.command(name="list", description="See your saved loadouts.")
    async def loadout_list(self, interaction: discord.Interaction):
        uid = str(interaction.user.id)
        conn = get_db()
        try:
            rows = conn.execute(
                "SELECT name, gear_json FROM loadouts WHERE user_id = ? ORDER BY saved_at", (uid,)
            ).fetchall()
        finally:
            conn.close()

        embed = discord.Embed(
            title=f"Loadouts ({len(rows)}/{LOADOUT_MAX_SLOTS} slots)", color=MMO_COLOR
        )
        if not rows:
            embed.description = "No loadouts saved. Use `/loadout save <name>`."
        else:
            for row in rows:
                gear = json.loads(row["gear_json"])
                lines = [
                    f"{s.title()}: {ITEMS[i].name if i in ITEMS else i}"
                    for s, i in gear.items()
                ]
                embed.add_field(name=row["name"], value="\n".join(lines), inline=True)
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @loadout_group.command(name="delete", description="Delete a saved loadout.")
    @app_commands.describe(name="Loadout to delete")
    async def loadout_delete(self, interaction: discord.Interaction, name: str):
        uid = str(interaction.user.id)
        conn = get_db()
        try:
            deleted = conn.execute(
                "DELETE FROM loadouts WHERE user_id = ? AND name = ?", (uid, name)
            ).rowcount
            conn.commit()
        finally:
            conn.close()

        if deleted:
            await interaction.response.send_message(f"Deleted loadout **{name}**.", ephemeral=True)
        else:
            await interaction.response.send_message(f"No loadout named **{name}**.", ephemeral=True)

    @loadout_delete.autocomplete("name")
    async def loadout_delete_autocomplete(self, interaction: discord.Interaction, current: str):
        uid = str(interaction.user.id)
        conn = get_db()
        try:
            rows = conn.execute(
                "SELECT name FROM loadouts WHERE user_id = ?", (uid,)
            ).fetchall()
        finally:
            conn.close()
        return [
            app_commands.Choice(name=r["name"], value=r["name"])
            for r in rows if current.lower() in r["name"].lower()
        ][:25]

    # ── Config helper ─────────────────────────────────────────────────────────

    async def _post_welcome(self, channel: discord.TextChannel):
        embed = discord.Embed(
            title="Welcome to Veilwatch",
            description=(
                "An idle MMO run through this server. Train skills, gather resources, "
                "join a faction, and help the settlement survive."
            ),
            color=MMO_COLOR,
        )
        embed.add_field(
            name="Getting started",
            value=(
                "`/start` — create your character\n"
                "`/train` — set your idle activity\n"
                "`/collect` — collect offline progress\n"
                "`/faction join` — pledge to a faction"
            ),
            inline=False,
        )
        embed.add_field(
            name="Factions",
            value=(
                "⚔️ **Thornwall** — combat skills\n"
                "📖 **Ashveil** — crafting and knowledge\n"
                "🧭 **Dustroad** — gathering and trade"
            ),
            inline=False,
        )
        embed.add_field(
            name="Other commands",
            value=(
                "`/status` · `/skills` · `/inventory`\n"
                "`/gear` · `/equip` · `/roster`\n"
                "`/market listings` · `/market sell`"
            ),
            inline=False,
        )
        embed.set_footer(text="Town events will be posted here when they occur. Use /mmo start to begin.")
        await channel.send(embed=embed)

    def _get_config(self, key: str) -> str | None:
        conn = get_db()
        try:
            row = conn.execute(
                "SELECT value FROM mmo_config WHERE key = ?", (key,)
            ).fetchone()
            return row["value"] if row else None
        finally:
            conn.close()

    async def _market_post(self, text: str) -> None:
        val = self._get_config("channel_market")
        if not val:
            return
        ch = self.bot.get_channel(int(val))
        if ch:
            await ch.send(text)

    # ── admin (staff) ─────────────────────────────────────────────────────────

    admin_group = app_commands.Group(
        name="mmoadmin",
        description="Veilwatch administration commands.",
    )
    admin_group.default_member_permissions = discord.Permissions(manage_guild=True)

    @admin_group.command(name="setup", description="Create the Veilwatch category and channels.")
    async def admin_setup(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        guild = interaction.guild
        category = await guild.create_category("Veilwatch", reason="Veilwatch setup")
        readonly_overwrite = {
            guild.default_role: discord.PermissionOverwrite(send_messages=False),
            guild.me: discord.PermissionOverwrite(send_messages=True),
        }
        channel_defs = [
            ("settlement-news",  "Town event announcements and news.",          readonly_overwrite),
            ("bulletin-board",   "Settlement notices and community posts.",      None),
            ("raid-board",       "Raid and boss coordination.",                  None),
            ("market",           "Player trading and market listings.",          None),
            ("adventurers-hall", "Talk about your adventures in Veilwatch.",     None),
        ]
        created = {}
        for name, topic, overwrites in channel_defs:
            ch = await guild.create_text_channel(
                name, category=category, topic=topic,
                overwrites=overwrites or {}, reason="Veilwatch setup",
            )
            created[name] = ch.id

        conn = get_db()
        try:
            for name, cid in created.items():
                conn.execute(
                    "INSERT OR REPLACE INTO mmo_config (key, value) VALUES (?, ?)",
                    (f"channel_{name.replace('-', '_')}", str(cid)),
                )
            conn.commit()
        finally:
            conn.close()

        lines = "\n".join(f"<#{cid}>" for cid in created.values())
        await interaction.followup.send(f"Veilwatch setup complete!\n{lines}", ephemeral=True)

        news_channel = self.bot.get_channel(created["settlement-news"])
        if news_channel:
            await self._post_welcome(news_channel)

    @admin_group.command(name="fix-channels", description="Set correct permissions on Veilwatch channels (settlement-news read-only).")
    async def admin_fix_channels(self, interaction: discord.Interaction):
        channel_id = self._get_config("channel_settlement_news")
        if not channel_id:
            await interaction.response.send_message(
                "Channels not configured. Run `/admin setup` first.", ephemeral=True
            )
            return
        channel = self.bot.get_channel(int(channel_id))
        if not channel:
            await interaction.response.send_message("Could not find #settlement-news.", ephemeral=True)
            return

        await channel.set_permissions(interaction.guild.default_role, send_messages=False)
        await channel.set_permissions(interaction.guild.me, send_messages=True)
        await interaction.response.send_message(
            f"Done — {channel.mention} is now read-only for members.", ephemeral=True
        )

    @admin_group.command(name="announce", description="Re-post the Veilwatch welcome message to #settlement-news.")
    async def admin_announce(self, interaction: discord.Interaction):
        channel_id = self._get_config("channel_settlement_news")
        if not channel_id:
            await interaction.response.send_message(
                "Settlement news channel not configured. Run `/admin setup` first.", ephemeral=True
            )
            return
        channel = self.bot.get_channel(int(channel_id))
        if not channel:
            await interaction.response.send_message("Could not find the channel.", ephemeral=True)
            return
        await self._post_welcome(channel)
        await interaction.response.send_message("Posted.", ephemeral=True)

    @admin_group.command(name="event", description="Manually spawn a town event.")
    @app_commands.describe(type="Event type to spawn")
    async def admin_event(self, interaction: discord.Interaction, type: str):
        matching = [e for e in _EVENT_DEFS if e["type"] == type]
        if not matching:
            names = ", ".join(e["type"] for e in _EVENT_DEFS)
            await interaction.response.send_message(
                f"Unknown type. Options: {names}", ephemeral=True
            )
            return

        channel_id = self._get_config("channel_settlement_news")
        if not channel_id:
            await interaction.response.send_message(
                "Settlement news channel not configured. Run `/admin setup` first.", ephemeral=True
            )
            return

        channel = self.bot.get_channel(int(channel_id))
        if not channel:
            await interaction.response.send_message(
                "Could not find the settlement news channel.", ephemeral=True
            )
            return

        await self._spawn_event(matching[0], channel)
        await interaction.response.send_message(
            f"Spawned **{matching[0]['name']}**.", ephemeral=True
        )

    @admin_event.autocomplete("type")
    async def admin_event_autocomplete(self, interaction: discord.Interaction, current: str):
        return [
            app_commands.Choice(name=e["name"], value=e["type"])
            for e in _EVENT_DEFS
            if current.lower() in e["type"] or current.lower() in e["name"].lower()
        ][:25]

    @admin_group.command(name="reset-market", description="Return all active market listings to their sellers (use after changing market rules).")
    async def admin_reset_market(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        conn = get_db()
        try:
            listings = conn.execute(
                "SELECT id, seller_id, item_id, quantity FROM market_listings WHERE active = 1"
            ).fetchall()
            for row in listings:
                _add_item(conn, row["seller_id"], row["item_id"], row["quantity"])
            conn.execute("UPDATE market_listings SET active = 0 WHERE active = 1")
            conn.commit()
            count = len(listings)
        finally:
            conn.close()
        await interaction.followup.send(
            f"Returned {count} listing{'s' if count != 1 else ''} to their sellers and cleared the market.",
            ephemeral=True,
        )

    @admin_group.command(name="set-channels", description="Set which channel(s) MMO commands are restricted to.")
    @app_commands.describe(channels="One or more channels (mention them)")
    async def admin_set_channels(self, interaction: discord.Interaction, channels: str):
        ids = [str(c.id) for c in interaction.message.channel_mentions] if interaction.message else []
        # Parse mentions from the string manually if needed
        import re
        ids = list(dict.fromkeys(re.findall(r'<#(\d+)>', channels)))
        if not ids:
            await interaction.response.send_message(
                "Mention the channel(s) to restrict MMO commands to, e.g. `#mmo-commands`.",
                ephemeral=True,
            )
            return
        conn = get_db()
        try:
            conn.execute(
                "INSERT INTO mmo_config (key, value) VALUES ('mmo_channels', ?) ON CONFLICT (key) DO UPDATE SET value = excluded.value",
                (",".join(ids),),
            )
            conn.commit()
        finally:
            conn.close()
        names = " ".join(f"<#{i}>" for i in ids)
        await interaction.response.send_message(f"MMO commands are now restricted to: {names}", ephemeral=True)

    @admin_group.command(name="clear-channels", description="Remove channel restrictions — MMO commands usable anywhere.")
    async def admin_clear_channels(self, interaction: discord.Interaction):
        conn = get_db()
        try:
            conn.execute("DELETE FROM mmo_config WHERE key = 'mmo_channels'")
            conn.commit()
        finally:
            conn.close()
        await interaction.response.send_message("Channel restriction removed. MMO commands can be used anywhere.", ephemeral=True)

    # ── market ────────────────────────────────────────────────────────────────

    market_group = MMOGroup(
        name="market",
        description="Buy and sell items with other players.",
    )

    @market_group.command(name="sell", description="Place a sell order — items held until matched or cancelled.")
    @app_commands.describe(item="Item to sell", quantity="How many", price="Minimum gold per item")
    async def market_sell(self, interaction: discord.Interaction, item: str, quantity: int, price: int):
        if quantity <= 0 or price <= 0:
            await interaction.response.send_message("Quantity and price must be positive.", ephemeral=True)
            return
        if item in MARKET_BLOCKLIST or item not in ITEMS:
            name = ITEMS[item].name if item in ITEMS else item
            await interaction.response.send_message(f"**{name}** can't be listed on the market.", ephemeral=True)
            return

        uid = str(interaction.user.id)
        conn = get_db()
        try:
            player = _get_player(conn, uid)
            if not player:
                await interaction.response.send_message("You don't have a character yet.", ephemeral=True)
                return

            max_slots = (7 if player["faction_id"] == "dustroad" else MARKET_MAX_LISTINGS) + get_building_slot_bonus(conn, player["faction_id"])
            active_count = conn.execute(
                "SELECT COUNT(*) AS n FROM market_listings WHERE seller_id = ? AND active = 1", (uid,)
            ).fetchone()["n"]
            if active_count >= max_slots:
                await interaction.response.send_message(
                    f"You're at {max_slots} open orders. Cancel one first with `/market cancel`.", ephemeral=True
                )
                return

            inv_row = conn.execute(
                "SELECT quantity FROM inventory WHERE user_id = ? AND item_id = ?", (uid, item)
            ).fetchone()
            have = inv_row["quantity"] if inv_row else 0
            if have < quantity:
                await interaction.response.send_message(
                    f"You only have {have:,}× {ITEMS[item].name}.", ephemeral=True
                )
                return

            # Reserve items immediately
            conn.execute(
                "UPDATE inventory SET quantity = quantity - ? WHERE user_id = ? AND item_id = ?",
                (quantity, uid, item),
            )

            # Auto-match with existing buy orders (highest price first)
            remaining = quantity
            filled_lines = []
            buyer_notifs: list[tuple[str, int, int]] = []  # (buyer_id, qty, price_ea)
            buy_orders = conn.execute(
                """SELECT * FROM market_listings
                   WHERE order_type='buy' AND item_id=? AND price_each>=? AND active=1
                   ORDER BY price_each DESC, listed_at ASC""",
                (item, price),
            ).fetchall()
            for order in buy_orders:
                if remaining == 0:
                    break
                t = min(remaining, order["quantity"])
                # Sell at the buyer's offer price (seller always gets ≥ their ask)
                gold_earned = order["price_each"] * t
                _add_item(conn, uid, "gold", gold_earned)
                _add_item(conn, order["seller_id"], item, t)
                # Refund excess reserved gold to buyer (buyer paid max, we charge sell price)
                refund = (order["price_each"] - price) * t
                if refund > 0:
                    _add_item(conn, order["seller_id"], "gold", refund)
                new_qty = order["quantity"] - t
                if new_qty == 0:
                    conn.execute("UPDATE market_listings SET active=0, quantity=0 WHERE id=?", (order["id"],))
                else:
                    conn.execute("UPDATE market_listings SET quantity=? WHERE id=?", (new_qty, order["id"]))
                filled_lines.append(f"Filled {t:,}× buy order at {order['price_each']}g ea → +{gold_earned:,}g")
                buyer_notifs.append((order["seller_id"], t, price))
                remaining -= t

            if remaining > 0:
                conn.execute(
                    "INSERT INTO market_listings (seller_id, item_id, quantity, price_each, order_type) VALUES (?, ?, ?, ?, 'sell')",
                    (uid, item, remaining, price),
                )
            conn.commit()
        finally:
            conn.close()

        item_name = ITEMS[item].name
        lines = []
        if filled_lines:
            lines += filled_lines
        if remaining > 0:
            lines.append(f"{remaining:,}× {item_name} listed at {price}g each — waiting for buyers.")
        await interaction.response.send_message("\n".join(lines), ephemeral=True)

        for buyer_id, qty, price_ea in buyer_notifs:
            await self._market_post(
                f"📦 <@{buyer_id}> your buy order for **{qty:,}× {item_name}** was filled at {price_ea}g each."
            )

    @market_sell.autocomplete("item")
    async def market_sell_autocomplete(self, interaction: discord.Interaction, current: str):
        uid = str(interaction.user.id)
        conn = get_db()
        try:
            rows = conn.execute(
                "SELECT item_id, quantity FROM inventory WHERE user_id = ? AND quantity > 0", (uid,)
            ).fetchall()
        finally:
            conn.close()
        return [
            app_commands.Choice(
                name=f"{ITEMS[r['item_id']].name} ({r['quantity']:,})"
                     if r["item_id"] in ITEMS else r["item_id"],
                value=r["item_id"],
            )
            for r in rows
            if r["item_id"] not in MARKET_BLOCKLIST
            and r["item_id"] in ITEMS
            and current.lower() in ITEMS[r["item_id"]].name.lower()
        ][:25]

    @market_group.command(name="buy", description="Place a buy order — gold held until matched or cancelled.")
    @app_commands.describe(item="Item to buy", quantity="How many", max_price="Max gold per item you'll pay")
    async def market_buy(self, interaction: discord.Interaction, item: str, quantity: int, max_price: int):
        if quantity <= 0 or max_price <= 0:
            await interaction.response.send_message("Quantity and price must be positive.", ephemeral=True)
            return
        if item in MARKET_BLOCKLIST or item not in ITEMS:
            name = ITEMS[item].name if item in ITEMS else item
            await interaction.response.send_message(f"**{name}** can't be bought on the market.", ephemeral=True)
            return

        uid = str(interaction.user.id)
        conn = get_db()
        try:
            player = _get_player(conn, uid)
            if not player:
                await interaction.response.send_message("You don't have a character yet.", ephemeral=True)
                return

            max_slots = (7 if player["faction_id"] == "dustroad" else MARKET_MAX_LISTINGS) + get_building_slot_bonus(conn, player["faction_id"])
            active_count = conn.execute(
                "SELECT COUNT(*) AS n FROM market_listings WHERE seller_id = ? AND active = 1", (uid,)
            ).fetchone()["n"]
            if active_count >= max_slots:
                await interaction.response.send_message(
                    f"You're at {max_slots} open orders. Cancel one first with `/market cancel`.", ephemeral=True
                )
                return

            total_reserve = max_price * quantity
            gold_row = conn.execute(
                "SELECT quantity FROM inventory WHERE user_id = ? AND item_id = 'gold'", (uid,)
            ).fetchone()
            gold = gold_row["quantity"] if gold_row else 0
            if gold < total_reserve:
                await interaction.response.send_message(
                    f"You need {total_reserve:,}g to place this order but only have {gold:,}g.", ephemeral=True
                )
                return

            # Reserve gold immediately
            conn.execute(
                "UPDATE inventory SET quantity = quantity - ? WHERE user_id = ? AND item_id = 'gold'",
                (total_reserve, uid),
            )

            # Auto-match with existing sell orders (lowest price first)
            remaining = quantity
            filled_lines = []
            seller_notifs: list[tuple[str, int, int]] = []  # (seller_id, qty, price_ea)
            sell_orders = conn.execute(
                """SELECT * FROM market_listings
                   WHERE order_type='sell' AND item_id=? AND price_each<=? AND active=1
                   ORDER BY price_each ASC, listed_at ASC""",
                (item, max_price),
            ).fetchall()
            for order in sell_orders:
                if remaining == 0:
                    break
                t = min(remaining, order["quantity"])
                sell_price = order["price_each"]
                # Buyer pays sell price (the lower one); refund difference from reserved gold
                _add_item(conn, order["seller_id"], "gold", sell_price * t)
                _add_item(conn, uid, item, t)
                refund = (max_price - sell_price) * t
                if refund > 0:
                    _add_item(conn, uid, "gold", refund)
                new_qty = order["quantity"] - t
                if new_qty == 0:
                    conn.execute("UPDATE market_listings SET active=0, quantity=0 WHERE id=?", (order["id"],))
                else:
                    conn.execute("UPDATE market_listings SET quantity=? WHERE id=?", (new_qty, order["id"]))
                filled_lines.append(
                    f"Bought {t:,}× at {sell_price}g ea"
                    + (f" (saved {refund:,}g)" if refund > 0 else "")
                )
                seller_notifs.append((order["seller_id"], t, sell_price))
                remaining -= t

            if remaining > 0:
                conn.execute(
                    "INSERT INTO market_listings (seller_id, item_id, quantity, price_each, order_type) VALUES (?, ?, ?, ?, 'buy')",
                    (uid, item, remaining, max_price),
                )
            conn.commit()
        finally:
            conn.close()

        item_name = ITEMS[item].name
        lines = []
        if filled_lines:
            lines += filled_lines
        if remaining > 0:
            reserved = remaining * max_price
            lines.append(f"Buy order open: {remaining:,}× {item_name} at up to {max_price}g each ({reserved:,}g reserved).")
        await interaction.response.send_message("\n".join(lines), ephemeral=True)

        for seller_id, qty, price_ea in seller_notifs:
            await self._market_post(
                f"💰 <@{seller_id}> your sell listing of **{qty:,}× {item_name}** sold at {price_ea}g each (+{qty * price_ea:,}g)."
            )

    @market_buy.autocomplete("item")
    async def market_buy_autocomplete(self, interaction: discord.Interaction, current: str):
        return [
            app_commands.Choice(name=itm.name, value=itm.id)
            for itm in ITEMS.values()
            if itm.id not in MARKET_BLOCKLIST and current.lower() in itm.name.lower()
        ][:25]

    @market_group.command(name="listings", description="Browse active market buy and sell orders.")
    @app_commands.describe(item="Filter by item (optional)")
    async def market_listings(self, interaction: discord.Interaction, item: str | None = None):
        conn = get_db()
        try:
            base_q = """SELECT ml.id, ml.item_id, ml.quantity, ml.price_each, ml.order_type,
                               p.name AS placer_name
                        FROM market_listings ml
                        LEFT JOIN players p ON p.user_id = ml.seller_id
                        WHERE ml.active = 1"""
            if item:
                rows = conn.execute(base_q + " AND ml.item_id = ? ORDER BY ml.order_type, ml.price_each ASC LIMIT 50", (item,)).fetchall()
            else:
                rows = conn.execute(base_q + " ORDER BY ml.listed_at DESC LIMIT 50").fetchall()
        finally:
            conn.close()

        title = f"Market — {ITEMS[item].name}" if item and item in ITEMS else "Market"
        embed = discord.Embed(title=title, color=MMO_COLOR)
        if not rows:
            embed.description = "No active orders."
            await interaction.response.send_message(embed=embed)
            return

        sell_rows = [r for r in rows if r["order_type"] == "sell"]
        buy_rows  = [r for r in rows if r["order_type"] == "buy"]

        def _order_lines(order_rows, order_type: str) -> str:
            lines = []
            for row in order_rows[:20]:
                item_def = ITEMS.get(row["item_id"])
                name = item_def.name if item_def else row["item_id"]
                placer = row["placer_name"] or "?"
                total = row["quantity"] * row["price_each"]
                shop_ref = ""
                if item_def and item_def.value > 1:
                    shop_price = max(1, int(item_def.value * self.SHOP_RATE))
                    shop_ref = f" _(store: {shop_price}g)_"
                price_label = "ea" if order_type == "sell" else "max ea"
                lines.append(
                    f"`#{row['id']}` {name} — {row['quantity']:,}× · **{row['price_each']}g {price_label}**{shop_ref} · _{placer}_ ({total:,}g)"
                )
            return "\n".join(lines) if lines else "None"

        if sell_rows:
            embed.add_field(name="🏷️ Sell Orders", value=_order_lines(sell_rows, "sell"), inline=False)
        if buy_rows:
            embed.add_field(name="🛒 Buy Orders", value=_order_lines(buy_rows, "buy"), inline=False)

        embed.set_footer(text=f"{len(sell_rows)} sell · {len(buy_rows)} buy · /mmo market sell or buy to place orders")
        await interaction.response.send_message(embed=embed)

    @market_listings.autocomplete("item")
    async def market_listings_autocomplete(self, interaction: discord.Interaction, current: str):
        return [
            app_commands.Choice(name=itm.name, value=itm.id)
            for itm in ITEMS.values()
            if current.lower() in itm.name.lower()
        ][:25]

    @market_group.command(name="mine", description="View your open market orders.")
    async def market_mine(self, interaction: discord.Interaction):
        uid = str(interaction.user.id)
        conn = get_db()
        try:
            player = _get_player(conn, uid)
            if not player:
                await interaction.response.send_message("You don't have a character yet.", ephemeral=True)
                return
            rows = conn.execute(
                "SELECT * FROM market_listings WHERE seller_id = ? AND active = 1 ORDER BY listed_at DESC",
                (uid,),
            ).fetchall()
            max_slots = (7 if player["faction_id"] == "dustroad" else MARKET_MAX_LISTINGS) + get_building_slot_bonus(conn, player["faction_id"])
        finally:
            conn.close()
        embed = discord.Embed(
            title=f"Your Orders  ({len(rows)}/{max_slots} slots)",
            color=MMO_COLOR,
        )
        if not rows:
            embed.description = "You have no open orders."
        else:
            sell_lines, buy_lines = [], []
            for row in rows:
                item_def = ITEMS.get(row["item_id"])
                name = item_def.name if item_def else row["item_id"]
                order_type = row["order_type"] if "order_type" in row.keys() else "sell"
                if order_type == "buy":
                    reserved = row["quantity"] * row["price_each"]
                    buy_lines.append(
                        f"`#{row['id']}` **{name}** — want {row['quantity']:,}× · up to {row['price_each']}g ea · _{reserved:,}g reserved_"
                    )
                else:
                    total = row["quantity"] * row["price_each"]
                    sell_lines.append(
                        f"`#{row['id']}` **{name}** — {row['quantity']:,}× · {row['price_each']}g ea · _{total:,}g total_"
                    )
            if sell_lines:
                embed.add_field(name="🏷️ Selling", value="\n".join(sell_lines), inline=False)
            if buy_lines:
                embed.add_field(name="🛒 Buying", value="\n".join(buy_lines), inline=False)
            embed.set_footer(text="/mmo market cancel <id> to withdraw an order")
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @market_group.command(name="cancel", description="Cancel one of your orders and get your items/gold back.")
    @app_commands.describe(order_id="Order ID from /mmo market mine")
    async def market_cancel(self, interaction: discord.Interaction, order_id: int):
        uid = str(interaction.user.id)
        conn = get_db()
        try:
            order = conn.execute(
                "SELECT * FROM market_listings WHERE id = ? AND seller_id = ? AND active = 1",
                (order_id, uid),
            ).fetchone()
            if not order:
                await interaction.response.send_message("Order not found or not yours.", ephemeral=True)
                return

            order_type = order["order_type"] if "order_type" in order.keys() else "sell"
            item_name = ITEMS[order["item_id"]].name if order["item_id"] in ITEMS else order["item_id"]

            if order_type == "buy":
                refund = order["quantity"] * order["price_each"]
                _add_item(conn, uid, "gold", refund)
                msg = f"Cancelled buy order #{order_id}. {refund:,}g returned."
            else:
                _add_item(conn, uid, order["item_id"], order["quantity"])
                msg = f"Cancelled sell order #{order_id}. {order['quantity']:,}× {item_name} returned to inventory."

            conn.execute("UPDATE market_listings SET active = 0 WHERE id = ?", (order_id,))
            conn.commit()
        finally:
            conn.close()

        await interaction.response.send_message(msg, ephemeral=True)

    # ── /mmo shop ─────────────────────────────────────────────────────────────
    # Settlement store — buy items from players at 60% of base value.
    # Provides a gold floor so materials are never completely worthless.

    SHOP_RATE = 0.60  # Fraction of item.value paid out

    shop_group = MMOGroup(
        name="shop",
        description="Sell items to the settlement store.",
    )

    @shop_group.command(name="sell", description="Sell items to the settlement store for gold (60% of base value).")
    @app_commands.describe(item="Item to sell", quantity="How many to sell")
    async def shop_sell(self, interaction: discord.Interaction, item: str, quantity: int):
        if quantity <= 0:
            await interaction.response.send_message("Quantity must be positive.", ephemeral=True)
            return

        item_def = ITEMS.get(item)
        if not item_def:
            await interaction.response.send_message("Unknown item.", ephemeral=True)
            return
        if item == "gold" or item_def.value <= 1:
            await interaction.response.send_message(
                f"**{item_def.name}** can't be sold to the store.", ephemeral=True
            )
            return

        uid = str(interaction.user.id)
        conn = get_db()
        try:
            player = _get_player(conn, uid)
            if not player:
                await interaction.response.send_message("You don't have a character yet.", ephemeral=True)
                return

            # Ashveil perk: 70% shop rate instead of 60%; Market building adds on top
            base = 0.70 if player["faction_id"] == "ashveil" else self.SHOP_RATE
            shop_rate = base + get_building_shop_bonus(conn, player["faction_id"])
            price_each = max(1, int(item_def.value * shop_rate))

            inv_row = conn.execute(
                "SELECT quantity FROM inventory WHERE user_id = ? AND item_id = ?", (uid, item)
            ).fetchone()
            have = inv_row["quantity"] if inv_row else 0
            if have < quantity:
                await interaction.response.send_message(
                    f"You only have {have:,}× {item_def.name}.", ephemeral=True
                )
                return

            total = price_each * quantity
            conn.execute(
                "UPDATE inventory SET quantity = quantity - ? WHERE user_id = ? AND item_id = ?",
                (quantity, uid, item),
            )
            _add_item(conn, uid, "gold", total)
            conn.commit()
        finally:
            conn.close()

        await interaction.response.send_message(
            f"Sold **{quantity:,}× {item_def.name}** to the settlement store for **{total:,}g** ({price_each}g each).",
            ephemeral=True,
        )

    @shop_sell.autocomplete("item")
    async def shop_sell_autocomplete(self, interaction: discord.Interaction, current: str):
        uid = str(interaction.user.id)
        conn = get_db()
        try:
            rows = conn.execute(
                "SELECT item_id FROM inventory WHERE user_id = ? AND quantity > 0", (uid,)
            ).fetchall()
        finally:
            conn.close()
        return [
            app_commands.Choice(
                name=f"{ITEMS[r['item_id']].name} ({max(1, int(ITEMS[r['item_id']].value * self.SHOP_RATE))}g ea)"
                     if r["item_id"] in ITEMS else r["item_id"],
                value=r["item_id"],
            )
            for r in rows
            if r["item_id"] != "gold"
            and r["item_id"] in ITEMS
            and ITEMS[r["item_id"]].value > 1
            and current.lower() in ITEMS[r["item_id"]].name.lower()
        ][:25]

    @shop_group.command(name="prices", description="Check what the settlement store pays for items.")
    @app_commands.describe(item="Item to check (optional — shows all if omitted)")
    async def shop_prices(self, interaction: discord.Interaction, item: str | None = None):
        if item:
            item_def = ITEMS.get(item)
            if not item_def or item == "gold" or item_def.value <= 1:
                await interaction.response.send_message("That item can't be sold to the store.", ephemeral=True)
                return
            price = max(1, int(item_def.value * self.SHOP_RATE))
            await interaction.response.send_message(
                f"**{item_def.name}**: {price}g each at the settlement store (base value: {item_def.value}g).",
                ephemeral=True,
            )
        else:
            embed = discord.Embed(
                title="Settlement Store — Buy Prices",
                description=f"The store pays **{int(self.SHOP_RATE * 100)}%** of an item's base value.\nUse `/shop prices <item>` to check a specific item.",
                color=MMO_COLOR,
            )
            # Show a few representative prices by category
            samples: dict[str, list[str]] = {}
            for itm in ITEMS.values():
                if itm.id == "gold" or itm.value <= 1:
                    continue
                price = max(1, int(itm.value * self.SHOP_RATE))
                samples.setdefault(itm.category, []).append(f"{itm.name}: {price}g")
            for cat, lines in samples.items():
                embed.add_field(name=cat.title(), value="\n".join(lines[:8]), inline=True)
            await interaction.response.send_message(embed=embed, ephemeral=True)

    @shop_prices.autocomplete("item")
    async def shop_prices_autocomplete(self, interaction: discord.Interaction, current: str):
        return [
            app_commands.Choice(name=itm.name, value=itm.id)
            for itm in ITEMS.values()
            if itm.id != "gold" and itm.value > 1 and current.lower() in itm.name.lower()
        ][:25]

    # ── /mmo quest ───────────────────────────────────────────────────────────

    quest_group = MMOGroup(
        name="quest",
        description="Browse and advance quests.",
    )

    @quest_group.command(name="list", description="Browse all quests and your progress.")
    @app_commands.describe(skill="Filter to quests that reward XP in this skill (optional)")
    async def quest_list(self, interaction: discord.Interaction, skill: str | None = None):
        if skill is not None and skill not in SKILLS:
            await interaction.response.send_message("Unknown skill.", ephemeral=True)
            return
        uid = str(interaction.user.id)
        conn = get_db()
        try:
            player = _get_player(conn, uid)
            if not player:
                await interaction.response.send_message("You don't have a character yet.", ephemeral=True)
                return
            completed = {r["quest_id"] for r in conn.execute(
                "SELECT quest_id FROM quest_completions WHERE user_id = ?", (uid,)
            ).fetchall()}
            in_progress = {r["quest_id"] for r in conn.execute(
                "SELECT quest_id FROM quest_progress WHERE user_id = ?", (uid,)
            ).fetchall()}
            qp = _get_quest_points(conn, uid)
        finally:
            conn.close()

        visible = {
            qid: q for qid, q in QUESTS.items()
            if skill is None or any(s == skill for s, _ in q.reward_xp)
        }
        total_qp = sum(q.quest_points for q in QUESTS.values())
        title = f"Quests — {SKILLS[skill].display} XP" if skill else "Quests"
        desc = f"**{qp}/{total_qp}** quest points earned"
        if skill and not visible:
            desc += f"\n_No quests reward {SKILLS[skill].display} XP._"
        embed = discord.Embed(title=title, description=desc, color=MMO_COLOR)
        for tier in TIERS:
            lines = []
            for q in visible.values():
                if q.tier != tier:
                    continue
                if q.id in completed:
                    status = "✅"
                elif q.id in in_progress:
                    status = "🔄"
                else:
                    status = "⬜"
                xp_note = ""
                if skill:
                    xp = next((x for s, x in q.reward_xp if s == skill), 0)
                    xp_note = f" *(+{xp:,} XP)*"
                lines.append(f"{status} {q.emoji} **{q.name}**{xp_note} — _{q.description}_")
            if lines:
                embed.add_field(
                    name=f"{TIER_EMOJI[tier]} {tier.capitalize()}",
                    value="\n".join(lines),
                    inline=False,
                )
        embed.set_footer(text="/mmo quest view <name> for details · /mmo quest advance <name> to progress")
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @quest_list.autocomplete("skill")
    async def quest_list_skill_autocomplete(self, interaction: discord.Interaction, current: str):
        return [
            app_commands.Choice(name=s.display, value=s.name)
            for s in SKILLS.values()
            if current.lower() in s.display.lower()
        ][:25]

    @quest_group.command(name="view", description="View a quest's details and your progress.")
    @app_commands.describe(quest="Quest to view")
    async def quest_view(self, interaction: discord.Interaction, quest: str):
        if quest not in QUESTS:
            await interaction.response.send_message("Unknown quest. Use `/quest list` to see all quests.", ephemeral=True)
            return
        q = QUESTS[quest]
        uid = str(interaction.user.id)
        conn = get_db()
        try:
            player = _get_player(conn, uid)
            if not player:
                await interaction.response.send_message("You don't have a character yet.", ephemeral=True)
                return
            completed_quests = {r["quest_id"] for r in conn.execute(
                "SELECT quest_id FROM quest_completions WHERE user_id = ?", (uid,)
            ).fetchall()}
            progress_row = conn.execute(
                "SELECT stage FROM quest_progress WHERE user_id = ? AND quest_id = ?",
                (uid, quest),
            ).fetchone()
            task_checks = [_check_quest_task(conn, uid, s.task) for s in q.stages]
            prereq_done = {p: p in completed_quests for p in q.prereqs}
        finally:
            conn.close()

        color = TIER_COLOR.get(q.tier, 0x8B6FAE)
        embed = discord.Embed(
            title=f"{q.emoji} {q.name}",
            description=q.description,
            color=color,
        )
        embed.add_field(name="Tier", value=q.tier.capitalize(), inline=True)
        embed.add_field(name="Quest Points", value=str(q.quest_points), inline=True)

        if q.prereqs:
            prereq_lines = [
                f"{'✅' if prereq_done[p] else '❌'} {QUESTS[p].name if p in QUESTS else p}"
                for p in q.prereqs
            ]
            embed.add_field(name="Prerequisites", value="\n".join(prereq_lines), inline=False)

        if quest in completed_quests:
            embed.add_field(name="Status", value="✅ **Completed**", inline=False)
        elif progress_row is not None:
            stage_idx = progress_row["stage"]
            embed.add_field(
                name="Status",
                value=f"🔄 In Progress — Stage {stage_idx + 1}/{len(q.stages)}",
                inline=False,
            )
            current_stage = q.stages[stage_idx]
            embed.add_field(
                name="Current Objective",
                value=f"*{current_stage.story}*\n\n**Task:** {current_stage.task.label}",
                inline=False,
            )
            done, progress = task_checks[stage_idx]
            if not done and progress:
                embed.add_field(name="Progress", value=progress, inline=False)
        else:
            embed.add_field(name="Status", value="⬜ Not Started", inline=False)

        # Task overview (skip story-only stages)
        task_lines = []
        for stage, (done, _) in zip(q.stages, task_checks):
            if stage.task.type == "item" and stage.task.quantity == 0:
                continue
            task_lines.append(f"{'✅' if done else '⬜'} {stage.task.label}")
        if task_lines:
            embed.add_field(name="All Tasks", value="\n".join(task_lines), inline=False)

        reward_lines = []
        if q.reward_gold:
            reward_lines.append(f"+{q.reward_gold}g")
        for skill, xp in q.reward_xp:
            skill_name = SKILLS[skill].display if skill in SKILLS else skill
            reward_lines.append(f"+{xp:,} {skill_name} XP")
        for item_id, qty in q.reward_items:
            item_name = ITEMS[item_id].name if item_id in ITEMS else item_id
            reward_lines.append(f"+{qty} {item_name}")
        reward_lines.append(f"+{q.quest_points} quest point{'s' if q.quest_points != 1 else ''}")
        embed.add_field(name="Rewards", value="\n".join(reward_lines), inline=False)

        embed.set_footer(text="Use /mmo quest advance to start or progress this quest.")
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @quest_view.autocomplete("quest")
    async def quest_view_autocomplete(self, interaction: discord.Interaction, current: str):
        return [
            app_commands.Choice(name=q.name, value=q.id)
            for q in QUESTS.values()
            if current.lower() in q.name.lower()
        ][:25]

    @quest_group.command(name="advance", description="Start or advance a quest.")
    @app_commands.describe(quest="Quest to work on")
    async def quest_advance(self, interaction: discord.Interaction, quest: str):
        if quest not in QUESTS:
            await interaction.response.send_message("Unknown quest. Use `/quest list` to see all quests.", ephemeral=True)
            return
        q = QUESTS[quest]
        uid = str(interaction.user.id)
        conn = get_db()
        try:
            player = _get_player(conn, uid)
            if not player:
                await interaction.response.send_message("You don't have a character yet.", ephemeral=True)
                return

            if conn.execute(
                "SELECT 1 FROM quest_completions WHERE user_id = ? AND quest_id = ?",
                (uid, quest),
            ).fetchone():
                await interaction.response.send_message(
                    f"**{q.name}** is already complete. ✅", ephemeral=True
                )
                return

            completed_quests = {r["quest_id"] for r in conn.execute(
                "SELECT quest_id FROM quest_completions WHERE user_id = ?", (uid,)
            ).fetchall()}

            missing_prereqs = [
                QUESTS[p].name for p in q.prereqs if p not in completed_quests
            ]
            if missing_prereqs:
                prereq_list = "\n".join(f"• {n}" for n in missing_prereqs)
                await interaction.response.send_message(
                    f"You need to complete these quests first:\n{prereq_list}", ephemeral=True
                )
                return

            progress_row = conn.execute(
                "SELECT stage FROM quest_progress WHERE user_id = ? AND quest_id = ?",
                (uid, quest),
            ).fetchone()
            now = utcnow().timestamp()
            color = TIER_COLOR.get(q.tier, 0x8B6FAE)

            if progress_row is None:
                # Start the quest
                conn.execute(
                    "INSERT INTO quest_progress (user_id, quest_id, stage, started_at) VALUES (?, ?, 0, ?)",
                    (uid, quest, now),
                )
                conn.commit()
                stage0 = q.stages[0]
                embed = discord.Embed(
                    title=f"{q.emoji} {q.name} — Begun",
                    description=stage0.story,
                    color=color,
                )
                embed.add_field(name="Objective", value=stage0.task.label, inline=False)
                embed.set_footer(text="Use /mmo quest advance again when the objective is complete.")
                await interaction.response.send_message(embed=embed)
                return

            stage_idx = progress_row["stage"]
            current_stage = q.stages[stage_idx]
            task = current_stage.task
            done, progress = _check_quest_task(conn, uid, task)

            if not done:
                embed = discord.Embed(
                    title=f"{q.emoji} {q.name} — Stage {stage_idx + 1}/{len(q.stages)}",
                    description=current_stage.story,
                    color=color,
                )
                embed.add_field(name="Objective", value=task.label, inline=False)
                embed.add_field(name="Progress", value=progress, inline=False)
                embed.set_footer(text="Complete the objective and use /mmo quest advance again.")
                await interaction.response.send_message(embed=embed, ephemeral=True)
                return

            # Task done — consume items if required
            if task.type == "item" and task.consumed and task.quantity > 0:
                conn.execute(
                    "UPDATE inventory SET quantity = MAX(0, quantity - ?) "
                    "WHERE user_id = ? AND item_id = ?",
                    (task.quantity, uid, task.item),
                )

            next_idx = stage_idx + 1

            if next_idx >= len(q.stages):
                # All stages complete — grant rewards and mark done
                conn.execute(
                    "INSERT INTO quest_completions (user_id, quest_id, completed_at) VALUES (?, ?, ?)",
                    (uid, quest, now),
                )
                conn.execute(
                    "DELETE FROM quest_progress WHERE user_id = ? AND quest_id = ?",
                    (uid, quest),
                )
                xp_before = {
                    skill: (conn.execute(
                        "SELECT xp FROM player_skills WHERE user_id=? AND skill=?", (uid, skill)
                    ).fetchone() or {"xp": 0})["xp"]
                    for skill, _ in q.reward_xp
                }
                for skill, xp in q.reward_xp:
                    _add_xp(conn, uid, skill, xp)
                xp_after = {
                    skill: (conn.execute(
                        "SELECT xp FROM player_skills WHERE user_id=? AND skill=?", (uid, skill)
                    ).fetchone() or {"xp": 0})["xp"]
                    for skill, _ in q.reward_xp
                }
                for item_id, qty in q.reward_items:
                    _add_item(conn, uid, item_id, qty)
                if q.reward_gold:
                    _add_item(conn, uid, "gold", q.reward_gold)
                conn.commit()

                embed = discord.Embed(
                    title=f"{q.emoji} {q.name} — Quest Complete!",
                    description=q.completion_text,
                    color=color,
                )
                reward_lines = []
                if q.reward_gold:
                    reward_lines.append(f"+{q.reward_gold}g")
                for skill, xp in q.reward_xp:
                    reward_lines.append(_fmt_xp(skill, xp_before[skill], xp_after[skill]))
                for item_id, qty in q.reward_items:
                    item_name = ITEMS[item_id].name if item_id in ITEMS else item_id
                    reward_lines.append(f"+{qty} {item_name}")
                reward_lines.append(f"+{q.quest_points} quest point{'s' if q.quest_points != 1 else ''}")
                embed.add_field(name="Rewards", value="\n".join(reward_lines), inline=False)
                embed.set_footer(text="Use /mmo quest list to find your next adventure.")
                await interaction.response.send_message(embed=embed)
                return

            # Advance to next stage
            conn.execute(
                "UPDATE quest_progress SET stage = ? WHERE user_id = ? AND quest_id = ?",
                (next_idx, uid, quest),
            )
            conn.commit()

            next_stage = q.stages[next_idx]
            embed = discord.Embed(
                title=f"{q.emoji} {q.name} — Stage {next_idx + 1}/{len(q.stages)}",
                description=next_stage.story,
                color=color,
            )
            embed.add_field(name="Objective", value=next_stage.task.label, inline=False)
            embed.set_footer(text="Use /mmo quest advance again when ready.")
            await interaction.response.send_message(embed=embed)
        finally:
            conn.close()

    @quest_advance.autocomplete("quest")
    async def quest_advance_autocomplete(self, interaction: discord.Interaction, current: str):
        return [
            app_commands.Choice(name=q.name, value=q.id)
            for q in QUESTS.values()
            if current.lower() in q.name.lower()
        ][:25]

    # ── /mmo achievements ────────────────────────────────────────────────────

    achievements_group = MMOGroup(
        name="achievements",
        description="Achievement diaries — complete sets of tasks for rewards.",
    )

    @achievements_group.command(name="list", description="Browse all achievement diaries and your progress.")
    async def achievements_list(self, interaction: discord.Interaction):
        uid = str(interaction.user.id)
        conn = get_db()
        try:
            player = _get_player(conn, uid)
            if not player:
                await interaction.response.send_message("You don't have a character yet.", ephemeral=True)
                return
            claimed = {(r["diary_id"], r["tier"]) for r in conn.execute(
                "SELECT diary_id, tier FROM achievement_completions WHERE user_id = ?", (uid,)
            ).fetchall()}
            diary_progress: dict[str, dict[str, tuple[list[bool], bool]]] = {}
            for diary in DIARIES.values():
                diary_progress[diary.id] = {}
                for tier_obj in diary.tiers:
                    tasks_done = [_check_achievement_task(conn, uid, t)[0] for t in tier_obj.tasks]
                    diary_progress[diary.id][tier_obj.name] = (tasks_done, all(tasks_done))
        finally:
            conn.close()

        embed = discord.Embed(
            title="Achievement Diaries",
            description="Complete all tasks in a tier, then `/achievements claim` for the reward.",
            color=MMO_COLOR,
        )
        for diary in DIARIES.values():
            lines = []
            for tier_obj in diary.tiers:
                tasks_done, all_done = diary_progress[diary.id][tier_obj.name]
                is_claimed = (diary.id, tier_obj.name) in claimed
                done_count = sum(tasks_done)
                total = len(tasks_done)
                if is_claimed:
                    lines.append(f"✅ **{tier_obj.name}**")
                elif all_done:
                    lines.append(f"🎁 **{tier_obj.name}** — Ready!")
                else:
                    lines.append(f"⬜ **{tier_obj.name}** — {done_count}/{total}")
            embed.add_field(
                name=f"{diary.emoji} {diary.name}",
                value="\n".join(lines),
                inline=True,
            )
        embed.set_footer(text="/mmo achievements view <diary> for task details · /mmo achievements claim <diary> <tier>")
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @achievements_group.command(name="view", description="View detailed task progress for a diary.")
    @app_commands.describe(diary="Which diary to view")
    async def achievements_view(self, interaction: discord.Interaction, diary: str):
        if diary not in DIARIES:
            await interaction.response.send_message("Unknown diary.", ephemeral=True)
            return
        d = DIARIES[diary]
        uid = str(interaction.user.id)
        conn = get_db()
        try:
            player = _get_player(conn, uid)
            if not player:
                await interaction.response.send_message("You don't have a character yet.", ephemeral=True)
                return
            claimed_tiers = {r["tier"] for r in conn.execute(
                "SELECT tier FROM achievement_completions WHERE user_id = ? AND diary_id = ?",
                (uid, diary),
            ).fetchall()}
            tier_data = []
            for tier_obj in d.tiers:
                task_results = [_check_achievement_task(conn, uid, t) for t in tier_obj.tasks]
                tier_data.append((tier_obj, task_results))
        finally:
            conn.close()

        embed = discord.Embed(
            title=f"{d.emoji} {d.name}",
            description=d.description,
            color=MMO_COLOR,
        )
        for tier_obj, task_results in tier_data:
            is_claimed = tier_obj.name in claimed_tiers
            all_done = all(done for done, _ in task_results)
            done_count = sum(1 for done, _ in task_results if done)

            if is_claimed:
                status = "✅ Claimed"
            elif all_done:
                status = "🎁 Ready to claim!"
            else:
                status = f"{done_count}/{len(task_results)} tasks done"

            task_lines = []
            for task, (done, progress) in zip(tier_obj.tasks, task_results):
                mark = "✅" if done else "❌"
                line = f"{mark} {task.label}"
                if not done and progress:
                    line += f" *(_{progress}_)*"
                task_lines.append(line)

            embed.add_field(
                name=f"**{tier_obj.name}** — {status}",
                value="\n".join(task_lines),
                inline=False,
            )
        embed.set_footer(text="Use /mmo achievements claim <diary> <tier> to collect rewards.")
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @achievements_view.autocomplete("diary")
    async def achievements_view_autocomplete(self, interaction: discord.Interaction, current: str):
        return [
            app_commands.Choice(name=d.name, value=d.id)
            for d in DIARIES.values()
            if current.lower() in d.name.lower()
        ][:25]

    @achievements_group.command(name="claim", description="Claim rewards for a completed diary tier.")
    @app_commands.describe(diary="Which diary", tier="Which tier (Easy/Medium/Hard/Elite)")
    async def achievements_claim(self, interaction: discord.Interaction, diary: str, tier: str):
        if diary not in DIARIES:
            await interaction.response.send_message("Unknown diary.", ephemeral=True)
            return
        d = DIARIES[diary]
        tier_obj = next((t for t in d.tiers if t.name.lower() == tier.lower()), None)
        if not tier_obj:
            await interaction.response.send_message(
                "Unknown tier. Options: Easy, Medium, Hard, Elite", ephemeral=True
            )
            return
        uid = str(interaction.user.id)
        conn = get_db()
        try:
            player = _get_player(conn, uid)
            if not player:
                await interaction.response.send_message("You don't have a character yet.", ephemeral=True)
                return
            if conn.execute(
                "SELECT 1 FROM achievement_completions WHERE user_id = ? AND diary_id = ? AND tier = ?",
                (uid, diary, tier_obj.name),
            ).fetchone():
                await interaction.response.send_message(
                    f"You've already claimed **{d.name} — {tier_obj.name}**.", ephemeral=True
                )
                return
            task_results = [_check_achievement_task(conn, uid, t) for t in tier_obj.tasks]
            incomplete = [t.label for t, (done, _) in zip(tier_obj.tasks, task_results) if not done]
            if incomplete:
                await interaction.response.send_message(
                    "Still needed:\n" + "\n".join(f"• {l}" for l in incomplete), ephemeral=True
                )
                return
            now = utcnow().timestamp()
            conn.execute(
                "INSERT INTO achievement_completions (user_id, diary_id, tier, completed_at) VALUES (?, ?, ?, ?)",
                (uid, diary, tier_obj.name, now),
            )
            xp_before = {
                skill: (conn.execute(
                    "SELECT xp FROM player_skills WHERE user_id=? AND skill=?", (uid, skill)
                ).fetchone() or {"xp": 0})["xp"]
                for skill, _ in tier_obj.reward_xp
            }
            for skill, xp in tier_obj.reward_xp:
                _add_xp(conn, uid, skill, xp)
            xp_after = {
                skill: (conn.execute(
                    "SELECT xp FROM player_skills WHERE user_id=? AND skill=?", (uid, skill)
                ).fetchone() or {"xp": 0})["xp"]
                for skill, _ in tier_obj.reward_xp
            }
            if tier_obj.reward_gold:
                _add_item(conn, uid, "gold", tier_obj.reward_gold)
            for item_id, qty in tier_obj.reward_items:
                _add_item(conn, uid, item_id, qty)
            conn.commit()
        finally:
            conn.close()

        embed = discord.Embed(
            title=f"{d.emoji} {d.name} — {tier_obj.name} Complete!",
            description=f"You've completed all {tier_obj.name} tasks in the {d.name}.",
            color=MMO_COLOR,
        )
        reward_lines = []
        if tier_obj.reward_gold:
            reward_lines.append(f"+{tier_obj.reward_gold}g")
        for skill, xp in tier_obj.reward_xp:
            reward_lines.append(_fmt_xp(skill, xp_before[skill], xp_after[skill]))
        for item_id, qty in tier_obj.reward_items:
            item_name = ITEMS[item_id].name if item_id in ITEMS else item_id
            reward_lines.append(f"+{qty} {item_name}")
        embed.add_field(name="Rewards Collected", value="\n".join(reward_lines), inline=False)
        await interaction.response.send_message(embed=embed)

    @achievements_claim.autocomplete("diary")
    async def achievements_claim_diary_autocomplete(self, interaction: discord.Interaction, current: str):
        return [
            app_commands.Choice(name=d.name, value=d.id)
            for d in DIARIES.values()
            if current.lower() in d.name.lower()
        ][:25]

    @achievements_claim.autocomplete("tier")
    async def achievements_claim_tier_autocomplete(self, interaction: discord.Interaction, current: str):
        return [
            app_commands.Choice(name=t, value=t)
            for t in ("Easy", "Medium", "Hard", "Elite")
            if current.lower() in t.lower()
        ]

    # ── Town events background task ───────────────────────────────────────────

    @tasks.loop(minutes=30)
    async def event_task(self):
        await self._resolve_events()

        conn = get_db()
        try:
            active = conn.execute(
                "SELECT COUNT(*) AS n FROM town_events WHERE resolved = 0"
            ).fetchone()["n"]
            if active > 0:
                return
            last_row = conn.execute(
                "SELECT value FROM mmo_config WHERE key = 'last_event_at'"
            ).fetchone()
            last_str = last_row["value"] if last_row else None
        finally:
            conn.close()

        if last_str:
            last = datetime.fromisoformat(last_str).replace(tzinfo=timezone.utc)
            if (utcnow() - last).total_seconds() < 4 * 3600:
                return

        if random.random() > 0.4:
            return

        channel_id = self._get_config("channel_settlement_news")
        if not channel_id:
            return
        channel = self.bot.get_channel(int(channel_id))
        if not channel:
            return

        await self._spawn_event(random.choice(_EVENT_DEFS), channel)

    @event_task.before_loop
    async def before_event_task(self):
        await self.bot.wait_until_ready()

    async def _spawn_event(self, event_def: dict, channel: discord.TextChannel):
        ends_at = utcnow() + timedelta(hours=event_def["duration_hours"])
        conn = get_db()
        try:
            cursor = conn.execute(
                "INSERT INTO town_events (type, description, ends_at, reward_data) VALUES (?, ?, ?, ?)",
                (event_def["type"], event_def["description"], ends_at.isoformat(), json.dumps(event_def)),
            )
            event_id = cursor.lastrowid
            conn.execute(
                "INSERT OR REPLACE INTO mmo_config (key, value) VALUES ('last_event_at', ?)",
                (utcnow().isoformat(),),
            )
            conn.commit()
        finally:
            conn.close()

        view = JoinEventView(event_id)
        self.bot.add_view(view)

        skill_display = SKILLS[event_def["reward_skill"]].display if event_def["reward_skill"] in SKILLS else event_def["reward_skill"]
        embed = discord.Embed(
            title=f"{event_def['emoji']} {event_def['name']}",
            description=event_def["description"],
            color=MMO_COLOR,
        )
        embed.add_field(name="Duration", value=f"{event_def['duration_hours']:.0f}h", inline=True)
        embed.add_field(name="Reward skill", value=skill_display, inline=True)
        embed.add_field(name="Ends", value=f"<t:{int(ends_at.timestamp())}:R>", inline=True)
        embed.set_footer(text="Click Join to participate. Rewards distributed on conclusion.")
        await channel.send(embed=embed, view=view)
        logger.info(f"Spawned event {event_id}: {event_def['type']}")

    async def _resolve_events(self):
        conn = get_db()
        try:
            ended = [dict(r) for r in conn.execute(
                "SELECT * FROM town_events WHERE resolved = 0 AND ends_at <= ?",
                (utcnow().isoformat(),),
            ).fetchall()]
        finally:
            conn.close()
        for event in ended:
            try:
                await self._resolve_event(event)
            except Exception:
                logger.exception(f"Failed to resolve event {event['id']}")

    async def _resolve_event(self, event_row: dict):
        conn = get_db()
        try:
            participants = conn.execute(
                "SELECT user_id FROM town_event_participants WHERE event_id = ?",
                (event_row["id"],),
            ).fetchall()
            event_def = json.loads(event_row["reward_data"])

            for p in participants:
                _add_xp(conn, p["user_id"], event_def["reward_skill"], event_def["reward_xp"])
                _add_item(conn, p["user_id"], "gold", event_def["reward_gold"])

            conn.execute(
                "UPDATE town SET condition = MAX(0, MIN(100, condition + ?)), xp = xp + ? WHERE id = 1",
                (event_def["town_condition_delta"], event_def["town_xp"]),
            )
            conn.execute("UPDATE town_events SET resolved = 1 WHERE id = ?", (event_row["id"],))
            conn.commit()
            count = len(participants)
        finally:
            conn.close()

        channel_id = self._get_config("channel_settlement_news")
        if not channel_id:
            return
        channel = self.bot.get_channel(int(channel_id))
        if not channel:
            return

        skill_display = SKILLS[event_def["reward_skill"]].display if event_def["reward_skill"] in SKILLS else event_def["reward_skill"]
        embed = discord.Embed(
            title=f"{event_def['emoji']} {event_def['name']} — Concluded",
            color=MMO_COLOR,
        )
        embed.add_field(name="Participants", value=str(count) if count else "None", inline=True)
        if count:
            embed.add_field(
                name="Rewards each",
                value=f"+{event_def['reward_xp']:,} {skill_display} XP\n+{event_def['reward_gold']}g",
                inline=True,
            )
        embed.set_footer(text="Rewards have been added to inventories.")
        await channel.send(embed=embed)
        logger.info(f"Resolved event {event_row['id']}: {event_row['type']} ({count} participants)")

    # ── Town buildings ─────────────────────────────────────────────────────────

    town_group = MMOGroup(name="town", description="Faction town buildings.")

    @town_group.command(name="view", description="View all town buildings and their donation progress.")
    async def town_view(self, interaction: discord.Interaction):
        conn = get_db()
        try:
            rows = conn.execute(
                "SELECT id, name, level, controlling_faction, progress FROM town_buildings ORDER BY id"
            ).fetchall()
        finally:
            conn.close()

        embed = discord.Embed(
            title="⚒️ Town Buildings",
            description="Factions compete to control buildings by donating resources. The controlling faction earns the building's bonus.",
            color=MMO_COLOR,
        )
        for row in rows:
            bdef = BUILDINGS.get(row["id"])
            if not bdef:
                continue
            level = row["level"]
            ctrl_id = row["controlling_faction"]
            ctrl = FACTIONS.get(ctrl_id)
            ctrl_str = f"{ctrl.emoji} {ctrl.name}" if ctrl else "Neutral"
            pts = row["progress"]
            bar = progress_bar(pts, level)
            if level < MAX_LEVEL:
                next_thresh = LEVEL_THRESHOLDS[level]
                needed = next_thresh - pts
                prog_str = f"{bar}\n{pts:,} / {next_thresh:,} pts · {needed:,} to level {level + 1}"
            else:
                prog_str = f"{bar}\n{pts:,} pts · MAX"

            # Determine bonus text for current level
            bonus_lines = []
            if bdef.xp_skills and level > 0:
                pct = int(bdef.xp_per_level * level * 100)
                skills_str = " & ".join(s.title() for s in sorted(bdef.xp_skills))
                bonus_lines.append(f"+{pct}% {skills_str} XP")
            if bdef.gold_per_level > 0 and level > 0:
                pct = int(bdef.gold_per_level * level * 100)
                bonus_lines.append(f"+{pct}% combat gold")
            if bdef.shop_rate_per_level > 0 and level > 0:
                pct = int(bdef.shop_rate_per_level * level * 100)
                bonus_lines.append(f"+{pct}% NPC shop rate")
            if bdef.slots_per_level > 0 and level > 0:
                bonus_lines.append(f"+{bdef.slots_per_level * level} market slots")

            bonus_str = "\n".join(bonus_lines) if bonus_lines else "No bonus yet — donate to level it up!"
            embed.add_field(
                name=f"{bdef.emoji} {bdef.name}  · Lv {level}  · {ctrl_str}",
                value=f"{prog_str}\n*{bonus_str}*",
                inline=False,
            )

        embed.set_footer(text="Use /town donate to contribute resources.")
        await interaction.response.send_message(embed=embed)

    @town_group.command(name="donate", description="Donate items to a town building to earn faction points.")
    @app_commands.describe(
        building="Which building to donate to",
        item="Item to donate",
        quantity="How many to donate",
    )
    async def town_donate(self, interaction: discord.Interaction, building: str, item: str, quantity: int):
        if quantity <= 0:
            await interaction.response.send_message("Quantity must be positive.", ephemeral=True)
            return

        bdef = BUILDINGS.get(building)
        if not bdef:
            await interaction.response.send_message("Unknown building.", ephemeral=True)
            return

        if item not in bdef.accepts:
            names = ", ".join(ITEMS[i].name for i in bdef.accepts if i in ITEMS)
            await interaction.response.send_message(
                f"**{bdef.name}** doesn't accept that item. Accepted: {names}.", ephemeral=True
            )
            return

        uid = str(interaction.user.id)
        conn = get_db()
        try:
            player = _get_player(conn, uid)
            if not player:
                await interaction.response.send_message("You don't have a character yet.", ephemeral=True)
                return
            if not player["faction_id"]:
                await interaction.response.send_message(
                    "You need to join a faction before donating to buildings. Use `/faction join`.", ephemeral=True
                )
                return

            inv_row = conn.execute(
                "SELECT quantity FROM inventory WHERE user_id = ? AND item_id = ?", (uid, item)
            ).fetchone()
            have = inv_row["quantity"] if inv_row else 0
            if have < quantity:
                item_def = ITEMS.get(item)
                name = item_def.name if item_def else item
                await interaction.response.send_message(
                    f"You only have {have:,}× {name}.", ephemeral=True
                )
                return

            # Deduct items
            conn.execute(
                "UPDATE inventory SET quantity = quantity - ? WHERE user_id = ? AND item_id = ?",
                (quantity, uid, item),
            )

            pts_added, old_level, new_level, new_ctrl = process_donation(
                conn, uid, player["faction_id"], building, item, quantity
            )
            conn.commit()
        finally:
            conn.close()

        item_def = ITEMS.get(item)
        item_name = item_def.name if item_def else item
        faction = FACTIONS.get(player["faction_id"])
        faction_str = f"{faction.emoji} {faction.name}" if faction else player["faction_id"]
        new_ctrl_faction = FACTIONS.get(new_ctrl)
        ctrl_str = f"{new_ctrl_faction.emoji} {new_ctrl_faction.name}" if new_ctrl_faction else "Neutral"

        embed = discord.Embed(
            title=f"{bdef.emoji} Donated to {bdef.name}",
            color=faction.color if faction else MMO_COLOR,
        )
        embed.add_field(name="Donated", value=f"{quantity:,}× {item_name}", inline=True)
        embed.add_field(name="Points earned", value=f"+{pts_added:,}", inline=True)
        embed.add_field(name="Faction", value=faction_str, inline=True)

        if new_level != old_level:
            embed.add_field(
                name="🎉 Building levelled up!",
                value=f"{bdef.name} is now **Level {new_level}**!",
                inline=False,
            )

        embed.add_field(name="Now controlled by", value=ctrl_str, inline=True)
        embed.set_footer(text=f"Use /town view to see all buildings.")
        await interaction.response.send_message(embed=embed)

    @town_donate.autocomplete("building")
    async def _town_donate_building_ac(self, interaction: discord.Interaction, current: str):
        return [
            app_commands.Choice(name=b.name, value=b.id)
            for b in BUILDINGS.values()
            if current.lower() in b.name.lower() or current.lower() in b.id
        ][:25]

    @town_donate.autocomplete("item")
    async def _town_donate_item_ac(self, interaction: discord.Interaction, current: str):
        building_val = interaction.namespace.building or ""
        bdef = BUILDINGS.get(building_val)
        candidates = bdef.accepts if bdef else {i: 1 for b in BUILDINGS.values() for i in b.accepts}
        return [
            app_commands.Choice(
                name=f"{ITEMS[i].name} ({pts} pts ea)" if i in ITEMS else i,
                value=i,
            )
            for i, pts in candidates.items()
            if not current or current.lower() in (ITEMS[i].name.lower() if i in ITEMS else i)
        ][:25]


# ── Reward application (shared between train and collect) ─────────────────────

def _apply_rewards(conn, user_id: str, skill: str, xp: int, loot: dict[str, int], consumed: dict[str, int] | None = None):
    if xp:
        _add_xp(conn, user_id, skill, xp)
        if skill in COMBAT_SKILLS:
            _add_xp(conn, user_id, "endurance", int(xp * ENDURANCE_XP_RATIO))
        if skill in OFFENSIVE_COMBAT_SKILLS:
            _add_xp(conn, user_id, "guard", int(xp * GUARD_PASSIVE_RATIO))
    for item_id, qty in loot.items():
        _add_item(conn, user_id, item_id, qty)
    if consumed:
        for item_id, qty in consumed.items():
            conn.execute(
                "UPDATE inventory SET quantity = MAX(0, quantity - ?) WHERE user_id = ? AND item_id = ?",
                (qty, user_id, item_id),
            )


# ── Setup ─────────────────────────────────────────────────────────────────────

async def setup(bot: commands.Bot):
    await bot.add_cog(MMO(bot))