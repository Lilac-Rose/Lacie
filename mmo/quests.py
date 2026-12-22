"""
mmo/quests.py — Quest definitions for the idle MMO.

Each quest is a series of stages with NPC/narrator story text and a task requirement.
Completing all stages grants XP, gold, and item rewards.
"""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class QuestTask:
    """
    type:
      "skill"        — skill at level `level`
      "activity"     — activity `activity` done `count` times total
      "item"         — have `quantity` of `item` (consumed on completion if consumed=True)
      "gold"         — have at least `gold` gold (never consumed)
      "skills_at"    — `count` different skills each at level `level` or above
      "quest_points" — accumulated quest_points >= count
    """
    type: str
    label: str
    skill: str = ""
    level: int = 0
    activity: str = ""
    count: int = 0
    item: str = ""
    quantity: int = 0
    consumed: bool = False
    gold: int = 0


@dataclass(frozen=True)
class QuestStage:
    story: str
    task: QuestTask


@dataclass(frozen=True)
class Quest:
    id: str
    name: str
    tier: str
    description: str
    emoji: str
    prereqs: tuple[str, ...] = ()
    stages: tuple[QuestStage, ...] = ()
    completion_text: str = ""
    reward_xp: tuple[tuple[str, int], ...] = ()
    reward_gold: int = 0
    reward_items: tuple[tuple[str, int], ...] = ()
    quest_points: int = 1


# ---------------------------------------------------------------------------
# NOVICE QUESTS
# ---------------------------------------------------------------------------

first_light = Quest(
    id="first_light",
    name="First Light",
    tier="novice",
    description="Innkeeper Maren wants timber and fish before she'll extend you any credit.",
    emoji="🪵",
    prereqs=(),
    stages=(
        QuestStage(
            story=(
                "Innkeeper Maren eyes you from behind the bar like you owe her something, which you don't — not yet. "
                "\"You want credit at this inn, you earn it,\" she says, wiping a cup that isn't getting any cleaner. "
                "\"The hearth is cold and the larder's empty. Bring me timber — twenty logs at least — and we'll talk.\""
            ),
            task=QuestTask(
                type="item",
                label="Bring 20 logs to Maren",
                item="logs",
                quantity=20,
                consumed=True,
            ),
        ),
        QuestStage(
            story=(
                "Maren stacks the logs without ceremony and jerks her head toward the kitchen. "
                "\"Good. Now the cook needs fish or there's nothing on the table come morning.\" "
                "She slides a cracked bowl across the bar. \"Twenty shrimp. Fresh. Don't bring me anything that smells off.\""
            ),
            task=QuestTask(
                type="item",
                label="Bring 20 raw shrimp to Maren",
                item="raw_shrimp",
                quantity=20,
                consumed=True,
            ),
        ),
    ),
    completion_text=(
        "Maren takes the shrimp, checks them one by one, and gives a short nod. "
        "\"You'll do,\" she says, and slides a small tab-book across the bar with your name scratched in the cover. "
        "Credit at the Dustroad Inn — a small thing, but in this settlement, it means you're trusted."
    ),
    reward_xp=(("foraging", 100), ("angling", 100)),
    reward_gold=50,
    reward_items=(),
    quest_points=1,
)

marsh_harvest = Quest(
    id="marsh_harvest",
    name="The Marsh Harvest",
    tier="novice",
    description="Old healer Birrit needs herbs from the marsh before the cold sets in.",
    emoji="🌿",
    prereqs=(),
    stages=(
        QuestStage(
            story=(
                "Birrit doesn't look up from her mortar when you come in — she's grinding something pale and sharp-smelling. "
                "\"Autumn's short this year,\" she says. \"I've got a third of what I need and my knees won't take another trip to the marsh.\" "
                "She finally looks at you. \"Fifteen bundles of herbs. Fresh, not dried. You'll know the ones.\""
            ),
            task=QuestTask(
                type="item",
                label="Bring 15 herbs to Birrit",
                item="herbs",
                quantity=15,
                consumed=True,
            ),
        ),
        QuestStage(
            story=(
                "Birrit works through the bundle quickly, separating stems by some logic only she understands. "
                "\"Decent harvest,\" she mutters. \"Better than last year, anyway.\" "
                "She pulls a small wrapped parcel from the shelf and sets it on the table beside you without fanfare."
            ),
            task=QuestTask(
                type="item",
                label="Speak with Birrit",
                item="herbs",
                quantity=0,
                consumed=False,
            ),
        ),
    ),
    completion_text=(
        "Birrit ties off the last bundle and presses a few coins into your hand without ceremony. "
        "\"Settlement'll be healthier for it this winter,\" she says, and that, from Birrit, is as close to gratitude as you'll get. "
        "You leave the healer's cottage with a little more standing in the community and the smell of crushed herbs on your hands."
    ),
    reward_xp=(("foraging", 150),),
    reward_gold=75,
    reward_items=(),
    quest_points=1,
)

ironwork_favour = Quest(
    id="ironwork_favour",
    name="Ironwork Favour",
    tier="novice",
    description="Blacksmith Ord needs bronze bars to fill a standing order he's falling behind on.",
    emoji="🔩",
    prereqs=(),
    stages=(
        QuestStage(
            story=(
                "The forge is running hot and Ord is not happy about it. "
                "\"I've got orders backed up to the solstice and not enough material,\" he says, not stopping his work to look at you. "
                "\"Five bronze bars. Decent quality. Bring them and I'll see you get something for the trouble.\""
            ),
            task=QuestTask(
                type="item",
                label="Bring 5 bronze bars to Ord",
                item="bronze_bar",
                quantity=5,
                consumed=True,
            ),
        ),
        QuestStage(
            story=(
                "Ord takes the bars, tests the weight of one in his palm, and grunts approvingly. "
                "\"These'll do.\" He sets them on the bench and wipes his hands on his apron. "
                "\"You know your way around a smelter, at least. That's worth something.\""
            ),
            task=QuestTask(
                type="item",
                label="Speak with Ord",
                item="bronze_bar",
                quantity=0,
                consumed=False,
            ),
        ),
    ),
    completion_text=(
        "Ord passes you a small purse and a nod, which from him is practically a celebration. "
        "\"Come back when you've got more metal to move,\" he says, already back at the anvil. "
        "You've made a friend in the forge district — and that's rarely a bad thing."
    ),
    reward_xp=(("smithing", 150),),
    reward_gold=100,
    reward_items=(),
    quest_points=1,
)

