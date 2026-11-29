"""
Test Suite: Verify that commands_catalog.json and permission_matrix.json
contain exactly 600 unique commands with all required fields.
"""
import json
import os
import sys
import unittest

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
CATALOG_PATH = os.path.join(BASE_DIR, "commands_catalog.json")
MATRIX_PATH = os.path.join(BASE_DIR, "permission_matrix.json")

class TestCommandCatalog(unittest.TestCase):
    def setUp(self):
        self.assertTrue(os.path.exists(CATALOG_PATH), "commands_catalog.json must exist")
        self.assertTrue(os.path.exists(MATRIX_PATH), "permission_matrix.json must exist")
        with open(CATALOG_PATH, "r", encoding="utf-8") as f:
            self.catalog = json.load(f)
        with open(MATRIX_PATH, "r", encoding="utf-8") as f:
            self.matrix = json.load(f)

    def test_exact_600_commands(self):
        """1. Confirm the command catalogue has exactly 600 unique command actions."""
        self.assertEqual(len(self.catalog), 600, f"Expected exactly 600 commands in catalog, got {len(self.catalog)}")
        self.assertEqual(len(self.matrix), 600, f"Expected exactly 600 commands in permission matrix, got {len(self.matrix)}")

    def test_unique_ids_and_names(self):
        """Confirm all IDs and names are unique."""
        ids = set()
        names = set()
        for i, cmd in enumerate(self.catalog, 1):
            self.assertEqual(cmd["id"], i, f"Expected sequential ID {i}, got {cmd['id']}")
            self.assertNotIn(cmd["id"], ids, f"Duplicate ID: {cmd['id']}")
            ids.add(cmd["id"])
            self.assertNotIn(cmd["name"], names, f"Duplicate name: {cmd['name']}")
            names.add(cmd["name"])

    def test_required_fields_present(self):
        """Every entry must contain: Command ID, name, category, description, arguments, example, authority, discord permissions, confirmation, enabled, module."""
        required_keys = {
            "id", "name", "category", "description", "arguments",
            "example", "authority", "discord_permissions", "confirmation_required",
            "enabled", "module"
        }
        valid_authorities = {
            "Server Owner", "Leaders", "Head Moderators", "Senior Moderators",
            "Moderators", "Trial Moderators", "Helpers", "Regular Members"
        }
        for cmd in self.catalog:
            self.assertTrue(required_keys.issubset(cmd.keys()), f"Command {cmd.get('name')} is missing required keys")
            self.assertIn(cmd["authority"], valid_authorities, f"Invalid authority {cmd['authority']} in command {cmd['name']}")
            self.assertIsInstance(cmd["discord_permissions"], list)
            self.assertIsInstance(cmd["confirmation_required"], bool)
            self.assertIsInstance(cmd["enabled"], bool)
            self.assertTrue(len(cmd["description"]) > 5, f"Description too short for {cmd['name']}")

    def test_matrix_coverage(self):
        """Confirm permission matrix maps 1:1 with catalog."""
        for cmd in self.catalog:
            name = cmd["name"]
            self.assertIn(name, self.matrix, f"Command {name} missing from permission matrix")
            m_entry = self.matrix[name]
            self.assertEqual(m_entry["id"], cmd["id"])
            self.assertEqual(m_entry["authority"], cmd["authority"])

if __name__ == "__main__":
    unittest.main()
