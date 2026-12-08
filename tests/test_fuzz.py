"""A seeded fuzz of hostile and merely odd input driven through `parse`, `check`, the record readers, the inputs reader and the
command: never a traceback, never an exception, every answer of the right type, the same seed the same result.
HUB_FUZZ=N sets how many rounds (default 10000, about ten seconds), HUB_FUZZ_START=K the first seed."""
import json
import os
import random
import unittest

from hublib import inputs, phasedoc, records
from . import samples
from .support import inproc, tmp

ROUNDS = int(os.environ.get("HUB_FUZZ", "10000"))
START = int(os.environ.get("HUB_FUZZ_START", "0"))
GOOD = samples.made()
FORMS = [records.form(k, library="plans", id="PLN-0001", sha256="a" * 64, phase="plans", file="a.txt", text="x") for k in records.SCHEMAS]
JUNK = ["\x00", "\ud800", "‮", "​", "`" * 7, "```json phase-document/1", "{", "}", "[", "]", '"', "\\", "\n", "\r\n", "1e999",
        "NaN", "-0", "9" * 400, "{}" * 50, "[]" * 50, "||", "\t", "ä", "\U0001f600", "=", " = ", "[[", "]]", "# ", "'''", '"""']


def mutate(rng, text):
    for _ in range(rng.randint(1, 6)):
        kind = rng.randrange(9)
        at = rng.randrange(len(text) + 1)
        if kind == 0:
            text = text[:at]
        elif kind == 1:
            text = text[:at] + rng.choice(JUNK) + text[at:]
        elif kind == 2:
            text = text[:at] + text[at + rng.randint(1, 40):]
        elif kind == 3:
            text = text + rng.choice(JUNK)
        elif kind == 4:
            text = text[:at] + text[at:at + rng.randint(1, 80)] * rng.randint(2, 30) + text[at:]
        elif kind == 5:
            text = text.replace(rng.choice(['"', ":", ",", "{", "["]), rng.choice(JUNK), rng.randint(1, 3))
        elif kind == 6:
            text = "\n".join(rng.sample(text.split("\n"), len(text.split("\n"))))
        elif kind == 7:
            text = text.encode("utf-8", "surrogatepass")[:at].decode("utf-8", "ignore") + text[at:]
        else:
            text = text[:at] + "[" * rng.randint(1, 3000) + text[at:]
    return text


