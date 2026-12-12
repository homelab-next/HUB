"""`hub describe` lists every schema the registry says HUB writes (and nothing the registry does not)."""

import unittest

from hublib import describe, registry


class Schemas(unittest.TestCase):
    def test_describe_and_the_registry_name_the_same_schemas_for_hub(self):
        said = {s for s in describe.build()["schemas"] if not s.startswith("library-")}
        held = set(registry.default().find("hub")["schemas"])
        self.assertEqual(held - said, set())
        self.assertEqual(said - held, set())


if __name__ == "__main__":
    unittest.main()
