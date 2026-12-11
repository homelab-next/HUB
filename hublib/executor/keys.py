"""The register of public keys (docs/part-19.md, section 3.3): one TOML file OUTSIDE every case, read here and never written. It holds public keys only. A
register that is not whole is refused whole, with one line for the first fault (no value of the file is echoed). Pure: it reads the one file it is given.
"""

import os
import re
import tomllib
from pathlib import Path

from ..canon import sha256_bytes
from ..text import TOKEN, is_one_line, safe_id
from .. import records as spine

SCHEMA = "hub-keys/1"
KEY_FIELDS = ("id", "principal", "scheme", "public", "revoked", "note")
CAP_KEYS, CAP_FILE = 50, 200_000
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:@-]{0,59}")
SCHEME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:@-]{0,39}")


class KeysError(Exception):
    """The register cannot be used: no proof holds. `problems` are one line each."""

    def __init__(self, *problems):
        super().__init__(problems[0] if problems else "")
        self.problems = list(problems)


class Key:
    def __init__(self, ident, principal, scheme, public, revoked, note):
        self.id, self.principal, self.scheme, self.public, self.revoked, self.note = ident, principal, scheme, public, revoked, note

    @property
    def public_sha256(self):
        return sha256_bytes(self.public.encode("utf-8"))

    def shown(self):
        return {"id": self.id, "principal": self.principal, "scheme": self.scheme, "public_sha256": self.public_sha256, "revoked": self.revoked}


class Register:
    def __init__(self, keys, sha256, source=None):
        self.keys, self.sha256, self.source = list(keys), sha256, source

    def find(self, ident):
        return next((k for k in self.keys if k.id == ident), None)

    def of(self, principal):
        return [k for k in self.keys if k.principal == principal and not k.revoked]


def parse(raw, source=None):
    """The Register of the bytes of a register file. Raises KeysError with one line for the first fault."""
    try:
        text = raw.decode("utf-8")
        value = tomllib.loads(text) if "\x00" not in text else None
    except (UnicodeDecodeError, tomllib.TOMLDecodeError, RecursionError, ValueError):
        value = None
    if not isinstance(value, dict):
        raise KeysError("the register of keys cannot be read as a TOML table")
    if value.get("schema") != SCHEMA:
        raise KeysError(f"the register of keys has schema {SCHEMA}")
    odd = sorted(k for k in value if k not in ("schema", "key"))
    if odd:
        raise KeysError(f"the register of keys has the key {safe_id(odd[0])}, which it does not have")
    rows = value.get("key", [])
    if not isinstance(rows, list) or len(rows) > CAP_KEYS:
        raise KeysError(f"key is a list of at most {CAP_KEYS} tables")
    found, seen, lines = [], set(), set()
    for number, row in enumerate(rows, 1):
        where = f"key {number}"
        if not isinstance(row, dict):
            raise KeysError(f"{where} is a table")
        odd = sorted(k for k in row if k not in KEY_FIELDS)
        if odd:
            raise KeysError(f"{where} has the key {safe_id(odd[0])}, which a key does not have")
        for need in ("id", "principal", "scheme", "public"):
            if need not in row:
                raise KeysError(f"{where} has no {need}")
        ident, principal, scheme, public = row["id"], row["principal"], row["scheme"], row["public"]
        if not (isinstance(ident, str) and ID.fullmatch(ident)):
            raise KeysError(f"{where}: id is one plain token of at most 60 characters")
        if ident in seen:
            raise KeysError(f"{where}: the id {safe_id(ident)} is used twice")
        seen.add(ident)
        if not (isinstance(principal, str) and spine.PERSON.fullmatch(principal)):
            raise KeysError(f"{where}: principal is a person: person:<name>")
        if not (isinstance(scheme, str) and SCHEME.fullmatch(scheme)):
            raise KeysError(f"{where}: scheme is one plain token of at most 40 characters")
        if not (isinstance(public, str) and 0 < len(public) <= 4096 and is_one_line(public, 4096)):
            raise KeysError(f"{where}: public is one printable line of at most 4096 characters")
        words = public.split()
        line = " ".join(words[:2]) if words[0].startswith(("ssh-", "sk-", "ecdsa-")) else " ".join(words)       # an OpenSSH line is its type and its base64: the comment is not the key
        if line in lines:
            raise KeysError(f"{where}: this public key is listed twice (under another id or person): one key stands for one id and one person")
        lines.add(line)
        revoked = row.get("revoked", False)
        if not isinstance(revoked, bool):
            raise KeysError(f"{where}: revoked is true or false")
        note = row.get("note", "")
        if not (isinstance(note, str) and is_one_line(note, 200)):
            raise KeysError(f"{where}: note is one printable line")
        found.append(Key(ident, principal, scheme, public, revoked, note))
    return Register(found, sha256_bytes(raw), source)


def locate(path=None, context=None):
    """The file the register is read from: `path`, else `hub/keys.toml` of the overlay where it is a file, else None."""
    if path:
        return Path(path)
    if context:
        candidate = Path(context) / "hub" / "keys.toml"
        if candidate.is_file():
            return candidate
    return None


def read(path=None, context=None):
    """The Register, or None where there is none. A file that is named and cannot be read raises KeysError."""
    source = locate(path, context)
    if source is None:
        return None
    try:
        if source.is_symlink() or not source.is_file() or source.stat().st_size > CAP_FILE:
            raise KeysError(f"the register of keys {safe_id(source.name)} is not a plain file of at most {CAP_FILE} bytes")
        raw = source.read_bytes()
    except OSError:
        raise KeysError(f"the register of keys {safe_id(source.name)} cannot be read")
    return parse(raw, source)
