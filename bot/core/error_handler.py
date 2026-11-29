"""
Global Error Handling and Dispatcher for Discord command errors.
"""
import logging
import traceback
import discord
from discord.ext import commands
from bot.core.database import db

logger = logging.getLogger("bot.errors")

class ErrorHandler(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.Cog.listener()
    async def on_command_error(self, ctx: commands.Context, error: Exception):
        """Unified command error listener."""
        # Unpack original exception if wrapped
        if isinstance(error, commands.CommandInvokeError):
            error = error.original

        if isinstance(error, commands.CommandNotFound):
            return # Ignore unknown commands

        if isinstance(error, commands.CheckFailure):
            embed = discord.Embed(
                title="⛔ Access Denied",
                description=str(error) or "You do not possess the required staff authority or permissions to use this command.",
                color=discord.Color.red()
            )
            await ctx.send(embed=embed, delete_after=10)
            return

        if isinstance(error, commands.MissingRequiredArgument):
            embed = discord.Embed(
                title="⚠️ Missing Argument",
                description=f"Missing required argument: `{error.param.name}`\nUse `!cmdinfo {ctx.command.name}` for syntax.",
                color=discord.Color.orange()
            )
            await ctx.send(embed=embed)
            return

        if isinstance(error, commands.BadArgument):
            embed = discord.Embed(
                title="⚠️ Invalid Parameter",
                description=str(error),
                color=discord.Color.orange()
            )
            await ctx.send(embed=embed)
            return

        if isinstance(error, commands.CommandOnCooldown):
            embed = discord.Embed(
                title="⏳ Cooldown Active",
                description=f"Please wait `{error.retry_after:.1f}s` before reusing this command.",
                color=discord.Color.gold()
            )
            await ctx.send(embed=embed, delete_after=5)
            return

        # Unexpected Unhandled Exception
        logger.error(f"Unhandled exception in command {ctx.command}: {error}", exc_info=error)
        err_trace = "".join(traceback.format_exception(type(error), error, error.__traceback__))
        
        # Log error in database
        if ctx.guild:
            await db.log_audit(ctx.guild.id, ctx.author.id, f"ERROR:{ctx.command}", str(error)[:200])

        embed = discord.Embed(
            title="💥 Unexpected Execution Error",
            description=f"An internal error occurred: `{str(error)[:150]}`\nThis incident has been recorded in the audit logs.",
            color=discord.Color.dark_red()
        )
        try:
            await ctx.send(embed=embed)
        except Exception:
            pass

async def setup(bot: commands.Bot):
    await bot.add_cog(ErrorHandler(bot))
