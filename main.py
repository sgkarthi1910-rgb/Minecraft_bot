"""
Root Entry Point for Cloud Hosting Panels (ACLClouds / Pterodactyl / VPS).
Allows host panels that default to `python main.py` to start the bot seamlessly.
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
