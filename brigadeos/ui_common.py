# BrigadeOS - GPL-3.0-or-later. See LICENSE.
"""Shared colours and helpers for the screens."""
CHARCOAL = "#2B2E33"
STEEL = "#7A8794"
BG = "#F4F5F6"
DISABLED_FG = "#A3A9AF"
LOW_BG = "#F6D5D0"
LOW_FG = "#8A1C12"
ALLERGEN_FG = "#8A5A00"
ZEBRA_BG = "#F4F5F7"     # 0.3.13: the quiet stripe on every other table row (white between)
ZEBRA_TAG = "zebra"

HEADLESS_DIALOGS = False  # tests set this so dialogs don't wait for the window manager


def modal(win, app):
    """Make a box a dialog of the main window. The grab keeps clicks in the box, so we
    briefly release it when a drop-down list or a file box needs to open (those are
    separate windows, and a grab would block them and could crash the Scale box)."""
    win.transient(app)
    install_dialog_keys(win)
    if not HEADLESS_DIALOGS:
        win.wait_visibility()
        win.grab_set()
    # Real keypresses go to the focused widget. Without this, focus stays on the
    # parent list and Up/Down in the popup do nothing (the 0.3.3 miss).
    focus_first_field(win)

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
def money_text(v, cur=None):
    """A price for a typing box: 45 -> '45.00'. A price with more than 2 decimals (like a cost
    of 0.0044 per gram) keeps them, so saving the box again never changes the number.
    0.3.7: in won (₩) a whole price stays whole: 9575 -> '9575' (no .00)."""
    if v is None or v == "":
        return ""
    v = float(v)
    from . import rules
    if cur in rules.WHOLE_CURRENCIES:
        return f"{v:.6f}".rstrip("0").rstrip(".")
    if abs(v * 100 - round(v * 100)) < 1e-6:
        return f"{v:.2f}"
    return f"{v:.4f}".rstrip("0")


def parse_number(text):
    """0.3.14: a number typed in any box, with thousands commas allowed (2,890 -> 2890.0).
    Raises ValueError when it is not a number. '1,5' is not a thousands group: refused."""
    import re
    s = str(text if text is not None else "").strip().replace(" ", "")
    if re.fullmatch(r"-?\d{1,3}(,\d{3})+(\.\d+)?", s):
        s = s.replace(",", "")
    return float(s)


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


def filter_labels(labels, query):
    """Narrow a list of names. Case-insensitive: items that start with the typed
    letters first, then items where a word starts with them, then matches anywhere."""
    import re
    q = (query or "").strip().lower()
    if not q:
        return list(labels)
    starts, words, contains = [], [], []
    for lab in labels:
        name = lab.lower()
        if name.startswith(q):
            starts.append(lab)
            continue
        parts = [w for w in re.split(r"[^a-z0-9]+", name) if w]
        if any(w.startswith(q) for w in parts):
            words.append(lab)
        elif q in name:
            contains.append(lab)
    return starts + words + contains


def searchable_combo(parent, variable, labels, width=40, **kw):
    """A drop-down you can type in to find an item or a recipe in a long list."""
    from tkinter import ttk
    labels = list(labels)
    cb = ttk.Combobox(parent, textvariable=variable, values=labels, width=width,
                      state="normal", height=max(min(len(labels), 14), 1), **kw)
    cb._all_labels = labels
    _bind_combo_grab(cb)
    _bind_searchable(cb)
    return cb


def focus_first_field(win):
    """Put the cursor in the first typeable box so typing and arrows work at once."""
    def walk(w):
        yield w
        for c in w.winfo_children():
            yield from walk(c)
    for w in walk(win):
        try:
            cls = w.winfo_class()
        except Exception:
            continue
        if cls not in ("TCombobox", "TEntry", "Entry"):
            continue
        try:
            if str(w.cget("state")) == "disabled":
                continue
        except Exception:
            pass
        try:
            w.focus_set()
        except Exception:
            continue
        return w
    return None


def _post_combo(cb):
    """Open a drop-down list, releasing the dialog grab so the list can receive keys."""
    if getattr(cb, "_held_grab", None) is None:
        cb._held_grab = release_grab(cb)
    try:
        cb.tk.call("ttk::combobox::Post", str(cb))
    except Exception:
        return
    _bind_popdown_keys(cb)
    # For a type-to-search box, ttk moves focus to the list; put it back so
    # the person can keep typing. A readonly drop-down can keep focus on the list.
    if str(cb.cget("state")) != "readonly" or getattr(cb, "_all_labels", None):
        def refocus():
            try:
                cb.focus_set()
            except Exception:
                pass
        try:
            cb.after_idle(refocus)
        except Exception:
            refocus()


def _popdown_step(cb, delta):
    pop, lb = _combo_popdown(cb)
    if not pop or not lb:
        return
    try:
        if not int(cb.tk.call("winfo", "ismapped", pop)):
            return
    except Exception:
        return
    values = list(cb.cget("values") or ())
    if not values:
        return
    cur = cb.tk.call(lb, "curselection")
    current = cb.get()
    i = int(cur[0]) if cur else (values.index(current) if current in values else -1)
    i = max(0, min(len(values) - 1, i + delta))
    cb.tk.call(lb, "selection", "clear", 0, "end")
    cb.tk.call(lb, "selection", "set", i)
    cb.tk.call(lb, "activate", i)
    cb.tk.call(lb, "see", i)


