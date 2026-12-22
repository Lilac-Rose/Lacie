"""
Character origins — chosen once during character creation.

Origins are purely flavour + starting conditions. The ongoing XP bonus system
belongs to factions. Origins give a one-time starting kit and shape how your
character's story begins.
"""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class StartingItem:
    item_id: str
    quantity: int


@dataclass(frozen=True)
class Origin:
    id: str
    name: str
    tagline: str           # One line shown in the select menu
    description: str       # Shown in the full embed
    emoji: str
    starting_items: tuple[StartingItem, ...]
    starting_gold: int = 0
    # Portrait filename in mmo/assets/portraits/ (without extension).
    # None until art is commissioned.
    portrait: str | None = None


ORIGINS: dict[str, Origin] = {o.id: o for o in [
    Origin(
        id="wanderer",
        name="Wanderer",
        emoji="🧭",
        tagline="Every road is familiar. Every face a stranger.",
        description=(
            "You've drifted from settlement to settlement your whole life, "
            "picking up odd jobs and surviving on your wits. "
            "You arrived here like you arrived everywhere — just passing through. "
            "Maybe this time you'll stay."
        ),
        starting_items=(
            StartingItem("logs", 20),
            StartingItem("raw_trout", 10),
        ),
        starting_gold=50,
        portrait="origin_wanderer",
    ),
    Origin(
        id="ironhand",
        name="Ironhand",
        emoji="⚒️",
        tagline="You built things. You'll build more.",
        description=(
            "You grew up working a forge or a quarry — maybe both. "
            "Your hands are rough and your eye for materials is sharp. "
            "The settlement needs crafters more than it needs heroes, "
            "and you've never much minded getting dirty."
        ),
        starting_items=(
            StartingItem("copper_ore", 30),
            StartingItem("tin_ore", 30),
            StartingItem("coal", 10),
        ),
        starting_gold=20,
        portrait="origin_ironhand",
    ),
    Origin(
        id="bladesworn",
        name="Bladesworn",
        emoji="⚔️",
        tagline="You were trained for war. The war just never came.",
        description=(
            "You trained under someone who knew how to fight — a guard captain, "
            "a retired soldier, a wandering duelist. "
            "You're better with a blade than most people your age, "
            "and worse at everything else."
        ),
        starting_items=(
            StartingItem("bronze_sword", 1),
            StartingItem("bones", 10),
        ),
        starting_gold=15,
        portrait="origin_bladesworn",
    ),
    Origin(
        id="inkscribe",
        name="Inkscribe",
        emoji="📜",
        tagline="Knowledge is the only thing worth carrying.",
        description=(
            "You read everything you could find. History, alchemy, folk remedies, "
            "star charts — none of it was wasted. "
            "You may not be the strongest person in the settlement, "
            "but you're almost certainly the most prepared."
        ),
        starting_items=(
            StartingItem("herbs", 15),
            StartingItem("shrimp", 10),
        ),
        starting_gold=30,
        portrait="origin_inkscribe",
    ),
    Origin(
        id="tidecaller",
        name="Tidecaller",
        emoji="🎣",
        tagline="The water always brought you back.",
        description=(
            "You grew up near the coast or a river — it doesn't matter which. "
            "You know how to read the water, set a line, and keep yourself fed "
            "when everyone else is going hungry. "
            "It's a quieter kind of skill, but a useful one."
        ),
        starting_items=(
            StartingItem("raw_salmon", 15),
            StartingItem("trout", 10),
            StartingItem("raw_shrimp", 20),
        ),
        starting_gold=25,
        portrait="origin_tidecaller",
    ),
    Origin(
        id="veilborn",
        name="Veilborn",
        emoji="🌑",
        tagline="You didn't choose the veil. The veil chose you.",
        description=(
            "Something shifted in the world the night you were born, "
            "and you've felt it ever since. Dreams that aren't quite dreams. "
            "Voices in the static between words. "
            "You came to the settlement for a reason you can't quite name — "
            "but the runes respond to your touch like old friends."
        ),
        starting_items=(
            StartingItem("air_rune", 20),
            StartingItem("fire_rune", 15),
            StartingItem("enchanted_cloth", 3),
        ),
        starting_gold=10,
        portrait="origin_veilborn",
    ),
]}
