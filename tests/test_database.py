"""
Test database schema initialization and CRUD operations.
"""
import asyncio
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from bot.core.database import db

async def run_db_tests():
    print("Testing DB schema init...")
    await db.init_schema()
    print("Schema initialized.")
    
    # Test inserting guild settings
    test_guild_id = "123456789012345678"
    settings = await db.get_guild_settings(test_guild_id)
    assert settings["guild_id"] == test_guild_id
    print("Default settings retrieved:", settings["prefix"])
    
    # Update settings
    await db.update_guild_settings(test_guild_id, prefix="?", language="es_ES")
    updated = await db.get_guild_settings(test_guild_id)
    assert updated["prefix"] == "?"
    assert updated["language"] == "es_ES"
    print("Settings updated successfully.")
    
    # Test moderation case logging
    cursor = await db.execute(
        "INSERT INTO moderation_cases (guild_id, target_id, target_name, moderator_id, moderator_name, action, reason, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (test_guild_id, "111", "Griefer", "222", "Staff", "ban", "Griefing diamond mine", "2026-11-29T10:00:00")
    )
    case_id = cursor.lastrowid
    assert case_id is not None
    case = await db.fetch_one("SELECT * FROM moderation_cases WHERE case_id = ?", (case_id,))
    assert case["action"] == "ban"
    print("Moderation case verified. ID:", case_id)
    
    # Test backup
    backup_path = db.backup_database()
    assert os.path.exists(backup_path)
    print("Backup created at:", backup_path)
    
    await db.close()
    print("All DB tests passed!")

if __name__ == "__main__":
    asyncio.run(run_db_tests())
