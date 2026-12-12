import os

os.environ.pop("FAMILY_PRIVATE_DIR", None)          # a test never reads the real environment value; one that needs it sets it itself
