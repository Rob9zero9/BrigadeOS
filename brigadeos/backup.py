# BrigadeOS - free chef recipe and costing app.
# Copyright (C) 2026 Brigade Open Source contributors.
# Licensed under the GNU General Public License v3.0 or later. See LICENSE.
"""Backups, restore points and restore (spec section 11). Local files only: no cloud, no
network. A backup is a complete, dated copy of the one SQLite data file.

Three kinds of copy:
  * Manual backup ("Back up now", or "Back up to another folder" for a USB stick). These
    drive the 'last backup' date and the 7-day reminder.
  * Automatic restore points, kept in a 'snapshots' folder next to the data file, at most
    one a day, newest 10 kept (like Timeshift's dated restore points).
  * A safety copy, made automatically right before any restore. Never deleted automatically.
"""
import datetime
import os
import sqlite3

from . import db as dbmod

KEEP_SNAPSHOTS = 10
REMINDER_DAYS = 7
TIME_FORMAT = "%Y-%m-%d %H:%M:%S"

BACKUP_PREFIX = "BrigadeOS-backup-"
SNAPSHOT_PREFIX = "auto-"
SAFETY_PREFIX = "before-restore-"


class BackupError(ValueError):
    pass


def _why(e):
    """A short plain reason for an OS or database error (no Python wording)."""
    if isinstance(e, OSError):
        return (e.strerror or "the folder cannot be used").lower()
    return "the file is not a BrigadeOS data file or is damaged"


def _base_dir(db):
    if db.path == ":memory:":
        raise BackupError("This data is not saved in a file, so it cannot be backed up.")
    return os.path.dirname(os.path.abspath(db.path))


def default_backup_dir(db):
    """~/BrigadeOS/backups (next to the data file)."""
    return os.path.join(_base_dir(db), "backups")


def snapshot_dir(db):
    return os.path.join(_base_dir(db), "snapshots")


def backup_folder(db):
    """The folder 'Back up now' saves to: the one the user picked, else the default."""
    return db.get_setting("backup_folder") or default_backup_dir(db)


def set_backup_folder(db, folder):
    folder = (folder or "").strip()
    if not folder:
        raise BackupError("Pick a folder.")
    db.set_setting("backup_folder", folder)


def _stamp(now):
    return now.strftime("%Y-%m-%d_%H%M%S")


def _unique(folder, prefix, now):
    path = os.path.join(folder, f"{prefix}{_stamp(now)}.db")
    n = 2
    while os.path.exists(path):  # never overwrite an earlier copy
        path = os.path.join(folder, f"{prefix}{_stamp(now)}-{n}.db")
        n += 1
    return path


def _copy(db, dest):
    """Consistent copy of the live data (SQLite's own backup API, safe while open)."""
    db.conn.commit()
    out = sqlite3.connect(dest)
    try:
        db.conn.backup(out)
    finally:
        out.close()


def back_up_now(db, folder=None, now=None, remember_folder=False):
    """Save a dated copy of the data file into `folder` (default: the saved folder).
    Returns the new file's path. Records the time as the last backup."""
    now = now or datetime.datetime.now()
    folder = folder or backup_folder(db)
    try:
        os.makedirs(folder, exist_ok=True)
    except OSError as e:
        raise BackupError(f"Could not use that folder ({_why(e)}). Pick another folder.")
    dest = _unique(folder, BACKUP_PREFIX, now)
    # Record the time first so the copy carries it too.
    db.set_setting("last_backup", now.strftime(TIME_FORMAT))
    try:
        _copy(db, dest)
    except (OSError, sqlite3.Error) as e:
        raise BackupError(f"Could not save the backup ({_why(e)}). Pick another folder.")
    if remember_folder:
        set_backup_folder(db, folder)
    return dest


def last_backup(db):
    """datetime of the last manual backup, or None."""
    v = db.get_setting("last_backup")
    if not v:
        return None
    try:
        return datetime.datetime.strptime(v, TIME_FORMAT)
    except ValueError:
        return None


def days_since_backup(db, now=None):
    """Whole days since the last backup, or None if there has never been one."""
    last = last_backup(db)
    if last is None:
        return None
    now = now or datetime.datetime.now()
    return max((now - last).days, 0)


