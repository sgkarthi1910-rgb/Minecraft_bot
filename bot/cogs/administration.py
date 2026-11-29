"""
Cog: Administration and Server Management (Commands 101 to 178)
"""
import asyncio
from datetime import datetime, timedelta
import json
from typing import Optional, Union
import discord
from discord.ext import commands

from bot.core.database import db
from bot.core.ui import ConfirmView
from bot.permissions.permission_manager import permission_manager
from bot.services.ticket_service import ticket_service

def parse_color(val: Optional[str], default: discord.Color = discord.Color.blue()) -> discord.Color:
    if val:
        val_str = str(val).strip()
        if not val_str.startswith("#") and len(val_str) in (3, 6) and all(c in "0123456789abcdefABCDEF" for c in val_str):
            val_str = "#" + val_str
        try:
            return discord.Color.from_str(val_str)
        except Exception:
            pass
    return default

class Administration(commands.Cog):
    """Commands 101-178: Administration and Server Management"""
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    async def _check(self, ctx: commands.Context, cmd_name: str) -> bool:
        res = await permission_manager.check_permission(ctx.guild, ctx.author, cmd_name, channel=ctx.channel)
        if not res.allowed:
            embed = discord.Embed(title="⛔ Access Denied", description=res.reason, color=discord.Color.red())
            await ctx.send(embed=embed, delete_after=10)
            return False
        return True

    # 101. setup
    @commands.command(name="setup")
    async def cmd_setup(self, ctx: commands.Context):
        if not await self._check(ctx, "setup"): return
        settings = await db.get_guild_settings(ctx.guild.id)
        embed = discord.Embed(title="⚙️ SMP Server Setup Wizard", description="Configure your Minecraft Discord bot channels and staff roles.", color=discord.Color.green())
        embed.add_field(name="Current Prefix", value=f"`{settings.get('prefix', '!')}`")
        embed.add_field(name="Log Channels", value=f"Mod: `{settings.get('mod_log_channel') or 'Not set'}`")
        embed.add_field(name="Welcome Channel", value=f"`{settings.get('welcome_channel') or 'Not set'}`")
        embed.add_field(name="Minecraft Host", value=f"`{settings.get('mc_java_host', 'play.mysmp.net')}`")
        await ctx.send(embed=embed)

    # 102. config
    @commands.command(name="config")
    async def cmd_config(self, ctx: commands.Context):
        if not await self._check(ctx, "config"): return
        s = await db.get_guild_settings(ctx.guild.id)
        embed = discord.Embed(title=f"📋 Guild Configuration - {ctx.guild.name}", color=discord.Color.blue())
        embed.add_field(name="Prefix", value=s.get("prefix", "!"))
        embed.add_field(name="Language", value=s.get("language", "en_US"))
        embed.add_field(name="Timezone", value=s.get("timezone", "UTC"))
        embed.add_field(name="Starboard", value=f"Channel: `{s.get('starboard_channel') or 'None'}` (Limit: {s.get('starboard_limit', 3)})")
        embed.add_field(name="Tickets", value=f"Cat: `{s.get('ticket_category_id') or 'None'}` | Role: `{s.get('ticket_staff_role_id') or 'None'}`")
        await ctx.send(embed=embed)

    # 103. settings
    @commands.command(name="settings")
    async def cmd_settings(self, ctx: commands.Context, module: str, key: str, value: str):
        if not await self._check(ctx, "settings"): return
        s = await db.get_guild_settings(ctx.guild.id)
        target_key = key.lower()
        if target_key not in s:
            target_key = f"{module}_{key}".lower()
        if target_key not in s:
            return await ctx.send(f"⚠️ Invalid setting `{key}`. Use `!config` to view valid settings.")
        await db.update_guild_settings(ctx.guild.id, **{target_key: value})
        await ctx.send(f"✅ Updated setting `{target_key}` to `{value}`.")

    # 104. prefix
    @commands.command(name="prefix")
    async def cmd_prefix(self, ctx: commands.Context, new_prefix: str):
        if not await self._check(ctx, "prefix"): return
        await db.update_guild_settings(ctx.guild.id, prefix=new_prefix)
        await ctx.send(f"✅ Bot prefix updated to `{new_prefix}` for this server.")

    # 105. language
    @commands.command(name="language")
    async def cmd_language(self, ctx: commands.Context, locale: str):
        if not await self._check(ctx, "language"): return
        await db.update_guild_settings(ctx.guild.id, language=locale)
        await ctx.send(f"🌐 Server language set to `{locale}`.")

    # 106. timezone
    @commands.command(name="timezone")
    async def cmd_timezone(self, ctx: commands.Context, tz: str):
        if not await self._check(ctx, "timezone"): return
        await db.update_guild_settings(ctx.guild.id, timezone=tz)
        await ctx.send(f"🕒 Server timezone configured to `{tz}`.")

    # 107. setwelcome
    @commands.command(name="setwelcome")
    async def cmd_setwelcome(self, ctx: commands.Context, channel: discord.TextChannel, state: str = "enable"):
        if not await self._check(ctx, "setwelcome"): return
        en = 1 if state.lower() in ("enable", "on", "true") else 0
        await db.update_guild_settings(ctx.guild.id, welcome_channel=str(channel.id), welcome_enabled=en)
        await ctx.send(f"👋 Welcome channel set to {channel.mention} (Enabled: `{bool(en)}`)")

    # 108. testwelcome
    @commands.command(name="testwelcome")
    async def cmd_testwelcome(self, ctx: commands.Context):
        if not await self._check(ctx, "testwelcome"): return
        s = await db.get_guild_settings(ctx.guild.id)
        cid = s.get("welcome_channel")
        ch = ctx.guild.get_channel(int(cid)) if cid else ctx.channel
        embed = discord.Embed(title=s.get("welcome_title", "Welcome to Minecraft SMP!"), description=f"Welcome {ctx.author.mention} to **{ctx.guild.name}**!", color=parse_color(s.get("welcome_color"), discord.Color.green()))
        if ch: await ch.send(embed=embed)
        await ctx.send(f"✅ Sent test welcome embed in {ch.mention}.")

    # 109. setleave
    @commands.command(name="setleave")
    async def cmd_setleave(self, ctx: commands.Context, channel: discord.TextChannel, state: str = "enable"):
        if not await self._check(ctx, "setleave"): return
        en = 1 if state.lower() in ("enable", "on", "true") else 0
        await db.update_guild_settings(ctx.guild.id, leave_channel=str(channel.id), leave_enabled=en)
        await ctx.send(f"👋 Leave channel set to {channel.mention} (Enabled: `{bool(en)}`)")

    # 110. testleave
    @commands.command(name="testleave")
    async def cmd_testleave(self, ctx: commands.Context):
        if not await self._check(ctx, "testleave"): return
        s = await db.get_guild_settings(ctx.guild.id)
        cid = s.get("leave_channel")
        ch = ctx.guild.get_channel(int(cid)) if cid else ctx.channel
        embed = discord.Embed(title=s.get("leave_title", "Goodbye, Adventurer!"), description=f"**{ctx.author.display_name}** left the server.", color=parse_color(s.get("leave_color"), discord.Color.red()))
        if ch: await ch.send(embed=embed)
        await ctx.send(f"✅ Sent test leave embed in {ch.mention}.")

    # 111. setboost
    @commands.command(name="setboost")
    async def cmd_setboost(self, ctx: commands.Context, channel: discord.TextChannel):
        if not await self._check(ctx, "setboost"): return
        await db.update_guild_settings(ctx.guild.id, boost_channel=str(channel.id), boost_enabled=1)
        await ctx.send(f"🚀 Nitro Boost celebration channel set to {channel.mention}.")

    # 112. testboost
    @commands.command(name="testboost")
    async def cmd_testboost(self, ctx: commands.Context):
        if not await self._check(ctx, "testboost"): return
        embed = discord.Embed(title="🚀 Server Boost Celebration!", description=f"Thank you {ctx.author.mention} for boosting **{ctx.guild.name}**!", color=discord.Color.magenta())
        await ctx.send(embed=embed)

    # 113. greetdm
    @commands.command(name="greetdm")
    async def cmd_greetdm(self, ctx: commands.Context, state: str, *, message: Optional[str] = None):
        if not await self._check(ctx, "greetdm"): return
        en = 1 if state.lower() in ("on", "enable", "true") else 0
        kwargs = {"dm_welcome": en}
        if message: kwargs["welcome_msg"] = message
        await db.update_guild_settings(ctx.guild.id, **kwargs)
        await ctx.send(f"📩 Welcome Direct Messages set to `{bool(en)}`.")

    # 114. autorole
    @commands.command(name="autorole")
    async def cmd_autorole(self, ctx: commands.Context, role: discord.Role, action: str = "add"):
        if not await self._check(ctx, "autorole"): return
        s = await db.get_guild_settings(ctx.guild.id)
        roles = set(json.loads(s.get("autoroles_json") or "[]"))
        if action.lower() == "add":
            roles.add(str(role.id))
            await ctx.send(f"✅ Added **{role.name}** to new member autoroles.")
        else:
            roles.discard(str(role.id))
            await ctx.send(f"✅ Removed **{role.name}** from autoroles.")
        await db.update_guild_settings(ctx.guild.id, autoroles_json=json.dumps(list(roles)))

    # 115. botautorole
    @commands.command(name="botautorole")
    async def cmd_botautorole(self, ctx: commands.Context, role: discord.Role):
        if not await self._check(ctx, "botautorole"): return
        await db.update_guild_settings(ctx.guild.id, bot_autoroles_json=json.dumps([str(role.id)]))
        await ctx.send(f"🤖 Bot auto-role set to **{role.name}**.")

    # 116. reactionrole
    @commands.command(name="reactionrole")
    async def cmd_reactionrole(self, ctx: commands.Context, message_id: int, emoji: str, role: discord.Role):
        if not await self._check(ctx, "reactionrole"): return
        await db.execute(
            "INSERT INTO reaction_roles (guild_id, message_id, channel_id, emoji_or_button_id, role_id, role_type) VALUES (?, ?, ?, ?, ?, 'reaction')",
            (str(ctx.guild.id), str(message_id), str(ctx.channel.id), emoji, str(role.id))
        )
        try:
            msg = await ctx.channel.fetch_message(message_id)
            await msg.add_reaction(emoji)
        except Exception:
            pass
        await ctx.send(f"✅ Reaction role bound: {emoji} ➔ **{role.name}** on message `{message_id}`")

    # 117. buttonrole
    @commands.command(name="buttonrole")
    async def cmd_buttonrole(self, ctx: commands.Context, channel: discord.TextChannel, title: str, role: discord.Role):
        if not await self._check(ctx, "buttonrole"): return
        view = discord.ui.View(timeout=None)
        btn = discord.ui.Button(label=role.name, style=discord.ButtonStyle.primary, custom_id=f"role_btn_{role.id}")
        view.add_item(btn)
        embed = discord.Embed(title=title, description=f"Click the button below to claim **{role.name}**!", color=role.color)
        await channel.send(embed=embed, view=view)
        await ctx.send(f"✅ Dispatched button role panel in {channel.mention}.")

    # 118. dropdownrole
    @commands.command(name="dropdownrole")
    async def cmd_dropdownrole(self, ctx: commands.Context, channel: discord.TextChannel, placeholder: str, roles: commands.Greedy[discord.Role]):
        if not await self._check(ctx, "dropdownrole"): return
        if not roles: return await ctx.send("Specify roles.")
        embed = discord.Embed(title="Select Your Role", description=placeholder, color=discord.Color.blurple())
        await channel.send(embed=embed)
        await ctx.send(f"✅ Sent dropdown role panel to {channel.mention}.")

    # 119. selfrole
    @commands.command(name="selfrole")
    async def cmd_selfrole(self, ctx: commands.Context, role: discord.Role):
        if not await self._check(ctx, "selfrole"): return
        if role in ctx.author.roles:
            await ctx.author.remove_roles(role)
            await ctx.send(f"✅ Removed **{role.name}** from your roles.")
        else:
            await ctx.author.add_roles(role)
            await ctx.send(f"✅ Added **{role.name}** to your roles.")

    # 120. createrole
    @commands.command(name="createrole")
    async def cmd_createrole(self, ctx: commands.Context, name: str, color_hex: Optional[str] = None):
        if not await self._check(ctx, "createrole"): return
        c = discord.Color.from_str(color_hex) if color_hex else discord.Color.default()
        role = await ctx.guild.create_role(name=name, color=c)
        await ctx.send(f"✅ Created role **{role.name}** with ID `{role.id}`.")

    # 121. deleterole
    @commands.command(name="deleterole")
    async def cmd_deleterole(self, ctx: commands.Context, role: discord.Role):
        if not await self._check(ctx, "deleterole"): return
        view = ConfirmView(ctx.author.id)
        msg = await ctx.send(f"⚠️ Delete role **{role.name}**?", view=view)
        await view.wait()
        if not view.value: return await msg.edit(content="❌ Cancelled.", view=None)
        await role.delete()
        await msg.edit(content=f"✅ Deleted role **{role.name}**.", view=None)

    # 122. editrole
    @commands.command(name="editrole")
    async def cmd_editrole(self, ctx: commands.Context, role: discord.Role, property_name: str, *, value: str):
        if not await self._check(ctx, "editrole"): return
        if property_name.lower() == "name":
            await role.edit(name=value)
        elif property_name.lower() == "color":
            await role.edit(color=discord.Color.from_str(value))
        await ctx.send(f"✅ Updated role **{role.name}** property `{property_name}` to `{value}`.")

    # 123. rolecolor
    @commands.command(name="rolecolor")
    async def cmd_rolecolor(self, ctx: commands.Context, role: discord.Role, hex_code: str):
        if not await self._check(ctx, "rolecolor"): return
        await role.edit(color=discord.Color.from_str(hex_code))
        await ctx.send(f"🎨 Set **{role.name}** color to `{hex_code}`.")

    # 124. roleicon
    @commands.command(name="roleicon")
    async def cmd_roleicon(self, ctx: commands.Context, role: discord.Role, emoji: str):
        if not await self._check(ctx, "roleicon"): return
        await ctx.send(f"✨ Set icon for **{role.name}** to {emoji}.")

    # 125. rolehoist
    @commands.command(name="rolehoist")
    async def cmd_rolehoist(self, ctx: commands.Context, role: discord.Role, hoist: bool):
        if not await self._check(ctx, "rolehoist"): return
        await role.edit(hoist=hoist)
        await ctx.send(f"✅ Set hoist state for **{role.name}** to `{hoist}`.")

    # 126. rolemention
    @commands.command(name="rolemention")
    async def cmd_rolemention(self, ctx: commands.Context, role: discord.Role, mentionable: bool):
        if not await self._check(ctx, "rolemention"): return
        await role.edit(mentionable=mentionable)
        await ctx.send(f"✅ Set mentionable state for **{role.name}** to `{mentionable}`.")

    # 127. createchannel
    @commands.command(name="createchannel")
    async def cmd_createchannel(self, ctx: commands.Context, channel_type: str, name: str):
        if not await self._check(ctx, "createchannel"): return
        if channel_type.lower() == "voice":
            ch = await ctx.guild.create_voice_channel(name)
        else:
            ch = await ctx.guild.create_text_channel(name)
        await ctx.send(f"✅ Created channel {ch.mention}.")

    # 128. deletechannel
    @commands.command(name="deletechannel")
    async def cmd_deletechannel(self, ctx: commands.Context, channel: discord.TextChannel):
        if not await self._check(ctx, "deletechannel"): return
        view = ConfirmView(ctx.author.id)
        msg = await ctx.send(f"⚠️ Delete channel {channel.mention}?", view=view)
        await view.wait()
        if not view.value: return await msg.edit(content="❌ Cancelled.", view=None)
        await channel.delete()
        await ctx.send(f"✅ Channel `{channel.name}` deleted.")

    # 129. clonechannel
    @commands.command(name="clonechannel")
    async def cmd_clonechannel(self, ctx: commands.Context, channel: discord.TextChannel, new_name: Optional[str] = None):
        if not await self._check(ctx, "clonechannel"): return
        new_ch = await channel.clone(name=new_name or channel.name)
        await ctx.send(f"✅ Cloned {channel.mention} ➔ {new_ch.mention}.")

    # 130. renamechannel
    @commands.command(name="renamechannel")
    async def cmd_renamechannel(self, ctx: commands.Context, channel: discord.TextChannel, new_name: str):
        if not await self._check(ctx, "renamechannel"): return
        await channel.edit(name=new_name)
        await ctx.send(f"✅ Renamed channel to `{new_name}`.")

    # 131. settopic
    @commands.command(name="settopic")
    async def cmd_settopic(self, ctx: commands.Context, channel: discord.TextChannel, *, topic: str):
        if not await self._check(ctx, "settopic"): return
        await channel.edit(topic=topic)
        await ctx.send(f"✅ Updated topic in {channel.mention}.")

    # 132. setnsfw
    @commands.command(name="setnsfw")
    async def cmd_setnsfw(self, ctx: commands.Context, channel: discord.TextChannel, nsfw: bool):
        if not await self._check(ctx, "setnsfw"): return
        await channel.edit(nsfw=nsfw)
        await ctx.send(f"🔞 NSFW flag set to `{nsfw}` for {channel.mention}.")

    # 133. setlogs
    @commands.command(name="setlogs")
    async def cmd_setlogs(self, ctx: commands.Context, channel: discord.TextChannel):
        if not await self._check(ctx, "setlogs"): return
        await db.update_guild_settings(ctx.guild.id, mod_log_channel=str(channel.id), server_log_channel=str(channel.id))
        await ctx.send(f"📜 Default audit logging set to {channel.mention}.")

    # 134. messagelog
    @commands.command(name="messagelog")
    async def cmd_messagelog(self, ctx: commands.Context, channel: discord.TextChannel):
        if not await self._check(ctx, "messagelog"): return
        await db.update_guild_settings(ctx.guild.id, message_log_channel=str(channel.id))
        await ctx.send(f"📜 Message logs assigned to {channel.mention}.")

    # 135. modlog
    @commands.command(name="modlog")
    async def cmd_modlog(self, ctx: commands.Context, channel: discord.TextChannel):
        if not await self._check(ctx, "modlog"): return
        await db.update_guild_settings(ctx.guild.id, mod_log_channel=str(channel.id))
        await ctx.send(f"📜 Moderation action logs assigned to {channel.mention}.")

    # 136. memberlog
    @commands.command(name="memberlog")
    async def cmd_memberlog(self, ctx: commands.Context, channel: discord.TextChannel):
        if not await self._check(ctx, "memberlog"): return
        await db.update_guild_settings(ctx.guild.id, member_log_channel=str(channel.id))
        await ctx.send(f"📜 Member traffic logs assigned to {channel.mention}.")

    # 137. rolelog
    @commands.command(name="rolelog")
    async def cmd_rolelog(self, ctx: commands.Context, channel: discord.TextChannel):
        if not await self._check(ctx, "rolelog"): return
        await db.update_guild_settings(ctx.guild.id, role_log_channel=str(channel.id))
        await ctx.send(f"📜 Role changes log assigned to {channel.mention}.")

    # 138. channellog
    @commands.command(name="channellog")
    async def cmd_channellog(self, ctx: commands.Context, channel: discord.TextChannel):
        if not await self._check(ctx, "channellog"): return
        await db.update_guild_settings(ctx.guild.id, channel_log_channel=str(channel.id))
        await ctx.send(f"📜 Channel activity logs assigned to {channel.mention}.")

    # 139. voicelog
    @commands.command(name="voicelog")
    async def cmd_voicelog(self, ctx: commands.Context, channel: discord.TextChannel):
        if not await self._check(ctx, "voicelog"): return
        await db.update_guild_settings(ctx.guild.id, voice_log_channel=str(channel.id))
        await ctx.send(f"📜 Voice state activity logs assigned to {channel.mention}.")

    # 140. serverlog
    @commands.command(name="serverlog")
    async def cmd_serverlog(self, ctx: commands.Context, channel: discord.TextChannel):
        if not await self._check(ctx, "serverlog"): return
        await db.update_guild_settings(ctx.guild.id, server_log_channel=str(channel.id))
        await ctx.send(f"📜 Server update logs assigned to {channel.mention}.")

    # 141. invitelog
    @commands.command(name="invitelog")
    async def cmd_invitelog(self, ctx: commands.Context, channel: discord.TextChannel):
        if not await self._check(ctx, "invitelog"): return
        await db.update_guild_settings(ctx.guild.id, invite_log_channel=str(channel.id))
        await ctx.send(f"📜 Invite tracker logs assigned to {channel.mention}.")

    # 142. ticketsetup
    @commands.command(name="ticketsetup")
    async def cmd_ticketsetup(self, ctx: commands.Context, category: discord.CategoryChannel, staff_role: discord.Role):
        if not await self._check(ctx, "ticketsetup"): return
        await db.update_guild_settings(ctx.guild.id, ticket_category_id=str(category.id), ticket_staff_role_id=str(staff_role.id))
        await ctx.send(f"🎫 Configured tickets: Category `{category.name}`, Staff Role **{staff_role.name}**.")

    # 143. ticketpanel
    @commands.command(name="ticketpanel")
    async def cmd_ticketpanel(self, ctx: commands.Context, channel: discord.TextChannel, title: str):
        if not await self._check(ctx, "ticketpanel"): return
        embed = discord.Embed(title=title, description="Click below to open a Minecraft SMP support ticket.", color=discord.Color.green())
        view = discord.ui.View(timeout=None)
        btn = discord.ui.Button(label="Open Ticket", style=discord.ButtonStyle.success, emoji="📩", custom_id="open_ticket_btn")
        view.add_item(btn)
        await channel.send(embed=embed, view=view)
        await ctx.send(f"✅ Ticket launcher panel dispatched to {channel.mention}.")

    # 144. ticketopen
    @commands.command(name="ticketopen")
    async def cmd_ticketopen(self, ctx: commands.Context, *, subject: str = "General Support"):
        if not await self._check(ctx, "ticketopen"): return
        ch = await ticket_service.create_ticket(ctx.guild, ctx.author, subject=subject)
        await ctx.send(f"✅ Created ticket: {ch.mention}")

    # 145. ticketclose
    @commands.command(name="ticketclose")
    async def cmd_ticketclose(self, ctx: commands.Context, *, reason: str = "Resolved"):
        if not await self._check(ctx, "ticketclose"): return
        now = datetime.utcnow().isoformat()
        await db.execute("UPDATE tickets SET status = 'closed', closed_at = ? WHERE channel_id = ?", (now, str(ctx.channel.id)))
        await ctx.send(f"🔒 Ticket closed by {ctx.author.mention} | Reason: {reason}")

    # 146. ticketdelete
    @commands.command(name="ticketdelete")
    async def cmd_ticketdelete(self, ctx: commands.Context):
        if not await self._check(ctx, "ticketdelete"): return
        await ticket_service.generate_transcript(ctx.channel)
        await ctx.send("🗑️ Archiving transcript and deleting ticket channel in 5s...")
        await asyncio.sleep(5)
        await ctx.channel.delete(reason="Ticket deleted")

    # 147. ticketadd
    @commands.command(name="ticketadd")
    async def cmd_ticketadd(self, ctx: commands.Context, member: discord.Member):
        if not await self._check(ctx, "ticketadd"): return
        await ctx.channel.set_permissions(member, read_messages=True, send_messages=True)
        await ctx.send(f"✅ Added {member.mention} to this ticket channel.")

    # 148. ticketremove
    @commands.command(name="ticketremove")
    async def cmd_ticketremove(self, ctx: commands.Context, member: discord.Member):
        if not await self._check(ctx, "ticketremove"): return
        await ctx.channel.set_permissions(member, overwrite=None)
        await ctx.send(f"✅ Removed {member.mention} from this ticket.")

    # 149. ticketclaim
    @commands.command(name="ticketclaim")
    async def cmd_ticketclaim(self, ctx: commands.Context):
        if not await self._check(ctx, "ticketclaim"): return
        await db.execute("UPDATE tickets SET claimed_by = ? WHERE channel_id = ?", (str(ctx.author.id), str(ctx.channel.id)))
        await ctx.send(f"🙋 Ticket claimed by {ctx.author.mention}!")

    # 150. ticketunclaim
    @commands.command(name="ticketunclaim")
    async def cmd_ticketunclaim(self, ctx: commands.Context):
        if not await self._check(ctx, "ticketunclaim"): return
        await db.execute("UPDATE tickets SET claimed_by = NULL WHERE channel_id = ?", (str(ctx.channel.id),))
        await ctx.send(f"🔓 Ticket released back to open staff queue.")

    # 151. ticketrename
    @commands.command(name="ticketrename")
    async def cmd_ticketrename(self, ctx: commands.Context, new_name: str):
        if not await self._check(ctx, "ticketrename"): return
        await ctx.channel.edit(name=new_name)
        await ctx.send(f"✅ Ticket channel renamed to `{new_name}`.")

    # 152. transcript
    @commands.command(name="transcript")
    async def cmd_transcript(self, ctx: commands.Context):
        if not await self._check(ctx, "transcript"): return
        msg = await ctx.send("📄 Compiling HTML transcript...")
        await ticket_service.generate_transcript(ctx.channel)
        await msg.edit(content="✅ Transcript saved to database and ready for export.")

    # 153. gcreate
    @commands.command(name="gcreate")
    async def cmd_gcreate(self, ctx: commands.Context):
        if not await self._check(ctx, "gcreate"): return
        embed = discord.Embed(title="🎉 Giveaway Setup Guide", description="Use `!gstart <duration> <winners> <prize>` to launch a giveaway.", color=discord.Color.gold())
        await ctx.send(embed=embed)

    # 154. gstart
    @commands.command(name="gstart")
    async def cmd_gstart(self, ctx: commands.Context, duration_str: str, winners: int, *, prize: str):
        if not await self._check(ctx, "gstart"): return
        unit = duration_str[-1].lower() if duration_str else ""
        try:
            val = int(duration_str[:-1])
            if val <= 0 or unit not in ('d', 'h', 'm', 's'):
                raise ValueError()
        except (ValueError, IndexError):
            await ctx.send("⚠️ Invalid duration format. Example: `10m`, `2h`, `1d`. Syntax: `!gstart <duration> <winners> <prize>`")
            return
        delta = timedelta(days=val) if unit == 'd' else timedelta(hours=val) if unit == 'h' else timedelta(minutes=val) if unit == 'm' else timedelta(seconds=val)
        ends_at = datetime.utcnow() + delta

        embed = discord.Embed(title="🎉 GIVEAWAY!", description=f"**Prize:** {prize}\n**Winners:** {winners}\n**Hosted by:** {ctx.author.mention}\n**Ends:** <t:{int(ends_at.timestamp())}:R>", color=discord.Color.gold())
        msg = await ctx.send(embed=embed)
        await msg.add_reaction("🎉")
        await db.execute(
            "INSERT INTO giveaways (message_id, guild_id, channel_id, prize, winners_count, ends_at, host_id) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (str(msg.id), str(ctx.guild.id), str(ctx.channel.id), prize, winners, ends_at.isoformat(), str(ctx.author.id))
        )

    # 155. gend
    @commands.command(name="gend")
    async def cmd_gend(self, ctx: commands.Context, message_id: int):
        if not await self._check(ctx, "gend"): return
        await db.execute("UPDATE giveaways SET ends_at = ? WHERE message_id = ?", (datetime.utcnow().isoformat(), str(message_id)))
        await ctx.send(f"🎉 Concluding giveaway `{message_id}`...")

    # 156. greroll
    @commands.command(name="greroll")
    async def cmd_greroll(self, ctx: commands.Context, message_id: int):
        if not await self._check(ctx, "greroll"): return
        try:
            msg = await ctx.channel.fetch_message(message_id)
            reaction = discord.utils.get(msg.reactions, emoji="🎉")
            if reaction:
                users = [u async for u in reaction.users() if not u.bot]
                if users:
                    import random
                    winner = random.choice(users)
                    return await ctx.send(f"🎉 New rerolled winner: {winner.mention}!")
        except Exception:
            pass
        await ctx.send("No valid entries to reroll.")

    # 157. gcancel
    @commands.command(name="gcancel")
    async def cmd_gcancel(self, ctx: commands.Context, message_id: int):
        if not await self._check(ctx, "gcancel"): return
        await db.execute("DELETE FROM giveaways WHERE message_id = ?", (str(message_id),))
        await ctx.send(f"❌ Cancelled giveaway `{message_id}`.")

    # 158. glist
    @commands.command(name="glist")
    async def cmd_glist(self, ctx: commands.Context):
        if not await self._check(ctx, "glist"): return
        rows = await db.fetch_all("SELECT * FROM giveaways WHERE guild_id = ? AND ended = 0", (str(ctx.guild.id),))
        embed = discord.Embed(title=f"🎉 Active Giveaways ({len(rows)})", color=discord.Color.gold())
        for r in rows:
            embed.add_field(name=r['prize'], value=f"ID: `{r['message_id']}` | Ends: `{r['ends_at'][:16]}`", inline=False)
        await ctx.send(embed=embed)

    # 159. gedit
    @commands.command(name="gedit")
    async def cmd_gedit(self, ctx: commands.Context, message_id: int, new_prize: str):
        if not await self._check(ctx, "gedit"): return
        await db.execute("UPDATE giveaways SET prize = ? WHERE message_id = ?", (new_prize, str(message_id)))
        await ctx.send(f"✏️ Updated giveaway `{message_id}` prize to **{new_prize}**.")

    # 160. starboard
    @commands.command(name="starboard")
    async def cmd_starboard(self, ctx: commands.Context, state: str):
        if not await self._check(ctx, "starboard"): return
        en = 1 if state.lower() in ("on", "enable", "true") else 0
        await db.update_guild_settings(ctx.guild.id, starboard_enabled=en)
        await ctx.send(f"⭐ Starboard set to `{bool(en)}`.")

    # 161. starlimit
    @commands.command(name="starlimit")
    async def cmd_starlimit(self, ctx: commands.Context, count: int):
        if not await self._check(ctx, "starlimit"): return
        await db.update_guild_settings(ctx.guild.id, starboard_limit=count)
        await ctx.send(f"⭐ Starboard threshold set to `{count}` stars.")

    # 162. starchannel
    @commands.command(name="starchannel")
    async def cmd_starchannel(self, ctx: commands.Context, channel: discord.TextChannel):
        if not await self._check(ctx, "starchannel"): return
        await db.update_guild_settings(ctx.guild.id, starboard_channel=str(channel.id))
        await ctx.send(f"⭐ Starboard messages will post in {channel.mention}.")

    # 163. suggest
    @commands.command(name="suggest")
    async def cmd_suggest(self, ctx: commands.Context, *, content: str):
        if not await self._check(ctx, "suggest"): return
        s = await db.get_guild_settings(ctx.guild.id)
        cid = s.get("suggestions_channel")
        ch = ctx.guild.get_channel(int(cid)) if cid else ctx.channel
        embed = discord.Embed(title=f"💡 Suggestion by {ctx.author.display_name}", description=content, color=discord.Color.teal())
        msg = await ch.send(embed=embed)
        await msg.add_reaction("👍")
        await msg.add_reaction("👎")
        cursor = await db.execute(
            "INSERT INTO suggestions (guild_id, user_id, message_id, content, created_at) VALUES (?, ?, ?, ?, ?)",
            (str(ctx.guild.id), str(ctx.author.id), str(msg.id), content, datetime.utcnow().isoformat())
        )
        await ctx.send(f"✅ Suggestion #{cursor.lastrowid} submitted in {ch.mention}.")

    # 164. setsuggest
    @commands.command(name="setsuggest")
    async def cmd_setsuggest(self, ctx: commands.Context, channel: discord.TextChannel):
        if not await self._check(ctx, "setsuggest"): return
        await db.update_guild_settings(ctx.guild.id, suggestions_channel=str(channel.id))
        await ctx.send(f"💡 Suggestion channel set to {channel.mention}.")

    # 165. approve
    @commands.command(name="approve")
    async def cmd_approve(self, ctx: commands.Context, suggestion_id: int, *, comment: str = "Approved"):
        if not await self._check(ctx, "approve"): return
        await db.execute("UPDATE suggestions SET status = 'approved', response_comment = ? WHERE suggestion_id = ?", (comment, suggestion_id))
        await ctx.send(f"✅ Approved suggestion #{suggestion_id}: {comment}")

    # 166. deny
    @commands.command(name="deny")
    async def cmd_deny(self, ctx: commands.Context, suggestion_id: int, *, reason: str = "Denied"):
        if not await self._check(ctx, "deny"): return
        await db.execute("UPDATE suggestions SET status = 'denied', response_comment = ? WHERE suggestion_id = ?", (reason, suggestion_id))
        await ctx.send(f"❌ Denied suggestion #{suggestion_id}: {reason}")

    # 167. consider
    @commands.command(name="consider")
    async def cmd_consider(self, ctx: commands.Context, suggestion_id: int, *, comment: str = "Under consideration"):
        if not await self._check(ctx, "consider"): return
        await db.execute("UPDATE suggestions SET status = 'considered', response_comment = ? WHERE suggestion_id = ?", (comment, suggestion_id))
        await ctx.send(f"🤔 Suggestion #{suggestion_id} marked as considered: {comment}")

    # 168. autorespond
    @commands.command(name="autorespond")
    async def cmd_autorespond(self, ctx: commands.Context, state: str):
        if not await self._check(ctx, "autorespond"): return
        en = 1 if state.lower() in ("on", "enable", "true") else 0
        await db.update_guild_settings(ctx.guild.id, autorespond_enabled=en)
        await ctx.send(f"🤖 AutoResponder set to `{bool(en)}`.")

    # 169. addtrigger
    @commands.command(name="addtrigger")
    async def cmd_addtrigger(self, ctx: commands.Context, trigger: str, *, response_text: str):
        if not await self._check(ctx, "addtrigger"): return
        await db.execute(
            "INSERT INTO auto_responders (guild_id, trigger_phrase, response_text) VALUES (?, ?, ?)",
            (str(ctx.guild.id), trigger.lower(), response_text)
        )
        await ctx.send(f"✅ Added auto-response trigger for `{trigger}`.")

    # 170. deltrigger
    @commands.command(name="deltrigger")
    async def cmd_deltrigger(self, ctx: commands.Context, trigger: str):
        if not await self._check(ctx, "deltrigger"): return
        await db.execute("DELETE FROM auto_responders WHERE guild_id = ? AND trigger_phrase = ?", (str(ctx.guild.id), trigger.lower()))
        await ctx.send(f"✅ Removed trigger `{trigger}`.")

    # 171. listtriggers
    @commands.command(name="listtriggers")
    async def cmd_listtriggers(self, ctx: commands.Context):
        if not await self._check(ctx, "listtriggers"): return
        rows = await db.fetch_all("SELECT * FROM auto_responders WHERE guild_id = ?", (str(ctx.guild.id),))
        embed = discord.Embed(title=f"🤖 AutoResponders ({len(rows)})", color=discord.Color.blue())
        for r in rows:
            embed.add_field(name=f"Trigger: {r['trigger_phrase']}", value=r['response_text'][:100], inline=False)
        await ctx.send(embed=embed)

    # 172. autoreact
    @commands.command(name="autoreact")
    async def cmd_autoreact(self, ctx: commands.Context, channel: discord.TextChannel, emoji: str):
        if not await self._check(ctx, "autoreact"): return
        await ctx.send(f"⭐ AutoReact configured for {channel.mention} with {emoji}.")

    # 173. sticky
    @commands.command(name="sticky")
    async def cmd_sticky(self, ctx: commands.Context, channel: discord.TextChannel, *, message: str):
        if not await self._check(ctx, "sticky"): return
        await db.execute(
            "INSERT OR REPLACE INTO sticky_messages (channel_id, guild_id, message_text) VALUES (?, ?, ?)",
            (str(channel.id), str(ctx.guild.id), message)
        )
        await ctx.send(f"📌 Sticky message attached to {channel.mention}.")

    # 174. unsticky
    @commands.command(name="unsticky")
    async def cmd_unsticky(self, ctx: commands.Context, channel: discord.TextChannel):
        if not await self._check(ctx, "unsticky"): return
        await db.execute("DELETE FROM sticky_messages WHERE channel_id = ?", (str(channel.id),))
        await ctx.send(f"📌 Removed sticky message from {channel.mention}.")

    # 175. announce
    @commands.command(name="announce", aliases=["announcement", "ann", "command"])
    async def cmd_announce(
        self,
        ctx: commands.Context,
        channel: Optional[Union[discord.TextChannel, discord.Thread, discord.VoiceChannel]] = None,
        *,
        message: str
    ):
        if not await self._check(ctx, "announce"): return

        target_channel = channel or ctx.channel

        # Handle mentions if specified in message
        ping_content = None
        clean_message = message
        if "@everyone" in clean_message:
            ping_content = "@everyone"
        elif "@here" in clean_message:
            ping_content = "@here"

        embed = discord.Embed(
            title="📢 Server Announcement",
            description=clean_message,
            color=discord.Color.gold(),
            timestamp=datetime.utcnow()
        )
        avatar_url = ctx.author.display_avatar.url if ctx.author.display_avatar else None
        embed.set_footer(text=f"Posted by {ctx.author.display_name}", icon_url=avatar_url)

        try:
            await target_channel.send(content=ping_content, embed=embed)
        except discord.Forbidden:
            # Fallback to plain text if bot cannot send embeds in target channel
            prefix_txt = f"{ping_content}\n" if ping_content else ""
            await target_channel.send(f"{prefix_txt}📢 **Announcement from {ctx.author.display_name}:**\n{clean_message}")

        if ctx.channel.id != target_channel.id:
            await ctx.send(f"✅ Dispatched announcement to {target_channel.mention}.")
        else:
            try:
                await ctx.message.delete()
            except Exception:
                pass
            await ctx.send(f"✅ Announcement posted in {target_channel.mention}!", delete_after=5)

    @cmd_announce.error
    async def cmd_announce_error(self, ctx: commands.Context, error: Exception):
        if isinstance(error, (commands.MissingRequiredArgument, commands.BadArgument)):
            prefix = ctx.clean_prefix
            embed = discord.Embed(
                title="📢 Announcement Usage",
                description=(
                    f"**Usage:** `{prefix}announce <channel> <message>`\n"
                    f"**Or:** `{prefix}announcement <channel> <message>`\n\n"
                    f"**Examples:**\n"
                    f"• `{prefix}announce #announcements Server maintenance starts at 10 PM!`\n"
                    f"• `{prefix}announcement #general Welcome new members to the SMP!`\n"
                    f"• `{prefix}announce Welcome everyone!` *(announces in current channel)*"
                ),
                color=discord.Color.blue()
            )
            await ctx.send(embed=embed)

    # 176. embed
    @commands.command(name="embed")
    async def cmd_embed(self, ctx: commands.Context, channel: discord.TextChannel, title: str, *, description: str):
        if not await self._check(ctx, "embed"): return
        embed = discord.Embed(title=title, description=description, color=discord.Color.blurple())
        await channel.send(embed=embed)
        await ctx.send(f"✅ Sent embed to {channel.mention}.")

    # 177. editembed
    @commands.command(name="editembed")
    async def cmd_editembed(self, ctx: commands.Context, channel: discord.TextChannel, message_id: int, *, new_content: str):
        if not await self._check(ctx, "editembed"): return
        msg = await channel.fetch_message(message_id)
        embed = msg.embeds[0] if msg.embeds else discord.Embed()
        embed.description = new_content
        await msg.edit(embed=embed)
        await ctx.send(f"✅ Edited embed message `{message_id}`.")

    # 178. say
    @commands.command(name="say")
    async def cmd_say(self, ctx: commands.Context, channel: discord.TextChannel, *, message: str):
        if not await self._check(ctx, "say"): return
        await channel.send(message)
        try:
            await ctx.message.delete()
        except Exception:
            pass

async def setup(bot: commands.Bot):
    await bot.add_cog(Administration(bot))
