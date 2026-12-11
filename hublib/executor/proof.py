"""The statement a person signs (docs/part-19.md, section 3.1): built by the hub from a record, never taken from a proof or the case's own words. Pure: no
file, no clock, no process. Four kinds of record can be signed and no other: a decision about a request, a decision about an execution (a review), a list
of authorized actions and a level record.
"""

from .. import records as spine
from ..text import TOKEN, shown
from . import records as xr

STATEMENT = "hub-statement/1"
PURPOSE = "hub-go"


def maker_of(record):
    """(the principal who made the record, the role) or (None, why): `by` of a decision, `issued_by` of a list, `set_by` of a level record."""
    if not isinstance(record, dict):
        return None, "the record is not a table"
    schema = record.get("schema")
    if schema == spine.DECISION:
        about = record.get("about")
        if not (isinstance(about, dict) and about.get("library") == "hub" and isinstance(about.get("item"), str)
                and (xr.REQ.fullmatch(about["item"]) or xr.EXE.fullmatch(about["item"]))):
            return None, "a decision is signed only where it is about a request or an execution of the hub"
        return record.get("by"), "decision"
    if schema == spine.ACTIONS:
        return record.get("issued_by"), "list"
    if schema == spine.LEVEL:
        return record.get("set_by"), "level"
    return None, f"a record of schema {spine._short(schema)} cannot be signed: only a decision about a request or an execution, a list and a level record"


def signable(record):
    """(role, principal, None) for a record that can be signed, else (None, None, why in one line)."""
    who, role = maker_of(record)
    if who is None:
        return None, None, role
    ident = record.get("id")
    if not (isinstance(ident, str) and TOKEN.fullmatch(ident)):
        return None, None, "a record with no id cannot be signed"
    if not (isinstance(who, str) and spine.PERSON.fullmatch(who)):
        return None, None, "only a record made by a person is signed"
    return role, who, None


def ref(record):
    """{schema, id, sha256} of a record: the reference a proof and a verification name it by."""
    return {"schema": record["schema"], "id": record["id"], "sha256": spine.sha256_of(record)}


def statement(record, key_id, case_id):
    """The six lines a person signs, as text; the `record:` line names the case, so a proof made in one case holds in no other. Raises ValueError (one line) for a record that cannot be signed or a key id that is not a plain token."""
    role, principal, why = signable(record)
    if why:
        raise ValueError(why)
    if not (isinstance(key_id, str) and TOKEN.fullmatch(key_id)):
        raise ValueError("the key is one plain token")
    if not (isinstance(case_id, str) and TOKEN.fullmatch(case_id)):
        raise ValueError("the case id is one plain token")
    row = ref(record)
    return "\n".join([STATEMENT, f"purpose: {PURPOSE}", f"principal: {principal}", f"key: {key_id}", f"record: {row['schema']} {row['id']} {case_id}",
                      f"sha256: {row['sha256']}"]) + "\n"


def reading(record):
    """The hub's own reading of a record, a few lines, printed above the statement for the person to read: not signed, the hash is."""
    role, principal, why = signable(record)
    if why:
        return [why]
    word = lambda v: shown(v if isinstance(v, str) else "", 100)[0]
    lines = [f"whose: {principal}", f"kind: {role} ({record['schema']} {record['id']})"]
    if role == "decision":
        lines += [f"decision: {word(record.get('decision'))}", f"about: {word(record['about'].get('item'))}"]
    elif role == "list":
        count = lambda k: len(record[k]) if isinstance(record.get(k), list) else 0
        lines.append(f"the list holds {count('action')} entr(ies) and {count('restraint')} restraint(s)")
    else:
        lines.append(f"level: {word(record.get('level'))}")
    return lines


# The first two lines of section 6 of docs/part-19.md: every page that says `proven` carries them, so that nobody reads `proven` as more than it is.
NOT_CHECKED = ("not checked: that the person held the key. A proof says a registered key signed these bytes; if the private key is a file a model's account can read, "
               "or sits in an agent that signs for any caller, a proof says nothing about a person.",
               "not checked: that the person read and meant what was signed. The signed bytes are a hash; the lines above the statement are the hub's own reading, "
               "and a person who signs what a model shows them has proven only that they pressed.")
