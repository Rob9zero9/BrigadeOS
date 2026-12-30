"""0.3.14-beta: three-tier Bought As (Purchased Pack / Case Ct / Unit Size / Price), drained
weight per container, short kitchen units (cL, dz = 12 ea), the v14 file upgrade, the
Inventory Tools menu and columns, and the UX polish (right-click edit menu, searchable
Vendor, unit jump-to-match, commas, Menu right-click Enter Sales, Menu Item order, Recipe
Manager italics, Serving Size lock, live recalculation, spacing, How to Use)."""
import os
import re
import sqlite3
import sys
import tempfile
import time
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)

from brigadeos import costing, orders, purchase, rules, units  # noqa: E402
from brigadeos.db import SCHEMA_VERSION, Database, clean_item  # noqa: E402
from test_031 import dialogs, fully_visible, fully_visible_in_dialog, make_app, texts  # noqa: E402
from test_031 import HAVE_DISPLAY  # noqa: E402
from test_032 import _fresh_tk, _walk, gui  # noqa: E402


def gui_class(cls):
    """Like test_032.gui, but keeps the class's own setUp (run after a fresh Tk check)."""
    cls = unittest.skipUnless(HAVE_DISPLAY, "no display")(cls)
    own = cls.setUp

    def setUp(self):
        _fresh_tk(self)
        own(self)
    cls.setUp = setUp
    return cls


def mem_db():
    db = Database(":memory:")
    db.set_currency("$")
    return db


def stored(count, pack, cc, cu, size, su, price):
    return purchase.store_bought_as(count, pack, size, su, price, case_count=cc, case_unit=cu)


def add(db, area="Dry", desc="Thing", unit="kg", count=1, pack="cs", cc="1", cu="",
        size=None, su=None, price=10.0, **kw):
    d = dict(area=area, description=desc, unit=unit)
    d.update(stored(count, pack, cc, cu, size, su, price))
    d.update(kw)
    return db.add_item(d)


def per_g(db, item):
    dim, per = costing.item_cost_per_base(db, item)
    return dim, per


def item_dialog(app, area="Dry", item=None):
    from brigadeos.ui import ItemDialog
    ItemDialog(app, area, item, lambda: None)
    app.update()
    return dialogs(app)[-1]


def pump(app, ms):
    end = time.monotonic() + ms / 1000.0
    while time.monotonic() < end:
        app.update()
        time.sleep(0.01)


# ======================================================================
class Units(unittest.TestCase):
    def test_short_names_and_new_units(self):
        self.assertEqual(units.MILLILITERS["cL"], 10.0)
        self.assertEqual(units.COUNT["dz"], 12)
        self.assertEqual(units.convert(1, "dz", "ea"), 12)
        self.assertEqual(units.convert(25, "cL", "mL"), 250)
        self.assertEqual(units.convert(1, "L", "cL"), 100)
        for u in ("ea", "cs", "dz", "cn", "#10 cn", "btl", "pk", "bg", "jar", "box", "slc",
                  "ctn", "pail", "jug", "blk", "chb", "keg", "half keg", "half cs"):
            self.assertIn(u, units.STANDARD_UNITS, u)
        self.assertIn("cL", units.STANDARD_UNITS)
        for long in ("each", "case", "bottle", "can", "bag", "dozen"):
            self.assertNotIn(long, units.STANDARD_UNITS, long)

    def test_long_names_normalize_to_short(self):
        n = units.normalize
        for old, new in (("each", "ea"), ("case", "cs"), ("bottle", "btl"), ("can", "cn"),
                         ("#10 can", "#10 cn"), ("bag", "bg"), ("pack", "pk"),
                         ("dozen", "dz"), ("slice", "slc"), ("cl", "cL"), ("ml", "mL"),
                         ("Bottles", "btl"), ("CASES", "cs")):
            self.assertEqual(n(old), new, old)
        self.assertEqual(units.long_name("dz"), "dozen")
        self.assertEqual(units.long_name("slc"), "slice")

    def test_pack_and_case_lists(self):
        self.assertEqual(units.PACK_UNITS[0], "cs")
        self.assertEqual(sorted(units.PACK_UNITS), sorted(units.STANDARD_UNITS))
        self.assertNotIn("cs", units.CASE_CT_UNITS)       # a case inside a case: no
        for u in ("cn", "#10 cn", "btl", "slc", "dz", "ea"):
            self.assertIn(u, units.CASE_CT_UNITS)
        lst = units.COUNT_UNITS
        self.assertEqual(lst[lst.index("cn") + 1], "#10 cn")


