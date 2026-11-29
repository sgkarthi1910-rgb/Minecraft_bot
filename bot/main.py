"""
Main Entrypoint for the Production All-In-One Minecraft Discord Management Bot.
600 Genuine Functional Commands with Strict Hierarchy Enforcement.
"""
import asyncio
import os
import sys
from pathlib import Path
import discord
from discord.ext import commands

# Ensure project root is in sys.path
BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from bot.config import DISCORD_TOKEN, DEFAULT_PREFIX, BOT_OWNER_ID, LOW_RESOURCE_MODE
from bot.core.database import db
from bot.core.logger import setup_logging
from bot.core.scheduler import TaskScheduler

logger = setup_logging()

async def get_prefix(bot: commands.Bot, message: discord.Message) -> str:
    """Dynamically fetch guild custom prefix with fallback."""
    if not message.guild:
        return DEFAULT_PREFIX
    try:
        settings = await db.get_guild_settings(message.guild.id)
        return settings.get("prefix") or DEFAULT_PREFIX
    except Exception:
        return DEFAULT_PREFIX

intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.guilds = True
intents.voice_states = True
intents.reactions = True

bot = commands.Bot(
    command_prefix=get_prefix,
    intents=intents,
    help_command=None, # Replaced by comprehensive custom catalog help in cogs.utility
    owner_id=BOT_OWNER_ID if BOT_OWNER_ID != 0 else None
)

scheduler = TaskScheduler(bot)

EXTENSIONS = [
    "bot.core.error_handler",
    "bot.core.command_router",
    "bot.cogs.moderation",
    "bot.cogs.administration",
    "bot.cogs.announcements",
    "bot.cogs.tickets",
    "bot.cogs.music",
    "bot.cogs.welcome",
    "bot.cogs.minecraft",
    "bot.cogs.staff",
    "bot.cogs.community",
    "bot.cogs.logging_system",
    "bot.cogs.utility",
    "bot.cogs.owner"
]

@bot.event
async def on_ready():
    logger.info(f"Logged in as {bot.user} (ID: {bot.user.id})")
    logger.info(f"Connected to {len(bot.guilds)} guilds.")
    
    # Start task scheduler
    scheduler.start()

    # Sync slash command tree
    try:
        synced = await bot.tree.sync()
        logger.info(f"Synchronized {len(synced)} application commands across Discord gateway.")
    except Exception as e:
        logger.warning(f"Slash command synchronization notice: {e}")

    # Set initial presence
    await bot.change_presence(
        status=discord.Status.online,
        activity=discord.Game(name=f"Minecraft SMP | {DEFAULT_PREFIX}help")
    )
    logger.info("Bot is ready and operational.")

@bot.event
async def on_member_join(member: discord.Member):
    """Handle new member greetings, autoroles, and logs."""
    try:
        settings = await db.get_guild_settings(member.guild.id)
        
        # Autoroles
        import json
        autoroles = json.loads(settings.get("autoroles_json") or "[]")
        for rid in autoroles:
            role = member.guild.get_role(int(rid))
            if role and member.guild.me.top_role > role:
                await member.add_roles(role, reason="AutoRole on join")

        # Welcome message
        if settings.get("welcome_enabled", 0) == 1:
            cid = settings.get("welcome_channel")
            if cid:
                ch = member.guild.get_channel(int(cid))
                if ch and isinstance(ch, discord.TextChannel):
                    title = settings.get("welcome_title") or f"Welcome to {member.guild.name}!"
                    embed = discord.Embed(
                        title=title,
                        description=f"Welcome {member.mention} to our Minecraft SMP community!\nWe are now at **{member.guild.member_count}** members.",
                        color=discord.Color.from_str(settings.get("welcome_color") or "#2ecc71")
                    )
                    embed.set_thumbnail(url=member.display_avatar.url)
                    img = settings.get("welcome_image")
                    if img: embed.set_image(url=img)
                    await ch.send(embed=embed)

        # Log join
        log_cid = settings.get("member_log_channel") or settings.get("mod_log_channel")
        if log_cid:
            lch = member.guild.get_channel(int(log_cid))
            if lch and isinstance(lch, discord.TextChannel):
                await lch.send(f"📥 **Member Joined:** {member.mention} (`{member.id}`)")
    except Exception as e:
        logger.warning(f"Error handling on_member_join: {e}")

@bot.event
async def on_member_remove(member: discord.Member):
    """Handle member departure logs."""
    try:
        settings = await db.get_guild_settings(member.guild.id)
        if settings.get("leave_enabled", 0) == 1:
            cid = settings.get("leave_channel")
            if cid:
                ch = member.guild.get_channel(int(cid))
                if ch and isinstance(ch, discord.TextChannel):
                    title = settings.get("leave_title") or "Goodbye, Adventurer!"
                    embed = discord.Embed(
                        title=title,
                        description=f"**{member.display_name}** has left the server.",
                        color=discord.Color.from_str(settings.get("leave_color") or "#e74c3c")
                    )
                    await ch.send(embed=embed)
    except Exception as e:
        logger.warning(f"Error handling on_member_remove: {e}")

async def main():
    logger.info("Initializing database...")
    await db.init_schema()

    logger.info("Loading extensions...")
    for ext in EXTENSIONS:
        try:
            await bot.load_extension(ext)
            logger.info(f"Loaded extension: {ext}")
        except Exception as e:
            logger.error(f"Failed to load extension {ext}: {e}", exc_info=True)

    if not DISCORD_TOKEN:
        logger.critical("No DISCORD_TOKEN provided in environment or .env file! Exiting.")
        return

    logger.info("Connecting to Discord Gateway...")
    await bot.start(DISCORD_TOKEN)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Process terminated by user.")
