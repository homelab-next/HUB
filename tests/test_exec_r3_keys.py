"""Round 3, item 4 (docs/part-19.md, 3.3): one public key under two ids or two persons is refused, so that two-person approval cannot come from one key."""

import unittest

from hublib.executor import keys

ROW = '[[key]]\nid = "{id}"\nprincipal = "{who}"\nscheme = "ssh-sig"\npublic = "{public}"\n'


def register(*rows):
    return ('schema = "hub-keys/1"\n\n' + "\n".join(ROW.format(id=i, who=w, public=p) for i, w, p in rows)).encode()


class RepeatedKey(unittest.TestCase):
    def test_the_same_public_key_under_two_persons_is_refused_whole_with_a_plain_reason(self):
        with self.assertRaises(keys.KeysError) as got:
            keys.parse(register(("KEY-0001", "person:owner", "same public line"), ("KEY-0002", "person:ann", "same public line")))
        self.assertIn("public key", got.exception.problems[0])
        self.assertIn("twice", got.exception.problems[0])
        self.assertNotIn("same public line", got.exception.problems[0])

    def test_the_same_public_key_under_two_ids_of_one_person_is_refused_too(self):
        with self.assertRaises(keys.KeysError):
            keys.parse(register(("KEY-0001", "person:owner", "same public line"), ("KEY-0002", "person:owner", "same public line")))

    def test_the_comment_of_a_key_line_does_not_make_it_another_key(self):
        with self.assertRaises(keys.KeysError):
            keys.parse(register(("KEY-0001", "person:owner", "ssh-ed25519 AAAAC3 one comment"), ("KEY-0002", "person:ann", "ssh-ed25519 AAAAC3 another")))

    def test_two_different_keys_are_accepted(self):
        self.assertEqual(len(keys.parse(register(("KEY-0001", "person:owner", "line one"), ("KEY-0002", "person:ann", "line two"))).keys), 2)


if __name__ == "__main__":
    unittest.main()
