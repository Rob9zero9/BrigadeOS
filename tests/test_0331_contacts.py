# BrigadeOS - GPL-3.0-or-later. See LICENSE.
"""0.3.31: Contacts (Inventory > Tools > Contacts...).

One list for vendors, supervisors, staff, service companies and others. Grouped by type,
A to Z (vendors by company). Pinned contacts sit in a Pinned group at the top and show
only there. Contacts live in the local data file, so backups have them. Deleting a
contact never changes item or Purchase Log vendor names.
"""
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

from brigadeos import backup, contacts  # noqa: E402
from brigadeos.db import Database  # noqa: E402

AT = "@"   # joined at run time, so no email address is written in the file
from test_031 import HAVE_DISPLAY, make_app  # noqa: E402


def sample(db):
    ids = {}
    rows = [
        ("meat", dict(name="Sample Rep C", type="Vendor", company="Sample Meat Co.",
                      job_title="Sales Manager", phone="555-0104")),
        ("gm", dict(name="Sample GM", type="Supervisor", company="Sample Neighborhood Grill",
                    job_title="General Manager", phone="555-0101", pinned=True)),
        ("produce", dict(name="Sample Rep A", type="Vendor",
                         company="Sample Produce Co.", job_title="Sales Manager",
                         phone="555-0102",
                         email="produce" + AT + "example.com", pinned=True,
                         account_number="004217", order_days=["Fri", "Mon", "Wed"],
                         delivery_days=["Tue", "Thu", "Sat"], order_cutoff="2:00 PM",
                         minimum_order="75", notes="Ask for Sample Rep A on Mondays.")),
        ("cook", dict(name="Sample Cook A", type="Staff", company="Sample Neighborhood Grill",
                      job_title="Grill cook", phone="555-0107")),
        ("hood", dict(name="Sample Hood Cleaning", type="Service",
                      company="Sample Cleaning Co.", job_title="Hood cleaning",
                      phone="555-0109")),
        ("dairy", dict(name="Sample Rep B", type="Vendor", company="Sample Dairy Co.",
                       job_title="Driver", phone="555-0103")),
        ("landlord", dict(name="Sample Landlord", type="Other",
                          company="Sample Building Co.", job_title="Office manager",
                          phone="555-0110")),
        ("sous", dict(name="Sample Sous Chef", type="Supervisor",
                      company="Sample Neighborhood Grill", job_title="Kitchen supervisor",
                      phone="555-0106")),
        ("supply", dict(name="Sample Rep D", type="Vendor",
                        company="Sample Supply Co.", job_title="Sales rep",
                        phone="555-0105")),
        ("prep", dict(name="Sample Prep Cook", type="Staff", job_title="Prep cook",
                      email="prep" + AT + "example.com")),
    ]
    for key, row in rows:
        ids[key] = db.save_contact(row)
    return ids


