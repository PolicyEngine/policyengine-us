"""Package code uses core's public interfaces where core already has them.

Core's ``ParameterNodeAtInstant`` keeps its children in the private
``_children`` mapping. Iterating a node yields the same child names in the
same order, and ``node[name]`` returns a child, so formulas need not read
the mapping, which core may rename under its public-surface rules.

Core's ``model_api`` exports names formulas use, such as ``select`` and
``where``. A package module that assigns one of them again replaces core's
object for every module that star-imports it, so a later change in core
would not reach those formulas.

YAML tests calculate the same values either way and cannot detect either.
The checks read the source without importing the country package.
"""

import ast
from functools import cache
from pathlib import Path

import policyengine_core.model_api as core_model_api

PACKAGE = Path(__file__).resolve().parents[2]
CORE_MODEL_API_NAMES = frozenset(
    name for name in dir(core_model_api) if not name.startswith("_")
)


def package_modules() -> list[Path]:
    return sorted(
        path
        for path in PACKAGE.glob("**/*.py")
        if "tests" not in path.relative_to(PACKAGE).parts
    )


def bound_names(target: ast.expr) -> list[str]:
    """Names an assignment target binds.

    ``x.attribute = ...`` and ``x[key] = ...`` change an object and bind no
    name, so they are not counted.
    """
    if isinstance(target, ast.Name):
        return [target.id]
    if isinstance(target, (ast.Tuple, ast.List)):
        return [name for element in target.elts for name in bound_names(element)]
    if isinstance(target, ast.Starred):
        return bound_names(target.value)
    return []


def module_level_names(statement: ast.stmt) -> list[str]:
    """Names a module-level statement binds by assignment or definition."""
    if isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return [statement.name]
    if isinstance(statement, ast.Assign):
        targets = statement.targets
    elif isinstance(statement, (ast.AnnAssign, ast.AugAssign)):
        targets = [statement.target]
    else:
        return []
    return [name for target in targets for name in bound_names(target)]


@cache
def findings() -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Reads of ``._children`` and module-level redefinitions of core names."""
    children_reads = []
    redefinitions = []
    for path in package_modules():
        location = path.relative_to(PACKAGE)
        tree = ast.parse(path.read_text(), filename=str(path))
        children_reads.extend(
            f"{location}:{node.lineno}"
            for node in ast.walk(tree)
            if isinstance(node, ast.Attribute) and node.attr == "_children"
        )
        redefinitions.extend(
            f"{location}:{statement.lineno} {name}"
            for statement in tree.body
            for name in module_level_names(statement)
            if name in CORE_MODEL_API_NAMES
        )
    return tuple(children_reads), tuple(redefinitions)


def test_package_code_does_not_read_parameter_node_children():
    children_reads, _ = findings()
    assert not children_reads, (
        "Iterate a parameter node for its child names (len(list(node)) for "
        "their number) and use node[name] for a child, instead of reading "
        "core's private _children mapping:\n" + "\n".join(children_reads)
    )


def test_package_modules_do_not_redefine_core_model_api_names():
    _, redefinitions = findings()
    assert not redefinitions, (
        "Use the object policyengine_core.model_api exports instead of "
        "assigning the name again:\n" + "\n".join(redefinitions)
    )
