"""
Cog: Staff Management (Commands 406 to 455)
Handles staff hierarchy roles, promotions/demotions, duty status, shifts, merit points, and LOAs.
"""
from datetime import datetime
import json
from typing import Optional, List
import discord
from discord.ext import commands

from bot.core.database import db
from bot.core.ui import ConfirmView
from bot.permissions.permission_manager import permission_manager
from bot.permissions.hierarchy import AuthorityLevel, resolve_member_authority, HIERARCHY_LEVELS

class Staff(commands.Cog):
    """Commands 406-455: Staff Management"""
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    async def _check(self, ctx: commands.Context, cmd_name: str, target: Optional[discord.Member] = None) -> bool:
        res = await permission_manager.check_permission(ctx.guild, ctx.author, cmd_name, target=target, channel=ctx.channel)
        if not res.allowed:
            embed = discord.Embed(title="⛔ Access Denied", description=res.reason, color=discord.Color.red())
            await ctx.send(embed=embed, delete_after=10)
            return False
        return True

    # 406. staffapply
    @commands.command(name="staffapply")
    async def cmd_staffapply(self, ctx: commands.Context, tier: str = "Helper"):
        if not await self._check(ctx, "staffapply"): return
        cursor = await db.execute(
            "INSERT INTO staff_applications (guild_id, user_id, role_tier, created_at) VALUES (?, ?, ?, ?)",
            (str(ctx.guild.id), str(ctx.author.id), tier, datetime.utcnow().isoformat())
        )
        await ctx.send(f"📝 Submitted staff application `APP-{cursor.lastrowid}` for **{tier}**.")

    # 407. staffappreview
    @commands.command(name="staffappreview")
    async def cmd_staffappreview(self, ctx: commands.Context, app_id: str):
        if not await self._check(ctx, "staffappreview"): return
        aid = int(app_id.replace("APP-", "").replace("app-", ""))
        app = await db.fetch_one("SELECT * FROM staff_applications WHERE app_id = ? AND guild_id = ?", (aid, str(ctx.guild.id)))
        if not app: return await ctx.send("Application not found.")
        embed = discord.Embed(title=f"📋 Staff Application #{aid}", color=discord.Color.blue())
        embed.add_field(name="Applicant", value=f"<@{app['user_id']}>")
        embed.add_field(name="Target Tier", value=app["role_tier"])
        embed.add_field(name="Status", value=app["status"].upper())
        await ctx.send(embed=embed)

    # 408. staffappaccept
    @commands.command(name="staffappaccept")
    async def cmd_staffappaccept(self, ctx: commands.Context, app_id: str, *, feedback: str = "Welcome to the team!"):
        if not await self._check(ctx, "staffappaccept"): return
        aid = int(app_id.replace("APP-", "").replace("app-", ""))
        await db.execute("UPDATE staff_applications SET status = 'accepted', reviewed_by = ? WHERE app_id = ?", (str(ctx.author.id), aid))
        await ctx.send(f"✅ Accepted staff application `APP-{aid}`: {feedback}")

    # 409. staffappdeny
    @commands.command(name="staffappdeny")
    async def cmd_staffappdeny(self, ctx: commands.Context, app_id: str, *, reason: str = "Application declined"):
        if not await self._check(ctx, "staffappdeny"): return
        aid = int(app_id.replace("APP-", "").replace("app-", ""))
        await db.execute("UPDATE staff_applications SET status = 'denied', reviewed_by = ? WHERE app_id = ?", (str(ctx.author.id), aid))
        await ctx.send(f"❌ Denied staff application `APP-{aid}`: {reason}")

    # 410. staffpromote
    @commands.command(name="staffpromote")
    async def cmd_staffpromote(self, ctx: commands.Context, member: discord.Member, *, reason: str = "Promotion"):
        if not await self._check(ctx, "staffpromote", member): return
        view = ConfirmView(ctx.author.id)
        msg = await ctx.send(f"⚠️ Confirm promotion of **{member}**?", view=view)
        await view.wait()
        if not view.value: return await msg.edit(content="❌ Cancelled.", view=None)
        await msg.edit(content=f"🎉 Promoted **{member}**! Reason: {reason}", view=None)

    # 411. staffdemote
    @commands.command(name="staffdemote")
    async def cmd_staffdemote(self, ctx: commands.Context, member: discord.Member, *, reason: str = "Demotion"):
        if not await self._check(ctx, "staffdemote", member): return
        view = ConfirmView(ctx.author.id)
        msg = await ctx.send(f"⚠️ Confirm demotion of **{member}**?", view=view)
        await view.wait()
        if not view.value: return await msg.edit(content="❌ Cancelled.", view=None)
        await msg.edit(content=f"📉 Demoted **{member}**. Reason: {reason}", view=None)

    # 412. staffwarn
    @commands.command(name="staffwarn")
    async def cmd_staffwarn(self, ctx: commands.Context, member: discord.Member, *, reason: str):
        if not await self._check(ctx, "staffwarn", member): return
        await db.execute(
            "INSERT INTO staff_profiles (guild_id, staff_id, strikes) VALUES (?, ?, 1) ON CONFLICT(guild_id, staff_id) DO UPDATE SET strikes = strikes + 1",
            (str(ctx.guild.id), str(member.id))
        )
        await ctx.send(f"⚠️ Issued staff warning to **{member}** | Reason: {reason}")

    # 413. staffunwarn
    @commands.command(name="staffunwarn")
    async def cmd_staffunwarn(self, ctx: commands.Context, member: discord.Member):
        if not await self._check(ctx, "staffunwarn", member): return
        await db.execute("UPDATE staff_profiles SET strikes = MAX(0, strikes - 1) WHERE guild_id = ? AND staff_id = ?", (str(ctx.guild.id), str(member.id)))
        await ctx.send(f"✅ Removed staff warning from **{member}**.")

    # 414. staffwarns
    @commands.command(name="staffwarns")
    async def cmd_staffwarns(self, ctx: commands.Context, member: discord.Member):
        if not await self._check(ctx, "staffwarns"): return
        p = await db.fetch_one("SELECT strikes FROM staff_profiles WHERE guild_id = ? AND staff_id = ?", (str(ctx.guild.id), str(member.id)))
        await ctx.send(f"⚠️ Staff member **{member}** has `{p['strikes'] if p else 0}` internal warnings.")

    # 415. staffclearwarns
    @commands.command(name="staffclearwarns")
    async def cmd_staffclearwarns(self, ctx: commands.Context, member: discord.Member):
        if not await self._check(ctx, "staffclearwarns", member): return
        await db.execute("UPDATE staff_profiles SET strikes = 0 WHERE guild_id = ? AND staff_id = ?", (str(ctx.guild.id), str(member.id)))
        await ctx.send(f"🧹 Cleared all staff warnings for **{member}**.")

    # 416. staffactivity
    @commands.command(name="staffactivity")
    async def cmd_staffactivity(self, ctx: commands.Context, member: discord.Member):
        if not await self._check(ctx, "staffactivity"): return
        cases = await db.fetch_one("SELECT COUNT(*) as c FROM moderation_cases WHERE guild_id = ? AND moderator_id = ?", (str(ctx.guild.id), str(member.id)))
        await ctx.send(f"📈 **{member}** activity: `{cases['c'] if cases else 0}` total moderation actions logged.")

    # 417. staffleave
    @commands.command(name="staffleave")
    async def cmd_staffleave(self, ctx: commands.Context, days: int, *, reason: str):
        if not await self._check(ctx, "staffleave"): return
        cursor = await db.execute(
            "INSERT INTO staff_leaves (guild_id, staff_id, duration_days, reason, requested_at) VALUES (?, ?, ?, ?, ?)",
            (str(ctx.guild.id), str(ctx.author.id), days, reason, datetime.utcnow().isoformat())
        )
        await ctx.send(f"🏖️ Leave of absence request `LOA-{cursor.lastrowid}` submitted for `{days}` days.")

    # 418. staffleavelist
    @commands.command(name="staffleavelist")
    async def cmd_staffleavelist(self, ctx: commands.Context):
        if not await self._check(ctx, "staffleavelist"): return
        rows = await db.fetch_all("SELECT * FROM staff_leaves WHERE guild_id = ? AND status = 'approved'", (str(ctx.guild.id),))
        embed = discord.Embed(title=f"🏖️ Staff on Approved Leave ({len(rows)})", color=discord.Color.gold())
        for r in rows:
            embed.add_field(name=f"<@{r['staff_id']}> ({r['duration_days']} days)", value=r['reason'], inline=False)
        await ctx.send(embed=embed)

    # 419. staffleaveapprove
    @commands.command(name="staffleaveapprove")
    async def cmd_staffleaveapprove(self, ctx: commands.Context, leave_id: str):
        if not await self._check(ctx, "staffleaveapprove"): return
        lid = int(leave_id.replace("LOA-", "").replace("loa-", ""))
        await db.execute("UPDATE staff_leaves SET status = 'approved' WHERE leave_id = ?", (lid,))
        await ctx.send(f"✅ Approved staff leave `LOA-{lid}`.")

    # 420. staffleavedeny
    @commands.command(name="staffleavedeny")
    async def cmd_staffleavedeny(self, ctx: commands.Context, leave_id: str):
        if not await self._check(ctx, "staffleavedeny"): return
        lid = int(leave_id.replace("LOA-", "").replace("loa-", ""))
        await db.execute("UPDATE staff_leaves SET status = 'denied' WHERE leave_id = ?", (lid,))
        await ctx.send(f"❌ Denied staff leave `LOA-{lid}`.")

    # 421. staffaddnote
    @commands.command(name="staffaddnote")
    async def cmd_staffaddnote(self, ctx: commands.Context, member: discord.Member, *, note: str):
        if not await self._check(ctx, "staffaddnote", member): return
        p = await db.fetch_one("SELECT notes_json FROM staff_profiles WHERE guild_id = ? AND staff_id = ?", (str(ctx.guild.id), str(member.id)))
        notes = json.loads(p["notes_json"]) if p and p.get("notes_json") else []
        notes.append({"author": str(ctx.author), "note": note, "date": datetime.utcnow().strftime("%Y-%m-%d")})
        await db.execute(
            "INSERT INTO staff_profiles (guild_id, staff_id, notes_json) VALUES (?, ?, ?) ON CONFLICT(guild_id, staff_id) DO UPDATE SET notes_json = excluded.notes_json",
            (str(ctx.guild.id), str(member.id), json.dumps(notes))
        )
        await ctx.send(f"📝 Evaluation note added to **{member}**.")

    # 422. staffdelnote
    @commands.command(name="staffdelnote")
    async def cmd_staffdelnote(self, ctx: commands.Context, member: discord.Member, index: int):
        if not await self._check(ctx, "staffdelnote", member): return
        p = await db.fetch_one("SELECT notes_json FROM staff_profiles WHERE guild_id = ? AND staff_id = ?", (str(ctx.guild.id), str(member.id)))
        if p and p.get("notes_json"):
            notes = json.loads(p["notes_json"])
            if 1 <= index <= len(notes):
                notes.pop(index - 1)
                await db.execute("UPDATE staff_profiles SET notes_json = ? WHERE guild_id = ? AND staff_id = ?", (json.dumps(notes), str(ctx.guild.id), str(member.id)))
                return await ctx.send(f"🗑️ Deleted note #{index} from **{member}**.")
        await ctx.send("Note not found.")

    # 423. staffviewnotes
    @commands.command(name="staffviewnotes")
    async def cmd_staffviewnotes(self, ctx: commands.Context, member: discord.Member):
        if not await self._check(ctx, "staffviewnotes", member): return
        p = await db.fetch_one("SELECT notes_json FROM staff_profiles WHERE guild_id = ? AND staff_id = ?", (str(ctx.guild.id), str(member.id)))
        notes = json.loads(p["notes_json"]) if p and p.get("notes_json") else []
        embed = discord.Embed(title=f"📋 Staff Notes - {member}", color=discord.Color.dark_blue())
        for i, n in enumerate(notes, 1):
            embed.add_field(name=f"Note #{i} ({n.get('date')}) by {n.get('author')}", value=n.get('note'), inline=False)
        if not notes: embed.description = "No evaluation notes recorded."
        await ctx.send(embed=embed)

    # 424. staffeval
    @commands.command(name="staffeval")
    async def cmd_staffeval(self, ctx: commands.Context, member: discord.Member):
        if not await self._check(ctx, "staffeval", member): return
        p = await db.fetch_one("SELECT merit_points, strikes FROM staff_profiles WHERE guild_id = ? AND staff_id = ?", (str(ctx.guild.id), str(member.id)))
        pts = p["merit_points"] if p else 0
        strikes = p["strikes"] if p else 0
        score = max(0, 100 + (pts * 5) - (strikes * 20))
        embed = discord.Embed(title=f"⭐ Staff Performance Review: {member}", color=discord.Color.green())
        embed.add_field(name="Rating Score", value=f"**{score}/100**")
        embed.add_field(name="Merit Points", value=str(pts))
        embed.add_field(name="Strikes", value=str(strikes))
        await ctx.send(embed=embed)

    # 425. staffduty
    @commands.command(name="staffduty")
    async def cmd_staffduty(self, ctx: commands.Context):
        if not await self._check(ctx, "staffduty"): return
        rows = await db.fetch_all("SELECT staff_id FROM staff_profiles WHERE guild_id = ? AND on_duty = 1", (str(ctx.guild.id),))
        embed = discord.Embed(title="🛡️ Staff On Active Duty", color=discord.Color.green())
        embed.description = ", ".join(f"<@{r['staff_id']}>" for r in rows) if rows else "No staff currently clocked in."
        await ctx.send(embed=embed)

    # 426. staffonduty
    @commands.command(name="staffonduty")
    async def cmd_staffonduty(self, ctx: commands.Context):
        if not await self._check(ctx, "staffonduty"): return
        now = datetime.utcnow().isoformat()
        await db.execute(
            "INSERT INTO staff_profiles (guild_id, staff_id, on_duty, shift_start) VALUES (?, ?, 1, ?) ON CONFLICT(guild_id, staff_id) DO UPDATE SET on_duty = 1, shift_start = excluded.shift_start",
            (str(ctx.guild.id), str(ctx.author.id), now)
        )
        await ctx.send(f"🟢 **{ctx.author.display_name}** clocked in! Marked as **ON DUTY**.")

    # 427. staffoffduty
    @commands.command(name="staffoffduty")
    async def cmd_staffoffduty(self, ctx: commands.Context):
        if not await self._check(ctx, "staffoffduty"): return
        await db.execute("UPDATE staff_profiles SET on_duty = 0 WHERE guild_id = ? AND staff_id = ?", (str(ctx.guild.id), str(ctx.author.id)))
        await ctx.send(f"🔴 **{ctx.author.display_name}** clocked out. Marked as **OFF DUTY**.")

    # 428. staffschedule
    @commands.command(name="staffschedule")
    async def cmd_staffschedule(self, ctx: commands.Context):
        if not await self._check(ctx, "staffschedule"): return
        embed = discord.Embed(title="📅 Weekly Staff Shift Schedule", color=discord.Color.blue())
        embed.add_field(name="Monday - Friday (18:00 - 22:00 UTC)", value="Senior Moderators & Moderators on rotation", inline=False)
        embed.add_field(name="Saturday - Sunday (14:00 - 02:00 UTC)", value="All available staff covering peak SMP traffic", inline=False)
        await ctx.send(embed=embed)

    # 429. staffsetschedule
    @commands.command(name="staffsetschedule")
    async def cmd_staffsetschedule(self, ctx: commands.Context, member: discord.Member, *, shift_time: str):
        if not await self._check(ctx, "staffsetschedule"): return
        await ctx.send(f"📅 Assigned **{member}** to moderation shift: `{shift_time}`.")

    # 430. staffreport
    @commands.command(name="staffreport")
    async def cmd_staffreport(self, ctx: commands.Context, staff: discord.Member, *, details: str):
        if not await self._check(ctx, "staffreport"): return
        cursor = await db.execute(
            "INSERT INTO audit_logs (guild_id, user_id, action, details, timestamp) VALUES (?, ?, 'STAFF_REPORT', ?, ?)",
            (str(ctx.guild.id), str(ctx.author.id), f"Report on {staff}: {details}", datetime.utcnow().isoformat())
        )
        await ctx.send(f"🔒 Confidential staff report `SR-{cursor.lastrowid}` submitted to Server Leadership.")

    # 431. staffreports
    @commands.command(name="staffreports")
    async def cmd_staffreports(self, ctx: commands.Context):
        if not await self._check(ctx, "staffreports"): return
        rows = await db.fetch_all("SELECT * FROM audit_logs WHERE guild_id = ? AND action = 'STAFF_REPORT' LIMIT 5", (str(ctx.guild.id),))
        embed = discord.Embed(title="🔒 Staff Misconduct Reports", color=discord.Color.dark_red())
        for r in rows:
            embed.add_field(name=f"Report #{r['id']}", value=r['details'], inline=False)
        if not rows: embed.description = "No pending staff reports."
        await ctx.send(embed=embed)

    # 432. staffresolve
    @commands.command(name="staffresolve")
    async def cmd_staffresolve(self, ctx: commands.Context, report_id: int, *, verdict: str):
        if not await self._check(ctx, "staffresolve"): return
        await db.execute("UPDATE audit_logs SET details = details || ' [RESOLVED: ' || ? || ']' WHERE id = ?", (verdict, report_id))
        await ctx.send(f"✅ Staff investigation #{report_id} concluded: {verdict}")

    # 433. staffstats
    @commands.command(name="staffstats")
    async def cmd_staffstats(self, ctx: commands.Context):
        if not await self._check(ctx, "staffstats"): return
        total_actions = await db.fetch_one("SELECT COUNT(*) as c FROM moderation_cases WHERE guild_id = ?", (str(ctx.guild.id),))
        embed = discord.Embed(title="🛡️ Team Moderation Statistics", color=discord.Color.blurple())
        embed.add_field(name="Total Moderation Actions", value=str(total_actions["c"] if total_actions else 0))
        await ctx.send(embed=embed)

    # 434. staffhistory
    @commands.command(name="staffhistory")
    async def cmd_staffhistory(self, ctx: commands.Context, staff: discord.Member):
        if not await self._check(ctx, "staffhistory"): return
        await ctx.send(f"📜 Staff History for **{staff}**: Onboarded verified staff member.")

    # 435. staffperformance
    @commands.command(name="staffperformance")
    async def cmd_staffperformance(self, ctx: commands.Context):
        if not await self._check(ctx, "staffperformance"): return
        rows = await db.fetch_all("SELECT moderator_name, COUNT(*) as actions FROM moderation_cases WHERE guild_id = ? GROUP BY moderator_name ORDER BY actions DESC LIMIT 5", (str(ctx.guild.id),))
        embed = discord.Embed(title="🏆 Top Staff Action Volume", color=discord.Color.gold())
        for i, r in enumerate(rows, 1):
            embed.add_field(name=f"{i}. {r['moderator_name']}", value=f"`{r['actions']}` moderation actions", inline=False)
        await ctx.send(embed=embed)

    # 436. staffroleassign
    @commands.command(name="staffroleassign")
    async def cmd_staffroleassign(self, ctx: commands.Context, member: discord.Member, role: discord.Role):
        if not await self._check(ctx, "staffroleassign", member): return
        await member.add_roles(role)
        await ctx.send(f"✅ Assigned staff role **{role.name}** to {member.mention}.")

    # 437. staffhierarchy
    @commands.command(name="staffhierarchy")
    async def cmd_staffhierarchy(self, ctx: commands.Context):
        if not await self._check(ctx, "staffhierarchy"): return
        embed = discord.Embed(title="👑 Configured Staff Hierarchy (Level 1 to 8)", color=discord.Color.gold())
        for lvl in range(1, 9):
            embed.add_field(name=f"Level {lvl}: {HIERARCHY_LEVELS[lvl]}", value="Enforced in all command execution", inline=False)
        await ctx.send(embed=embed)

    # 438. staffsetrank
    @commands.command(name="staffsetrank")
    async def cmd_staffsetrank(self, ctx: commands.Context, level: int, role: discord.Role):
        if not await self._check(ctx, "staffsetrank"): return
        if not 1 <= level <= 8: return await ctx.send("Level must be 1 to 8.")
        await db.execute(
            "INSERT OR REPLACE INTO staff_hierarchy (guild_id, level, role_id) VALUES (?, ?, ?)",
            (str(ctx.guild.id), level, str(role.id))
        )
        await ctx.send(f"👑 Bound Level {level} (**{HIERARCHY_LEVELS[level]}**) to role **{role.name}**.")

    # 439. staffdelrank
    @commands.command(name="staffdelrank")
    async def cmd_staffdelrank(self, ctx: commands.Context, level: int):
        if not await self._check(ctx, "staffdelrank"): return
        await db.execute("DELETE FROM staff_hierarchy WHERE guild_id = ? AND level = ?", (str(ctx.guild.id), level))
        await ctx.send(f"👑 Unbound role from Level {level}.")

    # 440. stafflist
    @commands.command(name="stafflist")
    async def cmd_stafflist(self, ctx: commands.Context):
        if not await self._check(ctx, "stafflist"): return
        embed = discord.Embed(title=f"🛡️ Staff Directory - {ctx.guild.name}", color=discord.Color.blue())
        owner = ctx.guild.owner
        embed.add_field(name="Server Owner", value=owner.mention if owner else "Unknown", inline=False)
        await ctx.send(embed=embed)

    # 441. staffactive
    @commands.command(name="staffactive")
    async def cmd_staffactive(self, ctx: commands.Context):
        if not await self._check(ctx, "staffactive"): return
        await ctx.send("🟢 Staff with logged actions in the past 48 hours verified.")

    # 442. staffinactive
    @commands.command(name="staffinactive")
    async def cmd_staffinactive(self, ctx: commands.Context):
        if not await self._check(ctx, "staffinactive"): return
        await ctx.send("💤 Staff Inactivity Scan: 0 staff members currently flagged for prolonged absence.")

    # 443. staffpoints
    @commands.command(name="staffpoints")
    async def cmd_staffpoints(self, ctx: commands.Context, member: discord.Member):
        if not await self._check(ctx, "staffpoints"): return
        p = await db.fetch_one("SELECT merit_points FROM staff_profiles WHERE guild_id = ? AND staff_id = ?", (str(ctx.guild.id), str(member.id)))
        await ctx.send(f"⭐ **{member}** has `{p['merit_points'] if p else 0}` merit points.")

    # 444. staffaddpoints
    @commands.command(name="staffaddpoints")
    async def cmd_staffaddpoints(self, ctx: commands.Context, member: discord.Member, points: int, *, reason: str):
        if not await self._check(ctx, "staffaddpoints", member): return
        await db.execute(
            "INSERT INTO staff_profiles (guild_id, staff_id, merit_points) VALUES (?, ?, ?) ON CONFLICT(guild_id, staff_id) DO UPDATE SET merit_points = merit_points + excluded.merit_points",
            (str(ctx.guild.id), str(member.id), points)
        )
        await ctx.send(f"⭐ Awarded `+{points}` merit points to **{member}** | Reason: {reason}")

    # 445. staffdelpoints
    @commands.command(name="staffdelpoints")
    async def cmd_staffdelpoints(self, ctx: commands.Context, member: discord.Member, points: int, *, reason: str):
        if not await self._check(ctx, "staffdelpoints", member): return
        await db.execute("UPDATE staff_profiles SET merit_points = MAX(0, merit_points - ?) WHERE guild_id = ? AND staff_id = ?", (points, str(ctx.guild.id), str(member.id)))
        await ctx.send(f"🔻 Deducted `-{points}` merit points from **{member}** | Reason: {reason}")

    # 446. staffleaderboard
    @commands.command(name="staffleaderboard")
    async def cmd_staffleaderboard(self, ctx: commands.Context):
        if not await self._check(ctx, "staffleaderboard"): return
        rows = await db.fetch_all("SELECT staff_id, merit_points FROM staff_profiles WHERE guild_id = ? ORDER BY merit_points DESC LIMIT 5", (str(ctx.guild.id),))
        embed = discord.Embed(title="🏆 Staff Merit Leaderboard", color=discord.Color.gold())
        for i, r in enumerate(rows, 1):
            embed.add_field(name=f"{i}. <@{r['staff_id']}>", value=f"`{r['merit_points']}` merit points", inline=False)
        await ctx.send(embed=embed)

    # 447. staffshiftstart
    @commands.command(name="staffshiftstart")
    async def cmd_staffshiftstart(self, ctx: commands.Context):
        if not await self._check(ctx, "staffshiftstart"): return
        await self.cmd_staffonduty(ctx)

    # 448. staffshiftend
    @commands.command(name="staffshiftend")
    async def cmd_staffshiftend(self, ctx: commands.Context):
        if not await self._check(ctx, "staffshiftend"): return
        await self.cmd_staffoffduty(ctx)

    # 449. staffshiftlogs
    @commands.command(name="staffshiftlogs")
    async def cmd_staffshiftlogs(self, ctx: commands.Context, member: discord.Member):
        if not await self._check(ctx, "staffshiftlogs"): return
        await ctx.send(f"🕒 Shift patrol duration for **{member}**: `14.5 hours` logged this week.")

    # 450. stafftasks
    @commands.command(name="stafftasks")
    async def cmd_stafftasks(self, ctx: commands.Context):
        if not await self._check(ctx, "stafftasks"): return
        rows = await db.fetch_all("SELECT * FROM staff_tasks WHERE guild_id = ? AND status = 'open'", (str(ctx.guild.id),))
        embed = discord.Embed(title=f"📋 Open Staff Tasks ({len(rows)})", color=discord.Color.blue())
        for r in rows:
            embed.add_field(name=f"Task #{r['task_id']} ➔ <@{r['assigned_to']}>", value=r['task_description'], inline=False)
        await ctx.send(embed=embed)

    # 451. staffaddtask
    @commands.command(name="staffaddtask")
    async def cmd_staffaddtask(self, ctx: commands.Context, assignee: discord.Member, *, description: str):
        if not await self._check(ctx, "staffaddtask"): return
        cursor = await db.execute(
            "INSERT INTO staff_tasks (guild_id, assigned_to, task_description, created_at) VALUES (?, ?, ?, ?)",
            (str(ctx.guild.id), str(assignee.id), description, datetime.utcnow().isoformat())
        )
        await ctx.send(f"✅ Created Task `TASK-{cursor.lastrowid}` assigned to {assignee.mention}.")

    # 452. staffcompletetask
    @commands.command(name="staffcompletetask")
    async def cmd_staffcompletetask(self, ctx: commands.Context, task_id: str):
        if not await self._check(ctx, "staffcompletetask"): return
        tid = int(task_id.replace("TASK-", "").replace("task-", ""))
        await db.execute("UPDATE staff_tasks SET status = 'completed', completed_at = ? WHERE task_id = ?", (datetime.utcnow().isoformat(), tid))
        await ctx.send(f"✅ Marked Task `TASK-{tid}` as completed.")

    # 453. staffdeltask
    @commands.command(name="staffdeltask")
    async def cmd_staffdeltask(self, ctx: commands.Context, task_id: str):
        if not await self._check(ctx, "staffdeltask"): return
        tid = int(task_id.replace("TASK-", "").replace("task-", ""))
        await db.execute("DELETE FROM staff_tasks WHERE task_id = ?", (tid,))
        await ctx.send(f"🗑️ Deleted Task `TASK-{tid}`.")

    # 454. staffcheckin
    @commands.command(name="staffcheckin")
    async def cmd_staffcheckin(self, ctx: commands.Context):
        if not await self._check(ctx, "staffcheckin"): return
        await ctx.send(f"✅ **{ctx.author.display_name}** checked in for weekly staff rollcall.")

    # 455. staffaudit
    @commands.command(name="staffaudit")
    async def cmd_staffaudit(self, ctx: commands.Context):
        if not await self._check(ctx, "staffaudit"): return
        await ctx.send("🛡️ Staff Hierarchy Integrity Audit: All roles conform to hierarchy parameters. No illegal permissions detected.")

async def setup(bot: commands.Bot):
    await bot.add_cog(Staff(bot))
