"""Every leaf of the two clean documents and of each record, changed one at a time (a new value, a wrong type, the key or
entry deleted), must be refused or noted by the checker, or sit on the short allow-list below with its reason.

For a document the data hash is made right again after the change (so the hash is not what catches everything) and the
text is left as it was; the item hashes are left as they were."""
import copy
import json
import os
import unittest

from hublib import lint
from . import lintdata as L


def CF(path, registry=L.REGISTRY):
    return lint.check_file(path, registry)


def CI(path, inputs, registry=L.REGISTRY):
    return lint.check_with_inputs(path, inputs, registry)


def CR(path, registry=L.REGISTRY):
    return lint.check_record(path, registry)


def leaves(value, path=()):
    """Every path to a leaf: a scalar, an empty container, or any entry (a key or a list item) that can be deleted."""
    if isinstance(value, dict) and value:
        for k in sorted(value):
            yield from leaves(value[k], path + (k,))
    elif isinstance(value, list) and value:
        for i in range(len(value)):
            yield from leaves(value[i], path + (i,))
    else:
        yield path


def get(rec, path):
    for p in path:
        rec = rec[p]
    return rec


def new_value(old):
    if isinstance(old, bool):
        return not old
    if isinstance(old, int):
        return old + 1
    if isinstance(old, str):
        return old + "~"
    if old is None:
        return "x"
    return ["x"] if isinstance(old, dict) else {"x": 1}


def wrong_type(old):
    if isinstance(old, str):
        return 7
    if isinstance(old, bool):
        return "true"
    if isinstance(old, int):
        return "1"
    if old is None:
        return 5
    return "x"


def apply(rec, path, how):
    parent = get(rec, path[:-1])
    last = path[-1]
    if how == "delete":
        del parent[last]
        return
    old = parent[last]
    parent[last] = new_value(old) if how == "change" else wrong_type(old)


def pattern(path):
    return ".".join("*" if isinstance(p, int) else p for p in path)


# The allow-lists: (record kind, path pattern, mutation) -> why the checker cannot know. Each is free text a person or a
# library wrote that nothing else in the file or the inputs repeats, or a word that stays a valid word.
DOC_ALLOWED = {
}
RECORD_ALLOWED = {
    ("what", "change"): "one free line of a person's words",
    ("values.*.value", "change"): "a measured value: no other record says what it was",
    ("values.*.unit", "change"): "a unit is free text",
    ("values.*.how", "change"): "free text",
    ("evidence.*", "change"): "a locator is any single token; only a hash-shaped one can be told",
    ("taken_by", "delete"): "absent is the same as not taken",
    ("becomes.id", "delete"): "the item's own ID is optional",
    ("document", "delete"): "a hint, and so is optional",
    ("values.*.unit", "delete"): "a unit may be left out",
    ("becomes.kind", "change"): "a library's own word",
    ("becomes.text", "change"): "the library's own schema: not known to the checker",
    ("source.text", "change"): "the line's own text: only the owner's file repeats it",
    ("source.line", "change"): "the line number is a hint: an edit elsewhere must not orphan the proposal",
    ("source.file", "change"): "a file name: any name is one",
    ("evidence.*", "delete"): "an evidence list may hold any number of entries",
    ("values.*.measure", "change"): "a measure's name is free text",
    ("values.*.value", "type"): "a value may be a number or a string: the contract names no type",
    ("source.line", "delete"): "the line number is a hint, and so is optional",
    ("source.sha256", "delete"): "the file's hash is a hint, and so is optional",
}