def reminder(db, now=None):
    """A gentle sentence when a backup is due, else ''. Due = data exists and the last
    backup is 7 or more days old (or there never was one)."""
    if db.path == ":memory:" or not db.has_data():
        return ""
    days = days_since_backup(db, now)
    if days is None:
        return "You have not made a backup yet. It takes one click: Settings & Backup, then Back up now."
    if days >= REMINDER_DAYS:
        return (f"It has been {days} days since your last backup. "
                "A quick Back up now keeps your kitchen safe.")
    return ""


def last_backup_text(db):
    last = last_backup(db)
    if last is None:
        return "Never"
    return last.strftime("%A %d %B %Y, %H:%M").replace(" 0", " ")


# ---- automatic restore points --------------------------------------------
def list_snapshots(db):
    folder = snapshot_dir(db)
    if not os.path.isdir(folder):
        return []
    names = sorted(n for n in os.listdir(folder)
                   if n.startswith(SNAPSHOT_PREFIX) and n.endswith(".db"))
    return [os.path.join(folder, n) for n in names]


def auto_snapshot(db, now=None):
    """Make today's restore point if there is data and none was made today; keep the
    newest 10. Returns the new path or None. Never raises into the app."""
    try:
        if db.path == ":memory:" or not db.has_data():
            return None
        now = now or datetime.datetime.now()
        today = now.strftime("%Y-%m-%d")
        if db.get_setting("last_snapshot_day") == today:
            return None
        folder = snapshot_dir(db)
        os.makedirs(folder, exist_ok=True)
        dest = _unique(folder, SNAPSHOT_PREFIX, now)
        _copy(db, dest)
        db.set_setting("last_snapshot_day", today)
        for old in list_snapshots(db)[:-KEEP_SNAPSHOTS]:
            try:
                os.remove(old)
            except OSError:
                pass
        return dest
    except (OSError, sqlite3.Error, BackupError):
        return None


# ---- restore ---------------------------------------------------------------
def check_backup_file(db, path):
    """Make sure `path` is a healthy BrigadeOS data file. Raises BackupError if not."""
    if not os.path.isfile(path):
        raise BackupError("That file was not found.")
    try:
        if os.path.abspath(path) == os.path.abspath(db.path):
            raise BackupError("That is the data file in use right now. Pick a backup copy.")
    except TypeError:
        pass
    with open(path, "rb") as f:
        if f.read(16) != b"SQLite format 3\x00":
            raise BackupError("That is not a BrigadeOS backup file.")
    try:
        conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        try:
            tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master "
                                                 "WHERE type='table'")}
            if not {"items", "settings"} <= tables:
                raise BackupError("That file is not a BrigadeOS backup (no inventory in it).")
            if conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise BackupError("That backup file is damaged and cannot be used.")
            version = conn.execute("PRAGMA user_version").fetchone()[0]
        finally:
            conn.close()
    except sqlite3.Error as e:
        raise BackupError(f"That file could not be read as a backup ({_why(e)}).")
    if version > dbmod.SCHEMA_VERSION:
        raise BackupError("That backup was made by a newer BrigadeOS. Update the app first.")
    return version


def restore(db, path, now=None):
    """Replace the current data with the backup at `path`.

    First checks the file, then saves a safety copy of the CURRENT data (and stops if that
    fails), then restores. The caller must have asked the user to confirm.
    Returns the safety copy's path."""
    now = now or datetime.datetime.now()
    check_backup_file(db, path)
    folder = snapshot_dir(db)
    try:
        os.makedirs(folder, exist_ok=True)
        safety = _unique(folder, SAFETY_PREFIX, now)
        _copy(db, safety)
    except (OSError, sqlite3.Error) as e:
        raise BackupError(f"Could not save a safety copy first, so nothing was changed ({_why(e)}).")
    keep = {k: db.get_setting(k) for k in ("backup_folder", "last_backup", "last_snapshot_day")}
    src = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        db.conn.commit()
        src.backup(db.conn)
    except sqlite3.Error as e:
        raise BackupError(f"The restore failed ({_why(e)}). Your safety copy is at {safety}.")
    finally:
        src.close()
    db.conn.execute("PRAGMA foreign_keys = ON")
    db.migrate()
    for k, v in keep.items():       # backup bookkeeping belongs to this computer, not the file
        if v is not None:
            db.set_setting(k, v)
    return safety
