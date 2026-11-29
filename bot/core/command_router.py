"""
Command Router and Unified Catalog Explorer.
Provides structured slash command groups, autocomplete, and interactive catalog browsing.
"""
import json
from pathlib import Path
from typing import List, Optional, Dict, Any
import discord
from discord import app_commands
from discord.ext import commands

from bot.core.ui import PaginatorView

CATALOG_PATH = Path(__file__).resolve().parent.parent.parent / "commands_catalog.json"

class CommandCatalog:
    def __init__(self):
        self.commands: List[Dict[str, Any]] = []
        self.by_name: Dict[str, Dict[str, Any]] = {}
        self.by_id: Dict[int, Dict[str, Any]] = {}
        self.by_category: Dict[str, List[Dict[str, Any]]] = {}
        self.load()

    def load(self):
        if CATALOG_PATH.exists():
            with open(CATALOG_PATH, "r", encoding="utf-8") as f:
                self.commands = json.load(f)
            for cmd in self.commands:
                self.by_name[cmd["name"].lower()] = cmd
                self.by_id[cmd["id"]] = cmd
                cat = cmd.get("category", "General")
                if cat not in self.by_category:
                    self.by_category[cat] = []
                self.by_category[cat].append(cmd)

            # Register standard aliases for catalog queries
            aliases = {
                "announcement": "announce",
                "ann": "announce",
                "command": "announce",
            }
            for alias, target in aliases.items():
                if target in self.by_name and alias not in self.by_name:
                    self.by_name[alias] = self.by_name[target]

            if "afk" not in self.by_name:
                self.by_name["afk"] = {
                    "id": 999,
                    "name": "afk",
                    "category": "Community",
                    "description": "Set your AFK status with an optional custom message",
                    "arguments": "[message]",
                    "example": "$afk Eating lunch, back in 20 mins",
                    "authority": "Regular Members",
                    "discord_permissions": [],
                    "confirmation_required": False,
                    "enabled": True,
                    "module": "cogs.community"
                }

    def search(self, query: str, limit: int = 25) -> List[Dict[str, Any]]:
        q = query.strip().lower()
        if not q:
            return self.commands[:limit]
        results = []
        for cmd in self.commands:
            if q in cmd["name"].lower() or q in cmd.get("description", "").lower() or q in cmd.get("category", "").lower():
                results.append(cmd)
                if len(results) >= limit:
                    break
        return results

catalog = CommandCatalog()

class CommandRouter(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.hybrid_command(name="catalog", description="Search through all 600 bot command actions.")
    @app_commands.describe(query="Search by command name or category")
    async def cmd_catalog(self, ctx: commands.Context, query: Optional[str] = None):
        """Displays paginated catalog of all 600 bot actions."""
        matches = catalog.search(query or "", limit=100)
        if not matches:
            await ctx.send("No commands found matching that search query.")
            return

        pages = []
        page_size = 8
        for i in range(0, len(matches), page_size):
            chunk = matches[i:i + page_size]
            embed = discord.Embed(
                title=f"📖 Bot Commands Catalog ({len(matches)} Results)",
                description="All commands enforce strict staff hierarchy and role protection.",
                color=discord.Color.blurple()
            )
            for c in chunk:
                embed.add_field(
                    name=f"#{c['id']} !{c['name']} `{c['arguments']}`",
                    value=f"**Category:** {c['category']} | **Authority:** `{c['authority']}`\n{c['description']}",
                    inline=False
                )
            embed.set_footer(text=f"Page {len(pages) + 1} of {((len(matches)-1)//page_size) + 1} | 600 Total Commands")
            pages.append(embed)

        if len(pages) == 1:
            await ctx.send(embed=pages[0])
        else:
            view = PaginatorView(pages, author_id=ctx.author.id)
            await ctx.send(embed=pages[0], view=view)

async def setup(bot: commands.Bot):
    await bot.add_cog(CommandRouter(bot))
