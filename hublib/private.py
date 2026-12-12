"""The family's private folder: `--context DIR`, else the folder the environment variable FAMILY_PRIVATE_DIR names (the argument wins).
HUB reads only its own `hub/` subfolder of it (commands.toml, adapters.toml, keys.toml). This is the one place that reads the variable;
every other place reads `args.context`, which `cli.main` sets here once. A variable that is unset or empty changes nothing."""

import os

VARIABLE = "FAMILY_PRIVATE_DIR"


def folder(argument, environ=None):
    """The private folder to read: the argument, else FAMILY_PRIVATE_DIR, else None."""
    chosen = argument if argument is not None else (os.environ if environ is None else environ).get(VARIABLE)
    return chosen if isinstance(chosen, str) and chosen else None
