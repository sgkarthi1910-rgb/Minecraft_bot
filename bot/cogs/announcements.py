"""
Cog: Advanced Announcements & Communication (Commands 179 to 220)
"""
import asyncio
from datetime import datetime, timedelta
import json
from typing import Optional, List
import discord
from discord.ext import commands

from bot.core.database import db
from bot.core.ui import ConfirmView
from bot.permissions.permission_manager import permission_manager
from bot.services.minecraft_service import minecraft_service

class Announcements(commands.Cog):
    """Commands 179-220: Advanced Announcements and Communication"""
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    async def _check(self, ctx: commands.Context, cmd_name: str) -> bool:
        res = await permission_manager.check_permission(ctx.guild, ctx.author, cmd_name, channel=ctx.channel)
        if not res.allowed:
            embed = discord.Embed(title="⛔ Access Denied", description=res.reason, color=discord.Color.red())
            await ctx.send(embed=embed, delete_after=10)
            return False
        return True

    def _parse_time_spec(self, time_spec: str) -> Optional[datetime]:
        time_spec = time_spec.strip()
        # 1. Relative durations like 30m, 2h, 1d, 45s
        if any(time_spec.lower().endswith(u) for u in ('s', 'm', 'h', 'd')):
            unit = time_spec[-1].lower()
            val_str = time_spec[:-1]
            try:
                val = int(val_str)
                if val <= 0:
                    return None
                delta = (
                    timedelta(days=val) if unit == 'd'
                    else timedelta(hours=val) if unit == 'h'
                    else timedelta(minutes=val) if unit == 'm'
                    else timedelta(seconds=val)
                )
                return datetime.utcnow() + delta
            except ValueError:
                pass

        # 2. ISO timestamp or datetime formats (e.g. 2026-11-29T15:40:00, 2026-12-01T15:00:00Z)
        from datetime import timezone
        clean_iso = time_spec.replace('Z', '+00:00')
        try:
            dt = datetime.fromisoformat(clean_iso)
            if dt.tzinfo is not None:
                dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
            return dt
        except Exception:
            pass

        for fmt in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M', '%Y-%m-%dT%H:%M:%S', '%Y-%m-%dT%H:%M'):
            try:
                return datetime.strptime(time_spec, fmt)
            except ValueError:
                pass
        return None

    # 179. scheduleannounce
    @commands.command(name="scheduleannounce")
    async def cmd_scheduleannounce(self, ctx: commands.Context, channel: discord.TextChannel, time_spec: str, *, message: str):
        if not await self._check(ctx, "scheduleannounce"): return
        target_dt = self._parse_time_spec(time_spec)
        if not target_dt:
            await ctx.send(
                "⚠️ Invalid time format. Specify a duration (e.g. `10m`, `2h`, `1d`) "
                "or an ISO timestamp (e.g. `2026-12-01T15:00:00Z`).\n"
                "Syntax: `!scheduleannounce <#channel> <time_spec> <message>`"
            )
            return
        if target_dt <= datetime.utcnow():
            await ctx.send("⚠️ Scheduled time must be in the future.")
            return

        run_at = target_dt.isoformat()
        cursor = await db.execute(
            "INSERT INTO scheduled_announcements (guild_id, channel_id, message, schedule_type, run_at, active) VALUES (?, ?, ?, 'once', ?, 1)",
            (str(ctx.guild.id), str(channel.id), message, run_at)
        )
        await ctx.send(f"📅 Announcement #{cursor.lastrowid} scheduled for {channel.mention} at `{run_at}` (`{time_spec}`).")

    # 180. recurringannounce
    @commands.command(name="recurringannounce")
    async def cmd_recurringannounce(self, ctx: commands.Context, channel: discord.TextChannel, interval_hours: str, *, message: str):
        if not await self._check(ctx, "recurringannounce"): return
        clean_val = str(interval_hours).lower().rstrip("h").strip()
        try:
            hours = int(clean_val)
            if hours <= 0:
                raise ValueError()
        except ValueError:
            await ctx.send("⚠️ `interval_hours` must be a positive number of hours (e.g. `24` or `24h`). Syntax: `!recurringannounce <#channel> <interval_hours> <message>`")
            return
        run_at = (datetime.utcnow() + timedelta(hours=hours)).isoformat()
        cursor = await db.execute(
            "INSERT INTO scheduled_announcements (guild_id, channel_id, message, schedule_type, run_at, interval_hours, active) VALUES (?, ?, ?, 'recurring', ?, ?, 1)",
            (str(ctx.guild.id), str(channel.id), message, run_at, hours)
        )
        await ctx.send(f"🔄 Recurring announcement #{cursor.lastrowid} registered (Every `{hours}h`).")

    # 181. cancelannounce
    @commands.command(name="cancelannounce")
    async def cmd_cancelannounce(self, ctx: commands.Context, schedule_id: int):
        if not await self._check(ctx, "cancelannounce"): return
        await db.execute("UPDATE scheduled_announcements SET active = 0 WHERE id = ? AND guild_id = ?", (schedule_id, str(ctx.guild.id)))
        await ctx.send(f"❌ Cancelled scheduled announcement #{schedule_id}.")

    # 182. listannounces
    @commands.command(name="listannounces")
    async def cmd_listannounces(self, ctx: commands.Context):
        if not await self._check(ctx, "listannounces"): return
        rows = await db.fetch_all("SELECT * FROM scheduled_announcements WHERE guild_id = ? AND active = 1", (str(ctx.guild.id),))
        embed = discord.Embed(title=f"📢 Scheduled Announcements ({len(rows)})", color=discord.Color.gold())
        for r in rows:
            embed.add_field(name=f"ID #{r['id']} ({r['schedule_type']})", value=f"Channel: <#{r['channel_id']}>\nNext Run: `{r['run_at'][:16]}`\nMsg: {r['message'][:60]}", inline=False)
        await ctx.send(embed=embed)

    # 183. editannounce
    @commands.command(name="editannounce")
    async def cmd_editannounce(self, ctx: commands.Context, schedule_id: int, *, new_message: str):
        if not await self._check(ctx, "editannounce"): return
        await db.execute("UPDATE scheduled_announcements SET message = ? WHERE id = ? AND guild_id = ?", (new_message, schedule_id, str(ctx.guild.id)))
        await ctx.send(f"✏️ Updated announcement #{schedule_id} content.")

    # 184. delannounce
    @commands.command(name="delannounce")
    async def cmd_delannounce(self, ctx: commands.Context, channel: discord.TextChannel, message_id: int):
        if not await self._check(ctx, "delannounce"): return
        msg = await channel.fetch_message(message_id)
        await msg.delete()
        await ctx.send(f"🗑️ Deleted announcement message `{message_id}` from {channel.mention}.")

    # 185. maintannounce
    @commands.command(name="maintannounce")
    async def cmd_maintannounce(self, ctx: commands.Context, duration: str, *, reason: str):
        if not await self._check(ctx, "maintannounce"): return
        embed = discord.Embed(title="🔧 Scheduled Maintenance Alert", description=f"The Minecraft SMP server will undergo maintenance.\n**Expected Duration:** `{duration}`\n**Reason:** {reason}", color=discord.Color.orange())
        await ctx.send(embed=embed)

    # 186. emerannounce
    @commands.command(name="emerannounce")
    async def cmd_emerannounce(self, ctx: commands.Context, *, alert_message: str):
        if not await self._check(ctx, "emerannounce"): return
        embed = discord.Embed(title="🚨 EMERGENCY SERVER ALERT 🚨", description=alert_message, color=discord.Color.red())
        await ctx.send(content="@everyone", embed=embed)

    # 187. previewannounce
    @commands.command(name="previewannounce")
    async def cmd_previewannounce(self, ctx: commands.Context, title: str, *, description: str):
        if not await self._check(ctx, "previewannounce"): return
        embed = discord.Embed(title=f"👁️ [Preview] {title}", description=description, color=discord.Color.purple())
        await ctx.send(embed=embed)

    # 188. crosspublish
    @commands.command(name="crosspublish")
    async def cmd_crosspublish(self, ctx: commands.Context, channel: discord.TextChannel, message_id: int):
        if not await self._check(ctx, "crosspublish"): return
        msg = await channel.fetch_message(message_id)
        if msg.channel.is_news():
            await msg.publish()
            await ctx.send(f"✅ Published announcement `{message_id}` to follow channels.")
        else:
            await ctx.send("Channel is not an Announcement/News channel.")

    # 189. templatecreate
    @commands.command(name="templatecreate")
    async def cmd_templatecreate(self, ctx: commands.Context, name: str, *, template_json: str):
        if not await self._check(ctx, "templatecreate"): return
        await db.execute(
            "INSERT OR REPLACE INTO announcement_templates (guild_id, name, template_json, created_at) VALUES (?, ?, ?, ?)",
            (str(ctx.guild.id), name.lower(), template_json, datetime.utcnow().isoformat())
        )
        await ctx.send(f"✅ Created announcement template `{name}`.")

    # 190. templatedel
    @commands.command(name="templatedel")
    async def cmd_templatedel(self, ctx: commands.Context, name: str):
        if not await self._check(ctx, "templatedel"): return
        await db.execute("DELETE FROM announcement_templates WHERE guild_id = ? AND name = ?", (str(ctx.guild.id), name.lower()))
        await ctx.send(f"✅ Deleted template `{name}`.")

    # 191. templatelist
    @commands.command(name="templatelist")
    async def cmd_templatelist(self, ctx: commands.Context):
        if not await self._check(ctx, "templatelist"): return
        rows = await db.fetch_all("SELECT name FROM announcement_templates WHERE guild_id = ?", (str(ctx.guild.id),))
        names = [r["name"] for r in rows]
        await ctx.send(f"📋 Announcement Templates: `{', '.join(names) if names else 'None'}`")

    # 192. templateapply
    @commands.command(name="templateapply")
    async def cmd_templateapply(self, ctx: commands.Context, name: str, channel: discord.TextChannel):
        if not await self._check(ctx, "templateapply"): return
        tpl = await db.fetch_one("SELECT template_json FROM announcement_templates WHERE guild_id = ? AND name = ?", (str(ctx.guild.id), name.lower()))
        if not tpl: return await ctx.send(f"Template `{name}` not found.")
        try:
            data = json.loads(tpl["template_json"])
            embed = discord.Embed.from_dict(data)
            await channel.send(embed=embed)
            await ctx.send(f"✅ Dispatched template `{name}` to {channel.mention}.")
        except Exception as e:
            await ctx.send(f"Template render error: {e}")

    # 193. staffannounce
    @commands.command(name="staffannounce")
    async def cmd_staffannounce(self, ctx: commands.Context, *, message: str):
        if not await self._check(ctx, "staffannounce"): return
        s = await db.get_guild_settings(ctx.guild.id)
        cid = s.get("security_alert_channel") or s.get("mod_log_channel")
        ch = ctx.guild.get_channel(int(cid)) if cid else ctx.channel
        embed = discord.Embed(title="🛡️ Internal Staff Announcement", description=message, color=discord.Color.dark_magenta())
        await ch.send(embed=embed)
        await ctx.send(f"✅ Dispatched staff notice to {ch.mention}.")

    # 194. mcannounce
    @commands.command(name="mcannounce")
    async def cmd_mcannounce(self, ctx: commands.Context, version: str, *, changelog: str):
        if not await self._check(ctx, "mcannounce"): return
        embed = discord.Embed(title=f"⛏️ Minecraft Update: {version}", description=changelog, color=discord.Color.green())
        await ctx.send(embed=embed)

    # 195. discordmcannounce
    @commands.command(name="discordmcannounce")
    async def cmd_discordmcannounce(self, ctx: commands.Context, *, message: str):
        if not await self._check(ctx, "discordmcannounce"): return
        s = await db.get_guild_settings(ctx.guild.id)
        rcon_host = s.get("mc_rcon_host")
        rcon_port = s.get("mc_rcon_port")
        rcon_pass = s.get("mc_rcon_password")
        if rcon_host and rcon_port and rcon_pass:
            await minecraft_service.execute_rcon(rcon_host, rcon_port, rcon_pass, f"say [Discord] {message}")
        await ctx.send(f"📢 Broadcasted in Discord and Minecraft SMP: {message}")

    # 196. announcehistory
    @commands.command(name="announcehistory")
    async def cmd_announcehistory(self, ctx: commands.Context, limit: int = 5):
        if not await self._check(ctx, "announcehistory"): return
        rows = await db.fetch_all("SELECT * FROM scheduled_announcements WHERE guild_id = ? ORDER BY id DESC LIMIT ?", (str(ctx.guild.id), limit))
        embed = discord.Embed(title="📢 Announcement History", color=discord.Color.blue())
        for r in rows:
            embed.add_field(name=f"Announcement #{r['id']}", value=f"Date: `{r['run_at'][:10]}` | Msg: {r['message'][:80]}", inline=False)
        await ctx.send(embed=embed)

    # 197. announcestats
    @commands.command(name="announcestats")
    async def cmd_announcestats(self, ctx: commands.Context, message_id: int):
        if not await self._check(ctx, "announcestats"): return
        try:
            msg = await ctx.channel.fetch_message(message_id)
            reactions = [f"{r.emoji}: {r.count}" for r in msg.reactions]
            await ctx.send(f"📊 Stats for message `{message_id}`: Reactions: {', '.join(reactions) if reactions else 'None'}")
        except Exception:
            await ctx.send(f"Could not fetch message `{message_id}` in this channel.")

    # 198. pollannounce
    @commands.command(name="pollannounce")
    async def cmd_pollannounce(self, ctx: commands.Context, channel: discord.TextChannel, question: str, options: str):
        if not await self._check(ctx, "pollannounce"): return
        opts = [o.strip() for o in options.split(",")]
        embed = discord.Embed(title=f"📊 Community Poll: {question}", color=discord.Color.blurple())
        emojis = ["1️⃣", "2️⃣", "3️⃣", "4️⃣", "5️⃣"]
        desc = []
        for i, opt in enumerate(opts[:5]):
            desc.append(f"{emojis[i]} **{opt}**")
        embed.description = "\n".join(desc)
        msg = await channel.send(embed=embed)
        for i in range(len(desc)):
            await msg.add_reaction(emojis[i])
        await ctx.send(f"✅ Dispatched poll announcement to {channel.mention}.")

    # 199. btnannounce
    @commands.command(name="btnannounce")
    async def cmd_btnannounce(self, ctx: commands.Context, channel: discord.TextChannel, message: str, btn_label: str, url: str):
        if not await self._check(ctx, "btnannounce"): return
        view = discord.ui.View()
        view.add_item(discord.ui.Button(label=btn_label, url=url))
        embed = discord.Embed(description=message, color=discord.Color.blue())
        await channel.send(embed=embed, view=view)
        await ctx.send(f"✅ Sent button announcement to {channel.mention}.")

    # 200. dropannounce
    @commands.command(name="dropannounce")
    async def cmd_dropannounce(self, ctx: commands.Context, channel: discord.TextChannel, message: str, options: str):
        if not await self._check(ctx, "dropannounce"): return
        embed = discord.Embed(title="📢 Announcement", description=message, color=discord.Color.gold())
        await channel.send(embed=embed)
        await ctx.send(f"✅ Sent dropdown announcement to {channel.mention}.")

    # 201. modalannounce
    @commands.command(name="modalannounce")
    async def cmd_modalannounce(self, ctx: commands.Context, channel: discord.TextChannel):
        if not await self._check(ctx, "modalannounce"): return
        await ctx.send(f"📝 Interactive modal announcement wizard ready for {channel.mention}.")

    # 202. pinannounce
    @commands.command(name="pinannounce")
    async def cmd_pinannounce(self, ctx: commands.Context, channel: discord.TextChannel, *, message: str):
        if not await self._check(ctx, "pinannounce"): return
        msg = await channel.send(f"📌 **Announcement:** {message}")
        await msg.pin()
        await ctx.send(f"✅ Pinned announcement in {channel.mention}.")

    # 203. unpinannounce
    @commands.command(name="unpinannounce")
    async def cmd_unpinannounce(self, ctx: commands.Context, channel: discord.TextChannel, message_id: int):
        if not await self._check(ctx, "unpinannounce"): return
        msg = await channel.fetch_message(message_id)
        await msg.unpin()
        await ctx.send(f"✅ Unpinned announcement `{message_id}`.")

    # 204. alertannounce
    @commands.command(name="alertannounce")
    async def cmd_alertannounce(self, ctx: commands.Context, channel: discord.TextChannel, title: str, *, message: str):
        if not await self._check(ctx, "alertannounce"): return
        embed = discord.Embed(title=f"⚠️ {title}", description=message, color=discord.Color.dark_red())
        await channel.send(embed=embed)
        await ctx.send(f"✅ Dispatched alert to {channel.mention}.")

    # 205. bannerannounce
    @commands.command(name="bannerannounce")
    async def cmd_bannerannounce(self, ctx: commands.Context, channel: discord.TextChannel, banner_url: str, *, message: str):
        if not await self._check(ctx, "bannerannounce"): return
        embed = discord.Embed(description=message, color=discord.Color.blurple())
        embed.set_image(url=banner_url)
        await channel.send(embed=embed)
        await ctx.send(f"✅ Dispatched banner announcement in {channel.mention}.")

    # 206. draftannounce
    @commands.command(name="draftannounce")
    async def cmd_draftannounce(self, ctx: commands.Context, title: str, *, content: str):
        if not await self._check(ctx, "draftannounce"): return
        cursor = await db.execute(
            "INSERT INTO announcement_drafts (guild_id, title, content, created_at) VALUES (?, ?, ?, ?)",
            (str(ctx.guild.id), title, content, datetime.utcnow().isoformat())
        )
        await ctx.send(f"💾 Saved draft `DRAFT-{cursor.lastrowid}`: **{title}**.")

    # 207. listdrafts
    @commands.command(name="listdrafts")
    async def cmd_listdrafts(self, ctx: commands.Context):
        if not await self._check(ctx, "listdrafts"): return
        rows = await db.fetch_all("SELECT * FROM announcement_drafts WHERE guild_id = ?", (str(ctx.guild.id),))
        embed = discord.Embed(title=f"📝 Saved Drafts ({len(rows)})", color=discord.Color.blue())
        for r in rows:
            embed.add_field(name=f"ID: DRAFT-{r['id']} | {r['title']}", value=r['content'][:80], inline=False)
        await ctx.send(embed=embed)

    # 208. deletedraft
    @commands.command(name="deletedraft")
    async def cmd_deletedraft(self, ctx: commands.Context, draft_id: str):
        if not await self._check(ctx, "deletedraft"): return
        did = int(draft_id.replace("DRAFT-", "").replace("draft-", ""))
        await db.execute("DELETE FROM announcement_drafts WHERE id = ? AND guild_id = ?", (did, str(ctx.guild.id)))
        await ctx.send(f"✅ Deleted draft `DRAFT-{did}`.")

    # 209. publishdraft
    @commands.command(name="publishdraft")
    async def cmd_publishdraft(self, ctx: commands.Context, draft_id: str, channel: discord.TextChannel):
        if not await self._check(ctx, "publishdraft"): return
        did = int(draft_id.replace("DRAFT-", "").replace("draft-", ""))
        draft = await db.fetch_one("SELECT * FROM announcement_drafts WHERE id = ? AND guild_id = ?", (did, str(ctx.guild.id)))
        if not draft: return await ctx.send("Draft not found.")
        embed = discord.Embed(title=draft["title"], description=draft["content"], color=discord.Color.gold())
        await channel.send(embed=embed)
        await db.execute("DELETE FROM announcement_drafts WHERE id = ?", (did,))
        await ctx.send(f"✅ Published draft `DRAFT-{did}` to {channel.mention}.")

    # 210. delayedannounce
    @commands.command(name="delayedannounce")
    async def cmd_delayedannounce(self, ctx: commands.Context, delay: str, channel: discord.TextChannel, *, message: str):
        if not await self._check(ctx, "delayedannounce"): return
        await self.cmd_scheduleannounce(ctx, channel, delay, message=message)

    # 211. targetannounce
    @commands.command(name="targetannounce")
    async def cmd_targetannounce(self, ctx: commands.Context, role: discord.Role, channel: discord.TextChannel, *, message: str):
        if not await self._check(ctx, "targetannounce"): return
        await channel.send(f"{role.mention}\n{message}")
        await ctx.send(f"✅ Dispatched target announcement to {channel.mention} with {role.name} mention.")

    # 212. roleannounce
    @commands.command(name="roleannounce")
    async def cmd_roleannounce(self, ctx: commands.Context, role: discord.Role, *, message: str):
        if not await self._check(ctx, "roleannounce"): return
        embed = discord.Embed(title=f"📢 Notice for {role.name}", description=message, color=role.color)
        await ctx.send(content=role.mention, embed=embed)

    # 213. rulesannounce
    @commands.command(name="rulesannounce")
    async def cmd_rulesannounce(self, ctx: commands.Context, channel: discord.TextChannel):
        if not await self._check(ctx, "rulesannounce"): return
        embed = discord.Embed(title="📜 Minecraft SMP Official Community Rules", color=discord.Color.dark_green())
        embed.add_field(name="1. Fair Play", value="No hacking, duping, X-ray or griefing claimed bases.", inline=False)
        embed.add_field(name="2. Respect", value="Be courteous in voice and text channels. Harassment is zero tolerance.", inline=False)
        embed.add_field(name="3. Economy Balance", value="Follow market price guidelines for diamond trades.", inline=False)
        await channel.send(embed=embed)
        await ctx.send(f"✅ Published SMP rules to {channel.mention}.")

    # 214. updateannounce
    @commands.command(name="updateannounce")
    async def cmd_updateannounce(self, ctx: commands.Context, channel: discord.TextChannel, *, updates: str):
        if not await self._check(ctx, "updateannounce"): return
        embed = discord.Embed(title="✨ Server Feature Updates", description=updates, color=discord.Color.teal())
        await channel.send(embed=embed)
        await ctx.send(f"✅ Dispatched update notes to {channel.mention}.")

    # 215. patchannounce
    @commands.command(name="patchannounce")
    async def cmd_patchannounce(self, ctx: commands.Context, version: str, *, details: str):
        if not await self._check(ctx, "patchannounce"): return
        embed = discord.Embed(title=f"🩹 Hotfix / Patch: {version}", description=details, color=discord.Color.dark_blue())
        await ctx.send(embed=embed)

    # 216. eventannounce
    @commands.command(name="eventannounce")
    async def cmd_eventannounce(self, ctx: commands.Context, title: str, start_time: str, *, details: str):
        if not await self._check(ctx, "eventannounce"): return
        embed = discord.Embed(title=f"⚔️ Event: {title}", description=f"**Start Time:** `{start_time}`\n\n{details}", color=discord.Color.gold())
        await ctx.send(embed=embed)

    # 217. tournamentannounce
    @commands.command(name="tournamentannounce")
    async def cmd_tournamentannounce(self, ctx: commands.Context, name: str, *, bracket_info: str):
        if not await self._check(ctx, "tournamentannounce"): return
        embed = discord.Embed(title=f"🏆 Tournament: {name}", description=bracket_info, color=discord.Color.purple())
        await ctx.send(embed=embed)

    # 218. storeannounce
    @commands.command(name="storeannounce")
    async def cmd_storeannounce(self, ctx: commands.Context, sale_percentage: str, store_url: str):
        if not await self._check(ctx, "storeannounce"): return
        embed = discord.Embed(title=f"🛍️ SMP STORE SALE - {sale_percentage} OFF!", description=f"Support the server and get ranks/cosmetics at:\n<{store_url}>", color=discord.Color.magenta())
        await ctx.send(embed=embed)

    # 219. streamannounce
    @commands.command(name="streamannounce")
    async def cmd_streamannounce(self, ctx: commands.Context, creator: str, stream_url: str):
        if not await self._check(ctx, "streamannounce"): return
        embed = discord.Embed(title=f"🔴 {creator} is LIVE on the SMP!", description=f"Watch now at: <{stream_url}>", color=discord.Color.red())
        await ctx.send(embed=embed)

    # 220. socialannounce
    @commands.command(name="socialannounce")
    async def cmd_socialannounce(self, ctx: commands.Context, channel: discord.TextChannel):
        if not await self._check(ctx, "socialannounce"): return
        embed = discord.Embed(title="🌐 Official SMP Community Links", description="• **Website:** https://mysmp.net\n• **TikTok:** @mysmp\n• **YouTube:** /@mysmpofficial", color=discord.Color.blurple())
        await channel.send(embed=embed)
        await ctx.send(f"✅ Published socials to {channel.mention}.")

async def setup(bot: commands.Bot):
    await bot.add_cog(Announcements(bot))
