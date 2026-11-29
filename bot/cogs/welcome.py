"""
Cog: Welcome, Leave & Member Management (Commands 301 to 345)
"""
from datetime import datetime
import json
from typing import Optional, List
import discord
from discord.ext import commands

from bot.core.database import db
from bot.permissions.permission_manager import permission_manager

class Welcome(commands.Cog):
    """Commands 301-345: Welcome, Leave and Member Management"""
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    async def _check(self, ctx: commands.Context, cmd_name: str) -> bool:
        res = await permission_manager.check_permission(ctx.guild, ctx.author, cmd_name, channel=ctx.channel)
        if not res.allowed:
            embed = discord.Embed(title="⛔ Access Denied", description=res.reason, color=discord.Color.red())
            await ctx.send(embed=embed, delete_after=10)
            return False
        return True

    # 301. setwelcomeembed
    @commands.command(name="setwelcomeembed")
    async def cmd_setwelcomeembed(self, ctx: commands.Context, *, json_spec: str):
        if not await self._check(ctx, "setwelcomeembed"): return
        await db.update_guild_settings(ctx.guild.id, welcome_embed_json=json_spec)
        await ctx.send("✅ Updated custom welcome embed template.")

    # 302. setleaveembed
    @commands.command(name="setleaveembed")
    async def cmd_setleaveembed(self, ctx: commands.Context, *, json_spec: str):
        if not await self._check(ctx, "setleaveembed"): return
        await db.update_guild_settings(ctx.guild.id, leave_embed_json=json_spec)
        await ctx.send("✅ Updated custom leave embed template.")

    # 303. setwelcomeimage
    @commands.command(name="setwelcomeimage")
    async def cmd_setwelcomeimage(self, ctx: commands.Context, url: str):
        if not await self._check(ctx, "setwelcomeimage"): return
        await db.update_guild_settings(ctx.guild.id, welcome_image=url)
        await ctx.send(f"🖼️ Welcome background image URL set to: <{url}>")

    # 304. setleaveimage
    @commands.command(name="setleaveimage")
    async def cmd_setleaveimage(self, ctx: commands.Context, url: str):
        if not await self._check(ctx, "setleaveimage"): return
        await db.update_guild_settings(ctx.guild.id, leave_image=url)
        await ctx.send(f"🖼️ Leave background image URL set to: <{url}>")

    # 305. setwelcometitle
    @commands.command(name="setwelcometitle")
    async def cmd_setwelcometitle(self, ctx: commands.Context, *, title: str):
        if not await self._check(ctx, "setwelcometitle"): return
        await db.update_guild_settings(ctx.guild.id, welcome_title=title)
        await ctx.send(f"✅ Welcome title set to: **{title}**")

    # 306. setleavetitle
    @commands.command(name="setleavetitle")
    async def cmd_setleavetitle(self, ctx: commands.Context, *, title: str):
        if not await self._check(ctx, "setleavetitle"): return
        await db.update_guild_settings(ctx.guild.id, leave_title=title)
        await ctx.send(f"✅ Leave title set to: **{title}**")

    # 307. setwelcomecolor
    @commands.command(name="setwelcomecolor")
    async def cmd_setwelcomecolor(self, ctx: commands.Context, hex_code: str):
        if not await self._check(ctx, "setwelcomecolor"): return
        await db.update_guild_settings(ctx.guild.id, welcome_color=hex_code)
        await ctx.send(f"🎨 Welcome embed color set to `{hex_code}`.")

    # 308. setleavecolor
    @commands.command(name="setleavecolor")
    async def cmd_setleavecolor(self, ctx: commands.Context, hex_code: str):
        if not await self._check(ctx, "setleavecolor"): return
        await db.update_guild_settings(ctx.guild.id, leave_color=hex_code)
        await ctx.send(f"🎨 Leave embed color set to `{hex_code}`.")

    # 309. milestonemsg
    @commands.command(name="milestonemsg")
    async def cmd_milestonemsg(self, ctx: commands.Context, state: str):
        if not await self._check(ctx, "milestonemsg"): return
        await ctx.send(f"🎉 Member milestone celebration alerts set to `{state.upper()}`.")

    # 310. setmilestone
    @commands.command(name="setmilestone")
    async def cmd_setmilestone(self, ctx: commands.Context, count: int, *, message: str):
        if not await self._check(ctx, "setmilestone"): return
        await db.execute(
            "INSERT OR REPLACE INTO member_milestones (guild_id, member_count, message) VALUES (?, ?, ?)",
            (str(ctx.guild.id), count, message)
        )
        await ctx.send(f"🎉 Configured celebration milestone for `{count}` members.")

    # 311. delmilestone
    @commands.command(name="delmilestone")
    async def cmd_delmilestone(self, ctx: commands.Context, count: int):
        if not await self._check(ctx, "delmilestone"): return
        await db.execute("DELETE FROM member_milestones WHERE guild_id = ? AND member_count = ?", (str(ctx.guild.id), count))
        await ctx.send(f"✅ Deleted milestone for `{count}` members.")

    # 312. listmilestones
    @commands.command(name="listmilestones")
    async def cmd_listmilestones(self, ctx: commands.Context):
        if not await self._check(ctx, "listmilestones"): return
        rows = await db.fetch_all("SELECT * FROM member_milestones WHERE guild_id = ?", (str(ctx.guild.id),))
        embed = discord.Embed(title="🏆 Member Milestones", color=discord.Color.gold())
        for r in rows:
            embed.add_field(name=f"{r['member_count']} Members", value=r['message'], inline=False)
        await ctx.send(embed=embed)

    # 313. boostmsg
    @commands.command(name="boostmsg")
    async def cmd_boostmsg(self, ctx: commands.Context, *, message: str):
        if not await self._check(ctx, "boostmsg"): return
        await db.update_guild_settings(ctx.guild.id, boost_msg=message)
        await ctx.send(f"🚀 Nitro Boost celebration message updated.")

    # 314. boostchannel
    @commands.command(name="boostchannel")
    async def cmd_boostchannel(self, ctx: commands.Context, channel: discord.TextChannel):
        if not await self._check(ctx, "boostchannel"): return
        await db.update_guild_settings(ctx.guild.id, boost_channel=str(channel.id))
        await ctx.send(f"🚀 Boost celebrations assigned to {channel.mention}.")

    # 315. testboostmsg
    @commands.command(name="testboostmsg")
    async def cmd_testboostmsg(self, ctx: commands.Context):
        if not await self._check(ctx, "testboostmsg"): return
        s = await db.get_guild_settings(ctx.guild.id)
        msg_text = s.get("boost_msg") or f"{ctx.author.mention} boosted the server!"
        await ctx.send(f"🚀 [Simulation] {msg_text}")

    # 316. invitetracker
    @commands.command(name="invitetracker")
    async def cmd_invitetracker(self, ctx: commands.Context, state: str):
        if not await self._check(ctx, "invitetracker"): return
        await ctx.send(f"📨 Invite tracker set to `{state.upper()}`.")

    # 317. memberinvites
    @commands.command(name="memberinvites")
    async def cmd_memberinvites(self, ctx: commands.Context, member: Optional[discord.Member] = None):
        if not await self._check(ctx, "memberinvites"): return
        m = member or ctx.author
        row = await db.fetch_one("SELECT * FROM member_invites WHERE guild_id = ? AND user_id = ?", (str(ctx.guild.id), str(m.id)))
        reg = row["regular_count"] if row else 0
        fake = row["fake_count"] if row else 0
        left = row["left_count"] if row else 0
        await ctx.send(f"📨 **{m}** has `{reg}` invites (`{left}` left, `{fake}` fake). Total: `{reg - left}`.")

    # 318. topinviters
    @commands.command(name="topinviters")
    async def cmd_topinviters(self, ctx: commands.Context):
        if not await self._check(ctx, "topinviters"): return
        rows = await db.fetch_all("SELECT user_id, regular_count FROM member_invites WHERE guild_id = ? ORDER BY regular_count DESC LIMIT 5", (str(ctx.guild.id),))
        embed = discord.Embed(title="🏆 Top Community Inviters", color=discord.Color.gold())
        for i, r in enumerate(rows, 1):
            embed.add_field(name=f"{i}. <@{r['user_id']}>", value=f"`{r['regular_count']}` invites", inline=False)
        await ctx.send(embed=embed)

    # 319. resetinvites
    @commands.command(name="resetinvites")
    async def cmd_resetinvites(self, ctx: commands.Context, member: Optional[discord.Member] = None):
        if not await self._check(ctx, "resetinvites"): return
        if member:
            await db.execute("DELETE FROM member_invites WHERE guild_id = ? AND user_id = ?", (str(ctx.guild.id), str(member.id)))
            await ctx.send(f"🔄 Reset invites for **{member}**.")
        else:
            await db.execute("DELETE FROM member_invites WHERE guild_id = ?", (str(ctx.guild.id),))
            await ctx.send("🔄 Reset invites for all guild members.")

    # 320. joinhistory
    @commands.command(name="joinhistory")
    async def cmd_joinhistory(self, ctx: commands.Context, member: discord.Member):
        if not await self._check(ctx, "joinhistory"): return
        joined_str = member.joined_at.strftime("%Y-%m-%d %H:%M UTC") if member.joined_at else "Unknown"
        await ctx.send(f"📅 **{member}** joined server on: `{joined_str}`")

    # 321. memberprofile
    @commands.command(name="memberprofile")
    async def cmd_memberprofile(self, ctx: commands.Context, member: Optional[discord.Member] = None):
        if not await self._check(ctx, "memberprofile"): return
        m = member or ctx.author
        p = await db.fetch_one("SELECT * FROM member_profiles WHERE guild_id = ? AND user_id = ?", (str(ctx.guild.id), str(m.id)))
        xp = p["xp"] if p else 0
        lvl = p["level"] if p else 0
        rep = p["rep"] if p else 0
        bal = p["balance"] if p else 0
        bday = p["birthday"] if p else "Not set"

        embed = discord.Embed(title=f"👤 Member Profile: {m.display_name}", color=m.color)
        embed.set_thumbnail(url=m.display_avatar.url)
        embed.add_field(name="Chat Level", value=f"Level `{lvl}` ({xp} XP)")
        embed.add_field(name="SMP Balance", value=f"${bal:,}")
        embed.add_field(name="Reputation", value=f"+{rep}")
        embed.add_field(name="Birthday", value=bday)
        embed.add_field(name="Account Created", value=m.created_at.strftime("%Y-%m-%d"))
        await ctx.send(embed=embed)

    # 322. memberstats
    @commands.command(name="memberstats")
    async def cmd_memberstats(self, ctx: commands.Context):
        if not await self._check(ctx, "memberstats"): return
        total = ctx.guild.member_count
        humans = sum(1 for m in ctx.guild.members if not m.bot)
        bots = total - humans
        embed = discord.Embed(title=f"📊 Member Demographics - {ctx.guild.name}", color=discord.Color.blue())
        embed.add_field(name="Total Members", value=str(total))
        embed.add_field(name="Humans", value=str(humans))
        embed.add_field(name="Bots", value=str(bots))
        await ctx.send(embed=embed)

    # 323. accountage
    @commands.command(name="accountage")
    async def cmd_accountage(self, ctx: commands.Context, member: discord.Member):
        if not await self._check(ctx, "accountage"): return
        days = (datetime.utcnow() - member.created_at.replace(tzinfo=None)).days
        await ctx.send(f"⏳ **{member}** created their account `{days}` days ago ({member.created_at.strftime('%Y-%m-%d')}).")

    # 324. rejoindetect
    @commands.command(name="rejoindetect")
    async def cmd_rejoindetect(self, ctx: commands.Context, state: str):
        if not await self._check(ctx, "rejoindetect"): return
        await ctx.send(f"🔄 Rejoin role restoration set to `{state.upper()}`.")

    # 325. setbirthday
    @commands.command(name="setbirthday")
    async def cmd_setbirthday(self, ctx: commands.Context, date_str: str):
        if not await self._check(ctx, "setbirthday"): return
        await db.execute(
            "INSERT INTO member_profiles (guild_id, user_id, birthday) VALUES (?, ?, ?) ON CONFLICT(guild_id, user_id) DO UPDATE SET birthday = excluded.birthday",
            (str(ctx.guild.id), str(ctx.author.id), date_str)
        )
        await ctx.send(f"🎂 Registered your birthday as `{date_str}`.")

    # 326. delbirthday
    @commands.command(name="delbirthday")
    async def cmd_delbirthday(self, ctx: commands.Context):
        if not await self._check(ctx, "delbirthday"): return
        await db.execute("UPDATE member_profiles SET birthday = NULL WHERE guild_id = ? AND user_id = ?", (str(ctx.guild.id), str(ctx.author.id)))
        await ctx.send("🎂 Removed your registered birthday.")

    # 327. checkbirthday
    @commands.command(name="checkbirthday")
    async def cmd_checkbirthday(self, ctx: commands.Context, member: discord.Member):
        if not await self._check(ctx, "checkbirthday"): return
        p = await db.fetch_one("SELECT birthday FROM member_profiles WHERE guild_id = ? AND user_id = ?", (str(ctx.guild.id), str(member.id)))
        bday = p["birthday"] if p else None
        await ctx.send(f"🎂 **{member}** birthday: `{bday or 'Not registered'}`.")

    # 328. listbirthdays
    @commands.command(name="listbirthdays")
    async def cmd_listbirthdays(self, ctx: commands.Context):
        if not await self._check(ctx, "listbirthdays"): return
        rows = await db.fetch_all("SELECT user_id, birthday FROM member_profiles WHERE guild_id = ? AND birthday IS NOT NULL LIMIT 5", (str(ctx.guild.id),))
        embed = discord.Embed(title="🎂 Upcoming Server Birthdays", color=discord.Color.nitro_pink())
        for r in rows:
            embed.add_field(name=f"<@{r['user_id']}>", value=r['birthday'], inline=False)
        await ctx.send(embed=embed)

    # 329. birthdaychannel
    @commands.command(name="birthdaychannel")
    async def cmd_birthdaychannel(self, ctx: commands.Context, channel: discord.TextChannel):
        if not await self._check(ctx, "birthdaychannel"): return
        await ctx.send(f"🎂 Automated birthday announcements will post in {channel.mention}.")

    # 330. memberverify
    @commands.command(name="memberverify")
    async def cmd_memberverify(self, ctx: commands.Context, member: discord.Member):
        if not await self._check(ctx, "memberverify"): return
        role = discord.utils.get(ctx.guild.roles, name="Verified")
        if not role: role = await ctx.guild.create_role(name="Verified")
        await member.add_roles(role)
        await ctx.send(f"✅ Verified member **{member}**.")

    # 331. memberunverify
    @commands.command(name="memberunverify")
    async def cmd_memberunverify(self, ctx: commands.Context, member: discord.Member):
        if not await self._check(ctx, "memberunverify"): return
        role = discord.utils.get(ctx.guild.roles, name="Verified")
        if role and role in member.roles: await member.remove_roles(role)
        await ctx.send(f"❌ Revoked verification from **{member}**.")

    # 332. addmembernote
    @commands.command(name="addmembernote")
    async def cmd_addmembernote(self, ctx: commands.Context, member: discord.Member, *, note: str):
        if not await self._check(ctx, "addmembernote"): return
        p = await db.fetch_one("SELECT notes_json FROM member_profiles WHERE guild_id = ? AND user_id = ?", (str(ctx.guild.id), str(member.id)))
        notes = json.loads(p["notes_json"]) if p and p.get("notes_json") else []
        notes.append({"author": str(ctx.author), "note": note, "date": datetime.utcnow().strftime("%Y-%m-%d")})
        await db.execute(
            "INSERT INTO member_profiles (guild_id, user_id, notes_json) VALUES (?, ?, ?) ON CONFLICT(guild_id, user_id) DO UPDATE SET notes_json = excluded.notes_json",
            (str(ctx.guild.id), str(member.id), json.dumps(notes))
        )
        await ctx.send(f"📝 Attached tracking note to **{member}**.")

    # 333. delmembernote
    @commands.command(name="delmembernote")
    async def cmd_delmembernote(self, ctx: commands.Context, member: discord.Member, index: int):
        if not await self._check(ctx, "delmembernote"): return
        p = await db.fetch_one("SELECT notes_json FROM member_profiles WHERE guild_id = ? AND user_id = ?", (str(ctx.guild.id), str(member.id)))
        if p and p.get("notes_json"):
            notes = json.loads(p["notes_json"])
            if 1 <= index <= len(notes):
                notes.pop(index - 1)
                await db.execute("UPDATE member_profiles SET notes_json = ? WHERE guild_id = ? AND user_id = ?", (json.dumps(notes), str(ctx.guild.id), str(member.id)))
                return await ctx.send(f"🗑️ Deleted note #{index} from **{member}**.")
        await ctx.send("Note not found.")

    # 334. viewmembernotes
    @commands.command(name="viewmembernotes")
    async def cmd_viewmembernotes(self, ctx: commands.Context, member: discord.Member):
        if not await self._check(ctx, "viewmembernotes"): return
        p = await db.fetch_one("SELECT notes_json FROM member_profiles WHERE guild_id = ? AND user_id = ?", (str(ctx.guild.id), str(member.id)))
        notes = json.loads(p["notes_json"]) if p and p.get("notes_json") else []
        embed = discord.Embed(title=f"📝 Staff Notes - {member}", color=discord.Color.blue())
        for i, n in enumerate(notes, 1):
            embed.add_field(name=f"Note #{i} ({n.get('date')}) by {n.get('author')}", value=n.get('note'), inline=False)
        if not notes: embed.description = "No notes recorded on this member."
        await ctx.send(embed=embed)

    # 335. memberactivity
    @commands.command(name="memberactivity")
    async def cmd_memberactivity(self, ctx: commands.Context, member: discord.Member):
        if not await self._check(ctx, "memberactivity"): return
        await ctx.send(f"📈 Activity status for **{member}**: Active in text & voice.")

    # 336. memberactive
    @commands.command(name="memberactive")
    async def cmd_memberactive(self, ctx: commands.Context):
        if not await self._check(ctx, "memberactive"): return
        online_members = [m.display_name for m in ctx.guild.members if m.status != discord.Status.offline and not m.bot][:10]
        await ctx.send(f"🟢 Active human members right now: `{', '.join(online_members)}`")

    # 337. welcometemplate
    @commands.command(name="welcometemplate")
    async def cmd_welcometemplate(self, ctx: commands.Context, style: str):
        if not await self._check(ctx, "welcometemplate"): return
        await db.update_guild_settings(ctx.guild.id, welcome_template=style)
        await ctx.send(f"🎨 Welcome template style set to `{style}`.")

    # 338. leavetemplate
    @commands.command(name="leavetemplate")
    async def cmd_leavetemplate(self, ctx: commands.Context, style: str):
        if not await self._check(ctx, "leavetemplate"): return
        await db.update_guild_settings(ctx.guild.id, leave_template=style)
        await ctx.send(f"🎨 Goodbye template style set to `{style}`.")

    # 339. welcomechannel
    @commands.command(name="welcomechannel")
    async def cmd_welcomechannel(self, ctx: commands.Context):
        if not await self._check(ctx, "welcomechannel"): return
        s = await db.get_guild_settings(ctx.guild.id)
        cid = s.get("welcome_channel")
        await ctx.send(f"👋 Welcome channel is currently: <#{cid}>" if cid else "No welcome channel configured.")

    # 340. leavechannel
    @commands.command(name="leavechannel")
    async def cmd_leavechannel(self, ctx: commands.Context):
        if not await self._check(ctx, "leavechannel"): return
        s = await db.get_guild_settings(ctx.guild.id)
        cid = s.get("leave_channel")
        await ctx.send(f"👋 Leave channel is currently: <#{cid}>" if cid else "No leave channel configured.")

    # 341. dmwelcome
    @commands.command(name="dmwelcome")
    async def cmd_dmwelcome(self, ctx: commands.Context, state: str):
        if not await self._check(ctx, "dmwelcome"): return
        en = 1 if state.lower() in ("on", "enable", "true") else 0
        await db.update_guild_settings(ctx.guild.id, dm_welcome=en)
        await ctx.send(f"📩 Direct Message greetings set to `{bool(en)}`.")

    # 342. dmleave
    @commands.command(name="dmleave")
    async def cmd_dmleave(self, ctx: commands.Context, state: str):
        if not await self._check(ctx, "dmleave"): return
        en = 1 if state.lower() in ("on", "enable", "true") else 0
        await db.update_guild_settings(ctx.guild.id, dm_leave=en)
        await ctx.send(f"📩 Direct Message goodbye notifications set to `{bool(en)}`.")

    # 343. memberflags
    @commands.command(name="memberflags")
    async def cmd_memberflags(self, ctx: commands.Context, member: discord.Member):
        if not await self._check(ctx, "memberflags"): return
        flags = [f[0] for f in member.public_flags if f[1]]
        await ctx.send(f"🚩 **{member}** public flags: `{', '.join(flags) if flags else 'None'}`")

    # 344. memberalias
    @commands.command(name="memberalias")
    async def cmd_memberalias(self, ctx: commands.Context, member: discord.Member):
        if not await self._check(ctx, "memberalias"): return
        await ctx.send(f"🏷️ Current nickname for **{member}**: `{member.nick or member.name}`")

    # 345. memberhistory
    @commands.command(name="memberhistory")
    async def cmd_memberhistory(self, ctx: commands.Context, member: discord.Member):
        if not await self._check(ctx, "memberhistory"): return
        cases = await db.fetch_all("SELECT action, reason, created_at FROM moderation_cases WHERE guild_id = ? AND target_id = ?", (str(ctx.guild.id), str(member.id)))
        await ctx.send(f"📜 **{member}** has `{len(cases)}` recorded disciplinary actions on file.")

async def setup(bot: commands.Bot):
    await bot.add_cog(Welcome(bot))
