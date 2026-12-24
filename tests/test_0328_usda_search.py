"""Next update: USDA search ranks every match before trimming the list.

Before, the query kept only the first 400 matches and then ranked them, so
searching "salt" never showed "Salt, table" (match 494 of 653).
"""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from brigadeos import db, nutrition  # noqa: E402


class UsdaSearchRanksAllMatches(unittest.TestCase):
    def setUp(self):
        self.db = db.Database(":memory:")

    def test_salt_finds_salt_table(self):
        if not nutrition.usda_available(self.db):
            self.skipTest("USDA add-on not present")
        hits = nutrition.search_usda("salt", self.db, limit=100)
        names = [h["description"] for h in hits]
        self.assertIn("Salt, table", names)
        self.assertEqual(names[0], "Salt, table")

    def test_common_words_still_return_results(self):
        if not nutrition.usda_available(self.db):
            self.skipTest("USDA add-on not present")
        for q in ("raw", "beef", "oil"):
            self.assertTrue(nutrition.search_usda(q, self.db, limit=100), q)
