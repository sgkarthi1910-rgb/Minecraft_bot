"""
Asynchronous Background Scheduler.
Handles temporary punishment expirations, scheduled announcements, reminders, and giveaways across restarts.
"""
import asyncio
from datetime import datetime
import json
import logging
from typing import Optional
import discord

from bot.core.database import db

logger = logging.getLogger("bot.scheduler")

class TaskScheduler:
    def __init__(self, bot: discord.Client):
        self.bot = bot
        self._task: Optional[asyncio.Task] = None
        self._running = False

    def start(self):
        if not self._running:
            self._running = True
            self._task = asyncio.create_task(self._scheduler_loop())
            logger.info("TaskScheduler background loop started.")

    def stop(self):
        self._running = False
        if self._task and not self._task.done():
            self._task.cancel()
            logger.info("TaskScheduler background loop stopped.")

    async def _scheduler_loop(self):
        await self.bot.wait_until_ready()
        while self._running:
            try:
                await self.check_temp_punishments()
                await self.check_scheduled_announcements()
                await self.check_reminders()
                await self.check_giveaways()
            except Exception as e:
                logger.error(f"Error in scheduler tick: {e}", exc_info=True)
            await asyncio.sleep(20) # 20 second tick interval

    async def check_temp_punishments(self):
        """Unmute, unban, and remove temporary roles when expires_at has passed."""
        now = datetime.utcnow().isoformat()
        records = await db.fetch_all(
            "SELECT * FROM temp_punishments WHERE active = 1 AND expires_at <= ?",
            (now,)
        )
        for r in records:
            punish_id = r["id"]
            guild_id = int(r["guild_id"])
            user_id = int(r["user_id"])
            action = r["action"]
            role_id = int(r["role_id"]) if r["role_id"] else None

            guild = self.bot.get_guild(guild_id)
            if not guild:
                continue

            try:
                if action == "ban":
                    # Fetch ban and unban
                    user = discord.Object(id=user_id)
                    await guild.unban(user, reason="Temporary ban expired")
                    logger.info(f"Unbanned user {user_id} in {guild.name} (tempban expired)")
                elif action == "mute" and role_id:
                    member = guild.get_member(user_id)
                    if member:
                        role = guild.get_role(role_id)
                        if role and role in member.roles:
                            await member.remove_roles(role, reason="Temporary mute expired")
                            logger.info(f"Unmuted member {user_id} in {guild.name}")
                elif action == "role" and role_id:
                    member = guild.get_member(user_id)
                    if member:
                        role = guild.get_role(role_id)
                        if role and role in member.roles:
                            await member.remove_roles(role, reason="Temporary role expired")
                            logger.info(f"Removed temp role {role.name} from {user_id}")

                # Mark inactive in DB
                await db.execute("UPDATE temp_punishments SET active = 0 WHERE id = ?", (punish_id,))
            except Exception as ex:
                logger.warning(f"Failed to resolve temp punishment {punish_id}: {ex}")

    async def check_scheduled_announcements(self):
        """Dispatch scheduled announcements whose run_at timestamp has arrived."""
        now = datetime.utcnow().isoformat()
        announcements = await db.fetch_all(
            "SELECT * FROM scheduled_announcements WHERE active = 1 AND run_at <= ?",
            (now,)
        )
        for ann in announcements:
            aid = ann["id"]
            gid = int(ann["guild_id"])
            cid = int(ann["channel_id"])
            channel = self.bot.get_channel(cid)
            if channel and isinstance(channel, discord.TextChannel):
                try:
                    embed_json_str = ann.get("embed_json")
                    if embed_json_str:
                        data = json.loads(embed_json_str)
                        embed = discord.Embed.from_dict(data)
                        await channel.send(content=ann.get("message") or None, embed=embed)
                    else:
                        await channel.send(content=ann.get("message") or "Scheduled Announcement")
                except Exception as e:
                    logger.warning(f"Failed to dispatch announcement {aid}: {e}")

            # Check if recurring
            interval = ann.get("interval_hours", 0)
            if interval and interval > 0:
                from datetime import timedelta
                next_time = (datetime.utcnow() + timedelta(hours=interval)).isoformat()
                await db.execute(
                    "UPDATE scheduled_announcements SET run_at = ? WHERE id = ?",
                    (next_time, aid)
                )
            else:
                await db.execute("UPDATE scheduled_announcements SET active = 0 WHERE id = ?", (aid,))

    async def check_reminders(self):
        """Send personal reminders when remind_at timestamp has arrived."""
        now = datetime.utcnow().isoformat()
        reminders = await db.fetch_all(
            "SELECT * FROM reminders WHERE active = 1 AND remind_at <= ?",
            (now,)
        )
        for rem in reminders:
            rid = rem["id"]
            uid = int(rem["user_id"])
            cid = int(rem["channel_id"])
            msg_text = rem["message"]

            user = self.bot.get_user(uid)
            channel = self.bot.get_channel(cid)

            embed = discord.Embed(
                title="⏰ Reminder!",
                description=msg_text,
                color=discord.Color.gold(),
                timestamp=datetime.utcnow()
            )

            sent = False
            if user:
                try:
                    await user.send(embed=embed)
                    sent = True
                except Exception:
                    pass

            if not sent and channel and isinstance(channel, discord.TextChannel):
                try:
                    await channel.send(content=f"<@{uid}>", embed=embed)
                except Exception:
                    pass

            await db.execute("UPDATE reminders SET active = 0 WHERE id = ?", (rid,))

    async def check_giveaways(self):
        """End expired giveaways and select winners."""
        now = datetime.utcnow().isoformat()
        giveaways = await db.fetch_all(
            "SELECT * FROM giveaways WHERE ended = 0 AND ends_at <= ?",
            (now,)
        )
        for g in giveaways:
            mid = g["message_id"]
            cid = int(g["channel_id"])
            winners_count = g["winners_count"]
            prize = g["prize"]

            channel = self.bot.get_channel(cid)
            if channel and isinstance(channel, discord.TextChannel):
                try:
                    entries = await db.fetch_all("SELECT user_id FROM giveaway_entries WHERE message_id = ?", (mid,))
                    if entries:
                        import random
                        winner_ids = random.sample([e["user_id"] for e in entries], min(winners_count, len(entries)))
                        mentions = ", ".join(f"<@{w}>" for w in winner_ids)
                        await channel.send(f"🎉 **Giveaway Ended!** Congratulations {mentions}, you won **{prize}**!")
                    else:
                        await channel.send(f"🎉 **Giveaway Ended for {prize}**: No entries received.")
                except Exception as e:
                    logger.warning(f"Error concluding giveaway {mid}: {e}")

            await db.execute("UPDATE giveaways SET ended = 1 WHERE message_id = ?", (mid,))
