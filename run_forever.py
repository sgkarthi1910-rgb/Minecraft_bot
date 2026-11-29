"""
Minecraft Discord Bot - Auto-Restart Watchdog Supervisor
Monitors bot/main.py and automatically restarts it if it exits or disconnects.
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
MAIN_SCRIPT = BASE_DIR / "bot" / "main.py"
LOGS_DIR = BASE_DIR / "data" / "logs"
LOGS_DIR.mkdir(parents=True, exist_ok=True)
WATCHDOG_LOG = LOGS_DIR / "watchdog.log"


def log_event(message: str) -> None:
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    entry = f"[{timestamp}] [WATCHDOG] {message}"
    print(entry, flush=True)
    try:
        with open(WATCHDOG_LOG, "a", encoding="utf-8") as f:
            f.write(entry + "\n")
    except Exception:
        pass


def run_bot_loop() -> None:
    log_event("==================================================")
    log_event("Starting 24/7 Watchdog Supervisor for Minecraft Discord Bot")
    log_event(f"Target Script: {MAIN_SCRIPT}")
    log_event("Press Ctrl+C to stop the watchdog.")
    log_event("==================================================")

    crash_timestamps: list[float] = []

    while True:
        start_time = time.time()
        log_event("Launching bot process (python bot/main.py)...")

        try:
            # Run bot/main.py in current environment
            process = subprocess.Popen(
                [sys.executable, str(MAIN_SCRIPT)],
                cwd=str(BASE_DIR),
            )
            return_code = process.wait()

        except KeyboardInterrupt:
            log_event("Received shutdown signal (Ctrl+C). Terminating bot...")
            if 'process' in locals() and process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
            log_event("Watchdog terminated cleanly.")
            sys.exit(0)
        except Exception as e:
            log_event(f"Unexpected error launching bot process: {e}")
            return_code = 1

        run_duration = time.time() - start_time
        now = time.time()
        crash_timestamps.append(now)

        # Retain only crashes within the last 60 seconds
        crash_timestamps = [t for t in crash_timestamps if now - t < 60]

        log_event(f"Bot process stopped with exit code: {return_code} (ran for {int(run_duration)}s)")

        # Backoff delay if crashing in rapid succession
        if len(crash_timestamps) >= 5:
            delay = 30
            log_event(f"Rapid crash rate detected ({len(crash_timestamps)} crashes in 60s). Pausing for {delay}s before restart...")
        elif return_code == 0:
            delay = 1
            log_event("Bot exited cleanly. Restarting in 1s...")
        else:
            delay = 3
            log_event(f"Recovering from exit code {return_code}. Relaunching in {delay}s...")

        try:
            time.sleep(delay)
        except KeyboardInterrupt:
            log_event("Received shutdown signal during delay. Exiting watchdog.")
            sys.exit(0)


if __name__ == "__main__":
    run_bot_loop()