def _bind_popdown_keys(cb):
    """Up/Down/Enter on the open list itself (a separate window; class binds on
    TCombobox do not see real keypresses sent to the list)."""
    pop, lb = _combo_popdown(cb)
    if not pop or not lb:
        return
    if getattr(cb, "_popdown_keys_on", None) == lb:
        return
    cb._popdown_keys_on = lb
    up = cb.register(lambda: (_popdown_step(cb, -1), "break")[1])
    down = cb.register(lambda: (_popdown_step(cb, 1), "break")[1])
    enter = cb.register(lambda: (_pick_popdown(cb), "break")[1])
    def typed(char, keysym):
        if keysym in ("BackSpace", "Delete"):
            try:
                cb.focus_set()
                if keysym == "BackSpace":
                    i = cb.index("insert")
                    if i:
                        cb.delete(i - 1, i)
                else:
                    i = cb.index("insert")
                    cb.delete(i, i + 1)
                fn = getattr(cb, "_refresh_filter", None)
                if fn:
                    fn()
            except Exception:
                pass
            return "break"
        if not char or char < " " or char > "~":
            return
        if _jump_allowed(cb):
            # 0.3.14: a unit list jumps to the first unit that starts with the letters typed
            if char != " " or getattr(cb, "_jump_buf", ""):
                jump_to_match(cb, char)
            return "break"
        try:
            cb.focus_set()
            cb.insert("insert", char)
            fn = getattr(cb, "_refresh_filter", None)
            if fn:
                fn()
        except Exception:
            pass
        return "break"
    typ = cb.register(typed)
    for seq, cmd in (("<Up>", up), ("<Down>", down), ("<Return>", enter), ("<KP_Enter>", enter)):
        try:
            # "; break" stops the listbox's own class bind, which would otherwise
            # move the highlight a second time.
            cb.tk.call("bind", lb, seq, cmd + "; break")
        except Exception:
            pass
    try:
        cb.tk.call("bind", lb, "<KeyPress>", typ + " %A %K")
        cb.tk.call("bind", lb, "<BackSpace>", typ + " {} BackSpace")
        cb.tk.call("bind", lb, "<Delete>", typ + " {} Delete")
    except Exception:
        pass


def _pick_popdown(cb):
    pop, lb = _combo_popdown(cb)
    values = list(cb.cget("values") or ())
    if pop and lb:
        try:
            cur = cb.tk.call(lb, "curselection")
            if cur and values:
                cb.set(values[int(cur[0])])
            cb.tk.call("ttk::combobox::Unpost", str(cb))
        except Exception:
            pass
    cb.event_generate("<<ComboboxSelected>>")


def _bind_searchable(cb):
    nav = {"Up", "Down", "Return", "KP_Enter", "Escape", "Tab", "ISO_Left_Tab",
           "Left", "Right", "Home", "End", "Prior", "Next",
           "Shift_L", "Shift_R", "Control_L", "Control_R", "Alt_L", "Alt_R",
           "Caps_Lock"}

    def refresh_filter():
        typed = cb.get()
        pos = 0
        try:
            pos = cb.index("insert")
        except Exception:
            pass
        filtered = filter_labels(cb._all_labels, typed)
        cb.configure(values=filtered, height=max(min(len(filtered), 14), 1))
        if cb.get() != typed:
            cb.delete(0, "end")
            cb.insert(0, typed)
        try:
            cb.icursor(pos)
        except Exception:
            pass
        if typed.strip():
            _post_combo(cb)
            try:
                cb.icursor(pos)
            except Exception:
                pass
        else:
            pop, _lb = _combo_popdown(cb)
            if pop:
                try:
                    if int(cb.tk.call("winfo", "ismapped", pop)):
                        cb.tk.call("ttk::combobox::Unpost", str(cb))
                except Exception:
                    pass

    def on_release(e):
        if e.keysym in nav:
            return None
        refresh_filter()
        return None

    def on_down(e):
        pop, lb = _combo_popdown(cb)
        mapped = False
        try:
            mapped = bool(pop and int(cb.tk.call("winfo", "ismapped", pop)))
        except Exception:
            pass
        if not mapped:
            refresh_filter()
            _post_combo(cb)
            _popdown_step(cb, 0)  # highlight current or first
            # step 0 with i=-1+0=0 if empty selection and value not in list
            return "break"
        _popdown_step(cb, 1)
        return "break"

    def on_up(e):
        pop, _lb = _combo_popdown(cb)
        try:
            if pop and int(cb.tk.call("winfo", "ismapped", pop)):
                _popdown_step(cb, -1)
                return "break"
        except Exception:
            pass
        return focus_sibling(cb, -1)

    def on_escape(e):
        pop, _lb = _combo_popdown(cb)
        try:
            if pop and int(cb.tk.call("winfo", "ismapped", pop)):
                cb.tk.call("ttk::combobox::Unpost", str(cb))
                return "break"
        except Exception:
            pass
        if cb.get():
            cb.set("")
            cb.configure(values=list(cb._all_labels),
                         height=max(min(len(cb._all_labels), 14), 1))
            return "break"
        return None

    cb._refresh_filter = refresh_filter
    cb.bind("<KeyRelease>", on_release, add="+")
    cb.bind("<Down>", on_down)
    cb.bind("<Up>", on_up)
    cb.bind("<Escape>", on_escape)
    return cb


def safe_focus_get(widget):
    """The widget that has keyboard focus, or None. tkinter's focus_get() raises
    KeyError: 'popdown' while focus is in an open ttk Combobox drop-down list (that window
    is not in Tk's widget table), which showed the generic error box. Treat that as
    "focus is not in any of our boxes"."""
    try:
        return widget.focus_get()
    except Exception:   # KeyError: popdown, or TclError
        return None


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
        # The drop-down list grabs the mouse itself while it is open, so a click anywhere
        # else closes it (and Esc on the list cancels it). Only a dialog's grab is released
        # here; releasing the list's own grab left it open until a value was picked.
        pop, _lb = _combo_popdown(cb)
        try:
            cur = str(cb.tk.call("grab", "current", ".") or "")
        except Exception:
            cur = ""
        if pop and cur == pop:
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
            _bind_popdown_keys(cb)
    cb.bind("<ButtonPress-1>", after_post, add="+")
    cb.bind("<Alt-Down>", after_post, add="+")
    cb.bind("<F4>", after_post, add="+")


