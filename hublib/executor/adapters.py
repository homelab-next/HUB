"""The ONE module of the hub that starts an adapter (docs/executor.md, sections 1 and 3). It calls `runner.run_limited` (an argument list, no shell,
`stdin` closed, a time limit, at most 64 KiB printed) and nothing else starts anything: the gate, the request and the replay cannot, and a test reads
the code of `hublib` to say so.

What an adapter prints is hostile data: it must be ONE line of JSON, of a known shape, within the cap; anything else is `not usable`, in one line, and
the state recorded is `not known: the adapter may have run`. Nothing is tried again. The hub passes no credential: an adapter holds its own, and the
values of the variables `pass_env` names are given to the process and never kept.
"""

import os
import re

from .. import records as spine, runner
from ..canon import sha256, sha256_bytes
from ..text import shown
from . import made, records as xr

LIMIT = made.LIMIT
shown_arguments = made.shown_arguments
PLACES = re.compile(r"(?<![\w.:-])/[\w.@+-]+(?:/[\w.@+ -]*)+")
UNUSABLE = xr.NOT_KNOWN


class Called:
    """What one call came to: `exit` (-1 where it could not be started, ran too long or printed too much), `raw` (the bytes printed, kept as they are),
    `answer` (the object, only where it is usable), `problem` (one line, or None), `notes` (at most five lines of standard error, scrubbed)."""

    def __init__(self, code, raw, answer, problem, notes):
        self.exit, self.raw, self.answer, self.problem, self.notes = code, raw, answer, problem, notes

    @property
    def usable(self):
        return self.answer is not None


VERIFIER_PATH = "/usr/bin:/bin"                                                  # the PATH of a verifier, whatever the hub's is (docs/part-19.md, 3.4)


def environment(adapter, root):
    """The runner's small environment plus the variables the table names, where this process has them. The values go to the process and nowhere else.
    A VERIFIER gets a FIXED environment: PATH is `VERIFIER_PATH`, no PYTHONPATH and nothing else from the hub's own environment."""
    if adapter.kind == "verify":
        return {"PATH": VERIFIER_PATH, "PYTHONDONTWRITEBYTECODE": "1", "LC_ALL": "C", "TZ": "UTC", "HOME": str(root)}
    env = runner.environment(root)
    for name in adapter.pass_env:
        if name in os.environ:
            env[name] = os.environ[name]
    return env


def _secrets(adapter):
    return [os.environ[n] for n in adapter.pass_env if os.environ.get(n)]


def _notes(raw, places, secrets=()):
    lines = []
    for line in raw.decode("utf-8", "replace").splitlines():
        text = shown(line, 200)[0]
        for place in [*secrets, *places]:
            if place and place in text:
                text = text.replace(place, "(hidden)" if place in secrets else "(here)")
        text = PLACES.sub("(a path)", text)
        if text:
            lines.append(text)
        if len(lines) == xr.CAPS["notes"]:
            break
    return lines


def call(adapter, arguments, cwd, verb, places=(), env_root=None):
    """Start the adapter ONCE with `arguments` (verb first) and read its answer. `verb` is the verb whose answer is expected; `describe` is read as
    hub-adapter/1, any other as hub-adapter-answer/1. Never raises; a call that cannot be read is a Called with no answer and the reason."""
    argv = [*adapter.command, *arguments]
    result = runner.run_limited(argv, cwd, environment(adapter, env_root or cwd), adapter.seconds, LIMIT)
    notes = _notes(result.err, [str(cwd), *places], _secrets(adapter))
    if result.problem:
        return Called(-1, result.out, None, result.problem.replace("the command", "the adapter"), notes)
    record, why = made.read_answer(result.out)
    if record is None:
        return Called(result.code, result.out, None, why, notes)
    if adapter.kind == "verify":                                                  # part 19: a verifier answers in its own two records
        faults = xr.verifier_problems(record) if verb == "describe" else xr.verify_answer_problems(record, verb)
    else:
        faults = xr.adapter_problems(record) if verb == "describe" else xr.answer_problems(record, verb)
    if faults:
        return Called(result.code, result.out, None, "the answer is not usable: " + faults[0], notes)
    return Called(result.code, result.out, record, None, notes)


def describe(adapter, cwd, places=()):
    """(Called, the hash of its describe or None): the adapter must be whole, and be the one the table names (name and kind), or it is not usable."""
    got = call(adapter, ["describe", "--json"], cwd, "describe", places)
    if got.usable and (got.answer["name"] != adapter.name or got.answer["kind"] != adapter.kind):
        got.answer, got.problem = None, "the adapter says it is not the one the table names"
    return got, (sha256(got.answer) if got.usable else None)


def verify(adapter, statement, signature, public, scheme, cwd, places=()):
    """ONE call of the verifier's `verify` over three files (docs/part-19.md, 3.4). It changes nothing and opens no connection; what it printed is hostile data."""
    return call(adapter, ["verify", "--statement", str(statement), "--signature", str(signature), "--public", str(public), "--scheme", scheme, "--json"],
                cwd, "verify", places)


def start(adapter, request, brief_in, back, case, cwd, places=()):
    return call(adapter, ["start", "--request", str(request), "--in", str(brief_in), "--back", str(back), "--case", str(case), "--json"], cwd, "start", places)


def status(adapter, handle, cwd, places=()):
    return call(adapter, ["status", "--handle", handle, "--json"], cwd, "status", places)


def stop(adapter, handle, cwd, places=()):
    return call(adapter, ["stop", "--handle", handle, "--json"], cwd, "stop", places)


def act(adapter, verb, request, out, cwd, places=()):
    """`do` or `undo`."""
    return call(adapter, [verb, "--request", str(request), "--out", str(out), "--json"], cwd, verb, places)


def send(adapter, notice, cwd, places=()):
    return call(adapter, ["send", "--notice", str(notice), "--json"], cwd, "send", places)


def hash_bytes(raw):
    return sha256_bytes(raw)
