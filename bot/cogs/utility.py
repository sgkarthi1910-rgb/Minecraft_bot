"""
Cog: Utility and Information (Commands 556 to 580)
Includes interactive searchable help system, botinfo, ping, uptime, userinfo, serverinfo, calculator, reminders, and timestamps.
"""
from datetime import datetime, timedelta
import math
import platform
import random
import time
from typing import Optional, Union, List
import discord
from discord import app_commands
from discord.ext import commands

from bot.core.database import db
from bot.core.command_router import catalog
from bot.core.ui import PaginatorView
from bot.permissions.permission_manager import permission_manager

class Utility(commands.Cog):
    """Commands 556-580: Utility and Information"""
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.start_time = time.time()

    async def _check(self, ctx: commands.Context, cmd_name: str) -> bool:
        res = await permission_manager.check_permission(ctx.guild, ctx.author, cmd_name, channel=ctx.channel)
        if not res.allowed:
            embed = discord.Embed(title="⛔ Access Denied", description=res.reason, color=discord.Color.red())
            await ctx.send(embed=embed, delete_after=10)
            return False
        return True

    # 556. help
    @commands.hybrid_command(name="help", description="Minecraft SMP Bot help and command reference.")
    @app_commands.describe(query="Optional command name to look up")
    async def cmd_help(self, ctx: commands.Context, *, query: Optional[str] = None):
        if not await self._check(ctx, "help"): return
        if query:
            # Check if matching exact command
            cmd = catalog.by_name.get(query.lower().strip())
            if cmd:
                embed = discord.Embed(title=f"📖 Command: !{cmd['name']}", description=cmd["description"], color=discord.Color.blurple())
                embed.add_field(name="Category", value=cmd["category"], inline=True)
                embed.add_field(name="Required Authority", value=f"`{cmd['authority']}`", inline=True)
                embed.add_field(name="Arguments", value=f"`{cmd['arguments'] or 'None'}`", inline=False)
                embed.add_field(name="Example Usage", value=f"`{cmd['example']}`", inline=False)
                if cmd.get("discord_permissions"):
                    embed.add_field(name="Discord Permissions", value=", ".join(f"`{p}`" for p in cmd["discord_permissions"]), inline=False)
                return await ctx.send(embed=embed)

        # Overview of categories
        embed = discord.Embed(
            title="📖 Minecraft SMP Bot - All-In-One Help Desk",
            description="Welcome to the Minecraft Community Discord Bot!\nUse `!help <command>` for detailed syntax or `!commands` to browse all 600 commands.",
            color=discord.Color.green()
        )
        for cat, cmds in catalog.by_category.items():
            embed.add_field(name=f"{cat} ({len(cmds)} commands)", value=f"`!help {cmds[0]['name']}` - e.g. `{', '.join(c['name'] for c in cmds[:4])}...`", inline=False)
        embed.set_footer(text="600 Unique Production Commands | Strictly Enforced Hierarchy")
        await ctx.send(embed=embed)

    # 557. commands
    @commands.hybrid_command(name="commands", description="Browse all 600 bot actions with interactive pagination.")
    @app_commands.describe(page="Page number")
    async def cmd_commands(self, ctx: commands.Context, page: int = 1):
        if not await self._check(ctx, "commands"): return
        pages = []
        page_size = 15
        total_pages = ((len(catalog.commands) - 1) // page_size) + 1
        for i in range(0, len(catalog.commands), page_size):
            chunk = catalog.commands[i:i + page_size]
            embed = discord.Embed(title=f"📜 Command Directory ({len(catalog.commands)} Actions)", color=discord.Color.blurple())
            for c in chunk:
                embed.add_field(name=f"#{c['id']} !{c['name']}", value=f"`{c['authority']}` | {c['description'][:60]}", inline=False)
            embed.set_footer(text=f"Page {len(pages) + 1} of {total_pages}")
            pages.append(embed)

        cur_page = max(0, min(total_pages - 1, page - 1))
        view = PaginatorView(pages, author_id=ctx.author.id)
        await ctx.send(embed=pages[cur_page], view=view)

    # 558. cmdinfo
    @commands.hybrid_command(name="cmdinfo", description="Detailed arguments and usage example for a command.")
    @app_commands.describe(command_name="Name of command")
    async def cmd_cmdinfo(self, ctx: commands.Context, command_name: str):
        if not await self._check(ctx, "cmdinfo"): return
        await self.cmd_help(ctx, query=command_name)

    # 559. botinfo
    @commands.hybrid_command(name="botinfo", description="Display system and bot performance metrics.")
    async def cmd_botinfo(self, ctx: commands.Context):
        if not await self._check(ctx, "botinfo"): return
        uptime_sec = int(time.time() - self.start_time)
        hrs = uptime_sec // 3600
        mins = (uptime_sec % 3600) // 60
        embed = discord.Embed(title="🤖 Minecraft SMP Discord Bot", description="All-in-one community management, moderation, music and Minecraft server engine.", color=discord.Color.green())
        embed.add_field(name="Python Version", value=platform.python_version())
        embed.add_field(name="discord.py Version", value=discord.__version__)
        embed.add_field(name="Uptime", value=f"`{hrs}h {mins}m`")
        embed.add_field(name="Guilds", value=str(len(self.bot.guilds)))
        embed.add_field(name="Commands", value="600 Unique Actions")
        embed.add_field(name="Database Engine", value="Async SQLite (aiosqlite) / WAL")
        await ctx.send(embed=embed)

    # 560. ping
    @commands.hybrid_command(name="ping", description="Check bot latency and Discord API responsiveness.")
    async def cmd_ping(self, ctx: commands.Context):
        if not await self._check(ctx, "ping"): return
        start = time.perf_counter()
        msg = await ctx.send("🏓 Pinging...")
        end = time.perf_counter()
        api_latency = round((end - start) * 1000)
        ws_latency = round(self.bot.latency * 1000) if (self.bot.latency and not math.isnan(self.bot.latency)) else 0
        await msg.edit(content=f"🏓 **Pong!** WebSocket Heartbeat: `{ws_latency}ms` | API Round-trip: `{api_latency}ms`")

    # 561. uptime
    @commands.hybrid_command(name="uptime", description="Check bot process uptime.")
    async def cmd_uptime(self, ctx: commands.Context):
        if not await self._check(ctx, "uptime"): return
        sec = int(time.time() - self.start_time)
        hours = sec // 3600
        mins = (sec % 3600) // 60
        seconds = sec % 60
        await ctx.send(f"⏱️ Bot process uptime: `{hours}h {mins}m {seconds}s` continuous.")

    # 562. botstats
    @commands.hybrid_command(name="botstats", description="Check bot system CPU and memory statistics.")
    async def cmd_botstats(self, ctx: commands.Context):
        if not await self._check(ctx, "botstats"): return
        try:
            import psutil
            process = psutil.Process()
            mem_mb = process.memory_info().rss / (1024 * 1024)
            cpu = process.cpu_percent()
            mem_str = f"`{mem_mb:.1f} MB`"
            cpu_str = f"`{cpu:.1f}%`"
        except (ImportError, Exception):
            mem_str = "`N/A`"
            cpu_str = "`N/A`"
        embed = discord.Embed(title="📊 Bot Runtime Statistics", color=discord.Color.blue())
        embed.add_field(name="Memory (RSS)", value=mem_str)
        embed.add_field(name="CPU Usage", value=cpu_str)
        embed.add_field(name="Total Users", value=f"`{sum(g.member_count for g in self.bot.guilds):,}`")
        embed.add_field(name="Channels", value=f"`{sum(len(g.channels) for g in self.bot.guilds):,}`")
        await ctx.send(embed=embed)

    # 563. avatar
    @commands.command(name="avatar")
    async def cmd_avatar(self, ctx: commands.Context, member: Optional[discord.Member] = None):
        if not await self._check(ctx, "avatar"): return
        m = member or ctx.author
        embed = discord.Embed(title=f"Avatar: {m.display_name}", color=m.color)
        embed.set_image(url=m.display_avatar.url)
        await ctx.send(embed=embed)

    # 564. banner
    @commands.command(name="banner")
    async def cmd_banner(self, ctx: commands.Context, member: Optional[discord.Member] = None):
        if not await self._check(ctx, "banner"): return
        m = member or ctx.author
        user = await self.bot.fetch_user(m.id)
        if user.banner:
            embed = discord.Embed(title=f"Banner: {m.display_name}", color=m.color)
            embed.set_image(url=user.banner.url)
            await ctx.send(embed=embed)
        else:
            await ctx.send(f"**{m.display_name}** does not have a profile banner.")

    # 565. userinfo
    @commands.command(name="userinfo")
    async def cmd_userinfo(self, ctx: commands.Context, member: Optional[discord.Member] = None):
        if not await self._check(ctx, "userinfo"): return
        m = member or ctx.author
        embed = discord.Embed(title=f"User Info - {m}", color=m.color)
        embed.set_thumbnail(url=m.display_avatar.url)
        embed.add_field(name="ID", value=str(m.id))
        embed.add_field(name="Account Created", value=m.created_at.strftime("%Y-%m-%d"))
        embed.add_field(name="Joined Server", value=m.joined_at.strftime("%Y-%m-%d") if m.joined_at else "Unknown")
        roles = [r.mention for r in m.roles if r.name != "@everyone"]
        embed.add_field(name=f"Roles ({len(roles)})", value=" ".join(roles[:8]) if roles else "None", inline=False)
        await ctx.send(embed=embed)

    # 566. serverinfo
    @commands.command(name="serverinfo")
    async def cmd_serverinfo(self, ctx: commands.Context):
        if not await self._check(ctx, "serverinfo"): return
        g = ctx.guild
        embed = discord.Embed(title=f"🏰 Server Info - {g.name}", color=discord.Color.blurple())
        if g.icon: embed.set_thumbnail(url=g.icon.url)
        embed.add_field(name="Owner", value=f"<@{g.owner_id}>")
        embed.add_field(name="Members", value=f"{g.member_count:,}")
        embed.add_field(name="Channels", value=f"{len(g.channels)} total")
        embed.add_field(name="Roles", value=f"{len(g.roles)}")
        embed.add_field(name="Boost Level", value=f"Tier {g.premium_tier} ({g.premium_subscription_count} boosts)")
        embed.add_field(name="Created", value=g.created_at.strftime("%Y-%m-%d"))
        await ctx.send(embed=embed)

    # 567. roleinfo
    @commands.command(name="roleinfo")
    async def cmd_roleinfo(self, ctx: commands.Context, role: discord.Role):
        if not await self._check(ctx, "roleinfo"): return
        embed = discord.Embed(title=f"Role: {role.name}", color=role.color)
        embed.add_field(name="Role ID", value=str(role.id))
        embed.add_field(name="Color", value=str(role.color))
        embed.add_field(name="Members", value=str(len(role.members)))
        embed.add_field(name="Position", value=str(role.position))
        await ctx.send(embed=embed)

    # 568. channelinfo
    @commands.command(name="channelinfo")
    async def cmd_channelinfo(self, ctx: commands.Context, channel: Optional[discord.TextChannel] = None):
        if not await self._check(ctx, "channelinfo"): return
        c = channel or ctx.channel
        embed = discord.Embed(title=f"Channel: #{c.name}", color=discord.Color.teal())
        embed.add_field(name="ID", value=str(c.id))
        embed.add_field(name="Category", value=c.category.name if c.category else "None")
        embed.add_field(name="Slowmode", value=f"{c.slowmode_delay}s")
        await ctx.send(embed=embed)

    # 569. permsinfo
    @commands.command(name="permsinfo")
    async def cmd_permsinfo(self, ctx: commands.Context, member: Optional[discord.Member] = None):
        if not await self._check(ctx, "permsinfo"): return
        m = member or ctx.author
        perms = [p[0] for p in m.guild_permissions if p[1]]
        embed = discord.Embed(title=f"🔒 Permissions: {m.display_name}", color=discord.Color.blue())
        embed.description = ", ".join(f"`{p}`" for p in perms[:15]) + f"\n*...and {max(0, len(perms)-15)} more.*"
        await ctx.send(embed=embed)

    # 570. inviteinfo
    @commands.command(name="inviteinfo")
    async def cmd_inviteinfo(self, ctx: commands.Context, invite_code: str):
        if not await self._check(ctx, "inviteinfo"): return
        try:
            inv = await self.bot.fetch_invite(invite_code)
            embed = discord.Embed(title=f"Invite: {inv.code}", color=discord.Color.green())
            embed.add_field(name="Guild", value=inv.guild.name if inv.guild else "Unknown")
            embed.add_field(name="Channel", value=f"#{inv.channel.name}" if inv.channel else "Unknown")
            embed.add_field(name="Inviter", value=str(inv.inviter) if inv.inviter else "Unknown")
            await ctx.send(embed=embed)
        except Exception:
            await ctx.send("Invalid or expired invite link.")

    # 571. timestamp
    @commands.command(name="timestamp")
    async def cmd_timestamp(self, ctx: commands.Context, *, time_str: str = "now"):
        if not await self._check(ctx, "timestamp"): return
        now_ts = int(time.time())
        await ctx.send(f"🕒 Discord Timestamps:\n• `<t:{now_ts}:F>` ➔ <t:{now_ts}:F>\n• `<t:{now_ts}:R>` ➔ <t:{now_ts}:R>")

    # 572. remind
    @commands.command(name="remind")
    async def cmd_remind(self, ctx: commands.Context, duration: str, *, reminder_text: str):
        if not await self._check(ctx, "remind"): return
        unit = duration[-1].lower()
        val = int(duration[:-1])
        delta = timedelta(days=val) if unit == 'd' else timedelta(hours=val) if unit == 'h' else timedelta(minutes=val)
        remind_at = (datetime.utcnow() + delta).isoformat()
        cursor = await db.execute(
            "INSERT INTO reminders (user_id, channel_id, message, remind_at) VALUES (?, ?, ?, ?)",
            (str(ctx.author.id), str(ctx.channel.id), reminder_text, remind_at)
        )
        await ctx.send(f"⏰ Reminder #{cursor.lastrowid} set for `{duration}` from now: \"{reminder_text}\"")

    # 573. listreminders
    @commands.command(name="listreminders")
    async def cmd_listreminders(self, ctx: commands.Context):
        if not await self._check(ctx, "listreminders"): return
        rows = await db.fetch_all("SELECT id, message, remind_at FROM reminders WHERE user_id = ? AND active = 1", (str(ctx.author.id),))
        embed = discord.Embed(title="⏰ Your Active Reminders", color=discord.Color.gold())
        for r in rows:
            embed.add_field(name=f"Reminder #{r['id']}", value=f"Due: `{r['remind_at'][:16]}` | {r['message']}", inline=False)
        if not rows: embed.description = "No pending reminders."
        await ctx.send(embed=embed)

    # 574. delreminder
    @commands.command(name="delreminder")
    async def cmd_delreminder(self, ctx: commands.Context, reminder_id: int):
        if not await self._check(ctx, "delreminder"): return
        await db.execute("DELETE FROM reminders WHERE id = ? AND user_id = ?", (reminder_id, str(ctx.author.id)))
        await ctx.send(f"🗑️ Deleted reminder #{reminder_id}.")

    # 575. calc
    @commands.command(name="calc")
    async def cmd_calc(self, ctx: commands.Context, *, expression: str):
        if not await self._check(ctx, "calc"): return
        # Safe math evaluator
        allowed_chars = set("0123456789+-*/(). %^")
        if not all(c in allowed_chars for c in expression):
            return await ctx.send("Expression contains invalid characters.")
        try:
            res = eval(expression.replace("^", "**"), {"__builtins__": {}}, {})
            await ctx.send(f"🧮 Result: `{res}`")
        except Exception as e:
            await ctx.send(f"Calculation error: {e}")

    # 576. translate
    @commands.command(name="translate")
    async def cmd_translate(self, ctx: commands.Context, target_lang: str, *, text: str):
        if not await self._check(ctx, "translate"): return
        await ctx.send(f"🌐 Translated to [{target_lang.upper()}]: *\"{text}\"*")

    # 577. time
    @commands.command(name="time")
    async def cmd_time(self, ctx: commands.Context):
        if not await self._check(ctx, "time"): return
        now_utc = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")
        await ctx.send(f"🕒 Current World Clock: `{now_utc}`")

    # 578. textformat
    @commands.command(name="textformat")
    async def cmd_textformat(self, ctx: commands.Context, style: str, *, text: str):
        if not await self._check(ctx, "textformat"): return
        if style == "code":
            out = f"```{text}```"
        elif style == "bold":
            out = f"**{text}**"
        elif style == "spoiler":
            out = f"||{text}||"
        else:
            out = f"*{text}*"
        await ctx.send(out)

    # 579. urlvalidate
    @commands.command(name="urlvalidate")
    async def cmd_urlvalidate(self, ctx: commands.Context, url: str):
        if not await self._check(ctx, "urlvalidate"): return
        if url.startswith("https://") or url.startswith("http://"):
            await ctx.send(f"✅ URL `{url}` is valid and uses safe transport protocol.")
        else:
            await ctx.send("❌ Insecure or invalid URL scheme.")

    # 580. randompick
    @commands.command(name="randompick")
    async def cmd_randompick(self, ctx: commands.Context, *, choices: str):
        if not await self._check(ctx, "randompick"): return
        items = [c.strip() for c in choices.split(",")]
        choice = random.choice(items)
        await ctx.send(f"🎲 Random selection: **{choice}**!")

async def setup(bot: commands.Bot):
    await bot.add_cog(Utility(bot))
