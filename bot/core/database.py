"""
Asynchronous Database Manager and Migration Engine.
Supports SQLite (via aiosqlite) with clean schema migrations and automated backups.
"""
import os
import shutil
import sqlite3
import json
import asyncio
from datetime import datetime
from pathlib import Path
from typing import Any, List, Optional, Tuple, Dict
import aiosqlite

from bot.config import DATABASE_URL, DB_BACKUP_DIR

class DatabaseManager:
    def __init__(self, db_path: Optional[str] = None):
        self.db_path = db_path or DATABASE_URL
        self._lock = asyncio.Lock()
        self._db: Optional[aiosqlite.Connection] = None

    async def connect(self):
        """Establish connection and apply initial configuration."""
        if self._db is None:
            # Ensure parent folder exists
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
            self._db = await aiosqlite.connect(self.db_path)
            self._db.row_factory = aiosqlite.Row
            # Enable WAL mode for high concurrency and performance
            await self._db.execute("PRAGMA journal_mode = WAL;")
            await self._db.execute("PRAGMA synchronous = NORMAL;")
            await self._db.execute("PRAGMA foreign_keys = ON;")
            await self._db.commit()

    async def close(self):
        """Close active database connection."""
        if self._db:
            await self._db.close()
            self._db = None

    async def init_schema(self):
        """Initialize all schema tables and indexes."""
        await self.connect()
        async with self._lock:
            schema_scripts = [
                """
                CREATE TABLE IF NOT EXISTS guild_settings (
                    guild_id TEXT PRIMARY KEY,
                    prefix TEXT DEFAULT '$',
                    language TEXT DEFAULT 'en_US',
                    timezone TEXT DEFAULT 'UTC',
                    mod_log_channel TEXT,
                    message_log_channel TEXT,
                    member_log_channel TEXT,
                    role_log_channel TEXT,
                    channel_log_channel TEXT,
                    voice_log_channel TEXT,
                    server_log_channel TEXT,
                    invite_log_channel TEXT,
                    welcome_channel TEXT,
                    leave_channel TEXT,
                    boost_channel TEXT,
                    welcome_enabled INTEGER DEFAULT 0,
                    leave_enabled INTEGER DEFAULT 0,
                    boost_enabled INTEGER DEFAULT 0,
                    welcome_msg TEXT,
                    leave_msg TEXT,
                    boost_msg TEXT,
                    welcome_embed_json TEXT,
                    leave_embed_json TEXT,
                    welcome_image TEXT,
                    leave_image TEXT,
                    welcome_color TEXT DEFAULT '#2ecc71',
                    leave_color TEXT DEFAULT '#e74c3c',
                    welcome_title TEXT DEFAULT 'Welcome!',
                    leave_title TEXT DEFAULT 'Goodbye!',
                    welcome_template TEXT DEFAULT 'modern',
                    leave_template TEXT DEFAULT 'modern',
                    dm_welcome INTEGER DEFAULT 0,
                    dm_leave INTEGER DEFAULT 0,
                    autoroles_json TEXT DEFAULT '[]',
                    bot_autoroles_json TEXT DEFAULT '[]',
                    automod_config_json TEXT DEFAULT '{}',
                    word_filter_json TEXT DEFAULT '[]',
                    whitelist_json TEXT DEFAULT '[]',
                    blacklist_json TEXT DEFAULT '[]',
                    ignored_channels_json TEXT DEFAULT '[]',
                    ignored_roles_json TEXT DEFAULT '[]',
                    mc_java_host TEXT DEFAULT 'play.mysmp.net',
                    mc_java_port INTEGER DEFAULT 25565,
                    mc_bedrock_host TEXT DEFAULT 'bedrock.mysmp.net',
                    mc_bedrock_port INTEGER DEFAULT 19132,
                    mc_rcon_host TEXT,
                    mc_rcon_port INTEGER,
                    mc_rcon_password TEXT,
                    ticket_category_id TEXT,
                    ticket_staff_role_id TEXT,
                    ticket_autoclose_hours INTEGER DEFAULT 48,
                    ticket_limit INTEGER DEFAULT 2,
                    ticket_ping INTEGER DEFAULT 1,
                    starboard_channel TEXT,
                    starboard_limit INTEGER DEFAULT 3,
                    starboard_enabled INTEGER DEFAULT 0,
                    suggestions_channel TEXT,
                    autorespond_enabled INTEGER DEFAULT 1,
                    security_alert_channel TEXT,
                    security_alerts_enabled INTEGER DEFAULT 1,
                    xp_multiplier REAL DEFAULT 1.0,
                    maintenance_mode INTEGER DEFAULT 0
                );
                """,
                """
                CREATE TABLE IF NOT EXISTS staff_hierarchy (
                    guild_id TEXT,
                    level INTEGER,
                    role_id TEXT,
                    PRIMARY KEY (guild_id, level)
                );
                """,
                """
                CREATE TABLE IF NOT EXISTS moderation_cases (
                    case_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    guild_id TEXT,
                    target_id TEXT,
                    target_name TEXT,
                    moderator_id TEXT,
                    moderator_name TEXT,
                    action TEXT,
                    reason TEXT,
                    duration TEXT,
                    created_at TEXT,
                    active INTEGER DEFAULT 1
                );
                """,
                """
                CREATE TABLE IF NOT EXISTS warnings (
                    warning_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    guild_id TEXT,
                    user_id TEXT,
                    moderator_id TEXT,
                    reason TEXT,
                    created_at TEXT
                );
                """,
                """
                CREATE TABLE IF NOT EXISTS temp_punishments (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    guild_id TEXT,
                    user_id TEXT,
                    action TEXT,
                    role_id TEXT,
                    created_at TEXT,
                    expires_at TEXT,
                    active INTEGER DEFAULT 1
                );
                """,
                """
                CREATE TABLE IF NOT EXISTS tickets (
                    ticket_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    guild_id TEXT,
                    channel_id TEXT,
                    creator_id TEXT,
                    claimed_by TEXT,
                    status TEXT DEFAULT 'open',
                    category TEXT DEFAULT 'general',
                    priority TEXT DEFAULT 'normal',
                    subject TEXT,
                    rating INTEGER,
                    feedback TEXT,
                    created_at TEXT,
                    closed_at TEXT
                );
                """,
                """
                CREATE TABLE IF NOT EXISTS ticket_notes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ticket_id INTEGER,
                    author_id TEXT,
                    note TEXT,
                    created_at TEXT
                );
                """,
                """
                CREATE TABLE IF NOT EXISTS ticket_tags (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ticket_id INTEGER,
                    tag TEXT
                );
                """,
                """
                CREATE TABLE IF NOT EXISTS ticket_transcripts (
                    ticket_id INTEGER PRIMARY KEY,
                    guild_id TEXT,
                    channel_id TEXT,
                    transcript_text TEXT,
                    saved_at TEXT
                );
                """,
                """
                CREATE TABLE IF NOT EXISTS scheduled_announcements (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    guild_id TEXT,
                    channel_id TEXT,
                    title TEXT,
                    message TEXT,
                    embed_json TEXT,
                    schedule_type TEXT DEFAULT 'once',
                    run_at TEXT,
                    interval_hours INTEGER DEFAULT 0,
                    active INTEGER DEFAULT 1
                );
                """,
                """
                CREATE TABLE IF NOT EXISTS announcement_drafts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    guild_id TEXT,
                    title TEXT,
                    content TEXT,
                    created_at TEXT
                );
                """,
                """
                CREATE TABLE IF NOT EXISTS announcement_templates (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    guild_id TEXT,
                    name TEXT,
                    template_json TEXT,
                    created_at TEXT
                );
                """,
                """
                CREATE TABLE IF NOT EXISTS reaction_roles (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    guild_id TEXT,
                    message_id TEXT,
                    channel_id TEXT,
                    emoji_or_button_id TEXT,
                    role_id TEXT,
                    role_type TEXT DEFAULT 'reaction'
                );
                """,
                """
                CREATE TABLE IF NOT EXISTS giveaways (
                    message_id TEXT PRIMARY KEY,
                    guild_id TEXT,
                    channel_id TEXT,
                    prize TEXT,
                    winners_count INTEGER DEFAULT 1,
                    ends_at TEXT,
                    ended INTEGER DEFAULT 0,
                    host_id TEXT
                );
                """,
                """
                CREATE TABLE IF NOT EXISTS giveaway_entries (
                    message_id TEXT,
                    user_id TEXT,
                    PRIMARY KEY(message_id, user_id)
                );
                """,
                """
                CREATE TABLE IF NOT EXISTS suggestions (
                    suggestion_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    guild_id TEXT,
                    user_id TEXT,
                    message_id TEXT,
                    content TEXT,
                    status TEXT DEFAULT 'pending',
                    response_comment TEXT,
                    upvotes INTEGER DEFAULT 0,
                    downvotes INTEGER DEFAULT 0,
                    created_at TEXT
                );
                """,
                """
                CREATE TABLE IF NOT EXISTS music_playlists (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id TEXT,
                    name TEXT,
                    tracks_json TEXT,
                    created_at TEXT
                );
                """,
                """
                CREATE TABLE IF NOT EXISTS member_profiles (
                    guild_id TEXT,
                    user_id TEXT,
                    xp INTEGER DEFAULT 0,
                    level INTEGER DEFAULT 0,
                    rep INTEGER DEFAULT 0,
                    balance INTEGER DEFAULT 0,
                    birthday TEXT,
                    streak INTEGER DEFAULT 0,
                    last_daily TEXT,
                    notes_json TEXT DEFAULT '[]',
                    PRIMARY KEY (guild_id, user_id)
                );
                """,
                """
                CREATE TABLE IF NOT EXISTS staff_profiles (
                    guild_id TEXT,
                    staff_id TEXT,
                    merit_points INTEGER DEFAULT 0,
                    on_duty INTEGER DEFAULT 0,
                    shift_start TEXT,
                    shift_total_seconds INTEGER DEFAULT 0,
                    strikes INTEGER DEFAULT 0,
                    notes_json TEXT DEFAULT '[]',
                    PRIMARY KEY (guild_id, staff_id)
                );
                """,
                """
                CREATE TABLE IF NOT EXISTS staff_shifts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    guild_id TEXT,
                    staff_id TEXT,
                    started_at TEXT,
                    ended_at TEXT,
                    duration_seconds INTEGER DEFAULT 0,
                    actions_count INTEGER DEFAULT 0
                );
                """,
                """
                CREATE TABLE IF NOT EXISTS staff_tasks (
                    task_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    guild_id TEXT,
                    assigned_to TEXT,
                    task_description TEXT,
                    status TEXT DEFAULT 'open',
                    created_at TEXT,
                    completed_at TEXT
                );
                """,
                """
                CREATE TABLE IF NOT EXISTS staff_leaves (
                    leave_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    guild_id TEXT,
                    staff_id TEXT,
                    duration_days INTEGER,
                    reason TEXT,
                    status TEXT DEFAULT 'pending',
                    requested_at TEXT
                );
                """,
                """
                CREATE TABLE IF NOT EXISTS staff_applications (
                    app_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    guild_id TEXT,
                    user_id TEXT,
                    role_tier TEXT,
                    answers_json TEXT,
                    status TEXT DEFAULT 'pending',
                    reviewed_by TEXT,
                    created_at TEXT
                );
                """,
                """
                CREATE TABLE IF NOT EXISTS whitelist_requests (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    guild_id TEXT,
                    user_id TEXT,
                    ign TEXT,
                    status TEXT DEFAULT 'pending',
                    reason TEXT,
                    reviewed_by TEXT,
                    created_at TEXT
                );
                """,
                """
                CREATE TABLE IF NOT EXISTS audit_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    guild_id TEXT,
                    user_id TEXT,
                    action TEXT,
                    details TEXT,
                    timestamp TEXT
                );
                """,
                """
                CREATE TABLE IF NOT EXISTS reminders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id TEXT,
                    channel_id TEXT,
                    message TEXT,
                    remind_at TEXT,
                    active INTEGER DEFAULT 1
                );
                """,
                """
                CREATE TABLE IF NOT EXISTS auto_responders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    guild_id TEXT,
                    trigger_phrase TEXT,
                    response_text TEXT
                );
                """,
                """
                CREATE TABLE IF NOT EXISTS sticky_messages (
                    channel_id TEXT PRIMARY KEY,
                    guild_id TEXT,
                    message_text TEXT,
                    last_message_id TEXT
                );
                """,
                """
                CREATE TABLE IF NOT EXISTS starboard_entries (
                    guild_id TEXT,
                    original_message_id TEXT,
                    starboard_message_id TEXT,
                    star_count INTEGER,
                    PRIMARY KEY (guild_id, original_message_id)
                );
                """,
                """
                CREATE TABLE IF NOT EXISTS polls (
                    poll_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    guild_id TEXT,
                    channel_id TEXT,
                    message_id TEXT,
                    question TEXT,
                    options_json TEXT,
                    votes_json TEXT,
                    closes_at TEXT,
                    closed INTEGER DEFAULT 0
                );
                """,
                """
                CREATE TABLE IF NOT EXISTS raffles (
                    raffle_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    guild_id TEXT,
                    prize TEXT,
                    ticket_price INTEGER DEFAULT 0,
                    ends_at TEXT,
                    ended INTEGER DEFAULT 0,
                    winner_id TEXT
                );
                """,
                """
                CREATE TABLE IF NOT EXISTS raffle_entries (
                    raffle_id INTEGER,
                    user_id TEXT,
                    ticket_count INTEGER DEFAULT 1,
                    PRIMARY KEY(raffle_id, user_id)
                );
                """,
                """
                CREATE TABLE IF NOT EXISTS quotes (
                    quote_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    guild_id TEXT,
                    author_name TEXT,
                    quote_text TEXT,
                    added_by TEXT,
                    created_at TEXT
                );
                """,
                """
                CREATE TABLE IF NOT EXISTS marriages (
                    guild_id TEXT,
                    user1_id TEXT,
                    user2_id TEXT,
                    married_at TEXT,
                    PRIMARY KEY(guild_id, user1_id)
                );
                """,
                """
                CREATE TABLE IF NOT EXISTS command_overrides (
                    guild_id TEXT,
                    command_name TEXT,
                    enabled INTEGER DEFAULT 1,
                    min_authority TEXT,
                    PRIMARY KEY (guild_id, command_name)
                );
                """,
                """
                CREATE TABLE IF NOT EXISTS level_rewards (
                    guild_id TEXT,
                    level INTEGER,
                    role_id TEXT,
                    PRIMARY KEY (guild_id, level)
                );
                """,
                """
                CREATE TABLE IF NOT EXISTS community_achievements (
                    guild_id TEXT,
                    user_id TEXT,
                    achievement_name TEXT,
                    unlocked_at TEXT,
                    PRIMARY KEY (guild_id, user_id, achievement_name)
                );
                """,
                """
                CREATE TABLE IF NOT EXISTS member_milestones (
                    guild_id TEXT,
                    member_count INTEGER,
                    message TEXT,
                    PRIMARY KEY (guild_id, member_count)
                );
                """,
                """
                CREATE TABLE IF NOT EXISTS member_invites (
                    guild_id TEXT,
                    user_id TEXT,
                    regular_count INTEGER DEFAULT 0,
                    fake_count INTEGER DEFAULT 0,
                    left_count INTEGER DEFAULT 0,
                    PRIMARY KEY (guild_id, user_id)
                );
                """,
                """
                CREATE TABLE IF NOT EXISTS afk_users (
                    guild_id TEXT,
                    user_id TEXT,
                    message TEXT,
                    set_at TEXT,
                    original_nick TEXT,
                    PRIMARY KEY (guild_id, user_id)
                );
                """
            ]

            for script in schema_scripts:
                await self._db.execute(script)

            # Indexes for performance
            indexes = [
                "CREATE INDEX IF NOT EXISTS idx_cases_guild_target ON moderation_cases(guild_id, target_id);",
                "CREATE INDEX IF NOT EXISTS idx_temp_punish_expires ON temp_punishments(active, expires_at);",
                "CREATE INDEX IF NOT EXISTS idx_tickets_guild_chan ON tickets(guild_id, channel_id);",
                "CREATE INDEX IF NOT EXISTS idx_announces_run ON scheduled_announcements(active, run_at);",
                "CREATE INDEX IF NOT EXISTS idx_reminders_remind ON reminders(active, remind_at);",
                "CREATE INDEX IF NOT EXISTS idx_audit_guild_time ON audit_logs(guild_id, timestamp);"
            ]
            for idx in indexes:
                await self._db.execute(idx)

            await self._db.commit()

    async def execute(self, query: str, parameters: Tuple[Any, ...] = ()) -> aiosqlite.Cursor:
        """Execute a write/update statement within thread lock."""
        await self.connect()
        async with self._lock:
            cursor = await self._db.execute(query, parameters)
            await self._db.commit()
            return cursor

    async def executemany(self, query: str, seq_of_parameters: List[Tuple[Any, ...]]) -> aiosqlite.Cursor:
        """Execute batch statement within thread lock."""
        await self.connect()
        async with self._lock:
            cursor = await self._db.executemany(query, seq_of_parameters)
            await self._db.commit()
            return cursor

    async def fetch_one(self, query: str, parameters: Tuple[Any, ...] = ()) -> Optional[Dict[str, Any]]:
        """Fetch a single record as a dictionary."""
        await self.connect()
        async with self._db.execute(query, parameters) as cursor:
            row = await cursor.fetchone()
            if row:
                return dict(row)
            return None

    async def fetch_all(self, query: str, parameters: Tuple[Any, ...] = ()) -> List[Dict[str, Any]]:
        """Fetch multiple records as a list of dictionaries."""
        await self.connect()
        async with self._db.execute(query, parameters) as cursor:
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]

    async def get_guild_settings(self, guild_id: int | str) -> Dict[str, Any]:
        """Fetch guild settings, creating default record if not existing."""
        gid = str(guild_id)
        data = await self.fetch_one("SELECT * FROM guild_settings WHERE guild_id = ?", (gid,))
        if not data:
            await self.execute(
                "INSERT OR IGNORE INTO guild_settings (guild_id) VALUES (?)",
                (gid,)
            )
            data = await self.fetch_one("SELECT * FROM guild_settings WHERE guild_id = ?", (gid,))
        return data or {"guild_id": gid}

    async def update_guild_settings(self, guild_id: int | str, **fields):
        """Update arbitrary columns in guild_settings safely."""
        gid = str(guild_id)
        await self.get_guild_settings(gid) # Ensure row exists
        if not fields:
            return
        set_clauses = [f"{k} = ?" for k in fields.keys()]
        values = list(fields.values()) + [gid]
        query = f"UPDATE guild_settings SET {', '.join(set_clauses)} WHERE guild_id = ?"
        await self.execute(query, tuple(values))

    async def log_audit(self, guild_id: int | str, user_id: int | str, action: str, details: str):
        """Record an action into internal audit_logs table."""
        now = datetime.utcnow().isoformat()
        await self.execute(
            "INSERT INTO audit_logs (guild_id, user_id, action, details, timestamp) VALUES (?, ?, ?, ?, ?)",
            (str(guild_id), str(user_id), action, details, now)
        )

    def backup_database(self) -> str:
        """Create a point-in-time timestamped backup copy of SQLite database file."""
        if not os.path.exists(self.db_path):
            return ""
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        backup_filename = f"backup_{timestamp}.db"
        dest_path = DB_BACKUP_DIR / backup_filename
        
        # Use sqlite3 standard backup API for live WAL consistency
        src = sqlite3.connect(self.db_path)
        dst = sqlite3.connect(str(dest_path))
        src.backup(dst)
        dst.close()
        src.close()
        return str(dest_path)

    def restore_database(self, backup_filepath: str) -> bool:
        """Restore database from backup file."""
        if not os.path.exists(backup_filepath):
            return False
        shutil.copy2(backup_filepath, self.db_path)
        return True

# Global instance
db = DatabaseManager()
