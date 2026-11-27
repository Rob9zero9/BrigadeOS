# BrigadeOS - GPL-3.0-or-later. See LICENSE.
"""Shared colours and helpers for the screens."""
CHARCOAL = "#2B2E33"
STEEL = "#7A8794"
BG = "#F4F5F6"
DISABLED_FG = "#A3A9AF"
LOW_BG = "#F6D5D0"
LOW_FG = "#8A1C12"
ALLERGEN_FG = "#8A5A00"

HEADLESS_DIALOGS = False  # tests set this so dialogs don't wait for the window manager


def modal(win, app):
    """Make a box a dialog of the main window. The grab keeps clicks in the box, so we
    briefly release it when a drop-down list or a file box needs to open (those are
    separate windows, and a grab would block them and could crash the Scale box)."""
    win.transient(app)
    install_dialog_keys(win)
    if HEADLESS_DIALOGS:
        return
    win.wait_visibility()
    win.grab_set()

CONFIRM_ANSWER = True     # what confirm() answers while HEADLESS_DIALOGS is on (tests set it)
CONFIRM_LOG = []          # (title, message) of every confirm() asked, for tests


def confirm(parent, title, message, icon="warning"):
    """Yes/No question. Defaults to No. Tests answer it through CONFIRM_ANSWER."""
    if HEADLESS_DIALOGS:
        CONFIRM_LOG.append((title, message))
        return CONFIRM_ANSWER
    from tkinter import messagebox
    return messagebox.askyesno(title, message, icon=icon, default="no", parent=parent)


# ---- shared widgets and keyboard help ----------------------------------------------------
def money_text(v):
    """A price for a typing box: 45 -> '45.00'. A price with more than 2 decimals (like a cost
    of 0.0044 per gram) keeps them, so saving the box again never changes the number."""
    if v is None or v == "":
        return ""
    v = float(v)
    if abs(v * 100 - round(v * 100)) < 1e-6:
        return f"{v:.2f}"
    return f"{v:.4f}".rstrip("0")


def unit_combo(parent, variable, values=None, width=8, **kw):
    """A unit drop-down from the one master list. The list opens tall enough to show every
    unit, and the dialog's grab is released while it is open so Up/Down and clicks work."""
    from tkinter import ttk
    from . import units as _units
    values = list(values if values is not None else _units.MASTER_UNITS)
    cb = ttk.Combobox(parent, textvariable=variable, values=values, width=width,
                      state="readonly", height=max(len(values), 1), **kw)
    _bind_combo_grab(cb)
    return cb


def release_grab(widget):
    """Release a modal grab, remembering it so restore_grab can put it back.

    Uses the Tcl ``grab`` command directly. tkinter's grab_current() calls
    nametowidget, which raises KeyError when the grab is on a ttk combobox
    popdown (that window is not in the Tk children dict) and would show the
    generic 'BrigadeOS could not finish that' box.
    """
    try:
        raw = widget.tk.call("grab", "current", ".")
    except Exception:
        return None
    path = str(raw) if raw else ""
    if not path:
        return None
    try:
        widget.tk.call("grab", "release", path)
    except Exception:
        return None
    return widget, path


def restore_grab(held):
    if not held:
        return
    if isinstance(held, tuple):
        widget, path = held
    else:
        widget, path = held, str(held)
    try:
        if int(widget.tk.call("winfo", "exists", path)):
            widget.tk.call("grab", "set", path)
    except Exception:
        pass


def _bind_combo_grab(cb):
    """While a drop-down list is open, the dialog must not hold a grab."""
    if getattr(cb, "_grab_bound", False):
        return
    cb._grab_bound = True
    def prepare(_e=None):
        # Remember only the first (dialog) grab. A later Map of the popdown
        # list must not replace it with the list's own grab.
        if getattr(cb, "_held_grab", None):
            return
        cb._held_grab = release_grab(cb)
    def restore(_e=None):
        restore_grab(getattr(cb, "_held_grab", None))
        cb._held_grab = None
    for seq in ("<ButtonPress-1>", "<Alt-Down>", "<F4>", "<space>"):
        cb.bind(seq, prepare, add="+")
    def after_post(_e=None):
        pop, _lb = _combo_popdown(cb)
        if pop:
            cb.tk.call("bind", pop, "<Unmap>", cb.register(restore))
            cb.tk.call("bind", pop, "<Map>", cb.register(prepare))
    cb.bind("<ButtonPress-1>", after_post, add="+")
    cb.bind("<Alt-Down>", after_post, add="+")
    cb.bind("<F4>", after_post, add="+")


def focus_list(tree):
    """Put the cursor in a list and select the first row, so Up and Down work straight away."""
    kids = tree.get_children()
    if kids and not tree.selection():
        tree.selection_set(kids[0])
        tree.focus(kids[0])
    tree.focus_set()


