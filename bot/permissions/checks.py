"""
Command decorators and check utilities for discord.py command handlers.
"""
from functools import wraps
from typing import Optional, Callable
import discord
from discord.ext import commands

from bot.permissions.hierarchy import AuthorityLevel, resolve_member_authority
from bot.permissions.permission_manager import permission_manager
from bot.config import BOT_OWNER_ID

def require_authority(required_level: AuthorityLevel):
    """Decorator for prefix and hybrid commands enforcing minimum authority level."""
    async def predicate(ctx: commands.Context) -> bool:
        if not ctx.guild:
            return False
        if ctx.author.id == BOT_OWNER_ID and BOT_OWNER_ID != 0:
            return True
        actor_auth = await resolve_member_authority(ctx.author, ctx.guild)
        if not actor_auth.can_execute(required_level):
            raise commands.CheckFailure(
                f"You need **{required_level.display_name}** authority or higher to use this command."
            )
        return True
    return commands.check(predicate)

def require_permission(command_name: str):
    """Decorator checking full permission manager pipeline."""
    async def predicate(ctx: commands.Context) -> bool:
        result = await permission_manager.check_permission(
            guild=ctx.guild,
            actor=ctx.author,
            command_name=command_name,
            channel=ctx.channel
        )
        if not result.allowed:
            raise commands.CheckFailure(result.reason)
        return True
    return commands.check(predicate)

def is_bot_owner():
    """Restricts command execution strictly to bot owner ID."""
    async def predicate(ctx: commands.Context) -> bool:
        if ctx.author.id == BOT_OWNER_ID and BOT_OWNER_ID != 0:
            return True
        raise commands.CheckFailure("This command is exclusively restricted to the Bot Owner.")
    return commands.check(predicate)
