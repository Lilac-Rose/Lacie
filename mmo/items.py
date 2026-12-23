"""
Item definitions for the MMO.

Items are defined entirely in Python — only item_id + quantity live in the DB.
To add a new item: add an entry to ITEMS. No DB changes needed.
"""

from dataclasses import dataclass, field
from typing import Optional


@dataclass(frozen=True)
class EquipStats:
    """Stat bonuses granted when this item is equipped."""
    attack_bonus:   int = 0
    strength_bonus: int = 0
    defense_bonus:  int = 0
    ranged_bonus:   int = 0
    magic_bonus:    int = 0
    prayer_bonus:   int = 0


@dataclass(frozen=True)
class Item:
    id: str                          # Internal key, stored in DB
    name: str                        # Display name
    description: str
    category: str                    # 'material', 'food', 'weapon', 'armour', 'tool', 'misc'
    value: int = 0                   # Base gold value (for shops/drops)
    stackable: bool = True           # Non-stackable items take one inventory slot each
    equip_slot: Optional[str] = None # None = not equippable
    equip_stats: EquipStats = field(default_factory=EquipStats)
    skill_req: Optional[dict[str, int]] = None  # e.g. {"attack": 40} to equip
    heals: int = 0                   # HP restored when eaten (food only)


# --- Item definitions ---
# To add a new item: add an entry here.

