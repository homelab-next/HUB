"""What an execution tells, and to whom (docs/executor.md, sections 6 and 7): the notice of an execution (`phase-notice/1`, `kind = "execution"`), made
from the request and the decision that passed it, and the delivery of a notice through the one notifier of the table, if one is listed. Making a
notice is pure (no clock, no file); `run.py` calls the notifier through `adapters.py` and nothing else starts anything.

A notice that cannot be delivered never holds an action back: the delivery is `not delivered: <one line>` and the page shows it first.
"""

from ..canon import dumps
from ..text import is_one_line, one_line, shown
from . import records as xr

FOLDER = "records/notices"


def _text(request, decision, when, tail=""):
    entry = decision["under"]["entry"]
    level = decision["under"]["level"]
    reason = shown(request["reason"] or "no reason given", 200)[0]
    head = f"{decision['by']} as {decision['as_role']} " + ("is about to run " if when == "before" else "ran ") + f"{request['word']} under {entry} at level {level}: {reason}"
    return one_line(head + (f"; {tail}" if tail else ""), 400)[0]


def notice(request, decision, when, at, state=None, note=""):
    """The `phase-notice/1` of an execution, `when` being `before` or `after`: who, in what role, is about to run or ran what, under which entry, at
    which level, the asker's reason, and for `after` the state and the adapter's note."""
    tail = f"the state is {state}" + (f"; the adapter said: {shown(note, 200)[0]}" if note else "") if when == "after" else ""
    body = {"schema": "phase-notice/1", "kind": xr.KIND, "id": f"ntc-{request['id'][4:]}-{when}",
            "about": {"library": "hub", "item": request["id"], "item_sha256": request["sha256"]}, "by": decision["by"], "as_role": decision["as_role"],
            "under": dict(decision["under"]), "made_at": at, "text": _text(request, decision, when, tail)}
    return body


def file_name(note):
    return f"{FOLDER}/{note['id']}.json"


def render(note):
    return dumps(note).encode("utf-8")


def delivery(called):
    """The word the record keeps of one send: `delivered` or `not delivered: <one line>`."""
    if called.usable and called.answer["ok"] and called.answer["state"] == "delivered":
        return "delivered"
    why = called.problem or (f"the notifier answered {called.answer['state']}" if called.usable else "no usable answer")
    word = "not delivered: " + shown(why, 200)[0]
    return word if is_one_line(word, 260) else "not delivered: the notifier could not deliver"
