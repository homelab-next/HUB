"""A stand-in adapter for the hub's executor (docs/executor.md, section 8): a tiny standard-library program that ACTS ON NOTHING.

It is what a rehearsal runs against, and what the tests of the executor run against. It touches only the folders the hub hands it (`--in`, `--back`,
`--out`, `--request`, `--notice`) and, where told, one mark file; it opens no network connection, starts no program, and reads no file the hub did not
hand it. It is listed in a table like any adapter. A command of the table holds at most eight words, so its options are one JSON file (`--config FILE`, a
table of texts) or a few `--option value` pairs, all before the verb:

    command = ["python3", "examples/adapters/standin.py", "--config", "examples/adapters/containment.json"]

Options: --kind launch|act|notify, --name NAME, --shapes a,b, --actions x,y, --mode MODE, --mark FILE (a line is added each call),
--look DIR (the names in that folder are put in the mark line: how a test sees that a notice was written BEFORE the call), --state WORD (what `status`
answers), --note TEXT (what an answer says), --back-file NAME=TEXT (`start` writes that file into --back).
Modes: ok (default), hang, flood, nonsense, badstate, fail, refuse, links (`do` leaves a link, a folder, a large file and a hostile name in --out),
wrongname, extrakey, nohandle.
"""

import json
import os
import sys
import time

VERBS = {"launch": ["describe", "start", "status", "stop"], "act": ["describe", "do", "undo"], "notify": ["describe", "send"]}


def options(argv):
    """({option: value}, [what is left]) of the leading `--option value` pairs."""
    found, rest = {}, list(argv)
    if rest[:1] == ["--config"] and len(rest) > 1:
        with open(rest[1], encoding="utf-8") as handle:
            found.update({str(k): str(v) for k, v in json.load(handle).items()})
        rest = rest[2:]
    while rest and rest[0].startswith("--") and rest[0] not in ("--request", "--in", "--back", "--case", "--out", "--notice", "--handle", "--json"):
        found[rest[0][2:]] = rest[1] if len(rest) > 1 else ""
        rest = rest[2:]
    return found, rest


def value(rest, name):
    return rest[rest.index(name) + 1] if name in rest else None


def mark(opt, verb):
    path = opt.get("mark")
    if not path:
        return
    names = ""
    if opt.get("look") and os.path.isdir(opt["look"]):
        names = " seen=" + ",".join(sorted(os.listdir(opt["look"])))
    with open(path, "a", encoding="utf-8") as handle:
        handle.write(f"{verb}{names}\n")


def say(verb, state, ok=True, handle=None, note="", files=()):
    print(json.dumps({"schema": "hub-adapter-answer/1", "verb": verb, "ok": ok, "state": state, "handle": handle, "note": note, "files": list(files)}))


def main(argv):
    opt, rest = options(argv)
    kind, mode = opt.get("kind", "act"), opt.get("mode", "ok")
    verb = rest[0] if rest else ""
    mark(opt, verb)
    if mode == "hang":
        time.sleep(60)
    if mode == "flood":
        sys.stdout.write("x" * 200000)
        return 0
    if mode == "nonsense":
        print("hello, I am an adapter")
        return 0
    if verb == "describe":
        doc = {"schema": "hub-adapter/1", "name": "someone-else" if mode == "wrongname" else opt.get("name", "standin"), "version": "1.0", "kind": kind,
               "contract": 1, "shapes": [x for x in opt.get("shapes", "").split(",") if x], "actions": [x for x in opt.get("actions", "").split(",") if x],
               "verbs": VERBS[kind]}
        if mode == "extrakey":
            doc["colour"] = "blue"
        print(json.dumps(doc))
        return 0
    note = opt.get("note", "")
    if mode == "badstate":
        say(verb, "exploded")
        return 0
    if verb == "start":
        request = value(rest, "--request")
        back = value(rest, "--back")
        if opt.get("back-file"):
            name, _, text = opt["back-file"].partition("=")
            with open(os.path.join(back, name), "w", encoding="utf-8") as handle:
                handle.write(text + "\n")
        digest = os.path.basename(os.path.dirname(os.path.abspath(request)))[4:]
        if mode == "fail":
            say(verb, "failed", ok=False, note=note or "the stand-in was told to fail")
        elif mode == "refuse":
            say(verb, "refused", ok=False, note=note or "the stand-in was told to refuse")
        else:
            say(verb, "running", handle=None if mode == "nohandle" else "h-" + digest, note=note)
        return 0
    if verb == "status":
        say(verb, opt.get("state", "running"), note=note)
        return 0
    if verb == "stop":
        say(verb, opt.get("state", "stopped") if mode != "fail" else "unknown", note=note)
        return 0
    if verb in ("do", "undo"):
        out = value(rest, "--out")
        with open(value(rest, "--request"), encoding="utf-8") as handle:
            request = json.load(handle)
        names = []
        if mode not in ("fail", "refuse"):
            with open(os.path.join(out, f"{verb}.txt"), "w", encoding="utf-8") as handle:
                handle.write(f"{verb} {request['word']} with {json.dumps(request['params'], sort_keys=True)}: pretended, nothing was touched\n")
            names.append(f"{verb}.txt")
        if mode == "links":
            os.symlink("request.json", os.path.join(out, "link.txt"))
            os.mkdir(os.path.join(out, "folder"))
            with open(os.path.join(out, "big.bin"), "wb") as handle:
                handle.write(b"\0" * (1024 * 1024 + 1))
            with open(os.path.join(out, "bad name; x.txt"), "w", encoding="utf-8") as handle:
                handle.write("hostile name\n")
        if mode == "fail":
            say(verb, "failed", ok=False, note=note or "the stand-in was told to fail")
        elif mode == "refuse":
            say(verb, "refused", ok=False, note=note or "the stand-in was told to refuse")
        else:
            say(verb, "done", note=note, files=names)
        return 0
    if verb == "send":
        if mode == "fail":
            say(verb, "failed", ok=False, note="the stand-in was told to fail")
        else:
            say(verb, "delivered", note=note)
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
