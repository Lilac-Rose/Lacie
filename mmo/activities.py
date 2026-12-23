"""
Activity definitions — what a player can set their character to do.

Each Activity belongs to a skill and produces loot/XP per hour.
To add a new activity: add an entry to ACTIVITIES. No DB changes needed.
"""

from dataclasses import dataclass, field
from typing import Optional


@dataclass(frozen=True)
class Drop:
    """A single entry in a loot table."""
    item_id: str
    min_qty: int
    max_qty: int
    chance: float  # 0.0–1.0 per hour of activity


@dataclass(frozen=True)
class Enemy:
    """One variant in a combat area's enemy pool."""
    name: str
    description: str
    xp_mult: float = 1.0    # multiplier on base activity XP
    loot_mult: float = 1.0  # multiplier on base activity loot
    hp_mult: float = 1.0    # multiplier on base hp_per_hour (affects food drain)
    weight: int = 10        # relative spawn weight; higher = more common


@dataclass(frozen=True)
class Activity:
    id: str
    name: str
    skill: str                           # Must match a key in SKILLS
    xp_per_hour: float
    level_req: int = 1
    description: str = ""
    loot_table: tuple[Drop, ...] = field(default_factory=tuple)
    tool_req: Optional[str] = None
    consumes: tuple[tuple[str, int], ...] = ()  # (item_id, qty_per_hour) consumed on collect
    hp_per_hour: float = 0.0            # HP healed per hour needed (combat only)
    enemy_pool: tuple[Enemy, ...] = ()  # enemies that can appear in this area
    # Combat area: trained skill is determined by equipped weapon, not activity.skill.
    # consumes_ranged / consumes_magic override consumes when bow / staff is equipped.
    combat_area: bool = False
    consumes_ranged: tuple[tuple[str, int], ...] = ()
    consumes_magic: tuple[tuple[str, int], ...] = ()


def drop(item_id, min_qty, max_qty, chance) -> Drop:
    return Drop(item_id, min_qty, max_qty, chance)


def enemy(name, description, xp_mult=1.0, loot_mult=1.0, hp_mult=1.0, weight=10) -> Enemy:
    return Enemy(name, description, xp_mult, loot_mult, hp_mult, weight)


