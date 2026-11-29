"""
Centralized Permission Manager enforcing all 8 authority layers and audit logging.
"""
from dataclasses import dataclass
import json
from pathlib import Path
from typing import Optional, Union, List
import discord
from discord.ext import commands

from bot.config import BOT_OWNER_ID
from bot.core.database import db
from bot.permissions.hierarchy import AuthorityLevel, resolve_member_authority

# Load static catalog and permission matrix
CATALOG_PATH = Path(__file__).resolve().parent.parent.parent / "commands_catalog.json"
MATRIX_PATH = Path(__file__).resolve().parent.parent.parent / "permission_matrix.json"

_PERMISSION_MATRIX = {}
if MATRIX_PATH.exists():
    with open(MATRIX_PATH, "r", encoding="utf-8") as f:
        _PERMISSION_MATRIX = json.load(f)

@dataclass
class PermissionCheckResult:
    allowed: bool
    reason: str
    required_authority: AuthorityLevel
    actor_authority: AuthorityLevel

class PermissionManager:
    def __init__(self):
        self.matrix = _PERMISSION_MATRIX

    def get_command_spec(self, command_name: str) -> Optional[dict]:
        cmd = command_name.lower()
        if cmd in self.matrix:
            return self.matrix[cmd]
        aliases = {
            "announcement": "announce",
            "ann": "announce",
            "command": "announce",
        }
        target = aliases.get(cmd)
        if target and target in self.matrix:
            return self.matrix[target]
        if cmd == "afk":
            return {
                "category": "Community",
                "authority": "Regular Members",
                "discord_permissions": [],
                "confirmation_required": False
            }
        return None

    async def check_permission(
        self,
        guild: discord.Guild,
        actor: Union[discord.Member, discord.User],
        command_name: str,
        target: Optional[Union[discord.Member, discord.User]] = None,
        channel: Optional[discord.abc.GuildChannel] = None
    ) -> PermissionCheckResult:
        """
        Comprehensive check evaluating all 8 security layers.
        """
        cmd_name = command_name.lower()
        spec = self.get_command_spec(cmd_name)

        # 0. Global Bot Owner override
        if actor.id == BOT_OWNER_ID and BOT_OWNER_ID != 0:
            actor_level = AuthorityLevel.SERVER_OWNER
            return PermissionCheckResult(True, "Bot Owner authorization", AuthorityLevel.SERVER_OWNER, actor_level)

        if not guild or not isinstance(actor, discord.Member):
            # Allow informational and general utility queries in direct messages
            if spec and spec.get("category") in ["Utility", "Bot Owner"] and spec.get("authority") == "Regular Members":
                return PermissionCheckResult(True, "Direct Message authorized", AuthorityLevel.REGULAR_MEMBERS, AuthorityLevel.REGULAR_MEMBERS)
            return PermissionCheckResult(False, "This command can only be executed inside a Discord server.", AuthorityLevel.REGULAR_MEMBERS, AuthorityLevel.REGULAR_MEMBERS)

        settings = await db.get_guild_settings(guild.id)

        # 1. Maintenance Mode check
        if settings.get("maintenance_mode", 0) == 1:
            if guild.owner_id != actor.id and actor.id != BOT_OWNER_ID:
                return PermissionCheckResult(False, "Server bot is currently in maintenance mode. Only Server Owner may run commands.", AuthorityLevel.SERVER_OWNER, AuthorityLevel.REGULAR_MEMBERS)

        # 2. Check Command Overrides (enabled / min_authority)
        override = await db.fetch_one(
            "SELECT enabled, min_authority FROM command_overrides WHERE guild_id = ? AND command_name = ?",
            (str(guild.id), cmd_name)
        )
        if override and override.get("enabled", 1) == 0:
            return PermissionCheckResult(False, f"Command '{cmd_name}' has been disabled on this server.", AuthorityLevel.SERVER_OWNER, AuthorityLevel.REGULAR_MEMBERS)

        # Determine required authority
        if override and override.get("min_authority"):
            req_auth = AuthorityLevel.from_string(override["min_authority"])
        elif spec:
            req_auth = AuthorityLevel.from_string(spec.get("authority", "Regular Members"))
        else:
            # Deny by default if command not recognized or missing spec
            return PermissionCheckResult(False, f"Command '{cmd_name}' is not registered or authorized.", AuthorityLevel.SERVER_OWNER, AuthorityLevel.REGULAR_MEMBERS)

        # 3. Resolve Actor Authority
        actor_auth = await resolve_member_authority(actor, guild)

        # Check Authority Level
        if not actor_auth.can_execute(req_auth):
            return PermissionCheckResult(
                False,
                f"Insufficient staff rank. Required: **{req_auth.display_name}** (Rank {req_auth.value}), Your rank: **{actor_auth.display_name}** (Rank {actor_auth.value}).",
                req_auth,
                actor_auth
            )

        # 4. Discord Permissions check
        if spec and spec.get("discord_permissions"):
            channel_perms = channel.permissions_for(actor) if channel else actor.guild_permissions
            for perm in spec["discord_permissions"]:
                if not getattr(channel_perms, perm, False) and not actor.guild_permissions.administrator and actor.id != guild.owner_id:
                    return PermissionCheckResult(
                        False,
                        f"Missing required Discord permission: `{perm}`.",
                        req_auth,
                        actor_auth
                    )

        # 5. Channel Restrictions & Automod/Log Ignore check
        if channel:
            ignored_channels = json.loads(settings.get("ignored_channels_json") or "[]")
            if str(channel.id) in ignored_channels and actor_auth.value > AuthorityLevel.HEAD_MODERATORS.value:
                return PermissionCheckResult(
                    False,
                    "Commands are restricted in this ignored channel.",
                    req_auth,
                    actor_auth
                )

        # 6. Target Member Hierarchy & Protection Check
        if target and isinstance(target, discord.Member):
            # Cannot punish server owner
            if target.id == guild.owner_id:
                return PermissionCheckResult(
                    False,
                    "Action denied: You cannot execute moderation actions against the Server Owner.",
                    req_auth,
                    actor_auth
                )

            target_auth = await resolve_member_authority(target, guild)
            # Actor must strictly outrank target
            if not actor_auth.has_authority_over(target_auth):
                return PermissionCheckResult(
                    False,
                    f"Hierarchy violation: You cannot act against a member of equal or higher rank (**{target_auth.display_name}**).",
                    req_auth,
                    actor_auth
                )

            # Check bot's role hierarchy relative to target
            bot_member = guild.me
            if bot_member and hasattr(bot_member, "top_role") and hasattr(target, "top_role"):
                bot_pos = getattr(bot_member.top_role, "position", 0)
                target_pos = getattr(target.top_role, "position", 0)
                if bot_pos <= target_pos and target.id != bot_member.id:
                    # If destructive moderation action requiring role manipulation
                    if spec and any(p in spec.get("discord_permissions", []) for p in ["ban_members", "kick_members", "manage_roles", "moderate_members"]):
                        return PermissionCheckResult(
                            False,
                            "Discord role hierarchy error: The bot's highest role is not above the target member.",
                            req_auth,
                            actor_auth
                        )

        # 7. Bot permissions check
        if spec and spec.get("discord_permissions") and guild.me:
            bot_perms = channel.permissions_for(guild.me) if channel else guild.me.guild_permissions
            for perm in spec["discord_permissions"]:
                if not getattr(bot_perms, perm, False) and not guild.me.guild_permissions.administrator:
                    return PermissionCheckResult(
                        False,
                        f"The bot is missing required Discord permission: `{perm}`.",
                        req_auth,
                        actor_auth
                    )

        # All checks passed!
        return PermissionCheckResult(True, "Authorized", req_auth, actor_auth)

permission_manager = PermissionManager()