def keep_selection(trees):
    """0.3.15: the selected row id of each table (trees: {name: tree}), to put back after a
    refresh rebuilds the rows."""
    out = {}
    for name, tree in trees.items():
        sel = tree.selection()
        if sel:
            out[name] = sel[0]
    return out


def restore_selection(trees, kept):
    """0.3.15: re-select the kept rows and scroll them into view (tree.see)."""
    for name, iid in (kept or {}).items():
        tree = trees.get(name)
        try:
            if tree is None or not tree.exists(iid):
                # 0.3.15: the row moved to another tab (Storage Area / section changed)
                tree = next((t for t in trees.values() if t.exists(iid)), None)
            if tree is not None and tree.exists(iid):
                tree.selection_set(iid)
                tree.focus(iid)
                tree.see(iid)
        except Exception:
            pass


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


def _is_form_field(w):
    """A single-line box in a form: an entry or a drop-down, if it is visible and enabled."""
    try:
        if not w.winfo_ismapped() or not w.winfo_viewable():
            return False
        cls = w.winfo_class()
        if cls not in ("TEntry", "Entry", "TCombobox"):
            return False
        if str(w.cget("state")) == "disabled":
            return False
        return True
    except Exception:
        return False


def _list_is_open(cb):
    pop, _lb = _combo_popdown(cb)
    if not pop:
        return False
    try:
        return bool(int(cb.tk.call("winfo", "ismapped", pop)))
    except Exception:
        return False


def focus_sibling(widget, delta):
    """Move focus to the next (delta +1) or previous (delta -1) form field, like Tab."""
    start = widget
    w = widget
    for _ in range(200):
        try:
            w = w.tk_focusNext() if delta > 0 else w.tk_focusPrev()
        except Exception:
            return "break"
        if w is None or w == start:
            break
        try:
            if w.winfo_toplevel() is not start.winfo_toplevel():
                continue
        except Exception:
            continue
        if _is_form_field(w):
            try:
                w.focus_set()
                if w.winfo_class() in ("TEntry", "Entry"):
                    w.selection_range(0, "end")
            except Exception:
                pass
            return "break"
    return "break"


def _combo_step(event, delta):
    """Up / Down: in an open drop-down list they move the highlight. On a closed
    drop-down they move to the previous or next field, and do not change the value
    (changing a unit by accident was too easy). Alt+Down, F4 or a click opens the list."""
    cb = event.widget
    try:
        if str(cb.cget("state")) == "disabled":
            return "break"
    except Exception:
        return "break"
    if _list_is_open(cb):
        values = list(cb.cget("values") or ())
        if not values:
            return "break"
        pop, lb = _combo_popdown(cb)
        cur = cb.tk.call(lb, "curselection")
        i = int(cur[0]) if cur else (values.index(cb.get()) if cb.get() in values else -1)
        i = max(0, min(len(values) - 1, i + delta))
        cb.tk.call(lb, "selection", "clear", 0, "end")
        cb.tk.call(lb, "selection", "set", i)
        cb.tk.call(lb, "activate", i)
        cb.tk.call(lb, "see", i)
        return "break"
    return focus_sibling(cb, delta)


def _combo_enter(event):
    cb = event.widget
    pop, lb = _combo_popdown(cb)
    mapped = False
    try:
        mapped = bool(pop and int(cb.tk.call("winfo", "ismapped", pop)))
    except Exception:
        pass
    if mapped:
        _pick_popdown(cb)
        return "break"
    labels = getattr(cb, "_all_labels", None)
    if labels is not None:
        typed = cb.get()
        if typed in labels:
            return None          # a real pick: let Enter save the dialog
        filtered = filter_labels(labels, typed)
        if filtered:
            cb.set(filtered[0])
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


def jump_to_match(cb, char):
    """0.3.14: typing letters on a closed or open pick-only drop-down jumps to the first
    value that starts with them ('c' -> cs, 'cn' -> cn, 'fl' -> fl oz). Pressing the same
    letter again steps to the next value with that letter. Returns the value, or None."""
    import time
    values = [str(v) for v in (cb.cget("values") or ())]
    if not values or not char:
        return None
    now = time.monotonic()
    buf = getattr(cb, "_jump_buf", "")
    if now - getattr(cb, "_jump_at", 0.0) > 1.0:
        buf = ""
    buf += char.lower()
    cb._jump_at = now
    hits = [v for v in values if v.lower().startswith(buf)]
    if not hits and len(set(buf)) == 1:
        # the same letter again: step through the values that start with it
        hits = [v for v in values if v.lower().startswith(buf[0])]
        if hits:
            cur = cb.get()
            i = (hits.index(cur) + 1) % len(hits) if cur in hits else 0
            hits = hits[i:] + hits[:i]
    if not hits:
        buf = char.lower()
        hits = [v for v in values if v.lower().startswith(buf)]
    cb._jump_buf = buf
    if not hits:
        return None
    pick = hits[0]
    cb.set(pick)
    pop, lb = _combo_popdown(cb)
    if pop and lb:
        try:
            if int(cb.tk.call("winfo", "ismapped", pop)):
                i = values.index(pick)
                cb.tk.call(lb, "selection", "clear", 0, "end")
                cb.tk.call(lb, "selection", "set", i)
                cb.tk.call(lb, "activate", i)
                cb.tk.call(lb, "see", i)
        except Exception:
            pass
    try:
        cb.event_generate("<<ComboboxSelected>>")
    except Exception:
        pass
    return pick