def step_tree(tree, delta):
    """Move the selection one row up (-1) or down (+1) in a list."""
    kids = tree.get_children()
    if not kids:
        return "break"
    sel = tree.selection()
    i = kids.index(sel[0]) + delta if sel and sel[0] in kids else (0 if delta > 0 else len(kids) - 1)
    i = max(0, min(len(kids) - 1, i))
    tree.selection_set(kids[i])
    tree.focus(kids[i])
    tree.see(kids[i])
    return "break"


def _combo_popdown(cb):
    try:
        pop = str(cb.tk.call("ttk::combobox::PopdownWindow", str(cb)))
    except Exception:
        return None, None
    return pop, pop + ".f.l"


def _combo_step(event, delta):
    """Up / Down on a closed drop-down changes the value one step. On an open list they move
    the highlight. Enter picks the highlighted one, Esc closes it."""
    cb = event.widget
    if str(cb.cget("state")) == "disabled":
        return "break"
    values = list(cb.cget("values") or ())
    if not values:
        return "break"
    pop, lb = _combo_popdown(cb)
    if pop and cb.tk.call("winfo", "ismapped", pop):
        cur = cb.tk.call(lb, "curselection")
        i = int(cur[0]) if cur else (values.index(cb.get()) if cb.get() in values else -1)
        i = max(0, min(len(values) - 1, i + delta))
        cb.tk.call(lb, "selection", "clear", 0, "end")
        cb.tk.call(lb, "selection", "set", i)
        cb.tk.call(lb, "activate", i)
        cb.tk.call(lb, "see", i)
        return "break"
    cur = values.index(cb.get()) if cb.get() in values else (-1 if delta > 0 else len(values))
    i = max(0, min(len(values) - 1, cur + delta))
    if values[i] != cb.get() or cb.get() == "":
        cb.set(values[i])
        cb.event_generate("<<ComboboxSelected>>")
    return "break"


def _combo_enter(event):
    cb = event.widget
    pop, lb = _combo_popdown(cb)
    if pop and cb.tk.call("winfo", "ismapped", pop):
        cur = cb.tk.call(lb, "curselection")
        values = list(cb.cget("values") or ())
        if cur:
            cb.set(values[int(cur[0])])
        cb.tk.call("ttk::combobox::Unpost", str(cb))
        cb.event_generate("<<ComboboxSelected>>")
        return "break"
    return None


def _sync_focus(event):
    """Keep a list's cursor on its selected row, so Up and Down start from where you are."""
    tree = event.widget
    try:
        sel = tree.selection()
        if sel and tree.focus() != sel[0]:
            tree.focus(sel[0])
    except Exception:
        pass


def install_keys(root):
    """Arrow keys for the whole program. Up and Down move through every list and every
    drop-down box (Alt+Down or F4 opens a drop-down's list)."""
    root.bind_class("Treeview", "<<TreeviewSelect>>", _sync_focus, add="+")
    root.bind_class("TCombobox", "<Up>", lambda e: _combo_step(e, -1))
    root.bind_class("TCombobox", "<Down>", lambda e: _combo_step(e, 1))
    root.bind_class("TCombobox", "<Return>", _combo_enter, add="+")
    for seq in ("<Alt-Down>", "<F4>"):
        root.bind_class("TCombobox", seq,
                        lambda e: e.widget.tk.call("ttk::combobox::Post", str(e.widget)))


def install_dialog_keys(win):
    """Tab, Enter and Escape in a popup: Tab moves, Enter saves (except in a multi-line
    text box, where it starts a new line), Escape closes. Up/Down in drop-downs are
    already handled by install_keys on the app."""
    def is_text(w):
        return w.winfo_class() in ("Text",)
    def is_entry(w):
        return w.winfo_class() in ("TEntry", "Entry")
    def find_save():
        def walk(w):
            yield w
            for c in w.winfo_children():
                yield from walk(c)
        for w in walk(win):
            try:
                if w.winfo_class() == "TButton" and str(w.cget("text")).strip().lower() in (
                        "save", "ok", "save and start"):
                    return w
            except Exception:
                pass
        return None
    def on_return(e):
        w = e.widget
        if is_text(w):
            return None
        if w.winfo_class() == "TCombobox":
            # let the combobox handler pick a highlighted unit first
            return None
        btn = find_save()
        if btn is not None:
            btn.invoke()
            return "break"
        return None
    def on_escape(e):
        try:
            if hasattr(win, "cancel"):
                win.cancel()
            else:
                win.destroy()
        except Exception:
            try:
                win.destroy()
            except Exception:
                pass
        return "break"
    def walk(w):
        yield w
        for c in w.winfo_children():
            yield from walk(c)
    for w in walk(win):
        if w.winfo_class() == "TCombobox":
            _bind_combo_grab(w)
    win.bind("<Return>", on_return, add="+")
    win.bind("<Escape>", on_escape, add="+")
