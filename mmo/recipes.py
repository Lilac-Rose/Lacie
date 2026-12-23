"""
Crafting recipes.

Each recipe consumes items from inventory and produces an output item,
granting skill XP. Add new recipes here — no DB changes needed.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Recipe:
    id: str                                     # Unique key, matches output item_id
    output_item: str                            # item_id produced
    output_qty: int                             # How many produced per craft
    skill: str                                  # Skill used
    level_req: int                              # Minimum level required
    xp_reward: int                              # XP granted on craft
    ingredients: tuple[tuple[str, int], ...]   # ((item_id, qty), ...)


RECIPES: dict[str, Recipe] = {r.id: r for r in [

    # ── Smithing — Arrowheads ─────────────────────────────────────────────────
    Recipe("bronze_arrowhead",  "bronze_arrowhead",  10, "smithing",  1,  10, (("bronze_bar",  1),)),
    Recipe("iron_arrowhead",    "iron_arrowhead",    10, "smithing",  15, 20, (("iron_bar",    1),)),
    Recipe("steel_arrowhead",   "steel_arrowhead",   10, "smithing",  30, 35, (("steel_bar",   1),)),
    Recipe("mithril_arrowhead", "mithril_arrowhead", 10, "smithing",  50, 65, (("mithril_bar", 1),)),
    Recipe("adamant_arrowhead", "adamant_arrowhead", 10, "smithing",  70, 95, (("adamant_bar", 1),)),

    # ── Smithing — Weapons ────────────────────────────────────────────────────
    Recipe("bronze_sword",  "bronze_sword",  1, "smithing",  1,  25,  (("bronze_bar",  1),)),
    Recipe("iron_sword",    "iron_sword",    1, "smithing",  15, 50,  (("iron_bar",    1),)),
    Recipe("steel_sword",   "steel_sword",   1, "smithing",  30, 75,  (("steel_bar",   1),)),
    Recipe("mithril_sword", "mithril_sword", 1, "smithing",  55, 150, (("mithril_bar", 2),)),
    Recipe("adamant_sword", "adamant_sword", 1, "smithing",  70, 200, (("adamant_bar", 2),)),
    Recipe("rune_sword",    "rune_sword",    1, "smithing",  85, 300, (("rune_bar",    2),)),

    # ── Smithing — Helms ──────────────────────────────────────────────────────
    Recipe("bronze_helm",        "bronze_helm",        1, "smithing",  1,  25,  (("bronze_bar",  2),)),
    Recipe("iron_helm",          "iron_helm",          1, "smithing",  15, 50,  (("iron_bar",    2),)),
    Recipe("steel_helm",         "steel_helm",         1, "smithing",  30, 75,  (("steel_bar",   2),)),
    Recipe("mithril_helm",       "mithril_helm",       1, "smithing",  55, 150, (("mithril_bar", 3),)),
    Recipe("adamant_helm",       "adamant_helm",       1, "smithing",  70, 200, (("adamant_bar", 3),)),
    Recipe("rune_helm",          "rune_helm",          1, "smithing",  85, 300, (("rune_bar",    3),)),

    # ── Smithing — Platebodies ────────────────────────────────────────────────
    Recipe("bronze_platebody",   "bronze_platebody",   1, "smithing",  1,  75,  (("bronze_bar",  5),)),
    Recipe("iron_platebody",     "iron_platebody",     1, "smithing",  15, 125, (("iron_bar",    5),)),
    Recipe("steel_platebody",    "steel_platebody",    1, "smithing",  30, 187, (("steel_bar",   5),)),
    Recipe("mithril_platebody",  "mithril_platebody",  1, "smithing",  55, 350, (("mithril_bar", 5),)),
    Recipe("adamant_platebody",  "adamant_platebody",  1, "smithing",  70, 500, (("adamant_bar", 5),)),
    Recipe("rune_platebody",     "rune_platebody",     1, "smithing",  85, 750, (("rune_bar",    5),)),

    # ── Smithing — Platelegs ──────────────────────────────────────────────────
    Recipe("bronze_platelegs",   "bronze_platelegs",   1, "smithing",  1,  50,  (("bronze_bar",  3),)),
    Recipe("iron_platelegs",     "iron_platelegs",     1, "smithing",  15, 100, (("iron_bar",    3),)),
    Recipe("steel_platelegs",    "steel_platelegs",    1, "smithing",  30, 150, (("steel_bar",   3),)),
    Recipe("mithril_platelegs",  "mithril_platelegs",  1, "smithing",  55, 250, (("mithril_bar", 3),)),
    Recipe("adamant_platelegs",  "adamant_platelegs",  1, "smithing",  70, 350, (("adamant_bar", 3),)),
    Recipe("rune_platelegs",     "rune_platelegs",     1, "smithing",  85, 500, (("rune_bar",    3),)),

    # ── Smithing — Shields ────────────────────────────────────────────────────
    Recipe("bronze_shield",      "bronze_shield",      1, "smithing",  1,  25,  (("bronze_bar",  2),)),
    Recipe("iron_shield",        "iron_shield",        1, "smithing",  15, 50,  (("iron_bar",    2),)),
    Recipe("steel_shield",       "steel_shield",       1, "smithing",  30, 75,  (("steel_bar",   2),)),
    Recipe("mithril_shield",     "mithril_shield",     1, "smithing",  55, 150, (("mithril_bar", 2),)),
    Recipe("adamant_shield",     "adamant_shield",     1, "smithing",  70, 200, (("adamant_bar", 2),)),
    Recipe("rune_shield",        "rune_shield",        1, "smithing",  85, 300, (("rune_bar",    2),)),

    # ── Carpentry — Bows ──────────────────────────────────────────────────────
    Recipe("shortbow",        "shortbow",        1, "carpentry",  1,  50,  (("logs",        2),)),
    Recipe("oak_bow",         "oak_bow",         1, "carpentry", 15, 120,  (("oak_logs",    2),)),
    Recipe("willow_bow",      "willow_bow",      1, "carpentry", 30, 250,  (("willow_logs", 2),)),
    Recipe("yew_bow",         "yew_bow",         1, "carpentry", 50, 500,  (("yew_logs",    2),)),
    Recipe("magic_bow",       "magic_bow",       1, "carpentry", 70, 900,  (("magic_logs",  2),)),

    # ── Carpentry — Staves ────────────────────────────────────────────────────
    Recipe("apprentice_staff", "apprentice_staff", 1, "carpentry",  5,  60,  (("logs",        2),)),
    Recipe("adept_staff",      "adept_staff",      1, "carpentry", 20, 160,  (("oak_logs",    2),)),
    Recipe("mystic_staff",     "mystic_staff",     1, "carpentry", 40, 320,  (("willow_logs", 2),)),
    Recipe("arcane_staff",     "arcane_staff",     1, "carpentry", 60, 580,  (("maple_logs",  2),)),
    Recipe("void_staff",       "void_staff",       1, "carpentry", 75, 950,  (("yew_logs",    2),)),

    # ── Tailoring — Leather Armour ────────────────────────────────────────────
    Recipe("leather_coif",    "leather_coif",    1, "tailoring",  1,  30,  (("hide", 2),)),
    Recipe("leather_body",    "leather_body",    1, "tailoring",  1,  50,  (("hide", 3),)),
    Recipe("leather_chaps",   "leather_chaps",   1, "tailoring",  1,  40,  (("hide", 2),)),
    Recipe("studded_coif",    "studded_coif",    1, "tailoring", 20,  90,  (("hide", 2), ("bronze_bar", 1))),
    Recipe("studded_body",    "studded_body",    1, "tailoring", 20, 150,  (("hide", 3), ("bronze_bar", 2))),
    Recipe("studded_chaps",   "studded_chaps",   1, "tailoring", 20, 120,  (("hide", 2), ("bronze_bar", 1))),
    Recipe("dragonhide_coif", "dragonhide_coif", 1, "tailoring", 50, 400,  (("dragonhide", 2),)),
    Recipe("dragonhide_body", "dragonhide_body", 1, "tailoring", 50, 700,  (("dragonhide", 3),)),
    Recipe("dragonhide_chaps","dragonhide_chaps",1, "tailoring", 50, 550,  (("dragonhide", 2),)),

    # ── Tailoring — Magic Robes ───────────────────────────────────────────────
    Recipe("wizard_hood",         "wizard_hood",         1, "tailoring",  1,  25,  (("enchanted_cloth", 1),)),
    Recipe("wizard_robe_top",     "wizard_robe_top",     1, "tailoring",  1,  60,  (("enchanted_cloth", 2),)),
    Recipe("wizard_robe_bottom",  "wizard_robe_bottom",  1, "tailoring",  1,  50,  (("enchanted_cloth", 2),)),
    Recipe("battle_hood",         "battle_hood",         1, "tailoring", 20,  90,  (("enchanted_cloth", 2),)),
    Recipe("battle_robe_top",     "battle_robe_top",     1, "tailoring", 20, 200,  (("enchanted_cloth", 3),)),
    Recipe("battle_robe_bottom",  "battle_robe_bottom",  1, "tailoring", 20, 160,  (("enchanted_cloth", 3),)),
    Recipe("mystic_hood",         "mystic_hood",         1, "tailoring", 40, 300,  (("enchanted_cloth", 3),)),
    Recipe("mystic_robe_top",     "mystic_robe_top",     1, "tailoring", 40, 700,  (("enchanted_cloth", 5),)),
    Recipe("mystic_robe_bottom",  "mystic_robe_bottom",  1, "tailoring", 40, 550,  (("enchanted_cloth", 4),)),
    Recipe("arcane_hood",         "arcane_hood",         1, "tailoring", 70, 800,  (("enchanted_cloth", 4),)),
    Recipe("arcane_robe_top",     "arcane_robe_top",     1, "tailoring", 70, 1800, (("enchanted_cloth", 7),)),
    Recipe("arcane_robe_bottom",  "arcane_robe_bottom",  1, "tailoring", 70, 1400, (("enchanted_cloth", 6),)),

]}

# Recipes grouped by skill, for autocomplete filtering.
BY_SKILL: dict[str, list[Recipe]] = {}
for _r in RECIPES.values():
    BY_SKILL.setdefault(_r.skill, []).append(_r)