def _jump_allowed(cb):
    """Pick-only drop-downs jump on typed letters. 0.3.15: a type-or-pick box marked
    _jump_when_open (Bought As > Purchased Pack) jumps only while its list is open, so a
    closed box still takes a typed pack size such as '750 mL bottle'."""
    try:
        if str(cb.cget("state")) == "readonly":
            return True
    except Exception:
        return False
    return bool(getattr(cb, "_jump_when_open", False)) and _list_is_open(cb)


def _listed_value(cb):
    """True when the box is empty or shows one of its own list values (not a typed-in
    pack size such as '750 mL bottle')."""
    try:
        cur = " ".join(str(cb.get()).split()).lower()
        values = [" ".join(str(v).split()).lower() for v in (cb.cget("values") or ())]
    except Exception:
        return False
    return cur == "" or cur in values


def _prefix_hits(cb, char):
    """Would jump_to_match find a unit for this letter (with the letters typed just before)?"""
    import time
    values = [str(v) for v in (cb.cget("values") or ())]
    buf = getattr(cb, "_jump_buf", "")
    if time.monotonic() - getattr(cb, "_jump_at", 0.0) > 1.0:
        buf = ""
    buf = (buf + char).lower()
    if any(v.lower().startswith(buf) for v in values):
        return True
    if len(set(buf)) == 1 and any(v.lower().startswith(buf[0]) for v in values):
        return True
    return any(v.lower().startswith(char.lower()) for v in values)


def shortcut_modifier(event):
    """0.3.22: True when Control or Alt is held, so the key is a shortcut, not typing.
    The Alt bit depends on the computer: on Windows 0x8 means Num Lock (Alt is 0x20000),
    so with Num Lock on, plain letters looked like Alt+letter and the closed Purchased
    Pack box typed the letter instead of jumping to the unit."""
    import sys
    try:
        state = int(event.state)
    except Exception:
        return False
    if state & 0x4:                      # Control, the same on every system
        return True
    if sys.platform.startswith("win"):
        return bool(state & 0x20000)     # Alt on Windows (0x8 is Num Lock there)
    if sys.platform == "darwin":
        return bool(state & 0x10)        # Option on a Mac
    return bool(state & 0x8 or state & 0x80)   # Alt / AltGr on Linux


def closed_type_to_jump(event):
    """0.3.17.1: Bought As > Purchased Pack is a type-or-pick box (state normal). Closed, a
    typed letter now jumps to the matching unit like the other unit drop-downs, as long as
    the box shows a unit from the list (or nothing). A typed-in pack size that is not on
    the list ('750 mL bottle') is still edited letter by letter, and a letter that starts
    no unit is typed as usual."""
    cb = event.widget
    if not getattr(cb, "_jump_when_open", False):
        return None
    try:
        if str(cb.cget("state")) == "readonly":
            return None          # readonly boxes already jump in _combo_jump
    except Exception:
        return None
    if _list_is_open(cb):
        return None              # open list: _combo_jump / the list keys jump
    ch = event.char
    if not ch or ch <= " " or ch > "~":
        return None
    if shortcut_modifier(event):   # Control / Alt: shortcuts, not typing (0.3.22: Num Lock safe)
        return None
    if not _listed_value(cb):
        return None
    if not _prefix_hits(cb, ch):
        return None
    # Only take the key if a unit was really picked; otherwise let it be typed.
    return "break" if jump_to_match(cb, ch) is not None else None


def _combo_jump(event):
    w = event.widget
    if not _jump_allowed(w):
        return None
    ch = event.char
    if not ch or ch < " " or ch > "~" or (ch == " " and not getattr(w, "_jump_buf", "")):
        return None
    jump_to_match(w, ch)
    return "break"


# ---- 0.3.14: right-click Cut / Copy / Paste / Select All in every typing box -----------
EDIT_CLASSES = ("TEntry", "Entry", "TCombobox", "Text")


def edit_menu_entries(w):
    """[(label, callable or None)] for a typing box; None greys the entry out."""
    try:
        cls = w.winfo_class()
    except Exception:
        return []
    state = ""
    try:
        state = str(w.cget("state"))
    except Exception:
        pass
    editable = state not in ("readonly", "disabled")
    if cls == "Text":
        editable = state != "disabled"
    has_sel = False
    try:
        if cls == "Text":
            has_sel = bool(w.tag_ranges("sel"))
        else:
            has_sel = bool(w.selection_present())
    except Exception:
        pass
    has_clip = False
    try:
        has_clip = bool(w.clipboard_get())
    except Exception:
        pass

    def gen(ev):
        def run():
            if widget_alive(w):      # 0.3.18: the box may be gone by the time it is picked
                try:
                    w.event_generate(ev)
                except Exception:
                    pass
        return run

    def insert_degree():
        if widget_alive(w):
            insert_degree_symbol(w)

    def select_all():
        try:
            w.focus_set()
            if cls == "Text":
                w.tag_add("sel", "1.0", "end-1c")
                w.mark_set("insert", "end-1c")
            else:
                w.select_range(0, "end")
                w.icursor("end")
        except Exception:
            pass
    return [("Cut", gen("<<Cut>>") if editable and has_sel else None),
            ("Copy", gen("<<Copy>>") if has_sel else None),
            ("Paste", gen("<<Paste>>") if editable and has_clip else None),
            None,
            ("Select All", select_all),
            None,
            (f"Insert {DEGREE}", insert_degree if editable else None)]


