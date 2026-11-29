"""
Comprehensive Execution Test Suite:
Invokes every single one of the 600 commands with mocked Discord context
to ensure zero syntax errors, missing variables, type errors, or runtime crashes.
"""
import asyncio
import inspect
from unittest.mock import AsyncMock, MagicMock, patch
import os
import sys

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

import discord
from discord.ext import commands
from bot.main import bot, EXTENSIONS
from bot.core.database import db
from bot.services.minecraft_service import minecraft_service
from bot.services.music_service import music_service, Track

# Patch View.wait so ConfirmView returns immediately with confirmation
async def mock_view_wait(self):
    self.value = True
    return True

discord.ui.View.wait = mock_view_wait

def create_mock_context():
    guild = MagicMock(spec=discord.Guild)
    guild.id = 123456789012345678
    guild.name = "Test Minecraft SMP"
    guild.owner_id = 999999999
    guild.member_count = 50
    guild.created_at = discord.utils.utcnow()
    guild.icon = None

    owner = MagicMock(spec=discord.Member)
    owner.id = 999999999
    owner.name = "ServerOwner"
    owner.display_name = "ServerOwner"
    owner.mention = "<@999999999>"
    owner.guild = guild
    owner.bot = False
    perms = discord.Permissions.all()
    owner.guild_permissions = perms
    owner_role = MagicMock(spec=discord.Role)
    owner_role.id = 999999991
    owner_role.position = 99
    owner.roles = [owner_role]
    owner.top_role = owner_role
    owner.display_avatar = MagicMock()
    owner.display_avatar.url = "https://example.com/avatar.png"
    owner.avatar = MagicMock()
    owner.avatar.url = "https://example.com/avatar.png"
    owner.joined_at = discord.utils.utcnow()
    owner.created_at = discord.utils.utcnow()
    owner.voice = None

    target = MagicMock(spec=discord.Member)
    target.id = 888888888
    target.name = "RegularUser"
    target.display_name = "RegularUser"
    target.mention = "<@888888888>"
    target.guild = guild
    target.bot = False
    target.guild_permissions = discord.Permissions.none()
    target_role = MagicMock(spec=discord.Role)
    target_role.id = 888888881
    target_role.position = 1
    target.roles = [target_role]
    target.top_role = target_role
    target.display_avatar = MagicMock()
    target.display_avatar.url = "https://example.com/avatar.png"
    target.avatar = MagicMock()
    target.avatar.url = "https://example.com/avatar.png"
    target.joined_at = discord.utils.utcnow()
    target.created_at = discord.utils.utcnow()
    target.voice = None
    target.timeout = AsyncMock()
    target.kick = AsyncMock()
    target.ban = AsyncMock()
    target.add_roles = AsyncMock()
    target.remove_roles = AsyncMock()
    target.edit = AsyncMock()

    bot_member = MagicMock(spec=discord.Member)
    bot_member.id = 777777777
    bot_member.name = "MinecraftBot"
    bot_member.guild_permissions = perms
    bot_role = MagicMock(spec=discord.Role)
    bot_role.id = 777777771
    bot_role.position = 98
    bot_member.roles = [bot_role]
    bot_member.top_role = bot_role
    guild.me = bot_member

    channel = MagicMock(spec=discord.TextChannel)
    channel.id = 111111111
    channel.name = "general"
    channel.guild = guild
    channel.mention = "<#111111111>"
    channel.send = AsyncMock()
    channel.purge = AsyncMock(return_value=[])
    channel.set_permissions = AsyncMock()
    channel.clone = AsyncMock(return_value=channel)
    channel.delete = AsyncMock()
    channel.edit = AsyncMock()
    channel.create_invite = AsyncMock(return_value=MagicMock(url="https://discord.gg/test"))
    channel.permissions_for = MagicMock(return_value=perms)

    voice_channel = MagicMock(spec=discord.VoiceChannel)
    voice_channel.id = 333333333
    voice_channel.name = "General Voice"
    voice_channel.guild = guild
    voice_channel.members = [target]
    voice_channel.set_permissions = AsyncMock()

    role = MagicMock(spec=discord.Role)
    role.id = 555555555
    role.name = "Moderator"
    role.mention = "<@&555555555>"
    role.guild = guild
    role.position = 5
    role.delete = AsyncMock()
    role.edit = AsyncMock()

    guild.get_member = MagicMock(side_effect=lambda mid: target if str(mid) == str(target.id) else (owner if str(mid) == str(owner.id) else target))
    guild.get_channel = MagicMock(return_value=channel)
    guild.get_role = MagicMock(return_value=role)
    guild.channels = [channel, voice_channel]
    guild.text_channels = [channel]
    guild.voice_channels = [voice_channel]
    guild.roles = [owner_role, bot_role, role, target_role]
    guild.members = [owner, bot_member, target]
    guild.ban = AsyncMock()
    guild.unban = AsyncMock()
    guild.kick = AsyncMock()
    guild.create_text_channel = AsyncMock(return_value=channel)
    guild.create_voice_channel = AsyncMock(return_value=voice_channel)
    guild.create_role = AsyncMock(return_value=role)
    guild.invites = AsyncMock(return_value=[])
    guild.bans = AsyncMock(return_value=[])

    ctx = MagicMock(spec=commands.Context)
    ctx.guild = guild
    ctx.author = owner
    ctx.channel = channel
    ctx.bot = bot
    ctx.send = AsyncMock()
    ctx.reply = AsyncMock()
    msg = MagicMock(spec=discord.Message)
    msg.guild = guild
    msg.author = owner
    msg.channel = channel
    msg.content = "!cmd"
    msg.attachments = []
    msg.delete = AsyncMock()
    ctx.message = msg

    return ctx, owner, target, channel, role