class ContactData(unittest.TestCase):
    def setUp(self):
        self.db = Database(":memory:")
        self.db.set_currency("$")

    def test_save_and_read_back(self):
        ids = sample(self.db)
        c = self.db.get_contact(ids["produce"])
        self.assertEqual(c["account_number"], "004217")          # leading zeros kept
        self.assertEqual(contacts.days_text(c["order_days"]), "Mon, Wed, Fri")
        self.assertEqual(c["minimum_order"], 75.0)
        self.assertEqual(c["pinned"], 1)
        self.assertEqual(len(self.db.list_contacts()), 10)

    def test_groups_pinned_first_and_only_there(self):
        sample(self.db)
        gs = contacts.groups(self.db.list_contacts())
        self.assertEqual([g for g, _ in gs],
                         ["Pinned", "Vendors", "Supervisors", "Staff", "Service", "Other"])
        self.assertEqual([c["name"] for c in gs[0][1]], ["Sample GM", "Sample Rep A"])
        vendors = gs[1][1]
        self.assertEqual([c["company"] for c in vendors],
                         ["Sample Dairy Co.", "Sample Meat Co.", "Sample Supply Co."])
        names = [c["name"] for _g, cs in gs for c in cs]
        self.assertEqual(len(names), len(set(names)))             # each contact once
        self.assertEqual([c["name"] for c in gs[3][1]],
                         ["Sample Cook A", "Sample Prep Cook"])

    def test_unpin_puts_it_back_in_its_type(self):
        ids = sample(self.db)
        self.db.set_contact_pinned(ids["produce"], False)
        gs = dict(contacts.groups(self.db.list_contacts()))
        self.assertEqual([c["name"] for c in gs["Pinned"]], ["Sample GM"])
        self.assertEqual(gs["Vendors"][0]["company"], "Sample Dairy Co.")
        self.assertIn("Sample Produce Co.", [c["company"] for c in gs["Vendors"]])

    def test_search(self):
        sample(self.db)
        gs = contacts.groups(self.db.list_contacts(), "dairy")
        self.assertEqual([(g, [c["name"] for c in cs]) for g, cs in gs],
                         [("Vendors", ["Sample Rep B"])])
        gs = contacts.groups(self.db.list_contacts(), "prep cook")   # job title
        self.assertEqual([c["name"] for _g, cs in gs for c in cs], ["Sample Prep Cook"])
        gs = contacts.groups(self.db.list_contacts(), "driver")
        self.assertEqual([c["name"] for _g, cs in gs for c in cs], ["Sample Rep B"])
        gs = contacts.groups(self.db.list_contacts(), "mondays")   # notes are searched
        self.assertEqual([c["name"] for c in gs[0][1]], ["Sample Rep A"])
        self.assertEqual(contacts.groups(self.db.list_contacts(), "zzz"), [])

    def test_checks(self):
        db = self.db
        with self.assertRaisesRegex(ValueError, "Please type the contact name."):
            db.save_contact(dict(name="  ", type="Staff"))
        with self.assertRaisesRegex(ValueError, "Pick a type"):
            db.save_contact(dict(name="Sample X", type="Friend"))
        with self.assertRaisesRegex(ValueError, "email"):
            db.save_contact(dict(name="Sample X", type="Staff", email="not-an-email"))
        for bad in ("abc", "-5", "inf"):
            with self.assertRaises(ValueError):
                db.save_contact(dict(name="Sample X", type="Vendor", minimum_order=bad))
        cid = db.save_contact(dict(name="Sample X", type="Staff", phone="",
                                   minimum_order=""))
        self.assertIsNone(db.get_contact(cid)["minimum_order"])
        self.assertEqual(db.get_contact(cid)["phone"], "")

    def test_duplicate_names_are_found_not_blocked(self):
        ids = sample(self.db)
        same = self.db.contacts_named_like("  sample   rep a ")
        self.assertEqual([c["id"] for c in same], [ids["produce"]])
        self.assertEqual(self.db.contacts_named_like("Sample Rep A",
                                                     skip_id=ids["produce"]), [])
        self.db.save_contact(dict(name="Sample Rep A", type="Vendor",
                                  company="Sample Other Co."))
        self.assertEqual(len(self.db.contacts_named_like("Sample Rep A")), 2)

    def test_delete_leaves_vendor_names_alone(self):
        db = self.db
        ids = sample(db)
        db.add_item(dict(area="Cold", description="Sample lettuce", unit="cs", price=20,
                         vendor="sample produce co."))
        db.add_item(dict(area="Cold", description="Sample tomatoes", unit="cs", price=18,
                         vendor="Sample Rep A"))
        db.add_pl_purchase("2026-04-02", "Sample Produce Co.", "food_direct", 50)
        items, buys, others = db.vendor_use_counts(db.get_contact(ids["produce"]))
        self.assertEqual((items, buys, others), (2, 1, 0))
        before_items = [dict(i) for i in db.list_items()]
        db.delete_contact(ids["produce"])
        self.assertIsNone(db.get_contact(ids["produce"]))
        self.assertEqual([dict(i) for i in db.list_items()], before_items)
        self.assertEqual(db.list_pl_purchases("2026-04-01", "2026-04-30")[0]["vendor"],
                         "Sample Produce Co.")

    def test_older_file_gets_an_empty_contacts_table(self):
        folder = tempfile.mkdtemp()
        path = os.path.join(folder, "old.db")
        db = Database(path)
        db.set_currency("$")
        db.add_item(dict(area="Dry", description="Sample flour", unit="lb", price=0.6,
                         vendor="Sample Supply Co."))
        db.conn.execute("DROP TABLE contacts")          # a file from before 0.3.31
        db.conn.commit()
        db.conn.close()
        db = Database(path)
        self.assertEqual(db.list_contacts(), [])
        self.assertEqual(db.list_items()[0]["vendor"], "Sample Supply Co.")
        db.save_contact(dict(name="Sample GM", type="Supervisor"))
        db.migrate()                                     # safe to run again
        self.assertEqual(len(db.list_contacts()), 1)

    def make_old_contacts_file(self, path):
        """A kitchen from the first Contacts build: one Company / role column."""
        from brigadeos import db as dbmod
        db = Database(path)
        db.set_currency("$")
        db.add_item(dict(area="Dry", description="Sample flour", unit="lb", price=0.6,
                         vendor="Sample Supply Co."))
        db.conn.execute("DROP TABLE contacts")
        db.conn.executescript(dbmod.SCHEMA_CONTACTS)
        for name, typ, old in (
                ("Sample Rep A", "Vendor", "Sample Produce Co."),
                ("Sample GM", "Supervisor", "General Manager"),
                ("Sample Prep Cook", "Staff", "")):
            db.conn.execute(
                "INSERT INTO contacts(name, type, company_role, phone, pinned) "
                "VALUES(?, ?, ?, '555-0101', 1)", (name, typ, old))
        db.conn.commit()
        db.conn.close()

    def test_company_role_moves_into_company(self):
        folder = tempfile.mkdtemp()
        path = os.path.join(folder, "old.db")
        self.make_old_contacts_file(path)
        conn = sqlite3.connect(path)
        old_backup = os.path.join(folder, "old-backup.db")
        dest = sqlite3.connect(old_backup)
        conn.backup(dest)
        dest.close()
        conn.close()

        db = Database(path)
        cols = [r["name"] for r in db.conn.execute("PRAGMA table_info(contacts)")]
        self.assertEqual(cols.count("company"), 1)
        self.assertEqual(cols.count("job_title"), 1)
        rows = {c["name"]: c for c in db.list_contacts()}
        self.assertEqual(rows["Sample Rep A"]["company"], "Sample Produce Co.")
        self.assertEqual(rows["Sample GM"]["company"], "General Manager")
        self.assertEqual(rows["Sample Prep Cook"]["company"], "")
        for c in rows.values():
            self.assertEqual(c["job_title"], "")
            self.assertEqual(c["phone"], "555-0101")
            self.assertEqual(c["pinned"], 1)
        self.assertEqual(db.list_items()[0]["vendor"], "Sample Supply Co.")

        gm = rows["Sample GM"]
        edited = dict(gm, company="", job_title="General Manager")
        db.save_contact(edited, gm["id"])
        db.migrate()                                  # running again changes nothing
        db.conn.close()
        db = Database(path)
        gm = db.get_contact(gm["id"])
        self.assertEqual((gm["company"], gm["job_title"]), ("", "General Manager"))

        backup.restore(db, old_backup)                # an old backup is upgraded too
        gm = db.get_contact(gm["id"])
        self.assertEqual((gm["company"], gm["job_title"]), ("General Manager", ""))
        self.assertEqual(len(db.list_contacts()), 3)
        db.conn.close()

    def test_vendors_sort_by_company_then_name(self):
        db = self.db
        for name, company in (("Sample Rep Z", "Sample Dairy Co."),
                              ("Sample Rep A", "Sample Meat Co."),
                              ("Sample Rep B", "Sample Dairy Co."),
                              ("Sample Rep C", "sample dairy co.")):
            db.save_contact(dict(name=name, type="Vendor", company=company))
        vendors = dict(contacts.groups(db.list_contacts()))["Vendors"]
        self.assertEqual([c["name"] for c in vendors],
                         ["Sample Rep B", "Sample Rep C", "Sample Rep Z", "Sample Rep A"])

    def test_vendor_can_have_only_a_company(self):
        db = self.db
        cid = db.save_contact(dict(name="", type="Vendor", company="Sample Bakery Co."))
        c = db.get_contact(cid)
        self.assertEqual(c["name"], "")
        self.assertEqual(contacts.display_name(c), "Sample Bakery Co.")
        self.assertEqual([x["id"] for x in db.contacts_named_like("Sample Bakery Co.")], [cid])
        with self.assertRaisesRegex(ValueError, "Please type the contact name."):
            db.save_contact(dict(name="", type="Vendor", company="", job_title="Driver"))
        with self.assertRaisesRegex(ValueError, "Please type the contact name."):
            db.save_contact(dict(name="", type="Staff", company="Sample Neighborhood Grill"))

    def test_backup_and_restore_keep_contacts(self):
        folder = tempfile.mkdtemp()
        path = os.path.join(folder, "kitchen.db")
        db = Database(path)
        db.set_currency("$")
        sample(db)
        saved = backup.back_up_now(db, folder)
        saved = saved if isinstance(saved, str) else saved[0]
        db.delete_contact(db.list_contacts()[0]["id"])
        self.assertEqual(len(db.list_contacts()), 9)
        backup.restore(db, saved)
        self.assertEqual(len(db.list_contacts()), 10)

    def test_phone_list_pdf_leaves_out_accounts_and_notes(self):
        from brigadeos import pdf
        sample(self.db)
        path = os.path.join(tempfile.mkdtemp(), "Phone List.pdf")
        pdf.phone_list_pdf(self.db, path)
        try:
            text = subprocess.run(["pdftotext", "-layout", path, "-"], capture_output=True,
                                  text=True, check=True).stdout
        except FileNotFoundError:
            self.skipTest("pdftotext not available")
        for s in ("Phone List", "Pinned", "Vendors", "Sample Dairy Co.", "Cutoff 2:00 PM",
                  "555-0102", "Job title", "Sales Manager", "Grill cook"):
            self.assertIn(s, text)
        self.assertNotIn("004217", text)
        self.assertNotIn("Mondays", text)
        self.assertLess(text.index("Pinned"), text.index("Vendors"))
        self.assertLess(text.index("Sample Dairy Co."), text.index("Sample Meat Co."))
        self.assertNotIn("Company / role", text)