fishers_promise = Quest(
    id="fishers_promise",
    name="A Fisher's Promise",
    tier="novice",
    description="Young fisher Kael made a promise to a hungry family and doesn't have enough to keep it.",
    emoji="🎣",
    prereqs=(),
    stages=(
        QuestStage(
            story=(
                "You find Kael at the docks, staring at an empty net with the specific expression of someone who made a promise they regret. "
                "\"I told the Vann family I'd bring trout — their youngest has been sick and they need something decent to eat.\" "
                "He looks up, embarrassed. \"I can't get a catch today. Twenty trout. If you can get them, I'll make it up to you, I swear.\""
            ),
            task=QuestTask(
                type="item",
                label="Bring 20 raw trout to Kael",
                item="raw_trout",
                quantity=20,
                consumed=True,
            ),
        ),
        QuestStage(
            story=(
                "Kael takes the trout and immediately starts sorting them into a crate. "
                "\"These are good,\" he says, visibly relieved. \"Better than I'd have caught on a good day.\" "
                "He ties off the crate and hefts it onto his shoulder. \"I'll get these to the Vanns before dark. Thank you — seriously.\""
            ),
            task=QuestTask(
                type="item",
                label="Speak with Kael",
                item="raw_trout",
                quantity=0,
                consumed=False,
            ),
        ),
    ),
    completion_text=(
        "Kael jogs off toward the settlement with the crate on his back, and you watch him go. "
        "He's young and reckless and makes promises he can't always keep — but he means well, and meaning well counts for something here. "
        "He leaves you a share of the coin he'd been holding in reserve, and you don't argue."
    ),
    reward_xp=(("angling", 150),),
    reward_gold=80,
    reward_items=(),
    quest_points=1,
)

thin_leather = Quest(
    id="thin_leather",
    name="Thin Leather, Thick Skin",
    tier="novice",
    description="Trapper Vesna wants to see if you're tough enough for the wilds before she teaches you anything.",
    emoji="🪤",
    prereqs=(),
    stages=(
        QuestStage(
            story=(
                "Vesna doesn't hand out lessons to anyone who asks. "
                "\"The marsh will eat you alive if you don't know what you're doing,\" she says, sharpening a skinning knife with unhurried strokes. "
                "\"Prove you can run snares out there first. Three sets, minimum. Come back when you've done it.\""
            ),
            task=QuestTask(
                type="activity",
                label="Complete marsh snares 3 times",
                activity="marsh_snares",
                count=3,
            ),
        ),
        QuestStage(
            story=(
                "Vesna listens to your account of the marsh without interrupting, which you take as a good sign. "
                "\"You're still breathing, so that's something,\" she says. \"But the wilds take more than just showing up.\" "
                "\"I need hide — five pieces, well-cured. If you can bring that, I'll know you've been paying attention.\""
            ),
            task=QuestTask(
                type="item",
                label="Bring 5 hide to Vesna",
                item="hide",
                quantity=5,
                consumed=True,
            ),
        ),
        QuestStage(
            story=(
                "Vesna takes the hide, checks the curing with a practiced thumb, and finally gives you a look that might be respect. "
                "\"Not bad,\" she says. \"I've seen trained hunters bring worse.\" "
                "She reaches under the workbench and pulls out a folded piece of parchment — a trapping map she drew herself."
            ),
            task=QuestTask(
                type="item",
                label="Speak with Vesna",
                item="hide",
                quantity=0,
                consumed=False,
            ),
        ),
    ),
    completion_text=(
        "Vesna rolls the map and tucks it into your pack without ceremony. "
        "\"Those marks are where the best runs are,\" she says. \"Don't share it.\" "
        "You've earned the respect of one of the settlement's toughest trappers — and a map worth more than coin."
    ),
    reward_xp=(("trapping", 200),),
    reward_gold=100,
    reward_items=(),
    quest_points=1,
)

cantrips_kindling = Quest(
    id="cantrips_kindling",
    name="Cantrips and Kindling",
    tier="novice",
    description="Apprentice mage Fen wants to see if you have any aptitude for spellcraft before he wastes runes on you.",
    emoji="✨",
    prereqs=(),
    stages=(
        QuestStage(
            story=(
                "Fen is barely old enough to shave, but he talks about magic with a conviction that makes it hard to dismiss him. "
                "\"Anyone can swing a sword,\" he says. \"But the veil responds to intention. It's not for everyone.\" "
                "\"Go study cantrips — three sessions, at least. Come back and I'll know if the veil noticed you.\""
            ),
            task=QuestTask(
                type="activity",
                label="Complete cantrip study 3 times",
                activity="cantrip_study",
                count=3,
            ),
        ),
        QuestStage(
            story=(
                "Fen watches you demonstrate the cantrip with wide eyes he's trying to keep narrowed. "
                "\"You actually did it,\" he says, then catches himself. \"I mean — good. That's what I expected.\" "
                "He digs through his satchel and produces a cloth bag of fire runes, pressed into your hands before he can second-guess it."
            ),
            task=QuestTask(
                type="item",
                label="Speak with Fen",
                item="air_rune",
                quantity=0,
                consumed=False,
            ),
        ),
    ),
    completion_text=(
        "\"Those runes are from my own stock,\" Fen says, with the gravity of someone giving away something important. "
        "\"Use them well. The veil isn't something you dabble in.\" "
        "You leave with the runes and a sense that Fen is going to be either very useful or very troublesome — possibly both."
    ),
    reward_xp=(("spellcraft", 150),),
    reward_gold=50,
    reward_items=(("fire_rune", 10),),
    quest_points=1,
)

market_day = Quest(
    id="market_day",
    name="Market Day",
    tier="novice",
    description="Merchant Dasha explains why the market matters and wants to see you have the coin to participate.",
    emoji="🪙",
    prereqs=(),
    stages=(
        QuestStage(
            story=(
                "Dasha runs her stall with the efficiency of someone who has been cheated before and learned from it. "
                "\"You want to trade in this settlement, you need to understand what trade actually means,\" she says, lining up her wares with practiced hands. "
                "\"It's not just buying and selling — it's trust, it's reputation. Show me you have at least a hundred gold to your name and I'll explain the rest.\""
            ),
            task=QuestTask(
                type="gold",
                label="Have at least 100 gold",
                gold=100,
            ),
        ),
        QuestStage(
            story=(
                "Dasha nods when she sees you have the coin, satisfied. "
                "\"Good. Now listen.\" She leans on the stall. \"Every merchant in this settlement survives on credit and reputation. You damage one, you damage the other.\" "
                "\"I'm going to tell the others you're reliable. That opens doors. Don't make me regret it.\""
            ),
            task=QuestTask(
                type="gold",
                label="Speak with Dasha",
                gold=0,
            ),
        ),
    ),
    completion_text=(
        "Dasha hands you a purse that's noticeably heavier than what she said she'd give, without explaining the difference. "
        "\"Consider it a market investment,\" she says, and waves you off before you can thank her. "
        "You're now known in the trade district — and Dasha's recommendation carries real weight."
    ),
    reward_xp=(("commerce", 150),),
    reward_gold=200,
    reward_items=(),
    quest_points=1,
)

