"""The table of adapters (docs/executor.md, section 3): which programs outside this repository the hub may start, and nothing else. It is read as
`commands.toml` is: one TOML file the operator gives (`--adapters FILE`) or the overlay holds (`hub/adapters.toml`). No command, adapter name or
argument comes from a loop file, a document, a brief, a list or a handed-back folder. Pure: this module reads one small file and starts nothing.
"""

import re
import os
from pathlib import Path

from .. import case as case_module
from ..text import safe_id

KINDS = ("launch", "act", "notify", "verify")                      # verify: part 19, the one verifier of signatures (docs/part-19.md, section 3.4)
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,59}")
ENV = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,59}")
FIXED_ENV = ("PATH", "HOME", "TZ", "LC_ALL", "PYTHONDONTWRITEBYTECODE")            # the runner's small environment: not the table's to replace
KEYS = {"launch": ("command", "seconds", "pass_env", "stand_in"), "act": ("command", "seconds", "pass_env", "stand_in"), "notify": ("command", "seconds", "pass_env"),
        "verify": ("command", "seconds")}
DEFAULT_SECONDS = {"launch": 60, "notify": 60, "act": 120, "verify": 30}
ADAPTERS_CAP, ENV_CAP, COMMAND_CAP, WORD_CAP, UNREVIEWED = 20, 10, 8, 500, 5


class TableError(Exception):
    """The table cannot be used: nothing is started. `problems` are one line each, with no value of the file echoed."""

    def __init__(self, *problems):
        super().__init__(problems[0] if problems else "")
        self.problems = list(problems)


class Adapter:
    def __init__(self, kind, name, command, seconds, pass_env, stand_in=False):
        self.kind, self.name, self.command, self.seconds, self.pass_env = kind, name, tuple(command), seconds, tuple(pass_env)
        self.stand_in = stand_in

    @property
    def real(self):
        """Whether the adapter acts on a real system: a launcher or an action adapter is real unless its entry says `stand_in = true` (docs/part-19.md, 4.1).
        The mark is the word of whoever wrote the table; nothing checks it. A notifier and a verifier take no mark and are never `real`."""
        return self.kind in ("launch", "act") and not self.stand_in

    def shown(self):
        """What may be printed of it: never the command and never a value of an environment variable."""
        return {"kind": self.kind, "name": self.name, "seconds": self.seconds, "pass_env": list(self.pass_env), "command_words": len(self.command)}


class Table:
    def __init__(self, adapters, unreviewed, source=None):
        self.adapters, self.unreviewed, self.source = list(adapters), unreviewed, source

    def of(self, kind):
        return sorted((a for a in self.adapters if a.kind == kind), key=lambda a: a.name)

    @property
    def verifier(self):
        return next((a for a in self.adapters if a.kind == "verify"), None)

    @property
    def real_adapters(self):
        return [a for a in self.adapters if a.real]

    def find(self, kind, name):
        return next((a for a in self.adapters if a.kind == kind and a.name == name), None)

    @property
    def empty(self):
        return not self.adapters


NONE = Table([], UNREVIEWED)


def _one(kind, name, body):
    where = f"[{kind}.{safe_id(name)}]"
    if not isinstance(body, dict):
        raise TableError(f"{where} is a table of command, seconds and pass_env")
    odd = sorted(k for k in body if k not in KEYS[kind])
    if odd:
        raise TableError(f"{where} has the key {safe_id(odd[0])}, which a table of adapters does not have")
    command = body.get("command")
    if not (isinstance(command, list) and 0 < len(command) <= COMMAND_CAP and all(isinstance(a, str) and a and "\n" not in a and "\x00" not in a
                                                                                     and len(a) <= WORD_CAP for a in command)):
        raise TableError(f"{where}: command is a list of one to {COMMAND_CAP} texts")
    seconds = body.get("seconds", DEFAULT_SECONDS[kind])
    if not (isinstance(seconds, int) and not isinstance(seconds, bool) and 1 <= seconds <= 3600):
        raise TableError(f"{where}: seconds is a whole number of 1 to 3600")
    stand_in = body.get("stand_in", False)
    if not isinstance(stand_in, bool):
        raise TableError(f"{where}: stand_in is true or false")
    env = body.get("pass_env", [])
    if not (isinstance(env, list) and len(env) <= ENV_CAP and all(isinstance(e, str) and ENV.fullmatch(e) for e in env) and len(set(env)) == len(env)):
        raise TableError(f"{where}: pass_env is a list of at most {ENV_CAP} names of environment variables, none twice")
    if any(e in FIXED_ENV for e in env):
        raise TableError(f"{where}: pass_env does not name {', '.join(FIXED_ENV)}: the hub's own small environment is not replaced")
    return Adapter(kind, name, command, seconds, env, stand_in)


def parse(table, source=None):
    """The Table of a table read from TOML. Raises TableError with one line for the first fault: any other key, table or shape is refused whole."""
    if not isinstance(table, dict):
        raise TableError("the table of adapters is not a table")
    odd = sorted(k for k in table if k not in (*KINDS, "limits"))
    if odd:
        raise TableError(f"the table of adapters has the key {safe_id(odd[0])}: it holds launch, act, notify, verify and limits only")
    found = []
    for kind in KINDS:
        rows = table.get(kind, {})
        if not isinstance(rows, dict):
            raise TableError(f"{kind} is a table of adapters, each named")
        if len(rows) > ADAPTERS_CAP or (kind in ("notify", "verify") and len(rows) > 1):
            raise TableError(f"{kind}: at most {1 if kind in ('notify', 'verify') else ADAPTERS_CAP} adapter(s)")
        for name, body in rows.items():
            if not (isinstance(name, str) and NAME.fullmatch(name)):
                raise TableError(f"{kind}: an adapter's name is one plain token of at most 60 characters ({safe_id(name)})")
            found.append(_one(kind, name, body))
    limits = table.get("limits", {})
    if not (isinstance(limits, dict) and set(limits) <= {"unreviewed"}):
        raise TableError("limits is a table holding unreviewed only")
    unreviewed = limits.get("unreviewed", UNREVIEWED)
    if not (isinstance(unreviewed, int) and not isinstance(unreviewed, bool) and 0 <= unreviewed <= 1_000_000):
        raise TableError("limits.unreviewed is a whole number of 0 or more")
    return Table(found, unreviewed, source)


def read(path=None, context=None):
    """The Table: from `path`, else `hub/adapters.toml` in the overlay, else none. A file that is named and cannot be read is TableError."""
    source = Path(path) if path else (Path(context) / "hub" / "adapters.toml" if context else None)
    if source is None or (not path and not source.is_file()):
        return NONE
    value, why = case_module.read_small(source)
    if value is None:
        raise TableError(f"the table of adapters {safe_id(source.name)} {why}")
    found = parse(value, source)
    here = os.path.dirname(os.path.abspath(source))              # a word that begins `./` is read from the folder of the table file, so a table can be shipped with its adapters
    for one in found.adapters:
        one.command = tuple(os.path.join(here, word[2:]) if word.startswith("./") and len(word) > 2 else word for word in one.command)
    return found
