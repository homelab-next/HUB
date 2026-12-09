"""The words of a brief, from its data alone (docs/doers.md, section 2). Every text that came from a document, a loop or a record has already
been read as one printable line when the data was made; nothing here reads a file or a clock."""

HEAD = "# Brief"


def _bullets(rows):
    return [f"- {row}" for row in rows] or ["- none"]


def asked(data):
    ask = data["ask"]
    lines = [f"Step `{data['step']}`" + (f": {ask['name']}" if ask.get("name") else "") + f". This brief is for the role `{data['role']}`.",
             "The role is a claim: nothing checks it until records come back, and then each record's maker is set beside it."]
    if ask.get("waits_for"):
        lines.append(f"The loop waits for: {ask['waits_for']}")
    return lines


def document(data):
    doc = data["document"]
    return [f"Work from `copies/{doc['name']}` (data hash {doc['sha256']}). It is a copy, byte for byte, of the document of the case."]


def owed(data):
    rows = [f"`{o['item']}` ({o['kind']}): {o['text']}  [hash {o['item_sha256']}]" for o in data["owed"]]
    return _bullets(rows)


def hand_back(data):
    rows = []
    for o in data["owed"]:
        if o["kind"] == "ledger":
            rows.append(f"the scored ledger of the guide: {o['form']}")
        elif o["kind"] == "outcome":
            rows.append(f"`{o['item']}`: a `phase-outcome/1` on `{o['form']}`; if something got in the way, a `phase-issue/1` on `forms/issue-{_tail(o['form'], 'outcome-')}`; "
                        f"a progress check on `forms/progress-{_tail(o['form'], 'outcome-')}` as often as you like")
        else:
            rows.append(f"`{o['item']}`: a `phase-decision/1` on `{o['form']}`")
    return _bullets(rows) + ["Every record is its own file. Fill the blanks; leave the item and its hash as they are."]


def _tail(form, prefix):
    return form.split(prefix, 1)[1] if prefix in form else form


def decide(data):
    if not data["may_decide"]:
        return ["nothing: every decision is the owner's."]
    rows = [f"`{m['entry']}`: may {m['decision']}, about {', '.join('`' + i + '`' for i in m['items'])}; at level {m['level'] or 'none'} (the owner is told {m['tell']})"
            for m in data["may_decide"]]
    lines = _bullets(rows)
    if data["restraints"]:
        lines.append("Restraints override everything:")
        lines += _bullets([f"`{r['id']}`: {r['what']}" for r in data["restraints"]])
    lines.append("A decision made under an entry names the list, the entry and the level in its `under`; a decision outside them counts for nothing.")
    return lines


def rules(data):
    return _bullets([f"{r['text']}  [" + ("advisory: checked by nothing" if r["advisory"] else f"checked by {r['checked_by']}") + "]" for r in data["rules"]])


def loadout(data):
    if data["loadout"] is None:
        return ["no loadout was handed in for this role."]
    held = data["loadout"]
    return [f"`copies/{held['name']}` (hash {held['sha256']}): what the role carries. It describes; it grants nothing."]


def progress(data):
    return ["Say how far along you are with a `phase-progress/1` on a `forms/progress-*` file: is this closer to the item's goal than at the last check, "
            "`yes`, `no` or `cannot tell`, and one line why. It gates nothing.",
            "If you are stuck, change your approach or ask: an issue of kind `unclear` or `blocked`. A question is never counted against you."]


def back(data):
    return ["Put what you hand back in one folder: each record in its own file, and anything else (a note, a report) beside them.",
            f"Whoever holds this brief gives the folder to `hub doer back CASE FOLDER --step {data['step']} --made-at TIME`. A record about an item this brief did not ask for, "
            "or with another hash than the one given, is refused with the reason. A file that is on no form is kept and listed for a person to place."]


def members(data):
    if not data["members"]:
        return ["the loadout names no members for this group."]
    return _bullets([f"`{m}`" for m in data["members"]])


def sections(data, extra=()):
    """[(heading, lines)] in the order of docs/doers.md, section 2; `extra` is [(heading, lines)] put after the progress section."""
    out = [("What is asked", asked(data)), ("The document to work from", document(data)), ("What is owed", owed(data)),
           ("What to hand back", hand_back(data)), ("What you may decide yourself", decide(data)), ("Rules that apply", rules(data)),
           ("Your loadout", loadout(data)), ("Progress and questions", progress(data))]
    out += list(extra)
    out.append(("Where to put what comes back", back(data)))
    return out


def render(data, sections_, lead=""):
    lines = [f"{HEAD}: {data['step']}, for {data['role']} ({data['shape']})", ""]
    if lead:
        lines += [lead, ""]
    for heading, body in sections_:
        lines += [f"## {heading}", "", *body, ""]
    return "\n".join(lines).rstrip("\n") + "\n"
