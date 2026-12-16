# BrigadeOS - free chef recipe and costing app.
# Copyright (C) 2026 Brigade Open Source contributors.
# Licensed under the GNU General Public License v3.0 or later. See LICENSE.
"""0.3.19 Chef's Notes: Conversion Quick Reference > Chef's Notes... (top right).

One notes pad for the whole reference (not one per item), for the cook's own tips:
"our 6 in third pan holds 4 qt of chili", "order 109A from the purveyor", and so on.

* + New note puts today's date at the top, like "Dec 16, 2026: ", ready to type after.
* Search finds every spot that has the words and marks them in yellow.
* It saves itself as you type (in the app's data file, the same file Settings & Backup
  copies), so the notes are still there after a restart and come back with a restore.

The reference tables (the book numbers) stay read-only; only this pad is yours to type in.
"""
import datetime
import tkinter as tk
from tkinter import ttk

from .ui_common import BG, CHARCOAL, STEEL

SAVE_DELAY_MS = 600          # save this long after the last key, so typing is never slowed
FOUND_BG = "#FFE58A"         # every match
CURRENT_BG = "#F2B33D"       # the match the pad is showing now


def date_line(day=None):
    """'Dec 16, 2026: ': words for the month, so 12/16 vs 16/12 is never a question."""
    day = day or datetime.date.today()
    return f"{day:%b} {day.day}, {day.year}: "


