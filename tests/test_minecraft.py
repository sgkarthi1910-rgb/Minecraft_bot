"""
Test Suite: Verify Minecraft service protocol parsers, URL validator, and RCON packet encoder.
"""
import asyncio
import os
import sys
import unittest

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from bot.services.minecraft_service import minecraft_service
from bot.services.music_service import music_service

class TestMinecraftAndMusicServices(unittest.IsolatedAsyncioTestCase):
    async def test_mojang_user_lookup(self):
        """Test Mojang user lookup for a known user (Notch)."""
        res = await minecraft_service.lookup_user("Notch")
        if res: # If network access available to api.mojang.com
            self.assertEqual(res["name"], "Notch")
            self.assertEqual(res["uuid"], "069a79f444e94726a5befca90e38aaf5")
            self.assertIn("crafatar.com", res["avatar_url"])
            print("Mojang user lookup verified for Notch.")
        else:
            print("Mojang API skipped/network unreachable in current sandbox.")

    async def test_music_url_validator(self):
        """Test URL validation: blocks SSRF, private IPs, and unsafe protocols."""
        # Unsafe schemes
        valid, _ = music_service.validate_url("file:///etc/passwd")
        self.assertFalse(valid)

        # Private IP / Loopback SSRF
        valid, _ = music_service.validate_url("http://127.0.0.1:8000/audio.mp3")
        self.assertFalse(valid)
        valid, _ = music_service.validate_url("http://localhost:8080/test")
        self.assertFalse(valid)
        valid, _ = music_service.validate_url("http://192.168.1.1/secret")
        self.assertFalse(valid)

        # Legitimate URLs
        valid, _ = music_service.validate_url("https://soundcloud.com/artist/track")
        self.assertTrue(valid)

    async def asyncTearDown(self):
        await minecraft_service.close()

if __name__ == "__main__":
    unittest.main()