root_cellar = Quest(
    id="root_cellar",
    name="The Root Cellar",
    tier="novice",
    description="The settlement healer needs potions brewed before winter sets in and the sick start coming.",
    emoji="⚗️",
    prereqs=(),
    stages=(
        QuestStage(
            story=(
                "Birrit's root cellar is well-stocked with dried things, but the healing potion shelf is worryingly bare. "
                "\"Winter fever comes every year without fail,\" she says, sorting through dried roots with quick, practiced fingers. "
                "\"I need batches brewed while the herbs are still good. Two batches — that should keep us through the first cold snap.\""
            ),
            task=QuestTask(
                type="activity",
                label="Complete brew potions 2 times",
                activity="brew_potions",
                count=2,
            ),
        ),
        QuestStage(
            story=(
                "Birrit checks your work with the thoroughness of someone who has seen bad batches cause more harm than good. "
                "\"These are fine,\" she says, and you can tell from her tone that \"fine\" is high praise from her. "
                "She sets two sealed vials on the table and slides them toward you. \"For your trouble. And for whatever trouble's coming.\""
            ),
            task=QuestTask(
                type="item",
                label="Speak with Birrit",
                item="healing_potion",
                quantity=0,
                consumed=False,
            ),
        ),
    ),
    completion_text=(
        "Birrit stores the rest of the potions in the cellar with quiet efficiency, humming something low and old under her breath. "
        "\"Come back when you've got more herbs,\" she says. \"There's always more to brew.\" "
        "You leave with two healing potions and the quiet satisfaction of having done something that will actually matter this winter."
    ),
    reward_xp=(("alchemy", 150),),
    reward_gold=75,
    reward_items=(("healing_potion", 2),),
    quest_points=1,
)


# ---------------------------------------------------------------------------
# INTERMEDIATE QUESTS
# ---------------------------------------------------------------------------

blood_and_iron = Quest(
    id="blood_and_iron",
    name="Blood and Iron",
    tier="intermediate",
    description="Guard Captain Rael has no use for fighters who haven't been tested. Prove yourself.",
    emoji="⚔️",
    prereqs=("first_light",),
    stages=(
        QuestStage(
            story=(
                "Guard Captain Rael has the kind of face that has stopped smiling and doesn't miss it. "
                "\"Half the people who come to me calling themselves fighters can't hold a blade for ten minutes,\" he says. "
                "\"Before I waste my time on you, show me you have at least the basics — level twenty with a sword, or don't come back.\""
            ),
            task=QuestTask(
                type="skill",
                label="Reach level 20 Swordplay",
                skill="swordplay",
                level=20,
            ),
        ),
        QuestStage(
            story=(
                "Rael watches your form with arms crossed and says nothing for a long moment. "
                "\"You can hold the blade,\" he finally says. \"But holding it in a practice yard doesn't mean much.\" "
                "\"The goblin camp to the north has been raiding the trade road. Five successful skirmishes there — come back when you've got blood on your boots.\""
            ),
            task=QuestTask(
                type="activity",
                label="Skirmish the goblin camp 5 times",
                activity="goblin_camp",
                count=5,
            ),
        ),
        QuestStage(
            story=(
                "Rael listens to your account of the goblin camp with the focused attention of a man tallying casualties. "
                "\"You didn't die and you didn't run,\" he says. \"That's more than most.\" "
                "He lifts an iron sword from the rack on the wall and holds it out. \"It's not fancy. But it's reliable. Like I need my people to be.\""
            ),
            task=QuestTask(
                type="item",
                label="Speak with Rael",
                item="iron_sword",
                quantity=0,
                consumed=False,
            ),
        ),
    ),
    completion_text=(
        "Rael grips your arm briefly — soldier's greeting — and nods. "
        "\"You're not on the guard roster yet, but you're someone I'd want at my flank,\" he says, which from Rael is practically poetry. "
        "You leave the barracks with an iron sword and a reputation that will open doors in the fighting halls."
    ),
    reward_xp=(("swordplay", 300), ("guard", 200)),
    reward_gold=200,
    reward_items=(("iron_sword", 1),),
    quest_points=2,
)

into_the_veil = Quest(
    id="into_the_veil",
    name="Into the Veil",
    tier="intermediate",
    description="Scholar Vessia has found rune anomalies in the old texts — she needs someone who can follow where they lead.",
    emoji="🔮",
    prereqs=("cantrips_kindling",),
    stages=(
        QuestStage(
            story=(
                "Scholar Vessia has the cluttered focus of someone who hasn't slept enough for weeks. "
                "\"The rune patterns in the archive don't match the field observations — something is drifting,\" she says, spreading charts across the table. "
                "\"I need someone with real lore knowledge to help me read what I'm looking at. Level fifteen should be enough to start.\""
            ),
            task=QuestTask(
                type="skill",
                label="Reach level 15 Lore",
                skill="lore",
                level=15,
            ),
        ),
        QuestStage(
            story=(
                "Vessia walks you through the anomaly charts and you begin to understand why she's troubled — the drift is systematic, not random. "
                "\"The veil is thin in certain places and those places are spreading,\" she says. \"I need a spellcraft baseline from someone who can actually feel the resonance.\" "
                "\"Get to level ten in spellcraft — practical experience, not just book learning — then come back.\""
            ),
            task=QuestTask(
                type="skill",
                label="Reach level 10 Spellcraft",
                skill="spellcraft",
                level=10,
            ),
        ),
        QuestStage(
            story=(
                "Vessia has prepared the resonance apparatus but it needs rune fuel to run. "
                "\"Air runes — twenty of them — to power the measurement array,\" she says, already positioning the frame. "
                "\"This reading could tell us exactly how far the drift has gone. I've been waiting three months to run this test.\""
            ),
            task=QuestTask(
                type="item",
                label="Provide 20 air runes",
                item="air_rune",
                quantity=20,
                consumed=True,
            ),
        ),
        QuestStage(
            story=(
                "The apparatus flares bright and the readings come fast — Vessia copies them with the speed of someone afraid the moment will pass. "
                "\"It's worse than I thought,\" she says quietly. \"But now we know.\" "
                "She starts packing the charts, then looks at you. \"You've been useful. More useful than I expected.\""
            ),
            task=QuestTask(
                type="item",
                label="Speak with Vessia",
                item="air_rune",
                quantity=0,
                consumed=False,
            ),
        ),
    ),
    completion_text=(
        "Vessia hands you a bundle of fire runes from the apparatus reserve, along with XP earned from the deep study you did together. "
        "\"This isn't over,\" she says, stacking the charts carefully. \"The drift has a source. I intend to find it.\" "
        "You leave the archive knowing more about the veil than most people in the settlement — and uneasy with what that knowledge implies."
    ),
    reward_xp=(("lore", 400), ("spellcraft", 400)),
    reward_gold=250,
    reward_items=(("fire_rune", 20),),
    quest_points=2,
)

