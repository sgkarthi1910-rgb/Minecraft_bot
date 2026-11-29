"""
Entry point for hosting panels expecting `app.py` (ACLClouds / Pterodactyl).
Delegates directly to the bot's main runtime.
"""
import sys
import asyncio
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from bot.main import main

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
