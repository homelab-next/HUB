"""The words of a brief, from its data alone (docs/doers.md, section 2). Every text that came from a document, a loop or a record has already
been read as one printable line when the data was made; nothing here reads a file or a clock."""

from .. import records

HEAD = "# Brief"


def _bullets(rows):
    return [f"- {row}" for row in rows] or ["- none"]


def asked(data):
    ask = data["ask"]
    lines = [f"Case `{data['case']}`, step `{data['step']}`" + (f": {ask['name']}" if ask.get("name") else "") + f". This brief is for the role `{data['role']}`, "
             "which is a claim: nothing checks it until records come back, and then each record's maker is set beside it.",
             "Who this folder goes to is not the hub's to say.",
             f"The loop waits for: {ask['waits_for']}" if ask.get("waits_for") else "No time is set by the hub for this step."]
    return lines


def document(data):
    doc = data["document"]
    lines = [f"The document is `copies/{doc['name']}` (data hash {doc['sha256'][:12]}); it is a copy, byte for byte. What it says of each item is below, so you need not open it."]
    more = data.get("_also") or []
    if more:
        lines.append("Also copied, byte for byte, because they bear on the items: " + ", ".join(f"`copies/{n}`" for n in more) + ". The limits are what the plan's items wait on; a lesson is the reasons of a proposal that names an item.")
    return lines


def owed(data):
    lines = []
    for o in data["owed"]:
        lines.append(f"- `{o['item']}` ({o['kind']}, hash {o['item_sha256'][:12]}): {o['text']}")
        lines += [f"  - {line}" for line in o["about"]]
        if o["who"]:
            lines.append(f"  - Who may decide it: {o['who']}")
    return lines or ["- none"]


def hand_back(data):
    lines = ["Fill the form for each item, one file per record, and leave the item and its hash as they are."]
    if any(o["kind"] == "outcome" for o in data["owed"]):
        lines.append("Besides the outcome you may add an issue (`forms/issue-*`) when something got in the way and a progress check (`forms/progress-*`) as often as you like.")
        lines.append(f"A `result` is one of: {', '.join(records.RESULTS)}. `what` is one line and is required for {' and '.join(records.NEEDS_WHAT)}.")
    if any(o["kind"] == "decision" for o in data["owed"]):
        lines.append(f"A `decision` is one of: {', '.join(records.DECISIONS)}; `reason` is one line and is required for reject.")
    for o in data["owed"]:
        lines.append(f"- `{o['item']}`: `{o['form']}`" if o["kind"] != "ledger" else f"- the scored ledger of the guide: {o['form']}")
    return lines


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


def acting(data):
    """The section a doer that is not a person is given (docs/executor.md, section 9): every action on a real system goes through `hub exec act`."""
    lines = ["Every action on a real system goes through `hub exec act CASE --action ID --params FILE --reason TEXT --by YOU --as-role ROLE --made-at TIME`. "
             "The hub's gate judges it before anything is started, and what happened is recorded. Nothing else is yours to do to a real system."]
    rows = [f"`{m['action']}` (action_effect {m['action_effect'] or 'not stated'}, reversible {str(m['reversible']).lower() if m['reversible'] is not None else 'not stated'}, "
            f"gate {m['gate'] or 'not stated'}): {m['verdict']}" + (f" at level {m['level']} (the owner is told {m['tell']})" if m["entry"] else "") for m in data["may_act"]]
    lines += _bullets(rows) if rows else ["No kit for your role names an action: every action asks a person."]
    if data["restraints"]:
        lines.append("The restraints above override every row:")
        lines += _bullets([f"`{r['id']}`: {r['what']}" for r in data["restraints"]])
    lines.append("A refusal or an ask is never counted against you: say so in a progress record and go on with what you may do.")
    return lines


def rules(data):
    return _bullets([f"{r['text']}  [" + ("advisory: checked by nothing" if r["advisory"] else f"checked by {r['checked_by']}") + "]" for r in data["rules"]])


def loadout(data):
    if data["loadout"] is None:
        return ["no loadout was handed in for this role."]
    held = data["loadout"]
    return [f"`copies/{held['name']}` (hash {held['sha256'][:12]}): what the role carries. It describes; it grants nothing."]


def progress(data):
    return ["Say how far along you are with a `phase-progress/1` on a `forms/progress-*` file: is this closer to the item's goal than at the last check, "
            "`yes`, `no` or `cannot tell`, and one line why. It gates nothing.",
            "If you are stuck, change your approach or ask: an issue of kind `unclear` or `blocked`. A question is never counted against you."]


def back(data):
    return ["Put what you hand back in one folder: each record in its own file, and anything else (a note, a report) beside them.",
            f"Whoever holds this brief gives the folder to `hub doer back CASE FOLDER --step {data['step']} --made-at TIME`. A record about an item this brief did not ask for, "
            "or with another hash than the one given, is refused with the reason. A file that is on no form is kept and listed for a person to place."]


def group(data, whole):
    """The part "The group": what the group record says, then `whole` (the shape's own sentence about who hands back)."""
    held = data.get("group")
    if held is None or not held["found"]:
        why = "this step names no group (`doer.group`)" if held is None else f"the group `{held['id']}` is not among the loadout inputs"
        return [f"{why}.", whole]
    lines = [f"{held['title'] or held['id']} (`{held['id']}`)", f"Type: {held['type'] or 'not stated'}", f"Purpose: {held['purpose'] or 'not stated'}",
             f"Lead: `{held['lead']}`" if held["lead"] else "Lead: none named"]
    for m in held["members"]:
        kit = {"held": "held", "not yet in this loadout": "not yet in this loadout", "not handed in": "no kit for this member was handed in"}[m["kit"]]
        lines.append(f"- `{m['ref']}`, count {m['count']}: {m['why'] or 'no reason given'} | Kit: {m['summary'] or kit}")
    if not held["members"]:
        lines.append("The group record names no members.")
    lines.append("The group grants nothing: it names who works together, and what each member may decide is the list of authorized actions, above.")
    return [*lines, whole]


def sections(data, extra=()):
    """[(heading, lines)] in the order of docs/doers.md, section 2; `extra` is [(heading, lines)] put after the progress section."""
    out = [("What is asked", asked(data)), ("The document to work from", document(data)), ("What is owed", owed(data)),
           ("What to hand back", hand_back(data)), ("What you may decide yourself", decide(data)),
           *([("Acting on a real system", acting(data))] if data["shape"] != "person" and "may_act" in data else []), ("Rules that apply", rules(data)),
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
