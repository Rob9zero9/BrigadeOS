# BrigadeOS - free chef recipe and costing app.
# Copyright (C) 2026 Brigade Open Source contributors.
# Licensed under the GNU General Public License v3.0 or later. See LICENSE.
"""0.3.6: SDS (safety data sheet) on Chemical items. No GUI code here.

An SDS is either a web link (https://...) or a file. A file is COPIED into the SDS folder next
to your data (~/BrigadeOS/sds), so it is still there if the original is moved or deleted, and
the item stores only its name. Nothing is ever sent anywhere."""
import os
import re
import shutil

SDS_FOLDER = "sds"


class SDSError(ValueError):
    pass


def is_link(ref):
    """A web link: https://... or http://..., or www.... (0.3.8)."""
    return bool(re.match(r"^(https?://|www\.)\S+$", (ref or "").strip(), re.I))


def web_address(ref):
    """The address to open for a link: 'www.x.com/a.pdf' -> 'https://www.x.com/a.pdf'."""
    ref = (ref or "").strip()
    return ref if re.match(r"^https?://", ref, re.I) else "https://" + ref


def sds_dir(db):
    if db.path == ":memory:":
        raise SDSError("This data is not saved in a file, so an SDS file cannot be kept.")
    return os.path.join(os.path.dirname(os.path.abspath(db.path)), SDS_FOLDER)


def attach_file(db, src):
    """Copy a sheet (PDF, picture...) into the SDS folder. Returns what the item stores:
    'sds/<file name>'. A second file with the same name gets ' (2)' added; nothing is
    overwritten."""
    if not src or not os.path.isfile(src):
        raise SDSError("That file could not be found. Pick the SDS file again.")
    folder = sds_dir(db)
    try:
        os.makedirs(folder, exist_ok=True)
        base, ext = os.path.splitext(os.path.basename(src))
        name, n = base + ext, 2
        while os.path.exists(os.path.join(folder, name)):
            if os.path.samefile(os.path.join(folder, name), src):
                return f"{SDS_FOLDER}/{name}"      # already in the folder
            name = f"{base} ({n}){ext}"
            n += 1
        shutil.copy2(src, os.path.join(folder, name))
    except OSError as e:
        raise SDSError(f"Could not copy the SDS file ({(e.strerror or 'error').lower()}).")
    return f"{SDS_FOLDER}/{name}"


def resolve(db, ref):
    """What to open: the link itself, or the full path of the copied file. None if blank."""
    ref = (ref or "").strip()
    if not ref:
        return None
    if is_link(ref):
        return ref
    if os.path.isabs(ref):
        return ref
    return os.path.join(os.path.dirname(os.path.abspath(db.path)), *ref.split("/"))


def describe(ref):
    """Short text for the Inventory list and the item form."""
    ref = (ref or "").strip()
    if not ref:
        return ""
    return "Link" if is_link(ref) else "File"