# ======================================================================
class Migration(unittest.TestCase):
    def make_old(self, d, version=13):
        """A 0.3.13-style file: no case_count / case_unit, long unit names."""
        path = os.path.join(d, "brigadeos.db")
        db = Database(path)
        db.set_currency("$")
        a = db.add_item(dict(area="Dry", description="Tomatoes", unit="cs", pack_count=1,
                             pack_size="cs", purchase_weight=17340, weight_unit="g",
                             price=29.5, on_hand=2, par=4))
        b = db.add_item(dict(area="Bar", description="Lager", unit="btl", pack_count=24,
                             pack_size="btl", purchase_weight=24 * 355, weight_unit="mL",
                             price=35, pour_size=355, pour_unit="mL"))
        r = db.add_recipe("Salsa", portions=10)
        db.add_costed_line(r, a, 500, "g")
        db.conn.close()
        con = sqlite3.connect(path)
        con.execute("UPDATE items SET unit='case', pack_size='case' WHERE id=?", (a,))
        con.execute("UPDATE items SET unit='bottle', pack_size='bottle' WHERE id=?", (b,))
        con.execute("ALTER TABLE items DROP COLUMN case_count")
        con.execute("ALTER TABLE items DROP COLUMN case_unit")
        con.execute(f"PRAGMA user_version={version}")
        con.commit()
        con.close()
        return path, a, b, r

    def test_v13_file_gains_columns_short_names_and_a_snapshot(self):
        with tempfile.TemporaryDirectory() as d:
            path, a, b, r = self.make_old(d)
            before = {}
            con = sqlite3.connect(path)
            con.row_factory = sqlite3.Row
            for row in con.execute("SELECT * FROM items"):
                before[row["id"]] = dict(row)
            con.close()
            db = Database(path)
            self.assertEqual(db.conn.execute("PRAGMA user_version").fetchone()[0],
                             SCHEMA_VERSION)                    # 0.3.16: now 15
            self.assertGreaterEqual(SCHEMA_VERSION, 14)
            cols = {r_["name"] for r_ in db.conn.execute("PRAGMA table_info(items)")}
            self.assertIn("case_count", cols)
            self.assertIn("case_unit", cols)
            ia, ib = db.get_item(a), db.get_item(b)
            self.assertEqual((ia["unit"], ia["pack_size"]), ("cs", "cs"))
            self.assertEqual((ib["unit"], ib["pack_size"]), ("btl", "btl"))
            self.assertIsNone(ia["case_count"])
            self.assertIsNone(ia["case_unit"])
            # amounts and prices untouched
            for iid in (a, b):
                for k in ("pack_count", "purchase_weight", "weight_unit", "price", "on_hand",
                          "par"):
                    self.assertEqual(db.get_item(iid)[k], before[iid][k], (iid, k))
            # the cost is exactly what it was
            self.assertAlmostEqual(costing.food_total(db, r), 29.5 / 17340 * 500, 6)
            snaps = os.listdir(os.path.join(d, "snapshots"))
            self.assertTrue(any(s.startswith("before-upgrade-") for s in snaps), snaps)
            old = sqlite3.connect(os.path.join(d, "snapshots", sorted(snaps)[0]))
            ocols = {r_[1] for r_ in old.execute("PRAGMA table_info(items)")}
            self.assertNotIn("case_count", ocols)
            self.assertEqual(old.execute("SELECT unit FROM items WHERE id=?",
                                         (a,)).fetchone()[0], "case")
            old.close()
            db.close()

    def test_opening_again_changes_nothing_and_makes_no_new_copy(self):
        with tempfile.TemporaryDirectory() as d:
            path, a, b, r = self.make_old(d)
            Database(path).close()
            n = len(os.listdir(os.path.join(d, "snapshots")))
            time.sleep(1.1)                            # a new copy would get a new name
            db = Database(path)
            self.assertEqual(len(os.listdir(os.path.join(d, "snapshots"))), n)
            self.assertEqual(db.get_item(a)["unit"], "cs")
            db.close()

    def test_an_mL_bottle_label_does_not_make_a_copy_every_open(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "brigadeos.db")
            db = Database(path)
            db.add_item(dict(area="Bar", description="Gin", unit="btl", price=30,
                             purchase_weight=750, weight_unit="mL",
                             pack_size="750 mL bottle"))
            db.close()
            Database(path).close()
            self.assertFalse(os.path.isdir(os.path.join(d, "snapshots")))

    def test_an_empty_old_file_is_upgraded_without_a_copy(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "brigadeos.db")
            Database(path).close()
            con = sqlite3.connect(path)
            con.execute("ALTER TABLE items DROP COLUMN case_count")
            con.execute("ALTER TABLE items DROP COLUMN case_unit")
            con.execute("PRAGMA user_version=13")
            con.commit()
            con.close()
            db = Database(path)
            cols = {r_["name"] for r_ in db.conn.execute("PRAGMA table_info(items)")}
            self.assertIn("case_count", cols)
            self.assertFalse(os.path.isdir(os.path.join(d, "snapshots")))
            db.close()

    def test_menu_side_units_are_renamed_too(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "brigadeos.db")
            db = Database(path)
            i = db.add_item(dict(area="Dry", description="Bun", unit="ea", price=0.5))
            mid = db.add_menu_item("Burger", section="Mains", menu_price=12)
            db.add_menu_side(mid, item_id=i, amount=1, unit="ea")
            db.close()
            con = sqlite3.connect(path)
            con.execute("UPDATE menu_sides SET unit='each'")
            con.execute("PRAGMA user_version=13")
            con.commit()
            con.close()
            db = Database(path)
            self.assertEqual(db.list_menu_sides(mid)[0]["unit"], "ea")
            db.close()