ACTIVITIES: dict[str, Activity] = {a.id: a for a in [

    # ── Foraging (wood, plants) ───────────────────────────────────────────────
    Activity("trapping",        "Trapping",            "foraging",    xp_per_hour=350,  level_req=1,
             description="Set snares around the settlement to catch small game.",
             loot_table=(drop("feathers", 15, 40, 1.0), drop("bones", 2, 6, 0.4))),

    Activity("scrub_trees",    "Scrub Trees",         "foraging",    xp_per_hour=600,  level_req=1,
             description="Thin, common trees at the edge of the settlement.",
             loot_table=(drop("logs", 25, 60, 1.0),)),

    Activity("oak_grove",      "Oak Grove",           "foraging",    xp_per_hour=1100, level_req=15,
             description="Stout oaks in the lowland forests.",
             loot_table=(drop("oak_logs", 20, 45, 1.0),)),

    Activity("willowbank",     "Willowbank",          "foraging",    xp_per_hour=1750, level_req=30,
             description="Willows growing along the river.",
             loot_table=(drop("willow_logs", 18, 40, 1.0),)),

    Activity("maple_ridge",    "Maple Ridge",         "foraging",    xp_per_hour=2800, level_req=45,
             description="Dense maple forest in the highlands.",
             loot_table=(drop("maple_logs", 14, 30, 1.0),)),

    Activity("yew_hollow",     "Yew Hollow",          "foraging",    xp_per_hour=4000, level_req=60,
             description="Ancient yews in a shadowed valley.",
             loot_table=(drop("yew_logs", 8, 20, 1.0),)),

    Activity("ashwood_reach",  "Ashwood Reach",       "foraging",    xp_per_hour=6500, level_req=75,
             description="Rare ash-pale trees said to grow where old magic lingers.",
             loot_table=(drop("magic_logs", 5, 12, 1.0),)),

    # ── Prospecting ───────────────────────────────────────────────────────────
    Activity("copper_seam",    "Copper Seam",         "prospecting", xp_per_hour=550,  level_req=1,
             description="Shallow copper deposits near the surface.",
             loot_table=(drop("copper_ore", 20, 50, 1.0),)),

    Activity("tin_vein",       "Tin Vein",            "prospecting", xp_per_hour=550,  level_req=1,
             description="Tin veins running alongside the copper.",
             loot_table=(drop("tin_ore", 20, 50, 1.0),)),

    Activity("iron_shelf",     "Iron Shelf",          "prospecting", xp_per_hour=1000, level_req=15,
             description="Plentiful iron deposits in the cliff face.",
             loot_table=(drop("iron_ore", 18, 40, 1.0),)),

    Activity("coal_tunnels",   "Coal Tunnels",        "prospecting", xp_per_hour=1600, level_req=30,
             description="Old mining tunnels still rich with coal.",
             loot_table=(drop("coal", 15, 35, 1.0),)),

    Activity("gold_pocket",    "Gold Pocket",         "prospecting", xp_per_hour=2200, level_req=40,
             description="A lucky gold pocket deep in the rock.",
             loot_table=(drop("gold_ore", 10, 25, 1.0),)),

    Activity("mithril_vein",   "Mithril Vein",        "prospecting", xp_per_hour=3000, level_req=55,
             description="Rare blue-tinted mithril ore, cold to the touch.",
             loot_table=(drop("mithril_ore", 8, 18, 1.0),)),

    Activity("adamant_face",   "Adamant Rock Face",   "prospecting", xp_per_hour=4500, level_req=70,
             description="Brutally hard stone that blunts most picks.",
             loot_table=(drop("adamant_ore", 5, 12, 1.0),)),

    Activity("runite_depths",  "Runite Depths",       "prospecting", xp_per_hour=7000, level_req=85,
             description="Deep deposits of ore suffused with old magic.",
             loot_table=(drop("rune_ore", 3, 7, 1.0),)),

    # ── Angling ───────────────────────────────────────────────────────────────
    Activity("shallows",       "Shallows",            "angling",     xp_per_hour=500,  level_req=1,
             description="Calm coastal shallows near the settlement.",
             loot_table=(drop("raw_shrimp", 30, 70, 1.0),)),

    Activity("mountain_stream","Mountain Stream",     "angling",     xp_per_hour=1300, level_req=20,
             description="Cold, clear streams running down from the peaks.",
             loot_table=(drop("raw_trout", 20, 45, 1.0),)),

    Activity("river_run",      "River Run",           "angling",     xp_per_hour=1800, level_req=30,
             description="Salmon running upstream through the valleys.",
             loot_table=(drop("raw_salmon", 18, 38, 1.0),)),

    Activity("deep_cove",      "Deep Cove",           "angling",     xp_per_hour=2500, level_req=45,
             description="A sheltered cove where large fish gather.",
             loot_table=(drop("raw_tuna", 14, 30, 1.0),)),

    Activity("lobster_shelf",  "Lobster Shelf",       "angling",     xp_per_hour=3200, level_req=50,
             description="Rocky outcrops just offshore, good for pots.",
             loot_table=(drop("raw_lobster", 10, 22, 1.0),)),

    Activity("open_water",     "Open Water",          "angling",     xp_per_hour=4200, level_req=60,
             description="Far out to sea, where the big ones swim.",
             loot_table=(drop("raw_swordfish", 8, 16, 1.0),)),

    Activity("abyssal_shelf",  "Abyssal Shelf",       "angling",     xp_per_hour=6000, level_req=76,
             description="The edge of the shelf. Something large circles below.",
             loot_table=(drop("raw_shark", 5, 12, 1.0),)),

    # ── Trapping ──────────────────────────────────────────────────────────────
    Activity("marsh_snares",   "Marsh Snares",        "trapping",    xp_per_hour=600,  level_req=1,
             description="Simple snares set through the marshland.",
             loot_table=(drop("bones", 15, 35, 1.0), drop("hide", 5, 15, 0.7))),

    Activity("forest_blind",   "Forest Blind",        "trapping",    xp_per_hour=1200, level_req=20,
             description="A hunting blind in the deeper forest.",
             loot_table=(drop("bones", 12, 28, 1.0), drop("big_bones", 3, 8, 0.4), drop("hide", 8, 20, 1.0), drop("herbs", 2, 6, 0.4))),

    Activity("highland_hunt",  "Highland Hunt",       "trapping",    xp_per_hour=2200, level_req=40,
             description="Tracking large game across the open highlands.",
             loot_table=(drop("big_bones", 8, 20, 1.0), drop("hide", 10, 25, 1.0), drop("dragonhide", 1, 3, 0.1), drop("herbs", 3, 8, 0.6))),

    # ── Alchemy (potions + cooking) ───────────────────────────────────────────
    Activity("cook_shrimp",    "Cook Shrimp",         "alchemy",     xp_per_hour=800,  level_req=1,
             description="Cook shrimp over the campfire.",
             loot_table=(drop("shrimp", 25, 55, 0.85),),
             consumes=(("raw_shrimp", 40),)),

    Activity("cook_trout",     "Cook Trout",          "alchemy",     xp_per_hour=1600, level_req=15,
             description="Cook trout on a range.",
             loot_table=(drop("trout", 18, 38, 0.80),),
             consumes=(("raw_trout", 28),)),

    Activity("cook_salmon",    "Cook Salmon",         "alchemy",     xp_per_hour=2200, level_req=25,
             description="Cook salmon on a range.",
             loot_table=(drop("salmon", 15, 32, 0.78),),
             consumes=(("raw_salmon", 23),)),

    Activity("cook_tuna",      "Cook Tuna",           "alchemy",     xp_per_hour=3000, level_req=35,
             description="Cook tuna on a range.",
             loot_table=(drop("tuna", 12, 26, 0.75),),
             consumes=(("raw_tuna", 19),)),

    Activity("cook_lobster",   "Cook Lobster",        "alchemy",     xp_per_hour=3800, level_req=40,
             description="Cook lobster on a range.",
             loot_table=(drop("lobster", 10, 20, 0.73),),
             consumes=(("raw_lobster", 15),)),

    Activity("cook_swordfish", "Cook Swordfish",      "alchemy",     xp_per_hour=4600, level_req=50,
             description="Cook swordfish on a range.",
             loot_table=(drop("swordfish", 8, 16, 0.70),),
             consumes=(("raw_swordfish", 12),)),

    Activity("cook_shark",     "Cook Shark",          "alchemy",     xp_per_hour=6500, level_req=70,
             description="Cook shark on a range.",
             loot_table=(drop("shark", 5, 12, 0.65),),
             consumes=(("raw_shark", 8),)),

    Activity("brew_potions",    "Brew Potions",        "alchemy",     xp_per_hour=2000, level_req=20,
             description="Brew medicinal potions from grimy herbs gathered in the wilds.",
             loot_table=(drop("healing_potion", 8, 18, 1.0),),
             consumes=(("herbs", 15),)),

    # ── Smithing ──────────────────────────────────────────────────────────────
    Activity("smelt_bronze",   "Smelt Bronze",        "smithing",    xp_per_hour=600,  level_req=1,
             description="Smelt copper and tin into bronze bars.",
             loot_table=(drop("bronze_bar", 20, 45, 1.0),),
             consumes=(("copper_ore", 33), ("tin_ore", 33))),

    Activity("smelt_iron",     "Smelt Iron",          "smithing",    xp_per_hour=1200, level_req=15,
             description="Smelt iron ore into bars.",
             loot_table=(drop("iron_bar", 15, 35, 0.9),),
             consumes=(("iron_ore", 25),)),

    Activity("smelt_steel",    "Smelt Steel",         "smithing",    xp_per_hour=2000, level_req=30,
             description="Smelt iron and coal into steel.",
             loot_table=(drop("steel_bar", 10, 25, 0.9),),
             consumes=(("iron_ore", 16), ("coal", 16))),

    Activity("smelt_mithril",  "Smelt Mithril",       "smithing",    xp_per_hour=3500, level_req=50,
             description="Smelt mithril ore into bars.",
             loot_table=(drop("mithril_bar", 6, 15, 1.0),),
             consumes=(("mithril_ore", 11), ("coal", 22))),

    Activity("smelt_adamant",  "Smelt Adamantite",    "smithing",    xp_per_hour=5000, level_req=70,
             description="Smelt adamantite ore into bars.",
             loot_table=(drop("adamant_bar", 4, 10, 1.0),),
             consumes=(("adamant_ore", 7), ("coal", 21))),

    Activity("smelt_rune",     "Smelt Runite",        "smithing",    xp_per_hour=8000, level_req=85,
             description="Smelt runite ore into bars at the grand forge.",
             loot_table=(drop("rune_bar", 2, 5, 1.0),),
             consumes=(("rune_ore", 4), ("coal", 16))),

    # ── Combat areas (skill determined by equipped weapon) ───────────────────
    # Sword → Swordplay, Bow → Marksmanship, Staff → Spellcraft
    # Guard trains passively alongside any offensive combat skill.
    Activity("marsh_slimes",   "Marsh Slimes",        "swordplay",   xp_per_hour=800,  level_req=1,
             description="Weak creatures lurking in the settlement's marsh.",
             loot_table=(drop("bones", 10, 25, 1.0), drop("gold", 5, 20, 1.0)),
             hp_per_hour=12,
             combat_area=True,
             consumes_ranged=(("bronze_arrows", 25),),
             consumes_magic=(("air_rune", 15),),
             enemy_pool=(
                 enemy("Bog Crawler",   "Lumbers through the mud, slow but relentless.",          xp_mult=0.95, loot_mult=1.0,  hp_mult=0.9, weight=10),
                 enemy("Swamp Leech",   "Latches on and drains energy quickly.",                  xp_mult=1.0,  loot_mult=1.1,  hp_mult=1.0, weight=8),
                 enemy("Rot Husk",      "An animated corpse, easy to put down.",                  xp_mult=1.1,  loot_mult=0.9,  hp_mult=0.8, weight=5),
                 enemy("Mire Horror",   "Rises from the deep mud — rarely seen, never forgotten.", xp_mult=1.5,  loot_mult=1.4,  hp_mult=1.3, weight=2),
             )),

    Activity("goblin_camp",    "Goblin Camp",         "swordplay",   xp_per_hour=1400, level_req=5,
             description="A disorganised goblin camp on the outskirts.",
             loot_table=(drop("bones", 15, 30, 1.0), drop("gold", 15, 50, 1.0), drop("bronze_arrows", 5, 20, 0.6), drop("feathers", 5, 15, 0.5)),
             hp_per_hour=12,
             combat_area=True,
             consumes_ranged=(("iron_arrows", 20),),
             consumes_magic=(("fire_rune", 15),),
             enemy_pool=(
                 enemy("Goblin Runt",      "Weak but loud — tends to fetch reinforcements.",      xp_mult=0.9,  loot_mult=0.9,  hp_mult=0.8, weight=10),
                 enemy("Goblin Raider",    "Standard camp fighter, nothing special.",              xp_mult=1.0,  loot_mult=1.0,  hp_mult=1.0, weight=8),
                 enemy("Goblin Shaman",    "Casts weak curses that slow your recovery.",           xp_mult=1.2,  loot_mult=1.1,  hp_mult=1.1, weight=4),
                 enemy("Goblin Warchief",  "Calls the whole camp to arms.",                        xp_mult=1.5,  loot_mult=1.4,  hp_mult=1.3, weight=2),
             )),

    Activity("wolf_pack",      "Wolf Pack",           "swordplay",   xp_per_hour=2200, level_req=15,
             description="Wolves prowling the northern treeline.",
             loot_table=(drop("bones", 12, 25, 1.0), drop("gold", 30, 80, 1.0)),
             hp_per_hour=25,
             combat_area=True,
             consumes_ranged=(("iron_arrows", 25),),
             consumes_magic=(("fire_rune", 18),),
             enemy_pool=(
                 enemy("Lone Wolf",    "Separated from the pack — easier to handle.",             xp_mult=0.9,  loot_mult=1.0,  hp_mult=0.9, weight=10),
                 enemy("Grey Wolf",    "Pack hunter, coordinates with others nearby.",             xp_mult=1.0,  loot_mult=1.0,  hp_mult=1.0, weight=8),
                 enemy("Wolf Alpha",   "Leads the local pack, fights with purpose.",               xp_mult=1.2,  loot_mult=1.1,  hp_mult=1.2, weight=4),
                 enemy("Dire Wolf",    "An ancient variant — huge, scarred, and vicious.",         xp_mult=1.5,  loot_mult=1.4,  hp_mult=1.4, weight=2),
             )),

    Activity("bandit_ruins",   "Bandit Ruins",        "swordplay",   xp_per_hour=3500, level_req=30,
             description="Organised bandits who've claimed the old ruins.",
             loot_table=(drop("bones", 10, 20, 1.0), drop("gold", 60, 150, 1.0), drop("iron_arrows", 5, 15, 0.5), drop("steel_arrows", 2, 8, 0.3), drop("feathers", 8, 20, 0.6)),
             hp_per_hour=45,
             combat_area=True,
             consumes_ranged=(("steel_arrows", 18),),
             consumes_magic=(("air_rune", 15),),
             enemy_pool=(
                 enemy("Bandit Scout",    "Lightly armed, relies on hit-and-run.",                xp_mult=0.9,  loot_mult=0.9,  hp_mult=0.9, weight=10),
                 enemy("Bandit Warrior",  "Trained fighter with decent gear.",                    xp_mult=1.0,  loot_mult=1.0,  hp_mult=1.0, weight=8),
                 enemy("Bandit Hexblade", "Blends rogue magic with swordwork — unpredictable.",   xp_mult=1.2,  loot_mult=1.2,  hp_mult=1.1, weight=4),
                 enemy("Bandit Commander","Veteran officer, well-equipped and disciplined.",       xp_mult=1.5,  loot_mult=1.5,  hp_mult=1.3, weight=2),
             )),

    Activity("lesser_fiends",  "Lesser Fiends",       "swordplay",   xp_per_hour=5500, level_req=50,
             description="Fiends that crawl out of the volcanic fissures at night.",
             loot_table=(drop("big_bones", 8, 18, 1.0), drop("gold", 100, 250, 1.0), drop("mithril_arrows", 2, 8, 0.4)),
             hp_per_hour=70,
             combat_area=True,
             consumes_ranged=(("mithril_arrows", 12),),
             consumes_magic=(("earth_rune", 12),),
             enemy_pool=(
                 enemy("Ash Fiend",       "The weakest fiend variant — still dangerous.",         xp_mult=0.9,  loot_mult=1.0,  hp_mult=0.9, weight=10),
                 enemy("Ember Fiend",     "Standard fiend, radiates intense heat.",                xp_mult=1.0,  loot_mult=1.0,  hp_mult=1.0, weight=8),
                 enemy("Cinder Wraith",   "Semi-corporeal, hard to land clean hits on.",           xp_mult=1.2,  loot_mult=1.1,  hp_mult=1.1, weight=4),
                 enemy("Pyroclast Lord",  "Erupts from the fissures with devastating force.",      xp_mult=1.6,  loot_mult=1.5,  hp_mult=1.4, weight=2),
             )),

    Activity("greater_fiends", "Greater Fiends",      "swordplay",   xp_per_hour=8000, level_req=70,
             description="Heavily armoured fiends from deep below.",
             loot_table=(drop("big_bones", 6, 14, 1.0), drop("gold", 200, 500, 1.0), drop("adamant_arrows", 2, 6, 0.3), drop("rune_arrows", 1, 3, 0.1)),
             hp_per_hour=100,
             combat_area=True,
             consumes_ranged=(("adamant_arrows", 8),),
             consumes_magic=(("fire_rune", 8), ("air_rune", 8)),
             enemy_pool=(
                 enemy("Iron Fiend",      "Encased in natural armour, slow but crushing.",        xp_mult=1.0,  loot_mult=1.0,  hp_mult=1.0, weight=10),
                 enemy("Void Stalker",    "Shifts position between dimensions mid-fight.",         xp_mult=1.2,  loot_mult=1.2,  hp_mult=1.1, weight=6),
                 enemy("Abyssal Dread",   "Enormous. Its presence alone drains your strength.",   xp_mult=1.4,  loot_mult=1.3,  hp_mult=1.3, weight=3),
                 enemy("The Unnamed",     "Something very old. It shouldn't still exist.",         xp_mult=2.0,  loot_mult=1.8,  hp_mult=1.6, weight=1),
             )),

    # ── Devotion (shrines, prayer) ────────────────────────────────────────────
    Activity("settlement_shrine", "Settlement Shrine", "devotion",    xp_per_hour=500,  level_req=1,
             description="Bury bones at the settlement's small roadside shrine.",
             consumes=(("bones", 25),)),

    Activity("forest_altar",    "Forest Altar",        "devotion",    xp_per_hour=1800, level_req=20,
             description="Offer bones at an ancient altar deep in the forest.",
             consumes=(("big_bones", 10),)),

    Activity("high_altar",      "High Altar",          "devotion",    xp_per_hour=4000, level_req=50,
             description="Pray at the High Altar in the ruins. Requires big bones.",
             consumes=(("big_bones", 20),)),

    # ── Spellcraft (combat training is done at combat areas with a staff) ─────
    Activity("cantrip_study",    "Cantrip Study",       "spellcraft",   xp_per_hour=600,  level_req=1,
             description="Practice basic cantrips and spell forms at the settlement.",
             loot_table=(drop("air_rune", 5, 15, 0.5), drop("gold", 5, 15, 0.8))),

    # ── Lore ──────────────────────────────────────────────────────────────────
    Activity("rune_study",       "Rune Study",          "lore",         xp_per_hour=400,  level_req=1,
             description="Study rune theory at the settlement library.",
             loot_table=(drop("air_rune", 10, 25, 1.0), drop("fire_rune", 8, 20, 0.8))),

    Activity("ancient_texts",    "Ancient Texts",       "lore",         xp_per_hour=1200, level_req=20,
             description="Decipher recovered texts from the old world.",
             loot_table=(drop("fire_rune", 12, 28, 1.0), drop("earth_rune", 10, 22, 0.9), drop("enchanted_cloth", 2, 5, 0.6))),

    Activity("veil_research",    "Veil Research",       "lore",         xp_per_hour=3000, level_req=50,
             description="Study the veil itself — dangerous, but immensely enlightening.",
             loot_table=(drop("water_rune", 8, 20, 1.0), drop("air_rune", 10, 25, 1.0), drop("enchanted_cloth", 4, 10, 0.8))),

    # ── Carpentry ─────────────────────────────────────────────────────────────
    Activity("cut_shafts",       "Cut Arrow Shafts",    "carpentry",    xp_per_hour=500,  level_req=1,
             description="Cut and fletch log shafts for arrows.",
             loot_table=(drop("arrow_shaft", 50, 100, 1.0),),
             consumes=(("logs", 20), ("feathers", 12))),

    Activity("fletch_bronze",    "Fletch Bronze Arrows","carpentry",    xp_per_hour=600,  level_req=1,
             description="Fit bronze arrowheads onto arrow shafts.",
             loot_table=(drop("bronze_arrows", 50, 100, 1.0),),
             consumes=(("arrow_shaft", 30), ("bronze_arrowhead", 30))),

    Activity("fletch_iron",      "Fletch Iron Arrows",  "carpentry",    xp_per_hour=1200, level_req=20,
             description="Fit iron arrowheads onto arrow shafts.",
             loot_table=(drop("iron_arrows", 35, 75, 1.0),),
             consumes=(("arrow_shaft", 25), ("iron_arrowhead", 25))),

    Activity("fletch_steel",     "Fletch Steel Arrows", "carpentry",    xp_per_hour=2000, level_req=35,
             description="Fit steel arrowheads onto arrow shafts.",
             loot_table=(drop("steel_arrows", 25, 55, 1.0),),
             consumes=(("arrow_shaft", 20), ("steel_arrowhead", 20))),

    Activity("fletch_mithril",   "Fletch Mithril Arrows","carpentry",   xp_per_hour=3000, level_req=50,
             description="Fit mithril arrowheads onto reinforced shafts.",
             loot_table=(drop("mithril_arrows", 15, 35, 1.0),),
             consumes=(("arrow_shaft", 15), ("mithril_arrowhead", 15))),

    Activity("fletch_adamant",   "Fletch Adamant Arrows","carpentry",   xp_per_hour=4500, level_req=70,
             description="Fit adamantite arrowheads onto hardened shafts.",
             loot_table=(drop("adamant_arrows", 10, 25, 1.0),),
             consumes=(("arrow_shaft", 10), ("adamant_arrowhead", 10))),
]}

# Activities grouped by skill, sorted by level requirement
BY_SKILL: dict[str, list[Activity]] = {}
for _a in ACTIVITIES.values():
    BY_SKILL.setdefault(_a.skill, []).append(_a)
for _lst in BY_SKILL.values():
    _lst.sort(key=lambda a: a.level_req)