ITEMS: dict[str, Item] = {i.id: i for i in [

    # ── Materials ─────────────────────────────────────────────────────────────
    Item("logs",          "Logs",          "Basic logs from a tree.",     "material", value=2),
    Item("oak_logs",      "Oak Logs",      "Logs from an oak tree.",      "material", value=5),
    Item("willow_logs",   "Willow Logs",   "Logs from a willow tree.",    "material", value=12),
    Item("maple_logs",    "Maple Logs",    "Logs from a maple tree.",     "material", value=25),
    Item("yew_logs",      "Yew Logs",      "Logs from a yew tree.",       "material", value=60),
    Item("magic_logs",    "Magic Logs",    "Logs from a magic tree.",     "material", value=150),

    Item("copper_ore",    "Copper Ore",    "Raw copper ore.",             "material", value=5),
    Item("tin_ore",       "Tin Ore",       "Raw tin ore.",                "material", value=5),
    Item("iron_ore",      "Iron Ore",      "Raw iron ore.",               "material", value=15),
    Item("coal",          "Coal",          "A lump of coal.",             "material", value=20),
    Item("gold_ore",      "Gold Ore",      "Raw gold ore.",               "material", value=40),
    Item("mithril_ore",   "Mithril Ore",   "Raw mithril ore.",            "material", value=70),
    Item("adamant_ore",   "Adamantite Ore","Raw adamantite ore.",         "material", value=120),
    Item("rune_ore",      "Runite Ore",    "Raw runite ore.",             "material", value=300),

    Item("bronze_bar",    "Bronze Bar",    "Smelted bronze bar.",         "material", value=18),
    Item("iron_bar",      "Iron Bar",      "Smelted iron bar.",           "material", value=35),
    Item("steel_bar",     "Steel Bar",     "Smelted steel bar.",          "material", value=65),
    Item("gold_bar",      "Gold Bar",      "Smelted gold bar.",           "material", value=100),
    Item("mithril_bar",   "Mithril Bar",   "Smelted mithril bar.",        "material", value=175),
    Item("adamant_bar",   "Adamantite Bar","Smelted adamantite bar.",     "material", value=280),
    Item("rune_bar",      "Runite Bar",    "Smelted runite bar.",         "material", value=750),

    Item("raw_shrimp",    "Raw Shrimp",    "An uncooked shrimp.",         "material", value=3),
    Item("raw_trout",     "Raw Trout",     "An uncooked trout.",          "material", value=12),
    Item("raw_salmon",    "Raw Salmon",    "An uncooked salmon.",         "material", value=20),
    Item("raw_tuna",      "Raw Tuna",      "An uncooked tuna.",           "material", value=35),
    Item("raw_lobster",   "Raw Lobster",   "An uncooked lobster.",        "material", value=60),
    Item("raw_swordfish", "Raw Swordfish", "An uncooked swordfish.",      "material", value=85),
    Item("raw_shark",     "Raw Shark",     "An uncooked shark.",          "material", value=150),

    Item("bones",         "Bones",         "Bury for Prayer XP.",         "material", value=1),
    Item("big_bones",     "Big Bones",     "Bury for more Prayer XP.",    "material", value=5),
    Item("herbs",         "Grimy Herbs",   "Needs cleaning before use.",  "material", value=10),

    # ── Food ──────────────────────────────────────────────────────────────────
    Item("shrimp",        "Shrimp",        "Heals 3 HP.",                 "food", value=5,  heals=3),
    Item("trout",         "Trout",         "Heals 7 HP.",                 "food", value=20, heals=7),
    Item("salmon",        "Salmon",        "Heals 9 HP.",                 "food", value=30, heals=9),
    Item("tuna",          "Tuna",          "Heals 10 HP.",                "food", value=50, heals=10),
    Item("lobster",       "Lobster",       "Heals 12 HP.",                "food", value=80, heals=12),
    Item("swordfish",     "Swordfish",     "Heals 14 HP.",                "food", value=110, heals=14),
    Item("shark",         "Shark",         "Heals 20 HP.",                "food", value=200, heals=20),

    # ── Weapons ───────────────────────────────────────────────────────────────
    Item("bronze_sword",  "Bronze Sword",  "A basic bronze sword.",       "weapon", value=30, stackable=False,
         equip_slot="weapon", equip_stats=EquipStats(attack_bonus=4, strength_bonus=3)),
    Item("iron_sword",    "Iron Sword",    "An iron sword.",              "weapon", value=80, stackable=False,
         equip_slot="weapon", equip_stats=EquipStats(attack_bonus=10, strength_bonus=9),
         skill_req={"swordplay": 1}),
    Item("steel_sword",   "Steel Sword",   "A sturdy steel sword.",       "weapon", value=200, stackable=False,
         equip_slot="weapon", equip_stats=EquipStats(attack_bonus=18, strength_bonus=16),
         skill_req={"swordplay": 5}),
    Item("mithril_sword", "Mithril Sword", "A mithril sword.",            "weapon", value=500, stackable=False,
         equip_slot="weapon", equip_stats=EquipStats(attack_bonus=28, strength_bonus=26),
         skill_req={"swordplay": 20}),
    Item("adamant_sword", "Adamant Sword", "An adamantite sword.",        "weapon", value=1200, stackable=False,
         equip_slot="weapon", equip_stats=EquipStats(attack_bonus=40, strength_bonus=38),
         skill_req={"swordplay": 30}),
    Item("rune_sword",    "Rune Sword",    "A powerful rune sword.",      "weapon", value=3000, stackable=False,
         equip_slot="weapon", equip_stats=EquipStats(attack_bonus=55, strength_bonus=53),
         skill_req={"swordplay": 40}),

    # ── Armour ────────────────────────────────────────────────────────────────
    Item("bronze_helm",   "Bronze Helm",   "A bronze helmet.",            "armour", value=25, stackable=False,
         equip_slot="head", equip_stats=EquipStats(defense_bonus=3)),
    Item("iron_helm",     "Iron Helm",     "An iron helmet.",             "armour", value=70, stackable=False,
         equip_slot="head", equip_stats=EquipStats(defense_bonus=7), skill_req={"guard": 1}),
    Item("steel_helm",    "Steel Helm",    "A steel helmet.",             "armour", value=180, stackable=False,
         equip_slot="head", equip_stats=EquipStats(defense_bonus=13), skill_req={"guard": 5}),
    Item("mithril_helm",  "Mithril Helm",  "A mithril helmet.",           "armour", value=450, stackable=False,
         equip_slot="head", equip_stats=EquipStats(defense_bonus=22), skill_req={"guard": 20}),
    Item("adamant_helm",  "Adamant Helm",  "An adamantite helmet.",       "armour", value=1100, stackable=False,
         equip_slot="head", equip_stats=EquipStats(defense_bonus=33), skill_req={"guard": 30}),
    Item("rune_helm",     "Rune Helm",     "A rune helmet.",              "armour", value=2700, stackable=False,
         equip_slot="head", equip_stats=EquipStats(defense_bonus=45), skill_req={"guard": 40}),

    # ── Armour — Body ─────────────────────────────────────────────────────────
    Item("bronze_platebody", "Bronze Platebody", "A bronze chestplate.",       "armour", value=100, stackable=False,
         equip_slot="body", equip_stats=EquipStats(defense_bonus=8)),
    Item("iron_platebody",   "Iron Platebody",   "An iron chestplate.",        "armour", value=250, stackable=False,
         equip_slot="body", equip_stats=EquipStats(defense_bonus=18), skill_req={"guard": 1}),
    Item("steel_platebody",  "Steel Platebody",  "A steel chestplate.",        "armour", value=600, stackable=False,
         equip_slot="body", equip_stats=EquipStats(defense_bonus=32), skill_req={"guard": 5}),
    Item("mithril_platebody","Mithril Platebody","A mithril chestplate.",      "armour", value=1500, stackable=False,
         equip_slot="body", equip_stats=EquipStats(defense_bonus=55), skill_req={"guard": 20}),
    Item("adamant_platebody","Adamant Platebody","An adamantite chestplate.",  "armour", value=3500, stackable=False,
         equip_slot="body", equip_stats=EquipStats(defense_bonus=82), skill_req={"guard": 30}),
    Item("rune_platebody",   "Rune Platebody",   "A rune chestplate.",         "armour", value=8500, stackable=False,
         equip_slot="body", equip_stats=EquipStats(defense_bonus=112), skill_req={"guard": 40}),

    # ── Armour — Legs ─────────────────────────────────────────────────────────
    Item("bronze_platelegs", "Bronze Platelegs", "Bronze leg armour.",         "armour", value=70, stackable=False,
         equip_slot="legs", equip_stats=EquipStats(defense_bonus=6)),
    Item("iron_platelegs",   "Iron Platelegs",   "Iron leg armour.",           "armour", value=180, stackable=False,
         equip_slot="legs", equip_stats=EquipStats(defense_bonus=14), skill_req={"guard": 1}),
    Item("steel_platelegs",  "Steel Platelegs",  "Steel leg armour.",          "armour", value=430, stackable=False,
         equip_slot="legs", equip_stats=EquipStats(defense_bonus=25), skill_req={"guard": 5}),
    Item("mithril_platelegs","Mithril Platelegs","Mithril leg armour.",        "armour", value=1100, stackable=False,
         equip_slot="legs", equip_stats=EquipStats(defense_bonus=42), skill_req={"guard": 20}),
    Item("adamant_platelegs","Adamant Platelegs","Adamantite leg armour.",     "armour", value=2600, stackable=False,
         equip_slot="legs", equip_stats=EquipStats(defense_bonus=63), skill_req={"guard": 30}),
    Item("rune_platelegs",   "Rune Platelegs",   "Rune leg armour.",           "armour", value=6500, stackable=False,
         equip_slot="legs", equip_stats=EquipStats(defense_bonus=86), skill_req={"guard": 40}),

    # ── Armour — Shield ───────────────────────────────────────────────────────
    Item("bronze_shield",    "Bronze Shield",    "A bronze kiteshield.",       "armour", value=55, stackable=False,
         equip_slot="shield", equip_stats=EquipStats(defense_bonus=5)),
    Item("iron_shield",      "Iron Shield",      "An iron kiteshield.",        "armour", value=140, stackable=False,
         equip_slot="shield", equip_stats=EquipStats(defense_bonus=11), skill_req={"guard": 1}),
    Item("steel_shield",     "Steel Shield",     "A steel kiteshield.",        "armour", value=340, stackable=False,
         equip_slot="shield", equip_stats=EquipStats(defense_bonus=20), skill_req={"guard": 5}),
    Item("mithril_shield",   "Mithril Shield",   "A mithril kiteshield.",      "armour", value=850, stackable=False,
         equip_slot="shield", equip_stats=EquipStats(defense_bonus=34), skill_req={"guard": 20}),
    Item("adamant_shield",   "Adamant Shield",   "An adamantite kiteshield.",  "armour", value=2000, stackable=False,
         equip_slot="shield", equip_stats=EquipStats(defense_bonus=50), skill_req={"guard": 30}),
    Item("rune_shield",      "Rune Shield",      "A rune kiteshield.",         "armour", value=5000, stackable=False,
         equip_slot="shield", equip_stats=EquipStats(defense_bonus=68), skill_req={"guard": 40}),

    # ── Misc ──────────────────────────────────────────────────────────────────
    Item("gold",          "Gold",          "Currency.",                   "misc", value=1, stackable=True),

    # ── New Materials ─────────────────────────────────────────────────────────
    Item("hide",            "Hide",           "Raw animal hide.",              "material", value=5),
    Item("dragonhide",      "Dragonhide",     "Tough hide from a great beast.","material", value=100),
    Item("enchanted_cloth", "Enchanted Cloth","Cloth suffused with residual magic.", "material", value=30),

    # ── Arrow components ──────────────────────────────────────────────────────
    Item("feathers",           "Feathers",           "Bird feathers for fletching.",            "material", value=1),
    Item("arrow_shaft",        "Arrow Shaft",        "A fletched wooden shaft.",                "material", value=1),
    Item("bronze_arrowhead",   "Bronze Arrowhead",   "A rough bronze arrowhead.",               "material", value=1),
    Item("iron_arrowhead",     "Iron Arrowhead",     "A sharp iron arrowhead.",                 "material", value=3),
    Item("steel_arrowhead",    "Steel Arrowhead",    "A sturdy steel arrowhead.",               "material", value=7),
    Item("mithril_arrowhead",  "Mithril Arrowhead",  "A lightweight mithril arrowhead.",        "material", value=20),
    Item("adamant_arrowhead",  "Adamant Arrowhead",  "An extremely hard adamant arrowhead.",    "material", value=60),

    # ── Ammunition ────────────────────────────────────────────────────────────
    Item("bronze_arrows",  "Bronze Arrows",  "Bronze-tipped arrows.",         "material", value=2),
    Item("iron_arrows",    "Iron Arrows",    "Iron-tipped arrows.",           "material", value=5),
    Item("steel_arrows",   "Steel Arrows",   "Steel-tipped arrows.",          "material", value=12),
    Item("mithril_arrows", "Mithril Arrows", "Mithril-tipped arrows.",        "material", value=35),
    Item("adamant_arrows", "Adamant Arrows", "Adamantite-tipped arrows.",     "material", value=100),
    Item("rune_arrows",    "Rune Arrows",    "Runite-tipped arrows.",         "material", value=300),

    # ── Runes ─────────────────────────────────────────────────────────────────
    Item("air_rune",   "Air Rune",   "A rune attuned to wind.",   "material", value=5),
    Item("fire_rune",  "Fire Rune",  "A rune attuned to flame.",  "material", value=8),
    Item("earth_rune", "Earth Rune", "A rune attuned to stone.",  "material", value=6),
    Item("water_rune", "Water Rune", "A rune attuned to water.",  "material", value=5),

    # ── Ranged Weapons ────────────────────────────────────────────────────────
    Item("shortbow",      "Shortbow",      "A basic wooden shortbow.",       "weapon", value=50,   stackable=False,
         equip_slot="weapon", equip_stats=EquipStats(ranged_bonus=8)),
    Item("oak_bow",       "Oak Bow",       "A bow made from oak.",           "weapon", value=200,  stackable=False,
         equip_slot="weapon", equip_stats=EquipStats(ranged_bonus=20),  skill_req={"marksmanship": 15}),
    Item("willow_bow",    "Willow Bow",    "A flexible willow bow.",         "weapon", value=600,  stackable=False,
         equip_slot="weapon", equip_stats=EquipStats(ranged_bonus=35),  skill_req={"marksmanship": 30}),
    Item("yew_bow",       "Yew Bow",       "A powerful yew longbow.",        "weapon", value=2000, stackable=False,
         equip_slot="weapon", equip_stats=EquipStats(ranged_bonus=55),  skill_req={"marksmanship": 50}),
    Item("magic_bow",     "Magic Bow",     "A bow cut from magic timber.",   "weapon", value=6000, stackable=False,
         equip_slot="weapon", equip_stats=EquipStats(ranged_bonus=80),  skill_req={"marksmanship": 70}),

    # ── Magic Weapons / Staves ────────────────────────────────────────────────
    Item("apprentice_staff", "Apprentice Staff", "A basic wooden staff.",      "weapon", value=50,   stackable=False,
         equip_slot="weapon", equip_stats=EquipStats(magic_bonus=10)),
    Item("adept_staff",      "Adept Staff",      "A reinforced oaken staff.",  "weapon", value=250,  stackable=False,
         equip_slot="weapon", equip_stats=EquipStats(magic_bonus=24),  skill_req={"spellcraft": 20}),
    Item("mystic_staff",     "Mystic Staff",     "A willow staff, faintly humming.", "weapon", value=800,  stackable=False,
         equip_slot="weapon", equip_stats=EquipStats(magic_bonus=42),  skill_req={"spellcraft": 40}),
    Item("arcane_staff",     "Arcane Staff",     "A maple staff carved with runes.", "weapon", value=2500, stackable=False,
         equip_slot="weapon", equip_stats=EquipStats(magic_bonus=65),  skill_req={"spellcraft": 60}),
    Item("void_staff",       "Void Staff",       "A yew staff that channels the veil.", "weapon", value=8000, stackable=False,
         equip_slot="weapon", equip_stats=EquipStats(magic_bonus=93),  skill_req={"spellcraft": 75}),

    # ── Ranged Armour — Leather (lv 1) ────────────────────────────────────────
    Item("leather_coif",  "Leather Coif",  "A light leather hood.",          "armour", value=20,  stackable=False,
         equip_slot="head",  equip_stats=EquipStats(ranged_bonus=4,  defense_bonus=2)),
    Item("leather_body",  "Leather Body",  "Supple leather armour.",         "armour", value=50,  stackable=False,
         equip_slot="body",  equip_stats=EquipStats(ranged_bonus=10, defense_bonus=5)),
    Item("leather_chaps", "Leather Chaps", "Fitted leather leg armour.",     "armour", value=35,  stackable=False,
         equip_slot="legs",  equip_stats=EquipStats(ranged_bonus=7,  defense_bonus=3)),

    # ── Ranged Armour — Studded (lv 20 marksmanship) ──────────────────────────
    Item("studded_coif",  "Studded Coif",  "Leather reinforced with studs.", "armour", value=100, stackable=False,
         equip_slot="head",  equip_stats=EquipStats(ranged_bonus=9,  defense_bonus=5),  skill_req={"marksmanship": 20}),
    Item("studded_body",  "Studded Body",  "Studded leather chestpiece.",    "armour", value=250, stackable=False,
         equip_slot="body",  equip_stats=EquipStats(ranged_bonus=22, defense_bonus=12), skill_req={"marksmanship": 20}),
    Item("studded_chaps", "Studded Chaps", "Studded leather leg armour.",    "armour", value=175, stackable=False,
         equip_slot="legs",  equip_stats=EquipStats(ranged_bonus=16, defense_bonus=8),  skill_req={"marksmanship": 20}),

    # ── Ranged Armour — Dragonhide (lv 50 marksmanship) ───────────────────────
    Item("dragonhide_coif",  "Dragonhide Coif",  "A coif of hardened dragonhide.", "armour", value=1200, stackable=False,
         equip_slot="head",  equip_stats=EquipStats(ranged_bonus=22, defense_bonus=15), skill_req={"marksmanship": 50}),
    Item("dragonhide_body",  "Dragonhide Body",  "Dragonhide chestpiece.",         "armour", value=3000, stackable=False,
         equip_slot="body",  equip_stats=EquipStats(ranged_bonus=55, defense_bonus=35), skill_req={"marksmanship": 50}),
    Item("dragonhide_chaps", "Dragonhide Chaps", "Dragonhide leg armour.",         "armour", value=2000, stackable=False,
         equip_slot="legs",  equip_stats=EquipStats(ranged_bonus=40, defense_bonus=25), skill_req={"marksmanship": 50}),

    # ── Magic Armour — Wizard (lv 1) ──────────────────────────────────────────
    Item("wizard_hood",         "Wizard Hood",         "A pointed cloth hood.",           "armour", value=15,   stackable=False,
         equip_slot="head", equip_stats=EquipStats(magic_bonus=5,  defense_bonus=1)),
    Item("wizard_robe_top",     "Wizard Robe Top",     "A robe top humming with energy.", "armour", value=40,   stackable=False,
         equip_slot="body", equip_stats=EquipStats(magic_bonus=12, defense_bonus=2)),
    Item("wizard_robe_bottom",  "Wizard Robe Bottom",  "Robe trousers for spellcasters.", "armour", value=30,   stackable=False,
         equip_slot="legs", equip_stats=EquipStats(magic_bonus=9,  defense_bonus=1)),

    # ── Magic Armour — Battle (lv 20 spellcraft) ──────────────────────────────
    Item("battle_hood",         "Battle Hood",         "Reinforced spellcaster hood.",    "armour", value=80,   stackable=False,
         equip_slot="head", equip_stats=EquipStats(magic_bonus=12, defense_bonus=4),  skill_req={"spellcraft": 20}),
    Item("battle_robe_top",     "Battle Robe Top",     "Durable combat robe top.",        "armour", value=200,  stackable=False,
         equip_slot="body", equip_stats=EquipStats(magic_bonus=28, defense_bonus=8),  skill_req={"spellcraft": 20}),
    Item("battle_robe_bottom",  "Battle Robe Bottom",  "Durable combat robe trousers.",   "armour", value=150,  stackable=False,
         equip_slot="legs", equip_stats=EquipStats(magic_bonus=21, defense_bonus=6),  skill_req={"spellcraft": 20}),

    # ── Magic Armour — Mystic (lv 40 spellcraft) ──────────────────────────────
    Item("mystic_hood",         "Mystic Hood",         "A hood woven from spell-thread.", "armour", value=800,  stackable=False,
         equip_slot="head", equip_stats=EquipStats(magic_bonus=24, defense_bonus=8),  skill_req={"spellcraft": 40}),
    Item("mystic_robe_top",     "Mystic Robe Top",     "Heavily enchanted robe top.",     "armour", value=2000, stackable=False,
         equip_slot="body", equip_stats=EquipStats(magic_bonus=55, defense_bonus=18), skill_req={"spellcraft": 40}),
    Item("mystic_robe_bottom",  "Mystic Robe Bottom",  "Enchanted robe trousers.",        "armour", value=1500, stackable=False,
         equip_slot="legs", equip_stats=EquipStats(magic_bonus=42, defense_bonus=13), skill_req={"spellcraft": 40}),

    # ── Magic Armour — Arcane (lv 70 spellcraft) ──────────────────────────────
    Item("arcane_hood",         "Arcane Hood",         "A hood tied to the veil itself.", "armour", value=3000, stackable=False,
         equip_slot="head", equip_stats=EquipStats(magic_bonus=42, defense_bonus=14), skill_req={"spellcraft": 70}),
    Item("arcane_robe_top",     "Arcane Robe Top",     "Robe top threaded with the veil.","armour", value=7500, stackable=False,
         equip_slot="body", equip_stats=EquipStats(magic_bonus=95, defense_bonus=30), skill_req={"spellcraft": 70}),
    Item("arcane_robe_bottom",  "Arcane Robe Bottom",  "Veil-threaded robe trousers.",    "armour", value=5500, stackable=False,
         equip_slot="legs", equip_stats=EquipStats(magic_bonus=72, defense_bonus=22), skill_req={"spellcraft": 70}),

    Item("healing_potion", "Healing Potion", "A herbal potion that restores health.", "food", value=80, heals=20),
]}
