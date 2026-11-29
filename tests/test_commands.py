"""
Test Suite: Verify that all 12 cogs load without errors and all 600 commands
are registered as active command handlers on the Bot instance.
"""
import asyncio
import json
import os
import sys
import unittest

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

import discord
from discord.ext import commands

from bot.main import EXTENSIONS, bot
from bot.core.database import db

CATALOG_PATH = os.path.join(BASE_DIR, "commands_catalog.json")

class TestCommandRegistration(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await db.init_schema()
        # Load extensions if not already loaded
        for ext in EXTENSIONS:
            if ext not in bot.extensions:
                await bot.load_extension(ext)

    async def test_all_extensions_loaded(self):
        """Confirm all 14 core and cog modules are loaded."""
        self.assertEqual(len(bot.extensions), len(EXTENSIONS))
        for ext in EXTENSIONS:
            self.assertIn(ext, bot.extensions)

    async def test_all_600_commands_registered(self):
        """Verify that every command defined in commands_catalog.json is registered on the bot."""
        with open(CATALOG_PATH, "r", encoding="utf-8") as f:
            catalog = json.load(f)

        registered_command_names = {c.name.lower() for c in bot.commands}
        
        missing_commands = []
        for cmd in catalog:
            name = cmd["name"].lower()
            if name not in registered_command_names:
                missing_commands.append(f"#{cmd['id']}: !{name} ({cmd['module']})")

        self.assertEqual(
            len(missing_commands), 0,
            f"Missing {len(missing_commands)} commands out of 600:\n" + "\n".join(missing_commands[:20])
        )
        print(f"Verified: All {len(catalog)} catalog commands are registered on the bot!")

    async def test_command_callbacks(self):
        """Verify that every command has a callable asynchronous callback."""
        with open(CATALOG_PATH, "r", encoding="utf-8") as f:
            catalog = json.load(f)

        for cmd in catalog:
            name = cmd["name"].lower()
            bot_cmd = bot.get_command(name)
            self.assertIsNotNone(bot_cmd, f"Command {name} could not be retrieved from bot")
            self.assertTrue(callable(bot_cmd.callback), f"Callback for {name} is not callable")

    async def asyncTearDown(self):
        await db.close()

if __name__ == "__main__":
    unittest.main()
