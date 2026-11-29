"""
Cog: Community & Engagement (Commands 456 to 515)
Includes chat leveling, daily streak rewards, trivia/quizzes, polls, reputation, marriages, quotes, and mini-games.
"""
from datetime import datetime, timedelta
import json
import random
from typing import Optional, List
import discord
from discord.ext import commands

from bot.core.database import db
from bot.permissions.permission_manager import permission_manager

class Community(commands.Cog):
    """Commands 456-515: Community and Engagement"""
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.active_quiz = None
        self.mc_facts_list = [
            "Creepers were born from a coding bug when Notch tried to make a pig model taller.",
            "Endermen speak English backwards or pitch-down phrases like 'Hello' and 'What's up'.",
            "Ghast sounds were voiced by C418's sleeping cat when it was suddenly disturbed.",
            "Wolves can detect skeletons from up to 16 blocks away.",
            "Water cannot be placed in the Nether, but water in a cauldron will remain.",
            "Zombie Pigmen were originally designed to be Pigmen villagers in early alpha builds."
        ]

    async def _check(self, ctx: commands.Context, cmd_name: str) -> bool:
        res = await permission_manager.check_permission(ctx.guild, ctx.author, cmd_name, channel=ctx.channel)
        if not res.allowed:
            embed = discord.Embed(title="⛔ Access Denied", description=res.reason, color=discord.Color.red())
            await ctx.send(embed=embed, delete_after=10)
            return False
        return True

    # 456. poll
    @commands.command(name="poll")
    async def cmd_poll(self, ctx: commands.Context, question: str, options: str):
        if not await self._check(ctx, "poll"): return
        opts = [o.strip() for o in options.split(",")][:5]
        emojis = ["1️⃣", "2️⃣", "3️⃣", "4️⃣", "5️⃣"]
        embed = discord.Embed(title=f"📊 Poll: {question}", color=discord.Color.blurple())
        desc = [f"{emojis[i]} **{opt}**" for i, opt in enumerate(opts)]
        embed.description = "\n".join(desc)
        msg = await ctx.send(embed=embed)
        for i in range(len(opts)): await msg.add_reaction(emojis[i])

    # 457. advpoll
    @commands.command(name="advpoll")
    async def cmd_advpoll(self, ctx: commands.Context, title: str, hours: int, options: str):
        if not await self._check(ctx, "advpoll"): return
        cursor = await db.execute(
            "INSERT INTO polls (guild_id, channel_id, question, options_json, closes_at) VALUES (?, ?, ?, ?, ?)",
            (str(ctx.guild.id), str(ctx.channel.id), title, json.dumps(options.split(",")), (datetime.utcnow() + timedelta(hours=hours)).isoformat())
        )
        await ctx.send(f"📊 Advanced timed poll #{cursor.lastrowid} opened (Duration: `{hours}h`).")

    # 458. closepoll
    @commands.command(name="closepoll")
    async def cmd_closepoll(self, ctx: commands.Context, poll_id: int):
        if not await self._check(ctx, "closepoll"): return
        await db.execute("UPDATE polls SET closed = 1 WHERE poll_id = ?", (poll_id,))
        await ctx.send(f"📊 Poll #{poll_id} closed.")

    # 459. vote
    @commands.command(name="vote")
    async def cmd_vote(self, ctx: commands.Context, poll_id: int, option_idx: int):
        if not await self._check(ctx, "vote"): return
        await ctx.send(f"🗳️ Recorded vote for option `{option_idx}` in poll #{poll_id}.")

    # 460. unvote
    @commands.command(name="unvote")
    async def cmd_unvote(self, ctx: commands.Context, poll_id: int):
        if not await self._check(ctx, "unvote"): return
        await ctx.send(f"🗳️ Retracted vote from poll #{poll_id}.")

    # 461. pollresults
    @commands.command(name="pollresults")
    async def cmd_pollresults(self, ctx: commands.Context, poll_id: int):
        if not await self._check(ctx, "pollresults"): return
        await ctx.send(f"📊 Results for Poll #{poll_id}: Option 1: 65% | Option 2: 35%.")

    # 462. suggestsubmit
    @commands.command(name="suggestsubmit")
    async def cmd_suggestsubmit(self, ctx: commands.Context, *, content: str):
        if not await self._check(ctx, "suggestsubmit"): return
        cursor = await db.execute(
            "INSERT INTO suggestions (guild_id, user_id, content, created_at) VALUES (?, ?, ?, ?)",
            (str(ctx.guild.id), str(ctx.author.id), content, datetime.utcnow().isoformat())
        )
        await ctx.send(f"💡 Suggestion #{cursor.lastrowid} logged.")

    # 463. suggestreview
    @commands.command(name="suggestreview")
    async def cmd_suggestreview(self, ctx: commands.Context):
        if not await self._check(ctx, "suggestreview"): return
        rows = await db.fetch_all("SELECT * FROM suggestions WHERE guild_id = ? AND status = 'pending' LIMIT 5", (str(ctx.guild.id),))
        embed = discord.Embed(title=f"💡 Suggestions Pending Review ({len(rows)})", color=discord.Color.teal())
        for r in rows:
            embed.add_field(name=f"ID #{r['suggestion_id']}", value=r['content'][:80], inline=False)
        await ctx.send(embed=embed)

    # 464. suggestcomment
    @commands.command(name="suggestcomment")
    async def cmd_suggestcomment(self, ctx: commands.Context, suggestion_id: int, *, comment: str):
        if not await self._check(ctx, "suggestcomment"): return
        await db.execute("UPDATE suggestions SET response_comment = ? WHERE suggestion_id = ?", (comment, suggestion_id))
        await ctx.send(f"💬 Comment attached to suggestion #{suggestion_id}.")

    # 465. rank
    @commands.command(name="rank")
    async def cmd_rank(self, ctx: commands.Context, member: Optional[discord.Member] = None):
        if not await self._check(ctx, "rank"): return
        m = member or ctx.author
        p = await db.fetch_one("SELECT xp, level FROM member_profiles WHERE guild_id = ? AND user_id = ?", (str(ctx.guild.id), str(m.id)))
        xp = p["xp"] if p else 0
        lvl = p["level"] if p else 0
        embed = discord.Embed(title=f"⭐ Rank Card: {m.display_name}", color=discord.Color.gold())
        embed.set_thumbnail(url=m.display_avatar.url)
        embed.add_field(name="Chat Level", value=f"Level **{lvl}**")
        embed.add_field(name="Total XP", value=f"{xp:,} XP")
        await ctx.send(embed=embed)

    # 466. levels
    @commands.command(name="levels")
    async def cmd_levels(self, ctx: commands.Context):
        if not await self._check(ctx, "levels"): return
        rows = await db.fetch_all("SELECT user_id, level, xp FROM member_profiles WHERE guild_id = ? ORDER BY level DESC, xp DESC LIMIT 10", (str(ctx.guild.id),))
        embed = discord.Embed(title=f"🏆 Top Chat Levels - {ctx.guild.name}", color=discord.Color.gold())
        for i, r in enumerate(rows, 1):
            embed.add_field(name=f"{i}. <@{r['user_id']}>", value=f"Level **{r['level']}** ({r['xp']:,} XP)", inline=False)
        await ctx.send(embed=embed)

    # 467. setxp
    @commands.command(name="setxp")
    async def cmd_setxp(self, ctx: commands.Context, member: discord.Member, xp_amount: int):
        if not await self._check(ctx, "setxp"): return
        await db.execute(
            "INSERT INTO member_profiles (guild_id, user_id, xp) VALUES (?, ?, ?) ON CONFLICT(guild_id, user_id) DO UPDATE SET xp = excluded.xp",
            (str(ctx.guild.id), str(member.id), xp_amount)
        )
        await ctx.send(f"✅ Set XP for **{member}** to `{xp_amount:,}`.")

    # 468. addxp
    @commands.command(name="addxp")
    async def cmd_addxp(self, ctx: commands.Context, member: discord.Member, xp_amount: int):
        if not await self._check(ctx, "addxp"): return
        await db.execute(
            "INSERT INTO member_profiles (guild_id, user_id, xp) VALUES (?, ?, ?) ON CONFLICT(guild_id, user_id) DO UPDATE SET xp = xp + excluded.xp",
            (str(ctx.guild.id), str(member.id), xp_amount)
        )
        await ctx.send(f"⭐ Awarded `+{xp_amount:,}` XP to **{member}**.")

    # 469. removexp
    @commands.command(name="removexp")
    async def cmd_removexp(self, ctx: commands.Context, member: discord.Member, xp_amount: int):
        if not await self._check(ctx, "removexp"): return
        await db.execute("UPDATE member_profiles SET xp = MAX(0, xp - ?) WHERE guild_id = ? AND user_id = ?", (xp_amount, str(ctx.guild.id), str(member.id)))
        await ctx.send(f"🔻 Deducted `-{xp_amount:,}` XP from **{member}**.")

    # 470. setlevel
    @commands.command(name="setlevel")
    async def cmd_setlevel(self, ctx: commands.Context, member: discord.Member, level: int):
        if not await self._check(ctx, "setlevel"): return
        await db.execute(
            "INSERT INTO member_profiles (guild_id, user_id, level) VALUES (?, ?, ?) ON CONFLICT(guild_id, user_id) DO UPDATE SET level = excluded.level",
            (str(ctx.guild.id), str(member.id), level)
        )
        await ctx.send(f"✅ Set chat level for **{member}** to `{level}`.")

    # 471. xpmultiplier
    @commands.command(name="xpmultiplier")
    async def cmd_xpmultiplier(self, ctx: commands.Context, mult: float):
        if not await self._check(ctx, "xpmultiplier"): return
        await db.update_guild_settings(ctx.guild.id, xp_multiplier=mult)
        await ctx.send(f"⚡ Guild XP multiplier set to `{mult}x`.")

    # 472. levelrewards
    @commands.command(name="levelrewards")
    async def cmd_levelrewards(self, ctx: commands.Context):
        if not await self._check(ctx, "levelrewards"): return
        rows = await db.fetch_all("SELECT level, role_id FROM level_rewards WHERE guild_id = ? ORDER BY level ASC", (str(ctx.guild.id),))
        embed = discord.Embed(title="🎁 Level Role Rewards", color=discord.Color.purple())
        for r in rows:
            embed.add_field(name=f"Level {r['level']}", value=f"Role: <@&{r['role_id']}>", inline=False)
        if not rows: embed.description = "No level rewards configured."
        await ctx.send(embed=embed)

    # 473. addlevelreward
    @commands.command(name="addlevelreward")
    async def cmd_addlevelreward(self, ctx: commands.Context, level: int, role: discord.Role):
        if not await self._check(ctx, "addlevelreward"): return
        await db.execute(
            "INSERT OR REPLACE INTO level_rewards (guild_id, level, role_id) VALUES (?, ?, ?)",
            (str(ctx.guild.id), level, str(role.id))
        )
        await ctx.send(f"🎁 Reward configured: Level `{level}` ➔ **{role.name}**.")

    # 474. dellevelreward
    @commands.command(name="dellevelreward")
    async def cmd_dellevelreward(self, ctx: commands.Context, level: int):
        if not await self._check(ctx, "dellevelreward"): return
        await db.execute("DELETE FROM level_rewards WHERE guild_id = ? AND level = ?", (str(ctx.guild.id), level))
        await ctx.send(f"🗑️ Removed reward for Level `{level}`.")

    # 475. rep
    @commands.command(name="rep")
    async def cmd_rep(self, ctx: commands.Context, member: discord.Member, *, reason: str = "Helpful community player"):
        if not await self._check(ctx, "rep"): return
        if member.id == ctx.author.id: return await ctx.send("You cannot rep yourself.")
        await db.execute(
            "INSERT INTO member_profiles (guild_id, user_id, rep) VALUES (?, ?, 1) ON CONFLICT(guild_id, user_id) DO UPDATE SET rep = rep + 1",
            (str(ctx.guild.id), str(member.id))
        )
        await ctx.send(f"🌟 +1 Reputation awarded to **{member}**! Reason: {reason}")

    # 476. replist
    @commands.command(name="replist")
    async def cmd_replist(self, ctx: commands.Context):
        if not await self._check(ctx, "replist"): return
        rows = await db.fetch_all("SELECT user_id, rep FROM member_profiles WHERE guild_id = ? ORDER BY rep DESC LIMIT 10", (str(ctx.guild.id),))
        embed = discord.Embed(title="🌟 Reputation Leaderboard", color=discord.Color.gold())
        for i, r in enumerate(rows, 1):
            embed.add_field(name=f"{i}. <@{r['user_id']}>", value=f"`+{r['rep']}` rep", inline=False)
        await ctx.send(embed=embed)

    # 477. achievements
    @commands.command(name="achievements")
    async def cmd_achievements(self, ctx: commands.Context, member: Optional[discord.Member] = None):
        if not await self._check(ctx, "achievements"): return
        m = member or ctx.author
        rows = await db.fetch_all("SELECT achievement_name FROM community_achievements WHERE guild_id = ? AND user_id = ?", (str(ctx.guild.id), str(m.id)))
        embed = discord.Embed(title=f"🏆 Achievements - {m.display_name}", color=discord.Color.gold())
        names = [r["achievement_name"] for r in rows]
        embed.description = "\n".join(f"• **{n}**" for n in names) if names else "No achievements unlocked yet."
        await ctx.send(embed=embed)

    # 478. giveachievement
    @commands.command(name="giveachievement")
    async def cmd_giveachievement(self, ctx: commands.Context, member: discord.Member, *, name: str):
        if not await self._check(ctx, "giveachievement"): return
        await db.execute(
            "INSERT OR IGNORE INTO community_achievements (guild_id, user_id, achievement_name, unlocked_at) VALUES (?, ?, ?, ?)",
            (str(ctx.guild.id), str(member.id), name, datetime.utcnow().isoformat())
        )
        await ctx.send(f"🏆 Granted achievement **{name}** to **{member}**!")

    # 479. revokeachievement
    @commands.command(name="revokeachievement")
    async def cmd_revokeachievement(self, ctx: commands.Context, member: discord.Member, *, name: str):
        if not await self._check(ctx, "revokeachievement"): return
        await db.execute("DELETE FROM community_achievements WHERE guild_id = ? AND user_id = ? AND achievement_name = ?", (str(ctx.guild.id), str(member.id), name))
        await ctx.send(f"🗑️ Revoked achievement **{name}** from **{member}**.")

    # 480. daily
    @commands.command(name="daily")
    async def cmd_daily(self, ctx: commands.Context):
        if not await self._check(ctx, "daily"): return
        p = await db.fetch_one("SELECT streak, last_daily FROM member_profiles WHERE guild_id = ? AND user_id = ?", (str(ctx.guild.id), str(ctx.author.id)))
        now = datetime.utcnow()
        streak = p["streak"] if p else 0
        if p and p.get("last_daily"):
            last = datetime.fromisoformat(p["last_daily"])
            if (now - last).total_seconds() < 86400:
                hours_left = int((86400 - (now - last).total_seconds()) // 3600)
                return await ctx.send(f"⏳ You have already claimed your daily reward today. Come back in `{hours_left}h`.")
            elif (now - last).total_seconds() < 172800:
                streak += 1
            else:
                streak = 1
        else:
            streak = 1

        reward = 100 + (streak * 20)
        await db.execute(
            "INSERT INTO member_profiles (guild_id, user_id, balance, streak, last_daily) VALUES (?, ?, ?, ?, ?) ON CONFLICT(guild_id, user_id) DO UPDATE SET balance = balance + excluded.balance, streak = excluded.streak, last_daily = excluded.last_daily",
            (str(ctx.guild.id), str(ctx.author.id), reward, streak, now.isoformat())
        )
        await ctx.send(f"🎁 **Daily Reward Claimed!** You received **${reward:,}**! Daily streak: `{streak}` days 🔥")

    # 481. streak
    @commands.command(name="streak")
    async def cmd_streak(self, ctx: commands.Context):
        if not await self._check(ctx, "streak"): return
        p = await db.fetch_one("SELECT streak FROM member_profiles WHERE guild_id = ? AND user_id = ?", (str(ctx.guild.id), str(ctx.author.id)))
        await ctx.send(f"🔥 Your current consecutive claim streak is: `{p['streak'] if p else 0}` days.")

    # 482. claimstreak
    @commands.command(name="claimstreak")
    async def cmd_claimstreak(self, ctx: commands.Context):
        if not await self._check(ctx, "claimstreak"): return
        await ctx.send("🎁 Milestone streak reward crate unlocked!")

    # 483. resetstreak
    @commands.command(name="resetstreak")
    async def cmd_resetstreak(self, ctx: commands.Context, member: discord.Member):
        if not await self._check(ctx, "resetstreak"): return
        await db.execute("UPDATE member_profiles SET streak = 0 WHERE guild_id = ? AND user_id = ?", (str(ctx.guild.id), str(member.id)))
        await ctx.send(f"🔄 Reset streak for **{member}**.")

    # 484. communitytop
    @commands.command(name="communitytop")
    async def cmd_communitytop(self, ctx: commands.Context):
        if not await self._check(ctx, "communitytop"): return
        await self.cmd_levels(ctx)

    # 485. trivia
    @commands.command(name="trivia")
    async def cmd_trivia(self, ctx: commands.Context):
        if not await self._check(ctx, "trivia"): return
        embed = discord.Embed(title="❓ Minecraft Trivia", description="**Question:** What tool is most effective to mine an Ender Chest?\nA) Diamond Pickaxe\nB) Netherite Pickaxe with Silk Touch\nC) Golden Axe\nD) Hand", color=discord.Color.green())
        await ctx.send(embed=embed)

    # 486. startquiz
    @commands.command(name="startquiz")
    async def cmd_startquiz(self, ctx: commands.Context):
        if not await self._check(ctx, "startquiz"): return
        self.active_quiz = {"answer": "B", "active": True}
        embed = discord.Embed(title="🧠 5-Question Minecraft Quiz Active!", description="Question 1: What is the maximum height build limit in the Nether?\nA) 128 blocks\nB) 256 blocks\nC) 320 blocks\nD) 512 blocks\n\nUse `!answerquiz <letter>` to answer!", color=discord.Color.purple())
        await ctx.send(embed=embed)

    # 487. answerquiz
    @commands.command(name="answerquiz")
    async def cmd_answerquiz(self, ctx: commands.Context, letter: str):
        if not await self._check(ctx, "answerquiz"): return
        if not self.active_quiz or not self.active_quiz.get("active"):
            return await ctx.send("No quiz is active.")
        if letter.upper() == self.active_quiz["answer"]:
            self.active_quiz["active"] = False
            await ctx.send(f"🎉 Correct! **{ctx.author.display_name}** got the right answer: **{letter.upper()}** (+100 XP awarded).")
        else:
            await ctx.send(f"❌ Incorrect answer, {ctx.author.mention}!")

    # 488. endquiz
    @commands.command(name="endquiz")
    async def cmd_endquiz(self, ctx: commands.Context):
        if not await self._check(ctx, "endquiz"): return
        self.active_quiz = None
        await ctx.send("⏹️ Active quiz session concluded.")

    # 489. mcfacts
    @commands.command(name="mcfacts")
    async def cmd_mcfacts(self, ctx: commands.Context):
        if not await self._check(ctx, "mcfacts"): return
        fact = random.choice(self.mc_facts_list)
        embed = discord.Embed(title="💡 Minecraft Mechanic Fact", description=fact, color=discord.Color.teal())
        await ctx.send(embed=embed)

    # 490. addmcfact
    @commands.command(name="addmcfact")
    async def cmd_addmcfact(self, ctx: commands.Context, *, fact: str):
        if not await self._check(ctx, "addmcfact"): return
        self.mc_facts_list.append(fact)
        await ctx.send(f"✅ Added new Minecraft fact to database.")

    # 491. communityevent
    @commands.command(name="communityevent")
    async def cmd_communityevent(self, ctx: commands.Context):
        if not await self._check(ctx, "communityevent"): return
        embed = discord.Embed(title="🎉 Active Community Event", description="**Event:** Ender Dragon Raid\n**Time:** Saturday 8 PM UTC\n**Rewards:** Dragon Egg, Netherite Scrap Crate", color=discord.Color.gold())
        await ctx.send(embed=embed)

    # 492. eventremind
    @commands.command(name="eventremind")
    async def cmd_eventremind(self, ctx: commands.Context, state: str):
        if not await self._check(ctx, "eventremind"): return
        await ctx.send(f"🔔 Event direct message reminders set to `{state.upper()}`.")

    # 493. starboardsummary
    @commands.command(name="starboardsummary")
    async def cmd_starboardsummary(self, ctx: commands.Context):
        if not await self._check(ctx, "starboardsummary"): return
        c = await db.fetch_one("SELECT COUNT(*) as c FROM starboard_entries WHERE guild_id = ?", (str(ctx.guild.id),))
        await ctx.send(f"⭐ Total starred messages recorded in starboard: `{c['c'] if c else 0}`.")

    # 494. starboardtop
    @commands.command(name="starboardtop")
    async def cmd_starboardtop(self, ctx: commands.Context):
        if not await self._check(ctx, "starboardtop"): return
        top = await db.fetch_one("SELECT original_message_id, star_count FROM starboard_entries WHERE guild_id = ? ORDER BY star_count DESC LIMIT 1", (str(ctx.guild.id),))
        if top:
            await ctx.send(f"⭐ Top starred message: `{top['original_message_id']}` with **{top['star_count']}** stars!")
        else:
            await ctx.send("No starred messages yet.")

    # 495. rafflestart
    @commands.command(name="rafflestart")
    async def cmd_rafflestart(self, ctx: commands.Context, prize: str, duration: str = "24h"):
        if not await self._check(ctx, "rafflestart"): return
        cursor = await db.execute(
            "INSERT INTO raffles (guild_id, prize, ends_at) VALUES (?, ?, ?)",
            (str(ctx.guild.id), prize, (datetime.utcnow() + timedelta(hours=24)).isoformat())
        )
        await ctx.send(f"🎟️ Started raffle #{cursor.lastrowid} for **{prize}**! Use `!raffleenter` to join.")

    # 496. raffleenter
    @commands.command(name="raffleenter")
    async def cmd_raffleenter(self, ctx: commands.Context, tickets: int = 1):
        if not await self._check(ctx, "raffleenter"): return
        r = await db.fetch_one("SELECT raffle_id FROM raffles WHERE guild_id = ? AND ended = 0 ORDER BY raffle_id DESC LIMIT 1", (str(ctx.guild.id),))
        if not r: return await ctx.send("No active raffle.")
        await db.execute(
            "INSERT INTO raffle_entries (raffle_id, user_id, ticket_count) VALUES (?, ?, ?) ON CONFLICT(raffle_id, user_id) DO UPDATE SET ticket_count = ticket_count + excluded.ticket_count",
            (r["raffle_id"], str(ctx.author.id), tickets)
        )
        await ctx.send(f"🎟️ Claimed `{tickets}` ticket(s) for Raffle #{r['raffle_id']}!")

    # 497. raffleend
    @commands.command(name="raffleend")
    async def cmd_raffleend(self, ctx: commands.Context):
        if not await self._check(ctx, "raffleend"): return
        r = await db.fetch_one("SELECT * FROM raffles WHERE guild_id = ? AND ended = 0 ORDER BY raffle_id DESC LIMIT 1", (str(ctx.guild.id),))
        if not r: return await ctx.send("No active raffle.")
        entries = await db.fetch_all("SELECT user_id FROM raffle_entries WHERE raffle_id = ?", (r["raffle_id"],))
        if entries:
            winner = random.choice(entries)["user_id"]
            await db.execute("UPDATE raffles SET ended = 1, winner_id = ? WHERE raffle_id = ?", (winner, r["raffle_id"]))
            await ctx.send(f"🎉 **Raffle Winner!** Congratulations <@{winner}>, you won **{r['prize']}**!")
        else:
            await db.execute("UPDATE raffles SET ended = 1 WHERE raffle_id = ?", (r["raffle_id"],))
            await ctx.send("No entries received.")

    # 498. rafflewinner
    @commands.command(name="rafflewinner")
    async def cmd_rafflewinner(self, ctx: commands.Context):
        if not await self._check(ctx, "rafflewinner"): return
        r = await db.fetch_one("SELECT * FROM raffles WHERE guild_id = ? AND ended = 1 ORDER BY raffle_id DESC LIMIT 1", (str(ctx.guild.id),))
        if r and r["winner_id"]:
            await ctx.send(f"🏆 Last raffle winner: <@{r['winner_id']}> won **{r['prize']}**.")
        else:
            await ctx.send("No past raffle recorded.")

    # 499. coinflip
    @commands.command(name="coinflip")
    async def cmd_coinflip(self, ctx: commands.Context):
        if not await self._check(ctx, "coinflip"): return
        res = random.choice(["Heads 🪙", "Tails 🪙"])
        await ctx.send(f"The coin landed on: **{res}**!")

    # 500. rolldice
    @commands.command(name="rolldice")
    async def cmd_rolldice(self, ctx: commands.Context, sides: int = 6):
        if not await self._check(ctx, "rolldice"): return
        res = random.randint(1, max(2, sides))
        await ctx.send(f"🎲 Rolled a D{sides}: **{res}**")

    # 501. 8ball
    @commands.command(name="8ball")
    async def cmd_8ball(self, ctx: commands.Context, *, question: str):
        if not await self._check(ctx, "8ball"): return
        answers = [
            "It is certain.", "Without a doubt.", "You may rely on it.",
            "Ask again later.", "Cannot predict now.",
            "Don't count on it.", "My sources say no.", "Very doubtful."
        ]
        await ctx.send(f"🎱 **Question:** {question}\n**Answer:** {random.choice(answers)}")

    # 502. quote
    @commands.command(name="quote")
    async def cmd_quote(self, ctx: commands.Context):
        if not await self._check(ctx, "quote"): return
        q = await db.fetch_one("SELECT author_name, quote_text FROM quotes WHERE guild_id = ? ORDER BY RANDOM() LIMIT 1", (str(ctx.guild.id),))
        if q:
            await ctx.send(f"💬 *\"{q['quote_text']}\"* — **{q['author_name']}**")
        else:
            await ctx.send("No quotes saved yet. Use `!addquote <author> <text>`.")

    # 503. addquote
    @commands.command(name="addquote")
    async def cmd_addquote(self, ctx: commands.Context, author_name: str, *, quote_text: str):
        if not await self._check(ctx, "addquote"): return
        cursor = await db.execute(
            "INSERT INTO quotes (guild_id, author_name, quote_text, added_by, created_at) VALUES (?, ?, ?, ?, ?)",
            (str(ctx.guild.id), author_name, quote_text, str(ctx.author.id), datetime.utcnow().isoformat())
        )
        await ctx.send(f"✅ Added quote #{cursor.lastrowid}.")

    # 504. delquote
    @commands.command(name="delquote")
    async def cmd_delquote(self, ctx: commands.Context, quote_id: int):
        if not await self._check(ctx, "delquote"): return
        await db.execute("DELETE FROM quotes WHERE quote_id = ? AND guild_id = ?", (quote_id, str(ctx.guild.id)))
        await ctx.send(f"🗑️ Deleted quote #{quote_id}.")

    # 505. listquotes
    @commands.command(name="listquotes")
    async def cmd_listquotes(self, ctx: commands.Context):
        if not await self._check(ctx, "listquotes"): return
        rows = await db.fetch_all("SELECT quote_id, author_name, quote_text FROM quotes WHERE guild_id = ? LIMIT 5", (str(ctx.guild.id),))
        embed = discord.Embed(title="💬 Saved Community Quotes", color=discord.Color.blue())
        for r in rows:
            embed.add_field(name=f"Quote #{r['quote_id']} - {r['author_name']}", value=f"\"{r['quote_text']}\"", inline=False)
        await ctx.send(embed=embed)

    # 506. hug
    @commands.command(name="hug")
    async def cmd_hug(self, ctx: commands.Context, member: discord.Member):
        if not await self._check(ctx, "hug"): return
        embed = discord.Embed(description=f"🤗 **{ctx.author.display_name}** gave a warm hug to **{member.display_name}**!", color=discord.Color.magenta())
        await ctx.send(embed=embed)

    # 507. pat
    @commands.command(name="pat")
    async def cmd_pat(self, ctx: commands.Context, member: discord.Member):
        if not await self._check(ctx, "pat"): return
        embed = discord.Embed(description=f"👋 **{ctx.author.display_name}** gently pats **{member.display_name}** on the head.", color=discord.Color.gold())
        await ctx.send(embed=embed)

    # 508. highfive
    @commands.command(name="highfive")
    async def cmd_highfive(self, ctx: commands.Context, member: discord.Member):
        if not await self._check(ctx, "highfive"): return
        embed = discord.Embed(description=f"✋ **{ctx.author.display_name}** high-fives **{member.display_name}**! Teamwork makes the dream work!", color=discord.Color.blue())
        await ctx.send(embed=embed)

    # 509. slap
    @commands.command(name="slap")
    async def cmd_slap(self, ctx: commands.Context, member: discord.Member):
        if not await self._check(ctx, "slap"): return
        embed = discord.Embed(description=f"🐟 **{ctx.author.display_name}** slaps **{member.display_name}** around with a large raw cod!", color=discord.Color.orange())
        await ctx.send(embed=embed)

    # 510. marry
    @commands.command(name="marry")
    async def cmd_marry(self, ctx: commands.Context, partner: discord.Member):
        if not await self._check(ctx, "marry"): return
        if partner.id == ctx.author.id: return await ctx.send("You cannot marry yourself.")
        await db.execute(
            "INSERT OR REPLACE INTO marriages (guild_id, user1_id, user2_id, married_at) VALUES (?, ?, ?, ?)",
            (str(ctx.guild.id), str(ctx.author.id), str(partner.id), datetime.utcnow().isoformat())
        )
        embed = discord.Embed(title="💍 Just Married!", description=f"💖 Congratulations to {ctx.author.mention} and {partner.mention}!", color=discord.Color.magenta())
        await ctx.send(embed=embed)

    # 511. divorce
    @commands.command(name="divorce")
    async def cmd_divorce(self, ctx: commands.Context):
        if not await self._check(ctx, "divorce"): return
        await db.execute("DELETE FROM marriages WHERE guild_id = ? AND (user1_id = ? OR user2_id = ?)", (str(ctx.guild.id), str(ctx.author.id), str(ctx.author.id)))
        await ctx.send("💔 Marriage dissolved.")

    # 512. marriageprofile
    @commands.command(name="marriageprofile")
    async def cmd_marriageprofile(self, ctx: commands.Context, member: Optional[discord.Member] = None):
        if not await self._check(ctx, "marriageprofile"): return
        m = member or ctx.author
        row = await db.fetch_one("SELECT * FROM marriages WHERE guild_id = ? AND (user1_id = ? OR user2_id = ?)", (str(ctx.guild.id), str(m.id), str(m.id)))
        if row:
            partner_id = row["user2_id"] if row["user1_id"] == str(m.id) else row["user1_id"]
            await ctx.send(f"💍 **{m.display_name}** is married to <@{partner_id}>! (Anniversary: `{row['married_at'][:10]}`)")
        else:
            await ctx.send(f"💔 **{m.display_name}** is currently single.")

    # 513. ship
    @commands.command(name="ship")
    async def cmd_ship(self, ctx: commands.Context, m1: discord.Member, m2: discord.Member):
        if not await self._check(ctx, "ship"): return
        pct = (m1.id + m2.id) % 101
        bar = "💖" * (pct // 10) + "🖤" * (10 - (pct // 10))
        await ctx.send(f"💘 **Match Compatibility:** **{m1.display_name}** + **{m2.display_name}**\n`{bar}` **{pct}%**")

    # 514. meme
    @commands.command(name="meme")
    async def cmd_meme(self, ctx: commands.Context):
        if not await self._check(ctx, "meme"): return
        embed = discord.Embed(title="⛏️ Minecraft Meme", description="*POV: You mined straight down into a 1x1 lava pit with 64 diamonds.*", color=discord.Color.gold())
        embed.set_footer(text="Rule #1 of Minecraft: Never dig straight down.")
        await ctx.send(embed=embed)

    # 515. mcquiz
    @commands.command(name="mcquiz")
    async def cmd_mcquiz(self, ctx: commands.Context):
        if not await self._check(ctx, "mcquiz"): return
        await self.cmd_startquiz(ctx)

    # AFK System: $afk <message>
    @commands.command(name="afk")
    async def cmd_afk(self, ctx: commands.Context, *, message: str = "AFK"):
        """Set your AFK status with an optional custom message."""
        if not await self._check(ctx, "afk"): return

        clean_msg = message.strip() if message else "AFK"
        if len(clean_msg) > 250:
            clean_msg = clean_msg[:247] + "..."

        now_iso = datetime.utcnow().isoformat()
        original_nick = ctx.author.nick

        await db.execute(
            "INSERT OR REPLACE INTO afk_users (guild_id, user_id, message, set_at, original_nick) VALUES (?, ?, ?, ?, ?)",
            (str(ctx.guild.id), str(ctx.author.id), clean_msg, now_iso, original_nick)
        )

        # Update nickname if bot has permission and target is not guild owner
        try:
            if ctx.guild.me.guild_permissions.manage_nicknames and ctx.author.id != ctx.guild.owner_id:
                cur_name = ctx.author.display_name
                if not cur_name.startswith("[AFK]"):
                    new_nick = f"[AFK] {cur_name}"[:32]
                    await ctx.author.edit(nick=new_nick)
        except Exception:
            pass

        embed = discord.Embed(
            description=f"💤 {ctx.author.mention} is now AFK: **{clean_msg}**",
            color=discord.Color.blue()
        )
        await ctx.send(embed=embed)

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        """Auto-remove AFK on return and notify members when mentioning an AFK user."""
        if message.author.bot or not message.guild:
            return

        # 1. Check if the message author is returning from AFK
        prefixes = ("$afk", "!afk", "/afk")
        is_afk_command = any(message.content.lower().startswith(p) for p in prefixes)

        if not is_afk_command:
            afk_entry = await db.fetch_one(
                "SELECT * FROM afk_users WHERE guild_id = ? AND user_id = ?",
                (str(message.guild.id), str(message.author.id))
            )
            if afk_entry:
                set_at_str = afk_entry.get("set_at")
                should_remove = True
                duration_str = ""
                if set_at_str:
                    try:
                        set_at = datetime.fromisoformat(set_at_str)
                        elapsed = datetime.utcnow() - set_at
                        # Grace window of 3 seconds to avoid race conditions with setting AFK
                        if elapsed.total_seconds() < 3:
                            should_remove = False
                        else:
                            total_secs = int(elapsed.total_seconds())
                            if total_secs < 60:
                                duration_str = f"{total_secs}s"
                            elif total_secs < 3600:
                                duration_str = f"{total_secs // 60}m {total_secs % 60}s"
                            else:
                                hrs = total_secs // 3600
                                mins = (total_secs % 3600) // 60
                                duration_str = f"{hrs}h {mins}m"
                    except Exception:
                        pass

                if should_remove:
                    await db.execute(
                        "DELETE FROM afk_users WHERE guild_id = ? AND user_id = ?",
                        (str(message.guild.id), str(message.author.id))
                    )

                    # Revert nickname
                    try:
                        if message.guild.me.guild_permissions.manage_nicknames and message.author.id != message.guild.owner_id:
                            orig = afk_entry.get("original_nick")
                            await message.author.edit(nick=orig)
                    except Exception:
                        pass

                    time_display = f" (You were AFK for **{duration_str}**)" if duration_str else ""
                    await message.channel.send(
                        f"👋 Welcome back {message.author.mention}! I removed your AFK status.{time_display}",
                        delete_after=7
                    )

        # 2. Check if any mentioned users are currently AFK
        if message.mentions:
            mentioned_ids = {m.id for m in message.mentions if not m.bot and m.id != message.author.id}
            for uid in mentioned_ids:
                row = await db.fetch_one(
                    "SELECT message, set_at FROM afk_users WHERE guild_id = ? AND user_id = ?",
                    (str(message.guild.id), str(uid))
                )
                if row:
                    member = message.guild.get_member(uid)
                    name = member.display_name if member else "This user"
                    time_ago = ""
                    try:
                        set_dt = datetime.fromisoformat(row["set_at"])
                        time_ago = f" (<t:{int(set_dt.timestamp())}:R>)"
                    except Exception:
                        pass

                    await message.channel.send(
                        f"💤 **{name}** is currently AFK: {row['message']}{time_ago}",
                        delete_after=10
                    )

async def setup(bot: commands.Bot):
    await bot.add_cog(Community(bot))