wandering_route = Quest(
    id="wandering_route",
    name="The Wandering Route",
    tier="intermediate",
    description="Dustroad agent Sable needs someone sharp enough to scout a new trade route through rough country.",
    emoji="🗺️",
    prereqs=("thin_leather",),
    stages=(
        QuestStage(
            story=(
                "Sable moves like someone who's used to watching exits, and she's watching you now. "
                "\"The old highland route is gone — bandit activity made it untenable,\" she says. \"I need a new one scouted, but I'm not sending someone who doesn't know commerce.\" "
                "\"Understand markets, understand risk. Get to level fifteen in commerce before we talk routes.\""
            ),
            task=QuestTask(
                type="skill",
                label="Reach level 15 Commerce",
                skill="commerce",
                level=15,
            ),
        ),
        QuestStage(
            story=(
                "Sable spreads a rough map on the table between you. "
                "\"The highland passes are passable but you need to know the land first,\" she says. \"Not theory — actual time out there, running actual hunts in that terrain.\" "
                "\"Three highland runs. I want to know what you observed, what you found, and whether you stayed sharp the whole time.\""
            ),
            task=QuestTask(
                type="activity",
                label="Run the highland hunt 3 times",
                activity="highland_hunt",
                count=3,
            ),
        ),
        QuestStage(
            story=(
                "Sable listens to your terrain report and marks three points on the map without commenting on them. "
                "\"That's the route,\" she says finally. \"Longer than the old one, but safer. This is worth real coin to the network.\" "
                "She slides a purse across the table, then pauses. \"Don't mention my name to anyone. That's part of how this works.\""
            ),
            task=QuestTask(
                type="item",
                label="Speak with Sable",
                item="logs",
                quantity=0,
                consumed=False,
            ),
        ),
    ),
    completion_text=(
        "Sable pockets the map and you understand without being told that your copy doesn't exist anymore. "
        "\"You'll hear from me,\" she says, and that's the whole goodbye. "
        "You've earned a place in the Dustroad's quiet network — and in this settlement, that's a kind of power all its own."
    ),
    reward_xp=(("commerce", 400), ("trapping", 200)),
    reward_gold=300,
    reward_items=(),
    quest_points=2,
)

alchemists_burden = Quest(
    id="alchemists_burden",
    name="The Alchemist's Burden",
    tier="intermediate",
    description="Apothecary Vorn is drowning in unfilled orders and needs a skilled hand in his workshop.",
    emoji="🧪",
    prereqs=("root_cellar",),
    stages=(
        QuestStage(
            story=(
                "Vorn's workshop smells like sixteen different things, none of them pleasant. "
                "\"I took on too many contracts,\" he says, not making it sound like an apology. \"The garrison, the healers, two merchant houses — they all want potions at once.\" "
                "\"I need an alchemist, not an errand runner. Level twenty alchemy before you touch my equipment.\""
            ),
            task=QuestTask(
                type="skill",
                label="Reach level 20 Alchemy",
                skill="alchemy",
                level=20,
            ),
        ),
        QuestStage(
            story=(
                "Vorn gives you a curt nod when you demonstrate your skill level and points to the second workbench. "
                "\"Healing potions, five batches,\" he says. \"Standard formula, consistent quality. No shortcuts.\" "
                "He goes back to his own bench without another word, the highest compliment he knows how to pay."
            ),
            task=QuestTask(
                type="activity",
                label="Complete brew potions 5 times",
                activity="brew_potions",
                count=5,
            ),
        ),
        QuestStage(
            story=(
                "Vorn inspects the finished batches one by one, holding each vial to the light. "
                "\"Consistent,\" he says. \"Better than consistent, actually.\" "
                "He pauses, then adds — with what seems like physical effort — \"Good work.\""
            ),
            task=QuestTask(
                type="item",
                label="Speak with Vorn",
                item="healing_potion",
                quantity=0,
                consumed=False,
            ),
        ),
    ),
    completion_text=(
        "Vorn hands you a share of the contract payment and three healing potions from the batch, sealed with his mark. "
        "\"Those are for your own use,\" he says. \"Skilled people get hurt. Better you stay alive.\" "
        "You've earned a standing invitation to Vorn's workshop — and that's worth more than the coin."
    ),
    reward_xp=(("alchemy", 500),),
    reward_gold=250,
    reward_items=(("healing_potion", 3),),
    quest_points=2,
)

siege_watchtower = Quest(
    id="siege_watchtower",
    name="Siege of the Watchtower",
    tier="intermediate",
    description="The northern watchtower is under constant pressure. Guard Commander Rael needs it held.",
    emoji="🗼",
    prereqs=("blood_and_iron",),
    stages=(
        QuestStage(
            story=(
                "Rael pins the deployment map to the wall and doesn't waste time with preamble. "
                "\"The northern tower is the settlement's first warning against anything coming over the ridge,\" he says. "
                "\"To hold it, you need guard experience — real defensive training. Get to level fifteen before I put you on the northern posting.\""
            ),
            task=QuestTask(
                type="skill",
                label="Reach level 15 Guard",
                skill="guard",
                level=15,
            ),
        ),
        QuestStage(
            story=(
                "\"Guard work alone won't hold that tower if someone pushes hard,\" Rael says. "
                "\"The northern position gets flanked — you need swordplay to cover gaps when the shield line breaks.\" "
                "\"Level fifteen in swordplay as well. I don't send half-trained soldiers to positions that matter.\""
            ),
            task=QuestTask(
                type="skill",
                label="Reach level 15 Swordplay",
                skill="swordplay",
                level=15,
            ),
        ),
        QuestStage(
            story=(
                "Rael runs you through the watchtower defense scenarios in the training yard — angles of approach, fallback positions, choke points. "
                "\"This isn't about heroics,\" he says. \"It's about holding ground.\" "
                "\"Five guard drills. I want you knowing the defensive patterns in your sleep before you set foot in that tower.\""
            ),
            task=QuestTask(
                type="activity",
                label="Complete guard drills 5 times",
                activity="guard_drills",
                count=5,
            ),
        ),
        QuestStage(
            story=(
                "You hold the northern tower through three separate raids and return to find Rael waiting with the kind of expression that means he's relieved but won't say so. "
                "\"Tower stands,\" he says. \"So do you.\" "
                "He pushes a sword and a commendation across the table. \"Tell no one about the third raid. Not yet.\""
            ),
            task=QuestTask(
                type="item",
                label="Speak with Rael",
                item="iron_sword",
                quantity=0,
                consumed=False,
            ),
        ),
    ),
    completion_text=(
        "Rael clasps your shoulder — the second time he's done it, and you notice — and says, \"The tower held because you held.\" "
        "He leaves it at that, but you're now on the guard's short list of people who can be counted on for hard assignments. "
        "You take the iron sword and the guard XP and don't mention the third raid to anyone."
    ),
    reward_xp=(("guard", 400), ("swordplay", 300)),
    reward_gold=300,
    reward_items=(("iron_sword", 1),),
    quest_points=2,
)

