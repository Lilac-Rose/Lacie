"""
qotd.py — Question of the Day.

Posts one question per day in QOTD_CHANNEL_ID. Questions come from three
sources, in this order of priority:

1. The approved queue: questions written by staff (/qotd add, approved
   immediately) and questions submitted by members (/qotd submit, which
   staff approve or deny with buttons in REVIEW_CHANNEL_ID). The queue
   is first in, first out.
2. A public API (truthordarebot.xyz truth questions, PG rated), used only when the queue
   is empty. API questions are checked against everything posted before
   so the same one isn't repeated.

The daily loop runs every minute and posts during the POST_WINDOW_MINUTES
after POST_TIME_UTC, once per date. If the API is down it keeps retrying
inside that window. Outside the window it never posts, so a restart late
in the day won't send a surprise question.
"""

import time
from datetime import datetime, timedelta, timezone, time as dtime
from pathlib import Path
from typing import Optional

import aiohttp
import aiosqlite
import discord
from discord import app_commands
from discord.ext import commands, tasks

from utils.constants import (
    BOT_DEV_ROLE_ID,
    LILAC_ID,
    SERVER_ADMIN_ROLE_ID,
)
from utils.logger import get_logger

logger = get_logger(__name__)

# --- Config ---
QOTD_CHANNEL_ID = 1019668552179003453
REVIEW_CHANNEL_ID = 1576713430897922129   # Where member submissions wait for staff review
POST_TIME_UTC = dtime(hour=12, minute=0)  # Daily post time (UTC)
POST_WINDOW_MINUTES = 60                  # Minutes after post time it may still post (retries, restarts)
PING_ROLE_ID = 1019666215481905234        # Role pinged with each question
MAX_PENDING_PER_USER = 5                  # Submissions a member can have awaiting review
MAX_QUESTION_LENGTH = 300

API_URL = "https://api.truthordarebot.xyz/v1/truth?rating=pg"
API_ATTEMPTS = 5  # Tries per post to find an API question that hasn't been used

QOTD_COLOR = discord.Color.from_str("#C8A2C8")
DB_PATH = Path(__file__).parent.parent / "data" / "qotd.db"


def is_staff(user: discord.abc.User) -> bool:
    """Return True for the owner and anyone with the admin or bot dev role."""
    if user.id == LILAC_ID:
        return True
    if isinstance(user, discord.Member):
        return any(role.id in (SERVER_ADMIN_ROLE_ID, BOT_DEV_ROLE_ID) for role in user.roles)
    return False


def normalize(text: str) -> str:
    """Lowercase and collapse whitespace so near-identical questions match."""
    return " ".join(text.lower().split())


# --- Review buttons ---
# DynamicItems match on custom_id, so the buttons keep working after a
# restart without re-registering a view for every pending message.

class ApproveButton(discord.ui.DynamicItem[discord.ui.Button], template=r"qotd:approve:(?P<id>\d+)"):
    def __init__(self, question_id: int, disabled: bool = False):
        super().__init__(discord.ui.Button(
            label="Approve", style=discord.ButtonStyle.success,
            custom_id=f"qotd:approve:{question_id}", disabled=disabled,
        ))
        self.question_id = question_id

    @classmethod
    async def from_custom_id(cls, interaction, item, match):
        return cls(int(match["id"]))

    async def callback(self, interaction: discord.Interaction):
        cog: Optional["QOTD"] = interaction.client.get_cog("qotd")
        if cog:
            await cog.review(interaction, self.question_id, approved=True)


class DenyButton(discord.ui.DynamicItem[discord.ui.Button], template=r"qotd:deny:(?P<id>\d+)"):
    def __init__(self, question_id: int, disabled: bool = False):
        super().__init__(discord.ui.Button(
            label="Deny", style=discord.ButtonStyle.danger,
            custom_id=f"qotd:deny:{question_id}", disabled=disabled,
        ))
        self.question_id = question_id

    @classmethod
    async def from_custom_id(cls, interaction, item, match):
        return cls(int(match["id"]))

    async def callback(self, interaction: discord.Interaction):
        if not is_staff(interaction.user):
            await interaction.response.send_message("You can't review QOTD submissions.", ephemeral=True)
            return
        await interaction.response.send_modal(DenyModal(self.question_id))


class DenyModal(discord.ui.Modal, title="Deny QOTD submission"):
    reason = discord.ui.TextInput(label="Reason (optional)", style=discord.TextStyle.long, required=False, max_length=500)

    def __init__(self, question_id: int):
        super().__init__()
        self.question_id = question_id

    async def on_submit(self, interaction: discord.Interaction):
        cog: Optional["QOTD"] = interaction.client.get_cog("qotd")
        if cog:
            await cog.review(interaction, self.question_id, approved=False, reason=self.reason.value or None)