# ---- next update: insert a degree symbol (°) at the cursor --------------------------
DEGREE = "°"
DEGREE_HINT = "Insert degree symbol (°)"


def typing_box_editable(w):
    """True when text can be typed into w (not disabled; not a readonly Entry / Combobox)."""
    try:
        cls = w.winfo_class()
        state = str(w.cget("state"))
    except Exception:
        return False
    if cls == "Text":
        return state != "disabled"
    return state not in ("readonly", "disabled")


def insert_degree_symbol(w):
    """Put ° where the cursor is in a typing box (Text, Entry, Combobox).

    Selected text is replaced by °. Does nothing in a disabled or readonly box.
    The cursor ends right after the ° and keyboard focus goes back to the box, so the
    cook can keep typing F or C. On a Text box with undo turned on, the ° is one undo
    step. Returns True when a ° was inserted."""
    if not widget_alive(w):
        return False
    if not typing_box_editable(w):
        return False
    try:
        cls = w.winfo_class()
    except Exception:
        return False
    try:
        if cls == "Text":
            undo_on = False
            try:
                undo_on = bool(int(str(w.cget("undo"))))
            except Exception:
                pass
            if undo_on:
                try:
                    w.edit_separator()      # the ° undoes on its own, not with earlier typing
                except Exception:
                    pass
            if w.tag_ranges("sel"):
                w.delete("sel.first", "sel.last")
            w.insert("insert", DEGREE)
            w.see("insert")
            if undo_on:
                try:
                    w.edit_separator()
                except Exception:
                    pass
        else:
            if w.selection_present():
                w.delete("sel.first", "sel.last")
            w.insert("insert", DEGREE)
            try:
                w.selection_clear()
            except Exception:
                pass
    except Exception:
        return False
    try:
        w.focus_set()
    except Exception:
        pass
    # Notes, Cross-contact and the Catering notes save on <KeyRelease> / <FocusOut>.
    # A typed character would send <KeyRelease>, so send one too and the ° is saved
    # the same way.
    try:
        w.event_generate("<KeyRelease>")
    except Exception:
        pass
    return True


def degree_button(parent, target, family=None):
    """Small ° button that drops ° at the cursor in `target`.

    takefocus is off, so clicking it leaves the cursor where it was in the text box."""
    from tkinter import ttk
    st = ttk.Style(parent)
    st.configure("Degree.TButton", padding=(4, 0), font=(family or "TkDefaultFont", 15))
    st.map("Degree.TButton", background=[("pressed", "#FFFFFF"), ("active", "#D8DCE0")])
    b = ttk.Button(parent, text=DEGREE, style="Degree.TButton", width=1, takefocus=False,
                   command=lambda: insert_degree_symbol(target))
    b._degree_target = target
    add_tooltip(b, DEGREE_HINT)
    return b

def widget_alive(w):
    """0.3.18: True when w is a real widget that still exists. A right-click can reach a
    box that was just rebuilt or closed (for example the Recipe Book search box after the
    list redrew), and Tk then reports 'bad window path name'."""
    if w is None or isinstance(w, str):
        return False
    try:
        return bool(w.winfo_exists())
    except Exception:
        return False


def show_edit_menu(event):
    """Pop up Cut / Copy / Paste / Select All / Insert ° at the mouse."""
    w = event.widget
    if not widget_alive(w):          # 0.3.18: stale box, nothing to show
        return "break"
    entries = edit_menu_entries(w)
    if not entries:
        return None
    try:
        w.focus_set()
    except Exception:
        pass
    try:
        menu = build_menu(w, [None if e is None else (e[0], e[1] or (lambda: None), bool(e[1]))
                              for e in entries])
    except Exception:
        if widget_alive(w):
            raise
        return "break"
    w._edit_menu = menu
    popup_menu(menu, event.x_root, event.y_root)
    return "break"


def install_edit_menus(root):
    """0.3.14: right-click Cut / Copy / Paste / Select All on every Entry, Combobox and Text
    box in the program (Description, Vendor, SDS, Notes ...)."""
    for cls in EDIT_CLASSES:
        for seq in RIGHT_CLICK:
            root.bind_class(cls, seq, show_edit_menu, add="+")


def install_keys(root):
    """Arrow keys for the whole program. Up and Down move through lists, and in a form
    they move between boxes (like Tab). A closed drop-down does not change its value:
    Alt+Down, F4 or a click opens the list, where Up, Down and Enter pick."""
    root.bind_class("Treeview", "<<TreeviewSelect>>", _sync_focus, add="+")
    root.bind_class("TCombobox", "<Up>", lambda e: _combo_step(e, -1))
    root.bind_class("TCombobox", "<Down>", lambda e: _combo_step(e, 1))
    root.bind_class("TCombobox", "<Return>", _combo_enter, add="+")
    for seq in ("<Alt-Down>", "<F4>"):
        root.bind_class("TCombobox", seq,
                        lambda e: (_post_combo(e.widget), "break")[1])
    for cls in ("TEntry", "Entry"):
        root.bind_class(cls, "<Up>", lambda e: focus_sibling(e.widget, -1))
        root.bind_class(cls, "<Down>", lambda e: focus_sibling(e.widget, 1))
        # 0.3.7: Left / Right move the cursor in the text as usual; at the start (Left) or
        # the end (Right) of the text they go to the previous / next box.
        root.bind_class(cls, "<Left>", lambda e: edge_step(e.widget, -1))
        root.bind_class(cls, "<Right>", lambda e: edge_step(e.widget, 1))
    for seq, d in (("<Left>", -1), ("<Right>", 1)):
        root.bind_class("TCombobox", seq, lambda e, d=d: edge_step(e.widget, d))
    # 0.3.14: letters jump to the matching unit in a pick-only list; right-click edit menu
    root.bind_class("TCombobox", "<KeyPress>", _combo_jump, add="+")
    install_edit_menus(root)