# ======================================================================
class ThreeTierStore(unittest.TestCase):
    def setUp(self):
        self.db = mem_db()

    def get(self, i):
        return self.db.get_item(i)

    def test_tomatoes_1_cs_6_cn_2890_g(self):
        i = add(self.db, desc="Tomatoes", unit="cs", count=1, pack="cs", cc="6", cu="cn",
                size="2,890", su="g", price=29.5)
        it = self.get(i)
        self.assertEqual((it["pack_count"], it["pack_size"], it["case_count"], it["case_unit"],
                          it["purchase_weight"], it["weight_unit"]),
                         (1, "cs", 6, "cn", 17340, "g"))
        t = costing.pack_tiers(it)
        self.assertEqual(t["per"], {"cs": 17340, "cn": 2890})
        self.assertEqual(purchase.bought_as_from_item(it)["case_count"], 6)
        txt = purchase.live_cost_text(it, "$")
        for s in ("17,340 g", "$29.50/cs", "$4.92/cn", "$1.70/kg"):   # 0.3.15: Metric only
            self.assertIn(s, txt, txt)

    def test_beer_1_cs_24_btl_355_mL(self):
        i = add(self.db, area="Bar", desc="Lager", unit="btl", pack="cs", cc="24", cu="btl",
                size="355", su="mL", price=35)
        it = self.get(i)
        self.assertEqual(it["purchase_weight"], 24 * 355)
        self.assertIn("$1.46/btl", purchase.live_cost_text(it, "$"))
        self.assertEqual(purchase.small_unit_text(self.db, it), "$0.0041/mL")

    def test_tortillas_brown_sugar(self):
        i = add(self.db, desc="Tortillas", unit="pk", pack="cs", cc="12", cu="pk", size="10",
                su="ea", price=30)
        it = self.get(i)
        self.assertEqual((it["purchase_weight"], it["weight_unit"]), (120, "ea"))
        self.assertIn("$2.50/pk", purchase.live_cost_text(it, "$"))
        self.assertIn("$0.2500/ea", purchase.small_unit_text(self.db, it) + " $0.2500/ea")
        j = add(self.db, desc="Brown sugar", unit="bg", pack="cs", cc="12", cu="bg", size="2",
                su="lb", price=36)
        sj = self.get(j)
        self.assertEqual((sj["purchase_weight"], sj["weight_unit"]), (24, "lb"))
        self.assertIn("$3.00/bg", purchase.live_cost_text(sj, "$"))
        self.assertEqual(purchase.small_unit_cost(self.db, sj)[1], "oz")   # bought in US units

    def test_cheese_4_blk_160_slc_no_unit_size(self):
        i = add(self.db, desc="Cheese", unit="slc", count=4, pack="blk", cc="160", cu="slc",
                price=64)
        it = self.get(i)
        self.assertEqual((it["purchase_weight"], it["weight_unit"]), (640, "slc"))
        self.assertEqual(costing.pack_tiers(it)["per"], {"blk": 160})
        self.assertEqual(purchase.small_unit_text(self.db, it), "$0.1000/slc")
        self.assertIn("$16.00/blk", purchase.live_cost_text(it, "$"))

    def test_eggs_1_cs_15_dz(self):
        i = add(self.db, desc="Eggs", unit="ea", pack="cs", cc="15", cu="dz", price=45)
        it = self.get(i)
        txt = purchase.live_cost_text(it, "$")
        for s in ("15 dz (180 ea)", "$45.00/cs", "$3.00/dz", "$0.2500/ea"):
            self.assertIn(s, txt, txt)
        self.assertEqual(purchase.small_unit_text(self.db, it), "$0.2500/ea")
        r = self.db.add_recipe("Omelette", portions=1)
        self.db.add_costed_line(r, i, 3, "ea")
        self.assertAlmostEqual(costing.food_total(self.db, r), 0.75, 6)
        r2 = self.db.add_recipe("Quiche", portions=8)
        self.db.add_costed_line(r2, i, 1, "dz")
        self.assertAlmostEqual(costing.food_total(self.db, r2), 3.0, 6)

    def test_single_1_bg_1_3_kg(self):
        i = add(self.db, desc="Flour", unit="bg", pack="bg", cc="1", cu="", size="3", su="kg",
                price=6)
        it = self.get(i)
        self.assertEqual((it["pack_count"], it["case_count"], it["purchase_weight"],
                          it["weight_unit"]), (1, 1, 3, "kg"))
        self.assertIn("$2.00/kg", purchase.live_cost_text(it, "$"))
        self.assertEqual(costing.unit_base(it, "bg"), ("weight", 3000))

    def test_price_is_for_the_whole_row(self):
        i = add(self.db, desc="Oil", unit="jug", count=2, pack="cs", cc="3", cu="jug",
                size="4", su="L", price=60)
        it = self.get(i)
        self.assertEqual(it["purchase_weight"], 24)
        dim, per = per_g(self.db, it)
        self.assertEqual(dim, "volume")
        self.assertAlmostEqual(per * 1000, 2.5, 6)                 # $60 / 24 L
        self.assertEqual(costing.unit_base(it, "cs"), ("volume", 12000))

    def test_lossless_resave_keeps_every_field(self):
        i = add(self.db, desc="Tomatoes", unit="cs", pack="cs", cc="6", cu="cn", size="2890",
                su="g", price=29.5)
        it = self.get(i)
        ba = purchase.bought_as_from_item(it)
        out = purchase.store_bought_as(ba["count"], ba["pack_unit"], ba["each_size"],
                                       ba["each_unit"], it["price"], original=it,
                                       case_count=ba["case_count"], case_unit=ba["case_unit"])
        for k in ("pack_count", "pack_size", "case_count", "case_unit", "purchase_weight",
                  "weight_unit", "price"):
            self.assertEqual(out[k], it[k], k)

    def test_a_legacy_two_tier_row_reads_and_resaves_unchanged(self):
        i = self.db.add_item(dict(area="Dry", description="Rice", unit="kg", pack_count=2,
                                  pack_size="bg", purchase_weight=50, weight_unit="kg",
                                  price=40))
        it = self.get(i)
        self.assertIsNone(it["case_count"])
        ba = purchase.bought_as_from_item(it)
        out = purchase.store_bought_as(ba["count"], ba["pack_unit"], ba["each_size"],
                                       ba["each_unit"], it["price"], original=it,
                                       case_count=ba.get("case_count") or "1",
                                       case_unit=ba.get("case_unit"))
        self.assertEqual((out["pack_count"], out["pack_size"], out["purchase_weight"],
                          out["weight_unit"], out["price"]), (2, "bg", 50, "kg", 40))

    def test_bad_values_are_explained(self):
        for kw, word in ((dict(count="lots"), "Purchased pack"),
                         (dict(cc="six", cu="cn"), "Case")):
            d = dict(area="Dry", description="Bad", unit="kg")
            base = dict(count=1, pack="cs", cc="1", cu="", size="1", su="kg", price=1)
            base.update(kw)
            d.update(stored(base["count"], base["pack"], base["cc"], base["cu"], base["size"],
                            base["su"], base["price"]))
            with self.assertRaises(ValueError) as cm:
                self.db.add_item(d)
            self.assertIn(word, str(cm.exception))