class LeafMutation(unittest.TestCase):
    def setUp(self):
        self.dir = L.tmp(self)
        self.w = L.world(os.path.join(self.dir, "w"))

    def sweep(self, rec, run, write, allowed, exempt_rehash=()):
        missed, tried, used = [], 0, {}
        for path in leaves(rec):
            for how in ("change", "type", "delete"):
                mutant = copy.deepcopy(rec)
                try:
                    apply(mutant, path, how)
                except (KeyError, IndexError):
                    continue
                if exempt_rehash is not None and path not in exempt_rehash and "sha256" in mutant and "schema" in mutant \
                        and mutant["schema"] == "phase-document/1":
                    mutant.pop("sha256", None)
                    mutant["sha256"] = L.sha(mutant)
                write(mutant)
                got = run()
                tried += 1
                if got == ([], []):
                    why = allowed.get((pattern(path), how))
                    if why:
                        used[(pattern(path), how)] = why
                    else:
                        missed.append((".".join(map(str, path)), how))
        return missed, tried, used

    def test_every_leaf_of_the_first_cycle_document(self):
        folder = os.path.join(self.dir, "mut-a")
        w = self.w
        path = os.path.join(folder, os.path.basename(w["a_path"]))
        text = w["a_text"]
        write = lambda m: L.write(folder, os.path.basename(path), L.md(m, text))
        run = lambda: CI(path, w["a_inputs"])
        write(w["a"])
        self.assertEqual(run(), ([], []))
        missed, tried, used = self.sweep(w["a"], run, write, DOC_ALLOWED, exempt_rehash=(("sha256",),))
        self.assertGreater(tried, 200)
        self.assertEqual(missed, [])
        self.assertLessEqual(len(used), 6, "the allow-list is short")

    def test_every_leaf_of_the_second_cycle_document(self):
        folder = os.path.join(self.dir, "mut-b")
        w = self.w
        path = os.path.join(folder, os.path.basename(w["b_path"]))
        text = w["b_text"]
        write = lambda m: L.write(folder, os.path.basename(path), L.md(m, text))
        run = lambda: CI(path, w["b_inputs"])
        write(w["b"])
        self.assertEqual(run(), ([], []))
        missed, tried, used = self.sweep(w["b"], run, write, DOC_ALLOWED, exempt_rehash=(("sha256",),))
        self.assertGreater(tried, 350)
        self.assertEqual(missed, [])
        self.assertLessEqual(len(used), 6, "the allow-list is short")

    def test_every_leaf_of_each_record(self):
        folder = os.path.join(self.dir, "mut-r")
        for kind, rec in self.w["records"].items():
            with self.subTest(kind):
                path = os.path.join(folder, kind + ".json")
                write = lambda m: L.write(folder, kind + ".json", m)
                run = lambda: CR(path)
                write(rec)
                self.assertEqual(run(), ([], []))
                missed, tried, used = self.sweep(rec, run, write, RECORD_ALLOWED)
                self.assertGreater(tried, 15)
                self.assertEqual(missed, [])

    def test_the_allow_lists_have_no_stale_entry(self):
        # an entry that no mutation uses any more would hide a gap behind a reason
        used_doc, used_rec = {}, {}
        for tag, key in (("a", "a_inputs"), ("b", "b_inputs")):
            folder = os.path.join(self.dir, "stale-" + tag)
            w = self.w
            path = os.path.join(folder, os.path.basename(w[tag + "_path"]))
            text = w[tag + "_text"]
            write = lambda m: L.write(folder, os.path.basename(path), L.md(m, text))
            run = lambda: CI(path, w[key])
            write(w[tag])
            used_doc.update(self.sweep(w[tag], run, write, DOC_ALLOWED, exempt_rehash=(("sha256",),))[2])
        folder = os.path.join(self.dir, "stale-r")
        for kind, rec in self.w["records"].items():
            path = os.path.join(folder, kind + ".json")
            write = lambda m: L.write(folder, kind + ".json", m)
            used_rec.update(self.sweep(rec, lambda: CR(path), write, RECORD_ALLOWED)[2])
        self.assertEqual(sorted(set(DOC_ALLOWED) - set(used_doc)), [])
        self.assertEqual(sorted(set(RECORD_ALLOWED) - set(used_rec)), [])


if __name__ == "__main__":
    unittest.main()
