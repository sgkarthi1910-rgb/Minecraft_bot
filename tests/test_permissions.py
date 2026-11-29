"""
Test Suite: Verify Centralized Permission Manager and Staff Hierarchy enforcement.
"""
import asyncio
import os
import sys
import unittest
from unittest.mock import MagicMock, AsyncMock

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

import discord
from bot.permissions.hierarchy import AuthorityLevel, resolve_member_authority
from bot.permissions.permission_manager import permission_manager
from bot.core.database import db

class TestPermissionManager(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await db.init_schema()

        # Mock Guild
        self.guild = MagicMock(spec=discord.Guild)
        self.guild.id = 123456789012345678
        self.guild.owner_id = 1000

        # Mock Bot Member
        self.bot_member = MagicMock(spec=discord.Member)
        self.bot_member.id = 9999
        self.bot_member.guild_permissions.administrator = True
        self.bot_member.top_role.position = 100
        self.guild.me = self.bot_member

        # Mock Owner Member (Level 1)
        self.owner_member = MagicMock(spec=discord.Member)
        self.owner_member.id = 1000
        self.owner_member.guild = self.guild
        self.owner_member.roles = []
        self.owner_member.guild_permissions = discord.Permissions.all()
        self.owner_member.top_role.position = 90

        # Mock Leader Member (Level 2)
        self.leader_role = MagicMock(spec=discord.Role)
        self.leader_role.id = 2000
        self.leader_member = MagicMock(spec=discord.Member)
        self.leader_member.id = 2001
        self.leader_member.guild = self.guild
        self.leader_member.roles = [self.leader_role]
        self.leader_member.guild_permissions = discord.Permissions.all()
        self.leader_member.top_role.position = 80

        # Mock Moderator Member (Level 5)
        self.mod_role = MagicMock(spec=discord.Role)
        self.mod_role.id = 5000
        self.mod_member = MagicMock(spec=discord.Member)
        self.mod_member.id = 5001
        self.mod_member.guild = self.guild
        self.mod_member.roles = [self.mod_role]
        self.mod_member.guild_permissions = discord.Permissions(
            ban_members=True, kick_members=True, manage_roles=True, manage_messages=True
        )
        self.mod_member.top_role.position = 50

        # Mock Regular Member (Level 8)
        self.regular_member = MagicMock(spec=discord.Member)
        self.regular_member.id = 8001
        self.regular_member.guild = self.guild
        self.regular_member.roles = []
        self.regular_member.guild_permissions = discord.Permissions(send_messages=True, read_messages=True, connect=True, speak=True)
        self.regular_member.top_role.position = 10

        # Store hierarchy roles in DB
        await db.execute(
            "INSERT OR REPLACE INTO staff_hierarchy (guild_id, level, role_id) VALUES (?, 2, ?), (?, 5, ?)",
            (str(self.guild.id), str(self.leader_role.id), str(self.guild.id), str(self.mod_role.id))
        )

    async def test_resolved_authorities(self):
        owner_auth = await resolve_member_authority(self.owner_member, self.guild)
        self.assertEqual(owner_auth, AuthorityLevel.SERVER_OWNER)

        leader_auth = await resolve_member_authority(self.leader_member, self.guild)
        self.assertEqual(leader_auth, AuthorityLevel.LEADERS)

        mod_auth = await resolve_member_authority(self.mod_member, self.guild)
        self.assertEqual(mod_auth, AuthorityLevel.MODERATORS)

        reg_auth = await resolve_member_authority(self.regular_member, self.guild)
        self.assertEqual(reg_auth, AuthorityLevel.REGULAR_MEMBERS)

    async def test_moderator_cannot_punish_leader_or_owner(self):
        """Test that lower staff cannot punish higher staff or server owner."""
        # Mod trying to ban Server Owner -> DENIED
        res_owner = await permission_manager.check_permission(
            self.guild, self.mod_member, "ban", target=self.owner_member
        )
        self.assertFalse(res_owner.allowed)
        self.assertIn("cannot execute moderation actions against the Server Owner", res_owner.reason)

        # Mod trying to ban Leader -> DENIED
        res_leader = await permission_manager.check_permission(
            self.guild, self.mod_member, "ban", target=self.leader_member
        )
        self.assertFalse(res_leader.allowed)
        self.assertIn("Hierarchy violation", res_leader.reason)

        # Mod trying to ban Regular Member -> ALLOWED
        res_reg = await permission_manager.check_permission(
            self.guild, self.mod_member, "ban", target=self.regular_member
        )
        self.assertTrue(res_reg.allowed)

    async def test_regular_member_cannot_use_staff_commands(self):
        """Test that regular members cannot use moderation or administration commands."""
        res_ban = await permission_manager.check_permission(
            self.guild, self.regular_member, "ban"
        )
        self.assertFalse(res_ban.allowed)

        res_purge = await permission_manager.check_permission(
            self.guild, self.regular_member, "purge"
        )
        self.assertFalse(res_purge.allowed)

        # Regular member CAN use public community commands
        res_help = await permission_manager.check_permission(
            self.guild, self.regular_member, "help"
        )
        self.assertTrue(res_help.allowed)

        res_play = await permission_manager.check_permission(
            self.guild, self.regular_member, "play"
        )
        self.assertTrue(res_play.allowed)

    async def asyncTearDown(self):
        await db.close()

if __name__ == "__main__":
    unittest.main()
