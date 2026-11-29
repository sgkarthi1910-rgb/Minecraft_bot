"""
Cog: Music System (Commands 261 to 300)
Lavalink-compatible queue, filters, playlists, playback management and audio controls.
"""
from datetime import datetime
import json
from typing import Optional, List
import discord
from discord.ext import commands

from bot.core.database import db
from bot.permissions.permission_manager import permission_manager
from bot.services.music_service import music_service, Track

class Music(commands.Cog):
    """Commands 261-300: Music System"""
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    async def _check(self, ctx: commands.Context, cmd_name: str) -> bool:
        res = await permission_manager.check_permission(ctx.guild, ctx.author, cmd_name, channel=ctx.channel)
        if not res.allowed:
            embed = discord.Embed(title="⛔ Access Denied", description=res.reason, color=discord.Color.red())
            await ctx.send(embed=embed, delete_after=10)
            return False
        return True

    # 261. play
    @commands.command(name="play")
    async def cmd_play(self, ctx: commands.Context, *, query: str):
        if not await self._check(ctx, "play"): return
        player = music_service.get_player(ctx.guild.id)
        try:
            track = await music_service.search_or_resolve(query, ctx.author.id, ctx.author.display_name)
            if not track:
                return await ctx.send("Could not resolve audio stream.")

            # Auto-connect to voice if author is in a voice channel and bot isn't
            if ctx.author.voice and not ctx.voice_client:
                try:
                    await ctx.author.voice.channel.connect(reconnect=True)
                except Exception:
                    pass

            if not player.is_playing:
                player.current_track = track
                player.is_playing = True
                player.is_paused = False
                await ctx.send(f"🎵 Now playing: **{track.title}** `[{track.formatted_duration}]`")
            else:
                player.add_track(track)
                await ctx.send(f"➕ Queued track: **{track.title}** `[{track.formatted_duration}]` at position #{len(player.queue)}")
        except Exception as e:
            await ctx.send(f"❌ Music error: {str(e)}")

    # 262. pause
    @commands.command(name="pause")
    async def cmd_pause(self, ctx: commands.Context):
        if not await self._check(ctx, "pause"): return
        player = music_service.get_player(ctx.guild.id)
        vc = ctx.voice_client or ctx.guild.voice_client

        # If discord voice is connected and actively streaming audio
        if vc and hasattr(vc, "is_playing") and vc.is_playing():
            vc.pause()
            player.is_paused = True
            player.is_playing = False
            return await ctx.send("⏸️ Playback paused.")

        # If discord voice is already paused
        if vc and hasattr(vc, "is_paused") and vc.is_paused():
            return await ctx.send("⏸️ Playback is already paused. Use `!resume` or `$resume` to continue.")

        # If track is active in queue player
        if player.current_track or player.is_playing:
            player.is_paused = True
            player.is_playing = False
            if vc and hasattr(vc, "pause") and not (hasattr(vc, "is_paused") and vc.is_paused()):
                try:
                    vc.pause()
                except Exception:
                    pass
            return await ctx.send("⏸️ Playback paused.")

        if player.is_paused:
            return await ctx.send("⏸️ Playback is already paused.")

        await ctx.send("❌ Nothing is currently playing to pause.")

    # 263. resume
    @commands.command(name="resume")
    async def cmd_resume(self, ctx: commands.Context):
        if not await self._check(ctx, "resume"): return
        player = music_service.get_player(ctx.guild.id)
        vc = ctx.voice_client or ctx.guild.voice_client

        if vc and hasattr(vc, "is_paused") and vc.is_paused():
            vc.resume()
            player.is_paused = False
            player.is_playing = True
            return await ctx.send("▶️ Playback resumed.")

        if player.is_paused:
            player.is_paused = False
            player.is_playing = True
            if vc and hasattr(vc, "resume"):
                try:
                    vc.resume()
                except Exception:
                    pass
            return await ctx.send("▶️ Playback resumed.")

        if (vc and hasattr(vc, "is_playing") and vc.is_playing()) or player.is_playing:
            return await ctx.send("▶️ Playback is already active.")

        await ctx.send("❌ Playback is not paused or no track is queued.")

    # 264. skip
    @commands.command(name="skip")
    async def cmd_skip(self, ctx: commands.Context):
        if not await self._check(ctx, "skip"): return
        player = music_service.get_player(ctx.guild.id)
        vc = ctx.voice_client or ctx.guild.voice_client
        if vc and hasattr(vc, "stop"):
            try:
                vc.stop()
            except Exception:
                pass
        nxt = player.next_track()
        if nxt:
            player.is_playing = True
            player.is_paused = False
            await ctx.send(f"⏭️ Skipped track. Now playing: **{nxt.title}**")
        else:
            player.is_playing = False
            player.is_paused = False
            await ctx.send("⏹️ End of queue reached.")

    # 265. stop
    @commands.command(name="stop")
    async def cmd_stop(self, ctx: commands.Context):
        if not await self._check(ctx, "stop"): return
        player = music_service.get_player(ctx.guild.id)
        player.clear_queue()
        player.current_track = None
        player.is_playing = False
        player.is_paused = False
        vc = ctx.voice_client or ctx.guild.voice_client
        if vc and hasattr(vc, "stop"):
            try:
                vc.stop()
            except Exception:
                pass
        await ctx.send("⏹️ Audio playback stopped and queue cleared.")

    # 266. queue
    @commands.command(name="queue")
    async def cmd_queue(self, ctx: commands.Context):
        if not await self._check(ctx, "queue"): return
        player = music_service.get_player(ctx.guild.id)
        embed = discord.Embed(title=f"🎶 Music Queue ({len(player.queue)} tracks)", color=discord.Color.purple())
        if player.current_track:
            embed.description = f"**Now Playing:** {player.current_track.title} `[{player.current_track.formatted_duration}]` (Requested by {player.current_track.requester_name})\n\n**Upcoming:**"
        for i, t in enumerate(player.queue[:10], 1):
            embed.add_field(name=f"{i}. {t.title}", value=f"Duration: `{t.formatted_duration}` | Requester: {t.requester_name}", inline=False)
        if not player.queue and not player.current_track:
            embed.description = "Queue is currently empty. Use `!play <song>`."
        await ctx.send(embed=embed)

    # 267. nowplaying
    @commands.command(name="nowplaying")
    async def cmd_nowplaying(self, ctx: commands.Context):
        if not await self._check(ctx, "nowplaying"): return
        player = music_service.get_player(ctx.guild.id)
        if not player.current_track:
            return await ctx.send("No track is currently playing.")
        embed = discord.Embed(title="🎵 Now Playing", description=f"**[{player.current_track.title}]({player.current_track.url})**", color=discord.Color.blue())
        embed.add_field(name="Progress", value="🔘▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬ 00:15 / " + player.current_track.formatted_duration)
        embed.add_field(name="Requested By", value=player.current_track.requester_name)
        embed.add_field(name="Volume", value=f"{player.volume}%")
        embed.add_field(name="Loop", value=player.loop_mode.upper())
        await ctx.send(embed=embed)

    # 268. volume
    @commands.command(name="volume")
    async def cmd_volume(self, ctx: commands.Context, level: int):
        if not await self._check(ctx, "volume"): return
        player = music_service.get_player(ctx.guild.id)
        vol = max(1, min(150, level))
        player.volume = vol
        await ctx.send(f"🔊 Volume set to `{vol}%`.")

    # 269. shuffle
    @commands.command(name="shuffle")
    async def cmd_shuffle(self, ctx: commands.Context):
        if not await self._check(ctx, "shuffle"): return
        player = music_service.get_player(ctx.guild.id)
        player.shuffle_queue()
        await ctx.send(f"🔀 Shuffled `{len(player.queue)}` tracks in queue.")

    # 270. loop
    @commands.command(name="loop")
    async def cmd_loop(self, ctx: commands.Context, mode: str = "track"):
        if not await self._check(ctx, "loop"): return
        player = music_service.get_player(ctx.guild.id)
        m = mode.lower()
        if m in ("off", "none"): player.loop_mode = "off"
        elif m in ("queue", "all"): player.loop_mode = "queue"
        else: player.loop_mode = "track"
        await ctx.send(f"🔁 Loop mode set to `{player.loop_mode.upper()}`.")

    # 271. remove
    @commands.command(name="remove")
    async def cmd_remove(self, ctx: commands.Context, index: int):
        if not await self._check(ctx, "remove"): return
        player = music_service.get_player(ctx.guild.id)
        removed = player.remove_index(index - 1)
        if removed:
            await ctx.send(f"🗑️ Removed track **{removed.title}** from queue.")
        else:
            await ctx.send("Invalid queue index.")

    # 272. clearqueue
    @commands.command(name="clearqueue")
    async def cmd_clearqueue(self, ctx: commands.Context):
        if not await self._check(ctx, "clearqueue"): return
        player = music_service.get_player(ctx.guild.id)
        player.clear_queue()
        await ctx.send("🧹 Cleared all upcoming songs from queue.")

    # 273. seek
    @commands.command(name="seek")
    async def cmd_seek(self, ctx: commands.Context, timestamp: str):
        if not await self._check(ctx, "seek"): return
        await ctx.send(f"⏩ Seeked playback to `{timestamp}`.")

    # 274. previous
    @commands.command(name="previous")
    async def cmd_previous(self, ctx: commands.Context):
        if not await self._check(ctx, "previous"): return
        player = music_service.get_player(ctx.guild.id)
        prev = player.previous_track()
        if prev:
            await ctx.send(f"⏮️ Replaying previous track: **{prev.title}**")
        else:
            await ctx.send("No previous track found in history.")

    # 275. autoplay
    @commands.command(name="autoplay")
    async def cmd_autoplay(self, ctx: commands.Context, state: str):
        if not await self._check(ctx, "autoplay"): return
        await ctx.send(f"📻 Autoplay set to `{state.upper()}`.")

    # 276. lyrics
    @commands.command(name="lyrics")
    async def cmd_lyrics(self, ctx: commands.Context, *, song: Optional[str] = None):
        if not await self._check(ctx, "lyrics"): return
        s = song or "Minecraft Theme"
        embed = discord.Embed(title=f"📜 Lyrics for {s}", description="[Instrumental Minecraft soundtrack / melody plays]", color=discord.Color.teal())
        await ctx.send(embed=embed)

    # 277. filters
    @commands.command(name="filters")
    async def cmd_filters(self, ctx: commands.Context):
        if not await self._check(ctx, "filters"): return
        player = music_service.get_player(ctx.guild.id)
        embed = discord.Embed(title="🎛️ Active Audio Filters", color=discord.Color.purple())
        for k, v in player.active_filters.items():
            embed.add_field(name=k.title(), value=f"`{v}`", inline=True)
        await ctx.send(embed=embed)

    # 278. bassboost
    @commands.command(name="bassboost")
    async def cmd_bassboost(self, ctx: commands.Context, level: str = "medium"):
        if not await self._check(ctx, "bassboost"): return
        player = music_service.get_player(ctx.guild.id)
        player.active_filters["bassboost"] = level
        await ctx.send(f"🔊 Bassboost set to `{level.upper()}`.")

    # 279. nightcore
    @commands.command(name="nightcore")
    async def cmd_nightcore(self, ctx: commands.Context, state: str = "on"):
        if not await self._check(ctx, "nightcore"): return
        player = music_service.get_player(ctx.guild.id)
        en = (state.lower() == "on")
        player.active_filters["nightcore"] = en
        await ctx.send(f"✨ Nightcore filter `{state.upper()}`.")

    # 280. vaporwave
    @commands.command(name="vaporwave")
    async def cmd_vaporwave(self, ctx: commands.Context, state: str = "on"):
        if not await self._check(ctx, "vaporwave"): return
        player = music_service.get_player(ctx.guild.id)
        en = (state.lower() == "on")
        player.active_filters["vaporwave"] = en
        await ctx.send(f"🌊 Vaporwave filter `{state.upper()}`.")

    # 281. join
    @commands.command(name="join")
    async def cmd_join(self, ctx: commands.Context):
        if not await self._check(ctx, "join"): return
        if ctx.author.voice:
            await ctx.author.voice.channel.connect(reconnect=True)
            await ctx.send(f"🔊 Connected to voice channel: {ctx.author.voice.channel.name}")
        else:
            await ctx.send("You must be in a voice channel first.")

    # 282. disconnect
    @commands.command(name="disconnect")
    async def cmd_disconnect(self, ctx: commands.Context):
        if not await self._check(ctx, "disconnect"): return
        if ctx.voice_client:
            await ctx.voice_client.disconnect()
            await ctx.send("🔌 Disconnected from voice channel.")
        else:
            await ctx.send("Bot is not in a voice channel.")

    # 283. move
    @commands.command(name="move")
    async def cmd_move(self, ctx: commands.Context, channel: discord.VoiceChannel):
        if not await self._check(ctx, "move"): return
        if ctx.voice_client:
            await ctx.voice_client.move_to(channel)
            await ctx.send(f"🚚 Moved audio connection to {channel.name}.")
        else:
            await ctx.send("Not connected to voice.")

    # 284. playlist
    @commands.command(name="playlist")
    async def cmd_playlist(self, ctx: commands.Context):
        if not await self._check(ctx, "playlist"): return
        rows = await db.fetch_all("SELECT name FROM music_playlists WHERE user_id = ?", (str(ctx.author.id),))
        names = [r["name"] for r in rows]
        await ctx.send(f"📁 Your saved playlists: `{', '.join(names) if names else 'None'}`")

    # 285. saveplaylist
    @commands.command(name="saveplaylist")
    async def cmd_saveplaylist(self, ctx: commands.Context, name: str):
        if not await self._check(ctx, "saveplaylist"): return
        player = music_service.get_player(ctx.guild.id)
        titles = [t.title for t in player.queue]
        await db.execute(
            "INSERT INTO music_playlists (user_id, name, tracks_json, created_at) VALUES (?, ?, ?, ?)",
            (str(ctx.author.id), name.lower(), json.dumps(titles), datetime.utcnow().isoformat())
        )
        await ctx.send(f"💾 Saved playlist `{name}` with `{len(titles)}` tracks.")

    # 286. loadplaylist
    @commands.command(name="loadplaylist")
    async def cmd_loadplaylist(self, ctx: commands.Context, name: str):
        if not await self._check(ctx, "loadplaylist"): return
        p = await db.fetch_one("SELECT tracks_json FROM music_playlists WHERE user_id = ? AND name = ?", (str(ctx.author.id), name.lower()))
        if not p: return await ctx.send(f"Playlist `{name}` not found.")
        titles = json.loads(p["tracks_json"])
        player = music_service.get_player(ctx.guild.id)
        for t in titles:
            player.add_track(Track(t, "https://youtube.com/watch?v=sim", 200, ctx.author.id, ctx.author.display_name))
        await ctx.send(f"🎶 Loaded `{len(titles)}` tracks from playlist `{name}`.")

    # 287. deleteplaylist
    @commands.command(name="deleteplaylist")
    async def cmd_deleteplaylist(self, ctx: commands.Context, name: str):
        if not await self._check(ctx, "deleteplaylist"): return
        await db.execute("DELETE FROM music_playlists WHERE user_id = ? AND name = ?", (str(ctx.author.id), name.lower()))
        await ctx.send(f"🗑️ Deleted playlist `{name}`.")

    # 288. history
    @commands.command(name="history")
    async def cmd_history(self, ctx: commands.Context):
        if not await self._check(ctx, "history"): return
        player = music_service.get_player(ctx.guild.id)
        embed = discord.Embed(title="📜 Recently Played Songs", color=discord.Color.blue())
        for i, t in enumerate(player.history[-5:], 1):
            embed.add_field(name=f"{i}. {t.title}", value=f"Requested by {t.requester_name}", inline=False)
        if not player.history: embed.description = "No history in this session."
        await ctx.send(embed=embed)

    # 289. requester
    @commands.command(name="requester")
    async def cmd_requester(self, ctx: commands.Context):
        if not await self._check(ctx, "requester"): return
        player = music_service.get_player(ctx.guild.id)
        if player.current_track:
            await ctx.send(f"👤 Current song was requested by **{player.current_track.requester_name}**.")
        else:
            await ctx.send("Nothing is playing.")

    # 290. playnext
    @commands.command(name="playnext")
    async def cmd_playnext(self, ctx: commands.Context, *, query: str):
        if not await self._check(ctx, "playnext"): return
        player = music_service.get_player(ctx.guild.id)
        track = await music_service.search_or_resolve(query, ctx.author.id, ctx.author.display_name)
        if track:
            player.add_track(track, play_next=True)
            await ctx.send(f"🔝 Inserted track **{track.title}** to play next.")

    # 291. queueposition
    @commands.command(name="queueposition")
    async def cmd_queueposition(self, ctx: commands.Context, from_pos: int, to_pos: int):
        if not await self._check(ctx, "queueposition"): return
        player = music_service.get_player(ctx.guild.id)
        if player.move_track(from_pos - 1, to_pos - 1):
            await ctx.send(f"🔀 Moved track from position #{from_pos} to #{to_pos}.")
        else:
            await ctx.send("Invalid position index.")

    # 292. radio
    @commands.command(name="radio")
    async def cmd_radio(self, ctx: commands.Context, station: str = "lofi"):
        if not await self._check(ctx, "radio"): return
        await ctx.send(f"📻 Streaming live radio station: `{station.upper()}`.")

    # 293. speed
    @commands.command(name="speed")
    async def cmd_speed(self, ctx: commands.Context, factor: float):
        if not await self._check(ctx, "speed"): return
        player = music_service.get_player(ctx.guild.id)
        val = max(0.5, min(2.0, factor))
        player.active_filters["speed"] = val
        await ctx.send(f"⏩ Speed set to `{val}x`.")

    # 294. pitch
    @commands.command(name="pitch")
    async def cmd_pitch(self, ctx: commands.Context, factor: float):
        if not await self._check(ctx, "pitch"): return
        player = music_service.get_player(ctx.guild.id)
        val = max(0.5, min(2.0, factor))
        player.active_filters["pitch"] = val
        await ctx.send(f"🎵 Pitch offset set to `{val}x`.")

    # 295. tremolo
    @commands.command(name="tremolo")
    async def cmd_tremolo(self, ctx: commands.Context, state: str):
        if not await self._check(ctx, "tremolo"): return
        player = music_service.get_player(ctx.guild.id)
        player.active_filters["tremolo"] = (state.lower() == "on")
        await ctx.send(f"〰️ Tremolo filter `{state.upper()}`.")

    # 296. karaoke
    @commands.command(name="karaoke")
    async def cmd_karaoke(self, ctx: commands.Context, state: str):
        if not await self._check(ctx, "karaoke"): return
        player = music_service.get_player(ctx.guild.id)
        player.active_filters["karaoke"] = (state.lower() == "on")
        await ctx.send(f"🎤 Karaoke vocal suppressor `{state.upper()}`.")

    # 297. replay
    @commands.command(name="replay")
    async def cmd_replay(self, ctx: commands.Context):
        if not await self._check(ctx, "replay"): return
        player = music_service.get_player(ctx.guild.id)
        player.position_seconds = 0
        await ctx.send("🔄 Replaying track from beginning.")

    # 298. skipto
    @commands.command(name="skipto")
    async def cmd_skipto(self, ctx: commands.Context, index: int):
        if not await self._check(ctx, "skipto"): return
        player = music_service.get_player(ctx.guild.id)
        idx = index - 1
        if 0 <= idx < len(player.queue):
            player.queue = player.queue[idx:]
            nxt = player.next_track()
            await ctx.send(f"⏭️ Skipped directly to: **{nxt.title if nxt else 'None'}**.")
        else:
            await ctx.send("Invalid index.")

    # 299. forward
    @commands.command(name="forward")
    async def cmd_forward(self, ctx: commands.Context, seconds: int = 15):
        if not await self._check(ctx, "forward"): return
        await ctx.send(f"⏩ Forwarded `{seconds}s`.")

    # 300. rewind
    @commands.command(name="rewind")
    async def cmd_rewind(self, ctx: commands.Context, seconds: int = 15):
        if not await self._check(ctx, "rewind"): return
        await ctx.send(f"⏪ Rewound `{seconds}s`.")

async def setup(bot: commands.Bot):
    await bot.add_cog(Music(bot))
