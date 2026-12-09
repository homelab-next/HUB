"""`phase-progress/1`: a check from inside the work (docs/orient.md, section 4). HUB's own record, in a module of its own: the spine
(`records.py`) is held byte-equal by the five libraries and does not know it. A doer hands one back as often as it likes; it gates nothing and no
module reads it. Its form, its blank and its reader are here; `hub record check` and `hub case add CASE progress` call `problems`.
"""

import json

from . import records, registry as registry_module
from .text import HEX, TOKEN, is_one_line, is_time

PROGRESS = "phase-progress/1"
KEYS = ("schema", "id", "by", "made_at", "at", "closer", "why", "about")
ABOUT_KEYS = ("library", "item", "item_sha256")
CLOSER = ("yes", "no", "cannot tell")


def _s(value):
    return json.dumps("" if value is None else str(value), ensure_ascii=True)


def form(library="", item="", sha256=""):
    """The blank form, in TOML, with the item filled in where it is known."""
    return (f"# {PROGRESS}: a check from inside the work. It gates nothing; two answers of `no` in a row on one item are noticed by `hub orient`.\n"
            f"schema = {_s(PROGRESS)}\n"
            f"id = \"\"   # a plain token you choose\n"
            f"by = \"person:\"   # who is doing the work: person:, model: or persona:\n"
            f"made_at = \"\"   # UTC, YYYY-MM-DDTHH:MM:SSZ\n"
            f"at = \"\"   # one line: how far along\n"
            f"closer = \"\"   # {', '.join(CLOSER)}: closer to the item's goal than at the last check?\n"
            f"why = \"\"   # one line; required for `no` and `cannot tell`\n\n"
            f"[about]\nlibrary = {_s(library)}\nitem = {_s(item)}\nitem_sha256 = {_s(sha256)}\n")


def problems(record, registry=None):
    """What is wrong with the FORM of a progress record: [] when it is whole."""
    registry = registry or registry_module.default()
    if not isinstance(record, dict):
        return ["the record is not a table"]
    found = [f"the key {records._short(k)} is not one the record has" for k in sorted(record, key=str) if k not in KEYS]
    if record.get("schema") != PROGRESS:
        found.append(f"schema is {PROGRESS}")
    found += records._id(record) + records._principal(record, "by") + records._time(record, "made_at")
    found += records._line(record, "at")
    if record.get("closer") not in CLOSER:
        found.append(f"closer is one of: {', '.join(CLOSER)}")
    found += records._line(record, "why", required=record.get("closer") in ("no", "cannot tell"))
    about = record.get("about")
    if not isinstance(about, dict):
        return found + ["about is the item: its library, item and item_sha256"]
    found += [f"about has the key {records._short(k)}, which is not one of {', '.join(ABOUT_KEYS)}" for k in about if k not in ABOUT_KEYS]
    module = registry.find(about.get("library")) if isinstance(about.get("library"), str) else None
    if module is None:
        found.append("about.library is not a module of the registry")
    elif module["token"] != about["library"]:
        found.append(f"about.library is an alias: the token is {module['token']}")
    if not (isinstance(about.get("item"), str) and TOKEN.fullmatch(about["item"])):
        found.append("about.item is the item's own ID, a plain token")
    if not (isinstance(about.get("item_sha256"), str) and HEX.fullmatch(about["item_sha256"])):
        found.append("about.item_sha256 is the item's own hash: 64 hex digits")
    return found