forge_apprentice = Quest(
    id="forge_apprentice",
    name="Forge Master's Apprentice",
    tier="intermediate",
    description="Forge master Harn is testing the next generation — and testing them hard.",
    emoji="🔨",
    prereqs=("ironwork_favour",),
    stages=(
        QuestStage(
            story=(
                "Harn is not interested in you unless you can demonstrate you've put in the hours. "
                "\"Every year I get people who want to learn smithing but won't do the work to earn the teaching,\" he says, voice like gravel. "
                "\"Twenty-five in smithing. That tells me you're not wasting my time.\""
            ),
            task=QuestTask(
                type="skill",
                label="Reach level 25 Smithing",
                skill="smithing",
                level=25,
            ),
        ),
        QuestStage(
            story=(
                "Harn points to the iron ore pile with one thumb. "
                "\"Iron work is where real smiths separate from hobbyists,\" he says. \"It's less forgiving than bronze. The timing is tighter.\" "
                "\"Five iron smelt runs. I want to see your consistency before I show you the advanced techniques.\""
            ),
            task=QuestTask(
                type="activity",
                label="Smelt iron 5 times",
                activity="smelt_iron",
                count=5,
            ),
        ),
        QuestStage(
            story=(
                "Harn watches your final smelt without commenting, then reaches for the bar before it's fully cooled and tests its edge with a practiced thumb. "
                "\"Even,\" he says. \"You've got the patience for it.\" "
                "He opens a locked cabinet and pulls out a teaching text — handwritten, decades old — and sets it on the anvil beside a bundle of iron bars."
            ),
            task=QuestTask(
                type="item",
                label="Speak with Harn",
                item="iron_bar",
                quantity=0,
                consumed=False,
            ),
        ),
    ),
    completion_text=(
        "\"The bars are yours to work with,\" Harn says. \"The book stays here, but you can read it whenever you're in the forge.\" "
        "He goes back to his work and you understand that the conversation is over and the apprenticeship has begun. "
        "You've earned a master smith's respect — and ten iron bars to put that new skill to use."
    ),
    reward_xp=(("smithing", 500),),
    reward_gold=200,
    reward_items=(("iron_bar", 10),),
    quest_points=2,
)

bone_collector = Quest(
    id="bone_collector",
    name="The Bone Collector",
    tier="intermediate",
    description="Devotion scholar Pryce is researching old rites and needs materials that only come from combat.",
    emoji="🦴",
    prereqs=("blood_and_iron",),
    stages=(
        QuestStage(
            story=(
                "Pryce has the quiet intensity of someone who has thought about death more than most people consider healthy. "
                "\"The old rites required specific materials,\" he says. \"Not for dark purposes — for understanding.\" "
                "\"I need bones from combat — not hunted animals, but things that fight back. Level twenty-five swordplay first, so I know you can get what I need.\""
            ),
            task=QuestTask(
                type="skill",
                label="Reach level 25 Swordplay",
                skill="swordplay",
                level=25,
            ),
        ),
        QuestStage(
            story=(
                "Pryce has a notebook open to a diagram you don't entirely want to look at too long. "
                "\"Twenty common bones first — I need to establish the baseline resonance,\" he says. "
                "\"The rite doesn't work without proper material. And before you ask — no, I won't explain what the rite does until I see whether it works.\""
            ),
            task=QuestTask(
                type="item",
                label="Bring 20 bones to Pryce",
                item="bones",
                quantity=20,
                consumed=True,
            ),
        ),
        QuestStage(
            story=(
                "Pryce works through the bones quickly, sorting them by some classification he hasn't explained. "
                "\"The common ones establish the frame,\" he says. \"But the rite requires something stronger at its core.\" "
                "\"Five large bones — from something that was difficult to kill. Those carry different resonance. I know that sounds strange. It isn't.\""
            ),
            task=QuestTask(
                type="item",
                label="Bring 5 big bones to Pryce",
                item="big_bones",
                quantity=5,
                consumed=True,
            ),
        ),
    ),
    completion_text=(
        "The rite produces a low hum that you feel in your back teeth, and then it's over. "
        "Pryce writes for several minutes before looking up. \"It worked,\" he says quietly. \"I wasn't certain it would.\" "
        "He pays you well and mentions — almost as an aside — that the rite was a preservation ritual for the settlement's archive. You choose to believe him."
    ),
    reward_xp=(("marksmanship", 500), ("devotion", 300)),
    reward_gold=300,
    reward_items=(),
    quest_points=2,
)


# ---------------------------------------------------------------------------
# ADVANCED QUESTS
# ---------------------------------------------------------------------------

iron_covenant = Quest(
    id="iron_covenant",
    name="The Iron Covenant",
    tier="advanced",
    description="The Thornwall's inner circle has a final test for those who want to stand with them.",
    emoji="🛡️",
    prereqs=("siege_watchtower", "blood_and_iron"),
    stages=(
        QuestStage(
            story=(
                "The Thornwall's inner circle meets in a room with no windows and you understand without being told that what happens here stays here. "
                "\"The Covenant isn't a rank or a ceremony,\" says the eldest of them — you don't get a name. \"It's a standard.\" "
                "\"Level forty in swordplay. That's the floor. Everything else is built on top of that.\""
            ),
            task=QuestTask(
                type="skill",
                label="Reach level 40 Swordplay",
                skill="swordplay",
                level=40,
            ),
        ),
        QuestStage(
            story=(
                "\"You can fight,\" the elder says. \"Now show me you can hold ground.\" "
                "\"Guard level thirty. The Covenant protects the settlement — that means defense is as important as offense.\" "
                "\"A fighter who can't hold a line is just an expensive problem.\""
            ),
            task=QuestTask(
                type="skill",
                label="Reach level 30 Guard",
                skill="guard",
                level=30,
            ),
        ),
        QuestStage(
            story=(
                "The wolf packs north of the ridge have been coordinating — someone is pushing them toward the settlement and the Thornwall suspects it isn't natural. "
                "\"Clear them out,\" Rael says quietly after the meeting. \"Five engagements. We need to know what's behind it.\" "
                "\"And we need to know you can handle what you find.\""
            ),
            task=QuestTask(
                type="activity",
                label="Engage the wolf pack 5 times",
                activity="wolf_pack",
                count=5,
            ),
        ),
        QuestStage(
            story=(
                "The wolves were being driven — you found evidence of that on the fourth engagement, tracks that weren't wolf tracks. "
                "Rael listens to your report without flinching. \"As expected,\" he says. \"The ruins are the source.\" "
                "\"Three holdouts in the ruins. Clear them. Then come back and we'll talk about what this means.\""
            ),
            task=QuestTask(
                type="activity",
                label="Hold the ruins 3 times",
                activity="ruins_holdout",
                count=3,
            ),
        ),
    ),
    completion_text=(
        "The elder sets the Covenant mark on the table between you — a simple iron ring, old and worn — and you pick it up without being told. "
        "\"You belong to the wall now,\" he says. \"The wall doesn't fall.\" "
        "You've joined the Thornwall's inner circle, and you understand for the first time how much was riding on the ruins holdout."
    ),
    reward_xp=(("swordplay", 1000), ("guard", 1000)),
    reward_gold=500,
    reward_items=(),
    quest_points=3,
)

