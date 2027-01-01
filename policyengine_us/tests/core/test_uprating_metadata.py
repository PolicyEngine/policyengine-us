"""Every growth rule in policyengine-us's parameter files is in core's structure.

Core reads an ``uprating`` block in four parts: ``index``, ``grow_from``,
``rounding`` and ``limits``. It still reads the forms it read before them, with a
deprecation warning. A plain ``uprating: <path>`` names an index and is not one
of those forms. A parameter whose values a function gives names that function
under ``calculated:``, and the function must be one of policyengine-us's or
core's own.
"""

from pathlib import Path

import yaml

PARAMETERS = Path(__file__).parents[2] / "parameters"
OWN_FUNCTIONS = (
    "policyengine_us.parameter_calculations.",
    "policyengine_core.parameters.calculations:",
)


class Loader(getattr(yaml, "CSafeLoader", yaml.SafeLoader)):
    """Reads dates as text, as core does, so every file loads."""


Loader.yaml_implicit_resolvers = {
    first: [
        (tag, pattern)
        for tag, pattern in resolvers
        if tag != "tag:yaml.org,2002:timestamp"
    ]
    for first, resolvers in yaml.SafeLoader.yaml_implicit_resolvers.items()
}


def metadata_blocks(node, where):
    """Each ``metadata`` mapping in a file's contents, with where it is."""
    if isinstance(node, dict):
        metadata = node.get("metadata")
        if isinstance(metadata, dict):
            yield where, metadata
        for key, child in node.items():
            if key != "metadata":
                yield from metadata_blocks(child, f"{where}.{key}")
    elif isinstance(node, list):
        for position, child in enumerate(node):
            yield from metadata_blocks(child, f"{where}[{position}]")


def files_metadata():
    for file in sorted(PARAMETERS.rglob("*.yaml")):
        contents = yaml.load(file.read_text(), Loader=Loader)
        name = str(file.relative_to(PARAMETERS))
        yield from metadata_blocks(contents, name)


# Core's rewrite script leaves the state median incomes' block in its old form
# (``start_instant``). Core reads the four-part form of it as the same rule,
# but builds 12 fewer dated entries from it for the territories, which the file
# doesn't list and whose amounts are 0, though their values stay the same.
LEFT_AS_THEY_ARE = {"gov/hhs/smi/amount.yaml"}


# The keys of the forms before the four parts. ``rounding`` is in both.
OLDER_KEYS = {"parameter", "base", "start_instant", "at_defined_interval"}


def test_uprating_metadata_is_structured():
    not_structured = [
        where
        for where, metadata in files_metadata()
        if where not in LEFT_AS_THEY_ARE
        and (
            (uprating := metadata.get("uprating")) == "self"
            or (
                isinstance(uprating, dict)
                and ("index" not in uprating or not OLDER_KEYS.isdisjoint(uprating))
            )
        )
    ]
    assert not_structured == []


def test_calculated_parameters_name_own_functions():
    elsewhere = [
        f"{where}: {calculated.get('function')}"
        for where, metadata in files_metadata()
        if isinstance(calculated := metadata.get("calculated"), dict)
        and not str(calculated.get("function")).startswith(OWN_FUNCTIONS)
    ]
    assert elsewhere == []
