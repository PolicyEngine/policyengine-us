"""Variables must not declare ``exhaustive_parameter_dependencies``.

When a simulation over a dataset reads its macro cache, Core's
``Simulation.check_macro_cache`` serves a variable's cached value whenever no
parameter tree in this list is modified. The list must therefore name every
parameter the variable reads through its whole dependency chain. A reform to
any parameter outside it gets the cached baseline value.

Every list this model declared missed some. ``snap`` named ``gov.usda.snap``
and ``gov.ssa``, but SNAP reads ``gov.hhs.tanf.non_cash`` through broad-based
categorical eligibility. ``wic`` named ``gov.usda.wic``, but its income limit
reads ``gov.hhs.fpg`` and ``gov.usda.school_meals``. Without the attribute,
Core never uses the macro cache for the variable.
"""

import ast
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCANNED = ("variables", "reforms")
ATTRIBUTE = "exhaustive_parameter_dependencies"


def declares_attribute(node: ast.AST) -> bool:
    if isinstance(node, ast.Assign):
        targets = node.targets
    elif isinstance(node, ast.AnnAssign):
        targets = [node.target]
    else:
        return False
    return any(
        (isinstance(target, ast.Name) and target.id == ATTRIBUTE)
        or (isinstance(target, ast.Attribute) and target.attr == ATTRIBUTE)
        for target in targets
    )


def test_no_variable_declares_exhaustive_parameter_dependencies():
    violations = []
    for folder in SCANNED:
        for file_name in sorted((REPO / folder).glob("**/*.py")):
            tree = ast.parse(file_name.read_text(), filename=str(file_name))
            for node in ast.walk(tree):
                if declares_attribute(node):
                    violations.append(f"{file_name.relative_to(REPO)}:{node.lineno}")

    assert not violations, (
        f"Remove {ATTRIBUTE}: Core serves a cached value while no listed "
        "parameter tree is modified, so the list must cover every parameter "
        "the variable reads through its dependencies. Violations:\n"
        + "\n".join(violations)
    )
