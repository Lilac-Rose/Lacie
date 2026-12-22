"""
Narrative flavor text for activity collect reports.

Each activity has a pool of short lines that get picked randomly on collect.
Higher-tier activities have their own distinct tone.
Add more lines freely — the more variety, the better.
"""

import random

# Maps activity_id → list of flavor strings.
# A None entry means no flavor for that activity yet.
_FLAVOR: dict[str, list[str]] = {
    # ── Foraging ──────────────────────────────────────────────────────────────
    "scrub_trees": [
        "The trees here are thin and unremarkable. You don't mind.",
        "Quiet work. The kind where your mind has room to wander.",
        "A rabbit watched you from the undergrowth for most of the afternoon.",
        "The axe felt right today. Some days it does.",
    ],
    "oak_grove": [
        "The oaks have been here longer than anyone in the settlement. You take what you need and leave the rest.",
        "Late light through the canopy. It's a good place to work.",
        "The bark smells like rain even when it hasn't rained.",
    ],
    "willowbank": [
        "The willows hang over the water like they're listening for something.",
        "Wet boots, good logs. Fair trade.",
        "You worked downstream of the settlement. The river was quiet today.",
    ],
    "maple_ridge": [
        "The highland air is cold up here. The wood is denser for it.",
        "You found old initials carved into one of the maples. Someone else was here, once.",
        "Hard work. The good kind.",
    ],
    "yew_hollow": [
        "The hollow is older than the settlement by a long way. The yews know it.",
        "It took longer than it should have. Some of these trees don't want to come down.",
        "Shadows come early in the hollow. You didn't stay after dark.",
    ],
    "ashwood_reach": [
        "The pale trees are strange up close. The wood feels warm even in cold weather.",
        "You worked carefully. Something about this place makes you careful.",
        "Three hours of work. Quiet the whole time, except for the wind.",
    ],

    # ── Prospecting ───────────────────────────────────────────────────────────
    "copper_seam": [
        "Straightforward work. The copper practically falls out of the rock here.",
        "Dusty, noisy, honest.",
        "You found a small green crystal lodged in the seam. No idea what it is. Left it.",
    ],
    "tin_vein": [
        "The vein runs deeper than you expected. Good.",
        "Tin comes easy. Good for a day when you want to think.",
    ],
    "iron_shelf": [
        "The cliff face is generous when you know where to strike.",
        "Your arms are tired. The ore pile is worth it.",
        "Someone left a bent pick jammed in a crack. Old work.",
    ],
    "coal_tunnels": [
        "The tunnels smell like old smoke. Someone mined here before the settlement arrived.",
        "Three hours underground. The light at the exit looked very good after.",
        "Coal dust on everything. You stopped noticing after the first hour.",
    ],
    "gold_pocket": [
        "Everyone gets lucky sometimes. Today was your day.",
        "You found it three feet deeper than expected. Worth the extra digging.",
    ],
    "mithril_vein": [
        "The ore looks wrong — too blue, too cold. The hammer rings different on it.",
        "It takes three times the effort of iron. Everything worth having does.",
    ],
    "adamant_face": [
        "Your pick dulled twice. That's why they call it what they call it.",
        "Slow work. The rock doesn't give anything away for free.",
    ],
    "runite_depths": [
        "The ore hums faintly. You've heard that before. You've learned to ignore it.",
        "Deep enough that the temperature drops. The ore glows very slightly in the dark.",
    ],

    # ── Angling ───────────────────────────────────────────────────────────────
    "shallows": [
        "The water was clear today. You could see them moving before they bit.",
        "Easy work if you're patient. You are.",
        "A child from the settlement came to watch for a while. You showed them how to hold the line.",
    ],
    "mountain_stream": [
        "Cold feet, good fish. The streams up here run fast.",
        "The trout fight harder than you expect for their size.",
        "You ate lunch on a rock in the middle of the stream. Couldn't think of a better place.",
    ],
    "river_run": [
        "Salmon season. The river is busy with something that isn't you.",
        "Good haul. The current fights you, but that's the point.",
    ],
    "deep_cove": [
        "The cove is sheltered from the wind. Easier than the open water, harder than the stream.",
        "You saw something large in the water that wasn't a fish. It didn't surface again.",
    ],
    "lobster_shelf": [
        "The pots came up heavy. Good day.",
        "Lobster pots require patience you've had to learn.",
    ],
    "open_water": [
        "The sea is indifferent. You respect that about it.",
        "Far enough out that the settlement is a smudge on the horizon.",
        "The swell was bad in the afternoon. You kept working.",
    ],
    "abyssal_shelf": [
        "The water here has a colour it shouldn't. Dark and old.",
        "Something circled the boat twice. You didn't look at it directly.",
        "Good catch. You didn't stay longer than you had to.",
    ],

    # ── Trapping ──────────────────────────────────────────────────────────────
    "marsh_snares": [
        "The marsh gives you something every time, if you set the snares right.",
        "Wet going. Worth it.",
    ],
    "forest_blind": [
        "Three hours in the blind before anything moved. Worth it.",
        "The forest is patient. You're learning to be.",
    ],
    "highland_hunt": [
        "The game up here is fast. You're faster now than you used to be.",
        "Open sky, cold air, long sight lines. Good hunting.",
    ],

    # ── Alchemy ───────────────────────────────────────────────────────────────
    "cook_shrimp": [
        "Simple food done right. Nothing wrong with that.",
        "The settlement fire is busy in the evenings. You found a quiet spot.",
    ],
    "cook_trout": ["Clean work. The fish were fresh."],
    "cook_salmon": ["The settlement smells better when someone's cooking properly."],
    "cook_tuna": ["Takes longer than the river fish. The result justifies it."],
    "cook_lobster": ["Getting the lobster right requires attention. You gave it."],
    "cook_swordfish": ["This is not beginner's work. You're not a beginner anymore."],
    "cook_shark": [
        "Shark meat is dense and difficult. You've made it work.",
        "Three hours of preparation for a few hours of eating. Some things are worth it.",
    ],

    # ── Smithing ──────────────────────────────────────────────────────────────
    "smelt_bronze": [
        "The forge is hot and honest. Bronze comes easy when you know the heat.",
        "First metal, oldest alloy. There's something to that.",
    ],
    "smelt_iron": ["Iron is straightforward when you respect it."],
    "smelt_steel": [
        "Steel is two things made into one better thing. You like that.",
        "The coal ratio matters. You've learned that by now.",
    ],
    "smelt_mithril": ["The blue fades when it cools. Only a trace remains."],
    "smelt_adamant": ["Your arms ache. The bars are flawless."],
    "smelt_rune": [
        "The grand forge runs hotter than anything else in the settlement. You understand why now.",
        "The ore resists the heat longer than it should. Then suddenly it doesn't.",
    ],

    # ── Combat ────────────────────────────────────────────────────────────────
    "marsh_slimes": [
        "Unpleasant work. Someone has to do it.",
        "They don't fight well, but there are always more of them.",
        "You came back smelling like the marsh. You've smelled worse.",
    ],
    "goblin_camp": [
        "They argue with each other more than they fight you.",
        "Disorganised. Good.",
        "One of them tried to negotiate. You almost respected it.",
    ],
    "wolf_pack": [
        "The wolves are smarter than the goblins. More honest about it.",
        "You respect them. The feeling is not mutual.",
        "Cold work in the northern treeline. The wolves keep you moving.",
    ],
    "bandit_ruins": [
        "They had a system. You interrupted it.",
        "Better equipped than the goblins. Not better trained.",
        "The ruins smell like old fire and bad decisions.",
    ],
    "lesser_fiends": [
        "The fissures run hot. The fiends run hotter.",
        "You've stopped flinching when the ground shifts. That took time.",
        "They don't retreat. You have to end it every time.",
    ],
    "greater_fiends": [
        "Heavily armoured, slow to anger, devastating once angry.",
        "You came back with two new scars. Both earned.",
        "The deep caves are no place for second thoughts.",
    ],
}


def get_flavor(activity_id: str, conn=None) -> str | None:
    """
    Return a random flavor line for an activity, or None if none exist.

    If a DB connection is provided, lines stored in activity_flavor are
    added to the pool alongside the hardcoded ones. This lets staff append
    new lines via bot commands without touching this file.
    """
    lines: list[str] = list(_FLAVOR.get(activity_id) or [])
    if conn is not None:
        db_rows = conn.execute(
            "SELECT text FROM activity_flavor WHERE activity_id = ?",
            (activity_id,),
        ).fetchall()
        lines.extend(r["text"] for r in db_rows)
    return random.choice(lines) if lines else None