def review_view(question_id: int, disabled: bool = False) -> discord.ui.View:
    view = discord.ui.View(timeout=None)
    view.add_item(ApproveButton(question_id, disabled))
    view.add_item(DenyButton(question_id, disabled))
    return view


# --- Cog ---

class QOTD(commands.GroupCog, name="qotd"):
    """Question of the day: queue, submissions, and the daily post."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.db: Optional[aiosqlite.Connection] = None
        self.session: Optional[aiohttp.ClientSession] = None

    async def cog_load(self):
        self.db = await aiosqlite.connect(DB_PATH)
        await self.db.executescript("""
            CREATE TABLE IF NOT EXISTS questions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                question TEXT NOT NULL,
                normalized TEXT NOT NULL,
                source TEXT NOT NULL,             -- staff | user | api
                submitted_by INTEGER,
                status TEXT NOT NULL,             -- pending | approved | denied | posted
                created_at INTEGER NOT NULL,
                reviewed_by INTEGER,
                review_message_id INTEGER,
                posted_at INTEGER
            );
            CREATE INDEX IF NOT EXISTS idx_questions_status ON questions(status);
            CREATE INDEX IF NOT EXISTS idx_questions_normalized ON questions(normalized);
            CREATE TABLE IF NOT EXISTS posts (
                post_date TEXT PRIMARY KEY,       -- YYYY-MM-DD (UTC)
                question_id INTEGER NOT NULL,
                message_id INTEGER
            );
        """)
        await self.db.commit()
        self.session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10))
        self.bot.add_dynamic_items(ApproveButton, DenyButton)
        self.daily_post.start()

    async def cog_unload(self):
        self.daily_post.cancel()
        self.bot.remove_dynamic_items(ApproveButton, DenyButton)
        if self.session:
            await self.session.close()
        if self.db:
            await self.db.close()

    # --- Helpers ---

    async def is_duplicate(self, text: str) -> bool:
        """True if this question is already queued, pending, or was posted before."""
        async with self.db.execute(
            "SELECT 1 FROM questions WHERE normalized = ? AND status != 'denied' LIMIT 1",
            (normalize(text),),
        ) as cur:
            return await cur.fetchone() is not None

    async def add_question(self, text: str, source: str, submitted_by: Optional[int], status: str) -> int:
        cur = await self.db.execute(
            "INSERT INTO questions (question, normalized, source, submitted_by, status, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (text, normalize(text), source, submitted_by, status, int(time.time())),
        )
        await self.db.commit()
        return cur.lastrowid

    async def fetch_api_question(self) -> Optional[str]:
        """Get a PG question from the API that hasn't been posted before."""
        for _ in range(API_ATTEMPTS):
            try:
                async with self.session.get(API_URL) as resp:
                    if resp.status != 200:
                        logger.warning(f"QOTD API returned {resp.status}")
                        continue
                    data = await resp.json()
            except Exception as e:
                logger.warning(f"QOTD API request failed: {e}")
                continue
            question = (data.get("question") or "").strip()
            if question and not await self.is_duplicate(question):
                return question
        return None

    async def next_question(self) -> Optional[tuple[int, str, Optional[int]]]:
        """Pick the next question: oldest approved one, else a fresh API one.

        Returns (question_id, text, submitted_by) or None if nothing is available.
        """
        async with self.db.execute(
            "SELECT id, question, submitted_by FROM questions WHERE status = 'approved' ORDER BY id LIMIT 1"
        ) as cur:
            row = await cur.fetchone()
        if row:
            return row

        question = await self.fetch_api_question()
        if question:
            qid = await self.add_question(question, "api", None, "approved")
            return qid, question, None
        return None

    async def post_question(self) -> Optional[discord.Message]:
        """Post the next question in the QOTD channel and record it for today."""
        channel = self.bot.get_channel(QOTD_CHANNEL_ID)
        if not isinstance(channel, discord.abc.Messageable):
            logger.error(f"QOTD channel {QOTD_CHANNEL_ID} not found")
            return None

        picked = await self.next_question()
        if not picked:
            logger.warning("No QOTD available (queue empty and API failed)")
            return None
        qid, text, submitted_by = picked

        async with self.db.execute("SELECT COUNT(*) FROM questions WHERE status = 'posted'") as cur:
            number = (await cur.fetchone())[0] + 1

        now = datetime.now(timezone.utc)
        embed = discord.Embed(title=f"Question of the Day #{number}", description=f"**{text}**", color=QOTD_COLOR)
        if submitted_by:
            embed.add_field(name="Submitted by", value=f"<@{submitted_by}>")
        embed.set_footer(text="Want to see your question here? Use /qotd submit")

        message = await channel.send(
            content=f"<@&{PING_ROLE_ID}>",
            embed=embed,
            allowed_mentions=discord.AllowedMentions(roles=True, users=False, everyone=False),
        )

        await self.db.execute(
            "UPDATE questions SET status = 'posted', posted_at = ? WHERE id = ?", (int(now.timestamp()), qid)
        )
        await self.db.execute(
            "INSERT OR REPLACE INTO posts (post_date, question_id, message_id) VALUES (?, ?, ?)",
            (now.strftime("%Y-%m-%d"), qid, message.id),
        )
        await self.db.commit()
        logger.info(f"Posted QOTD #{number} (question {qid})")
        return message

    # --- Daily loop ---

    @tasks.loop(minutes=1)
    async def daily_post(self):
        now = datetime.now(timezone.utc)
        post_at = now.replace(hour=POST_TIME_UTC.hour, minute=POST_TIME_UTC.minute, second=0, microsecond=0)
        if not (post_at <= now < post_at + timedelta(minutes=POST_WINDOW_MINUTES)):
            return
        async with self.db.execute("SELECT 1 FROM posts WHERE post_date = ?", (now.strftime("%Y-%m-%d"),)) as cur:
            if await cur.fetchone():
                return
        try:
            await self.post_question()
        except Exception as e:
            logger.error(f"QOTD daily post failed: {e}", exc_info=True)

    @daily_post.before_loop
    async def before_daily_post(self):
        await self.bot.wait_until_ready()

    # --- Review ---

    async def review(self, interaction: discord.Interaction, question_id: int, approved: bool, reason: Optional[str] = None):
        """Approve or deny a member submission from the review buttons."""
        if not is_staff(interaction.user):
            await interaction.response.send_message("You can't review QOTD submissions.", ephemeral=True)
            return

        async with self.db.execute(
            "SELECT question, submitted_by, status FROM questions WHERE id = ?", (question_id,)
        ) as cur:
            row = await cur.fetchone()
        if not row:
            await interaction.response.send_message("That submission no longer exists.", ephemeral=True)
            return
        text, submitted_by, status = row
        if status != "pending":
            await interaction.response.send_message(f"That submission was already reviewed ({status}).", ephemeral=True)
            return

        new_status = "approved" if approved else "denied"
        await self.db.execute(
            "UPDATE questions SET status = ?, reviewed_by = ? WHERE id = ?",
            (new_status, interaction.user.id, question_id),
        )
        await self.db.commit()

        embed = interaction.message.embeds[0].copy() if interaction.message and interaction.message.embeds else discord.Embed()
        embed.color = discord.Color.green() if approved else discord.Color.red()
        embed.title = f"QOTD Submission #{question_id} — {'Approved' if approved else 'Denied'}"
        embed.add_field(name="Reviewed by", value=interaction.user.mention, inline=True)
        if reason:
            embed.add_field(name="Reason", value=reason, inline=False)
        await interaction.response.edit_message(embed=embed, view=review_view(question_id, disabled=True))

        if submitted_by:
            try:
                user = self.bot.get_user(submitted_by) or await self.bot.fetch_user(submitted_by)
                if approved:
                    note = f"Your question of the day submission was approved and added to the queue!\n> {text}"
                else:
                    note = f"Your question of the day submission was denied.\n> {text}"
                    if reason:
                        note += f"\n**Reason:** {reason}"
                await user.send(note)
            except discord.HTTPException:
                pass

    # --- Commands ---

    @app_commands.command(name="submit", description="Submit a question for the question of the day")
    @app_commands.describe(question="The question you'd like everyone to answer")
    async def submit(self, interaction: discord.Interaction, question: app_commands.Range[str, 5, MAX_QUESTION_LENGTH]):
        question = question.strip()
        async with self.db.execute(
            "SELECT COUNT(*) FROM questions WHERE submitted_by = ? AND status = 'pending'", (interaction.user.id,)
        ) as cur:
            pending = (await cur.fetchone())[0]
        if pending >= MAX_PENDING_PER_USER:
            await interaction.response.send_message(
                f"You already have {pending} questions waiting for review. Try again once those are looked at!",
                ephemeral=True,
            )
            return
        if await self.is_duplicate(question):
            await interaction.response.send_message("That question has already been submitted or asked!", ephemeral=True)
            return

        review_channel = self.bot.get_channel(REVIEW_CHANNEL_ID)
        if not isinstance(review_channel, discord.abc.Messageable):
            await interaction.response.send_message("Submissions aren't available right now, sorry!", ephemeral=True)
            logger.error(f"QOTD review channel {REVIEW_CHANNEL_ID} not found")
            return

        qid = await self.add_question(question, "user", interaction.user.id, "pending")
        embed = discord.Embed(
            title=f"QOTD Submission #{qid}", description=question,
            color=QOTD_COLOR, timestamp=datetime.now(timezone.utc),
        )
        embed.add_field(name="Submitted by", value=f"{interaction.user.mention} ({interaction.user.id})")
        sent = await review_channel.send(embed=embed, view=review_view(qid))
        await self.db.execute("UPDATE questions SET review_message_id = ? WHERE id = ?", (sent.id, qid))
        await self.db.commit()

        await interaction.response.send_message(
            "Thanks! Your question was sent to staff for review. I'll DM you once it's looked at.", ephemeral=True
        )

    @app_commands.command(name="add", description="Add a question straight to the queue (staff only)")
    @app_commands.describe(question="The question to add")
    async def add(self, interaction: discord.Interaction, question: app_commands.Range[str, 5, MAX_QUESTION_LENGTH]):
        if not is_staff(interaction.user):
            await interaction.response.send_message("Only staff can add questions directly. Try /qotd submit!", ephemeral=True)
            return
        question = question.strip()
        if await self.is_duplicate(question):
            await interaction.response.send_message("That question is already queued or was asked before.", ephemeral=True)
            return
        qid = await self.add_question(question, "staff", interaction.user.id, "approved")
        async with self.db.execute("SELECT COUNT(*) FROM questions WHERE status = 'approved' AND id <= ?", (qid,)) as cur:
            position = (await cur.fetchone())[0]
        await interaction.response.send_message(f"Added question #{qid} to the queue (position {position}).", ephemeral=True)

    @app_commands.command(name="queue", description="Show upcoming questions (staff only)")
    async def queue(self, interaction: discord.Interaction):
        if not is_staff(interaction.user):
            await interaction.response.send_message("Only staff can view the queue.", ephemeral=True)
            return
        async with self.db.execute(
            "SELECT id, question, source FROM questions WHERE status = 'approved' ORDER BY id LIMIT 15"
        ) as cur:
            rows = await cur.fetchall()
        async with self.db.execute("SELECT COUNT(*) FROM questions WHERE status = 'approved'") as cur:
            total = (await cur.fetchone())[0]
        async with self.db.execute("SELECT COUNT(*) FROM questions WHERE status = 'pending'") as cur:
            pending = (await cur.fetchone())[0]

        if rows:
            lines = [f"`#{qid}` ({source}) {q[:90] + '…' if len(q) > 90 else q}" for qid, q, source in rows]
            description = "\n".join(lines)
        else:
            description = "The queue is empty, so the next question will come from the public API."
        embed = discord.Embed(title="QOTD Queue", description=description, color=QOTD_COLOR)
        embed.set_footer(text=f"{total} queued · {pending} awaiting review")
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @app_commands.command(name="remove", description="Remove a question from the queue (staff only)")
    @app_commands.describe(question_id="The ID shown in /qotd queue")
    async def remove(self, interaction: discord.Interaction, question_id: int):
        if not is_staff(interaction.user):
            await interaction.response.send_message("Only staff can remove questions.", ephemeral=True)
            return
        cur = await self.db.execute(
            "DELETE FROM questions WHERE id = ? AND status IN ('approved', 'pending')", (question_id,)
        )
        await self.db.commit()
        if cur.rowcount:
            await interaction.response.send_message(f"Removed question #{question_id}.", ephemeral=True)
        else:
            await interaction.response.send_message(f"No queued question #{question_id} found.", ephemeral=True)

    @app_commands.command(name="post", description="Post the next question right now (staff only)")
    async def post(self, interaction: discord.Interaction):
        if not is_staff(interaction.user):
            await interaction.response.send_message("Only staff can post questions early.", ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True)
        message = await self.post_question()
        if message:
            await interaction.followup.send(f"Posted! {message.jump_url}", ephemeral=True)
        else:
            await interaction.followup.send("Couldn't post: the queue is empty and the API isn't responding.", ephemeral=True)


async def setup(bot: commands.Bot):
    await bot.add_cog(QOTD(bot))
