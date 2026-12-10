"""What the executor keeps in a case, under `exec/` (docs/executor.md, section 6), read as hostile data: requests, execution records, events and
claims. Reading only: this module writes nothing and starts nothing. A file that cannot be read, or whose form is not whole, is left out."""

import os

from .. import case as case_module
from . import records as xr

FOLDERS = {"request": "exec/requests", "run": "exec/runs", "event": "exec/events", "claim": "exec/claims", "answer": "exec/answers", "out": "exec/out"}


def _plain(case, relative):
    return case.plain_files(relative)


def read_all(case, folder, schema, check):
    """[(name, record)] of the well-formed records of a folder of the case, in the order of their names."""
    found = []
    for name, path in _plain(case, FOLDERS[folder]):
        if not name.endswith(".json"):
            continue
        record, _ = case_module.read_small(path)
        if record is not None and record.get("schema") == schema and not check(record):
            found.append((name, record))
    return found


def requests(case):
    return read_all(case, "request", xr.REQUEST, xr.request_problems)


def runs(case):
    return read_all(case, "run", xr.EXEC, xr.exec_problems)


def events(case):
    return read_all(case, "event", xr.EVENT, xr.event_problems)


def claims(case):
    """The ids of the requests a claim exists for (a claim is a file whose name is the request's id)."""
    return sorted(name for name, _ in _plain(case, FOLDERS["claim"]) if xr.REQ.fullmatch(name))


def request_of(case, request_id):
    return next((r for _, r in requests(case) if r["id"] == request_id), None)


def run_of(case, exe_id):
    return next((r for _, r in runs(case) if r["id"] == exe_id), None)


def ended(case, execution):
    """Whether a launch has ended: an event says so, or its own state is not `started` (docs/executor.md, section 6)."""
    if execution["kind"] != "launch":
        return True
    if execution["state"] != "started":
        return True
    return any(e["exec"]["id"] == execution["id"] and e["ended"] for _, e in events(case))