@unittest.skipUnless(HAVE_DISPLAY, "no display")
class ContactScreens(unittest.TestCase):
    def setUp(self):
        from brigadeos import ui_common
        ui_common.HEADLESS_DIALOGS = True
        self.app, self.db = make_app("1100x720+0+0")
        self.ids = sample(self.db)

    def tearDown(self):
        try:
            self.app.destroy()
        except Exception:
            pass

    def open_contacts(self):
        from brigadeos.ui import InventoryScreen
        from brigadeos.ui_contacts import ContactsScreen
        self.app.show(InventoryScreen)
        self.app.update()
        m = self.app.current.tools_menu
        labels = [m.entrycget(i, "label") for i in range(m.index("end") + 1)]
        self.assertIn("Contacts...", labels)
        m.invoke(labels.index("Contacts..."))
        self.app.update()
        self.assertIsInstance(self.app.current, ContactsScreen)
        return self.app.current

    def rows(self, scr):
        return [scr.tree.item(i, "values") for i in scr.tree.get_children()]

    def test_tools_menu_opens_contacts_and_back_returns(self):
        from brigadeos.ui import InventoryScreen
        scr = self.open_contacts()
        self.assertEqual(self.rows(scr)[0][1], "Pinned")
        scr.back()
        self.app.update()
        self.assertIsInstance(self.app.current, InventoryScreen)

    def test_every_group_uses_the_same_columns(self):
        bakery = self.db.save_contact(dict(name="", type="Vendor",
                                           company="Sample Bakery Co."))
        scr = self.open_contacts()
        headers = [scr.tree.heading(k, "text") for k in scr.tree["columns"]]
        self.assertEqual(list(scr.tree["columns"]),
                         ["pin", "name", "company", "job_title", "phone"])
        self.assertEqual(headers, ["Pin", "Name", "Company", "Job Title", "Phone"])
        for iid in scr.tree.get_children():
            if iid.startswith("c"):
                c = self.db.get_contact(int(iid[1:]))
                self.assertEqual(tuple(scr.tree.item(iid, "values"))[1:],
                                 (contacts.display_name(c), c["company"], c["job_title"],
                                  c["phone"] or contacts.DASH))
        dairy = scr.tree.item(f"c{self.ids['dairy']}", "values")
        self.assertEqual(tuple(dairy)[1:4], ("Sample Rep B", "Sample Dairy Co.", "Driver"))
        pinned = scr.tree.item(f"c{self.ids['produce']}", "values")
        self.assertEqual(tuple(pinned), (contacts.PIN_MARK, "Sample Rep A",
                                         "Sample Produce Co.", "Sales Manager", "555-0102"))
        self.assertEqual(scr.tree.item(f"c{bakery}", "values")[1], "Sample Bakery Co.")
        scr.toggle_pin(bakery)
        self.assertEqual(scr.tree.item(f"c{bakery}", "values")[1], "Sample Bakery Co.")
        self.assertEqual(scr.tree.item(f"c{bakery}", "values")[0], contacts.PIN_MARK)

    def test_edit_dialog_has_company_and_job_title_on_one_row(self):
        scr = self.open_contacts()
        scr.tree.selection_set(f"c{self.ids['produce']}")
        dlg = scr.edit()
        self.app.update()
        positions = {}
        for w in dlg.winfo_children():
            if w.winfo_class() == "TEntry":
                for key in ("company", "job_title"):
                    if str(w.cget("textvariable")) == str(dlg.vars[key]):
                        positions[key] = w.grid_info()
        self.assertEqual(int(positions["company"]["row"]), int(positions["job_title"]["row"]))
        self.assertNotEqual(positions["company"]["column"], positions["job_title"]["column"])
        dlg.vars["company"].set("Sample Farm Co.")
        dlg.vars["job_title"].set("Owner")
        self.assertTrue(dlg.save())
        c = self.db.get_contact(self.ids["produce"])
        self.assertEqual((c["company"], c["job_title"]), ("Sample Farm Co.", "Owner"))

    def test_details_show_vendor_fields_and_pin_button(self):
        scr = self.open_contacts()
        scr.tree.selection_set(f"c{self.ids['produce']}")
        scr.on_select()
        self.app.update()
        text = " ".join(str(w.cget("text")) for w in walk(scr.detail)
                        if "text" in w.keys())
        for s in ("Sample Rep A", "Company", "Sample Produce Co.", "Job title", "Sales Manager",
                  "Ordering details", "004217", "Mon, Wed, Fri", "$75.00"):
            self.assertIn(s, text)
        scr.tree.selection_set(f"c{self.ids['gm']}")
        scr.on_select()
        self.app.update()
        text = " ".join(str(w.cget("text")) for w in walk(scr.detail)
                        if "text" in w.keys())
        self.assertNotIn("Ordering details", text)

    def test_click_pin_column_pins_and_unpins(self):
        scr = self.open_contacts()
        scr.toggle_pin(self.ids["dairy"])
        self.app.update()
        self.assertEqual(self.db.get_contact(self.ids["dairy"])["pinned"], 1)
        self.assertEqual(scr.selected_id(), self.ids["dairy"])
        rows = self.rows(scr)
        at = [r[1] for r in rows].index("Vendors")
        self.assertNotIn("Sample Dairy Co.", [r[1] for r in rows[at:]])
        scr.toggle_pin(self.ids["dairy"])
        self.assertEqual(self.db.get_contact(self.ids["dairy"])["pinned"], 0)

    def test_details_button_says_unpin_for_a_pinned_contact(self):
        import tkinter.ttk as ttk
        scr = self.open_contacts()
        cid = self.ids["produce"]
        scr.tree.selection_set(f"c{cid}")
        scr.on_select()
        self.app.update()

        def pin_button():
            found = [w for w in walk(scr.detail) if isinstance(w, ttk.Button)
                     and w.cget("text") in ("Unpin", "Pin to Top", "Pinned")]
            self.assertEqual(len(found), 1)
            return found[0]

        self.assertEqual(pin_button().cget("text"), "Unpin")
        menu = [e[0] for e in scr.menu_entries(f"c{cid}")]
        self.assertIn("Unpin", menu)
        pin_button().invoke()
        self.app.update()
        self.assertEqual(self.db.get_contact(cid)["pinned"], 0)
        self.assertEqual(pin_button().cget("text"), "Pin to Top")
        pin_button().invoke()
        self.app.update()
        self.assertEqual(self.db.get_contact(cid)["pinned"], 1)
        self.assertEqual(pin_button().cget("text"), "Unpin")

    def test_search_box_filters_and_clear_restores(self):
        scr = self.open_contacts()
        scr.query.set("hood cleaning")
        self.app.update()
        self.assertEqual([r[1] for r in self.rows(scr)], ["Service", "Sample Hood Cleaning"])
        scr.query.set("nothing here")
        self.app.update()
        self.assertEqual(str(scr.edit_btn.cget("state")), "disabled")
        scr.query.set("")
        self.app.update()
        self.assertEqual(len(self.rows(scr)), 16)

    def test_edit_dialog_hides_vendor_fields_for_other_types(self):
        scr = self.open_contacts()
        scr.tree.selection_set(f"c{self.ids['produce']}")
        dlg = scr.edit()
        self.app.update()
        self.assertEqual(dlg.title(), "Edit Contact")
        self.assertTrue(dlg.vendor_box.winfo_manager())
        self.assertEqual(dlg.vars["account_number"].get(), "004217")
        dlg.vars["type"].set("Staff")
        dlg.show_vendor_fields()
        self.app.update()
        self.assertFalse(dlg.vendor_box.winfo_manager())
        self.assertTrue(dlg.save())
        c = self.db.get_contact(self.ids["produce"])
        self.assertEqual(c["type"], "Staff")
        self.assertEqual(c["account_number"], "004217")   # hidden, not deleted

    def test_add_dialog_saves_and_blank_name_is_refused(self):
        from brigadeos import ui_common
        scr = self.open_contacts()
        dlg = scr.add()
        self.app.update()
        self.assertEqual(dlg.title(), "Add Contact")
        self.assertFalse(dlg.save())
        self.assertEqual(dlg.msg.cget("text"), "Please type the contact name.")
        dlg.vars["name"].set("Sample Baker")
        dlg.vars["type"].set("Staff")
        self.assertTrue(dlg.save())
        self.assertEqual(len(self.db.list_contacts()), 11)
        self.assertEqual(self.db.get_contact(scr.selected_id())["name"], "Sample Baker")
        dlg = scr.add()
        dlg.vars["name"].set("sample baker")
        ui_common.CONFIRM_ANSWER = False
        self.assertFalse(dlg.save())
        self.assertIn("already exists", ui_common.CONFIRM_LOG[-1][1])
        dlg.destroy()
        ui_common.CONFIRM_ANSWER = True
        self.assertEqual(len(self.db.list_contacts()), 11)

    def test_delete_asks_first_and_keeps_vendor_names(self):
        from brigadeos import ui_common
        self.db.add_item(dict(area="Cold", description="Sample lettuce", unit="cs",
                              price=20, vendor="Sample Dairy Co."))
        scr = self.open_contacts()
        scr.tree.selection_set(f"c{self.ids['dairy']}")
        scr.on_select()
        ui_common.CONFIRM_ANSWER = False
        self.assertFalse(scr.delete())
        self.assertIsNotNone(self.db.get_contact(self.ids["dairy"]))
        ui_common.CONFIRM_ANSWER = True
        self.assertTrue(scr.delete())
        title, msg = ui_common.CONFIRM_LOG[-1]
        self.assertEqual(title, "Delete Contact")
        self.assertIn("1 inventory item use Sample Dairy Co.", msg)
        self.assertIn("stay as they are", msg)
        self.assertIsNone(self.db.get_contact(self.ids["dairy"]))
        self.assertEqual(self.db.list_items()[0]["vendor"], "Sample Dairy Co.")

    def test_dialog_entries_show_the_start_on_open_and_after_leaving(self):
        long_email = "sample_long_contact_address_1" + AT + "example.com"
        c = self.db.get_contact(self.ids["produce"])
        data = dict(c, name="Sample Rep With A Very Long Name For Testing",
                    company="Sample Produce Company With A Very Long Name",
                    job_title="Sample Regional Sales Manager For The Northern Area",
                    phone="555-0102 extension 123456789",
                    email=long_email, account_number="000000000000000000000000123456",
                    order_cutoff="2:00 PM every Monday and Wednesday",
                    minimum_order=123456789012.0)
        self.db.save_contact(data, c["id"])
        scr = self.open_contacts()
        scr.tree.selection_set(f"c{c['id']}")
        dlg = scr.edit()
        self.app.update()
        self.assertEqual(len(dlg.entries), 9)         # 5 text boxes, Type, 3 vendor boxes
        for e in dlg.entries:
            self.assertEqual(e.xview()[0], 0.0, e.get())
        self.assertGreater(dlg.email_entry.winfo_width(), dlg.name_entry.winfo_width())

        long_entries = [e for e in dlg.entries if e.winfo_class() == "TEntry"]
        self.assertEqual(len(long_entries), 8)
        for e in long_entries:
            before = e.get()
            e.focus_force()
            self.app.update()
            e.icursor("end")
            e.xview_moveto(1)
            self.app.update()
            self.assertGreater(e.xview()[0], 0.0, before)
            e.event_generate("<FocusOut>")
            self.app.update()
            self.assertEqual(e.xview()[0], 0.0, before)
            self.assertEqual(e.get(), before)        # only the view changes
        dlg.destroy()

        add = scr.add()
        self.app.update()
        add.vars["email"].set("sample_longname_1" + AT + "example.com")
        add.email_entry.xview_moveto(1)
        add.email_entry.event_generate("<FocusOut>")
        self.app.update()
        self.assertEqual(add.email_entry.xview()[0], 0.0)
        add.destroy()

    def test_type_dropdown_does_not_stay_highlighted(self):
        scr = self.open_contacts()
        scr.tree.selection_set(f"c{self.ids['produce']}")
        dlg = scr.edit()
        self.app.update()
        cb = dlg.type_cb
        self.assertFalse(cb.selection_present())
        for typ in ("Staff", "Vendor"):
            dlg.vars["type"].set(typ)
            cb.selection_range(0, "end")
            self.assertTrue(cb.selection_present())
            cb.event_generate("<<ComboboxSelected>>")
            self.app.update()
            self.assertFalse(cb.selection_present())
            self.assertEqual(cb.get(), typ)
            self.assertEqual(str(cb.cget("state")), "readonly")
            self.assertEqual(bool(dlg.vendor_box.winfo_manager()), typ == "Vendor")
        dlg.destroy()

    def test_fits_1024(self):
        from test_031 import fully_visible
        self.app.geometry("1024x768+0+0")
        scr = self.open_contacts()
        self.app.update()
        for b in (scr.edit_btn, scr.delete_btn):
            self.assertTrue(fully_visible(self.app, b))
        self.assertGreater(scr.tree.winfo_width(), 300)
        body = scr.detail.master
        self.assertLessEqual(scr.detail.winfo_rootx() + scr.detail.winfo_width(),
                             body.winfo_rootx() + body.winfo_width())
        self.assertEqual(scr.detail.winfo_width(), 340)
        self.assertGreaterEqual(scr.tree.winfo_width(),
                             sum(scr.tree.column(k, "width") for k in scr.tree["columns"]))


def walk(w):
    yield w
    for c in w.winfo_children():
        yield from walk(c)
