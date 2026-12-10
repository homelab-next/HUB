"""The source of the stand-in adapter the tests write into their own temp folder: a tiny standard-library script that touches only the folders it is
handed and leaves a mark each time it is called. What it does is chosen by variables of its environment (listed in `pass_env`): STANDIN_NAME,
STANDIN_KIND, STANDIN_ACTIONS (comma list), STANDIN_SHAPES (comma list), STANDIN_MODE, STANDIN_SECRET. The mark file is `mark` beside the script."""

SOURCE = r'''
import json, os, sys, time

here = os.path.dirname(os.path.abspath(__file__))
env = os.environ.get
verb = sys.argv[1] if len(sys.argv) > 1 else ""
mode = env("STANDIN_MODE", "ok")
kind = env("STANDIN_KIND", "act")
with open(os.path.join(here, "mark"), "a") as mark:
    mark.write(verb + " " + ("secret" if env("STANDIN_SECRET") else "nosecret") + "\n")
if env("STANDIN_SECRET"):
    sys.stderr.write("the secret is " + env("STANDIN_SECRET") + " and I am at " + here + "\n")


def arg(name):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else None


verbs = {"launch": ["describe", "start", "status", "stop"], "act": ["describe", "do", "undo"], "notify": ["describe", "send"]}[kind]
if mode == "hang":
    time.sleep(30)
if mode == "flood":
    sys.stdout.write("x" * 200000)
    sys.exit(0)
if mode == "nonsense":
    print("hello, I am an adapter")
    sys.exit(0)
if mode == "twolines":
    print("{}")
    print("{}")
    sys.exit(0)
if verb == "describe":
    doc = {"schema": "hub-adapter/1", "name": env("STANDIN_NAME") or os.path.basename(__file__)[:-3], "version": "1.0", "kind": kind, "contract": 1,
           "shapes": [x for x in env("STANDIN_SHAPES", "").split(",") if x], "actions": [x for x in env("STANDIN_ACTIONS", "").split(",") if x],
           "verbs": verbs}
    if mode == "extrakey":
        doc["colour"] = "blue"
    if mode == "missingkey":
        del doc["verbs"]
    if mode == "wrongname":
        doc["name"] = "someone-else"
    print(json.dumps(doc))
    sys.exit(0)
state = {"start": "running", "status": "running", "stop": "stopped", "do": "done", "undo": "done", "send": "delivered"}[verb]
answer = {"schema": "hub-adapter-answer/1", "verb": verb, "ok": True, "state": state, "handle": "h-1" if verb == "start" else None, "note": "", "files": []}
if mode == "badstate":
    answer["state"] = "exploded"
print(json.dumps(answer))
'''
