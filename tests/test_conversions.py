# Conversion Quick Reference: the data file and the read-only screen.
import csv
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from brigadeos import conversions  # noqa: E402


class ConversionData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = conversions.load_rows()

    def test_file_parses_every_row(self):
        with open(conversions.DATA_FILE, newline="", encoding="utf-8") as f:
            raw = list(csv.reader(f))
        width = len(raw[0])
        for i, r in enumerate(raw[1:], 2):
            self.assertEqual(len(r), width, f"line {i}: {r}")
        self.assertEqual(len(self.rows), len(raw) - 1)
        for r in self.rows:
            self.assertIn(r["section"], conversions.SECTIONS, r)
            self.assertTrue(r["item"], r)
            self.assertIn(r["source"], conversions.SOURCES, r)
            for k in conversions.NUMBER_FIELDS:
                if r[k] is not None:
                    self.assertGreater(r[k], 0, (r["item"], k))
            if r["section"] != "Basics":
                self.assertTrue(r["oz_cup"] or r["raw_oz_cup"] or r["each_oz"]
                                or r["equals"] or r["notes"], r)

    def test_every_tab_has_rows(self):
        for sec in conversions.SECTIONS:
            self.assertTrue(any(r["section"] == sec for r in self.rows), sec)

    def test_oz_per_cup_times_cups_per_lb_is_about_16(self):
        checked = 0
        for r in self.rows:
            if r["oz_cup"] and r["cups_lb"]:
                checked += 1
                # sources round cups per lb (1.5 instead of 1.45), so allow 0.6
                self.assertAlmostEqual(r["oz_cup"] * r["cups_lb"], 16, delta=0.6,
                                       msg=r["item"])
            if r["raw_oz_cup"] and r["raw_cups_lb"]:
                checked += 1
                self.assertAlmostEqual(r["raw_oz_cup"] * r["raw_cups_lb"], 16, delta=0.6,
                                       msg=r["item"])
        self.assertGreater(checked, 100)

    def test_spice_tbsp_and_oz_agree(self):
        for r in self.rows:
            if r["section"] == "Herbs & Spices" and r["oz_cup"] and r["tbsp_oz"]:
                self.assertAlmostEqual(r["oz_cup"] * r["tbsp_oz"], 16, delta=0.15,
                                       msg=r["item"])
            if r["oz_cup"] and r["oz_tbsp"]:
                self.assertAlmostEqual(r["oz_cup"], 16 * r["oz_tbsp"], delta=0.1,
                                       msg=r["item"])

    def find(self, item):
        hits = [r for r in self.rows if r["item"] == item]
        self.assertEqual(len(hits), 1, item)
        return hits[0]

    def test_averages(self):
        avg = "Average of Gisslen and Book of Yields"
        for item, g, b in (("Baking powder", 8.0, 6.90), ("Baking soda", 9.12, 8.40),
                           ("Salt table", 10.56, 10.32)):
            r = self.find(item)
            self.assertEqual(r["source"], avg, item)
            self.assertAlmostEqual(r["oz_cup"], round((g + b) / 2, 2), places=2, msg=item)
        self.assertEqual(self.find("Baking powder")["oz_cup"], 7.45)
        self.assertEqual(self.find("Baking soda")["oz_cup"], 8.76)
        tartar = self.find("Cream of tartar")
        self.assertEqual((tartar["oz_cup"], tartar["source"]), (6.50, "Book of Yields 8e"))
        self.assertIn("Gisslen", tartar["notes"])

    def test_garlic_and_book_preferred(self):
        self.assertEqual(self.find("Garlic powder")["oz_cup"], 3.70)
        self.assertEqual(self.find("Garlic granulated")["oz_cup"], 6.02)
        self.assertEqual(self.find("Ginger ground")["source"], "Book of Yields 8e")
        self.assertEqual(self.find("Chile flakes red")["oz_cup"], 2.71)

    def test_grams_per_cup(self):
        self.assertEqual(self.find("Butter")["g_cup"], round(8 * 28.35))
        self.assertEqual(self.find("Parmesan grated dry")["g_cup"], round(3.4 * 28.35))
        self.assertEqual(self.find("White rice long grain")["g_cup"], round(6.5 * 28.35))

    def test_search_across_tabs(self):
        hits = conversions.search(self.rows, "rice")
        self.assertGreater(len({h["section"] for h in hits}), 1)
        self.assertEqual(len(conversions.search(self.rows, "")), len(self.rows))
        self.assertEqual(conversions.search(self.rows, "zzzz"), [])


if __name__ == "__main__":
    unittest.main()
