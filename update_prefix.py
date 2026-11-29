import sqlite3
con = sqlite3.connect(r"C:\Users\hp\minecraft_discord_bot\data\bot.db")
con.execute("UPDATE guild_settings SET prefix = '$'")
con.commit()
con.close()
print("Updated prefix to $ in SQLite DB")
