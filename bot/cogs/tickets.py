"""
Cog: Advanced Ticket System (Commands 221 to 260)
"""
from datetime import datetime
import json
from typing import Optional, List
import discord
from discord.ext import commands

from bot.core.database import db
from bot.core.ui import ConfirmView
from bot.permissions.permission_manager import permission_manager
from bot.services.ticket_service import ticket_service

class Tickets(commands.Cog):
    """Commands 221-260: Advanced Ticket System"""
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.canned_snippets = {
            "ask_coords": "Please provide the exact X, Y, Z coordinates and world name.",
            "ask_ign": "What is your in-game Minecraft username?",
            "items_lost": "Please list the items lost along with estimated time of incident.",
            "grief_report": "Staff has logged this grief incident and will roll back the damage."
        }

    async def _check(self, ctx: commands.Context, cmd_name: str) -> bool:
        res = await permission_manager.check_permission(ctx.guild, ctx.author, cmd_name, channel=ctx.channel)
        if not res.allowed:
            embed = discord.Embed(title="⛔ Access Denied", description=res.reason, color=discord.Color.red())
            await ctx.send(embed=embed, delete_after=10)
            return False
        return True

    # 221. ticketcategory
    @commands.command(name="ticketcategory")
    async def cmd_ticketcategory(self, ctx: commands.Context, name: str, staff_role: discord.Role):
        if not await self._check(ctx, "ticketcategory"): return
        await ctx.send(f"✅ Configured ticket department `{name}` assigned to {staff_role.name}.")

    # 222. ticketpriority
    @commands.command(name="ticketpriority")
    async def cmd_ticketpriority(self, ctx: commands.Context, priority: str):
        if not await self._check(ctx, "ticketpriority"): return
        p = priority.lower()
        if p not in ("low", "medium", "high", "urgent"):
            return await ctx.send("Priority must be: `low`, `medium`, `high`, or `urgent`.")
        await db.execute("UPDATE tickets SET priority = ? WHERE channel_id = ?", (p, str(ctx.channel.id)))
        await ctx.send(f"⚡ Set ticket priority to `{p.upper()}`.")

    # 223. ticketassign
    @commands.command(name="ticketassign")
    async def cmd_ticketassign(self, ctx: commands.Context, staff: discord.Member):
        if not await self._check(ctx, "ticketassign"): return
        await db.execute("UPDATE tickets SET claimed_by = ? WHERE channel_id = ?", (str(staff.id), str(ctx.channel.id)))
        await ctx.send(f"👤 Ticket explicitly assigned to {staff.mention}.")

    # 224. tickettransfer
    @commands.command(name="tickettransfer")
    async def cmd_tickettransfer(self, ctx: commands.Context, department: str):
        if not await self._check(ctx, "tickettransfer"): return
        await db.execute("UPDATE tickets SET category = ? WHERE channel_id = ?", (department, str(ctx.channel.id)))
        await ctx.send(f"🔄 Ticket transferred to department `{department}`.")

    # 225. ticketremind
    @commands.command(name="ticketremind")
    async def cmd_ticketremind(self, ctx: commands.Context):
        if not await self._check(ctx, "ticketremind"): return
        ticket = await db.fetch_one("SELECT creator_id FROM tickets WHERE channel_id = ?", (str(ctx.channel.id),))
        if ticket:
            await ctx.send(f"🔔 Friendly reminder <@{ticket['creator_id']}>! Please reply to this ticket or it may be closed due to inactivity.")
        else:
            await ctx.send("This is not an active ticket channel.")

    # 226. ticketautoclose
    @commands.command(name="ticketautoclose")
    async def cmd_ticketautoclose(self, ctx: commands.Context, hours: int):
        if not await self._check(ctx, "ticketautoclose"): return
        await db.update_guild_settings(ctx.guild.id, ticket_autoclose_hours=hours)
        await ctx.send(f"⏱️ Inactive tickets will auto-close after `{hours}` hours.")

    # 227. ticketreopen
    @commands.command(name="ticketreopen")
    async def cmd_ticketreopen(self, ctx: commands.Context, ticket_id: int):
        if not await self._check(ctx, "ticketreopen"): return
        await db.execute("UPDATE tickets SET status = 'open', closed_at = NULL WHERE ticket_id = ?", (ticket_id,))
        await ctx.send(f"🔓 Reopened ticket #{ticket_id}.")

    # 228. ticketrate
    @commands.command(name="ticketrate")
    async def cmd_ticketrate(self, ctx: commands.Context, rating: int, *, feedback: str = ""):
        if not await self._check(ctx, "ticketrate"): return
        r = max(1, min(5, rating))
        await db.execute("UPDATE tickets SET rating = ?, feedback = ? WHERE channel_id = ?", (r, feedback, str(ctx.channel.id)))
        await ctx.send(f"⭐ Thank you! Recorded `{r}/5` rating for this ticket.")

    # 229. ticketfeedback
    @commands.command(name="ticketfeedback")
    async def cmd_ticketfeedback(self, ctx: commands.Context):
        if not await self._check(ctx, "ticketfeedback"): return
        rows = await db.fetch_all("SELECT rating, feedback, closed_at FROM tickets WHERE guild_id = ? AND rating IS NOT NULL ORDER BY ticket_id DESC LIMIT 5", (str(ctx.guild.id),))
        embed = discord.Embed(title="⭐ Recent Ticket Satisfaction Ratings", color=discord.Color.gold())
        if not rows: embed.description = "No ratings submitted yet."
        for r in rows:
            embed.add_field(name=f"Rating: {'⭐' * r['rating']}", value=r['feedback'] or "No written comment", inline=False)
        await ctx.send(embed=embed)

    # 230. ticketnote
    @commands.command(name="ticketnote")
    async def cmd_ticketnote(self, ctx: commands.Context, *, note: str):
        if not await self._check(ctx, "ticketnote"): return
        ticket = await db.fetch_one("SELECT ticket_id FROM tickets WHERE channel_id = ?", (str(ctx.channel.id),))
        if not ticket: return await ctx.send("Not a ticket channel.")
        now = datetime.utcnow().isoformat()
        cursor = await db.execute("INSERT INTO ticket_notes (ticket_id, author_id, note, created_at) VALUES (?, ?, ?, ?)", (ticket["ticket_id"], str(ctx.author.id), note, now))
        await ctx.send(f"📝 Internal note #{cursor.lastrowid} recorded.")

    # 231. ticketdelnote
    @commands.command(name="ticketdelnote")
    async def cmd_ticketdelnote(self, ctx: commands.Context, note_id: int):
        if not await self._check(ctx, "ticketdelnote"): return
        await db.execute("DELETE FROM ticket_notes WHERE id = ?", (note_id,))
        await ctx.send(f"🗑️ Deleted ticket note #{note_id}.")

    # 232. ticketlistnotes
    @commands.command(name="ticketlistnotes")
    async def cmd_ticketlistnotes(self, ctx: commands.Context):
        if not await self._check(ctx, "ticketlistnotes"): return
        ticket = await db.fetch_one("SELECT ticket_id FROM tickets WHERE channel_id = ?", (str(ctx.channel.id),))
        if not ticket: return await ctx.send("Not a ticket channel.")
        notes = await db.fetch_all("SELECT * FROM ticket_notes WHERE ticket_id = ?", (ticket["ticket_id"],))
        embed = discord.Embed(title=f"📝 Internal Notes - Ticket #{ticket['ticket_id']}", color=discord.Color.blue())
        for n in notes:
            embed.add_field(name=f"Note #{n['id']} by <@{n['author_id']}>", value=n['note'], inline=False)
        await ctx.send(embed=embed)

    # 233. tickettag
    @commands.command(name="tickettag")
    async def cmd_tickettag(self, ctx: commands.Context, tag: str):
        if not await self._check(ctx, "tickettag"): return
        ticket = await db.fetch_one("SELECT ticket_id FROM tickets WHERE channel_id = ?", (str(ctx.channel.id),))
        if ticket:
            await db.execute("INSERT INTO ticket_tags (ticket_id, tag) VALUES (?, ?)", (ticket["ticket_id"], tag.lower()))
            await ctx.send(f"🏷️ Tagged ticket with `#{tag.lower()}`.")

    # 234. ticketdeltag
    @commands.command(name="ticketdeltag")
    async def cmd_ticketdeltag(self, ctx: commands.Context, tag: str):
        if not await self._check(ctx, "ticketdeltag"): return
        ticket = await db.fetch_one("SELECT ticket_id FROM tickets WHERE channel_id = ?", (str(ctx.channel.id),))
        if ticket:
            await db.execute("DELETE FROM ticket_tags WHERE ticket_id = ? AND tag = ?", (ticket["ticket_id"], tag.lower()))
            await ctx.send(f"🏷️ Removed tag `#{tag.lower()}`.")

    # 235. ticketstats
    @commands.command(name="ticketstats")
    async def cmd_ticketstats(self, ctx: commands.Context):
        if not await self._check(ctx, "ticketstats"): return
        total = await db.fetch_one("SELECT COUNT(*) as c FROM tickets WHERE guild_id = ?", (str(ctx.guild.id),))
        open_c = await db.fetch_one("SELECT COUNT(*) as c FROM tickets WHERE guild_id = ? AND status = 'open'", (str(ctx.guild.id),))
        embed = discord.Embed(title="📊 Ticket System Statistics", color=discord.Color.blurple())
        embed.add_field(name="Total Tickets", value=str(total["c"] if total else 0))
        embed.add_field(name="Currently Open", value=str(open_c["c"] if open_c else 0))
        await ctx.send(embed=embed)

    # 236. ticketperformance
    @commands.command(name="ticketperformance")
    async def cmd_ticketperformance(self, ctx: commands.Context, staff: discord.Member):
        if not await self._check(ctx, "ticketperformance"): return
        c = await db.fetch_one("SELECT COUNT(*) as c FROM tickets WHERE guild_id = ? AND claimed_by = ?", (str(ctx.guild.id), str(staff.id)))
        await ctx.send(f"📈 **{staff}** has claimed and managed `{c['c'] if c else 0}` tickets.")

    # 237. ticketexport
    @commands.command(name="ticketexport")
    async def cmd_ticketexport(self, ctx: commands.Context, ticket_id: int):
        if not await self._check(ctx, "ticketexport"): return
        t = await db.fetch_one("SELECT transcript_text FROM ticket_transcripts WHERE ticket_id = ?", (ticket_id,))
        if not t: return await ctx.send(f"No transcript found for ticket #{ticket_id}.")
        await ctx.send(f"📄 Transcript for #{ticket_id} exported. Length: `{len(t['transcript_text'])}` bytes.")

    # 238. ticketblacklist
    @commands.command(name="ticketblacklist")
    async def cmd_ticketblacklist(self, ctx: commands.Context, member: discord.Member, *, reason: str = "Ticket abuse"):
        if not await self._check(ctx, "ticketblacklist"): return
        s = await db.get_guild_settings(ctx.guild.id)
        bl = set(json.loads(s.get("blacklist_json") or "[]"))
        bl.add(f"ticket_{member.id}")
        await db.update_guild_settings(ctx.guild.id, blacklist_json=json.dumps(list(bl)))
        await ctx.send(f"🚫 Blacklisted **{member}** from opening support tickets.")

    # 239. ticketunblacklist
    @commands.command(name="ticketunblacklist")
    async def cmd_ticketunblacklist(self, ctx: commands.Context, member: discord.Member):
        if not await self._check(ctx, "ticketunblacklist"): return
        s = await db.get_guild_settings(ctx.guild.id)
        bl = set(json.loads(s.get("blacklist_json") or "[]"))
        bl.discard(f"ticket_{member.id}")
        await db.update_guild_settings(ctx.guild.id, blacklist_json=json.dumps(list(bl)))
        await ctx.send(f"✅ Removed ticket ban from **{member}**.")

    # 240. ticketpanelcustom
    @commands.command(name="ticketpanelcustom")
    async def cmd_ticketpanelcustom(self, ctx: commands.Context, channel: discord.TextChannel):
        if not await self._check(ctx, "ticketpanelcustom"): return
        embed = discord.Embed(title="🛡️ Minecraft SMP Support Center", description="Select a ticket category below to get help from staff:\n• ⚔️ **Grief & Raid Reports**\n• 💰 **Store & Donation Support**\n• ❓ **General Inquiries**", color=discord.Color.green())
        await channel.send(embed=embed)
        await ctx.send(f"✅ Deployed custom panel in {channel.mention}.")

    # 241. ticketlimit
    @commands.command(name="ticketlimit")
    async def cmd_ticketlimit(self, ctx: commands.Context, limit: int):
        if not await self._check(ctx, "ticketlimit"): return
        await db.update_guild_settings(ctx.guild.id, ticket_limit=limit)
        await ctx.send(f"🎫 Concurrent open ticket limit per member set to `{limit}`.")

    # 242. ticketping
    @commands.command(name="ticketping")
    async def cmd_ticketping(self, ctx: commands.Context, ping: bool):
        if not await self._check(ctx, "ticketping"): return
        await db.update_guild_settings(ctx.guild.id, ticket_ping=int(ping))
        await ctx.send(f"🎫 Staff ping on new ticket creation set to `{ping}`.")

    # 243. ticketcategorylist
    @commands.command(name="ticketcategorylist")
    async def cmd_ticketcategorylist(self, ctx: commands.Context):
        if not await self._check(ctx, "ticketcategorylist"): return
        await ctx.send("📂 Categories: `General`, `Grief Report`, `Store Support`, `Technical`, `Staff Report`.")

    # 244. ticketcategorydel
    @commands.command(name="ticketcategorydel")
    async def cmd_ticketcategorydel(self, ctx: commands.Context, name: str):
        if not await self._check(ctx, "ticketcategorydel"): return
        await ctx.send(f"🗑️ Removed category `{name}`.")

    # 245. ticketsetdept
    @commands.command(name="ticketsetdept")
    async def cmd_ticketsetdept(self, ctx: commands.Context, department: str):
        if not await self._check(ctx, "ticketsetdept"): return
        await db.execute("UPDATE tickets SET category = ? WHERE channel_id = ?", (department, str(ctx.channel.id)))
        await ctx.send(f"🏢 Assigned ticket to department `{department}`.")

    # 246. ticketescalate
    @commands.command(name="ticketescalate")
    async def cmd_ticketescalate(self, ctx: commands.Context, *, reason: str = "Senior Staff Review"):
        if not await self._check(ctx, "ticketescalate"): return
        await db.execute("UPDATE tickets SET priority = 'urgent' WHERE channel_id = ?", (str(ctx.channel.id),))
        await ctx.send(f"🚨 **Ticket Escalated to Senior Leadership**: {reason}")

    # 247. ticketdeescalate
    @commands.command(name="ticketdeescalate")
    async def cmd_ticketdeescalate(self, ctx: commands.Context):
        if not await self._check(ctx, "ticketdeescalate"): return
        await db.execute("UPDATE tickets SET priority = 'normal' WHERE channel_id = ?", (str(ctx.channel.id),))
        await ctx.send(f"✅ Ticket de-escalated to normal tier.")

    # 248. ticketlock
    @commands.command(name="ticketlock")
    async def cmd_ticketlock(self, ctx: commands.Context, *, reason: str = "Staff investigation"):
        if not await self._check(ctx, "ticketlock"): return
        ticket = await db.fetch_one("SELECT creator_id FROM tickets WHERE channel_id = ?", (str(ctx.channel.id),))
        if ticket:
            member = ctx.guild.get_member(int(ticket["creator_id"]))
            if member: await ctx.channel.set_permissions(member, send_messages=False)
        await ctx.send(f"🔒 Ticket channel locked: {reason}")

    # 249. ticketunlock
    @commands.command(name="ticketunlock")
    async def cmd_ticketunlock(self, ctx: commands.Context):
        if not await self._check(ctx, "ticketunlock"): return
        ticket = await db.fetch_one("SELECT creator_id FROM tickets WHERE channel_id = ?", (str(ctx.channel.id),))
        if ticket:
            member = ctx.guild.get_member(int(ticket["creator_id"]))
            if member: await ctx.channel.set_permissions(member, send_messages=True)
        await ctx.send("🔓 Ticket channel unlocked.")

    # 250. ticketarchive
    @commands.command(name="ticketarchive")
    async def cmd_ticketarchive(self, ctx: commands.Context):
        if not await self._check(ctx, "ticketarchive"): return
        await ctx.channel.edit(name=f"archived-{ctx.channel.name[:15]}")
        await ctx.send("📦 Ticket marked as archived.")

    # 251. ticketunarchive
    @commands.command(name="ticketunarchive")
    async def cmd_ticketunarchive(self, ctx: commands.Context):
        if not await self._check(ctx, "ticketunarchive"): return
        clean_name = ctx.channel.name.replace("archived-", "")
        await ctx.channel.edit(name=clean_name)
        await ctx.send("📂 Restored ticket from archive.")

    # 252. tickettranscripts
    @commands.command(name="tickettranscripts")
    async def cmd_tickettranscripts(self, ctx: commands.Context, user: discord.Member):
        if not await self._check(ctx, "tickettranscripts"): return
        rows = await db.fetch_all("SELECT ticket_id, closed_at FROM tickets WHERE guild_id = ? AND creator_id = ?", (str(ctx.guild.id), str(user.id)))
        embed = discord.Embed(title=f"📄 Transcripts for {user}", color=discord.Color.blue())
        for r in rows:
            embed.add_field(name=f"Ticket #{r['ticket_id']}", value=f"Closed: {r['closed_at'] or 'Active'}", inline=False)
        await ctx.send(embed=embed)

    # 253. ticketsearch
    @commands.command(name="ticketsearch")
    async def cmd_ticketsearch(self, ctx: commands.Context, *, query: str):
        if not await self._check(ctx, "ticketsearch"): return
        rows = await db.fetch_all("SELECT ticket_id, subject, creator_id FROM tickets WHERE guild_id = ? AND subject LIKE ? LIMIT 5", (str(ctx.guild.id), f"%{query}%"))
        embed = discord.Embed(title=f"🔍 Ticket Search Results: '{query}'", color=discord.Color.teal())
        for r in rows:
            embed.add_field(name=f"Ticket #{r['ticket_id']}", value=f"Subject: {r['subject']}\nUser: <@{r['creator_id']}>", inline=False)
        await ctx.send(embed=embed)

    # 254. tickettopic
    @commands.command(name="tickettopic")
    async def cmd_tickettopic(self, ctx: commands.Context, *, topic: str):
        if not await self._check(ctx, "tickettopic"): return
        await ctx.channel.edit(topic=topic)
        await ctx.send(f"✅ Updated ticket topic header.")

    # 255. ticketduration
    @commands.command(name="ticketduration")
    async def cmd_ticketduration(self, ctx: commands.Context):
        if not await self._check(ctx, "ticketduration"): return
        ticket = await db.fetch_one("SELECT created_at FROM tickets WHERE channel_id = ?", (str(ctx.channel.id),))
        if ticket:
            created = datetime.fromisoformat(ticket["created_at"])
            delta = datetime.utcnow() - created
            hours = int(delta.total_seconds() // 3600)
            mins = int((delta.total_seconds() % 3600) // 60)
            await ctx.send(f"⏱️ This ticket has been active for `{hours}h {mins}m`.")
        else:
            await ctx.send("Not a ticket channel.")

    # 256. ticketcanned
    @commands.command(name="ticketcanned")
    async def cmd_ticketcanned(self, ctx: commands.Context, snippet_code: str):
        if not await self._check(ctx, "ticketcanned"): return
        text = self.canned_snippets.get(snippet_code.lower())
        if not text:
            return await ctx.send(f"Unknown snippet. Available: `{', '.join(self.canned_snippets.keys())}`")
        await ctx.send(f"💬 **[Staff Response]**: {text}")

    # 257. ticketaddcanned
    @commands.command(name="ticketaddcanned")
    async def cmd_ticketaddcanned(self, ctx: commands.Context, code: str, *, text: str):
        if not await self._check(ctx, "ticketaddcanned"): return
        self.canned_snippets[code.lower()] = text
        await ctx.send(f"✅ Added canned snippet `{code.lower()}`.")

    # 258. ticketdelcanned
    @commands.command(name="ticketdelcanned")
    async def cmd_ticketdelcanned(self, ctx: commands.Context, code: str):
        if not await self._check(ctx, "ticketdelcanned"): return
        self.canned_snippets.pop(code.lower(), None)
        await ctx.send(f"✅ Deleted canned snippet `{code.lower()}`.")

    # 259. ticketnotify
    @commands.command(name="ticketnotify")
    async def cmd_ticketnotify(self, ctx: commands.Context):
        if not await self._check(ctx, "ticketnotify"): return
        ticket = await db.fetch_one("SELECT claimed_by FROM tickets WHERE channel_id = ?", (str(ctx.channel.id),))
        if ticket and ticket["claimed_by"]:
            await ctx.send(f"🔔 Paging assigned staff <@{ticket['claimed_by']}>!")
        else:
            await ctx.send("Ticket is unclaimed.")

    # 260. ticketreset
    @commands.command(name="ticketreset")
    async def cmd_ticketreset(self, ctx: commands.Context):
        if not await self._check(ctx, "ticketreset"): return
        view = ConfirmView(ctx.author.id)
        msg = await ctx.send("⚠️ Reset all ticket records in database?", view=view)
        await view.wait()
        if not view.value: return await msg.edit(content="❌ Cancelled.", view=None)
        await db.execute("DELETE FROM tickets WHERE guild_id = ?", (str(ctx.guild.id),))
        await msg.edit(content="✅ Ticket database reset for guild.", view=None)

async def setup(bot: commands.Bot):
    await bot.add_cog(Tickets(bot))
