"""The source of the STAND-IN verifier the tests of part 19 write into their own temp folder. IT IS A STAND-IN AND PROVES NOTHING: its rule is written here in
the open. A `signature` it accepts is the SHA-256, in hex, of the bytes of the statement followed by the bytes of the public line; nobody needs a private
key to make one, and no real signature scheme, key or tool is used anywhere. It leaves a line in the file `mark` beside it each time it is called.
Options before the verb: `--mode MODE` (ok, hang, nonsense, extrakey, flood, failexit, twolines, wrongname, badstate, holds-all, swap-public, swap-statement)."""

SOURCE = r'''
import hashlib, json, os, sys, time

here = os.path.dirname(os.path.abspath(__file__))
argv = sys.argv[1:]
mode = "ok"
while argv[:1] == ["--mode"]:
    mode = argv[1]
    argv = argv[2:]
verb = argv[0] if argv else ""


def arg(name):
    return argv[argv.index(name) + 1] if name in argv else None


with open(os.path.join(here, "mark"), "a") as mark:
    mark.write(verb + " " + (arg("--scheme") or "-") + "\n")
if mode == "hang":
    time.sleep(30)
if mode == "flood":
    sys.stdout.write("x" * 200000)
    sys.exit(0)
if mode == "nonsense":
    print("hello, I am a verifier")
    sys.exit(0)
if mode == "twolines":
    print("{}")
    print("{}")
    sys.exit(0)
if verb == "describe":
    doc = {"schema": "hub-verifier/1", "name": "wrong-name" if mode == "wrongname" else "sig-check-stand-in", "version": "1.0", "kind": "verify", "contract": 1,
           "schemes": ["ssh-sig"], "verbs": ["describe", "verify"]}
    if mode == "extrakey":
        doc["colour"] = "blue"
    print(json.dumps(doc))
    sys.exit(0)
statement = open(arg("--statement"), "rb").read()
signature = open(arg("--signature"), "rb").read().decode().strip()
public = open(arg("--public"), "rb").read()
good = arg("--scheme") == "ssh-sig" and signature == hashlib.sha256(statement + public).hexdigest()
if mode == "holds-all":
    good = True
if mode == "swap-public":                                                       # a writer changes a file while the verifier runs (it has read it already)
    with open(arg("--public"), "ab") as other:
        other.write(b" and a writer's bytes")
if mode == "swap-statement":
    with open(arg("--statement"), "wb") as other:
        other.write(b"other statement\n")
answer = {"schema": "hub-verify-answer/1", "verb": "verify", "ok": good, "state": "holds" if good else "does not hold", "note": "" if good else "the stand-in rule is not met"}
if mode == "extrakey":
    answer["colour"] = "blue"
if mode == "badstate":
    answer["state"] = "perhaps"
print(json.dumps(answer))
sys.exit(1 if mode == "failexit" else 0)
'''