secrets_ashveil = Quest(
    id="secrets_ashveil",
    name="Secrets of the Ashveil",
    tier="advanced",
    description="The scholars are hiding something in the Ashveil archive, and Vessia has finally decided to tell you what.",
    emoji="📜",
    prereqs=("into_the_veil", "alchemists_burden"),
    stages=(
        QuestStage(
            story=(
                "Vessia locks the archive door before she speaks. "
                "\"What I'm about to show you doesn't leave this room,\" she says. \"The senior scholars have been suppressing these records for forty years.\" "
                "\"You need to understand lore at a deep level before the texts will make sense to you. Level thirty-five.\""
            ),
            task=QuestTask(
                type="skill",
                label="Reach level 35 Lore",
                skill="lore",
                level=35,
            ),
        ),
        QuestStage(
            story=(
                "The suppressed records describe a veil event three generations back — a partial collapse that the scholars repaired and then buried. "
                "\"The repair is degrading,\" Vessia says. \"Slowly, but measurably.\" "
                "\"You need spellcraft thirty to understand the resonance patterns. Without it you can't help me with what comes next.\""
            ),
            task=QuestTask(
                type="skill",
                label="Reach level 30 Spellcraft",
                skill="spellcraft",
                level=30,
            ),
        ),
        QuestStage(
            story=(
                "\"The original repair used an alchemical stabilizer — a formula the scholars developed specifically for veil work,\" Vessia says. "
                "\"It's not standard alchemy. Level twenty-five at minimum to understand the compound structure.\" "
                "\"Vorn knows part of it, though he doesn't know what it's for. That's one of the things they suppressed.\""
            ),
            task=QuestTask(
                type="skill",
                label="Reach level 25 Alchemy",
                skill="alchemy",
                level=25,
            ),
        ),
        QuestStage(
            story=(
                "The three of you — you, Vessia, and Vorn (who is angrier about the suppression than he's letting on) — have assembled what you need to study the veil break site. "
                "\"The veil research site is in the eastern reaches,\" Vessia says. \"Three survey runs. I need current readings, not archive data.\" "
                "\"And be careful. The degradation isn't stable.\""
            ),
            task=QuestTask(
                type="activity",
                label="Complete veil research 3 times",
                activity="veil_research",
                count=3,
            ),
        ),
    ),
    completion_text=(
        "The readings confirm what Vessia feared: the original repair is thirty years from full collapse, give or take. "
        "\"We have time,\" she says. \"Not unlimited time, but time.\" "
        "She begins writing a full report that she intends to present to the senior scholars whether they want to hear it or not, and you're listed as a primary researcher."
    ),
    reward_xp=(("lore", 1000), ("spellcraft", 1000), ("alchemy", 1000)),
    reward_gold=500,
    reward_items=(),
    quest_points=3,
)

roads_without_end = Quest(
    id="roads_without_end",
    name="Roads Without End",
    tier="advanced",
    description="The Dustroad's most dangerous run — Sable needs someone who can survive anything the road throws at them.",
    emoji="🛤️",
    prereqs=("wandering_route",),
    stages=(
        QuestStage(
            story=(
                "Sable is not in the settlement when you go looking. You find a note instead, in a hollow behind the third market stall. "
                "\"The long road. Commerce thirty-five — you need to understand value under pressure, not just in a market.\" "
                "\"Meet me at the northern waypost when you're ready. Don't be followed.\""
            ),
            task=QuestTask(
                type="skill",
                label="Reach level 35 Commerce",
                skill="commerce",
                level=35,
            ),
        ),
        QuestStage(
            story=(
                "Sable is at the waypost and she looks tired, which you've never seen before. "
                "\"The long road runs through country that hasn't been safe in a decade,\" she says. \"You need foraging at thirty — you'll be moving through wilderness for days at a time.\" "
                "\"Survival skills aren't optional on this run. They're the difference.\""
            ),
            task=QuestTask(
                type="skill",
                label="Reach level 30 Foraging",
                skill="foraging",
                level=30,
            ),
        ),
        QuestStage(
            story=(
                "\"Trapping too,\" Sable says. \"The road crosses the deep marsh. If you get separated from the group, you'll need to feed yourself.\" "
                "\"Level twenty-five. You don't argue about survival requirements on the Dustroad's long run — you just meet them.\" "
                "She says this in a tone that suggests someone once argued about it and it didn't go well."
            ),
            task=QuestTask(
                type="skill",
                label="Reach level 25 Trapping",
                skill="trapping",
                level=25,
            ),
        ),
        QuestStage(
            story=(
                "The long road takes three weeks and you encounter things you weren't fully prepared for even with the preparation. "
                "Sable runs the highland hunt sections hard — five legs of the route — and says almost nothing the entire time except when it matters. "
                "\"Pay attention here,\" she'll say, or \"Move faster through this section.\" She's right every time."
            ),
            task=QuestTask(
                type="activity",
                label="Run the highland hunt 5 times",
                activity="highland_hunt",
                count=5,
            ),
        ),
    ),
    completion_text=(
        "You reach the end waypost and Sable counts the cargo intact, then counts it again. \"Good,\" she says. "
        "\"I won't tell you how many people have made it this far on the long road. I will tell you it's a short list.\" "
        "She gives you the full run payment without negotiation — more than you expected — and schedules the next run before you've caught your breath."
    ),
    reward_xp=(("commerce", 1000), ("foraging", 1000), ("trapping", 1000)),
    reward_gold=500,
    reward_items=(),
    quest_points=3,
)