def at_edge(w, delta):
    """True when the text cursor is at the start (delta -1) or end (+1) of the box and
    nothing is selected (with a selection, Left/Right just drop it, as usual). A closed
    pick-only drop-down has no cursor to move, so it is always at the edge."""
    try:
        if w.winfo_class() == "TCombobox" and str(w.cget("state")) == "readonly":
            return True
        # 0.3.17.1: the Bought As row is one line of small boxes side by side. Left / Right
        # there go straight to the box before / after (like the pick-only unit lists),
        # instead of walking the text cursor through a "1" or "cs" first.
        if getattr(w, "_field_arrows", False):
            return True
        if w.selection_present():
            return False
        i = w.index("insert")
        return i == 0 if delta < 0 else i >= w.index("end")
    except Exception:
        return False


def _move_cursor(w, delta):
    """The usual Left / Right inside the text: drop a selection, or move one letter."""
    try:
        if w.selection_present():
            w.selection_clear()
            return "break"
        w.icursor(max(0, w.index("insert") + delta))
    except Exception:
        return "break"
    for cmd in (("ttk::entry::See", str(w), "insert"), ("tk::EntrySeeInsert", str(w))):
        try:
            w.tk.call(*cmd)
            break
        except Exception:
            continue
    return "break"


def edge_step(w, delta):
    """Left/Right at the edge of the text: go to the box before / after, like Up/Down.
    A grid of boxes (Baker's %) moves along its row instead (see grid_keys)."""
    if w.winfo_class() == "TCombobox" and _list_is_open(w):
        return "break"
    if not at_edge(w, delta):
        return _move_cursor(w, delta)     # normal cursor move inside the text
    grid = getattr(w, "_grid_pos", None)
    if grid:
        return grid(0, delta)
    return focus_sibling(w, delta)


def grid_keys(cells):
    """0.3.7: arrow keys for a table of typing boxes (rows of [name, weight, %]). Up and Down
    stay in the same column, like a spreadsheet; Left and Right at the edge of the text move
    along the row (and on to the next row at the end). cells: list of rows of entries."""
    flat = [(r, c) for r in range(len(cells)) for c in range(len(cells[r]))]

    def go(r, c, dr, dc):
        if dr:
            nr = max(0, min(len(cells) - 1, r + dr))
            target = cells[nr][min(c, len(cells[nr]) - 1)]
        else:
            k = flat.index((r, c)) + dc
            if not 0 <= k < len(flat):
                return "break"
            target = cells[flat[k][0]][flat[k][1]]
        target.focus_set()
        try:
            target.selection_range(0, "end")
            target.icursor("end")
        except Exception:
            pass
        return "break"

    for r, row in enumerate(cells):
        for c, w in enumerate(row):
            w._grid_pos = (lambda dr, dc, r=r, c=c: go(r, c, dr, dc))
            w.bind("<Up>", lambda e, r=r, c=c: go(r, c, -1, 0))
            w.bind("<Down>", lambda e, r=r, c=c: go(r, c, 1, 0))


def install_dialog_keys(win):
    """Tab, Enter and Escape in a popup: Tab moves, Enter saves (except in a multi-line
    text box, where it starts a new line), Escape closes. Up/Down between boxes are
    handled by install_keys on the app."""
    def is_text(w):
        return w.winfo_class() in ("Text",)
    def is_entry(w):
        return w.winfo_class() in ("TEntry", "Entry")
    def find_save():
        def walk(w):
            yield w
            for c in w.winfo_children():
                yield from walk(c)
        buttons = []
        for w in walk(win):
            try:
                if w.winfo_class() == "TButton":
                    buttons.append((w, str(w.cget("text")).strip().lower()))
            except Exception:
                pass
        for w, t in buttons:
            if t in ("save", "ok", "save and start"):
                return w
        # 0.3.18: a popup whose action button says Add (Menu > Add Side)
        for w, t in buttons:
            if t == "add":
                return w
        return None
    def on_return(e):
        w = e.widget
        if is_text(w):
            return None
        if w.winfo_class() == "TCombobox":
            # 0.3.18: with the list closed, Enter saves like it does in a typing box
            # (the Recipe Book Edit Ingredient unit box). An open list already picked
            # its highlighted unit and stopped the key.
            try:
                pop, _lb = _combo_popdown(w)
                if pop and int(w.tk.call("winfo", "ismapped", pop)):
                    return None
            except Exception:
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
    win.bind("<KP_Enter>", on_return, add="+")
    win.bind("<Escape>", on_escape, add="+")


def set_heading(tree, key, title, width, anchor="w", stretch=False, pad=28):
    """0.3.6: one place that draws a column header. The header is in Title Case and the
    column is made wide enough that the whole header shows (no more cut-off "Main item")."""
    import tkinter.font as tkfont
    from .labels import title_case
    text = title_case(title)
    try:
        style = tree.cget("style") or "Treeview"
        from tkinter import ttk as _ttk
        spec = _ttk.Style(tree).lookup(style + ".Heading", "font") or \
            _ttk.Style(tree).lookup("Treeview.Heading", "font")
        font = tkfont.Font(root=tree, font=spec) if spec else tkfont.nametofont("TkHeadingFont")
        need = font.measure(text) + pad       # header padding (+ room; 0.3.14: Inventory 14)
    except Exception:                         # no font at hand: a safe estimate
        from .labels import heading_width
        need = heading_width(text)
    tree.heading(key, text=text)
    tree.column(key, width=max(int(width), need), minwidth=need, anchor=anchor,
                stretch=stretch)
    return need


