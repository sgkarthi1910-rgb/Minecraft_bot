"""
Configuration and Environment settings for the Minecraft Discord Bot.
"""
import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env file
load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

# Discord Credentials
DISCORD_TOKEN = os.getenv("DISCORD_TOKEN", "")
DEFAULT_PREFIX = os.getenv("DEFAULT_PREFIX", "!")
BOT_OWNER_ID = int(os.getenv("BOT_OWNER_ID", "0"))

# Database Configuration
DATABASE_URL = os.getenv("DATABASE_URL", str(DATA_DIR / "bot.db"))
DB_BACKUP_DIR = DATA_DIR / "backups"
DB_BACKUP_DIR.mkdir(parents=True, exist_ok=True)

# Minecraft Server Defaults
MC_JAVA_HOST = os.getenv("MC_JAVA_HOST", "node2.vyroxsmp.online")
MC_JAVA_PORT = int(os.getenv("MC_JAVA_PORT", "10010"))
MC_BEDROCK_HOST = os.getenv("MC_BEDROCK_HOST", "node2.vyroxsmp.online")
MC_BEDROCK_PORT = int(os.getenv("MC_BEDROCK_PORT", "10011"))
MC_RCON_HOST = os.getenv("MC_RCON_HOST", "127.0.0.1")
MC_RCON_PORT = int(os.getenv("MC_RCON_PORT", "25575"))
MC_RCON_PASSWORD = os.getenv("MC_RCON_PASSWORD", "")

# Lavalink Configuration
LAVALINK_HOST = os.getenv("LAVALINK_HOST", "127.0.0.1")
LAVALINK_PORT = int(os.getenv("LAVALINK_PORT", "2333"))
LAVALINK_PASSWORD = os.getenv("LAVALINK_PASSWORD", "youshallnotpass")
LAVALINK_SECURE = os.getenv("LAVALINK_SECURE", "false").lower() == "true"

# Staff Hierarchy Definitions (Levels 1 to 8)
# Level 1 is the highest authority; Level 8 is regular members.
HIERARCHY_LEVELS = {
    1: "Server Owner",
    2: "Leaders",
    3: "Head Moderators",
    4: "Senior Moderators",
    5: "Moderators",
    6: "Trial Moderators",
    7: "Helpers",
    8: "Regular Members"
}

HIERARCHY_NAMES_TO_LEVEL = {v.lower(): k for k, v in HIERARCHY_LEVELS.items()}

# Configured Role IDs from Environment
ROLE_SERVER_OWNER_ID = int(os.getenv("ROLE_SERVER_OWNER_ID", "0"))
ROLE_LEADER_ID = int(os.getenv("ROLE_LEADER_ID", "0"))
ROLE_HEAD_MOD_ID = int(os.getenv("ROLE_HEAD_MOD_ID", "0"))
ROLE_SENIOR_MOD_ID = int(os.getenv("ROLE_SENIOR_MOD_ID", "0"))
ROLE_MODERATOR_ID = int(os.getenv("ROLE_MODERATOR_ID", "0"))
ROLE_TRIAL_MOD_ID = int(os.getenv("ROLE_TRIAL_MOD_ID", "0"))
ROLE_HELPER_ID = int(os.getenv("ROLE_HELPER_ID", "0"))

DEFAULT_STAFF_ROLE_IDS = {
    1: ROLE_SERVER_OWNER_ID,
    2: ROLE_LEADER_ID,
    3: ROLE_HEAD_MOD_ID,
    4: ROLE_SENIOR_MOD_ID,
    5: ROLE_MODERATOR_ID,
    6: ROLE_TRIAL_MOD_ID,
    7: ROLE_HELPER_ID
}

# Hosting Profile
LOW_RESOURCE_MODE = os.getenv("LOW_RESOURCE_MODE", "true").lower() == "true"
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