warchief = Quest(
    id="warchief",
    name="The Warchief's Head",
    tier="advanced",
    description="The orc warchief beyond the ruins is coordinating attacks on the settlement. He needs to be stopped.",
    emoji="💀",
    prereqs=("iron_covenant", "bone_collector"),
    stages=(
        QuestStage(
            story=(
                "The intelligence came from the ruins holdout — not just wolves being driven, but a command structure behind them. "
                "Rael spreads the report on the table. \"There's a warchief,\" he says. \"Operating from a position beyond the ruins perimeter.\" "
                "\"You need to be at peak swordplay for this. Level fifty. I won't send anyone in there at less than that.\""
            ),
            task=QuestTask(
                type="skill",
                label="Reach level 50 Swordplay",
                skill="swordplay",
                level=50,
            ),
        ),
        QuestStage(
            story=(
                "\"The warchief has ranged support,\" says a voice from the corner — it's Pryce, which surprises you. \"I've been studying the engagement patterns.\" "
                "\"You need to be able to answer at range as well as close quarters.\" "
                "\"Marksmanship forty,\" Rael says. \"Pryce's analysis is correct — a blade alone won't be enough.\""
            ),
            task=QuestTask(
                type="skill",
                label="Reach level 40 Marksmanship",
                skill="marksmanship",
                level=40,
            ),
        ),
        QuestStage(
            story=(
                "Before you go for the warchief, the fiend activity needs to be cleared — they're being used as a distraction and a shield. "
                "\"Five engagements with the lesser fiends to disrupt their screen,\" Rael says. "
                "\"The warchief is smart. We disrupt the outer layers first, then we move on the center.\""
            ),
            task=QuestTask(
                type="activity",
                label="Engage the lesser fiends 5 times",
                activity="lesser_fiends",
                count=5,
            ),
        ),
        QuestStage(
            story=(
                "The fiend screen is down. The warchief knows you're coming now — which is what you wanted. "
                "\"Veil stalkers next,\" says Rael. \"Three engagements. The warchief's forward scouts operate through the veil boundary.\" "
                "\"You clear them, you have a clear line. Don't hesitate when you get it.\""
            ),
            task=QuestTask(
                type="activity",
                label="Engage the veil stalkers 3 times",
                activity="veil_stalker",
                count=3,
            ),
        ),
    ),
    completion_text=(
        "You come back from the ruins with the warchief's banner and you don't tell anyone exactly what it took to get it. "
        "Rael takes the banner, looks at it for a long moment, then folds it. \"It's done,\" he says. "
        "The settlement is safer tonight, and the Thornwall marks the engagement in their records as a turning point."
    ),
    reward_xp=(("swordplay", 1500), ("marksmanship", 1500)),
    reward_gold=800,
    reward_items=(),
    quest_points=3,
)

void_runes = Quest(
    id="void_runes",
    name="The Void Between Runes",
    tier="advanced",
    description="Something is destabilizing the veil itself — Vessia has found the source and it's worse than she thought.",
    emoji="🌀",
    prereqs=("secrets_ashveil",),
    stages=(
        QuestStage(
            story=(
                "Vessia sends for you at dawn, which means it's serious. "
                "\"The readings from last month were wrong,\" she says. \"Not wrong — incomplete. The degradation isn't uniform.\" "
                "\"There's an active component. Something is feeding on the break.\" She looks shaken for the first time since you've known her. "
                "\"You need spellcraft forty-five to even perceive what I'm going to show you.\""
            ),
            task=QuestTask(
                type="skill",
                label="Reach level 45 Spellcraft",
                skill="spellcraft",
                level=45,
            ),
        ),
        QuestStage(
            story=(
                "What Vessia shows you in the archive basement is a captured resonance pattern — preserved in an old containment crystal — from the veil break site. "
                "\"It's feeding,\" you say, because that's what it looks like. "
                "\"Yes,\" Vessia says. \"I need you at lore forty to help me classify what this is. The old texts have something — I need a second mind that can read them.\""
            ),
            task=QuestTask(
                type="skill",
                label="Reach level 40 Lore",
                skill="lore",
                level=40,
            ),
        ),
        QuestStage(
            story=(
                "The old texts call it a void anchor — a scar where something passed through the veil and didn't close properly behind it. "
                "\"It's been feeding on ambient magic for three generations,\" Vessia says. \"The good news is it hasn't grown.\" "
                "\"The bad news is I think something is coming back for it.\" "
                "\"Earth binding,\" she says. \"Three runs at the site — the resonance needs to be suppressed before we can study the anchor itself.\""
            ),
            task=QuestTask(
                type="activity",
                label="Complete earth binding 3 times",
                activity="earth_binding",
                count=3,
            ),
        ),
    ),
    completion_text=(
        "The earth binding suppresses the anchor's feed pattern and you both stand in the sudden quiet for a moment. "
        "\"It's contained,\" Vessia says. \"For now.\" She starts writing immediately — there's a lot to record before the memory fades. "
        "You've helped solve a forty-year-old mystery and created several new, more frightening ones."
    ),
    reward_xp=(("spellcraft", 1500), ("lore", 1500)),
    reward_gold=800,
    reward_items=(),
    quest_points=3,
)


# ---------------------------------------------------------------------------
# MASTER QUESTS
# ---------------------------------------------------------------------------

last_stand = Quest(
    id="last_stand",
    name="The Last Stand",
    tier="master",
    description="Everything converges. The settlement faces an all-out siege and everyone who can fight must.",
    emoji="🔥",
    prereqs=("iron_covenant", "warchief"),
    stages=(
        QuestStage(
            story=(
                "The reports come in over three days and they all say the same thing: coordinated movement, converging on the settlement from four directions. "
                "The elder of the Thornwall stands before the assembled defense council and says, without inflection, \"This is the one we prepared for.\" "
                "\"Every fighter on the wall. Level sixty swordplay — no exceptions.\""
            ),
            task=QuestTask(
                type="skill",
                label="Reach level 60 Swordplay",
                skill="swordplay",
                level=60,
            ),
        ),
        QuestStage(
            story=(
                "Rael assigns positions on the wall and yours is the east gate — the most exposed section and, he says, without irony, \"the most important.\" "
                "\"The gate holds because the guard holds,\" he says. \"Level sixty in guard. Everything we've trained for comes down to this.\""
            ),
            task=QuestTask(
                type="skill",
                label="Reach level 60 Guard",
                skill="guard",
                level=60,
            ),
        ),
        QuestStage(
            story=(
                "The archers on the settlement wall need a captain — the last one took an arrow on the second day of the siege and won't be back up. "
                "Rael looks at you. \"You're it,\" he says. \"Level sixty marksmanship. Take the wall.\""
            ),
            task=QuestTask(
                type="skill",
                label="Reach level 60 Marksmanship",
                skill="marksmanship",
                level=60,
            ),
        ),
        QuestStage(
            story=(
                "Vessia is on the wall too, burning through runes at a pace that worries her. "
                "\"The void anchor is active — something out there is using it,\" she says. \"I need help maintaining the counter-resonance.\" "
                "\"Level sixty spellcraft. If the anchor destabilizes during the siege, the wall won't matter.\""
            ),
            task=QuestTask(
                type="skill",
                label="Reach level 60 Spellcraft",
                skill="spellcraft",
                level=60,
            ),
        ),
        QuestStage(
            story=(
                "The final wave hits at dawn on the fifth day, and it's the greater fiends — the ones that have been held back, the ones the warchief was saving. "
                "You hold your position and fight. Five engagements at the wall, back to back, and the settlement holds because you hold. "
                "The elder stands beside you at the end of it and says nothing. He doesn't need to."
            ),
            task=QuestTask(
                type="activity",
                label="Repel the greater fiends 5 times",
                activity="greater_fiends",
                count=5,
            ),
        ),
    ),
    completion_text=(
        "The siege breaks on the sixth day. Not dramatically — the enemy simply stops coming, and the silence after five days of noise is almost unbearable. "
        "Rael walks the wall at dawn and counts everyone still standing. He finds you and says, \"The wall holds because of what's on it.\" "
        "The settlement will rebuild. You've ensured there's a settlement to rebuild."
    ),
    reward_xp=(
        ("swordplay", 2000),
        ("guard", 2000),
        ("marksmanship", 2000),
        ("spellcraft", 2000),
    ),
    reward_gold=1500,
    reward_items=(),
    quest_points=5,
)

