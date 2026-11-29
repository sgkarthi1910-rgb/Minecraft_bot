"""
Advanced Ticket Service handling channel lifecycle, transcripts, notes, tags, and ratings.
"""
from datetime import datetime
import html
from typing import Optional, List, Dict, Any
import discord

from bot.core.database import db

class TicketService:
    async def create_ticket(
        self,
        guild: discord.Guild,
        creator: discord.Member,
        subject: str = "General Support",
        category_name: str = "general"
    ) -> discord.TextChannel:
        """Create ticket channel with secure permission overwrites."""
        settings = await db.get_guild_settings(guild.id)
        parent_cat_id = settings.get("ticket_category_id")
        staff_role_id = settings.get("ticket_staff_role_id")

        parent_category = None
        if parent_cat_id:
            parent_category = guild.get_channel(int(parent_cat_id))

        # Channel permissions: @everyone denies view, creator allows view/send, staff allows view/send, bot allows manage
        overwrites = {
            guild.default_role: discord.PermissionOverwrite(read_messages=False, view_channel=False),
            creator: discord.PermissionOverwrite(read_messages=True, send_messages=True, attach_files=True, embed_links=True),
            guild.me: discord.PermissionOverwrite(read_messages=True, send_messages=True, manage_channels=True, manage_messages=True)
        }

        if staff_role_id:
            staff_role = guild.get_role(int(staff_role_id))
            if staff_role:
                overwrites[staff_role] = discord.PermissionOverwrite(read_messages=True, send_messages=True, manage_messages=True)

        chan_name = f"ticket-{creator.name[:10]}-{datetime.utcnow().strftime('%H%M')}"
        channel = await guild.create_text_channel(
            name=chan_name,
            category=parent_category if isinstance(parent_category, discord.CategoryChannel) else None,
            overwrites=overwrites,
            topic=f"Ticket for {creator.mention} | Subject: {subject}"
        )

        now = datetime.utcnow().isoformat()
        cursor = await db.execute(
            """INSERT INTO tickets 
            (guild_id, channel_id, creator_id, subject, category, created_at, status)
            VALUES (?, ?, ?, ?, ?, ?, 'open')""",
            (str(guild.id), str(channel.id), str(creator.id), subject, category_name, now)
        )
        ticket_id = cursor.lastrowid

        # Send welcome panel inside ticket channel
        embed = discord.Embed(
            title=f"Support Ticket #{ticket_id}",
            description=f"Welcome {creator.mention}! Staff will assist you shortly.\n**Subject:** {subject}\n**Category:** {category_name}",
            color=discord.Color.blue()
        )
        embed.set_footer(text="Use !ticketclose or the buttons below when done.")
        await channel.send(embed=embed)
        return channel

    async def generate_transcript(self, channel: discord.TextChannel) -> str:
        """Generate formatted HTML transcript of channel messages."""
        messages = []
        async for msg in channel.history(limit=500, oldest_first=True):
            messages.append(msg)

        html_parts = [
            "<!DOCTYPE html>",
            "<html><head><meta charset='utf-8'><title>Ticket Transcript</title>",
            "<style>",
            "body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; background: #2f3136; color: #dcddde; padding: 20px; }",
            ".message { margin-bottom: 12px; padding: 8px; border-bottom: 1px solid #40444b; }",
            ".author { font-weight: bold; color: #fff; margin-right: 8px; }",
            ".timestamp { font-size: 0.8em; color: #72767d; }",
            ".content { margin-top: 4px; white-space: pre-wrap; }",
            "</style></head><body>",
            f"<h2>Ticket Transcript: #{channel.name}</h2>",
            f"<p>Exported at: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')}</p><hr/>"
        ]

        for m in messages:
            author_name = html.escape(m.author.display_name)
            content = html.escape(m.content)
            time_str = m.created_at.strftime("%Y-%m-%d %H:%M")
            html_parts.append(
                f"<div class='message'><span class='author'>{author_name}</span>"
                f"<span class='timestamp'>{time_str}</span>"
                f"<div class='content'>{content}</div></div>"
            )

        html_parts.append("</body></html>")
        transcript_html = "\n".join(html_parts)

        # Store in database
        ticket = await db.fetch_one("SELECT ticket_id FROM tickets WHERE channel_id = ?", (str(channel.id),))
        if ticket:
            tid = ticket["ticket_id"]
            now = datetime.utcnow().isoformat()
            await db.execute(
                "INSERT OR REPLACE INTO ticket_transcripts (ticket_id, guild_id, channel_id, transcript_text, saved_at) VALUES (?, ?, ?, ?, ?)",
                (tid, str(channel.guild.id), str(channel.id), transcript_html, now)
            )

        return transcript_html

ticket_service = TicketService()
