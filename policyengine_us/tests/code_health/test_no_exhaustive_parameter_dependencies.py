"""Variables must not declare ``exhaustive_parameter_dependencies``.

When a simulation over a dataset turns on ``macro_cache_read``, Core's
``Simulation.check_macro_cache`` lets a variable read and write the macro
cache whenever no parameter tree in this list is modified. The list must
therefore name every parameter the variable reads through its whole
dependency chain. A reform to any parameter outside it gets the cached
baseline value.

Every list this model declared missed some. ``snap`` named ``gov.usda.snap``
and ``gov.ssa``, but SNAP reads ``gov.hhs.tanf.non_cash`` through broad-based
categorical eligibility. ``wic`` named ``gov.usda.wic``, but its income limit
reads ``gov.hhs.fpg`` and ``gov.usda.school_meals``. Without the attribute,
Core never uses the macro cache for the variable.

Two checks enforce this:

- The registry check reads the attribute on every variable in the baseline
  system, however it was declared, including variables added from other
  packages.
- The source scan covers reforms, whose variables are not in the baseline
  system. It flags assignments to the name (plain, annotated, augmented,
  unpacked, or through an object or class), literal ``setattr`` calls, and
  the name as a literal key or keyword in a ``type()`` namespace. It flags
  such an assignment even to an unrelated local, so don't reuse the name in
  these folders. It can't see a name built at run time.
"""

import ast
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SCANNED = ("variables", "reforms")
ATTRIBUTE = "exhaustive_parameter_dependencies"
MESSAGE = (
    f"Remove {ATTRIBUTE}: Core uses the macro cache while no listed "
    "parameter tree is modified, so the list must cover every parameter "
    "the variable reads through its dependencies."
)


def bound_names(target: ast.AST):
    """Yield the names an assignment target binds, including unpacked ones."""
    if isinstance(target, ast.Name):
        yield target.id
    elif isinstance(target, ast.Attribute):
        yield target.attr
    elif isinstance(target, ast.Starred):
        yield from bound_names(target.value)
    elif isinstance(target, (ast.Tuple, ast.List)):
        for element in target.elts:
            yield from bound_names(element)


def declares_attribute(node: ast.AST) -> bool:
    if isinstance(node, ast.Assign):
        targets = node.targets
    elif isinstance(node, (ast.AnnAssign, ast.AugAssign, ast.NamedExpr)):
        targets = [node.target]
    elif isinstance(node, ast.Dict):
        # A namespace literal, as in type(name, (Variable,), {...}).
        return any(
            isinstance(key, ast.Constant) and key.value == ATTRIBUTE
            for key in node.keys
        )
    elif isinstance(node, ast.Call):
        # dict(...=...) passed to type(), or setattr(obj, "...", value).
        if any(keyword.arg == ATTRIBUTE for keyword in node.keywords):
            return True
        return (
            isinstance(node.func, ast.Name)
            and node.func.id == "setattr"
            and len(node.args) >= 2
            and isinstance(node.args[1], ast.Constant)
            and node.args[1].value == ATTRIBUTE
        )
    else:
        return False
    return any(name == ATTRIBUTE for target in targets for name in bound_names(target))


def declarations(source: str, filename: str = "<string>") -> list:
    tree = ast.parse(source, filename=filename)
    return [node.lineno for node in ast.walk(tree) if declares_attribute(node)]


@pytest.mark.parametrize(
    "source",
    [
        "class snap(Variable):\n    exhaustive_parameter_dependencies = ['gov']",
        "class snap(Variable):\n    exhaustive_parameter_dependencies: list = []",
        "snap.exhaustive_parameter_dependencies = []",
        "self.exhaustive_parameter_dependencies = []",
        "a, exhaustive_parameter_dependencies = 1, []",
        "a, *exhaustive_parameter_dependencies = 1, 2",
        "snap.exhaustive_parameter_dependencies += ['gov.ssa']",
        "type('snap', (Variable,), {'exhaustive_parameter_dependencies': []})",
        "type('snap', (Variable,), dict(exhaustive_parameter_dependencies=[]))",
        "setattr(snap, 'exhaustive_parameter_dependencies', [])",
    ],
)
def test_scan_flags_declaration(source):
    assert declarations(source)


@pytest.mark.parametrize(
    "source",
    [
        "# exhaustive_parameter_dependencies = []",
        "label = 'exhaustive_parameter_dependencies'",
        "deps = variable.exhaustive_parameter_dependencies",
        "getattr(snap, 'exhaustive_parameter_dependencies')",
        "exhaustive_parameter_dependency = []",
        "type('snap', (Variable,), {'formula': formula, **namespace})",
    ],
)
def test_scan_ignores_non_declaration(source):
    assert not declarations(source)


def test_no_source_file_declares_exhaustive_parameter_dependencies():
    violations = [
        f"{file_name.relative_to(REPO)}:{line}"
        for folder in SCANNED
        for file_name in sorted((REPO / folder).glob("**/*.py"))
        for line in declarations(file_name.read_text(), str(file_name))
    ]
    assert not violations, MESSAGE + " Violations:\n" + "\n".join(violations)


def test_no_registered_variable_declares_exhaustive_parameter_dependencies():
    # Importing the package already builds this singleton; this reuses it.
    from policyengine_us.system import system

    declared = sorted(
        name
        for name, variable in system.variables.items()
        if variable.exhaustive_parameter_dependencies is not None
    )
    assert not declared, MESSAGE + " Variables:\n" + "\n".join(declared)
