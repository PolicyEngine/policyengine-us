"""Small parameter trees that core grows as it grows the full system's.

A test builds a tree from a few of the package's parameter files, or from
data, changes an input, and has core give each parameter the values its
uprating or ``calculated`` metadata gives it. Core runs a ``calculated``
function only for a parameter whose file is in the function's package, so a
tree built from data takes a file path in the package's parameter folder.
"""

from pathlib import Path

import yaml
from policyengine_core.parameters import (
    ParameterNode,
    load_parameter_file,
)
from policyengine_core.parameters.operations.uprate_parameters import (
    uprate_parameters,
)

PARAMETER_DIR = Path(__file__).parents[2] / "parameters"


def tree_of(*paths: str) -> ParameterNode:
    """The parameters at ``paths``, each a file or a folder, read from the
    package's parameter files and placed at the same paths. Not grown yet."""
    root = ParameterNode("", data={})
    for path in paths:
        *parents, name = path.split(".")
        node = root
        for depth, parent in enumerate(parents):
            if parent not in node.children:
                node.add_child(
                    parent, ParameterNode(".".join(parents[: depth + 1]), data={})
                )
            node = node.children[parent]
        location = PARAMETER_DIR.joinpath(*path.split("."))
        file = location.with_suffix(".yaml")
        if file.exists():
            child = load_parameter_file(str(file), path)
        else:
            child = ParameterNode(path, directory_path=str(location))
        node.add_child(name, child)
    return root


def tree_from_data(data: dict) -> ParameterNode:
    """A tree of ``data`` whose parameters may name the package's functions.
    Not grown yet."""
    return ParameterNode("", data=data, file_path=str(PARAMETER_DIR / "test_tree.yaml"))


def grown(root: ParameterNode) -> ParameterNode:
    """``root``, with the values its metadata grows or calculates."""
    return uprate_parameters(root)


class _DatesAsText(yaml.SafeLoader):
    """Reads dates as text, so a date such as 0000-01-01 loads."""


_DatesAsText.yaml_implicit_resolvers = {
    first: [
        (tag, pattern)
        for tag, pattern in resolvers
        if tag != "tag:yaml.org,2002:timestamp"
    ]
    for first, resolvers in yaml.SafeLoader.yaml_implicit_resolvers.items()
}


def file_data(relative_path: str) -> dict:
    """A parameter file's contents, as the file states them."""
    text = (PARAMETER_DIR / relative_path).read_text()
    return yaml.load(text, Loader=_DatesAsText)


def metadata_in_file(relative_path: str) -> dict:
    """The top-level metadata of a parameter file, as the file states it."""
    return file_data(relative_path)["metadata"]


def data_at(entries: dict) -> dict:
    """Tree data that places each entry's data at its dotted path."""
    root: dict = {}
    for path, data in entries.items():
        *parents, name = path.split(".")
        node = root
        for parent in parents:
            node = node.setdefault(parent, {})
        node[name] = data
    return root


def values_of(parameter) -> dict:
    """A built parameter's dated values, as tree data."""
    return {
        "values": {entry.instant_str: entry.value for entry in parameter.values_list}
    }