async def test_all():
    await db.init_schema()
    for ext in EXTENSIONS:
        if ext not in bot.extensions:
            await bot.load_extension(ext)

    # Patch network services so calls return immediately
    minecraft_service.ping_java = AsyncMock(return_value={
        "online": True, "version": "1.20.4", "players_online": 5, "players_max": 100,
        "motd": "Test SMP", "latency_ms": 12, "sample_players": ["Alex", "Steve"], "plugins": []
    })
    minecraft_service.ping_bedrock = AsyncMock(return_value={
        "online": True, "version": "1.20.4", "players_online": 3, "players_max": 50,
        "motd": "Bedrock SMP", "latency_ms": 20, "gamemode": "Survival"
    })
    minecraft_service.lookup_user = AsyncMock(return_value={
        "name": "Steve", "uuid": "8667ba71b85a4004af54457a9734eed7", "avatar_url": "https://example.com/avatar.png"
    })
    minecraft_service.execute_rcon = AsyncMock(return_value="RCON OK: Simulated response")
    music_service.search_or_resolve = AsyncMock(return_value=Track(
        title="Test Song", url="https://example.com/song.mp3", author="Artist",
        duration_seconds=180, requester_id=123, requester_name="Tester"
    ))

    # Fast forward sleeps
    async def fast_sleep(sec, *args, **kwargs):
        return

    ctx, owner, target, channel, role = create_mock_context()

    failures = []
    successes = 0

    all_commands = list(bot.commands)
    print(f"Total commands to test: {len(all_commands)}", flush=True)

    with patch("asyncio.sleep", side_effect=fast_sleep):
        for idx, cmd in enumerate(all_commands, 1):
            sig = inspect.signature(cmd.callback)
            params = list(sig.parameters.values())[2:] # skip self, ctx

            args = []
            kwargs = {}

            for p in params:
                p_name = p.name.lower()
                annot = p.annotation

                if "member" in p_name or annot in (discord.Member, "discord.Member"):
                    val = target
                elif "user" in p_name or annot in (discord.User, "discord.User"):
                    val = target
                elif "channel" in p_name or annot in (discord.TextChannel, discord.VoiceChannel, "discord.TextChannel"):
                    val = channel
                elif "role" in p_name or annot in (discord.Role, "discord.Role"):
                    val = role
                elif annot in (int, "int") or any(k in p_name for k in ["amount", "limit", "count", "page", "case_id", "warning_id", "hours", "days", "minutes", "seconds", "rate", "stars"]):
                    val = 1
                elif annot in (float, "float") or "multiplier" in p_name:
                    val = 1.0
                elif annot in (bool, "bool"):
                    val = True
                elif "duration" in p_name or "time" in p_name:
                    val = "10m"
                elif "color" in p_name:
                    val = "#3498db"
                elif "url" in p_name:
                    val = "https://example.com/image.png"
                else:
                    val = "test_arg"

                if p.kind == inspect.Parameter.VAR_POSITIONAL:
                    args.append(val)
                elif p.kind == inspect.Parameter.KEYWORD_ONLY or p.default != inspect.Parameter.empty:
                    kwargs[p.name] = val
                else:
                    args.append(val)

            cog = cmd.cog
            try:
                ctx.send.reset_mock()
                res = cmd.callback(cog, ctx, *args, **kwargs)
                if inspect.isawaitable(res):
                    await asyncio.wait_for(res, timeout=1.0)
                successes += 1
            except Exception as e:
                import traceback
                tb = traceback.format_exc()
                failures.append((cmd.name, type(e).__name__, str(e), tb))

    print(f"\n==========================================", flush=True)
    print(f"TEST RESULTS: {successes} Passed / {len(failures)} Failed out of {len(all_commands)}", flush=True)
    print(f"==========================================", flush=True)

    if failures:
        print(f"\nFound {len(failures)} Failures:", flush=True)
        for name, err_type, err_msg, tb in failures:
            print(f"- Command '!{name}': [{err_type}] {err_msg}")
            tb_lines = [l for l in tb.strip().splitlines() if "bot/" in l or "File " in l]
            print("   " + "\n   ".join(tb_lines[-3:]))

    await db.close()
    return len(failures) == 0

if __name__ == "__main__":
    success = asyncio.run(test_all())
    sys.exit(0 if success else 1)
