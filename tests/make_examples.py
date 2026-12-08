"""Make hublib/data/examples/ by running the code: `python3 -m tests.make_examples FOLDER` (the folder must not exist). The shipped
examples are byte-compared with what this makes, in tests/test_examples.py."""
import sys
from pathlib import Path

from .conformance import story


def main(argv):
    if len(argv) != 1:
        print("usage: python3 -m tests.make_examples FOLDER", file=sys.stderr)
        return 2
    target = Path(argv[0])
    if target.exists():
        print("the folder exists: it is never written over", file=sys.stderr)
        return 1
    story.build(target / "case")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