class ChefNotesWindow(tk.Toplevel):
    title_text = "Chef's Notes"

    def __init__(self, app, today=None):
        super().__init__(app)
        self.app = app
        self.db = app.db
        self.today = today            # tests pass a fixed date; None = the real today
        self._save_job = None
        self.matches = []
        self.match_at = -1
        fam = app.family
        self.title(self.title_text)
        self.configure(bg=BG, padx=14, pady=12)
        self.geometry("640x520")
        self.minsize(420, 320)

        top = tk.Frame(self, bg=BG)
        top.pack(fill="x")
        tk.Label(top, text=self.title_text, font=(fam, 16, "bold"), fg=CHARCOAL,
                 bg=BG).pack(side="left")
        ttk.Button(top, text="Close", command=self.close).pack(side="right")
        ttk.Button(top, text="+ New Note", command=self.new_note).pack(side="right", padx=(0, 8))

        tk.Label(self, text="Your own kitchen notes. They save as you type and go into every "
                            "backup. The reference tables stay as printed.",
                 bg=BG, fg=STEEL, font=(fam, 10), anchor="w", justify="left",
                 wraplength=600).pack(fill="x", pady=(4, 6))

        srow = tk.Frame(self, bg=BG)
        srow.pack(fill="x", pady=(0, 6))
        tk.Label(srow, text="Search:", font=(fam, 11), fg=CHARCOAL, bg=BG).pack(side="left")
        self.search_var = tk.StringVar()
        self.search_entry = ttk.Entry(srow, textvariable=self.search_var, width=28)
        self.search_entry.pack(side="left", padx=(8, 8))
        ttk.Button(srow, text="Next", command=self.next_match).pack(side="left")
        ttk.Button(srow, text="Clear", command=self.clear_search).pack(side="left", padx=(6, 0))
        self.found_lab = tk.Label(srow, text="", font=(fam, 10), fg=STEEL, bg=BG)
        self.found_lab.pack(side="left", padx=(10, 0))
        self.search_var.trace_add("write", lambda *a: self.find())
        self.search_entry.bind("<Return>", lambda e: (self.next_match(), "break")[1])
        self.search_entry.bind("<Escape>", lambda e: self.clear_search())

        wrap = tk.Frame(self, bg=BG)
        wrap.pack(fill="both", expand=True)
        self.text = tk.Text(wrap, wrap="word", undo=True, font=(fam, 11), fg=CHARCOAL,
                            bg="#FFFFFF", relief="solid", bd=1, padx=8, pady=6,
                            highlightthickness=0)
        sb = ttk.Scrollbar(wrap, orient="vertical", command=self.text.yview)
        self.text.configure(yscrollcommand=sb.set)
        self.text.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.text.tag_configure("found", background=FOUND_BG)
        self.text.tag_configure("current", background=CURRENT_BG)
        self.text.tag_raise("current")
        self.text.insert("1.0", self.db.chef_notes())
        self.text.edit_reset()
        self.text.edit_modified(False)
        self.text.bind("<<Modified>>", self._on_modified)

        self.status = tk.Label(self, text="Saved.", font=(fam, 9), fg=STEEL, bg=BG, anchor="w")
        self.status.pack(fill="x", pady=(4, 0))
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.bind("<Escape>", lambda e: self.close() if e.widget is not self.search_entry
                  else None)
        self.transient(app)
        self.text.focus_set()

    # -- saving ---------------------------------------------------------------------------
    def notes_text(self):
        return self.text.get("1.0", "end-1c")

    def _on_modified(self, event=None):
        if not self.text.edit_modified():
            return
        self.text.edit_modified(False)
        self.status.configure(text="Saving...")
        if self._save_job is not None:
            self.after_cancel(self._save_job)
        self._save_job = self.after(SAVE_DELAY_MS, self.save)
        if self.search_var.get().strip():
            self.find(keep_place=True)

    def save(self):
        self._save_job = None
        self.db.set_chef_notes(self.notes_text())
        if self.winfo_exists():
            self.status.configure(text="Saved.")

    def close(self):
        if self._save_job is not None:
            self.after_cancel(self._save_job)
        self.save()                       # never lose the last few keys
        if getattr(self.app, "chef_notes_window", None) is self:
            self.app.chef_notes_window = None
        self.destroy()

    def discard_and_close(self):
        """0.3.20: close WITHOUT saving (used right after a backup restore, so the notes
        from before the restore never overwrite the restored ones)."""
        if self._save_job is not None:
            self.after_cancel(self._save_job)
            self._save_job = None
        if getattr(self.app, "chef_notes_window", None) is self:
            self.app.chef_notes_window = None
        self.destroy()

    # -- a new dated note -----------------------------------------------------------------
    def new_note(self):
        """Today's date at the top of the pad (newest first), the cursor right after it."""
        line = date_line(self.today)
        has_text = bool(self.notes_text().strip())
        self.text.insert("1.0", line + ("\n\n" if has_text else ""))
        self.text.mark_set("insert", f"1.{len(line)}")
        self.text.see("1.0")
        self.text.focus_set()

    # -- search ---------------------------------------------------------------------------
    def find(self, keep_place=False):
        self.text.tag_remove("found", "1.0", "end")
        self.text.tag_remove("current", "1.0", "end")
        q = self.search_var.get().strip()
        self.matches = []
        if not q:
            self.match_at = -1
            self.found_lab.configure(text="")
            return
        start = "1.0"
        count = tk.IntVar()
        while True:
            pos = self.text.search(q, start, stopindex="end", nocase=True, count=count)
            if not pos or count.get() == 0:
                break
            end = f"{pos}+{count.get()}c"
            self.text.tag_add("found", pos, end)
            self.matches.append((pos, end))
            start = end
        n = len(self.matches)
        if not n:
            self.match_at = -1
            self.found_lab.configure(text="Not found.")
            return
        self.found_lab.configure(text="1 found" if n == 1 else f"{n} found")
        self.match_at = min(self.match_at, n - 1) if keep_place and self.match_at >= 0 else 0
        self.show_match()

    def show_match(self):
        self.text.tag_remove("current", "1.0", "end")
        if 0 <= self.match_at < len(self.matches):
            pos, end = self.matches[self.match_at]
            self.text.tag_add("current", pos, end)
            self.text.see(pos)
            n = len(self.matches)
            self.found_lab.configure(text=f"{self.match_at + 1} of {n} found")

    def next_match(self):
        if not self.matches:
            self.find()
            return
        self.match_at = (self.match_at + 1) % len(self.matches)
        self.show_match()

    def clear_search(self):
        self.search_var.set("")
        self.search_entry.focus_set()


def open_chef_notes(app, today=None):
    """Open the pad, or bring it to the front if it is already open."""
    win = getattr(app, "chef_notes_window", None)
    if win is not None and win.winfo_exists():
        win.deiconify()
        win.lift()
        win.text.focus_set()
        return win
    win = ChefNotesWindow(app, today=today)
    app.chef_notes_window = win
    return win


def after_restore(app):
    """0.3.20 restore guard: if the Chef's Notes pad is open while a backup is restored,
    close it without saving and open it again with the restored notes. Does nothing when
    the pad is not open."""
    win = getattr(app, "chef_notes_window", None)
    if win is None or not win.winfo_exists():
        return None
    today = win.today
    win.discard_and_close()
    return open_chef_notes(app, today=today)