grand_compendium = Quest(
    id="grand_compendium",
    name="The Grand Compendium",
    tier="master",
    description="Prove mastery across every discipline the settlement has to offer.",
    emoji="⭐",
    prereqs=("secrets_ashveil", "roads_without_end", "void_runes"),
    stages=(
        QuestStage(
            story=(
                "The Grand Compendium is not awarded by any single person — it's recognized by the settlement itself, through every guild and faction simultaneously. "
                "The notice is posted on the central board: ten skills at level fifty, proven across all disciplines. "
                "\"This isn't a test,\" Vessia explains when you ask. \"It's a certification. The settlement is saying it trusts you in everything.\""
            ),
            task=QuestTask(
                type="skills_at",
                label="Reach level 50 in 10 different skills",
                count=10,
                level=50,
            ),
        ),
        QuestStage(
            story=(
                "The skills are only part of it. The Compendium requires that you've actually contributed — not just trained, but done. "
                "\"Fifteen quest points,\" says Dasha, who turns out to be on the certification committee. \"Proof that you've solved actual problems, not just accumulated levels.\" "
                "\"Anyone can grind. The settlement needs people who've made a difference.\""
            ),
            task=QuestTask(
                type="quest_points",
                label="Accumulate 15 quest points",
                count=15,
            ),
        ),
    ),
    completion_text=(
        "The certification ceremony is small and practical — a gathering in the market square, witnessed by guild masters and faction leaders. "
        "Dasha reads the Compendium criteria aloud in full, then declares them met, and the assembled crowd responds with the specific warm noise of people who have been waiting for this. "
        "You are now the settlement's most complete citizen — trusted by every guild, valued by every faction, and held to a standard you've already proven you can meet."
    ),
    reward_xp=(),
    reward_gold=3000,
    reward_items=(),
    quest_points=5,
)

veil_unravels = Quest(
    id="veil_unravels",
    name="The Veil Unravels",
    tier="master",
    description="The source of the void anchor is revealed — and it's coming back.",
    emoji="🌌",
    prereqs=("void_runes", "last_stand"),
    stages=(
        QuestStage(
            story=(
                "Vessia wakes you at midnight with a research note that is barely coherent. "
                "\"It opened,\" she says. \"The anchor — something came through it. During the siege. We were too busy fighting to notice.\" "
                "\"You need spellcraft seventy. What we're dealing with now isn't academic anymore.\""
            ),
            task=QuestTask(
                type="skill",
                label="Reach level 70 Spellcraft",
                skill="spellcraft",
                level=70,
            ),
        ),
        QuestStage(
            story=(
                "The archive texts go back further than anyone realized — a full account of the original crossing, suppressed even more thoroughly than the repair records. "
                "\"This was deliberate,\" Vessia says, voice flat. \"Someone made a door and left it open.\" "
                "\"Lore sixty-five. The deepest texts are encoded — not to hide them from outsiders, but from other scholars. They didn't want this found.\""
            ),
            task=QuestTask(
                type="skill",
                label="Reach level 65 Lore",
                skill="lore",
                level=65,
            ),
        ),
        QuestStage(
            story=(
                "The thing that came through the anchor is feeding on the veil's weakened structure, widening the breach from the inside. "
                "Arcane surge is the only technique powerful enough to disrupt it — a focused burst of raw spellcraft energy that will either drive it back or wake it up. "
                "\"Five surges,\" Vessia says. \"Coordinated. I'll handle the resonance anchor while you push.\""
            ),
            task=QuestTask(
                type="activity",
                label="Complete arcane surge 5 times",
                activity="arcane_surge",
                count=5,
            ),
        ),
        QuestStage(
            story=(
                "The thing retreats — not destroyed, but driven back through the anchor and the door behind it narrows. "
                "\"We need to understand what it was,\" Vessia says. \"Five more research runs at the veil site, before the resonance fades.\" "
                "\"This is the most important research anyone in this settlement has ever done. Don't rush it.\""
            ),
            task=QuestTask(
                type="activity",
                label="Complete veil research 5 times",
                activity="veil_research",
                count=5,
            ),
        ),
    ),
    completion_text=(
        "The final research run gives you what you need: a full account of what the anchor was, what came through it, and — most critically — how to close it permanently. "
        "Vessia reads the closing ritual aloud from the oldest text in the archive, her voice steady, and the anchor goes dark. "
        "\"It's done,\" she says, and you both stand in the silence of a veil that is finally, fully intact."
    ),
    reward_xp=(("spellcraft", 3000), ("lore", 3000)),
    reward_gold=2000,
    reward_items=(),
    quest_points=5,
)


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------

QUESTS: dict[str, Quest] = {
    q.id: q
    for q in (
        # Novice
        first_light,
        marsh_harvest,
        ironwork_favour,
        fishers_promise,
        thin_leather,
        cantrips_kindling,
        market_day,
        root_cellar,
        # Intermediate
        blood_and_iron,
        into_the_veil,
        wandering_route,
        alchemists_burden,
        siege_watchtower,
        forge_apprentice,
        bone_collector,
        # Advanced
        iron_covenant,
        secrets_ashveil,
        roads_without_end,
        warchief,
        void_runes,
        # Master
        last_stand,
        grand_compendium,
        veil_unravels,
    )
}

TIERS = ("novice", "intermediate", "advanced", "master")
TIER_EMOJI = {"novice": "🌱", "intermediate": "⚔️", "advanced": "🔥", "master": "⭐"}
TIER_COLOR = {
    "novice": 0x57A14D,
    "intermediate": 0xC0A030,
    "advanced": 0xC0392B,
    "master": 0x8E44AD,
}