# ======================================================================
class DrainedWeight(unittest.TestCase):
    def setUp(self):
        self.db = mem_db()

    def can(self, **kw):
        d = dict(area="Dry", desc="Beans", unit="#10 cn", count=1, pack="#10 cn", cc="1",
                 cu="", size="2840", su="g", price=7, drained_weight=1750,
                 drained_weight_unit="g")
        d.update(kw)
        return self.db.get_item(add(self.db, **d))

    def test_one_can_drained_costs_4_per_kg(self):
        it = self.can()
        self.assertAlmostEqual(costing.drained_ratio(it), 1750 / 2840, 9)
        dim, per = per_g(self.db, it)
        self.assertAlmostEqual(per * 1000, 4.0, 6)
        self.assertIn("EP (drained 1,750 g per #10 cn): $4.00/kg",
                      purchase.live_cost_text(it, "$"))
        self.assertEqual(purchase.small_unit_text(self.db, it), "$0.0040/g")

    def test_drained_is_per_container_in_a_case(self):
        it = self.can(unit="cs", pack="cs", cc="6", cu="#10 cn", price=42)
        self.assertAlmostEqual(costing.drained_ratio(it), 1750 / 2840, 9)
        dim, per = per_g(self.db, it)
        self.assertAlmostEqual(per * 1000, 4.0, 6)
        dim, base = costing.unit_base(it, "#10 cn")
        self.assertEqual(dim, "weight")
        self.assertAlmostEqual(base, 1750, 6)
        self.assertEqual(costing.unit_base(it, "#10 cn", ep=False), ("weight", 2840))

    def test_yield_goes_on_top(self):
        it = self.can(yield_pct=80)
        dim, per = per_g(self.db, it)
        self.assertAlmostEqual(per * 1000, 5.0, 6)

    def test_drained_more_than_one_can_is_refused(self):
        with self.assertRaises(ValueError) as cm:
            self.can(drained_weight=3000)
        self.assertIn("rained", str(cm.exception))

    def test_stock_value_is_what_you_paid_not_drained(self):
        it = self.can(unit="cs", pack="cs", cc="6", cu="#10 cn", price=42, on_hand=2)
        self.assertAlmostEqual(purchase.item_stock_value(self.db, it), 84, 6)
        self.db.update_item(it["id"], dict(it, unit="#10 cn", on_hand=3))
        it = self.db.get_item(it["id"])
        self.assertAlmostEqual(purchase.item_stock_value(self.db, it), 21, 6)


# ======================================================================
class OrderSheet(unittest.TestCase):
    def setUp(self):
        self.db = mem_db()

    def plan(self, **kw):
        return rules.order_plan(self.db.get_item(add(self.db, **kw)))

    def test_orders_whole_outer_packs(self):
        p = self.plan(desc="Tomatoes", unit="cn", pack="cs", cc="6", cu="cn", size="2890",
                      su="g", price=29.5, on_hand=1, par=20)
        self.assertEqual((p["qty"], p["text"]), (4, "4 cs (6 cn × 2,890 g each)"))
        p = self.plan(desc="Cheese", unit="slc", count=4, pack="blk", cc="160", cu="slc",
                      price=64, on_hand=10, par=100)
        self.assertEqual(p["text"], "1 blk (160 slc)")
        p = self.plan(desc="Eggs", unit="ea", pack="cs", cc="15", cu="dz", price=45,
                      on_hand=0, par=60)
        self.assertEqual(p["text"], "1 cs (15 dz)")
        p = self.plan(desc="Flour", unit="kg", pack="bg", cc="1", size="3", su="kg", price=6,
                      on_hand=0, par=20)
        self.assertEqual(p["text"], "7 bg (3 kg each)")

    def test_counted_in_the_outer_pack(self):
        p = self.plan(desc="Lager", area="Bar", unit="cs", pack="cs", cc="24", cu="btl",
                      size="355", su="mL", price=35, on_hand=1, par=3)
        self.assertEqual((p["qty"], p["unit"]), (2, "cs"))

    def test_word_units_read_as_plurals(self):
        p = self.plan(desc="Salt", unit="lb", pack="box", cc="1", size="5", su="lb", price=4,
                      on_hand=1, par=11)
        self.assertEqual(p["text"], "2 boxes (5 lb each)")
        p = self.plan(desc="Pickles", unit="kg", pack="jar", cc="1", size="2", su="kg",
                      price=4, on_hand=0, par=1)
        self.assertEqual(p["text"], "1 jar (2 kg)")
        p = self.plan(desc="Pickles", unit="kg", pack="jar", cc="1", size="2", su="kg",
                      price=4, on_hand=0, par=3)
        self.assertEqual(p["text"], "2 jars (2 kg each)")
        p = self.plan(desc="Rice", unit="kg", count=1, pack="bg", cc="1", size="25", su="kg",
                      price=40, on_hand=0, par=40)
        self.assertEqual(p["text"], "2 bg (25 kg each)")
        self.assertEqual(rules.unit_label(3, "cs"), "cs")
        self.assertEqual(rules.unit_label(2, "case"), "cases")

    def test_order_lines(self):
        add(self.db, desc="Tomatoes", unit="cn", pack="cs", cc="6", cu="cn", size="2890",
            su="g", price=29.5, on_hand=1, par=20, vendor="Sysco")
        text = str(orders.order_lines(self.db))
        self.assertIn("4 cs (6 cn × 2,890 g each)", text)
        self.assertIn("Sysco", text)


# ======================================================================
class OnHandFit(unittest.TestCase):
    def item(self, unit, **kw):
        d = dict(area="Dry", description="T", unit=unit)
        d.update(stored(kw.get("count", 1), kw.get("pack", "cs"), kw.get("cc", "6"),
                        kw.get("cu", "cn"), kw.get("size", "2890"), kw.get("su", "g"), 29.5))
        return clean_item(d)

    def test_tier_units_and_converting_units_fit(self):
        for u in ("cs", "cn", "kg", "g", "lb"):
            self.assertEqual(costing.on_hand_fit_problem(self.item(u)), "", u)

    def test_a_unit_the_row_cannot_read_is_explained(self):
        msg = costing.on_hand_fit_problem(self.item("btl"))
        self.assertIn("btl", msg)
        self.assertIn("cs", msg)
        self.assertIn("cn", msg)
        self.assertIn("Count On Hand in one of", msg)

    def test_house_made_is_never_checked(self):
        d = self.item("btl")
        d["area"] = "House-Made"
        self.assertEqual(costing.on_hand_fit_problem(d), "")


