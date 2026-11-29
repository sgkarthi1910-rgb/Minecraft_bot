"""
Staff Hierarchy definitions, authority rank comparisons, and role resolving.
"""
from enum import IntEnum
from typing import Optional, Union
import discord
from bot.config import HIERARCHY_LEVELS, HIERARCHY_NAMES_TO_LEVEL, DEFAULT_STAFF_ROLE_IDS
from bot.core.database import db

class AuthorityLevel(IntEnum):
    SERVER_OWNER = 1
    LEADERS = 2
    HEAD_MODERATORS = 3
    SENIOR_MODERATORS = 4
    MODERATORS = 5
    TRIAL_MODERATORS = 6
    HELPERS = 7
    REGULAR_MEMBERS = 8

    @classmethod
    def from_string(cls, name: str) -> "AuthorityLevel":
        norm = name.strip().lower()
        if norm in HIERARCHY_NAMES_TO_LEVEL:
            return cls(HIERARCHY_NAMES_TO_LEVEL[norm])
        for level in cls:
            if level.name.lower() == norm or level.name.lower().replace("_", " ") == norm:
                return level
        # Default fallback is regular member
        return cls.REGULAR_MEMBERS

    @property
    def display_name(self) -> str:
        return HIERARCHY_LEVELS.get(self.value, "Regular Members")

    def has_authority_over(self, other: "AuthorityLevel") -> bool:
        """
        True if self has strictly higher authority than other.
        Lower numerical value = higher authority rank.
        """
        return self.value < other.value

    def can_execute(self, required_level: "AuthorityLevel") -> bool:
        """
        True if self has at least the required authority level.
        (e.g., Level 1 can execute Level 5 commands).
        """
        return self.value <= required_level.value


async def get_guild_staff_roles(guild_id: int | str) -> dict[int, int]:
    """
    Fetch configured staff role IDs for a guild, falling back to environment config.
    Returns mapping of {level: role_id}.
    """
    gid = str(guild_id)
    rows = await db.fetch_all("SELECT level, role_id FROM staff_hierarchy WHERE guild_id = ?", (gid,))
    roles_map = dict(DEFAULT_STAFF_ROLE_IDS)
    for r in rows:
        try:
            level = int(r["level"])
            role_id = int(r["role_id"])
            if role_id > 0:
                roles_map[level] = role_id
        except (ValueError, TypeError):
            continue
    return roles_map


async def resolve_member_authority(member: Union[discord.Member, discord.User], guild: Optional[discord.Guild] = None) -> AuthorityLevel:
    """
    Determine the member's highest staff authority level.
    """
    if not isinstance(member, discord.Member):
        if guild:
            m = guild.get_member(member.id)
            if m:
                member = m
            else:
                return AuthorityLevel.REGULAR_MEMBERS
        else:
            return AuthorityLevel.REGULAR_MEMBERS

    target_guild = member.guild

    # 1. Server Owner always holds Rank 1
    if target_guild.owner_id == member.id:
        return AuthorityLevel.SERVER_OWNER

    # 2. Check configured staff role IDs in priority order (1 to 7)
    staff_roles = await get_guild_staff_roles(target_guild.id)
    member_role_ids = {r.id for r in member.roles}

    for level in range(1, 8):
        cfg_role_id = staff_roles.get(level, 0)
        if cfg_role_id and cfg_role_id in member_role_ids:
            return AuthorityLevel(level)

    # 3. Check Discord administrator permissions fallback -> Leaders (Rank 2)
    if member.guild_permissions.administrator:
        return AuthorityLevel.LEADERS

    # 4. Check Discord manage_guild permissions fallback -> Head Moderators (Rank 3)
    if member.guild_permissions.manage_guild:
        return AuthorityLevel.HEAD_MODERATORS

    # 5. Check Discord moderate_members / ban permissions fallback -> Moderators (Rank 5)
    if member.guild_permissions.ban_members or member.guild_permissions.moderate_members:
        return AuthorityLevel.MODERATORS

    return AuthorityLevel.REGULAR_MEMBERS
