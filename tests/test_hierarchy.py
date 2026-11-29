"""
Unit tests for staff hierarchy logic and authority levels.
"""
import sys
import os
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from bot.permissions.hierarchy import AuthorityLevel

class TestHierarchy(unittest.TestCase):
    def test_authority_rank_order(self):
        # 1 is highest, 8 is lowest
        owner = AuthorityLevel.SERVER_OWNER
        leader = AuthorityLevel.LEADERS
        head_mod = AuthorityLevel.HEAD_MODERATORS
        mod = AuthorityLevel.MODERATORS
        member = AuthorityLevel.REGULAR_MEMBERS

        self.assertTrue(owner.has_authority_over(leader))
        self.assertTrue(leader.has_authority_over(head_mod))
        self.assertTrue(head_mod.has_authority_over(mod))
        self.assertTrue(mod.has_authority_over(member))

        # Equal rank cannot punish equal rank
        self.assertFalse(mod.has_authority_over(mod))

        # Lower rank cannot punish higher rank
        self.assertFalse(mod.has_authority_over(head_mod))
        self.assertFalse(member.has_authority_over(owner))

    def test_can_execute(self):
        head_mod = AuthorityLevel.HEAD_MODERATORS
        # Head mod can execute commands requiring Head Mod, Senior Mod, Mod, Trial Mod, Helper, Regular
        self.assertTrue(head_mod.can_execute(AuthorityLevel.HEAD_MODERATORS))
        self.assertTrue(head_mod.can_execute(AuthorityLevel.MODERATORS))
        self.assertTrue(head_mod.can_execute(AuthorityLevel.REGULAR_MEMBERS))

        # Head mod cannot execute commands requiring Leader or Server Owner
        self.assertFalse(head_mod.can_execute(AuthorityLevel.LEADERS))
        self.assertFalse(head_mod.can_execute(AuthorityLevel.SERVER_OWNER))

    def test_from_string(self):
        self.assertEqual(AuthorityLevel.from_string("Server Owner"), AuthorityLevel.SERVER_OWNER)
        self.assertEqual(AuthorityLevel.from_string("leaders"), AuthorityLevel.LEADERS)
        self.assertEqual(AuthorityLevel.from_string("moderators"), AuthorityLevel.MODERATORS)
        self.assertEqual(AuthorityLevel.from_string("Regular Members"), AuthorityLevel.REGULAR_MEMBERS)
        self.assertEqual(AuthorityLevel.from_string("unknown_role"), AuthorityLevel.REGULAR_MEMBERS)

if __name__ == "__main__":
    unittest.main()