# ---- 0.3.8: right-click menus on every list ---------------------------------------------
import sys as _sys
# Right mouse button: Button-3 on Windows and Linux; Button-2 and Control-click on a Mac.
RIGHT_CLICK = (("<Button-3>",) if _sys.platform != "darwin"
               else ("<Button-2>", "<Control-Button-1>", "<Button-3>"))
OPEN_MENUS = []           # menus showing right now (tests read it)


def close_menu(menu):
    """Close a right-click menu and give back any grab it held. Safe to call twice."""
    try:
        if menu.winfo_exists() and menu.winfo_ismapped():
            menu.tk.call("tk::MenuUnpost", menu)
    except Exception:
        try:
            menu.unpost()
        except Exception:
            pass
    if menu in OPEN_MENUS:
        OPEN_MENUS.remove(menu)


def popup_menu(menu, x, y):
    """Show a right-click menu at (x, y) on the screen.

    It closes on a click anywhere else, on Esc, or when BrigadeOS loses focus; picking a
    choice runs it. (0.3.7 and older released the menu's grab right after showing it: on
    Linux that left it stuck open until a choice was made.)"""
    def lost_focus(_e=None):
        def check():
            f = safe_focus_get(menu)
            if f is not menu:
                close_menu(menu)
        menu.after(60, check)
    menu.bind("<Escape>", lambda e: (close_menu(menu), "break")[1])
    menu.bind("<FocusOut>", lost_focus)
    menu.bind("<Unmap>", lambda e: OPEN_MENUS.remove(menu) if menu in OPEN_MENUS else None)
    OPEN_MENUS.append(menu)
    try:
        menu.tk_popup(x, y)
    except Exception:
        close_menu(menu)
        return
    if _sys.platform.startswith("win") or _sys.platform == "darwin":
        if menu in OPEN_MENUS:          # Windows and Mac wait for the menu, then it is gone
            OPEN_MENUS.remove(menu)


def build_menu(parent, entries):
    """entries: (label, command) or (label, command, enabled) tuples; None is a line."""
    import tkinter as tk
    menu = tk.Menu(parent, tearoff=0)
    try:                           # the app's own font and size, easy to read
        family = getattr(parent.winfo_toplevel(), "family", None)
        if family:
            menu.configure(font=(family, 11), activeborderwidth=4)
    except Exception:
        pass
    for e in entries:
        if e is None:
            menu.add_separator()
            continue
        label, cmd = e[0], e[1]
        on = e[2] if len(e) > 2 else True
        menu.add_command(label=label, command=cmd, state="normal" if on else "disabled")
    return menu


def row_menu(tree, entries_for):
    """Give a list (Treeview) a right-click menu. entries_for(iid) returns the menu entries
    for the row under the mouse (iid is '' on empty space). The row is selected first, so
    Edit and Delete act on the row you clicked. The Menu key or Shift+F10 opens it for the
    selected row from the keyboard."""
    def show(event, keyboard=False):
        if keyboard:
            sel = tree.selection()
            iid = sel[0] if sel else ""
            bbox = tree.bbox(iid) if iid else None
            x = tree.winfo_rootx() + (bbox[0] + 20 if bbox else 20)
            y = tree.winfo_rooty() + (bbox[1] + bbox[3] if bbox else 20)
        else:
            iid = tree.identify_row(event.y)
            x, y = event.x_root, event.y_root
        if iid:
            tree.selection_set(iid)
            tree.focus(iid)
        tree.focus_set()
        entries = entries_for(iid)
        if not entries:
            return "break"
        menu = build_menu(tree, entries)
        tree._popup = menu
        popup_menu(menu, x, y)
        return "break"
    for seq in RIGHT_CLICK:
        tree.bind(seq, show)
    tree.bind("<Shift-F10>", lambda e: show(e, True))
    if not _sys.platform.startswith("win") and _sys.platform != "darwin":
        tree.bind("<Menu>", lambda e: show(e, True))
    else:
        tree.bind("<App>", lambda e: show(e, True))
    tree._menu_entries = entries_for
    tree._menu_show = show
    return show


def order_entries(ids, iid, edit, delete, insert=None, move=None, extra=()):
    """The menu for a list where order matters: Edit, Delete, Insert Above/Below, Move Up/Down."""
    first, last = bool(ids) and iid == ids[0], bool(ids) and iid == ids[-1]
    out = [("Edit", edit), ("Delete", delete)]
    if insert:
        out += [None, ("Insert Above", lambda: insert("above")),
                ("Insert Below", lambda: insert("below"))]
    if move:
        out += [None, ("Move Up", lambda: move(-1), not first),
                ("Move Down", lambda: move(1), not last)]
    if extra:
        out += [None] + list(extra)
    return out


# ---- 0.3.13: zebra stripes on the table screens ----------------------------------------
from tkinter import ttk as _ttk_z