class Fuzz(unittest.TestCase):
    def test_hostile_documents_and_records_never_raise_and_never_traceback(self):
        folder = tmp(self)
        seen = {"parsed": 0, "refused": 0, "record": 0, "no record": 0}
        for seed in range(START, START + ROUNDS):
            rng = random.Random(seed)
            text = mutate(rng, GOOD)
            data, notes = phasedoc.parse(text)
            self.assertTrue(data is None or isinstance(data, dict), seed)
            self.assertIsInstance(notes, list)
            if data is None:
                seen["refused"] += 1
                self.assertTrue(notes, seed)
            else:
                seen["parsed"] += 1
                phasedoc.render(data)                      # a document that parsed is one that renders
            path = folder / f"f{seed % 5}.md"
            path.write_bytes(text.encode("utf-8", "surrogatepass"))
            problems, notes = phasedoc.check(path, names=[])
            self.assertIsInstance(problems, list, seed)
            if data is None:
                self.assertTrue(problems, seed)
            form = mutate(rng, rng.choice(FORMS))
            record, rnotes = records.read(form)
            if record is None:
                seen["no record"] += 1
                self.assertTrue(rnotes, seed)
            else:
                seen["record"] += 1
                self.assertIsInstance(records.problems(record), list)
                records.counts(record)
                records.locate(record, data or {"items": []})
            self.assertIsInstance(records.problems(self.odd(rng)), list)
            if seed % 25 == 0:
                self.drive(rng, folder, text, form, seed)
        self.assertGreater(seen["parsed"] + seen["record"], 0)
        self.assertGreater(seen["refused"], 0)

    def odd(self, rng, depth=0):
        """Any JSON-shaped value, as a record might be."""
        pick = rng.randrange(8 if depth < 3 else 4)
        if pick == 0:
            return rng.choice([None, True, False, 0, -1, 10 ** 30, ""])
        if pick == 1:
            return rng.choice(JUNK + ["person:x", "phase-outcome/1", "a" * 64])
        if pick == 2:
            return rng.randint(-5, 5)
        if pick == 3:
            return rng.choice(["schema", "item", "by", "result", "values"])
        if pick in (4, 5):
            keys = rng.sample(["schema", "item", "about", "source", "becomes", "by", "result", "what", "values", "evidence", "kind",
                               "phase", "made_at", "decision", "reason", "taken_by", "library", "id", "sha256"], rng.randint(0, 8))
            record = {k: self.odd(rng, depth + 1) for k in keys}
            if rng.random() < 0.6:
                record["schema"] = rng.choice(sorted(records.KEYS))
            return record
        return [self.odd(rng, depth + 1) for _ in range(rng.randint(0, 3))]

    def drive(self, rng, folder, text, form, seed):
        """The command and the inputs reader on the same hostile files, in this process."""
        one = folder / "d.md"
        one.write_bytes(text.encode("utf-8", "surrogatepass"))
        two = folder / "r.toml"
        two.write_bytes(form.encode("utf-8", "surrogatepass"))
        for argv in (["check", one], ["show", one], ["record", "check", two], ["check", one, two, folder], ["outcome", "new", one, "NOTE-001"]):
            code, out, err = inproc([*argv, "--json"])
            self.assertIn(code, (0, 1, 2, 3), (seed, argv))
            self.assertNotIn("Traceback", out + err, (seed, argv))
            self.assertEqual(json.loads(out)["schema"], "library-answer/1")
        found = inputs.read_all([one, two, folder])
        self.assertIsInstance(found.built_from(), list)
        self.assertIsInstance(found.unused(), list)

    def test_structured_mutations_of_the_data_never_raise(self):
        """The data changed value by value, then written as a document (with the hash recomputed or not): the shape rules hold."""
        folder = tmp(self)
        base = phasedoc.parse(GOOD)[0]
        for seed in range(START, START + max(1, ROUNDS // 2)):
            rng = random.Random(seed + 10 ** 6)
            data = json.loads(json.dumps(base))
            for _ in range(rng.randint(1, 4)):
                node, key = data, None
                for _ in range(rng.randint(0, 3)):
                    if isinstance(node, dict) and node:
                        key = rng.choice(sorted(node))
                    elif isinstance(node, list) and node:
                        key = rng.randrange(len(node))
                    else:
                        break
                    if isinstance(node[key], (dict, list)) and rng.random() < 0.7:
                        node = node[key]
                if isinstance(node, dict) and node:
                    key = rng.choice(sorted(node))
                    node[key] = self.odd(rng) if rng.random() < 0.8 else None
                    if rng.random() < 0.2:
                        node.pop(key, None)
                elif isinstance(node, list):
                    node.append(self.odd(rng))
            if rng.random() < 0.7 and isinstance(data, dict) and not phasedoc.shape_problems(data):
                try:
                    data["sha256"] = phasedoc.data_hash(data)
                except ValueError:
                    pass
            body = json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
            text = "# x\n\n## 9. Data\n\n```json phase-document/1\n" + body + "\n```\n"
            parsed, notes = phasedoc.parse(text)
            if parsed is not None:
                phasedoc.render(parsed)
            path = folder / "s.md"
            path.write_text(text, encoding="utf-8", errors="replace")
            self.assertIsInstance(phasedoc.check(path, names=[])[0], list, seed)

    def test_a_lone_surrogate_in_a_record_is_an_unusable_input_never_a_traceback(self):
        """A11: a JSON record whose text holds a lone surrogate (a key or a value, anywhere) is `unusable` with a reason, a fault row;
        the inputs reader and the library's check, given it, never raise."""
        folder = tmp(self)
        doc = folder / "NOTES_20261208T100000Z.md"
        doc.write_text(GOOD, encoding="utf-8")
        for seed in range(START, START + max(1, min(ROUNDS, 400))):
            rng = random.Random(seed + 2 * 10 ** 6)
            record = {"schema": rng.choice(sorted(records.KEYS)), "id": "X-1", "what": self.odd(rng)}
            body = json.dumps(record, ensure_ascii=True)
            lone = rng.choice(["\\ud800", "\\udfff", "\\udc00x"])
            body = rng.choice([lambda b: b.replace('"X-1"', f'"{lone}"'), lambda b: b.replace('"what"', f'"w{lone}"'),
                               lambda b: b[:-1] + f', "extra": ["{lone}"]' + "}"])(body)
            path = folder / f"r{seed % 3}.json"
            path.write_bytes(body.encode("utf-8"))
            found = inputs.read_file(path)
            self.assertEqual(found.kind, "unused", seed)
            self.assertTrue(found.fault and found.why, seed)
            self.assertIsInstance(inputs.read_all([path, folder]).unused(), list)
            self.assertIsInstance(phasedoc.check(doc, [path], names=[])[0], list, seed)

    def test_a_text_with_no_final_newline_is_text_on_both_sides_and_never_a_file_name(self):
        """D3: a mutated text of one line or many, with no final line feed, is plain text for the library and for the independent checker
        (the same kind and the same hash); a one-line text that names a file that exists is still text."""
        from hublib import lint, registry
        table = lint._registry(registry.default().table())[0]
        folder = tmp(self)
        real = folder / "real.md"
        real.write_text(GOOD, encoding="utf-8")
        for seed in range(START, START + max(1, min(ROUNDS, 600))):
            rng = random.Random(seed + 3 * 10 ** 6)
            body = rng.choice(["a b", "x", "a line\nand another", str(real), "```json other\nx", " " * rng.randint(0, 3) + "ok", "ä ö"])
            body = mutate(rng, body).rstrip("\n").replace("\x00", "").replace("\r", "")
            if not body.strip() or "`" in body or "\ud800" in body:
                continue
            path = folder / f"t{seed % 4}.txt"
            path.write_bytes(body.encode("utf-8", "surrogatepass"))
            try:
                body.encode("utf-8")
            except UnicodeEncodeError:
                continue
            mine, theirs = inputs.read_file(path), lint._load_file(str(path), table)
            self.assertEqual((mine.kind, mine.sha256), ("text", theirs.hash), (seed, body[:40]))
            self.assertEqual(theirs.kind, "text", seed)

    def test_the_same_seed_gives_the_same_result(self):
        for seed in (1, 2, 3):
            a = mutate(random.Random(seed), GOOD)
            self.assertEqual(a, mutate(random.Random(seed), GOOD))
            self.assertEqual(phasedoc.parse(a), phasedoc.parse(a))

    def test_the_size_and_depth_caps(self):
        self.assertIsNone(phasedoc.parse("```json phase-document/1\n" + "[" * 100000 + "\n```")[0])
        self.assertIsNone(phasedoc.parse("x" * (phasedoc.MAX_BYTES + 1))[0])
        self.assertIsNone(records.read("a = " + "[" * 100000)[0])
        self.assertIsNone(records.read("x" * (records.MAX_BYTES + 1))[0])


if __name__ == "__main__":
    unittest.main()
