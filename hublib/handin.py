"""What a step is handed (docs/slice-2.md, section 3): each `hand_in` rule resolved against the case, at run time.

A rule that resolves to nothing hands in nothing: it is never an error (the phase states the gap). The order handed in is the order of the
rules; inside a rule, name order. "Newest" is by `made_at`, then by file name. A path returned is relative to the case, `/` between the parts.
A link in the case is never handed in.
"""

from . import records


def newest(docs, token):
    return [d for d in docs if d.token == token]


def ledgers(case):
    """[(made_at, name, relative path, record)] of the filled ledgers in records/ledgers, oldest first."""
    from .case import read_small
    found = []
    for name, path in case.plain_files("records/ledgers"):
        record, _ = read_small(path)
        if record and record.get("schema") == "eval-ledger/1":
            found.append((str(record.get("made_at", "")), name, f"records/ledgers/{name}", record))
    return sorted(found, key=lambda row: (row[0], row[1]))


def resolve(case, step, docs):
    """[relative path] handed to a step, in the order of its rules, without a path twice."""
    out = []

    def put(path):
        if path not in out:
            out.append(path)

    for _, (kind, argument) in step.hand_in:
        if kind == "own-latest":
            mine = newest(docs, step.phase)
            if mine:
                put(f"documents/{mine[-1].name}")
        elif kind == "latest":
            mine = newest(docs, argument)
            if mine:
                put(f"documents/{mine[-1].name}")
        elif kind == "earlier":
            mine = newest(docs, argument)
            if len(mine) >= 2:
                put(f"documents/{mine[-2].name}")
        elif kind == "inputs":
            here = case.root / "inputs" / argument
            if not here.is_symlink() and (here.is_file() or case.has_files(f"inputs/{argument}")):
                put(f"inputs/{argument}")
        elif kind == "catalogues":
            for name, _ in case.plain_files("catalogues"):
                if argument == "*" or name == argument or name.rsplit(".", 1)[0] == argument:
                    put(f"catalogues/{name}")
        elif kind == "records":
            if case.has_files(f"records/{argument}"):
                put(f"records/{argument}")
        elif kind == "ledger" and argument == "latest":
            found = ledgers(case)
            if found:
                put(found[-1][2])
    return out


def decisions_about(case, registry):
    """{(library token, item id)} that a decision record in records/decisions names."""
    from . import inputs
    named = set()
    for _, record in inputs.read_all([case.root / "records" / "decisions"], registry).records(records.DECISION):
        about = record.get("about") if isinstance(record.get("about"), dict) else {}
        module = registry.find(about.get("library"))
        if module is not None and isinstance(about.get("item"), str):
            named.add((module["token"], about["item"]))
    return named