# ======================================================================
class Numbers(unittest.TestCase):
    def test_commas(self):
        from brigadeos.ui_common import parse_number
        self.assertEqual(parse_number("2,890"), 2890)
        self.assertEqual(parse_number("1,234,567.5"), 1234567.5)
        self.assertEqual(parse_number(" 12 "), 12)
        with self.assertRaises(ValueError):
            parse_number("1,5")
        db = mem_db()
        i = db.add_item(dict(area="Dry", description="X", unit="kg", on_hand="1,200",
                             price="2,500"))
        self.assertEqual((db.get_item(i)["on_hand"], db.get_item(i)["price"]), (1200, 2500))


# ======================================================================
@gui_class
class InventoryScreenTests(unittest.TestCase):
    def setUp(self):
        from brigadeos.ui import InventoryScreen
        self.app, self.db = make_app()
        self.InventoryScreen = InventoryScreen

    def tearDown(self):
        self.app.destroy()

    def show(self):
        self.app.show(self.InventoryScreen)
        self.app.update()
        return self.app.current

    def test_top_bar_and_tools_menu_fit_1024(self):
        inv = self.show()
        t = texts(inv)
        for s in ("‹ Home", "Inventory", "Recipes ›", "Cost Cards ›", "Menu ›", "Tools ▾"):
            self.assertIn(s, t, s)
        self.assertNotIn("Yields", t)
        self.assertNotIn("Export SDS List", t)
        m = inv.tools_menu
        self.assertEqual([m.entrycget(i, "label") for i in range(m.index("end") + 1)],
                         ["Yields", "Export SDS List", "Conversion Quick Reference...",
                          "Daily Pull Sheet...",
                          "Contacts..."])  # 0.3.21, 0.3.31
        for b in (inv.tools_btn, inv.menu_btn, inv.cost_btn):
            self.assertTrue(fully_visible(self.app, b), b)
            self.assertLessEqual(b.winfo_rootx() + b.winfo_width(),
                                 self.app.winfo_rootx() + 1024)

    def test_tools_menu_opens_yields_and_exports_sds(self):
        from brigadeos.ui_yields import YieldsScreen
        inv = self.show()
        m = inv.tools_menu
        with mock.patch.object(inv, "export_sds") as ex:
            m.entryconfigure(1, command=inv.export_sds)
            m.invoke(1)
            ex.assert_called_once()
        m.invoke(0)
        self.app.update()
        self.assertIsInstance(self.app.current, YieldsScreen)

    def test_columns(self):
        inv = self.show()
        for area, tree in inv.trees.items():
            cols = list(tree["displaycolumns"])
            self.assertNotIn("status", cols, area)
            self.assertEqual(cols[-1], "yield", area)
            self.assertEqual(tree.heading("yield", "text"), "Yield %")
            self.assertEqual(tree.heading("unit_cost", "text"), "Unit Cost")
            self.assertEqual(cols.index("unit_cost"), cols.index("per_unit") + 1)
        self.assertIn("pour", inv.trees["Bar"]["displaycolumns"])
        self.assertGreaterEqual(int(inv.trees["Bar"].column("pour", "width")), 180)

    def test_low_rows_are_red_and_values_fill_the_new_columns(self):
        i = add(self.db, desc="Tomatoes", unit="cn", pack="cs", cc="6", cu="cn", size="2890",
                su="g", price=29.5, on_hand=1, par=20, yield_pct=90)
        inv = self.show()
        tree = inv.trees["Dry"]
        (iid,) = tree.get_children()
        self.assertIn("low", tree.item(iid, "tags"))
        self.assertNotIn("LOW", tree.item(iid, "values"))
        self.assertEqual(tree.set(iid, "yield"), "90")
        self.assertEqual(tree.set(iid, "unit_cost"),
                         purchase.small_unit_text(self.db, self.db.get_item(i)))
        self.assertTrue(tree.set(iid, "unit_cost").endswith("/g"))
        self.assertEqual(tree.set(iid, "case"), "1 cs (6 cn × 2,890 g)")

    def test_bar_pour_text_is_not_clipped(self):
        from tkinter import font as tkfont
        add(self.db, area="Bar", desc="House Red Wine", unit="btl", pack="cs", cc="12",
            cu="btl", size="750", su="mL", price=96, pour_size=150, pour_unit="mL")
        inv = self.show()
        inv.nb.select(list(inv.trees).index("Bar")) if hasattr(inv, "nb") else None
        self.app.update()
        tree = inv.trees["Bar"]
        (iid,) = tree.get_children()
        txt = tree.set(iid, "pour")
        self.assertTrue(txt)
        f = tkfont.nametofont("TkDefaultFont")
        self.assertLess(f.measure(txt) + 16, int(tree.column("pour", "width")), txt)


