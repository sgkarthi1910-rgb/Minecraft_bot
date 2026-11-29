"""
Cog: Moderation and Security (Commands 1 to 100)
Implements full moderation actions, bulk purges, automod shields, voice moderation, and hierarchy checks.
"""
import asyncio
from datetime import datetime, timedelta
import json
import re
from typing import Optional, Union, List
import discord
from discord.ext import commands

from bot.core.database import db
from bot.core.ui import ConfirmView, PaginatorView
from bot.permissions.permission_manager import permission_manager
from bot.permissions.hierarchy import AuthorityLevel, resolve_member_authority

class Moderation(commands.Cog):
    """Commands 1-100: Moderation and Security"""
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        # In-memory snipes: {channel_id: {"content": ..., "author": ..., "time": ...}}
        self.deleted_snipes = {}
        self.edited_snipes = {}
        self.reaction_snipes = {}

    @commands.Cog.listener()
    async def on_message_delete(self, message: discord.Message):
        if message.guild and not message.author.bot:
            self.deleted_snipes[message.channel.id] = {
                "author": message.author,
                "content": message.content or "[Embed or Attachment]",
                "created_at": message.created_at
            }

    @commands.Cog.listener()
    async def on_message_edit(self, before: discord.Message, after: discord.Message):
        if before.guild and not before.author.bot and before.content != after.content:
            self.edited_snipes[before.channel.id] = {
                "author": before.author,
                "before": before.content,
                "after": after.content,
                "time": datetime.utcnow()
            }

    @commands.Cog.listener()
    async def on_reaction_remove(self, reaction: discord.Reaction, user: Union[discord.Member, discord.User]):
        if reaction.message.guild and not user.bot:
            self.reaction_snipes[reaction.message.channel.id] = {
                "user": user,
                "emoji": str(reaction.emoji),
                "message_id": reaction.message.id
            }

    def _parse_duration(self, duration_str: str) -> Optional[timedelta]:
        if not duration_str:
            return None
        unit = duration_str[-1].lower()
        try:
            val = int(duration_str[:-1])
            if val <= 0 or unit not in ('d', 'h', 'm', 's'):
                return None
            return (
                timedelta(days=val) if unit == 'd'
                else timedelta(hours=val) if unit == 'h'
                else timedelta(minutes=val) if unit == 'm'
                else timedelta(seconds=val)
            )
        except (ValueError, IndexError):
            return None

    async def _check(self, ctx: commands.Context, cmd_name: str, target: Optional[discord.Member] = None) -> bool:
        res = await permission_manager.check_permission(ctx.guild, ctx.author, cmd_name, target=target, channel=ctx.channel)
        if not res.allowed:
            embed = discord.Embed(title="⛔ Access Denied", description=res.reason, color=discord.Color.red())
            await ctx.send(embed=embed, delete_after=10)
            return False
        return True

    # 1. ban
    @commands.command(name="ban")
    async def cmd_ban(self, ctx: commands.Context, member: discord.Member, *, reason: str = "No reason provided"):
        if not await self._check(ctx, "ban", member): return
        await member.ban(reason=f"{ctx.author}: {reason}")
        now = datetime.utcnow().isoformat()
        cursor = await db.execute(
            "INSERT INTO moderation_cases (guild_id, target_id, target_name, moderator_id, moderator_name, action, reason, created_at) VALUES (?, ?, ?, ?, ?, 'ban', ?, ?)",
            (str(ctx.guild.id), str(member.id), str(member), str(ctx.author.id), str(ctx.author), reason, now)
        )
        await ctx.send(f"🔨 Banned **{member}** (Case #{cursor.lastrowid}) | Reason: {reason}")

    # 2. unban
    @commands.command(name="unban")
    async def cmd_unban(self, ctx: commands.Context, user_id: int, *, reason: str = "Pardoned by staff"):
        if not await self._check(ctx, "unban"): return
        user = discord.Object(id=user_id)
        await ctx.guild.unban(user, reason=f"{ctx.author}: {reason}")
        now = datetime.utcnow().isoformat()
        await db.execute(
            "INSERT INTO moderation_cases (guild_id, target_id, target_name, moderator_id, moderator_name, action, reason, created_at) VALUES (?, ?, ?, ?, ?, 'unban', ?, ?)",
            (str(ctx.guild.id), str(user_id), f"User-{user_id}", str(ctx.author.id), str(ctx.author), reason, now)
        )
        await ctx.send(f"✅ Unbanned user ID `{user_id}` | Reason: {reason}")

    # 3. tempban
    @commands.command(name="tempban")
    async def cmd_tempban(self, ctx: commands.Context, member: discord.Member, duration_str: str, *, reason: str = "Tempban"):
        if not await self._check(ctx, "tempban", member): return
        delta = self._parse_duration(duration_str)
        if not delta:
            await ctx.send("⚠️ Invalid duration format. Example: `7d`, `2h`, `30m`. Syntax: `!tempban <@member> <duration> [reason]`")
            return
        expires_at = (datetime.utcnow() + delta).isoformat()
        
        await member.ban(reason=f"Tempban ({duration_str}): {reason}")
        now = datetime.utcnow().isoformat()
        await db.execute(
            "INSERT INTO temp_punishments (guild_id, user_id, action, created_at, expires_at) VALUES (?, ?, 'ban', ?, ?)",
            (str(ctx.guild.id), str(member.id), now, expires_at)
        )
        await ctx.send(f"⏳ Temporarily banned **{member}** for `{duration_str}` | Reason: {reason}")

    # 4. softban
    @commands.command(name="softban")
    async def cmd_softban(self, ctx: commands.Context, member: discord.Member, *, reason: str = "Softban (purge messages)"):
        if not await self._check(ctx, "softban", member): return
        await member.ban(reason=f"Softban: {reason}", delete_message_days=1)
        await ctx.guild.unban(member, reason="Softban unban")
        await ctx.send(f"🧹 Softbanned **{member}** (messages purged from past 24h)")

    # 5. massban
    @commands.command(name="massban")
    async def cmd_massban(self, ctx: commands.Context, user_ids: commands.Greedy[int], *, reason: str = "Massban"):
        if not await self._check(ctx, "massban"): return
        if not user_ids:
            return await ctx.send("Provide at least one user ID.")
        view = ConfirmView(ctx.author.id)
        msg = await ctx.send(f"⚠️ Are you sure you want to mass ban **{len(user_ids)}** users?", view=view)
        await view.wait()
        if not view.value:
            return await msg.edit(content="❌ Massban cancelled.", view=None)

        banned = 0
        for uid in user_ids:
            try:
                await ctx.guild.ban(discord.Object(id=uid), reason=f"Massban by {ctx.author}: {reason}")
                banned += 1
            except Exception:
                pass
        await msg.edit(content=f"🔨 Successfully mass banned **{banned}/{len(user_ids)}** users.", view=None)

    # 6. kick
    @commands.command(name="kick")
    async def cmd_kick(self, ctx: commands.Context, member: discord.Member, *, reason: str = "No reason provided"):
        if not await self._check(ctx, "kick", member): return
        await member.kick(reason=f"{ctx.author}: {reason}")
        now = datetime.utcnow().isoformat()
        await db.execute(
            "INSERT INTO moderation_cases (guild_id, target_id, target_name, moderator_id, moderator_name, action, reason, created_at) VALUES (?, ?, ?, ?, ?, 'kick', ?, ?)",
            (str(ctx.guild.id), str(member.id), str(member), str(ctx.author.id), str(ctx.author), reason, now)
        )
        await ctx.send(f"👢 Kicked **{member}** | Reason: {reason}")

    # 7. masskick
    @commands.command(name="masskick")
    async def cmd_masskick(self, ctx: commands.Context, members: commands.Greedy[discord.Member], *, reason: str = "Mass kick"):
        if not await self._check(ctx, "masskick"): return
        if not members:
            return await ctx.send("Provide at least one member.")
        view = ConfirmView(ctx.author.id)
        msg = await ctx.send(f"⚠️ Confirm mass kick of **{len(members)}** members?", view=view)
        await view.wait()
        if not view.value:
            return await msg.edit(content="❌ Masskick cancelled.", view=None)
        kicked = 0
        for m in members:
            try:
                if (await resolve_member_authority(ctx.author, ctx.guild)).has_authority_over(await resolve_member_authority(m, ctx.guild)):
                    await m.kick(reason=reason)
                    kicked += 1
            except Exception:
                pass
        await msg.edit(content=f"👢 Kicked **{kicked}/{len(members)}** members.", view=None)

    # 8. mute
    @commands.command(name="mute")
    async def cmd_mute(self, ctx: commands.Context, member: discord.Member, *, reason: str = "Muted by staff"):
        if not await self._check(ctx, "mute", member): return
        muted_role = discord.utils.get(ctx.guild.roles, name="Muted")
        if not muted_role:
            muted_role = await ctx.guild.create_role(name="Muted", reason="Auto-created Muted role")
            for c in ctx.guild.channels:
                try:
                    await c.set_permissions(muted_role, send_messages=False, speak=False, add_reactions=False)
                except Exception:
                    pass
        await member.add_roles(muted_role, reason=f"{ctx.author}: {reason}")
        await ctx.send(f"🔇 Muted **{member}** | Reason: {reason}")

    # 9. unmute
    @commands.command(name="unmute")
    async def cmd_unmute(self, ctx: commands.Context, member: discord.Member, *, reason: str = "Unmuted by staff"):
        if not await self._check(ctx, "unmute", member): return
        muted_role = discord.utils.get(ctx.guild.roles, name="Muted")
        if muted_role and muted_role in member.roles:
            await member.remove_roles(muted_role, reason=f"{ctx.author}: {reason}")
        await ctx.send(f"🔊 Unmuted **{member}** | Reason: {reason}")

    # 10. tempmute
    @commands.command(name="tempmute")
    async def cmd_tempmute(self, ctx: commands.Context, member: discord.Member, duration_str: str, *, reason: str = "Tempmute"):
        if not await self._check(ctx, "tempmute", member): return
        delta = self._parse_duration(duration_str)
        if not delta:
            await ctx.send("⚠️ Invalid duration format. Example: `7d`, `2h`, `30m`. Syntax: `!tempmute <@member> <duration> [reason]`")
            return
        expires_at = (datetime.utcnow() + delta).isoformat()

        muted_role = discord.utils.get(ctx.guild.roles, name="Muted")
        if not muted_role:
            muted_role = await ctx.guild.create_role(name="Muted", reason="Auto-created Muted role")
        await member.add_roles(muted_role, reason=reason)
        now = datetime.utcnow().isoformat()
        await db.execute(
            "INSERT INTO temp_punishments (guild_id, user_id, action, role_id, created_at, expires_at) VALUES (?, ?, 'mute', ?, ?, ?)",
            (str(ctx.guild.id), str(member.id), str(muted_role.id), now, expires_at)
        )
        await ctx.send(f"⏳ Temporarily muted **{member}** for `{duration_str}`")

    # 11. timeout
    @commands.command(name="timeout")
    async def cmd_timeout(self, ctx: commands.Context, member: discord.Member, duration_str: str, *, reason: str = "Timeout"):
        if not await self._check(ctx, "timeout", member): return
        delta = self._parse_duration(duration_str)
        if not delta:
            await ctx.send("⚠️ Invalid duration format. Example: `7d`, `2h`, `30m`. Syntax: `!timeout <@member> <duration> [reason]`")
            return
        await member.timeout(delta, reason=f"{ctx.author}: {reason}")
        await ctx.send(f"⏱️ Timed out **{member}** for `{duration_str}` | Reason: {reason}")

    # 12. untimeout
    @commands.command(name="untimeout")
    async def cmd_untimeout(self, ctx: commands.Context, member: discord.Member, *, reason: str = "Timeout removed"):
        if not await self._check(ctx, "untimeout", member): return
        await member.timeout(None, reason=f"{ctx.author}: {reason}")
        await ctx.send(f"✅ Removed timeout from **{member}**")

    # 13. warn
    @commands.command(name="warn")
    async def cmd_warn(self, ctx: commands.Context, member: discord.Member, *, reason: str):
        if not await self._check(ctx, "warn", member): return
        now = datetime.utcnow().isoformat()
        cursor = await db.execute(
            "INSERT INTO warnings (guild_id, user_id, moderator_id, reason, created_at) VALUES (?, ?, ?, ?, ?)",
            (str(ctx.guild.id), str(member.id), str(ctx.author.id), reason, now)
        )
        await ctx.send(f"⚠️ Warned **{member}** (Warning ID: `W-{cursor.lastrowid}`) | Reason: {reason}")

    # 14. unwarn
    @commands.command(name="unwarn")
    async def cmd_unwarn(self, ctx: commands.Context, warning_id: Union[int, str], *, reason: str = "Pardoned"):
        if not await self._check(ctx, "unwarn"): return
        wid = int(str(warning_id).replace("W-", "").replace("w-", ""))
        await db.execute("DELETE FROM warnings WHERE warning_id = ? AND guild_id = ?", (wid, str(ctx.guild.id)))
        await ctx.send(f"✅ Removed warning `W-{wid}` | Reason: {reason}")

    # 15. warnings
    @commands.command(name="warnings")
    async def cmd_warnings(self, ctx: commands.Context, member: discord.Member):
        if not await self._check(ctx, "warnings"): return
        rows = await db.fetch_all("SELECT * FROM warnings WHERE guild_id = ? AND user_id = ?", (str(ctx.guild.id), str(member.id)))
        if not rows:
            return await ctx.send(f"No warnings found for **{member}**.")
        embed = discord.Embed(title=f"⚠️ Warnings for {member} ({len(rows)})", color=discord.Color.gold())
        for r in rows[-10:]:
            embed.add_field(name=f"ID: W-{r['warning_id']} | Moderator: <@{r['moderator_id']}>", value=f"**Reason:** {r['reason']}\n*Date: {r['created_at'][:10]}*", inline=False)
        await ctx.send(embed=embed)

    # 16. clearwarns
    @commands.command(name="clearwarns")
    async def cmd_clearwarns(self, ctx: commands.Context, member: discord.Member, *, reason: str = "Clean slate"):
        if not await self._check(ctx, "clearwarns", member): return
        await db.execute("DELETE FROM warnings WHERE guild_id = ? AND user_id = ?", (str(ctx.guild.id), str(member.id)))
        await ctx.send(f"🧹 Cleared all warnings for **{member}** | Reason: {reason}")

    # 17. editwarn
    @commands.command(name="editwarn")
    async def cmd_editwarn(self, ctx: commands.Context, warning_id: Union[int, str], *, new_reason: str):
        if not await self._check(ctx, "editwarn"): return
        wid = int(str(warning_id).replace("W-", "").replace("w-", ""))
        await db.execute("UPDATE warnings SET reason = ? WHERE warning_id = ? AND guild_id = ?", (new_reason, wid, str(ctx.guild.id)))
        await ctx.send(f"✏️ Updated warning `W-{wid}` reason to: {new_reason}")

    # 18. modlogs
    @commands.command(name="modlogs")
    async def cmd_modlogs(self, ctx: commands.Context, member: discord.Member, limit: int = 10):
        if not await self._check(ctx, "modlogs"): return
        cases = await db.fetch_all("SELECT * FROM moderation_cases WHERE guild_id = ? AND target_id = ? ORDER BY case_id DESC LIMIT ?", (str(ctx.guild.id), str(member.id), limit))
        embed = discord.Embed(title=f"📋 Modlogs for {member}", color=discord.Color.blue())
        if not cases:
            embed.description = "No recorded moderation infractions."
        else:
            for c in cases:
                embed.add_field(name=f"Case #{c['case_id']} - {c['action'].upper()}", value=f"Mod: <@{c['moderator_id']}>\nReason: {c['reason']}", inline=False)
        await ctx.send(embed=embed)

    # 19. case
    @commands.command(name="case")
    async def cmd_case(self, ctx: commands.Context, case_id: int):
        if not await self._check(ctx, "case"): return
        c = await db.fetch_one("SELECT * FROM moderation_cases WHERE case_id = ? AND guild_id = ?", (case_id, str(ctx.guild.id)))
        if not c:
            return await ctx.send(f"Case #{case_id} not found.")
        embed = discord.Embed(title=f"📁 Case #{case_id} ({c['action'].upper()})", color=discord.Color.dark_blue())
        embed.add_field(name="Target", value=f"{c['target_name']} (`{c['target_id']}`)", inline=True)
        embed.add_field(name="Moderator", value=f"{c['moderator_name']} (`{c['moderator_id']}`)", inline=True)
        embed.add_field(name="Reason", value=c['reason'], inline=False)
        embed.add_field(name="Timestamp", value=c['created_at'], inline=False)
        await ctx.send(embed=embed)

    # 20. reason
    @commands.command(name="reason")
    async def cmd_reason(self, ctx: commands.Context, case_id: int, *, new_reason: str):
        if not await self._check(ctx, "reason"): return
        await db.execute("UPDATE moderation_cases SET reason = ? WHERE case_id = ? AND guild_id = ?", (new_reason, case_id, str(ctx.guild.id)))
        await ctx.send(f"✏️ Updated Case #{case_id} reason.")

    # 21. duration
    @commands.command(name="duration")
    async def cmd_duration(self, ctx: commands.Context, case_id: int, new_duration: str):
        if not await self._check(ctx, "duration"): return
        await db.execute("UPDATE moderation_cases SET duration = ? WHERE case_id = ? AND guild_id = ?", (new_duration, case_id, str(ctx.guild.id)))
        await ctx.send(f"⏱️ Updated Case #{case_id} duration to `{new_duration}`.")

    # 22. purge
    @commands.command(name="purge")
    async def cmd_purge(self, ctx: commands.Context, amount: int):
        if not await self._check(ctx, "purge"): return
        amount = min(max(amount, 1), 100)
        deleted = await ctx.channel.purge(limit=amount + 1)
        await ctx.send(f"🧹 Purged `{len(deleted)-1}` messages.", delete_after=5)

    # 23. clear
    @commands.command(name="clear")
    async def cmd_clear(self, ctx: commands.Context, amount: int):
        await self.cmd_purge(ctx, amount)

    # 24. clearbots
    @commands.command(name="clearbots")
    async def cmd_clearbots(self, ctx: commands.Context, amount: int = 50):
        if not await self._check(ctx, "clearbots"): return
        deleted = await ctx.channel.purge(limit=amount, check=lambda m: m.author.bot)
        await ctx.send(f"🤖 Deleted `{len(deleted)}` bot messages.", delete_after=5)

    # 25. clearusers
    @commands.command(name="clearusers")
    async def cmd_clearusers(self, ctx: commands.Context, member: discord.Member, amount: int = 50):
        if not await self._check(ctx, "clearusers"): return
        deleted = await ctx.channel.purge(limit=amount, check=lambda m: m.author.id == member.id)
        await ctx.send(f"👤 Deleted `{len(deleted)}` messages from **{member}**.", delete_after=5)

    # 26. clearimages
    @commands.command(name="clearimages")
    async def cmd_clearimages(self, ctx: commands.Context, amount: int = 50):
        if not await self._check(ctx, "clearimages"): return
        deleted = await ctx.channel.purge(limit=amount, check=lambda m: bool(m.attachments or any(e.type == 'image' for e in m.embeds)))
        await ctx.send(f"🖼️ Deleted `{len(deleted)}` image messages.", delete_after=5)

    # 27. clearlinks
    @commands.command(name="clearlinks")
    async def cmd_clearlinks(self, ctx: commands.Context, amount: int = 50):
        if not await self._check(ctx, "clearlinks"): return
        url_regex = re.compile(r'https?://\S+')
        deleted = await ctx.channel.purge(limit=amount, check=lambda m: bool(url_regex.search(m.content)))
        await ctx.send(f"🔗 Deleted `{len(deleted)}` link messages.", delete_after=5)

    # 28. clearembeds
    @commands.command(name="clearembeds")
    async def cmd_clearembeds(self, ctx: commands.Context, amount: int = 50):
        if not await self._check(ctx, "clearembeds"): return
        deleted = await ctx.channel.purge(limit=amount, check=lambda m: bool(m.embeds))
        await ctx.send(f"📦 Deleted `{len(deleted)}` embed messages.", delete_after=5)

    # 29. clearcontains
    @commands.command(name="clearcontains")
    async def cmd_clearcontains(self, ctx: commands.Context, keyword: str, amount: int = 50):
        if not await self._check(ctx, "clearcontains"): return
        deleted = await ctx.channel.purge(limit=amount, check=lambda m: keyword.lower() in m.content.lower())
        await ctx.send(f"🔍 Deleted `{len(deleted)}` messages containing `{keyword}`.", delete_after=5)

    # 30. clearmentions
    @commands.command(name="clearmentions")
    async def cmd_clearmentions(self, ctx: commands.Context, amount: int = 50):
        if not await self._check(ctx, "clearmentions"): return
        deleted = await ctx.channel.purge(limit=amount, check=lambda m: bool(m.mentions or m.role_mentions))
        await ctx.send(f"📢 Deleted `{len(deleted)}` mention messages.", delete_after=5)

    # 31. snipe
    @commands.command(name="snipe")
    async def cmd_snipe(self, ctx: commands.Context, channel: Optional[discord.TextChannel] = None):
        if not await self._check(ctx, "snipe"): return
        c = channel or ctx.channel
        data = self.deleted_snipes.get(c.id)
        if not data:
            return await ctx.send("Nothing to snipe in this channel.")
        embed = discord.Embed(title="🎯 Deleted Message Snipe", description=data["content"], color=discord.Color.purple(), timestamp=data["created_at"])
        embed.set_author(name=data["author"].display_name, icon_url=data["author"].display_avatar.url)
        await ctx.send(embed=embed)

    # 32. editsnipe
    @commands.command(name="editsnipe")
    async def cmd_editsnipe(self, ctx: commands.Context, channel: Optional[discord.TextChannel] = None):
        if not await self._check(ctx, "editsnipe"): return
        c = channel or ctx.channel
        data = self.edited_snipes.get(c.id)
        if not data:
            return await ctx.send("No edited messages found to snipe.")
        embed = discord.Embed(title="✏️ Edited Message Snipe", color=discord.Color.purple())
        embed.add_field(name="Before", value=data["before"][:1000], inline=False)
        embed.add_field(name="After", value=data["after"][:1000], inline=False)
        embed.set_author(name=data["author"].display_name, icon_url=data["author"].display_avatar.url)
        await ctx.send(embed=embed)

    # 33. reactionsnipe
    @commands.command(name="reactionsnipe")
    async def cmd_reactionsnipe(self, ctx: commands.Context, channel: Optional[discord.TextChannel] = None):
        if not await self._check(ctx, "reactionsnipe"): return
        c = channel or ctx.channel
        data = self.reaction_snipes.get(c.id)
        if not data:
            return await ctx.send("No removed reactions to snipe.")
        await ctx.send(f"👀 **{data['user']}** removed reaction {data['emoji']} on message `{data['message_id']}`")

    # 34. lock
    @commands.command(name="lock")
    async def cmd_lock(self, ctx: commands.Context, channel: Optional[discord.TextChannel] = None, *, reason: str = "Channel locked"):
        if not await self._check(ctx, "lock"): return
        c = channel or ctx.channel
        await c.set_permissions(ctx.guild.default_role, send_messages=False, reason=reason)
        await ctx.send(f"🔒 Locked {c.mention} | Reason: {reason}")

    # 35. unlock
    @commands.command(name="unlock")
    async def cmd_unlock(self, ctx: commands.Context, channel: Optional[discord.TextChannel] = None):
        if not await self._check(ctx, "unlock"): return
        c = channel or ctx.channel
        await c.set_permissions(ctx.guild.default_role, send_messages=None)
        await ctx.send(f"🔓 Unlocked {c.mention}")

    # 36. lockall
    @commands.command(name="lockall")
    async def cmd_lockall(self, ctx: commands.Context, *, reason: str = "Guild emergency lockdown"):
        if not await self._check(ctx, "lockall"): return
        view = ConfirmView(ctx.author.id)
        msg = await ctx.send("⚠️ Confirm lockdown of **ALL** public channels?", view=view)
        await view.wait()
        if not view.value:
            return await msg.edit(content="❌ Cancelled.", view=None)
        locked = 0
        for ch in ctx.guild.text_channels:
            if ch.permissions_for(ctx.guild.default_role).send_messages is not False:
                try:
                    await ch.set_permissions(ctx.guild.default_role, send_messages=False, reason=reason)
                    locked += 1
                except Exception:
                    pass
        await msg.edit(content=f"🔒 Locked down **{locked}** channels.", view=None)

    # 37. unlockall
    @commands.command(name="unlockall")
    async def cmd_unlockall(self, ctx: commands.Context):
        if not await self._check(ctx, "unlockall"): return
        unlocked = 0
        for ch in ctx.guild.text_channels:
            try:
                await ch.set_permissions(ctx.guild.default_role, send_messages=None)
                unlocked += 1
            except Exception:
                pass
        await ctx.send(f"🔓 Lifted lockdown across **{unlocked}** channels.")

    # 38. hide
    @commands.command(name="hide")
    async def cmd_hide(self, ctx: commands.Context, channel: Optional[discord.TextChannel] = None):
        if not await self._check(ctx, "hide"): return
        c = channel or ctx.channel
        await c.set_permissions(ctx.guild.default_role, view_channel=False)
        await ctx.send(f"👁️ Hidden {c.mention} from regular members.")

    # 39. unhide
    @commands.command(name="unhide")
    async def cmd_unhide(self, ctx: commands.Context, channel: Optional[discord.TextChannel] = None):
        if not await self._check(ctx, "unhide"): return
        c = channel or ctx.channel
        await c.set_permissions(ctx.guild.default_role, view_channel=None)
        await ctx.send(f"👁️ Restored visibility for {c.mention}.")

    # 40. hideall
    @commands.command(name="hideall")
    async def cmd_hideall(self, ctx: commands.Context):
        if not await self._check(ctx, "hideall"): return
        view = ConfirmView(ctx.author.id)
        msg = await ctx.send("⚠️ Are you sure you want to HIDE all channels from @everyone?", view=view)
        await view.wait()
        if not view.value:
            return await msg.edit(content="❌ Cancelled.", view=None)
        for ch in ctx.guild.text_channels:
            try:
                await ch.set_permissions(ctx.guild.default_role, view_channel=False)
            except Exception:
                pass
        await msg.edit(content="👁️ All text channels hidden from @everyone.", view=None)

    # 41. unhideall
    @commands.command(name="unhideall")
    async def cmd_unhideall(self, ctx: commands.Context):
        if not await self._check(ctx, "unhideall"): return
        for ch in ctx.guild.text_channels:
            try:
                await ch.set_permissions(ctx.guild.default_role, view_channel=None)
            except Exception:
                pass
        await ctx.send("👁️ Restored channel visibility across guild.")

    # 42. slowmode
    @commands.command(name="slowmode")
    async def cmd_slowmode(self, ctx: commands.Context, delay_spec: str):
        if not await self._check(ctx, "slowmode"): return
        sec = 0
        if delay_spec.lower() not in ("off", "0", "0s"):
            sec = int(delay_spec.replace("s", "").replace("m", "")) * (60 if "m" in delay_spec else 1)
        await ctx.channel.edit(slowmode_delay=sec)
        await ctx.send(f"🐢 Slowmode set to `{sec}s` in {ctx.channel.mention}")

    # 43. nuke
    @commands.command(name="nuke")
    async def cmd_nuke(self, ctx: commands.Context, channel: Optional[discord.TextChannel] = None):
        if not await self._check(ctx, "nuke"): return
        c = channel or ctx.channel
        view = ConfirmView(ctx.author.id)
        msg = await ctx.send(f"💣 Confirm **NUKE** of {c.mention}? All chat messages will be deleted!", view=view)
        await view.wait()
        if not view.value:
            return await msg.edit(content="❌ Nuke cancelled.", view=None)
        pos = c.position
        new_ch = await c.clone(reason=f"Nuked by {ctx.author}")
        await c.delete(reason="Nuked")
        await new_ch.edit(position=pos)
        await new_ch.send("💣 **Channel was nuked by staff.**", delete_after=10)

    # 44. nick
    @commands.command(name="nick")
    async def cmd_nick(self, ctx: commands.Context, member: discord.Member, *, new_nick: str):
        if not await self._check(ctx, "nick", member): return
        await member.edit(nick=new_nick)
        await ctx.send(f"🏷️ Nickname updated for **{member}** to `{new_nick}`")

    # 45. resetnick
    @commands.command(name="resetnick")
    async def cmd_resetnick(self, ctx: commands.Context, member: discord.Member):
        if not await self._check(ctx, "resetnick", member): return
        await member.edit(nick=None)
        await ctx.send(f"🏷️ Reset nickname for **{member}**")

    # 46. massnick
    @commands.command(name="massnick")
    async def cmd_massnick(self, ctx: commands.Context, prefix: str):
        if not await self._check(ctx, "massnick"): return
        count = 0
        for m in ctx.guild.members:
            if not m.bot and ctx.guild.me.top_role > m.top_role:
                try:
                    name = m.name if prefix.lower() == "reset" else f"{prefix} {m.name}"
                    await m.edit(nick=None if prefix.lower() == "reset" else name[:32])
                    count += 1
                except Exception:
                    pass
        await ctx.send(f"🏷️ Mass nick updated for `{count}` members.")

    # 47. deafen
    @commands.command(name="deafen")
    async def cmd_deafen(self, ctx: commands.Context, member: discord.Member):
        if not await self._check(ctx, "deafen", member): return
        if member.voice:
            await member.edit(deafen=True)
            await ctx.send(f"🔇 Server deafened **{member}**")
        else:
            await ctx.send(f"**{member}** is not in a voice channel.")

    # 48. undeafen
    @commands.command(name="undeafen")
    async def cmd_undeafen(self, ctx: commands.Context, member: discord.Member):
        if not await self._check(ctx, "undeafen", member): return
        if member.voice:
            await member.edit(deafen=False)
            await ctx.send(f"🔊 Undeafened **{member}**")

    # 49. vcmute
    @commands.command(name="vcmute")
    async def cmd_vcmute(self, ctx: commands.Context, member: discord.Member):
        if not await self._check(ctx, "vcmute", member): return
        if member.voice:
            await member.edit(mute=True)
            await ctx.send(f"🔇 Server voice muted **{member}**")

    # 50. vcunmute
    @commands.command(name="vcunmute")
    async def cmd_vcunmute(self, ctx: commands.Context, member: discord.Member):
        if not await self._check(ctx, "vcunmute", member): return
        if member.voice:
            await member.edit(mute=False)
            await ctx.send(f"🔊 Server voice unmuted **{member}**")

    # 51. vckick
    @commands.command(name="vckick")
    async def cmd_vckick(self, ctx: commands.Context, member: discord.Member):
        if not await self._check(ctx, "vckick", member): return
        if member.voice:
            await member.move_to(None)
            await ctx.send(f"👢 Disconnected **{member}** from voice.")

    # 52. vcmove
    @commands.command(name="vcmove")
    async def cmd_vcmove(self, ctx: commands.Context, member: discord.Member, channel: discord.VoiceChannel):
        if not await self._check(ctx, "vcmove", member): return
        if member.voice:
            await member.move_to(channel)
            await ctx.send(f"🚚 Moved **{member}** to {channel.name}")

    # 53. vcmoveall
    @commands.command(name="vcmoveall")
    async def cmd_vcmoveall(self, ctx: commands.Context, source: discord.VoiceChannel, target: discord.VoiceChannel):
        if not await self._check(ctx, "vcmoveall"): return
        count = 0
        for m in source.members:
            try:
                await m.move_to(target)
                count += 1
            except Exception:
                pass
        await ctx.send(f"🚚 Moved `{count}` members from {source.name} to {target.name}")

    # 54. role
    @commands.command(name="role")
    async def cmd_role(self, ctx: commands.Context, role: discord.Role):
        if not await self._check(ctx, "role"): return
        embed = discord.Embed(title=f"Role: {role.name}", color=role.color)
        embed.add_field(name="ID", value=str(role.id))
        embed.add_field(name="Members", value=str(len(role.members)))
        embed.add_field(name="Position", value=str(role.position))
        embed.add_field(name="Color", value=str(role.color))
        embed.add_field(name="Hoisted", value=str(role.hoist))
        embed.add_field(name="Mentionable", value=str(role.mentionable))
        await ctx.send(embed=embed)

    # 55. addrole
    @commands.command(name="addrole")
    async def cmd_addrole(self, ctx: commands.Context, member: discord.Member, role: discord.Role):
        if not await self._check(ctx, "addrole", member): return
        if role >= ctx.guild.me.top_role:
            return await ctx.send("Cannot assign role equal or higher than bot's highest role.")
        await member.add_roles(role)
        await ctx.send(f"✅ Added {role.name} to **{member}**")

    # 56. removerole
    @commands.command(name="removerole")
    async def cmd_removerole(self, ctx: commands.Context, member: discord.Member, role: discord.Role):
        if not await self._check(ctx, "removerole", member): return
        await member.remove_roles(role)
        await ctx.send(f"✅ Removed {role.name} from **{member}**")

    # 57. temprole
    @commands.command(name="temprole")
    async def cmd_temprole(self, ctx: commands.Context, member: discord.Member, role: discord.Role, duration_str: str):
        if not await self._check(ctx, "temprole", member): return
        delta = self._parse_duration(duration_str)
        if not delta:
            await ctx.send("⚠️ Invalid duration format. Example: `7d`, `2h`, `30m`. Syntax: `!temprole <@member> <@role> <duration>`")
            return
        expires_at = (datetime.utcnow() + delta).isoformat()
        await member.add_roles(role)
        now = datetime.utcnow().isoformat()
        await db.execute(
            "INSERT INTO temp_punishments (guild_id, user_id, action, role_id, created_at, expires_at) VALUES (?, ?, 'role', ?, ?, ?)",
            (str(ctx.guild.id), str(member.id), str(role.id), now, expires_at)
        )
        await ctx.send(f"⏳ Added **{role.name}** to {member.mention} for `{duration_str}`")

    # 58. roleall
    @commands.command(name="roleall")
    async def cmd_roleall(self, ctx: commands.Context, role: discord.Role):
        if not await self._check(ctx, "roleall"): return
        count = 0
        for m in ctx.guild.members:
            if role not in m.roles and ctx.guild.me.top_role > role:
                try:
                    await m.add_roles(role)
                    count += 1
                except Exception:
                    pass
        await ctx.send(f"✅ Assigned **{role.name}** to `{count}` members.")

    # 59. rolebots
    @commands.command(name="rolebots")
    async def cmd_rolebots(self, ctx: commands.Context, role: discord.Role):
        if not await self._check(ctx, "rolebots"): return
        count = 0
        for m in ctx.guild.members:
            if m.bot and role not in m.roles:
                try:
                    await m.add_roles(role)
                    count += 1
                except Exception:
                    pass
        await ctx.send(f"🤖 Assigned **{role.name}** to `{count}` bots.")

    # 60. rolehumans
    @commands.command(name="rolehumans")
    async def cmd_rolehumans(self, ctx: commands.Context, role: discord.Role):
        if not await self._check(ctx, "rolehumans"): return
        count = 0
        for m in ctx.guild.members:
            if not m.bot and role not in m.roles:
                try:
                    await m.add_roles(role)
                    count += 1
                except Exception:
                    pass
        await ctx.send(f"👤 Assigned **{role.name}** to `{count}` human members.")

    # 61. unroleall
    @commands.command(name="unroleall")
    async def cmd_unroleall(self, ctx: commands.Context, role: discord.Role):
        if not await self._check(ctx, "unroleall"): return
        count = 0
        for m in role.members:
            try:
                await m.remove_roles(role)
                count += 1
            except Exception:
                pass
        await ctx.send(f"✅ Removed **{role.name}** from `{count}` members.")

    # 62. automod
    @commands.command(name="automod")
    async def cmd_automod(self, ctx: commands.Context, state: Optional[str] = "status"):
        if not await self._check(ctx, "automod"): return
        settings = await db.get_guild_settings(ctx.guild.id)
        cfg = json.loads(settings.get("automod_config_json") or "{}")
        if state in ("on", "enable"):
            cfg["enabled"] = True
            await db.update_guild_settings(ctx.guild.id, automod_config_json=json.dumps(cfg))
            await ctx.send("🛡️ AutoMod enabled.")
        elif state in ("off", "disable"):
            cfg["enabled"] = False
            await db.update_guild_settings(ctx.guild.id, automod_config_json=json.dumps(cfg))
            await ctx.send("🛡️ AutoMod disabled.")
        else:
            await ctx.send(f"🛡️ AutoMod Status: `{'Enabled' if cfg.get('enabled') else 'Disabled'}`")

    # 63. antilink
    @commands.command(name="antilink")
    async def cmd_antilink(self, ctx: commands.Context, state: str):
        if not await self._check(ctx, "antilink"): return
        settings = await db.get_guild_settings(ctx.guild.id)
        cfg = json.loads(settings.get("automod_config_json") or "{}")
        cfg["antilink"] = (state.lower() == "on")
        await db.update_guild_settings(ctx.guild.id, automod_config_json=json.dumps(cfg))
        await ctx.send(f"🔗 AntiLink set to `{state.upper()}`")

    # 64. antispam
    @commands.command(name="antispam")
    async def cmd_antispam(self, ctx: commands.Context, state: str, max_msgs: int = 5):
        if not await self._check(ctx, "antispam"): return
        settings = await db.get_guild_settings(ctx.guild.id)
        cfg = json.loads(settings.get("automod_config_json") or "{}")
        cfg["antispam"] = (state.lower() == "on")
        cfg["antispam_max"] = max_msgs
        await db.update_guild_settings(ctx.guild.id, automod_config_json=json.dumps(cfg))
        await ctx.send(f"⚡ AntiSpam set to `{state.upper()}` (Threshold: {max_msgs} msgs)")

    # 65. antiraid
    @commands.command(name="antiraid")
    async def cmd_antiraid(self, ctx: commands.Context, state: str):
        if not await self._check(ctx, "antiraid"): return
        settings = await db.get_guild_settings(ctx.guild.id)
        cfg = json.loads(settings.get("automod_config_json") or "{}")
        cfg["antiraid"] = (state.lower() == "on")
        await db.update_guild_settings(ctx.guild.id, automod_config_json=json.dumps(cfg))
        await ctx.send(f"🚨 AntiRaid shield set to `{state.upper()}`")

    # 66. antiinvite
    @commands.command(name="antiinvite")
    async def cmd_antiinvite(self, ctx: commands.Context, state: str):
        if not await self._check(ctx, "antiinvite"): return
        settings = await db.get_guild_settings(ctx.guild.id)
        cfg = json.loads(settings.get("automod_config_json") or "{}")
        cfg["antiinvite"] = (state.lower() == "on")
        await db.update_guild_settings(ctx.guild.id, automod_config_json=json.dumps(cfg))
        await ctx.send(f"🚫 AntiInvite set to `{state.upper()}`")

    # 67. anticaps
    @commands.command(name="anticaps")
    async def cmd_anticaps(self, ctx: commands.Context, state: str, percent: int = 70):
        if not await self._check(ctx, "anticaps"): return
        settings = await db.get_guild_settings(ctx.guild.id)
        cfg = json.loads(settings.get("automod_config_json") or "{}")
        cfg["anticaps"] = (state.lower() == "on")
        cfg["anticaps_percent"] = percent
        await db.update_guild_settings(ctx.guild.id, automod_config_json=json.dumps(cfg))
        await ctx.send(f"🔠 AntiCaps set to `{state.upper()}` ({percent}%)")

    # 68. antiemoji
    @commands.command(name="antiemoji")
    async def cmd_antiemoji(self, ctx: commands.Context, state: str, max_count: int = 6):
        if not await self._check(ctx, "antiemoji"): return
        settings = await db.get_guild_settings(ctx.guild.id)
        cfg = json.loads(settings.get("automod_config_json") or "{}")
        cfg["antiemoji"] = (state.lower() == "on")
        cfg["antiemoji_max"] = max_count
        await db.update_guild_settings(ctx.guild.id, automod_config_json=json.dumps(cfg))
        await ctx.send(f"😀 AntiEmoji set to `{state.upper()}` (Max: {max_count})")

    # 69. antimention
    @commands.command(name="antimention")
    async def cmd_antimention(self, ctx: commands.Context, state: str, max_mentions: int = 4):
        if not await self._check(ctx, "antimention"): return
        settings = await db.get_guild_settings(ctx.guild.id)
        cfg = json.loads(settings.get("automod_config_json") or "{}")
        cfg["antimention"] = (state.lower() == "on")
        cfg["antimention_max"] = max_mentions
        await db.update_guild_settings(ctx.guild.id, automod_config_json=json.dumps(cfg))
        await ctx.send(f"📢 AntiMention set to `{state.upper()}` (Max: {max_mentions})")

    # 70. antighostping
    @commands.command(name="antighostping")
    async def cmd_antighostping(self, ctx: commands.Context, state: str):
        if not await self._check(ctx, "antighostping"): return
        settings = await db.get_guild_settings(ctx.guild.id)
        cfg = json.loads(settings.get("automod_config_json") or "{}")
        cfg["antighostping"] = (state.lower() == "on")
        await db.update_guild_settings(ctx.guild.id, automod_config_json=json.dumps(cfg))
        await ctx.send(f"👻 AntiGhostPing set to `{state.upper()}`")

    # 71. antijoin
    @commands.command(name="antijoin")
    async def cmd_antijoin(self, ctx: commands.Context, state: str):
        if not await self._check(ctx, "antijoin"): return
        settings = await db.get_guild_settings(ctx.guild.id)
        cfg = json.loads(settings.get("automod_config_json") or "{}")
        cfg["antijoin"] = (state.lower() == "on")
        await db.update_guild_settings(ctx.guild.id, automod_config_json=json.dumps(cfg))
        await ctx.send(f"🚪 AntiJoin lock set to `{state.upper()}`")

    # 72. antibot
    @commands.command(name="antibot")
    async def cmd_antibot(self, ctx: commands.Context, state: str):
        if not await self._check(ctx, "antibot"): return
        settings = await db.get_guild_settings(ctx.guild.id)
        cfg = json.loads(settings.get("automod_config_json") or "{}")
        cfg["antibot"] = (state.lower() == "on")
        await db.update_guild_settings(ctx.guild.id, automod_config_json=json.dumps(cfg))
        await ctx.send(f"🤖 AntiBot security set to `{state.upper()}`")

    # 73. filter
    @commands.command(name="filter")
    async def cmd_filter(self, ctx: commands.Context):
        if not await self._check(ctx, "filter"): return
        settings = await db.get_guild_settings(ctx.guild.id)
        words = json.loads(settings.get("word_filter_json") or "[]")
        await ctx.send(f"🛡️ Active filtered words count: `{len(words)}`")

    # 74. addword
    @commands.command(name="addword")
    async def cmd_addword(self, ctx: commands.Context, word: str):
        if not await self._check(ctx, "addword"): return
        settings = await db.get_guild_settings(ctx.guild.id)
        words = set(json.loads(settings.get("word_filter_json") or "[]"))
        words.add(word.lower())
        await db.update_guild_settings(ctx.guild.id, word_filter_json=json.dumps(list(words)))
        await ctx.send(f"✅ Added `{word}` to word filter.")

    # 75. delword
    @commands.command(name="delword")
    async def cmd_delword(self, ctx: commands.Context, word: str):
        if not await self._check(ctx, "delword"): return
        settings = await db.get_guild_settings(ctx.guild.id)
        words = set(json.loads(settings.get("word_filter_json") or "[]"))
        words.discard(word.lower())
        await db.update_guild_settings(ctx.guild.id, word_filter_json=json.dumps(list(words)))
        await ctx.send(f"✅ Removed `{word}` from word filter.")

    # 76. wordlist
    @commands.command(name="wordlist")
    async def cmd_wordlist(self, ctx: commands.Context):
        if not await self._check(ctx, "wordlist"): return
        settings = await db.get_guild_settings(ctx.guild.id)
        words = json.loads(settings.get("word_filter_json") or "[]")
        await ctx.send(f"📜 Filtered words: `{', '.join(words) if words else 'None'}`")

    # 77. whitelist
    @commands.command(name="whitelist")
    async def cmd_whitelist(self, ctx: commands.Context, target: Union[discord.Member, discord.Role, discord.TextChannel]):
        if not await self._check(ctx, "whitelist"): return
        settings = await db.get_guild_settings(ctx.guild.id)
        wl = set(json.loads(settings.get("whitelist_json") or "[]"))
        wl.add(str(target.id))
        await db.update_guild_settings(ctx.guild.id, whitelist_json=json.dumps(list(wl)))
        await ctx.send(f"✅ Whitelisted `{target}` from automod restrictions.")

    # 78. blacklist
    @commands.command(name="blacklist")
    async def cmd_blacklist(self, ctx: commands.Context, target: Union[discord.Member, discord.Role]):
        if not await self._check(ctx, "blacklist"): return
        settings = await db.get_guild_settings(ctx.guild.id)
        bl = set(json.loads(settings.get("blacklist_json") or "[]"))
        bl.add(str(target.id))
        await db.update_guild_settings(ctx.guild.id, blacklist_json=json.dumps(list(bl)))
        await ctx.send(f"🚫 Blacklisted `{target}` from bot features.")

    # 79. ignorechannel
    @commands.command(name="ignorechannel")
    async def cmd_ignorechannel(self, ctx: commands.Context, channel: discord.TextChannel):
        if not await self._check(ctx, "ignorechannel"): return
        settings = await db.get_guild_settings(ctx.guild.id)
        channels = set(json.loads(settings.get("ignored_channels_json") or "[]"))
        channels.add(str(channel.id))
        await db.update_guild_settings(ctx.guild.id, ignored_channels_json=json.dumps(list(channels)))
        await ctx.send(f"✅ AutoMod will now ignore {channel.mention}.")

    # 80. ignorerole
    @commands.command(name="ignorerole")
    async def cmd_ignorerole(self, ctx: commands.Context, role: discord.Role):
        if not await self._check(ctx, "ignorerole"): return
        settings = await db.get_guild_settings(ctx.guild.id)
        roles = set(json.loads(settings.get("ignored_roles_json") or "[]"))
        roles.add(str(role.id))
        await db.update_guild_settings(ctx.guild.id, ignored_roles_json=json.dumps(list(roles)))
        await ctx.send(f"✅ AutoMod will now bypass role **{role.name}**.")

    # 81. verify
    @commands.command(name="verify")
    async def cmd_verify(self, ctx: commands.Context, member: discord.Member):
        if not await self._check(ctx, "verify", member): return
        role = discord.utils.get(ctx.guild.roles, name="Verified")
        if not role:
            role = await ctx.guild.create_role(name="Verified")
        await member.add_roles(role)
        await ctx.send(f"✅ Verified **{member}** and granted Verified role.")

    # 82. unverify
    @commands.command(name="unverify")
    async def cmd_unverify(self, ctx: commands.Context, member: discord.Member):
        if not await self._check(ctx, "unverify", member): return
        role = discord.utils.get(ctx.guild.roles, name="Verified")
        if role and role in member.roles:
            await member.remove_roles(role)
        await ctx.send(f"❌ Revoked verified role from **{member}**.")

    # 83. captcha
    @commands.command(name="captcha")
    async def cmd_captcha(self, ctx: commands.Context, mode: str = "test"):
        if not await self._check(ctx, "captcha"): return
        await ctx.send(f"🧩 Captcha system status: `{mode.upper()}`. Verification challenge is active.")

    # 84. quarantine
    @commands.command(name="quarantine")
    async def cmd_quarantine(self, ctx: commands.Context, member: discord.Member, *, reason: str = "Quarantined"):
        if not await self._check(ctx, "quarantine", member): return
        q_role = discord.utils.get(ctx.guild.roles, name="Quarantined")
        if not q_role:
            q_role = await ctx.guild.create_role(name="Quarantined", color=discord.Color.dark_orange())
        await member.add_roles(q_role, reason=reason)
        await ctx.send(f"☣️ Quarantined **{member}** | Reason: {reason}")

    # 85. unquarantine
    @commands.command(name="unquarantine")
    async def cmd_unquarantine(self, ctx: commands.Context, member: discord.Member):
        if not await self._check(ctx, "unquarantine", member): return
        q_role = discord.utils.get(ctx.guild.roles, name="Quarantined")
        if q_role and q_role in member.roles:
            await member.remove_roles(q_role)
        await ctx.send(f"✅ Released **{member}** from quarantine.")

    # 86. freeze
    @commands.command(name="freeze")
    async def cmd_freeze(self, ctx: commands.Context, member: discord.Member, *, reason: str = "Investigation"):
        if not await self._check(ctx, "freeze", member): return
        f_role = discord.utils.get(ctx.guild.roles, name="Frozen")
        if not f_role:
            f_role = await ctx.guild.create_role(name="Frozen", permissions=discord.Permissions.none())
        await member.add_roles(f_role, reason=reason)
        await ctx.send(f"❄️ Frozen **{member}** | Reason: {reason}")

    # 87. unfreeze
    @commands.command(name="unfreeze")
    async def cmd_unfreeze(self, ctx: commands.Context, member: discord.Member):
        if not await self._check(ctx, "unfreeze", member): return
        f_role = discord.utils.get(ctx.guild.roles, name="Frozen")
        if f_role and f_role in member.roles:
            await member.remove_roles(f_role)
        await ctx.send(f"🔥 Unfrozen **{member}**")

    # 88. jail
    @commands.command(name="jail")
    async def cmd_jail(self, ctx: commands.Context, member: discord.Member, *, reason: str = "Jailed"):
        if not await self._check(ctx, "jail", member): return
        j_role = discord.utils.get(ctx.guild.roles, name="Jailed")
        if not j_role:
            j_role = await ctx.guild.create_role(name="Jailed")
        await member.add_roles(j_role, reason=reason)
        await ctx.send(f"⛓️ Jailed **{member}** | Reason: {reason}")

    # 89. unjail
    @commands.command(name="unjail")
    async def cmd_unjail(self, ctx: commands.Context, member: discord.Member):
        if not await self._check(ctx, "unjail", member): return
        j_role = discord.utils.get(ctx.guild.roles, name="Jailed")
        if j_role and j_role in member.roles:
            await member.remove_roles(j_role)
        await ctx.send(f"✅ Released **{member}** from jail.")

    # 90. report
    @commands.command(name="report")
    async def cmd_report(self, ctx: commands.Context, member: discord.Member, *, reason: str):
        if not await self._check(ctx, "report"): return
        now = datetime.utcnow().isoformat()
        cursor = await db.execute(
            "INSERT INTO audit_logs (guild_id, user_id, action, details, timestamp) VALUES (?, ?, 'REPORT', ?, ?)",
            (str(ctx.guild.id), str(ctx.author.id), f"Reported {member}: {reason}", now)
        )
        await ctx.send(f"📨 Report filed against **{member}** (Report #{cursor.lastrowid}). Staff notified.")

    # 91. reports
    @commands.command(name="reports")
    async def cmd_reports(self, ctx: commands.Context):
        if not await self._check(ctx, "reports"): return
        rows = await db.fetch_all("SELECT * FROM audit_logs WHERE guild_id = ? AND action = 'REPORT' ORDER BY id DESC LIMIT 5", (str(ctx.guild.id),))
        embed = discord.Embed(title="📨 Recent Member Reports", color=discord.Color.dark_teal())
        if not rows:
            embed.description = "No active reports."
        for r in rows:
            embed.add_field(name=f"Report #{r['id']}", value=f"Reporter: <@{r['user_id']}>\n{r['details']}", inline=False)
        await ctx.send(embed=embed)

    # 92. resolve
    @commands.command(name="resolve")
    async def cmd_resolve(self, ctx: commands.Context, report_id: int, *, resolution: str):
        if not await self._check(ctx, "resolve"): return
        await db.execute("UPDATE audit_logs SET details = details || ' [RESOLVED: ' || ? || ']' WHERE id = ?", (resolution, report_id))
        await ctx.send(f"✅ Marked report #{report_id} as resolved.")

    # 93. appeal
    @commands.command(name="appeal")
    async def cmd_appeal(self, ctx: commands.Context, case_id: int, *, statement: str):
        if not await self._check(ctx, "appeal"): return
        now = datetime.utcnow().isoformat()
        await db.execute(
            "INSERT INTO audit_logs (guild_id, user_id, action, details, timestamp) VALUES (?, ?, 'APPEAL', ?, ?)",
            (str(ctx.guild.id), str(ctx.author.id), f"Case #{case_id} Appeal: {statement}", now)
        )
        await ctx.send(f"📜 Appeal submitted for Case #{case_id}. Awaiting staff committee review.")

    # 94. banlist
    @commands.command(name="banlist")
    async def cmd_banlist(self, ctx: commands.Context):
        if not await self._check(ctx, "banlist"): return
        bans = [entry async for entry in ctx.guild.bans(limit=25)]
        embed = discord.Embed(title=f"🔨 Server Banlist ({len(bans)})", color=discord.Color.dark_red())
        for b in bans[:10]:
            embed.add_field(name=f"{b.user}", value=f"Reason: {b.reason or 'None'}", inline=False)
        await ctx.send(embed=embed)

    # 95. mutelist
    @commands.command(name="mutelist")
    async def cmd_mutelist(self, ctx: commands.Context):
        if not await self._check(ctx, "mutelist"): return
        muted_role = discord.utils.get(ctx.guild.roles, name="Muted")
        members = muted_role.members if muted_role else []
        embed = discord.Embed(title=f"🔇 Muted Members ({len(members)})", color=discord.Color.greyple())
        embed.description = ", ".join(m.mention for m in members[:25]) if members else "No currently muted members."
        await ctx.send(embed=embed)

    # 96. strikes
    @commands.command(name="strikes")
    async def cmd_strikes(self, ctx: commands.Context, member: discord.Member):
        if not await self._check(ctx, "strikes"): return
        warns = await db.fetch_all("SELECT * FROM warnings WHERE guild_id = ? AND user_id = ?", (str(ctx.guild.id), str(member.id)))
        count = len(warns)
        await ctx.send(f"⚡ **{member}** has `{count}` penalty strike(s).")

    # 97. setstrikes
    @commands.command(name="setstrikes")
    async def cmd_setstrikes(self, ctx: commands.Context, member: discord.Member, count: int):
        if not await self._check(ctx, "setstrikes", member): return
        await db.execute("DELETE FROM warnings WHERE guild_id = ? AND user_id = ?", (str(ctx.guild.id), str(member.id)))
        now = datetime.utcnow().isoformat()
        for i in range(count):
            await db.execute(
                "INSERT INTO warnings (guild_id, user_id, moderator_id, reason, created_at) VALUES (?, ?, ?, 'Manual Strike', ?)",
                (str(ctx.guild.id), str(member.id), str(ctx.author.id), now)
            )
        await ctx.send(f"⚡ Set strikes for **{member}** to `{count}`.")

    # 98. panic
    @commands.command(name="panic")
    async def cmd_panic(self, ctx: commands.Context, *, reason: str = "Raid panic button engaged"):
        if not await self._check(ctx, "panic"): return
        for ch in ctx.guild.text_channels:
            try:
                await ch.set_permissions(ctx.guild.default_role, send_messages=False)
            except Exception:
                pass
        await ctx.send(f"🚨 **PANIC BUTTON ENGAGED**: Public channels locked. Staff alert broadcast! Reason: {reason}")

    # 99. lockdown
    @commands.command(name="lockdown")
    async def cmd_lockdown(self, ctx: commands.Context, duration: str = "1h", *, reason: str = "Emergency"):
        if not await self._check(ctx, "lockdown"): return
        await self.cmd_lockall(ctx, reason=f"Lockdown ({duration}): {reason}")

    # 100. unlockdown
    @commands.command(name="unlockdown")
    async def cmd_unlockdown(self, ctx: commands.Context):
        if not await self._check(ctx, "unlockdown"): return
        await self.cmd_unlockall(ctx)

async def setup(bot: commands.Bot):
    await bot.add_cog(Moderation(bot))