class StripedTreeview(_ttk_z.Treeview):
    """A Treeview whose every other row is shaded a very light gray (#F4F5F7). A status
    tint always wins: a row that already carries a tag with its own background (red LOW
    rows, gold or BCG rows, a vendor heading) is never striped, so the status colour shows
    exactly as before. Rows with only a text colour (allergen amber, grey notes) still
    get the stripe behind them. The selection highlight is unchanged."""

    def __init__(self, master=None, **kw):
        super().__init__(master, **kw)
        self.tag_configure(ZEBRA_TAG, background=ZEBRA_BG)
        self._stripe_job = None

    def _has_status_bg(self, tags):
        for tag in tags:
            if tag == ZEBRA_TAG:
                continue
            try:
                if self.tag_configure(tag, "background"):
                    return True
            except Exception:
                pass
        return False

    def insert(self, parent, index, iid=None, **kw):
        tags = tuple(kw.get("tags") or ())
        tags = tuple(t for t in tags if t != ZEBRA_TAG)
        at_end = index in ("end", "END")
        if at_end and len(self.get_children(parent)) % 2 == 1 and not self._has_status_bg(tags):
            tags += (ZEBRA_TAG,)
        kw["tags"] = tags
        new = super().insert(parent, index, iid, **kw) if iid is not None \
            else super().insert(parent, index, **kw)
        if not at_end:
            self.restripe_soon()
        return new

    def delete(self, *items):
        super().delete(*items)
        self.restripe_soon()

    def move(self, item, parent, index):
        super().move(item, parent, index)
        self.restripe_soon()

    def restripe_soon(self):
        if self._stripe_job is None:
            try:
                self._stripe_job = self.after_idle(self.restripe)
            except Exception:
                self._stripe_job = None

    def destroy(self):
        # 0.3.14: a stripe job still waiting when the window closes is cancelled, so Tk does
        # not print "invalid command name ...restripe" on the way out.
        job, self._stripe_job = getattr(self, "_stripe_job", None), None
        if job:
            try:
                self.after_cancel(job)
            except Exception:
                pass
        super().destroy()

    def restripe(self, parent=""):
        """Put the stripe back in step with the row order (after a delete or a move)."""
        self._stripe_job = None
        try:
            for i, iid in enumerate(self.get_children(parent)):
                tags = tuple(t for t in self.item(iid, "tags") if t != ZEBRA_TAG)
                if i % 2 == 1 and not self._has_status_bg(tags):
                    tags += (ZEBRA_TAG,)
                if tags != tuple(self.item(iid, "tags")):
                    self.item(iid, tags=tags)
        except Exception:                       # the table was closed in the meantime
            pass


# ---- 0.3.13: the same quick-hop buttons on every main screen ---------------------------
HOP_TEXT = {"inventory": "Inventory ›", "recipes": "Recipes ›", "cost": "Cost Cards ›",
            "menu": "Menu ›"}


def go_hop(app, key):
    """Open Inventory, Recipe Manager, the Cost Cards list or Menu."""
    if key == "inventory":
        from .ui import InventoryScreen
        app.show(InventoryScreen)
    elif key == "recipes":
        from .ui_recipes import RecipeListScreen
        app.show(RecipeListScreen, "recipe")
    elif key == "cost":
        from .ui_recipes import RecipeListScreen
        app.show(RecipeListScreen, "cost")
    elif key == "menu":
        from .ui_menu import MenuScreen
        app.show(MenuScreen)
    else:
        raise KeyError(key)


def hop_button(parent, app, key, **kw):
    """One quick-hop button (not packed). Its text is the Title Case label with a ›."""
    from tkinter import ttk
    return ttk.Button(parent, text=HOP_TEXT[key], command=lambda: go_hop(app, key), **kw)


# ---- 0.3.18: small hover hints ---------------------------------------------------------
def add_tooltip(widget, text, delay=500):
    """Show a small yellow hint under the widget after the mouse rests on it."""
    import tkinter as tk
    state = {"after": None, "tip": None}

    def hide(_e=None):
        if state["after"] is not None:
            try:
                widget.after_cancel(state["after"])
            except Exception:
                pass
            state["after"] = None
        tip = state["tip"]
        state["tip"] = None
        if tip is not None:
            try:
                tip.destroy()
            except Exception:
                pass

    def show():
        state["after"] = None
        if not widget_alive(widget):
            return
        try:
            tip = tk.Toplevel(widget)
            tip.wm_overrideredirect(True)
            tk.Label(tip, text=text, bg="#FFFBE6", fg="#222222", relief="solid", bd=1,
                     font=("TkDefaultFont", 9), padx=6, pady=3, justify="left").pack()
            tip.wm_geometry(f"+{widget.winfo_rootx()}+"
                            f"{widget.winfo_rooty() + widget.winfo_height() + 4}")
            state["tip"] = tip
        except Exception:
            pass

    def enter(_e=None):
        hide()
        try:
            state["after"] = widget.after(delay, show)
        except Exception:
            pass

    widget.bind("<Enter>", enter, add="+")
    widget.bind("<Leave>", hide, add="+")
    widget.bind("<ButtonPress>", hide, add="+")
    widget.bind("<Destroy>", hide, add="+")
    widget._tooltip_text = text
    return state


def center_dialog(win, parent=None):
    """0.3.22: put a dialog in the middle of the main window (or of the screen when the
    main window is not on screen yet). On Windows, Tk opens a new dialog that was never
    given a position in the top-left corner; Linux window managers usually place it, so
    the first-time setup box looked fine there. Call it before the dialog is shown, so it
    opens in place without a jump. Keeps the dialog on the screen."""
    try:
        win.update_idletasks()
        w = max(win.winfo_width(), win.winfo_reqwidth())
        h = max(win.winfo_height(), win.winfo_reqheight())
        sw, sh = win.winfo_screenwidth(), win.winfo_screenheight()
        box = None
        if parent is not None:
            try:
                if parent.winfo_viewable() and parent.winfo_width() > 1 \
                        and parent.winfo_height() > 1:
                    box = (parent.winfo_rootx(), parent.winfo_rooty(),
                           parent.winfo_width(), parent.winfo_height())
            except Exception:
                box = None
        if box is None:
            box = (0, 0, sw, sh)
        px, py, pw, ph = box
        x = px + (pw - w) // 2
        y = py + (ph - h) // 2
        x = max(0, min(x, sw - w))
        y = max(0, min(y, sh - h))
        win.geometry(f"+{x}+{y}")
        return x, y
    except Exception:
        return None          # placement is never worth stopping the app for
