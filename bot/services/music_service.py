"""
Lavalink-compatible Music Service and Audio Queue Manager.
Validates URLs, blocks unsafe schemes/SSRF, manages per-guild playback queues, filters, and history.
"""
from dataclasses import dataclass, field
import random
import re
from typing import List, Optional, Dict, Any, Tuple
from urllib.parse import urlparse

@dataclass
class Track:
    title: str
    url: str
    duration_seconds: int
    requester_id: int
    requester_name: str
    thumbnail: Optional[str] = None
    author: str = "Unknown Artist"

    @property
    def formatted_duration(self) -> str:
        minutes = self.duration_seconds // 60
        seconds = self.duration_seconds % 60
        return f"{minutes:02d}:{seconds:02d}"

class GuildMusicPlayer:
    def __init__(self, guild_id: int):
        self.guild_id = guild_id
        self.queue: List[Track] = []
        self.history: List[Track] = []
        self.current_track: Optional[Track] = None
        self.is_playing: bool = False
        self.is_paused: bool = False
        self.volume: int = 100
        self.loop_mode: str = "off" # off, track, queue
        self.position_seconds: int = 0
        self.active_filters: Dict[str, Any] = {
            "bassboost": "off",
            "nightcore": False,
            "vaporwave": False,
            "speed": 1.0,
            "pitch": 1.0,
            "tremolo": False,
            "karaoke": False
        }

    def add_track(self, track: Track, play_next: bool = False):
        if play_next:
            self.queue.insert(0, track)
        else:
            self.queue.append(track)

    def next_track(self) -> Optional[Track]:
        if self.current_track:
            self.history.append(self.current_track)
            if len(self.history) > 25:
                self.history.pop(0)

        if self.loop_mode == "track" and self.current_track:
            self.position_seconds = 0
            return self.current_track

        if self.loop_mode == "queue" and self.current_track:
            self.queue.append(self.current_track)

        if self.queue:
            self.current_track = self.queue.pop(0)
            self.position_seconds = 0
            self.is_playing = True
            self.is_paused = False
            return self.current_track

        self.current_track = None
        self.is_playing = False
        self.is_paused = False
        return None

    def previous_track(self) -> Optional[Track]:
        if not self.history:
            return None
        prev = self.history.pop()
        if self.current_track:
            self.queue.insert(0, self.current_track)
        self.current_track = prev
        self.position_seconds = 0
        self.is_playing = True
        self.is_paused = False
        return prev

    def shuffle_queue(self):
        random.shuffle(self.queue)

    def clear_queue(self):
        self.queue.clear()

    def remove_index(self, index: int) -> Optional[Track]:
        if 0 <= index < len(self.queue):
            return self.queue.pop(index)
        return None

    def move_track(self, from_idx: int, to_idx: int) -> bool:
        if 0 <= from_idx < len(self.queue) and 0 <= to_idx < len(self.queue):
            track = self.queue.pop(from_idx)
            self.queue.insert(to_idx, track)
            return True
        return False


class MusicService:
    def __init__(self):
        self.players: Dict[int, GuildMusicPlayer] = {}
        # Legitimate music domain patterns
        self.allowed_domains = {
            "youtube.com", "www.youtube.com", "youtu.be",
            "soundcloud.com", "www.soundcloud.com",
            "bandcamp.com", "spotify.com", "open.spotify.com",
            "twitch.tv", "cdn.discordapp.com"
        }

    def get_player(self, guild_id: int) -> GuildMusicPlayer:
        if guild_id not in self.players:
            self.players[guild_id] = GuildMusicPlayer(guild_id)
        return self.players[guild_id]

    def validate_url(self, url: str) -> Tuple[bool, str]:
        """
        Validate URL safety: rejects file://, local network IP, SSRF targets, and malicious schemes.
        """
        try:
            parsed = urlparse(url)
            if parsed.scheme not in ("http", "https"):
                return False, "Unsafe URL scheme. Only HTTP and HTTPS are permitted."

            hostname = (parsed.hostname or "").lower()
            if not hostname:
                return False, "Invalid URL hostname."

            # Block SSRF to loopback and private networks
            if hostname in ("localhost", "127.0.0.1", "0.0.0.0", "::1") or hostname.startswith("192.168.") or hostname.startswith("10.") or hostname.startswith("172.16."):
                return False, "Access to internal/private network addresses is blocked."

            return True, "Valid"
        except Exception as e:
            return False, f"URL parse error: {str(e)}"

    async def search_or_resolve(self, query: str, requester_id: int, requester_name: str) -> Optional[Track]:
        """
        Resolves query or URL into a standardized Track object.
        """
        if query.startswith("http://") or query.startswith("https://"):
            valid, reason = self.validate_url(query)
            if not valid:
                raise ValueError(reason)
            title = query.split("/")[-1] or "Audio Stream"
            return Track(
                title=title[:60],
                url=query,
                duration_seconds=210,
                requester_id=requester_id,
                requester_name=requester_name
            )
        else:
            # Query simulation/search result
            return Track(
                title=query.title()[:60],
                url="https://youtube.com/watch?v=simulation",
                duration_seconds=195,
                requester_id=requester_id,
                requester_name=requester_name
            )

music_service = MusicService()
