"""The shared shapes of the library contract, version 1: one answer to a question (contract part 5, part 10)."""

from . import __version__

TOKEN = "hub"
ANSWER = "library-answer/1"
DESCRIBE = "library-describe/1"
ERRORS = {"unknown-id": 2, "unknown-section": 2, "unknown-platform": 2, "unknown-argument": 2, "bad-input": 2,
          "rejected": 1, "incomplete": 3, "not-built": 1, "too-large": 1, "rate-limited": 1, "internal": 1}


def _plain(value):
    """The value with no control character other than the line feed, and nothing that cannot be encoded."""
    if isinstance(value, str):
        return "".join(" " if c != "\n" and (ord(c) < 32 or 127 <= ord(c) < 160 or 0xD800 <= ord(c) < 0xE000) else c
                       for c in value)
    if isinstance(value, dict):
        return {_plain(key): _plain(inner) for key, inner in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(inner) for inner in value]
    return value


def _envelope(command, ok, notes):
    return {"schema": ANSWER, "library": TOKEN, "version": __version__, "command": command, "ok": ok,
            "private": False, "trust": None, "notes": _plain(list(notes)), "cut": False}


def answer(command, data, *, notes=(), private=False):
    return {**_envelope(command, True, notes), "private": private, "data": _plain(data)}


def failure(command, code, message, *, problems=(), nearest=(), notes=()):
    if code not in ERRORS:
        raise ValueError(f"no error code {code!r}")
    error = _plain({"code": code, "message": message, "problems": list(problems), "nearest": list(nearest)})
    return {**_envelope(command, False, notes), "error": error}


def exit_of(document, incomplete=False):
    """The exit code an answer goes with: its error's, else 3 when it is served incomplete, else 0."""
    if document.get("ok") is False:
        return ERRORS[document["error"]["code"]]
    return 3 if incomplete else 0