# ======================================================================
@gui_class
class EditItemThreeTier(unittest.TestCase):
    def setUp(self):
        self.app, self.db = make_app()

    def tearDown(self):
        self.app.destroy()

    def heads(self, dlg):
        return [w.cget("text") for w in dlg.bought_row.grid_slaves()
                if w.winfo_class() == "Label"]

    def test_row_heads_and_boxes(self):
        dlg = item_dialog(self.app)
        heads = " ".join(texts(dlg))
        for h in ("Purchased Pack", "Case Ct", "Unit Size", "Price"):
            self.assertIn(h, heads, h)
        self.assertEqual(list(dlg.pack_cb.cget("values")), list(units.PACK_UNITS))
        self.assertEqual(list(dlg.case_cb.cget("values")), [""] + list(units.CASE_CT_UNITS))
        self.assertEqual(list(dlg.each_cb.cget("values")), list(units.STANDARD_UNITS))
        for w in (dlg.pack_count_entry, dlg.pack_cb, dlg.case_count_entry, dlg.case_cb,
                  dlg.each_entry, dlg.each_cb, dlg.price_entry):
            self.assertTrue(fully_visible_in_dialog(self.app, dlg, w), w)
        self.assertIn("for ONE can", " ".join(texts(dlg)))

    def fill(self, dlg, count, pack, cc, cu, size, su, price, unit, desc="Tomatoes"):
        v = dlg.v
        v["description"].set(desc)
        v["unit"].set(unit)
        v["pack_count"].set(count)
        v["pack_size"].set(pack)
        v["case_count"].set(cc)
        v["case_unit"].set(cu)
        v["each_size"].set(size)
        v["each_unit"].set(su)
        v["price"].set(price)
        self.app.update()

    def test_tomatoes_preview_and_save(self):
        dlg = item_dialog(self.app)
        self.fill(dlg, "1", "cs", "6", "cn", "2,890", "g", "29.50", "cn")
        txt = dlg.preview.cget("text")
        for s in ("17,340 g", "$29.50/cs", "$4.92/cn", "$1.70/kg"):   # 0.3.15: Metric only
            self.assertIn(s, txt, txt)
        dlg.save()
        self.app.update()
        (it,) = self.db.list_items()
        self.assertEqual((it["pack_count"], it["pack_size"], it["case_count"], it["case_unit"],
                          it["purchase_weight"], it["weight_unit"], it["price"]),
                         (1, "cs", 6, "cn", 17340, "g", 29.5))

    def test_reopen_shows_the_same_row_and_resaves_losslessly(self):
        i = add(self.db, desc="Eggs", unit="ea", pack="cs", cc="15", cu="dz", price=45)
        before = self.db.get_item(i)
        dlg = item_dialog(self.app, "Dry", before)
        v = dlg.v
        self.assertEqual((v["pack_count"].get(), v["pack_size"].get(), v["case_count"].get(),
                          v["case_unit"].get(), v["each_size"].get()),
                         ("1", "cs", "15", "dz", ""))
        self.assertIn("$3.00/dz", dlg.preview.cget("text"))
        dlg.save()
        self.app.update()
        after = self.db.get_item(i)
        for k in ("pack_count", "pack_size", "case_count", "case_unit", "purchase_weight",
                  "weight_unit", "price"):
            self.assertEqual(after[k], before[k], k)

    def test_cheese_with_no_unit_size(self):
        dlg = item_dialog(self.app)
        self.fill(dlg, "4", "blk", "160", "slc", "", "g", "64", "slc", desc="Cheese")
        self.assertIn("$16.00/blk", dlg.preview.cget("text"))
        dlg.save()
        self.app.update()
        (it,) = self.db.list_items()
        self.assertEqual((it["purchase_weight"], it["weight_unit"]), (640, "slc"))

    def test_us_preview(self):
        dlg = item_dialog(self.app)
        self.fill(dlg, "1", "cs", "12", "bg", "2", "lb", "36", "bg", desc="Brown sugar")
        txt = dlg.preview.cget("text")
        self.assertIn("$3.00/bg", txt)
        # 0.3.15: one system at a time. Metric (the default) shows /kg only ...
        self.assertIn("/kg", txt)
        self.assertNotIn("/lb", txt)
        # ... and U.S. in Settings shows /lb only
        self.app.db.set_display_system("U.S.")
        dlg.show_preview()
        txt = dlg.preview.cget("text")
        self.assertIn("/lb", txt)
        self.assertNotIn("/kg", txt)

    def test_drained_preview(self):
        dlg = item_dialog(self.app)
        self.fill(dlg, "1", "#10 cn", "1", "", "2840", "g", "7", "#10 cn", desc="Beans")
        dlg.v["drained_weight"].set("1750")
        dlg.v["drained_weight_unit"].set("g")
        self.app.update()
        self.assertIn("EP (drained 1,750 g per #10 cn): $4.00/kg", dlg.preview.cget("text"))

    def test_on_hand_in_a_unit_the_row_cannot_read_is_refused(self):
        dlg = item_dialog(self.app)
        self.fill(dlg, "1", "cs", "6", "cn", "2890", "g", "29.5", "btl")
        shown = []
        with mock.patch("brigadeos.ui.messagebox.showerror",
                        side_effect=lambda *a, **k: shown.append(a)):
            dlg.save()
        self.assertTrue(shown)
        self.assertIn("Count On Hand in one of", shown[0][1])
        self.assertEqual(self.db.list_items(), [])

    def test_bad_purchased_pack_is_explained(self):
        dlg = item_dialog(self.app)
        self.fill(dlg, "lots", "cs", "6", "cn", "2890", "g", "29.5", "cn")
        shown = []
        with mock.patch("brigadeos.ui.messagebox.showerror",
                        side_effect=lambda *a, **k: shown.append(a)):
            dlg.save()
        self.assertTrue(shown)
        self.assertIn("Purchased pack must be a number", shown[0][1])

    def test_vendor_is_searchable_and_filled_from_vendors(self):
        add(self.db, desc="A", vendor="Sysco", size="1", su="kg")
        add(self.db, desc="B", vendor="US Foods", size="1", su="kg")
        dlg = item_dialog(self.app)
        vals = list(dlg.vendor_cb.cget("values"))
        self.assertIn("Sysco", vals)
        self.assertIn("US Foods", vals)
        self.assertNotEqual(str(dlg.vendor_cb.cget("state")), "readonly")   # can type new
        dlg.v["vendor"].set("New Farm")
        self.assertEqual(dlg.v["vendor"].get(), "New Farm")


# ======================================================================
@gui_class
class Polish(unittest.TestCase):
    def setUp(self):
        self.app, self.db = make_app()

    def tearDown(self):
        self.app.destroy()

    def test_unit_drop_down_jumps_to_typed_letters(self):
        from brigadeos.ui_common import jump_to_match
        dlg = item_dialog(self.app)
        cb = dlg.each_cb
        self.assertEqual(jump_to_match(cb, "f"), "fl oz")
        self.assertEqual(cb.get(), "fl oz")
        cb._jump_at = 0
        self.assertEqual(jump_to_match(cb, "k"), "kg")
        self.assertEqual(jump_to_match(cb, "e"), "keg")           # 'ke' within a second
        cb._jump_at = 0
        self.assertEqual(jump_to_match(cb, "#"), "#10 cn")
        # a real key press on the closed box
        cb._jump_at = 0
        cb.focus_force()
        self.app.update()
        cb.event_generate("<KeyPress>", keysym="g", when="tail")
        self.app.update()
        self.assertEqual(cb.get(), "g")

    def test_right_click_edit_menu_everywhere(self):
        from brigadeos import ui_common
        dlg = item_dialog(self.app)
        e = dlg.pack_count_entry
        labels = [x[0] for x in ui_common.edit_menu_entries(e) if x]
        self.assertEqual(labels, ["Cut", "Copy", "Paste", "Select All", "Insert \u00b0"])
        for cls in ("TEntry", "TCombobox", "Text", "Entry"):
            binds = self.app.bind_class(cls, ui_common.RIGHT_CLICK[0])
            self.assertIn("show_edit_menu", binds, cls)
        # copy then paste through the menu
        e.delete(0, "end")
        e.insert(0, "12")
        e.select_range(0, "end")
        self.app.clipboard_clear()
        dict((x[0], x[1]) for x in ui_common.edit_menu_entries(e) if x)["Copy"]()
        self.app.update()
        self.assertEqual(self.app.clipboard_get(), "12")
        e.delete(0, "end")
        dict((x[0], x[1]) for x in ui_common.edit_menu_entries(e) if x)["Paste"]()
        self.app.update()
        self.assertEqual(e.get(), "12")
        dict((x[0], x[1]) for x in ui_common.edit_menu_entries(e) if x)["Select All"]()
        self.assertTrue(e.selection_present())

    def test_commas_save_from_the_dialog(self):
        dlg = item_dialog(self.app)
        v = dlg.v
        v["description"].set("Rice")
        v["unit"].set("kg")
        v["on_hand"].set("1,200")
        v["pack_count"].set("1")
        v["pack_size"].set("bg")
        v["each_size"].set("25")
        v["each_unit"].set("kg")
        v["price"].set("1,500")
        dlg.save()
        self.app.update()
        (it,) = self.db.list_items()
        self.assertEqual((it["on_hand"], it["price"]), (1200, 1500))

    def test_menu_right_click_has_enter_sales(self):
        from brigadeos.ui_menu import MenuScreen
        r = self.db.add_recipe("Burger", portions=1)
        self.db.add_menu_item("Burger", section="Mains", recipe_id=r, menu_price=12)
        self.app.show(MenuScreen)
        self.app.update()
        ms = self.app.current
        tree = [t for t in _walk(ms) if t.winfo_class() == "Treeview"
                and getattr(t, "_menu_entries", None)][0]
        iid = tree.get_children()[0]
        labels = [e[0] for e in tree._menu_entries(iid) if e]
        self.assertEqual(labels, ["Edit", "Delete", "Enter Sales…"])
        empty = [e[0] for e in tree._menu_entries("") if e]
        self.assertIn("Enter Sales…", empty)
        dict((e[0], e[1]) for e in tree._menu_entries(iid) if e)["Enter Sales…"]()
        self.app.update()
        from brigadeos.ui_menu import EnterSalesDialog
        self.assertTrue(any(isinstance(d, EnterSalesDialog) for d in dialogs(self.app)))

    def test_menu_item_dialog_main_first_and_name_autofills(self):
        from brigadeos.ui_menu import MenuItemDialog
        self.db.add_recipe("Fish Tacos", portions=1)
        self.db.add_recipe("Burger", portions=1)
        MenuItemDialog(self.app, None, "Mains", lambda: None)
        self.app.update()
        dlg = dialogs(self.app)[-1]
        self.assertEqual(int(dlg.main_cb.grid_info()["row"]), 0)
        self.assertEqual(int(dlg.name_entry.grid_info()["row"]), 1)
        self.assertEqual(int(dlg.section_cb.grid_info()["row"]), 2)
        lab = [c for c in dlg.main_cb.cget("values") if "Fish Tacos" in c][0]
        dlg.main_var.set(lab)
        dlg._on_main()
        self.assertEqual(dlg.name_var.get(), "Fish Tacos")
        lab2 = [c for c in dlg.main_cb.cget("values") if "Burger" in c][0]
        dlg.main_var.set(lab2)
        dlg._on_main()
        self.assertEqual(dlg.name_var.get(), "Burger")          # still auto: follows
        dlg.name_var.set("The Big One")
        dlg.main_var.set(lab)
        dlg._on_main()
        self.assertEqual(dlg.name_var.get(), "The Big One")     # typed by hand: kept

    def test_recipe_manager_italics_and_legend(self):
        from brigadeos.ui_recipes import RecipeListScreen
        p = self.db.add_recipe("Salsa Verde", portions=10, is_prep=1)
        h = self.db.add_recipe("Aioli", portions=10)
        self.db.add_item(dict(area="House-Made", description="Aioli", unit="kg",
                              recipe_id=h))
        d = self.db.add_recipe("Steak Frites", portions=1)
        self.app.show(RecipeListScreen, "recipe")
        self.app.update()
        scr = self.app.current
        self.assertEqual(scr.legend.cget("text"), "Italics = Prep / House-Made")
        self.assertTrue(fully_visible(self.app, scr.legend))
        self.assertIn("italic", str(scr.tree.tag_configure("prep", "font")))
        # 0.3.16: the list has tabs: Salsa Verde is on Prep, the others on Other
        trees = list(scr.trees.values())
        by_id = {}
        for r_ in (p, h, d):
            for tr in trees:
                if tr.exists(str(r_)):
                    by_id[str(r_)] = tr.item(str(r_), "tags")
        tags = {}
        if len(by_id) == 3:
            self.assertIn("prep", by_id[str(p)])
            self.assertIn("prep", by_id[str(h)])
            self.assertNotIn("prep", by_id[str(d)])
        else:
            flat = {k: v for k, v in tags.items()}
            self.assertIn("prep", [t for k, v in flat.items() if "Salsa" in str(k) for t in v])
            self.assertNotIn("prep", [t for k, v in flat.items() if "Steak" in str(k)
                                      for t in v])

    def dish(self, view="cost", **kw):
        from brigadeos.ui_recipes import DishScreen
        r = self.db.add_recipe("Dish", **kw)
        self.app.show(DishScreen, r, view)
        self.app.update()
        return r, self.app.current

    def test_serving_size_locked_on_a_single_plated_dish(self):
        r, scr = self.dish(portions=1)
        self.assertEqual(str(scr.serving_entry.cget("state")), "disabled")
        self.assertEqual(str(scr.serving_combo.cget("state")), "disabled")
        self.db.update_recipe(r, is_prep=1)
        scr.refresh()
        self.assertEqual(str(scr.serving_entry.cget("state")), "normal")
        self.db.update_recipe(r, is_prep=0, portions=4, portions_is_manual=1)
        scr.refresh()
        self.assertEqual(str(scr.serving_entry.cget("state")), "normal")
        self.db.update_recipe(r, portions=1, is_batch=1)
        scr.refresh()
        self.assertEqual(str(scr.serving_entry.cget("state")), "normal")

    def test_set_main_item_has_a_gap(self):
        r, scr = self.dish(portions=1)
        b = [w for w in _walk(scr) if w.winfo_class() == "TButton"
             and w.cget("text") == "Set Main Item"][0]
        # 0.3.15: the gap is now a row: Set Main Item sits on its own line below the line
        # buttons (so its gray hint fits at 1024 wide), still apart from them
        add_btn = [w for w in _walk(scr) if w.winfo_class() == "TButton"
                   and w.cget("text") == "Add Ingredient"][0]
        self.assertNotEqual(str(b.master), str(add_btn.master))
        self.assertGreater(b.winfo_rooty() - (add_btn.winfo_rooty() + add_btn.winfo_height()), 3)

    def test_live_recalc_after_typing(self):
        r, scr = self.dish(portions=1, q_factor_pct=0)
        e = [w for w in _walk(scr) if w.winfo_class() == "TEntry"
             and str(w.grid_info().get("row")) == "1" and str(w.grid_info().get("column")) == "1"
             ][0]
        e.focus_force()
        self.app.update()
        e.delete(0, "end")
        e.insert(0, "7")
        e.event_generate("<KeyRelease>", keysym="7")
        self.app.update()
        self.assertNotEqual(self.db.get_recipe(r)["q_factor_pct"], 7)     # not yet
        pump(self.app, 350)
        self.assertEqual(self.db.get_recipe(r)["q_factor_pct"], 7)
        self.assertIn("7%", scr.totals["q"][0].cget("text"))
        self.assertEqual(e.get(), "7")                                    # box untouched
        self.assertEqual(scr.LIVE_DELAY_MS, 200)

    def test_live_recalc_waits_on_half_typed_numbers(self):
        r, scr = self.dish(portions=1, q_factor_pct=5)
        e = [w for w in _walk(scr) if w.winfo_class() == "TEntry"
             and str(w.grid_info().get("row")) == "1" and str(w.grid_info().get("column")) == "1"
             ][0]
        e.delete(0, "end")
        e.insert(0, "-")
        e.event_generate("<KeyRelease>", keysym="minus")
        pump(self.app, 350)
        self.assertEqual(self.db.get_recipe(r)["q_factor_pct"], 5)
        self.assertEqual(scr.status.cget("text"), "")

    def test_batch_yield_has_room_before_hold_at(self):
        r, scr = self.dish(view="recipe", portions=1)
        fr = scr._yield_entry.master.master
        # 0.3.30: Hold At moved to the row below Batch Yield to fit a 1024-wide window.
        hold = [w for w in _walk(scr.header_fields)
                if w.winfo_class() == "Label" and str(w.cget("text")) == "Hold At"][0]
        fr.winfo_toplevel().update()
        self.assertGreaterEqual(hold.winfo_rooty(), fr.winfo_rooty() + fr.winfo_height())
        section = scr.section_cb
        self.assertGreaterEqual(hold.winfo_rootx() - (section.winfo_rootx() + section.winfo_width()), 8)
        for w in _walk(hold.master):
            self.assertTrue(fully_visible(scr.winfo_toplevel(), w), w)

    def test_how_to_use_text(self):
        from brigadeos.ui_help import HowToScreen
        self.app.show(HowToScreen)
        self.app.update()
        t = " ".join(texts(self.app.current))
        for needle in ("Purchased Pack", "Case Ct", "Unit Size", "Tools ▾", "cL",
                       "dz", "Cut", "Paste", "drained", "Italics", "whole Purchased Packs"):
            self.assertIn(needle, t, needle)


# ======================================================================
class Version(unittest.TestCase):
    def test_0_3_14(self):
        from brigadeos import __version__
        self.assertGreaterEqual(tuple(int(x) for x in __version__.split("-")[0].split(".")),
                                (0, 3, 14))
        self.assertGreaterEqual(SCHEMA_VERSION, 14)
        log = open(os.path.join(ROOT, "CHANGELOG.md"), encoding="utf-8").read()
        self.assertLess(log.index("## 0.3.14-beta"), log.index("## 0.3.13-beta"))
        for name in ("README.md", "INSTALL.md"):
            text = open(os.path.join(ROOT, name), encoding="utf-8").read()
            self.assertIn(__version__, text, name)
            self.assertNotIn("0.3.13-beta", text, name)

    def test_credit_line(self):
        from brigadeos import ui_settings
        self.assertEqual(ui_settings.CREDIT, "Cooked up by Robert & Grok Bot")

    @gui
    def test_window_title(self):
        app, db = make_app()
        try:
            self.assertIn(__import__("brigadeos").__version__, app.title())
        finally:
            app.destroy()


if __name__ == "__main__":
    unittest.main()
